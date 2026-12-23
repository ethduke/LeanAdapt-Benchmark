"""Offline surface-similarity audit of public DECEMBER goals and leaderboard sensitivity."""

import argparse
from collections import Counter, defaultdict
import csv
from difflib import SequenceMatcher
import gzip
import io
import json
from pathlib import Path
import re
import sys
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from reference import dataset  # noqa: E402
from reference.dataset import require  # noqa: E402

MIN_TOKENS = 16


def normalize(statement):
    """Adapt the DECEMBER v0.6/v0.9 declaration heuristic."""
    kind, _, s = statement.split(" ", 2)
    require(kind == "theorem" and s.strip(), "unexpected declaration")
    s = re.sub(r"^:\s*∀\s+((?:[({⦃\[][^,]+[)}⦄\]])\s*),", r"\1 :", s, count=1)
    levels = {}
    s = re.sub(
        r"\b(Type|Sort)\s+([uvw](?:_?\d+)?)\b",
        lambda m: m[1] + " " + levels.setdefault(m[2], "univ" + str(len(levels))),
        s,
    )
    local = {}
    for m in re.finditer(r"[(⦃{\[∀∃]\s*([\w'\s]+?)\s*:", s):
        for v in m[1].split():
            local.setdefault(v, "@" + str(len(local)))
    s = s.translate(str.maketrans("{⦃}⦄", "(())"))
    tokens = re.findall(r"[\w']+|[^\s]", s)
    return tuple(
        local.get(v, v) if not i or tokens[i - 1] != "." else v
        for i, v in enumerate(tokens)
    )


def shingles(tokens):
    return set(zip(tokens, tokens[1:], tokens[2:], tokens[3:]))


def compare(a, b, ga, gb):
    if a == b:
        return ("normalized", 1.0, 1.0, 1.0)
    if min(len(a), len(b)) < MIN_TOKENS:
        return None
    if 2 * min(len(ga), len(gb)) < max(len(ga), len(gb)):
        return None
    common = len(ga & gb)
    union = len(ga) + len(gb) - common
    if 2 * common < union:
        return None
    lower, similarity = sorted(
        SequenceMatcher(None, x, y, autojunk=False).ratio() for x, y in ((a, b), (b, a))
    )
    if similarity < 0.85:
        return None
    tier = "strict" if 100 * common >= 68 * union and similarity >= 0.90 else "broader"
    return tier, round(common / union, 6), round(similarity, 6), round(lower, 6)


def matches(tokens):
    """Complete prefix join for Jaccard >= 1/2. Index rare shingles first."""
    grams = {n: shingles(t) for n, t in tokens.items() if len(t) >= MIN_TOKENS}
    freq = Counter(g for group in grams.values() for g in group)
    index = defaultdict(list)
    short = defaultdict(list)
    for n in sorted(tokens):
        if n not in grams:
            for m in short[tokens[n]]:
                yield m, n, "normalized", 1.0, 1.0, 1.0
            short[tokens[n]].append(n)
            continue
        # An eligible intersection contains at least ceil(size/2) members of each
        # set. Its first element must appear in both prefixes under a shared order.
        group = grams[n]
        prefix = sorted(group, key=lambda g: (freq[g], g))[: len(group) // 2 + 1]
        candidates = set()
        for g in prefix:
            candidates.update(index[g])
            index[g].append(n)
        for m in sorted(candidates):
            result = compare(tokens[m], tokens[n], grams[m], group)
            if result:
                yield m, n, *result


def load(path):
    ds = dataset.Dataset(path)
    tokens, meta = {}, {}
    with zipfile.ZipFile(path) as z:
        for split, size in (("screened", 8510), ("other_dev", 950)):
            with (
                z.open(f"data/{split}.jsonl.gz") as raw,
                gzip.GzipFile(fileobj=raw) as f,
            ):
                for line in f:
                    r = json.loads(line)
                    n = r["name"]
                    require(
                        n not in tokens and r["split"] == split,
                        "duplicate or misplaced goal",
                    )
                    tokens[n] = normalize(r["statement"])
                    meta[n] = dict(
                        split=split, track=r["track"], blocked=set(r["blocked"])
                    )
            require(
                sum(x["split"] == split for x in meta.values()) == size,
                "split coverage",
            )
    require(
        len(ds.sample) == 500 and ds.sample.keys() <= meta.keys(), "baseline coverage"
    )
    return ds, tokens, meta


def components(names, edges):
    """Return stable component IDs, including singletons and transitive links."""
    parent = {n: n for n in names}

    def root(n):
        while parent[n] != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n

    for a, b in edges:
        x, y = root(a), root(b)
        parent[max(x, y)] = min(x, y)
    return {n: root(n) for n in parent}


def group(ds, tokens, meta):
    pairs = []
    baseline = ds.sample
    direct = set()
    touched = set()
    for a, b, tier, jaccard, similarity, lower in matches(tokens):
        members = {a, b}.intersection(baseline)
        touched.update(members)
        if len(members) == 2:
            direct.update(members)
        pairs.append(
            dict(
                a=a,
                b=b,
                tier=tier,
                jaccard=jaccard,
                similarity=similarity,
                min_similarity=lower,
                split_a=meta[a]["split"],
                split_b=meta[b]["split"],
                track_a=meta[a]["track"],
                track_b=meta[b]["track"],
                shared_block=bool(meta[a]["blocked"] & meta[b]["blocked"]),
                baseline_count=len(members),
                same_family=(
                    baseline[a]["family_id"] == baseline[b]["family_id"]
                    if len(members) == 2
                    else ""
                ),
            )
        )
    surface = components(tokens, ((p["a"], p["b"]) for p in pairs))
    for p in pairs:
        p["component"] = surface[p["a"]]
    sizes = Counter(surface.values())
    sampled_sizes = Counter(surface[n] for n in baseline)
    # Project full-archive components onto the baseline, then join source families.
    edges = []
    anchors = {}
    for n, r in baseline.items():
        for key in (("surface", surface[n]), ("source", r["family_id"])):
            edges.append((n, anchors.setdefault(key, n)))
    merged = components(baseline, edges)
    cohort = [
        dict(
            task=n,
            track=r["track"],
            subject=r["subject"],
            source_family=r["family_id"],
            surface=surface[n],
            archive_size=sizes[surface[n]],
            baseline_size=sampled_sizes[surface[n]],
            direct_baseline_match=n in direct,
            combined=merged[n],
        )
        for n, r in sorted(baseline.items())
    ]
    counts = Counter((p["tier"], p["baseline_count"]) for p in pairs)
    summary = dict(
        archive_goals=len(tokens),
        possible_pairs=len(tokens) * (len(tokens) - 1) // 2,
        baseline_goals=len(baseline),
        short_goals=sum(len(t) < MIN_TOKENS for t in tokens.values()),
        pair_counts={
            k: dict(
                outside=counts[k, 0],
                one_baseline=counts[k, 1],
                both_baseline=counts[k, 2],
            )
            for k in ("normalized", "strict", "broader")
        },
        screened_strict_pairs=sum(
            p["tier"] != "broader" and p["split_a"] == p["split_b"] == "screened"
            for p in pairs
        ),
        archive_linked_goals=sum(v for v in sizes.values() if v > 1),
        archive_multi_goal_components=sum(v > 1 for v in sizes.values()),
        largest_component=max(sizes.values()),
        baseline_touched=len(touched),
        baseline_direct=len(direct),
        baseline_linked_including_paths=sum(v for v in sampled_sizes.values() if v > 1),
        baseline_same_source_pairs=sum(p["same_family"] is True for p in pairs),
        original_families=len({r["family_id"] for r in baseline.values()}),
        combined_families=len(set(merged.values())),
    )
    return pairs, cohort, summary


def sensitivity(ds, cohort):
    from reference import analysis
    from types import SimpleNamespace

    models = ds.protocol["models"]
    outcomes = {m["name"]: {} for m in models.values()}
    for r in dataset.observations():
        cell = r["task"], r["level"]
        table = outcomes[models[r["alias"]]["name"]]
        require(
            cell not in table
            and r["sha256"] == ds.sample[cell[0]][cell[1] + "_sha256"],
            "bad observation",
        )
        table[cell] = r
    require(
        all(t.keys() == set(ds.keys) for t in outcomes.values()), "outcome coverage"
    )

    def calculate(sample, bootstrap=False, order=None):
        frame = SimpleNamespace(
            full=True, sample=sample, protocol=dict(family_order=order)
        )
        return {
            (r["track"], r["model"]): r
            for r in analysis.analyse(frame, outcomes, bootstrap=bootstrap)
        }

    original = calculate(ds.sample, True, ds.protocol["family_order"])
    analysis.check_table(list(original.values()), "paired.csv")
    combined = {r["task"]: r["combined"] for r in cohort}
    augmented = {n: dict(r, family_id=combined[n]) for n, r in ds.sample.items()}
    linked = calculate(augmented, True, sorted(set(combined.values())))
    # Recompute within-track subject weights for each omission. Recover the original
    # subject population shares by recalculating the number sampled per cell.
    omissions = {
        "direct": {r["task"] for r in cohort if r["direct_baseline_match"]},
        "paths": {r["task"] for r in cohort if r["baseline_size"] > 1},
    }
    scores = []
    gaps = {}
    with (dataset.GRADE / "leaderboard.csv").open() as f:
        board = {(r["track"], r["model"], r["level"]): r for r in csv.DictReader(f)}
    for scenario, remove in omissions.items():
        subset = calculate(reweight(ds.sample, remove))
        for (track, model), r in original.items():
            new = subset[track, model]
            alt = linked[track, model]
            for level in dataset.LEVELS:
                key = "weighted_" + level
                ref = board[track, model, level]
                require(
                    r[key] == alt[key] == float(ref["new_pct"]),
                    "historical score drift",
                )
                rank = 1 + sum(subset[track, m][key] > new[key] for m in outcomes)
                scores.append(
                    dict(
                        scenario=scenario,
                        track=track,
                        level=level,
                        model=model,
                        goals=r["goals"],
                        retained=new["goals"],
                        original_pct=r[key],
                        retained_pct=new[key],
                        delta_pp=round(new[key] - r[key], 4),
                        original_rank=int(ref["new_rank"]),
                        retained_rank=rank,
                    )
                )
            if scenario == "direct":
                gaps[track, model] = dict(
                    track=track,
                    model=model,
                    original_pp=r["L2_L1_pp"],
                    source_families=r["families"],
                    combined_families=alt["families"],
                    source_lo=r["L2_L1_family_lo"],
                    source_hi=r["L2_L1_family_hi"],
                    combined_lo=alt["L2_L1_family_lo"],
                    combined_hi=alt["L2_L1_family_hi"],
                )
            gap = gaps[track, model]
            gap[scenario + "_pp"] = new["L2_L1_pp"]
            gap[scenario + "_delta_pp"] = round(new["L2_L1_pp"] - r["L2_L1_pp"], 4)
    require(
        len(board) == 75 and len(scores) == 150 and len(gaps) == 15,
        "incomplete comparison",
    )
    return scores, list(gaps.values())


def reweight(sample, remove):
    def stratum(r):
        return r["track"], r["subject"]

    remaining = Counter(stratum(r) for n, r in sample.items() if n not in remove)
    require(
        remaining.keys() == {stratum(r) for r in sample.values()},
        "omission empties a stratum",
    )
    return {
        n: dict(r, sampled=remaining[stratum(r)])
        for n, r in sample.items()
        if n not in remove
    }


def table(rows):
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode()


def run(path):
    ds, tokens, meta = load(path)
    pairs, cohort, summary = group(ds, tokens, meta)
    scores, gaps = sensitivity(ds, cohort)
    summary.update(
        dataset=dataset.ARCHIVE,
        leaderboard_version="1.0.1",
        audit_sha256=dataset.sha(Path(__file__).read_bytes()),
        short_statements="normalized equality only",
        min_tokens=MIN_TOKENS,
        bootstrap_draws=10000,
        bootstrap_seed=12017,
        intervals_changing_zero_inclusion=sum(
            (r["source_lo"] <= 0 <= r["source_hi"])
            != (r["combined_lo"] <= 0 <= r["combined_hi"])
            for r in gaps
        ),
    )
    for scenario in ("direct", "paths"):
        chosen = [r for r in scores if r["scenario"] == scenario]
        summary[scenario] = dict(
            retained_by_track={
                t: next(r["retained"] for r in chosen if r["track"] == t)
                for t in dataset.TRACKS
            },
            ranks_changed=sum(r["original_rank"] != r["retained_rank"] for r in chosen),
            max_absolute_score_delta_pp=max(abs(r["delta_pp"]) for r in chosen),
            max_absolute_gap_delta_pp=max(abs(r[scenario + "_delta_pp"]) for r in gaps),
        )
    files = {
        name + ".csv": table(data)
        for name, data in (
            ("pairs", pairs),
            ("baseline", cohort),
            ("scores", scores),
            ("gaps", gaps),
        )
    }
    summary["files"] = {n: dataset.sha(raw) for n, raw in files.items()}
    files["summary.json"] = (json.dumps(summary, indent=2) + "\n").encode()
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("../DECEMBER-1.0.0.zip"))
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="write to a new directory instead of checking the bundled report",
    )
    args = parser.parse_args()
    files = run(args.data)
    if args.output:
        args.output.mkdir(parents=True)
        for name, raw in files.items():
            (args.output / name).write_bytes(raw)
    else:
        for name, raw in files.items():
            require(
                (HERE / "families" / name).read_bytes() == raw,
                "report mismatch: " + name,
            )
    print(files["summary.json"].decode(), end="")


if __name__ == "__main__":
    main()
