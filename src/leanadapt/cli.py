"""Public, offline-first LeanAdapt runner."""

import argparse
import csv
import json
import os
import sys
import zipfile
from pathlib import Path

from . import __version__
from .analysis import analyse, reproduce
from .dataset import TRACKS, Dataset, assets
from .scoring import evaluate, read


def table(path, rows):
    with path.open("x", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def show(rows):
    print(
        "Track            Model                         L0     L1     L2     L3     L4   L2-L1 pp  L4-L2 pp"
    )
    for r in rows:
        prefix = "weighted_" if r["target"] else "raw_"
        rates = "".join(f"{r[prefix + 'L' + str(i)]:7.2f}" for i in range(5))
        print(f"{r['track']:16} {r['model']:26} {rates} {r['L2_L1_pp']:9.2f} {r['L4_L2_pp']:9.2f}")


def parser():
    ap = argparse.ArgumentParser(description="LeanAdapt · DECEMBER 500 · origin-v1")
    ap.add_argument("--version", action="version", version=__version__)
    ap.add_argument("--data", type=Path, default=Path("DECEMBER-1.0.0.zip"), help="frozen DECEMBER 1.0.0 ZIP")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", help="verify assets and recompute historical point estimates")
    sub.add_parser("protocol", help="print generation settings and routes")
    p = sub.add_parser("reproduce", help="recompute five-model tables without inference or Lean")
    p.add_argument("--points-only", action="store_true", help="omit the NumPy bootstrap")
    p.add_argument(
        "-o", type=Path, required=True, help="new directory for paired.csv and usage.csv"
    )
    for cmd, helptext in [
        ("export", "write proof-free JSONL"),
        ("requests", "write provider request templates offline"),
        ("validate", "check a prediction file"),
        ("evaluate", "grade predictions on an attached Daytona sandbox"),
        ("report", "summarize a complete score file"),
    ]:
        p = sub.add_parser(cmd, help=helptext)
        p.add_argument("--split", choices=("baseline", "showcase"), default="baseline")
        p.add_argument("--track", choices=TRACKS)
        p.add_argument("--limit", type=int, help="first N goals after filtering")
        if cmd == "requests":
            p.add_argument("--model", choices=("gpt", "glm", "ink", "nano", "deep"), required=True)
        if cmd in ("report", "validate", "evaluate"):
            p.add_argument("file", type=Path)
        if cmd == "report":
            p.add_argument("--intervals", action="store_true")
        if cmd == "evaluate":
            p.add_argument("--resume", action="store_true")
            p.add_argument("--batch-size", type=int, default=100)
        if cmd != "validate":
            p.add_argument("-o", type=Path, required=cmd != "report")
    return ap


def run(a):
    if a.cmd == "protocol":
        print(json.dumps({k: v for k, v in assets().items() if k != "family_order"}, indent=2))
        return
    if a.cmd in ("check", "reproduce"):
        ds = Dataset(a.data)
        bootstrap = a.cmd == "reproduce" and not a.points_only
        pairs, usage = reproduce(ds, bootstrap)
        print(
            "Matched 12,500 observations, 15 paired rows and 5 usage rows.",
            "Both bootstrap intervals verified." if bootstrap else "Point estimates only.",
        )
        if a.cmd == "reproduce":
            a.o.mkdir()
            table(a.o / "paired.csv", pairs)
            table(a.o / "usage.csv", usage)
            show(pairs)
        return
    ds = Dataset(a.data, a.split, a.track, a.limit)
    if a.cmd in ("export", "requests"):
        items = ds.requests(a.model) if a.cmd == "requests" else (ds.prompt(*k) for k in ds.keys)
        with a.o.open("x", encoding="utf-8") as out:
            for item in items:
                print(json.dumps(item, ensure_ascii=False), file=out)
        print(f"Wrote {len(ds.keys)} rows. No requests sent.")
        return
    rows = read(a.file, ds, scored=a.cmd == "report")
    if a.cmd == "report":
        model = next(iter(rows.values()))["model"]
        summary = list(analyse(ds, {model: rows}, a.intervals))
        print("Weighted baseline" if ds.full else "Unweighted subset", len(rows), "attempts")
        show(summary)
        if a.o:
            table(a.o, summary)
    elif a.cmd == "evaluate":
        from .daytona_worker import verify

        evaluate(ds, rows, a.o, a.resume, a.batch_size, verify)
    else:
        print(f"Validated {len(rows)} predictions.")


def main():
    args = parser().parse_args()
    previous = os.umask(0o077)
    try:
        run(args)
    except (ValueError, OSError, RuntimeError, zipfile.BadZipFile) as e:
        print(f"leanadapt: {e}", file=sys.stderr)
        return 2
    finally:
        os.umask(previous)
    return 0
