"""LeanAdapt 1.1.0 candidate. No inference client or provisioning code."""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import grader_controls  # noqa: E402
import benchmark as audit  # noqa: E402
from reference import analysis, dataset, policy, scoring  # noqa: E402
from reference.answer_format import FORMAT_POLICY  # noqa: E402
from reference.dataset import LEVELS, TRACKS, ORIGIN, require, sha  # noqa: E402

VERSION = "1.1.0"
CAPS = (16384, 32768)
PRICES = json.loads((HERE / "routes.json").read_bytes())
MODELS = PRICES["models"]
SETTINGS = dict(temperature=0, reasoning_effort="high", attempts=1, tools=False)
PROTOCOL = dict(
    version=VERSION,
    caps=CAPS,
    settings=SETTINGS,
    dataset=dataset.ARCHIVE,
    mathlib=dataset.PIN,
    grader=ORIGIN,
    format_policy=FORMAT_POLICY,
    routes=PRICES,
)


def encode(obj):
    return json.dumps(
        obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def stamp(obj):
    return sha(encode(obj).encode())


def write_lines(path, rows):
    h = hashlib.sha256()
    with path.open("xb") as f:
        for row in rows:
            b = (encode(row) + "\n").encode()
            h.update(b)
            f.write(b)
    return h.hexdigest()


def instructions(grader, level):
    def heads(kind):
        return re.search(r"let " + kind + r' := "([^"]+)"', grader)[1]

    permitted = heads("manual") + " <;>"
    if level == "L0":
        permitted += " " + heads("auto")
    lines = [
        "Return one Lean 4.33.1 proof term to fill the final :=. Start directly with the term "
        "(for example, by followed by tactics). Omit the :=, declaration, explanation and placeholders.",
        "Finish normally. The entire reply must fit in 32,768 UTF-8 bytes, including whitespace "
        "and Markdown. A length stop fails even if the visible term looks complete.",
        "Prefer plain text. One enclosing pair of backticks or one complete multiline code fence "
        "(untagged, lean or lean4) is stripped. The trimmed term must be nonempty and must not "
        "start with :=, theorem_ or number_theory_.",
        "The following Python regex rejects any match in the term, including in comments and strings:",
        policy.BAD.pattern,
        "Use only these tactic heads, including inside nested proofs:",
        permitted,
        "Prove exactly the given statement. The kernel checks the term. Allowed axioms are "
        "propext, Quot.sound and Classical.choice. No new declarations. Lean maxHeartbeats is 800000.",
    ]
    if level != "L0":
        lines.append(
            "The grader also checks elaborated tactic expansions. A permitted head may "
            "expand to a disallowed step. Prefer direct terms when unsure."
        )
    return "\n".join(lines)


def prepare(path):
    ds = dataset.Dataset(path)
    require(
        ds.full and len(ds.keys) == 2500 and set(MODELS) == set(ds.protocol["models"]),
        "coverage",
    )
    for a, route in MODELS.items():
        require(
            all(route[k] == ds.protocol["models"][a][k] for k in ("id", "provider")), a
        )
    ds.old = {}
    for n, task in ds.tasks.items():
        audit.validate_prompt(task, ds.sample[n])
        for level in LEVELS:
            original = task[level]
            ds.old[n, level] = original
            head, sep, source = original.partition("\n\nimport Mathlib\n")
            # Replace only the generic instructions. Preserve exact bans, lists and source.
            tail = head.splitlines()[1 if level == "L0" else 2 :]
            require(len(tail) == (0, 0, 1, 2, 2)[int(level[1])], (n, level))
            prompt = "\n".join([instructions(ds.grader, level), *tail]) + sep + source
            task[level] = prompt
            task[level + "_sha256"] = ds.sample[n][level + "_sha256"] = sha(
                prompt.encode()
            )
        audit.validate_prompt(task, ds.sample[n])
    ds.plan = stamp([PROTOCOL, [ds.prompt(n, level)["sha256"] for n, level in ds.keys]])
    return ds


def select(ds, goals):
    require(goals in (50, 100, 500) and ds.full, "bad selection")
    if goals != 500:
        subset = {n for wave, n in audit.draw(ds.sample) if wave * 50 <= goals}
        ds.sample = {n: r for n, r in ds.sample.items() if n in subset}
        ds.keys = [(n, level) for n, level in ds.keys if n in subset]
        ds.full = False


def jobs(ds):
    for r in dataset.observations():
        a, n, level = r["alias"], r["task"], r["level"]
        if n not in ds.sample:
            continue
        route = MODELS[a]
        require(r["sha256"] == sha(ds.old[n, level].encode()), "reference prompt")
        # Randomize the first arm reproducibly, independent of historical success.
        order = CAPS if int(stamp([VERSION, a, n, level]), 16) % 2 else CAPS[::-1]
        for cap in order:
            yield dict(
                version=VERSION,
                plan=ds.plan,
                alias=a,
                task=n,
                level=level,
                id=f"la110-{a}-{n}-{level}-{cap}",
                attempt=1,
                max_tokens=cap,
                sha256=ds.tasks[n][level + "_sha256"],
                model=route["id"],
                route=route["provider"],
            )


def request(ds, job):
    body = dict(
        messages=[dict(role="user", content=ds.tasks[job["task"]][job["level"]])],
        model=job["model"],
        temperature=SETTINGS["temperature"],
        reasoning_effort=SETTINGS["reasoning_effort"],
        max_tokens=job["max_tokens"],
    )
    api = "https://api.tokenfactory.nebius.com/v1/chat/completions"
    if job["route"] != "nebius":
        api = "https://openrouter.ai/api/v1/chat/completions"
        body["provider"] = dict(
            only=[job["route"]], allow_fallbacks=False, require_parameters=True
        )
    return dict(**job, endpoint=api, body=body, status=MODELS[job["alias"]]["status"])


def costs(ds):
    history = list(dataset.observations())
    waves = dict((n, w) for w, n in audit.draw(ds.sample))
    for count in (500, 50, 100):
        for a, m in MODELS.items():
            rows = [
                r
                for r in history
                if r["alias"] == a
                and (count == 500 or waves.get(r["task"], 3) <= count // 50)
            ]
            require(len(rows) == count * 5, "incomplete cost base")
            sizes = [len(ds.tasks[r["task"]][r["level"]].encode()) for r in rows]
            old = sum(len(ds.old[r["task"], r["level"]].encode()) for r in rows)
            # Price the new, code-heavy instruction suffix at two bytes per token.
            inputs = (
                sum(int(r["prompt_tokens"]) for r in rows) + (sum(sizes) - old + 1) // 2
            )
            reserve = sum(sizes) + 1024 * len(rows)
            old_out = sum(int(r["completion_tokens"]) for r in rows)
            stops = sum(r["reason"] == "length" for r in rows)
            extra = stops * (CAPS[1] - CAPS[0])

            def price(inp, out):
                return round((inp * m["input"] + out * m["output"]) / 1e6, 6)

            yield dict(
                goals=count,
                model=a,
                status=m["status"],
                requests=len(rows) * 2,
                input_per_arm=inputs,
                output_16k=old_out,
                stops_16k=stops,
                output_32k_mid=old_out + extra // 2,
                usd_16k=price(inputs, old_out),
                usd_32k_mid=price(inputs, old_out + extra // 2),
                usd_no_extension=price(2 * inputs, 2 * old_out),
                usd_mid=price(2 * inputs, 2 * old_out + extra // 2),
                usd_full_extension=price(2 * inputs, 2 * old_out + extra),
                usd_all_max=price(2 * inputs, len(rows) * sum(CAPS)),
                usd_reserve=price(2 * reserve, len(rows) * sum(CAPS)),
                max_prompt_bytes=max(sizes),
            )


def plan(ds, out):
    out.mkdir(parents=True)
    manifest = dict(
        **PROTOCOL,
        plan=ds.plan,
        state="candidate-no-inference",
        goals=500,
        prompts=2500,
        requests=25000,
        reuse=0,
    )
    expected = {(a, n, level, b) for a in MODELS for n, level in ds.keys for b in CAPS}
    schedule = list(jobs(ds))
    require(
        len(schedule) == len({j["id"] for j in schedule}) == 25000
        and {(j["alias"], j["task"], j["level"], j["max_tokens"]) for j in schedule}
        == expected,
        "bad schedule",
    )
    manifest["schedule_sha256"] = write_lines(out / "schedule.jsonl", schedule)
    manifest["prompts_sha256"] = write_lines(
        out / "prompts.jsonl", (ds.prompt(*k) for k in ds.keys)
    )
    audit.write_csv(out / "costs.csv", costs(ds))
    checklist = list(audit.checklist(ds.sample))
    for wave in (1, 2):
        rows = [r for r in checklist if r["wave"] == wave]
        audit.write_csv(out / f"review-{wave}.csv", rows)
        write_lines(
            out / f"blind-{wave}.jsonl",
            (ds.prompt(r["task"], r["level"]) for r in rows),
        )
    (out / "protocol.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print("Prepared", ds.plan, "No requests sent.")


def prediction(ds, job, row):
    fields = {
        "id",
        "request_sha256",
        "generation_id",
        "returned_model",
        "provider",
        "finish",
        "response",
        "prompt_tokens",
        "completion_tokens",
    }
    require(
        row.keys() == fields
        and row["id"] == job["id"]
        and row["request_sha256"] == stamp(request(ds, job)),
        "wrong request",
    )
    require(
        row["finish"] in ("stop", "length")
        and isinstance(row["response"], str)
        and isinstance(row["generation_id"], str)
        and row["generation_id"].strip(),
        "incomplete response",
    )
    require(
        row["provider"] == job["route"] and row["returned_model"] == job["model"],
        "route or model drift",
    )
    for field, limit in [
        ("completion_tokens", job["max_tokens"]),
        ("prompt_tokens", len(ds.tasks[job["task"]][job["level"]].encode()) + 1024),
    ]:
        require(type(row[field]) is int and 0 < row[field] <= limit, field)
    return dict(job, **row)


def predictions(ds, path):
    pending = {j["id"]: j for j in jobs(ds)}
    ids = set()
    saved = {}
    with path.open() as f:
        for line in f:
            r = json.loads(line, object_pairs_hook=scoring.unique)
            require(
                r["id"] in pending and r["generation_id"] not in ids,
                "duplicate or foreign response",
            )
            saved[r["id"]] = prediction(ds, pending.pop(r["id"]), r)
            ids.add(r["generation_id"])
    require(not pending, f"{len(pending)} missing responses")
    return saved


def receipt(row, reason, worker):
    require(
        isinstance(worker, str) and re.fullmatch("[0-9a-f]{64}", worker),
        "invalid worker digest",
    )
    early, _ = policy.prepare(row["response"], row["finish"])
    require(reason == early if early else reason in policy.REASONS, "invalid grade")
    return dict(
        id=row["id"],
        version=VERSION,
        plan=row["plan"],
        prediction_sha256=stamp(row),
        grader=ORIGIN,
        format_policy=FORMAT_POLICY,
        reason=reason,
        worker=worker,
    )


def read_scores(saved, path, partial=False):
    seen = {}
    with path.open() as f:
        for line in f:
            r = json.loads(line, object_pairs_hook=scoring.unique)
            i = r["id"]
            require(
                i in saved
                and i not in seen
                and r == receipt(saved[i], r["reason"], r["worker"]),
                "bad receipt",
            )
            seen[i] = r["reason"]
    require(partial or seen.keys() == saved.keys(), "missing grades")
    return seen


def grade(ds, saved, out, verify, resume, worker):
    seen = read_scores(saved, out, True) if resume else {}
    pending = [r for i, r in saved.items() if i not in seen]
    if pending:
        grader_controls.run(ds, verify)
    with out.open("a" if resume else "x") as f:
        for i in range(0, len(pending), 100):
            group = pending[i : i + 100]
            reasons = scoring.grade(ds, group, verify)
            for r, reason in zip(group, reasons, strict=True):
                print(encode(receipt(r, reason, worker)), file=f)
            f.flush()
    read_scores(saved, out)


def compare(ds, saved, grades):
    """Pair within goal. Use the same resampled goals for all models, policies and arms."""
    import numpy as np

    verdict = {
        (r["alias"], r["task"], r["level"], r["max_tokens"]): grades[i]
        for i, r in saved.items()
    }
    require(
        len(verdict)
        == len(saved)
        == len(grades)
        == len(ds.keys) * len(CAPS) * len(MODELS),
        "incomplete comparison",
    )
    draws = analysis.intervals(ds) if ds.full else ()
    for track in TRACKS:
        ix = [i for i, s in enumerate(ds.sample.values()) if s["track"] == track]
        names = [n for n, s in ds.sample.items() if s["track"] == track]
        w = np.array(
            [float(audit.weight(ds.sample[n])) if ds.full else 1.0 for n in names]
        )
        # goal x model x level x budget
        v = np.array(
            [
                [
                    [[verdict[a, n, level, b] for b in CAPS] for level in LEVELS]
                    for a in MODELS
                ]
                for n in names
            ]
        )
        hits, stops = (v == "accepted").astype(float), (v == "length").astype(float)
        delta = hits[..., 1] - hits[..., 0]
        diff = delta[:, :, 2] - delta[:, :, 1]
        changes = np.concatenate([delta, diff[:, :, None]], axis=2)
        bounds = {}
        for label, block in zip(("strata", "family"), draws):
            mass = block[:, ix] * w
            require(np.all(mass.sum(1) > 0), "empty bootstrap track")
            rates = (mass / mass.sum(1, keepdims=True)) @ changes.reshape(len(w), -1)
            bounds[label] = np.percentile(100 * rates, [2.5, 97.5], axis=0).reshape(
                2, len(MODELS), 6
            )

        def pct(x):
            return round(float(100 * np.average(x, weights=w)), 4)

        for m, a in enumerate(MODELS):
            for j, level in enumerate((*LEVELS, "L2_minus_L1")):
                x = hits[:, m, j] if j < 5 else hits[:, m, 2] - hits[:, m, 1]
                row = dict(
                    estimate="weighted" if ds.full else "pilot_raw",
                    track=track,
                    alias=a,
                    level=level,
                    goals=len(w),
                    pct_16k=pct(x[:, 0]),
                    pct_32k=pct(x[:, 1]),
                    delta_pp=pct(changes[:, m, j]),
                )
                for label, b in bounds.items():
                    row[label + "_lo"], row[label + "_hi"] = map(
                        float, b[:, m, j].round(4)
                    )
                if j < 5:
                    row.update(
                        gains=int((delta[:, m, j] == 1).sum()),
                        losses=int((delta[:, m, j] == -1).sum()),
                        length_16k=int(stops[:, m, j, 0].sum()),
                        length_32k=int(stops[:, m, j, 1].sum()),
                        length_delta_pp=pct(stops[:, m, j, 1] - stops[:, m, j, 0]),
                    )
                yield row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("DECEMBER-1.0.0.zip"))
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser(
        "controls", help="check synthetic cases without scoring any model"
    )
    check.add_argument(
        "--attached-daytona",
        action="store_true",
        help="also verify proof verdicts on an existing private free-credit CPU worker",
    )
    for name in ("plan", "requests", "impact", "grade", "compare", "replay"):
        p = sub.add_parser(name)
        p.add_argument("-o", type=Path, required=True)
        if name == "requests":
            p.add_argument("--model", choices=MODELS, required=True)
        if name in ("requests", "grade", "compare", "replay"):
            p.add_argument("--goals", type=int, choices=(50, 100, 500), default=500)
        if name == "impact":
            p.add_argument("adjudicated", type=Path)
        if name in ("grade", "compare", "replay"):
            p.add_argument("responses", type=Path)
        if name == "grade":
            p.add_argument("--attached-daytona", action="store_true", required=True)
            p.add_argument("--resume", action="store_true")
        if name in ("compare", "replay"):
            p.add_argument("scores", type=Path)
        if name == "replay":
            p.add_argument("second_scores", type=Path)
    args = parser.parse_args()
    ds = prepare(args.data)
    if args.command == "controls":
        if args.attached_daytona:
            from reference.daytona_worker import verify

            print(encode(grader_controls.run(ds, verify)))
        else:
            count = len(grader_controls.prepare(ds)["jobs"])
            print(
                f"Offline prechecks complete. {count} Lean jobs prepared but not run."
            )
        return
    select(ds, getattr(args, "goals", 500))
    if args.command == "plan":
        plan(ds, args.o)
    elif args.command == "requests":
        write_lines(
            args.o, (request(ds, j) for j in jobs(ds) if j["alias"] == args.model)
        )
    elif args.command == "impact":
        audit.write_csv(
            args.o, audit.impact(ds.sample, audit.table(args.adjudicated.read_bytes()))
        )
    else:
        saved = predictions(ds, args.responses)
        if args.command == "grade":
            import time
            from reference import daytona_worker as worker

            sandbox = worker.preflight(time.time())["sandbox_id"]

            def verify(data):
                require(
                    worker.preflight(time.time())["sandbox_id"] == sandbox,
                    "changed worker",
                )
                return worker.verify(data)

            grade(ds, saved, args.o, verify, args.resume, stamp(sandbox))
            return
        grades = read_scores(saved, args.scores)
        if args.command == "compare":
            audit.write_csv(args.o, compare(ds, saved, grades))
        else:
            second = read_scores(saved, args.second_scores)

            def workers(path):
                with path.open() as f:
                    return {json.loads(line)["worker"] for line in f}

            require(
                workers(args.scores).isdisjoint(workers(args.second_scores)),
                "workers overlap",
            )
            changes = {
                i: [grades[i], second[i]] for i in grades if grades[i] != second[i]
            }
            with args.o.open("x") as f:
                json.dump(
                    dict(total=len(saved), disagreements=len(changes), changes=changes),
                    f,
                )
            require(not changes, "unresolved replay disagreement")


if __name__ == "__main__":
    main()
