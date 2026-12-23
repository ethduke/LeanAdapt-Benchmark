"""Single-attempt, single-model files with strict hash matching and resume."""

import json
import re
from collections import Counter

from .answer_format import FORMAT_POLICY
from .dataset import ORIGIN, require, sha
from .policy import REASONS, parse_results, payload, prepare


def score(row, reason):
    raw = json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return {k: row[k] for k in ("task", "level", "attempt", "sha256", "model")} | {
        "prediction_sha256": sha(raw.encode()),
        "reason": reason,
        "grader": ORIGIN,
        "format_policy": FORMAT_POLICY,
    }


def unique(fields):
    require(len(dict(fields)) == len(fields), "duplicate field")
    return dict(fields)


def read(path, ds, scored=False, partial=False):
    rows = {}
    models = set()
    fields = {"task", "level", "attempt", "sha256", "model"}
    fields.update({"prediction_sha256", "reason", "grader", "format_policy"} if scored else {"finish", "response"})
    with path.open(encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            r = json.loads(line, object_pairs_hook=unique)
            err = f"invalid row {i} in {path.name}"
            require(
                type(r) is dict
                and set(r) == fields
                and type(r["attempt"]) is int
                and r["attempt"] == 1,
                err,
            )
            require(all(isinstance(v, str) for k, v in r.items() if k != "attempt"), err)
            n, l = r["task"], r["level"]
            require(
                n in ds.sample
                and l in ("L0", "L1", "L2", "L3", "L4")
                and r["sha256"] == ds.sample[n][l + "_sha256"]
                and (n, l) not in rows,
                err,
            )
            require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:/+-]{0,199}", r["model"]), err)
            models.add(r["model"])
            if scored:
                require(
                    r["grader"] == ORIGIN
                    and r["format_policy"] == FORMAT_POLICY
                    and r["reason"] in REASONS | {"length", "format"}
                    and re.fullmatch("[0-9a-f]{64}", r["prediction_sha256"]),
                    err,
                )
            else:
                require(r["finish"] in ("stop", "length"), err)
                r["response"].encode()
            rows[n, l] = r
    require(len(models) <= 1, "mixed model IDs")
    require(
        partial or rows.keys() == set(ds.keys), f"expected {len(ds.keys)} cells, found {len(rows)}"
    )
    return rows


def grade(ds, rows, verify):
    active = []
    reasons = []
    for r in rows:
        reason, body = prepare(r["response"], r["finish"])
        reasons.append(reason)
        if not reason:
            active.append(dict(r, response=body))
    if active:
        live = iter(parse_results(verify(payload(ds, active)), len(active)))
        reasons = [r or next(live) for r in reasons]
    return reasons


def controls(ds, verify):
    """Independent fixtures with no DECEMBER answer material."""
    from types import SimpleNamespace

    task = {
        "namespace": "Control",
        "context": "",
        "statement": "theorem probe (a b : Nat) : a + b = b + a",
        "blocked": ["Nat.add_comm"],
    }
    fixture = SimpleNamespace(
        pin=ds.pin, grader=ds.grader, tasks={"probe": task}, allowed=lambda t, l: []
    )
    rows = [
        {
            "task": "probe",
            "level": f"L{i}",
            "response": "Nat.add_comm a b" if i != 3 else "by simp",
            "finish": "stop",
        }
        for i in range(5)
    ]
    require(
        grade(fixture, rows, verify) == ["accepted", "accepted", "blocked", "tactic", "blocked"],
        "origin-v1 control failure",
    )


def evaluate(ds, rows, path, resume, batch_size, verify):
    require(1 <= batch_size <= 500, "batch size must be 1..500")
    done = read(path, ds, True, True) if resume else {}
    for k, old in done.items():
        require(old == score(rows[k], old["reason"]), f"changed prediction {k}")
    pending = [rows[k] for k in ds.keys if k not in done]
    checked = False
    with path.open("a" if resume else "x", encoding="utf-8") as out:
        for i in range(0, len(pending), batch_size):
            chunk = pending[i : i + batch_size]
            if not checked and any(not prepare(r["response"], r["finish"])[0] for r in chunk):
                controls(ds, verify)
                checked = True
            verdicts = grade(ds, chunk, verify)
            for r, reason in zip(chunk, verdicts, strict=True):
                print(json.dumps(score(r, reason)), file=out)
            out.flush()
    result = read(path, ds, True)
    print(dict(Counter(r["reason"] for r in result.values())))
