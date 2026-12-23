# LeanAdapt · Evidence for an Epoch review

**Review target** — [LeanAdapt 1.0.1](https://github.com/ethduke/LeanAdapt-Benchmark/releases/tag/v1.0.1) on DECEMBER 1.0.0. The published comparison measures single-attempt Lean proof success under fixed constraints. The [1.1.0 study](README.md) changes the instructions and proposes a matched budget experiment. It has no new model results.

This guide is a maintainer assessment using [Epoch’s rubric v1.1](https://epoch.ai/data/benchmark-reviews-documentation/methodology), updated December 7, 2026. [Epoch](https://epoch.ai/data/benchmark-reviews-documentation) determines its own access level and verdict. Independent human judgments are pending. **Blind reviewers should receive only their assigned form** before seeing results or this guide.

## Reproduce the evidence

Extract `LeanAdapt-1.1.0.zip` and place the unchanged [DECEMBER-1.0.0.zip](https://github.com/ethduke/LeanAdapt-Benchmark/releases/download/v1.1.0/DECEMBER-1.0.0.zip) beside the extracted directory. From inside its `src/leanadapt/study` directory, use Python 3.12 with NumPy 1.26.4 installed.

```sh
python3 -IB review_check.py --data ../../../../DECEMBER-1.0.0.zip
```

The [checker](review_check.py) checks the packaged hashes and dataset pin, reconstructs the statistics, checks saved verdicts and regenerates the study plan in a temporary directory. It exits on a mismatch. No network, credentials, model calls or Lean installation are needed. A successful run should report the following.

| Historical evidence | Expected result |
|---|---|
| 500 goals × 5 levels × 5 models | 12,500 responses, 1,673 accepted |
| Host decisions | 7,018 length stops and 14 format rejections |
| Two recorded Lean passes | 5,468 exact matches across both passes and the archive |
| Weighted leaderboard | 75 scores per pass, zero changed scores or ranks |
| Model comparisons | 150 paired differences, 40 intervals include zero under both resampling designs |
| Study plan | 37 recorded control outcomes checked, 25,000 requests planned, no inference |

The kit includes reduced observations, scorer source and recorded verdicts. Raw answers, private proof witnesses, identities and worker logs are excluded. Fresh regrading of a disputed historical answer requires authorized access to the original input. Request a minimal case with task, level, prompt digest, grader version, finish reason and diagnostics. A successful offline check establishes internal consistency only.

## 1 · What can a reviewer inspect?

The 500 sampled goals comprise 109 full theorems, 229 proof steps and 162 library reconstructions. They target the earlier 7,823 eligible goals across 57 track and subject strata. DECEMBER contains 9,460 public goals. Each level changes the policy on the same statement. L1 restricts automation, L2 additionally bans selected dependencies transitively, and L3 and L4 narrow direct references. The primary contrast is L2 minus L1 within each track. An observed drop can reflect generation or truncation as well as the ban.

| Evidence | Location in the extracted files |
|---|---|
| Sample, exact prompts, screening and provenance | Inside DECEMBER, inspect `splits/baseline.csv`, `data/screened.jsonl.gz`, `screening.csv` and `ATTRIBUTION.csv` |
| Original requests and toolchain | `reference/dataset.py` and `reference/assets/protocol.json` |
| Parser, proof rules and worker isolation | `reference/answer_format.py`, `reference/policy.py`, `reference/assets/GradeOrigin.lean`, `reference/scoring.py` and `reference/daytona_worker.py` |
| Decisions and estimates | Under `reference/assets/`, inspect `observations.csv.gz`, `leaderboard.csv`, `paired.csv` and `usage.csv`. Use `pairwise.csv` at the kit root for differences between models. |
| Revised instructions, routes and budgets | [Runner](experiment.py), [study protocol](protocol.json), [route snapshot](routes.json) and [costs](costs.csv) |

### Historical inference settings

One user message, no evaluator system prompt, history, tools, Lean feedback or repair. Temperature 0, high reasoning requested, 16,384 completion tokens including reasoning. The first complete response counted, including length stops. No per-proof generation deadline was supplied. New client connection/read timeouts were 20/720 seconds and earlier smoke requests used 12/600 seconds. Batch latency per answer is unknown. The sample includes 400 matching smoke responses and 12,100 new ones.

| Model | Historical route | Length stops out of 2,500 |
|---|---|---:|
| GPT-OSS 120B | Nebius | 992 (39.7%) |
| GLM 5.3 Flash | Nebius | 1,641 (65.6%) |
| Inkling 2 Mini | OpenRouter, Chutes FP4 | 2,018 (80.7%) |
| Nemotron 3 Nano 30B | Nebius | 1,441 (57.6%) |
| DeepSeek V4.1 Flash 1214 | OpenRouter Batch, Sail Research FP4 | 926 (37.0%) |

The two OpenRouter routes disabled fallback. There were 112 Inkling transport retries and 23 GLM overload rejections. Inspect the paired table’s sensitivity columns. Provider-side templates and effective reasoning allocation remain uncertain. Historical grading used Lean 4.33.1, pinned Mathlib, origin-v1, private Daytona CPU workers with 4 vCPUs, 8 GiB RAM and 10 GiB disk, and one Lean thread per process. Per-batch limits were 300 CPU seconds and 340 wall seconds.

## 2 · Issues that could affect a verdict

| Epoch concern | Evidence and remaining decision |
|---|---|
| Scoring defects | [Controls](control_results.json) check 14 accepted proofs and 23 expected rejections. Check impossible prompts, false rejections, false acceptances and shortcuts that defeat the claimed skill. Complete independent [human review](README.md) and resolve systemic issues. |
| Comparability | Version 1.0.1 applied one Markdown rule to every model and recovered 43 GLM passes from 132 newly eligible answers. [Both replays](replay_results.json) reproduced all 132 decisions. A deterministic defect could repeat. Keep new prompts and new generations on a separate version. |
| Elicitation | 56.1% of responses hit the cap. Of 289 L1 passes lost at L2, 123 ended at the L2 cap. This does not establish how many would pass with more tokens. Test the same revised instructions at both budgets. |
| Model-specific advantage | Shared request settings leave differences in serving, tokenization and effective compute. Verify exact revisions, context capacity, route parity, reasoning support and returned usage. The [route snapshot](routes.json) marks the original Nemotron ID as unlisted. Hold the study until the route is resolved and costs are authorized. |

Epoch’s default scoring threshold concerns defects affecting at least 20% of inspected possible score weight or corruption at scale. Length-stop frequency alone is a different measure. For large benchmarks Epoch samples 50 tasks, stratifying where applicable, and expands to 100 near 15–25% observed error. LeanAdapt’s [sample](review_sample.json) uses 50 matched goals across five levels, two independent readers and a third for disputes. These forms examine study prompts with historical examples in a second pass. Keep findings about each version separate. A review of the published instructions must use the original prompt text.

## 3 · Quality evidence to strengthen

- **Uncertainty.** Subject weights equal population divided by sample count. Both 10,000-draw designs preserve matched goals. The [family audit](families/README.md) found stable ranks under two omission checks. These intervals measure goal sampling. There was one generation per cell. Epoch recommends at least five independent runs per model for run-level error bars.
- **Exposure and transfer.** All 500 baseline goals are public, including 404 from Mathlib. The kit contains no baseline reference proofs. The fraction of solutions public elsewhere and actual training exposure are unknown. See [limitations](LIMITATIONS.md). Reserve unseen families and test realistic library repairs before claiming transfer.
- **Human completion and range.** Assess qualified humans on a representative sample with the same observations, tools, limits and attempts. Reviewing validity is a separate activity. The theoretical range is 0–100%. Empirical floors and ceilings remain unknown.

The proposed five-model budget comparison is a way to investigate resource constraints. Epoch does not prescribe these exact token caps. Compare fresh 16,384 and 32,768 token runs within the study. Comparing the old leaderboard to the new 32K arm would mix changes in budget, instructions and DeepSeek serving mode. The [planning estimate](README.md#inference-estimate) is $130.10 at the midpoint and $249.40 in reserve for one full paired study. Reprice before approval. The estimate excludes repeat studies, retries, grading and human labor.
