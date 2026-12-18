"""Recompute paired outcomes, including both prespecified bootstrap designs."""

import csv
from collections import Counter

from .dataset import GRADE, LEVELS, TRACKS, observations, require


def intervals(ds):
    try:
        import numpy as np
    except ImportError:
        raise ValueError("Install the stats extra for bootstrap intervals") from None
    sample = list(ds.sample.values())
    strata = np.array([r["track"] + "/" + r["subject"] for r in sample])
    rng = np.random.default_rng(12017)
    counts = np.zeros((10000, len(sample)), dtype=np.int16)
    for s in np.unique(strata):
        ix = np.flatnonzero(strata == s)
        n = len(ix)
        counts[:, ix] = rng.multinomial(n, np.full(n, 1 / n), 10000)
    # Original draws used lexical order of private family names. Keep only the public digest order.
    labels = ds.protocol["family_order"]
    index = {f: i for i, f in enumerate(labels)}
    k = len(index)
    idx = [index[r["family_id"]] for r in sample]
    clustered = rng.multinomial(k, np.full(k, 1 / k), 10000)[:, idx]
    return counts, clustered


def analyse(ds, models, bootstrap=False, clean=None):
    require(not bootstrap or ds.full, "intervals require the complete baseline")
    blocks = intervals(ds) if bootstrap else None
    sample = list(ds.sample.values())
    for t in TRACKS:
        ix = [j for j, r in enumerate(sample) if r["track"] == t]
        if not ix:
            continue
        subset = [sample[j] for j in ix]
        weights = [int(r["population"]) / int(r["sampled"]) if ds.full else 1 for r in subset]
        names = [r["name"] for r in subset]
        values = [
            [[int(rows[n, l]["reason"] == "accepted") for l in LEVELS] for rows in models.values()]
            for n in names
        ]
        if blocks is not None:
            import numpy as np

            def means(mult, ix=ix, weights=weights, values=values):
                w = mult[:, ix] * np.asarray(weights, dtype=float)
                w /= w.sum(axis=1, keepdims=True)
                return (w @ np.asarray(values, dtype=float).reshape(len(ix), -1)).reshape(
                    len(mult), len(models), 5
                ) * 100

            draws = [means(b) for b in blocks]
        for i, (model, rows) in enumerate(models.items()):
            row = {
                "track": t,
                "model": model,
                "goals": len(ix),
                "target": round(sum(weights)) if ds.full else "",
                "families": len({r["family_id"] for r in subset}),
                "singleton_strata": sum(
                    n == 1 for n in Counter(r["subject"] for r in subset).values()
                ),
            }
            rates = []
            for j, l in enumerate(LEVELS):
                hits = [v[i][j] for v in values]
                rates.append(100 * sum(x * w for x, w in zip(hits, weights)) / sum(weights))
                row["hits_" + l] = sum(hits)
                row[("weighted_" if ds.full else "raw_") + l] = round(rates[-1], 4)
            for hi, lo in ((2, 1), (4, 2)):
                k = f"L{hi}_L{lo}"
                diff = [v[i][hi] - v[i][lo] for v in values]
                row[k + "_gains"] = diff.count(1)
                row[k + "_losses"] = diff.count(-1)
                row[k + "_pp"] = round(rates[hi] - rates[lo], 4)
                if blocks is not None:
                    for label, draw in zip(("strata", "family"), draws):
                        bounds = np.percentile(draw[:, i, hi] - draw[:, i, lo], [2.5, 97.5])
                        row[k + "_" + label + "_lo"], row[k + "_" + label + "_hi"] = map(
                            float, bounds.round(4)
                        )
            if clean is not None:
                for hi, lo in ((2, 1), (4, 2)):
                    k = f"L{hi}_L{lo}_without_transport"
                    keep = [
                        j
                        for j, n in enumerate(names)
                        if all(clean[model, n, LEVELS[l]] for l in (hi, lo))
                    ]
                    row[k + "_n"] = len(keep)
                    row[k + "_pp"] = round(
                        100
                        * sum(weights[j] * (values[j][i][hi] - values[j][i][lo]) for j in keep)
                        / sum(weights[j] for j in keep),
                        4,
                    )
            yield row


def usage(name, model, records):
    c = Counter(r["reason"] for r in records)

    def total(k):
        return sum(int(r[k]) for r in records)

    tok = total("completion_tokens")
    q = {
        "model": name,
        "provider": model["provider"],
        "responses": len(records),
        "reused": total("smoke"),
        "transport_retries": total("transport_retries"),
        "overload_rejections": total("overload_rejections"),
        "input_tokens": total("prompt_tokens"),
        "output_tokens": tok,
        "all_saved_usd": round(sum(float(r["cost_usd"]) for r in records), 7),
        "new_saved_usd": round(sum(float(r["cost_usd"]) for r in records if r["smoke"] == "0"), 7),
        "per_million_output": round(1e6 * c["accepted"] / tok, 3),
        "accepted": c["accepted"],
        "length": c["length"],
        "format": c["format"],
        "compile_parse": c["compile"] + c["parse"],
        "policy": c["tactic"] + c["blocked"] + c["allowlist"],
    }
    q["other"] = len(records) - sum(list(q.values())[-5:])
    return q


def check_table(rows, filename):
    with (GRADE / filename).open(encoding="utf-8") as f:
        expected = list(csv.DictReader(f))
    for a, b in zip(rows, expected, strict=True):
        for k, v in a.items():
            require(
                str(v) == b[k] or isinstance(v, float) and abs(v - float(b[k])) < 1e-7,
                f"{filename} mismatch {a['model']} {k} {v} vs {b[k]}",
            )


def reproduce(ds, bootstrap):
    models = ds.protocol["models"]
    rows = {m["name"]: {} for m in models.values()}
    clean = {}
    for i, r in enumerate(observations()):
        n, l = r["task"], r["level"]
        key = models[r["alias"]]["name"]
        require(
            int(r["index"]) == i
            and ds.keys[i // 25 * 5][0] == n
            and (n, l) not in rows[key]
            and ds.sample[n][l + "_sha256"] == r["sha256"],
            "observation mismatch",
        )
        rows[key][n, l] = r
        clean[key, n, l] = int(r["transport_retries"]) + int(r["overload_rejections"]) == 0
    require(all(x.keys() == set(ds.keys) for x in rows.values()), "incomplete schedule")
    comparisons = list(analyse(ds, rows, bootstrap, clean))
    uses = [
        usage(name, m, list(rows[name].values())) for m in models.values() for name in [m["name"]]
    ]
    check_table(uses, "usage.csv")
    check_table(comparisons, "paired.csv")
    return comparisons, uses
