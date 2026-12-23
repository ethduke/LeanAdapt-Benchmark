# Evaluation limits and contamination risk

These counts describe LeanAdapt 1.0.1 on DECEMBER 1.0.0. The 1.1.0 study is pending.

## Public exposure

All 500 goals and 2,500 original prompts are public. Mathlib is the source for 404 of 500 goals (80.8%). The release includes no baseline reference proofs or raw model answers. Similar problems or proofs may be available elsewhere. The fraction of solutions available elsewhere is unknown.

## Training exposure is unknown

We do not know which statements or proofs appeared in any model’s training data. Source overlap alone cannot establish memorization. The proposed 1.1.0 comparison reuses these public goals with revised instructions. Its results cannot establish performance on unseen theorem families.

The [family audit](families/README.md) checks repeated statement patterns within DECEMBER. Different conclusions can share long assumptions, and equivalent goals can look different. Similarity flags support review of sampling dependence. They cannot establish training exposure or mathematical equivalence.

## Token budget

Each model had one attempt per goal and level with 16,384 completion tokens including reasoning. 7,018 of 12,500 attempts (56.1%) reached the cap and counted as failures. The effect of a larger budget remains unmeasured. A drop when helpers are banned can reflect independent generation, prompt wording or truncation.

## What the scores support

The rates measure success under the specified Lean rules and model routes. Each track uses subject weights for the original screened population. The source and truncation counts are raw. Paired intervals reflect goal sampling. They omit variation across new model runs. Human completion under the same constraints and transfer to real library repairs remain untested.

| Track | Goals from Mathlib | Attempts reaching the cap |
|---|---:|---:|
| Full theorems | 20 / 109 (18.3%) | 1,667 / 2,725 (61.2%) |
| Proof steps | 223 / 229 (97.4%) | 3,265 / 5,725 (57.0%) |
| Reconstructions | 161 / 162 (99.4%) | 2,086 / 4,050 (51.5%) |

The denominators differ because each goal has five models and five levels. See the [release assets](https://github.com/ethduke/LeanAdapt-Benchmark/releases/tag/v1.0.1). Join `splits/baseline.csv` to `ATTRIBUTION.csv` by goal name and count `leanprover-community/mathlib4` as the source. Count `length` in the kit’s `observations.csv.gz` by track.
