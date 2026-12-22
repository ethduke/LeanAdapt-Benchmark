# LeanAdapt 1.0.1 · Corrected proof formatting

LeanAdapt now accepts a proof enclosed in one pair of backticks for every model. Rechecking the 12,500 saved answers identified 132 newly eligible responses, all from GLM 5.3 Flash. Lean accepted 43. GLM rose from 190 to 233 accepted answers out of 2,500. The other four models kept their scores. The full run now has **1,673 passes and 7,018 length stops**.

## Why this changes scoring

The task asks for a Lean proof body. The old parser accepted a bare proof and a Markdown code block, yet rejected the same term inside a single inline code span. For example, both `by rfl` and `` `by rfl` `` now send the same term to Lean. Whether it passes depends on the target and policy. A formatting preference had been affecting model comparisons.

The parser checks the raw 32,768-byte UTF-8 limit and requires a normal stop. After trimming surrounding whitespace, it recognizes a single pair only if it encloses the whole answer and contains no other backticks. The existing checks still reject empty terms, prohibited text and invalid proof syntax. The parser never searches prose for a solution, chooses between answers, repairs code or retries a model. Existing fenced-block handling is unchanged.

The original Lean 4.33.1, Mathlib revision, origin-v1 verifier, prompts, generation settings, weights and denominators are unchanged. All 25 controls matched. Of 132 regraded answers, 87 failed compilation, one used a blocked dependency and one violated the tactic policy. Eight other GLM format failures remain. The change was motivated by an inspection of existing outputs. Treat it as a retrospective scoring correction. No new responses were generated.

## Leaderboard changes

| Track and policy | GLM 1.0.0 | GLM 1.0.1 | Rank among five |
|---|---:|---:|---:|
| Full theorems L0 | 19.35% | 20.29% | 4 → 3 |
| Full theorems L1 | 17.66% | 20.48% | 4 → 2 |
| Proof steps L0 | 10.14% | 14.81% | 4 → 3 |

These are the three rankings that changed. Rates are weighted by subject within each track. DeepSeek still leads all 15 rankings. GLM remains third on each L2 track. Small rank differences may reflect sampling variation.

## Corrected primary results

Each cell gives L2 acceptance followed by the paired L2 minus L1 change in percentage points. L1 restricts automation. L2 also blocks designated helpers transitively. Each policy received a separate generation.

| Model | Full theorems · 109 | Steps · 229 | Reconstructions · 162 |
|---|---:|---:|---:|
| GPT-OSS 120B | 8.2% (-11.3 pp) | 10.9% (-12.2 pp) | 14.7% (-3.5 pp) |
| GLM 5.3 Flash | 6.4% (-14.1 pp) | 7.4% (-3.6 pp) | 10.6% (-0.5 pp) |
| Inkling 2 Mini | 2.6% (-15.2 pp) | 2.6% (-4.7 pp) | 1.2% (-2.3 pp) |
| Nemotron 3 Nano 30B | 1.9% (-12.0 pp) | 2.9% (-3.1 pp) | 1.9% (-0.6 pp) |
| DeepSeek V4.1 Flash 1214 | 27.7% (-21.2 pp) | 36.7% (-11.4 pp) | 37.1% (-9.4 pp) |

GLM gained 15 passes at L1 and three at L2. On reconstructions, its estimated change moved from +1.83 to −0.53 points. The corrected 95% interval spans −6.16 to +5.16 points, leaving the direction uncertain. Intervals measure goal sampling variability. One generation per cell cannot capture rerun variance. Length stops remain failures under the original 16,384-token budget.

## Reproduction and migration

Use the 1.0.1 wheel with the original `DECEMBER-1.0.0.zip`. Run `leanadapt check` beside the ZIP or install NumPy 1.26.4 and run `leanadapt reproduce -o results` for both 10,000-draw interval methods. The kit includes the updated observations, paired estimates, usage, a before-and-after leaderboard and counts of regraded verdicts. Raw model answers and reference proofs remain excluded.

New score records carry `format_policy=single-backtick-v1` alongside the unchanged Lean grader hash. Use fresh output paths. For previous submissions rerun evaluation on the original unedited predictions. Keep old scores with the 1.0.0 CLI. Do not merge, resume or relabel old score files as 1.0.1. Report both the LeanAdapt and DECEMBER versions.
