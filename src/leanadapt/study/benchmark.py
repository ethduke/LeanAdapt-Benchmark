"""Offline review companion for LeanAdapt 1.0.x. Read only the two public ZIPs."""

import argparse
import csv
import gzip
import hashlib
import io
import json
import re
import zipfile
from fractions import Fraction
from pathlib import Path

KIT = "f0f547267e18429ea9841bb726a0ad647c97999a32a2d86b9a4e8dadbdf3b745"
KITS = {
    "1.0.0": KIT,
    "1.0.1": "b9384abb9972f608634405c71db468fe8fccf2e68ecae27f80781406d03b94bb",
}
DATA = "c696324486aec9449d3d821ad09b474eabbcc45374c08db3474c9164a4205561"
LEVELS = ("L0", "L1", "L2", "L3", "L4")
# Proportional allocation of 50 of the 500 goals, by largest remainder.
QUOTAS = {"full": 11, "step": 23, "reconstruction": 16}
SEED = "LeanAdapt-1.0.0-review-1"
DRAFT = "LeanAdapt-1.1.0-draft.1"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def archive(path, expected):
    data = path.read_bytes()
    require(
        hashlib.sha256(data).hexdigest() == expected, f"Expected original {path.name}"
    )
    return zipfile.ZipFile(io.BytesIO(data))


def table(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))


def validate_prompt(task, row):
    name = task["name"]
    for level in LEVELS:
        require(
            digest(task[level]) == row[level + "_sha256"] == task[level + "_sha256"],
            name,
        )
    source = task["L0"].partition("\n\nimport Mathlib\n")[2]
    require(source.endswith(task["statement"] + " :="), name)
    require(
        all(
            task[policy_level].partition("\n\nimport Mathlib\n")[2] == source
            for policy_level in LEVELS
        ),
        name,
    )
    ban = "Forbidden even indirectly: " + ", ".join(task["blocked"]) + "."
    head, sep, tail = task["L1"].partition("\n\nimport Mathlib\n")
    require(task["blocked"] and task["L2"] == head + "\n" + ban + sep + tail, name)
    prefix = (
        head
        + "\n"
        + ban
        + "\nThe elaborated proof may directly reference only these constants: "
    )
    allowed = {}
    for level in ("L3", "L4"):
        instructions = task[level].partition(sep)[0]
        require(instructions.startswith(prefix) and instructions.endswith("."), name)
        allowed[level] = set(instructions[len(prefix) : -1].split(", "))
        require(
            "" not in allowed[level] and allowed[level].isdisjoint(task["blocked"]),
            name,
        )
    require(allowed["L4"] < allowed["L3"], name)


def load(folder, version="1.0.0"):
    require(version in KITS, "Unknown LeanAdapt release")
    with archive(folder / "DECEMBER-1.0.0.zip", DATA) as z:
        sample = {r["name"]: r for r in table(z.read("splits/baseline.csv"))}
        tasks = {}
        with (
            z.open("data/screened.jsonl.gz") as raw,
            gzip.GzipFile(fileobj=raw) as stream,
        ):
            for task in map(json.loads, stream):
                name = task["name"]
                if name in sample:
                    validate_prompt(task, sample[name])
                    tasks[name] = task
        require(
            len(sample) == 500 and tasks.keys() == sample.keys(), "Incomplete baseline"
        )
    with archive(folder / f"LeanAdapt-{version}.zip", KITS[version]) as z:
        base = f"LeanAdapt-{version}/src/leanadapt/"
        assets = base + "assets/"
        models = json.loads(z.read(assets + "protocol.json"))["models"]
        observed = table(gzip.decompress(z.read(assets + "observations.csv.gz")))
        published = table(z.read(assets + "paired.csv"))
        grader = z.read(assets + "GradeOrigin.lean").decode()
        policy = z.read(base + "policy.py").decode()
    cells = {}
    for r in observed:
        m, n, policy_level = key = r["alias"], r["task"], r["level"]
        require(
            m in models and n in sample and policy_level in LEVELS and key not in cells,
            key,
        )
        require(sample[n][policy_level + "_sha256"] == r["sha256"], key)
        cells[key] = r["reason"]
    require(len(cells) == 12500, "Incomplete schedule")
    return sample, tasks, models, cells, published, grader, policy


def weight(row):
    return Fraction(int(row["population"]), int(row["sampled"]))


def change(weights, up, down):
    delta = sum(w * ((n in up) - (n in down)) for n, w in weights.items())
    return float(100 * delta / sum(weights.values()))


def contrasts(ds, rows, blocks):
    """Sample goals together across models and levels. Fixed ranks use observed scores."""
    from itertools import combinations

    import numpy as np

    models = list(ds.protocol["models"])
    for track in QUOTAS:
        ix = [i for i, r in enumerate(ds.sample.values()) if r["track"] == track]
        names = [n for n, r in ds.sample.items() if r["track"] == track]
        w = np.array([float(weight(ds.sample[n])) for n in names])
        hits = np.array(
            [
                [
                    [rows[a, n, level]["reason"] == "accepted" for a in models]
                    for level in LEVELS
                ]
                for n in names
            ],
            dtype=float,
        )
        rates = 100 * np.average(hits, axis=0, weights=w)
        samples = {}
        for method, block in zip(("strata", "family"), blocks, strict=True):
            mass = block[:, ix] * w
            require(np.all(mass.sum(1) > 0), "empty bootstrap")
            samples[method] = (
                (mass / mass.sum(1, keepdims=True)) @ hits.reshape(len(w), -1)
            ).reshape(-1, *rates.shape) * 100
        for j, level in enumerate(LEVELS):
            order = sorted(range(len(models)), key=lambda i: -rates[j, i])
            for i, k in combinations(order, 2):
                pair = hits[:, j, i] - hits[:, j, k]
                row = dict(
                    track=track,
                    level=level,
                    model_a=models[i],
                    model_b=models[k],
                    goals=len(w),
                    a_only=int((pair > 0).sum()),
                    b_only=int((pair < 0).sum()),
                    a_pct=round(rates[j, i], 4),
                    b_pct=round(rates[j, k], 4),
                    gap_pp=round(rates[j, i] - rates[j, k], 4),
                )
                for method, sample in samples.items():
                    diff = sample[:, j, i] - sample[:, j, k]
                    lo, hi = np.percentile(diff, [2.5, 97.5])
                    row[method + "_lo"], row[method + "_hi"] = (
                        round(lo, 4),
                        round(hi, 4),
                    )
                yield row


def diagnostics(sample, models, cells, published):
    """Partition each signed contrast by whether the failed side hit the cap."""
    for ref in published:
        track = ref["track"]
        alias = next(a for a, model in models.items() if model["name"] == ref["model"])
        weights = {n: weight(r) for n, r in sample.items() if r["track"] == track}
        for low, high in (("L1", "L2"), ("L2", "L4")):
            pairs = {n: (cells[alias, n, low], cells[alias, n, high]) for n in weights}
            gains = {
                n for n, (a, b) in pairs.items() if a != "accepted" and b == "accepted"
            }
            losses = {
                n for n, (a, b) in pairs.items() if a == "accepted" and b != "accepted"
            }
            cap_gains = {n for n in gains if pairs[n][0] == "length"}
            cap_losses = {n for n in losses if pairs[n][1] == "length"}

            key = high + "_" + low
            total = change(weights, gains, losses)
            cap = change(weights, cap_gains, cap_losses)
            require(
                len(gains) == int(ref[key + "_gains"])
                and len(losses) == int(ref[key + "_losses"])
                and round(total, 4) == float(ref[key + "_pp"]),
                (alias, track, key),
            )
            yield {
                "track": track,
                "model": alias,
                "contrast": key,
                "goals": len(pairs),
                "length_lower": sum(a == "length" for a, b in pairs.values()),
                "length_higher": sum(b == "length" for a, b in pairs.values()),
                "gains": len(gains),
                "losses": len(losses),
                "gains_from_length": len(cap_gains),
                "losses_to_length": len(cap_losses),
                "weighted_pp": round(total, 4),
                "length_pairs_pp": round(cap, 4),
                "other_pairs_pp": round(total - cap, 4),
            }


def draw(sample):
    """Freeze both waves without consulting model outcomes or probe labels."""
    for track, quota in QUOTAS.items():
        names = (n for n, row in sample.items() if row["track"] == track)
        ranked = sorted(names, key=lambda n: digest(SEED + "/" + n))
        for i, name in enumerate(ranked[: 2 * quota]):
            yield 1 + i // quota, name


def checklist(sample):
    for wave, name in sorted(draw(sample)):
        for level in LEVELS:
            yield {
                "wave": wave,
                "task": name,
                "track": sample[name]["track"],
                "level": level,
                "sha256": sample[name][level + "_sha256"],
                "finding": "",
                "evidence": "",
            }


def impact(sample, rows):
    """Summarize adjudicated potential impact separately for each reported rate."""
    expected = list(checklist(sample))
    require(len(rows) in (250, 500), "Supply exactly wave 1 or both waves")
    results = {}
    for r, ref in zip(rows, expected):
        key = r["task"], r["level"]
        require(
            r.keys() == ref.keys()
            and all(
                str(ref[k]) == r[k] for k in ref if k not in ("finding", "evidence")
            ),
            key,
        )
        require(
            r["finding"]
            in {
                "clear",
                "impossible",
                "false_positive",
                "false_negative",
                "construct",
                "unresolved",
            }
            and (r["evidence"] or "").strip(),
            key,
        )
        results[key] = r["finding"]
    # Raw rates trigger additional inspection only. Never aggregate track scores.
    expand = False
    for level in LEVELS:
        findings = [
            f for (n, policy_level), f in results.items() if policy_level == level
        ]
        defects = sum(f not in {"clear", "unresolved"} for f in findings)
        if defects * 100 <= 25 * len(findings) and (
            defects + findings.count("unresolved")
        ) * 100 >= 15 * len(findings):
            expand = True
    summary = []
    for track in QUOTAS:
        names = [
            n
            for n, policy_level in results
            if policy_level == "L0" and sample[n]["track"] == track
        ]
        for level in LEVELS:
            total = sum(weight(sample[n]) for n in names)
            unknown = sum(
                weight(sample[n]) for n in names if results[n, level] == "unresolved"
            )
            affected = sum(
                weight(sample[n])
                for n in names
                if results[n, level] not in {"clear", "unresolved"}
            )
            if (
                100 * affected <= 25 * total
                and 100 * (affected + unknown) >= 15 * total
            ):
                expand = True
            summary.append(
                {
                    "track": track,
                    "level": level,
                    "inspected": len(names),
                    "affected_pct": round(float(100 * affected / total), 3),
                    "unresolved_pct": round(float(100 * unknown / total), 3),
                    "at_least_20_pct": 100 * affected >= 20 * total,
                }
            )
    for row in summary:
        yield dict(row, expand_sample=len(rows) == 250 and expand)


def preview(task, level, grader, policy):
    """Draft instructions derived from the frozen sources. Never use as v1 input."""

    def heads(group):
        return re.search(r"let " + group + r' := "([^"]+)"', grader)[1]

    allowed = heads("manual") + " <;>"
    if level == "L0":
        allowed += " " + heads("auto")
    pattern = re.search(r"BAD = re.compile\(r'(.+)'\)", policy)[1]
    rules = (
        "The raw answer must fit in 32768 UTF-8 bytes. Return a nonempty proof term. "
        "Do not start it with :=, theorem_ or number_theory_. "
        "The following Python regex rejects matches even inside comments: "
        + pattern
        + "\n"
        "Permitted tactic heads (space separated): " + allowed + "\n"
        "Only propext, Quot.sound and Classical.choice may occur as axioms. "
        "The Lean heartbeat setting is 800000.\n"
    )
    if level != "L0":
        rules += (
            "Tactic expansions are checked too. A listed tactic can still fail if it "
            "expands to disallowed steps. Prefer direct proof terms.\n"
        )
    first, _, rest = task[level].partition("\n")
    return first + "\n" + rules + rest


def write_csv(path, rows):
    rows = list(rows)
    with path.open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "archives", type=Path, help="Directory with the benchmark and DECEMBER ZIPs"
    )
    parser.add_argument("--version", choices=KITS, default="1.0.0")
    parser.add_argument("output", type=Path, help="New output directory")
    parser.add_argument(
        "--review", type=Path, help="Completed checklist in original order"
    )
    parser.add_argument(
        "--preview",
        action="store_true",
        help="Also export draft prompts for inspection",
    )
    args = parser.parse_args()
    sample, tasks, models, cells, published, grader, policy = load(
        args.archives, args.version
    )
    budget = list(diagnostics(sample, models, cells, published))
    if args.review:
        report = list(impact(sample, table(args.review.read_bytes())))
    out = args.output
    out.mkdir(parents=True)
    write_csv(out / "budget.csv", budget)
    write_csv(out / "checklist.csv", checklist(sample))
    if args.review:
        write_csv(out / "impact.csv", report)
    for wave in (1, 2):
        with (out / f"wave{wave}.jsonl").open("x", encoding="utf-8") as f:
            for r in checklist(sample):
                if r["wave"] == wave:
                    r["prompt"] = tasks[r["task"]][r["level"]]
                    print(json.dumps(r, ensure_ascii=False), file=f)
    if args.preview:
        with (out / "draft.jsonl").open("x", encoding="utf-8") as f:
            for n in sample:
                for policy_level in LEVELS:
                    text = preview(tasks[n], policy_level, grader, policy)
                    print(
                        json.dumps(
                            {
                                "version": DRAFT,
                                "task": n,
                                "level": policy_level,
                                "prompt": text,
                                "sha256": digest(text),
                            },
                            ensure_ascii=False,
                        ),
                        file=f,
                    )
    print(
        "Checked 500 matched goals, 12500 observations and 30 contrasts. No proof grading."
    )


if __name__ == "__main__":
    main()
