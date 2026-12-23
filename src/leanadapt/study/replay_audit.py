"""Reconcile the two historical replay passes against bundled 1.0.1 observations offline."""

import argparse
from collections import Counter
import csv
import gzip
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from reference import analysis, dataset, policy  # noqa: E402
from reference.dataset import require, sha  # noqa: E402


def differences(first, second):
    require(first.keys() == second.keys(), "unmatched replay")
    changes = Counter((first[i], second[i]) for i in first if first[i] != second[i])
    return dict(
        compared=len(first),
        reason_changes=sum(changes.values()),
        lost_passes=sum(n for (a, b), n in changes.items() if a == "accepted"),
        gained_passes=sum(n for (a, b), n in changes.items() if b == "accepted"),
        transitions={f"{a} -> {b}": n for (a, b), n in sorted(changes.items())},
    )


def leaderboard(ds, original, replay):
    """Restore offline rejections, then rerun the reference weighted estimator."""
    names = {a: r["name"] for a, r in ds.protocol["models"].items()}
    models = {name: {} for name in names.values()}
    for r in original:
        reason = (
            r["reason"]
            if r["reason"] in ("format", "length")
            else replay[int(r["index"])]
        )
        models[names[r["alias"]]][r["task"], r["level"]] = {"reason": reason}
    require(
        all(model.keys() == set(ds.keys) for model in models.values()), "score coverage"
    )
    rates = {
        (r["track"], level, r["model"]): r["weighted_" + level]
        for r in analysis.analyse(ds, models)
        for level in dataset.LEVELS
    }
    with (dataset.GRADE / "leaderboard.csv").open(encoding="utf-8", newline="") as f:
        published = {(r["track"], r["level"], r["model"]): r for r in csv.DictReader(f)}
    require(
        rates.keys() == published.keys() and len(rates) == 75, "leaderboard coverage"
    )
    gaps = [abs(rates[k] - float(published[k]["new_pct"])) for k in rates]
    ranks = {
        (t, level, m): 1 + sum(rates[t, level, other] > v for other in models)
        for (t, level, m), v in rates.items()
    }
    return dict(
        scores=len(rates),
        changed_scores=sum(g > 0 for g in gaps),
        largest_absolute_change_pp=round(max(gaps), 4),
        changed_ranks=sum(ranks[k] != int(published[k]["new_rank"]) for k in rates),
    )


def summarize(path, ds=None):
    dataset.assets()
    original = list(dataset.observations())
    host = Counter(r["reason"] for r in original if r["reason"] in ("format", "length"))
    rows = {int(r["index"]): r for r in original if r["reason"] in policy.REASONS}
    require(
        len(original) == 12500 and len(rows) == 5468 and sum(host.values()) == 7032,
        "archive coverage",
    )
    baseline = {i: r["reason"] for i, r in rows.items()}
    first, second, corrected = {}, {}, set()
    with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
        reader = csv.reader(f, strict=True)
        require(
            next(reader, None) == ["index", "replay_a", "replay_b", "glm_correction"],
            "replay columns",
        )
        for key, a, b, fix in reader:
            i = int(key)
            require(
                str(i) == key and i in rows and i not in first, "invalid replay index"
            )
            require(a in policy.REASONS and b in policy.REASONS, "invalid verdict")
            require(fix in ("0", "1"), "invalid correction flag")
            if fix == "1":
                require(rows[i]["alias"] == "glm", "unexpected correction")
                corrected.add(i)
            first[i], second[i] = a, b
    require(len(first) == len(rows) and len(corrected) == 132, "incomplete replay")
    corrected_reasons = Counter(baseline[i] for i in corrected)
    with (dataset.GRADE / "outcomes.csv").open(encoding="utf-8", newline="") as f:
        outcomes = list(csv.DictReader(f))
    require(
        sum(int(r["regraded"]) for r in outcomes) == len(corrected)
        and all(
            sum(int(r[reason]) for r in outcomes) == corrected_reasons[reason]
            for reason in ("accepted", "blocked", "compile", "tactic")
        ),
        "GLM correction outcomes disagree",
    )

    def group(indices):
        return dict(
            eligible=len(indices),
            accepted=sum(baseline[i] == "accepted" for i in indices),
            all_three_match=sum(baseline[i] == first[i] == second[i] for i in indices),
        )

    result = dict(
        archive="1.0.1",
        dataset=dataset.ARCHIVE,
        grader=dataset.ORIGIN,
        mathlib=dataset.PIN,
        file_sha256=sha(path.read_bytes()),
        predictions=len(original),
        offline=dict(host),
        total=group(rows),
        corrected_glm=group(corrected),
        corrected_glm_reasons=dict(corrected_reasons),
        by_model={
            alias: group([i for i, r in rows.items() if r["alias"] == alias])
            for alias in sorted({r["alias"] for r in rows.values()})
        },
        archived_reasons=dict(Counter(baseline.values())),
        archive_to_a=differences(baseline, first),
        archive_to_b=differences(baseline, second),
        a_to_b=differences(first, second),
    )
    if ds is not None:
        result["leaderboard"] = {
            "A": leaderboard(ds, original, first),
            "B": leaderboard(ds, original, second),
        }
    return result


def check(ds=None):
    record = json.loads((HERE / "replay_results.json").read_bytes())
    result = summarize(HERE / "replay.csv.gz", ds)
    if ds is None:
        record["comparison"].pop("leaderboard")
    require(result == record["comparison"], "replay record mismatch")
    evidence = record["verification"]
    controls = json.loads((HERE / "control_results.json").read_bytes())
    sessions = evidence["worker_seconds_including_cleanup"]
    require(
        evidence["backend"] == "daytona-free"
        and evidence["controls_sha256"]
        == controls["controls_sha256"]
        == sha((HERE / "grader_controls.py").read_bytes())
        and evidence["controls_per_worker"] == controls["cases"]
        and evidence["lean"] == controls["lean"]
        and evidence["new_generations"] == 0
        and evidence["removal_confirmed"] is True
        and set(sessions) == {"A", "B"}
        and all(sessions.values())
        and all(0 < t < 1200 for times in sessions.values() for t in times)
        and sum(map(len, sessions.values())) == evidence["workers"]
        and 0 <= evidence["identical_compressed_logs"] <= evidence["batches_per_pass"]
        and evidence["batch_size"] == 120
        and evidence["batches_per_pass"] == (result["total"]["eligible"] + 119) // 120,
        "inconsistent replay metadata",
    )
    require(
        result["total"]["all_three_match"] == result["total"]["eligible"],
        "review replay disagreement",
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data", type=Path, help="also recompute all weighted scores and ranks"
    )
    args = parser.parse_args()
    print(
        json.dumps(check(dataset.Dataset(args.data) if args.data else None), indent=2)
    )
