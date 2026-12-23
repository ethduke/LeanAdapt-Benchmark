"""Offline two-reader review of LeanAdapt 1.1.0 prompts and historical grading examples."""

import argparse
import json
import os
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import experiment as exp  # noqa: E402
from reference.dataset import require  # noqa: E402

LABELS = (
    "clear",
    "impossible",
    "false_positive",
    "false_negative",
    "construct",
    "unresolved",
)
SAMPLE = json.loads((HERE / "review_sample.json").read_bytes())


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=exp.scoring.unique)


def prompts(ds, wave):
    require(ds.plan == SAMPLE["plan"], "unexpected plan")
    rows = [r for r in exp.audit.checklist(ds.sample) if r["wave"] == wave]
    require(
        len(rows) == 250 and len({r["sha256"] for r in rows}) == 250, "sample coverage"
    )
    return [
        dict(
            task=r["task"],
            track=r["track"],
            level=r["level"],
            sha256=r["sha256"],
            prompt=ds.tasks[r["task"]][r["level"]],
        )
        for r in rows
    ]


def packet(wave, seat, phase, items, reviewer=""):
    body = dict(
        plan=SAMPLE["plan"],
        wave=wave,
        seat=seat,
        phase=phase,
        reviewer=reviewer,
        labels=LABELS,
        items=items,
    )
    return dict(body, packet=exp.stamp(body))


def render(out, data):
    # Embed JSON as inert text. Responses and reviewer notes are untrusted.
    template = (HERE / "review_form.html").read_text(encoding="utf-8")
    source = template.replace("__PACKET__", exp.encode(data).replace("<", r"\u003c"))
    name = f"wave-{data['wave']}-{data['phase']}-{data['seat']}.html"
    (out / name).write_text(source, encoding="utf-8")


def validate(data, reply):
    require(
        set(reply) == {"packet", "reviewer", "rows", "final"}
        and reply["final"] is True
        and reply["packet"] == data["packet"],
        "draft or wrong packet",
    )
    who = reply["reviewer"]
    require(
        isinstance(who, str)
        and re.fullmatch(r"[a-zA-Z0-9_-]{2,40}", who)
        and (not data["reviewer"] or data["reviewer"] == who),
        "reviewer mismatch",
    )
    require(
        isinstance(reply["rows"], list) and len(reply["rows"]) == len(data["items"]),
        "incomplete review",
    )
    for ref, row in zip(data["items"], reply["rows"], strict=True):
        require(
            set(row) == {"sha256", "finding", "evidence", "systemic"}
            and row["sha256"] == ref["sha256"]
            and row["finding"] in LABELS
            and type(row["systemic"]) is bool
            and isinstance(row["evidence"], str)
            and row["evidence"].strip(),
            "invalid finding or evidence",
        )
    return reply


def pair(packets, paths):
    replies = [validate(p, read(path)) for p, path in zip(packets, paths, strict=True)]
    require(
        len({r["reviewer"].casefold() for r in replies}) == 2, "reviewers must differ"
    )
    return replies


def agreement(replies):
    a, b = (r["rows"] for r in replies)
    return dict(
        total=len(a),
        same_label=sum(x["finding"] == y["finding"] for x, y in zip(a, b, strict=True)),
    )


def disputes(items, initial, replies):
    before_a, before_b = (r["rows"] for r in initial)
    a, b = (r["rows"] for r in replies)
    return [
        dict(item, blind_opinions=[p, q], opinions=[x, y])
        for item, p, q, x, y in zip(items, before_a, before_b, a, b, strict=True)
        if p["finding"] != q["finding"]
        or p["systemic"]
        or q["systemic"]
        or x["finding"] != y["finding"]
        or x["finding"] == "unresolved"
        or x["systemic"]
        or y["systemic"]
    ]


def resolve(ds, wave, reviews, third, prior):
    first, second = (r["rows"] for r in reviews)
    overrides = {r["sha256"]: r for r in third["rows"]} if third else {}
    rows = []
    if wave == 2:
        require(prior, "wave 2 needs the wave 1 report directory")
        summary = read(prior / "agreement.json")
        raw = (prior / "adjudicated.csv").read_bytes()
        require(
            summary["wave"] == 1
            and summary["plan"] == ds.plan
            and exp.sha(raw) == summary["adjudicated_sha256"],
            "wrong wave 1 report",
        )
        rows = exp.audit.table(raw)
        require(len(rows) == 250, "invalid first wave")
        list(exp.audit.impact(ds.sample, rows))
    for ref, x, y in zip(
        (r for r in exp.audit.checklist(ds.sample) if r["wave"] == wave),
        first,
        second,
        strict=True,
    ):
        decision = overrides.get(ref["sha256"], x)
        # Start with a fixed prefix so spreadsheet tools never evaluate free text.
        notes = "A: " + x["evidence"] + "\nB: " + y["evidence"]
        if ref["sha256"] in overrides:
            notes += "\nC: " + decision["evidence"]
        rows.append(
            dict(ref, wave=str(wave), finding=decision["finding"], evidence=notes)
        )
    return rows, list(exp.audit.impact(ds.sample, rows))


def advance(ds, args):
    items = prompts(ds, args.wave)
    blind = [packet(args.wave, s, "blind", items) for s in "AB"]
    out = args.output
    require(
        bool(args.blind) == bool(args.cases)
        and (not args.reviews or args.blind)
        and (not args.third or args.reviews)
        and (not args.prior or (args.wave == 2 and args.reviews)),
        "invalid stage",
    )
    if not args.blind:
        out.mkdir(parents=True)
        for p in blind:
            render(out, p)
        return "Blind forms prepared. No human judgments recorded."
    initial = pair(blind, args.blind)
    cases = read(args.cases)
    require(
        exp.stamp(cases) == SAMPLE["waves"][str(args.wave)]["cases_sha256"],
        "wrong case set",
    )
    items = [dict(item, cases=cases.get(item["sha256"], [])) for item in items]
    inspect = [
        packet(
            args.wave,
            s,
            "inspect",
            [
                dict(item, previous=row)
                for item, row in zip(items, r["rows"], strict=True)
            ],
            r["reviewer"],
        )
        for s, r in zip("AB", initial, strict=True)
    ]
    if not args.reviews:
        out.mkdir(parents=True)
        for p in inspect:
            render(out, p)
        return "Private inspection forms prepared. Keep assigned copies separate."
    reviews = pair(inspect, args.reviews)
    pending = disputes(items, initial, reviews)
    if pending and not args.third:
        out.mkdir(parents=True)
        render(out, packet(args.wave, "C", "adjudicate", pending))
        return (
            f"{len(pending)} rows need independent adjudication. No impact report yet."
        )
    third = None
    if args.third:
        require(pending, "no adjudication requested")
        third = validate(
            packet(args.wave, "C", "adjudicate", pending), read(args.third)
        )
        require(
            third["reviewer"].casefold()
            not in {r["reviewer"].casefold() for r in reviews},
            "adjudicator must differ",
        )
    rows, impact = resolve(ds, args.wave, reviews, third, args.prior)
    returns = initial + reviews + ([third] if third else [])
    summary = dict(
        plan=ds.plan,
        wave=args.wave,
        blind=agreement(initial),
        inspection=agreement(reviews),
        adjudicated=len(pending),
        response_hashes=[exp.stamp(r) for r in returns],
        systemic_flag=any(row["systemic"] for r in returns for row in r["rows"])
        or (args.wave == 2 and read(args.prior / "agreement.json")["systemic_flag"]),
        unresolved=sum(r["finding"] == "unresolved" for r in rows),
        expand=any(r["expand_sample"] for r in impact),
        at_least_20_pct=any(r["at_least_20_pct"] for r in impact),
    )
    out.mkdir(parents=True)
    exp.audit.write_csv(out / "adjudicated.csv", rows)
    summary["adjudicated_sha256"] = exp.sha((out / "adjudicated.csv").read_bytes())
    exp.audit.write_csv(out / "impact.csv", impact)
    (out / "agreement.json").write_text(json.dumps(summary, indent=2) + "\n")
    (out / "originals.json").write_text(exp.encode(returns) + "\n", encoding="utf-8")
    return "Review recorded. Inspect systemic flags, unresolved rows and impact before drawing conclusions."


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("../DECEMBER-1.0.0.zip"))
    parser.add_argument("--wave", type=int, choices=(1, 2), default=1)
    parser.add_argument("--blind", type=Path, nargs=2, metavar=("A", "B"))
    parser.add_argument("--cases", type=Path)
    parser.add_argument("--reviews", type=Path, nargs=2, metavar=("A", "B"))
    parser.add_argument("--third", type=Path)
    parser.add_argument("--prior", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()
    print(advance(exp.prepare(args.data), args))


if __name__ == "__main__":
    main()
