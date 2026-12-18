# LeanAdapt 1.0 and DECEMBER 1.0

LeanAdapt asks whether a model can prove the same mathematical claim when Lean restricts automation, forbids familiar helpers or limits the symbols available to the proof. DECEMBER provides the goals. Five matched prompts per goal let researchers compare policy changes without changing the statement.

## Choose a starting point

| Goal | Files |
|---|---|
| Inspect goals and attribution | `DECEMBER-1.0.0.zip` contains the dataset card, two JSONL splits, evaluation selections, source credits, notices and an offline integrity check. |
| Reproduce the five-model analysis | `LeanAdapt-1.0.0.zip` contains the CLI wheel, source, protocol, recorded outcomes, grader and setup instructions. Use it with the original DECEMBER ZIP. |
| Install only the command line tool | `leanadapt-1.0.0-py3-none-any.whl` installs without Lean or a model account. Use Python 3.12 and NumPy 1.26.4 for the full bootstrap. |
| Build the Python package | `leanadapt-1.0.0.tar.gz` contains the standalone sources. |
| Check integrity | `SHA256SUMS` covers the distribution files. Verify the files you use before running any code. |

For the quickest offline check, put the wheel and original dataset ZIP together in a fresh directory. Keep the dataset ZIP intact. A re-created ZIP can have different bytes even if the prompts are identical.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --no-index ./leanadapt-1.0.0-py3-none-any.whl
leanadapt check
leanadapt reproduce --points-only -o points
```

The full `leanadapt reproduce -o results` command also checks both bootstrap interval methods when the statistics dependency is installed. The runner never sends inference requests. Use the kit README for provider request templates, the prediction contract and isolated Lean grading.

## What the five models did

All five models had lower weighted acceptance on full theorems when the grader blocked designated helpers at L2. For DeepSeek V4.1 Flash 1214, the largest change, 32 goals changed from accepted to failed and nine changed from failed to accepted. Weighted acceptance fell from 48.9% to 27.7%. The change was −21.2 percentage points with a pointwise 95% interval of −30.9 to −11.5.

| Model | Full theorems · 109 | Steps · 229 | Reconstructions · 162 |
|---|---:|---:|---:|
| GPT-OSS 120B | 8.2% (-11.3 pp) | 10.9% (-12.2 pp) | 14.7% (-3.5 pp) |
| GLM 5.3 Flash | 6.4% (-11.3 pp) | 7.0% (-1.4 pp) | 9.3% (+1.8 pp) |
| Inkling 2 Mini | 2.6% (-15.2 pp) | 2.6% (-4.7 pp) | 1.2% (-2.3 pp) |
| Nemotron 3 Nano 30B | 1.9% (-12.0 pp) | 2.9% (-3.1 pp) | 1.9% (-0.6 pp) |
| DeepSeek V4.1 Flash 1214 | 27.7% (-21.2 pp) | 36.7% (-11.4 pp) | 37.1% (-9.4 pp) |

Each cell gives weighted L2 acceptance and, in parentheses, the paired change from L1 in percentage points. The tables in the kit cover L0–L4, gains, losses, uncertainty and sensitivity to retries. L0 permits the usual library and automation. L1 restricts automation. L2 also blocks selected dependencies transitively. L3 and L4 narrow direct references to successively smaller lists.

Each model received one attempt per goal and policy with a 16,384-token completion limit including reasoning. All 12,500 cells have outcomes. Of these, 1,630 were accepted and 7,018 exhausted the token budget. A length stop counts as a failed attempt. It does not establish that a short proof is impossible. The study measures the combined effects of instructions, generation and checking. A stricter prompt can also supply hints.

## Scope and limitations

* **Collection.** DECEMBER has 9,460 goals across 19 subjects and 47,300 prompts. The 8,510 screened goals and 950 flagged development goals are disjoint. The baseline is a subset of screened. The showcase is the first 100 baseline goals.
* **Sampling.** The 500-goal draw targeted 7,823 screened goals with source evidence available at sampling time. Within each track we weight by subject population divided by the number sampled. These estimates do not represent the entire collection. Overlap screening cannot rule out training exposure.
* **Uncertainty.** The primary intervals resample goals within 57 track-by-subject strata. A second analysis clusters 430 source families. Both preserve matched model and level outcomes. Neither captures variation across fresh generations or adjusts for multiple comparisons.
* **Reproduction.** The analysis uses recorded per-cell outcomes. Reference proofs, original model responses, private reviewer packets and credentials are excluded. Historical proof replay requires the original predictions. A fresh run may differ if providers or model revisions change.
* **Attribution.** LeanAdapt code uses Apache-2.0. DECEMBER has source-specific terms. Preserve its LICENSES.md, source and attribution ledgers, notices and modification statement. The project license does not relicense third-party material.

## Citation and corrections

Cite LeanAdapt contributors (2026), *LeanAdapt*, version 1.0.0, and *DECEMBER for LeanAdapt*, version 1.0.0. Each archive includes a CITATION.cff. For reproducibility, report the archive checksum, selected goals, policy, verifier hash, model revision, provider and budget.

For a disputed verdict, record the goal ID, level, prompt hash, grader fingerprint and a minimal diagnostic. Distinguish task eligibility, kernel validity, policy compliance and infrastructure failure. Corrections should retain the original verdict and document the evidence and affected versions.
