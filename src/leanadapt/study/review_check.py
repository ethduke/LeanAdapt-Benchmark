"""Reproduce the public reviewer evidence offline. No Lean, credentials or model access."""

import argparse
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import experiment as exp  # noqa: E402
import family_audit  # noqa: E402
import human_review  # noqa: E402
import replay_audit  # noqa: E402
from reference import analysis, dataset  # noqa: E402
from reference.dataset import require, sha  # noqa: E402


def verify_files(root):
    seen = set()
    for line in (root / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split("  ", 1)
        path = (root / name).resolve()
        require(
            path.is_relative_to(root.resolve()) and path not in seen,
            "invalid inventory entry",
        )
        require(sha(path.read_bytes()) == digest, "checksum mismatch: " + name)
        seen.add(path)
    require(
        all(
            (root / name).resolve() in seen
            for name in (
                "REVIEW.md",
                "review_check.py",
                "pairwise.csv",
                "protocol.json",
                "reference/assets/observations.csv.gz",
                "families/summary.json",
                "control_results.json",
                "replay.csv.gz",
                "review_sample.json",
            )
        ),
        "incomplete reviewer inventory",
    )


def saved_controls(ds, record):
    """Feed the saved Lean verdicts through the original host checks, offline."""

    def recorded(data):
        raw = json.dumps(data, sort_keys=True, ensure_ascii=False).encode()
        require(sha(raw) == record["payload_sha256"], "control input drift")
        return "\n".join(
            f"RESULT {i} {v}" for i, v in enumerate(record["observed_lean"])
        )

    result = exp.grader_controls.run(ds, recorded)
    require(all(record[k] == v for k, v in result.items()), "control record drift")
    require(
        record["prechecks"] + result["lean_jobs"] == result["cases"], "control count"
    )
    return result["cases"]


def historical(path):
    ds = dataset.Dataset(path)
    paired, usage = analysis.reproduce(ds, bootstrap=False)
    rows = {(r["alias"], r["task"], r["level"]): r for r in dataset.observations()}
    replay = replay_audit.check(ds)
    contrasts = list(exp.audit.contrasts(ds, rows, analysis.intervals(ds)))
    require(
        len(contrasts) == 150
        and family_audit.table(contrasts) == (HERE / "pairwise.csv").read_bytes(),
        "paired model comparisons differ",
    )
    uncertain = sum(
        all(r[k + "_lo"] <= 0 <= r[k + "_hi"] for k in ("strata", "family"))
        for r in contrasts
    )
    budgets = list(
        exp.audit.diagnostics(
            ds.sample,
            ds.protocol["models"],
            {k: r["reason"] for k, r in rows.items()},
            paired,
        )
    )
    primary = [r for r in budgets if r["contrast"] == "L2_L1"]
    require(len(primary) == 15, "incomplete primary contrasts")
    with zipfile.ZipFile(path) as z:
        credits = {
            r["name"]: r["source"] for r in exp.audit.table(z.read("ATTRIBUTION.csv"))
        }
    return dict(
        version=ds.protocol["benchmark_version"],
        goals=len(ds.sample),
        prompts=len(ds.keys),
        mathlib_goals=sum(
            credits[n] == "leanprover-community/mathlib4" for n in ds.sample
        ),
        predictions=len(rows),
        accepted=replay["total"]["accepted"],
        offline=replay["offline"],
        length_stops_by_model={r["model"]: r["length"] for r in usage},
        l1_to_l2_losses=sum(r["losses"] for r in primary),
        losses_ending_at_l2_cap=sum(r["losses_to_length"] for r in primary),
        paired_model_comparisons=len(contrasts),
        both_intervals_contain_zero=uncertain,
        recorded_replay_matches=replay["total"]["all_three_match"],
        leaderboard=replay["leaderboard"],
    )


def candidate(path):
    ds = exp.prepare(path)
    with TemporaryDirectory() as temp:
        out = Path(temp) / "plan"
        with redirect_stdout(io.StringIO()):
            exp.plan(ds, out)
        for name in ("protocol.json", "costs.csv"):
            require(
                (out / name).read_bytes() == (HERE / name).read_bytes(),
                "candidate drift: " + name,
            )
        for wave in (1, 2):
            blind = [
                json.loads(line)
                for line in (out / f"blind-{wave}.jsonl").read_bytes().splitlines()
            ]
            items = human_review.prompts(ds, wave)
            require(
                blind == [ds.prompt(r["task"], r["level"]) for r in items],
                "blind sample drift",
            )
    plan = json.loads((HERE / "protocol.json").read_bytes())
    audit = json.loads((HERE / "audit.json").read_bytes())
    require(
        plan["state"] == "candidate-no-inference"
        and audit["plan"] == ds.plan
        and audit["new_generations"] == 0
        and audit["human_review"] is False,
        "review status changed",
    )
    controls = saved_controls(
        ds, json.loads((HERE / "control_results.json").read_bytes())
    )
    return dict(
        version=plan["version"],
        state=plan["state"],
        planned_requests=plan["requests"],
        blocked_at_route_snapshot=[
            a for a, m in exp.MODELS.items() if m["status"] != "listed"
        ],
        recorded_control_matches=controls,
        human_judgments="pending",
    )


def check(path):
    verify_files(HERE)
    history = historical(path)
    files = family_audit.run(path)
    for name, raw in files.items():
        require(
            (HERE / "families" / name).read_bytes() == raw,
            "family audit drift: " + name,
        )
    families = json.loads(files["summary.json"])
    return dict(
        historical=history,
        rank_changes_after_omission={
            s: families[s]["ranks_changed"] for s in ("direct", "paths")
        },
        candidate=candidate(path),
        scope="Public offline checks only. No fresh grading, inference or human evaluation.",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("../DECEMBER-1.0.0.zip"))
    print(json.dumps(check(parser.parse_args().data), indent=2))
