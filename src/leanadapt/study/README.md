# LeanAdapt 1.1.0 · Matched budget study

**[Start with the Epoch reviewer guide](REVIEW.md)** for a one-command offline check, the 1.0.1 evidence and the outstanding 1.1.0 questions.

**The study has no new model results.** The original Nemotron route is unavailable in the catalog checked on December 23, 2026 UTC. Hold both arms until all five exact models can be served and the inference budget has been authorized. Never silently substitute another Nano variant. The [1.0.1 leaderboard](https://huggingface.co/spaces/ethduke/LeanAdapt) remains current.

[Evaluation limits and contamination risk](LIMITATIONS.md) covers the public goals, unknown training exposure and constraints on interpreting the 1.0.1 scores.

The [near-duplicate audit](families/README.md) flagged six pairs within the 500 scored goals under a broader similarity rule. Omitting the 12 goals, or 22 including indirect links, preserved every model rank. Individual scores moved by up to 1.53 percentage points. These retrospective checks leave the benchmark and the planned study unchanged.

## Study design

The question is how doubling the completion budget affects the ability to prove a statement when a helper is blocked. The primary statistic for each model and track is the 32K minus 16K change in the L2 minus L1 acceptance gap. A positive value means the gap moved in the direction of better relative L2 performance. Also report acceptance, raw gains and losses, length stops and the weighted change in length stops for every level. A length stop counts as failure. Keep all eligible pairs. A budget increase may help either policy.

* Keep the 500 goals from DECEMBER 1.0.0, including 109 full theorems, 229 proof steps and 162 reconstructions. Generate one fresh answer at each of L0–L4 for every model at 16,384 and 32,768 completion tokens. This yields 12,500 pairs. Old answers only inform cost estimates and checks.
* Pair requests in a deterministic order with the first budget chosen by a hash of the model, goal, level and version. Use the same user message, model, serving route, temperature zero, high reasoning effort and no tools. Change only `max_tokens`. Reasoning tokens count toward the budget. Use standard chat completions for both arms, including DeepSeek, which historically used batch inference.
* Use the full sample's original population-to-sample weights by subject within track. Bootstrap the entire paired contrast with the same draws across arms and levels. Report pointwise 95% intervals from 10,000 draws within strata and 10,000 resamples of source families. These intervals measure sampling uncertainty. They do not measure variation across independent generations. Avoid declaring an overall winner by pooling tracks or treating overlapping intervals as a test.
* The optional 50- and 100-goal pilots use the same blind sample as the audit. Report raw descriptive rates only. The first wave includes 11 full theorems, 23 steps and 16 reconstructions. Reuse pilot calls in a full run only if the protocol is unchanged and that reuse was decided before seeing results. Preserve every response, including failures. A changed protocol requires a new plan and fresh paired calls.

## Proof instructions and audit

The runner derives permitted tactic heads from the pinned grader and the exact forbidden text pattern from the parser. It explains the required proof body, permitted Markdown wrappers, 32,768-byte raw UTF-8 limit, normal stop, rejected prefixes, macro checks, axioms, heartbeat setting and kernel requirements. The same answer byte limit applies in both arms. Extra reasoning budget does not grant space for a larger visible proof. Report oversized replies separately when investigating format failures.

Every prompt has a new digest. The source, statement, dependency bans, symbol lists, origin-v1 grader, Mathlib, Lean 4.33.1 and single-backtick policy stay fixed. The code in `reference/` comes from the pinned 1.0.1 kit. Its observations and version fields describe the historical comparison. Use the candidate's `experiment.py` and [protocol](protocol.json) for this study.

The [offline audit](audit.json) reconciled all 12,500 original prediction hashes, finish reasons and parser decisions with the corrected observations, including the 132 historical regrades. It checked archived evidence for 25 controls and verified identical grading payloads for all 2,500 task and level combinations using a placeholder term. A total of 7,018 length stops, 14 format failures and 5,468 Lean-eligible answers reconcile to the historical denominator. This checks the interface and evidence chain. It cannot independently establish every proof's correctness.

### Grader regression checks

Before scoring any pending answers, including after a resume, the runner runs [37 synthetic controls](grader_controls.py). The host checks the exact rejection reason for each case. A missing, duplicate or incorrect verdict stops the run before it writes new scores. The worker receives synthetic statements and jobs without expected verdicts. The original five verdicts remain covered. The benchmark grader, historical receipts and frozen plan are unchanged.

| Cases | Expected behavior |
|---|---|
| 14 valid proofs | Accept permitted terms, Markdown wrappers, the exact byte limit, bullets, generated tactic steps and a local proof under a restricted constant list. |
| 11 Lean rejections | Reject direct and transitive helper use, restricted tactics, unlisted constants, an unapproved axiom, a syntax error and a type error. |
| 12 host rejections | Reject a length stop and 11 invalid formats, including a reply one byte over the raw limit. |

The [verification record](control_results.json) shows that all 37 verdicts matched. Twelve checks ran offline and 25 ran on one private Daytona CPU worker using free credits. Worker deletion was confirmed after 109 seconds.

For example, the same helper passes L1 and fails L2 through a wrapper theorem. A permitted local proof still passes L4. These cases check specific behaviors. They cannot estimate a population error rate or establish agreement between separate workers.

Run `python3 -IB experiment.py --data ../../../../DECEMBER-1.0.0.zip controls` for the offline prechecks. Add `--attached-daytona` only after following [the free-credit procedure](pilot/eval/DAYTONA.md) on a verified private CPU worker. That command checks the controls without loading model responses. The caller must delete the worker and confirm removal.

### Independent replay of 1.0.1 answers

**Both fresh workers agreed with all 5,468 historical Lean verdicts, including the specific rejection reasons.** Both passes reproduced 1,673 acceptances and all 75 weighted scores and ranks. All 132 corrected GLM decisions matched, including the 43 acceptances. The 46 pairs of compressed batch logs were byte-identical. This shows repeatability for fixed answers under this grader. A shared grading error could still reproduce, and fresh model generations could differ.

We checked the original prediction hashes for 12,500 answers from five models across all 500 goals and five levels. The host reproduced 7,018 length stops and 14 format rejections offline. The remaining 5,468 answers went through Lean twice. Each pass used the same proof bodies, original goals, level rules, pinned grader and Mathlib revision. Each fresh private Daytona CPU worker had to pass all 37 controls before grading. Expected labels stayed on the host.

The [replay file](replay.csv.gz) lists the original observation index, two recorded reasons and a flag for the 132 GLM corrections. Each pass used 46 batches of up to 120 jobs in increasing observation order. We checked worker identities for overlap and verified every batch against its input digest and returned log. The [summary](replay_results.json) separates exact reason changes, gains and losses. The earlier [offline audit](audit.json) describes a separate check performed before this replay.

Run `python3 -IB replay_audit.py` in the extracted kit to compare both passes with the bundled observations. Add `--data ../../../../DECEMBER-1.0.0.zip` to restore the offline rejections and recompute all 75 subject-weighted scores and ranks for each pass. The public files support these comparisons. Repeating the Lean calls requires the private predictions. Worker identifiers, logs, credentials and raw answers stay private.

### Independent human review · pending

**No human judgments have been recorded.** The frozen draw covers 11 full theorems, 23 proof steps and 16 reconstructions in wave 1. Each reviewer examines all five levels, so 250 decisions describe 50 matched goals. A disjoint second wave is reserved for expansion. This is a maintainer audit of the 500-goal baseline. Only Epoch can issue an Epoch verdict.

1. Generate the two offline forms in the extracted kit with `python3 -IB human_review.py -o blind`. Keep the coordinator's kit separate. Give each independent Lean reviewer just their assigned HTML file. Use distinct pseudonyms, check qualifications and conflicts separately, and retain the original JSON exports. The program checks file identities and cannot authenticate people. Reviewers can save a draft and resume it in the same form.
2. Once both forms are complete, the coordinator can generate private inspection forms using the matching historical case file. Each reviewer sees their own prior notes, the same anonymized examples and the recorded verdicts. Inspect the pinned grader, parser and controls. Check indirect bans, tactic expansions, restricted constants, alternatives and possible infrastructure errors. A failure to find a proof alone is inconclusive.
3. Compare the two inspection exports. Any disagreement in either pass, unresolved inspection or possible systemic issue requires a separate adjudicator. Record the third review in the generated C form. If no C form is needed, the comparison produces the report directly.

The [case inventory](review_sample.json) commits to the private examples by digest. For each sampled goal and level, take one historical response per observed non-length verdict using the lowest hash of its public observation index with a fixed seed. The 311 wave 1 examples comprise 67 acceptances and 244 rejections across 215 prompts. The other 35 prompts only had length stops. These examples deliberately cover different verdicts. Their proportions cannot estimate an error rate. They were generated under the historical instructions. The private coordinator can regenerate the case files from the research checkout with `python3 -B -m pilot.human_v110 runs/private-cases`. No private responses are included in the kit.

The following commands assume the two exported files for each stage have been renamed as shown and the coordinator has authorized access to the private cases. Keep all returns, examples, reports and later forms in controlled storage.

```sh
python3 -IB human_review.py --blind a.json b.json --cases cases-1.json -o inspection
python3 -IB human_review.py --blind a.json b.json --cases cases-1.json --reviews a2.json b2.json -o comparison
# Only if comparison produced a C form, after the third reviewer returns c.json
python3 -IB human_review.py --blind a.json b.json --cases cases-1.json --reviews a2.json b2.json --third c.json -o resolved
```

The report preserves the original returns, independent agreement counts, adjudicated CSV and affected and unresolved weight by track and level. Inspect systemic concerns immediately, regardless of frequency. [Epoch's methodology](https://epoch.ai/data/benchmark-reviews-documentation/methodology) uses 20% of inspected possible score weight as its default scoring threshold and expands a 50-task sample near that threshold. LeanAdapt conservatively flags expansion if confirmed through potentially affected weight intersects 15–25% in any track and level or if the analogous raw range does so at any level. Also expand if evidence is insufficient. Use `--wave 2` throughout with `cases-2.json` and add `--prior resolved` at final comparison, pointing to the completed first-wave report directory. The impact table then combines both waves. Agreement counts refer to the current wave. Review flags require human interpretation.

### Checks for the planned token-budget study

**Before generation** complete independent review, investigate systemic concerns and fix and re-version material defects before freezing.

**After generation** run positive and negative controls on each worker and replay unchanged replies on disjoint fresh workers. Reconcile differences before reporting. Keep independent worker identities, startup and deletion receipts, error logs, and original provider metadata private. A matching replay establishes repeatability under those conditions. It cannot rule out deterministic scorer errors.

## Inference estimate

| Matched goals | Requests | 16K | 32K midpoint | Total midpoint | Planning reserve |
|---|---:|---:|---:|---:|---:|
| 50 | 2,500 | $5.62 | $7.66 | $13.28 | $24.71 |
| 100 | 5,000 | $11.02 | $15.06 | $26.08 | $49.67 |
| 500 | 25,000 | $54.94 | $75.16 | $130.10 | $249.40 |

| Model and route | Input / output per million | Full study midpoint |
|---|---:|---:|
| [GPT-OSS 120B · Nebius](https://nebius.com/models/openai/gpt-oss-120b) | $0.15 / $0.60 | $38.29 |
| [GLM 5.3 Flash · Nebius](https://nebius.com/services/token-factory/models/glm-models-inference) | $0.15 / $0.50 | $37.54 |
| [Inkling 2 Mini · Chutes FP4](https://openrouter.ai/api/v1/models/thinkingmachines/inkling-2-mini/endpoints) | $0.06 / $0.24 | $22.26 |
| Nemotron 3 Nano 30B · historical Nebius proxy | $0.06 / $0.24 | $16.98 |
| [DeepSeek V4.1 Flash 1214 · Sail Research FP4](https://openrouter.ai/api/v1/models/deepseek/deepseek-v4.1-flash-1214/endpoints) | $0.09 / $0.24 | $15.04 |

[Detailed estimates](costs.csv) use [route prices](routes.json) per million uncached tokens. The input estimate adds one token per two extra prompt bytes to historical per-model usage. The 16K estimate uses observed completions. For 32K, unchanged non-truncated lengths and an extra 0 / 8,192 / 16,384 tokens per historical length stop give $109.88 / $130.10 / $150.32 for both arms. These are scenarios. All responses at their output caps cost about $231.44 with estimated inputs. Reserving one token per UTF-8 input byte plus 1,024 tokens overhead per call raises that to $249.40. No amount is a guaranteed billing ceiling. Prices, output behavior and availability may change. Excludes retries, service fees, taxes, grading and human labor. Totals use unrounded rows.

Before spending, recheck model IDs, exact provider versions, pricing, support for both completion limits and high effort, and prompt plus completion context capacity. The longest revised prompt is 80,431 bytes. Refuse clipping, ignored parameters, silent fallbacks and model substitutions. Require an approved dollar limit, a durable reservation ledger including in-flight or ambiguous charges, and provider receipts. Stop before the next reservation would exceed that limit. Do not retry ambiguous sends or discard a completed attempt. There is no sender in this kit.

## Offline use

Use Python 3.12 inside `src/leanadapt/study` in the extracted kit. Obtain the unchanged DECEMBER-1.0.0.zip from the [prior release](https://github.com/ethduke/LeanAdapt-Benchmark/releases/tag/v1.0.1) and place it alongside the extracted kit. The runner checks its digest. NumPy 1.26.4 is needed only for numerical comparisons.

```sh
shasum -a 256 -c SHA256SUMS
python3 -IB replay_audit.py --data ../../../../DECEMBER-1.0.0.zip
python3 -IB experiment.py --data ../../../../DECEMBER-1.0.0.zip plan -o plan
cmp plan/protocol.json protocol.json
cmp plan/costs.csv costs.csv
python3 -IB experiment.py --data ../../../../DECEMBER-1.0.0.zip requests --model glm --goals 50 -o glm-preview.jsonl
```

The plan contains the 2,500 prompts, schedule, model settings, costs and the same two blinded samples as JSONL and CSV. To independently check the human review report, run `impact adjudicated.csv -o impact.csv` with the same data argument in a fresh directory.

For a future authorized run, export templates for each of `gpt glm ink nano deep`. Keep metadata outside the API request body. Store one JSON object per reply with exactly `id`, `request_sha256` (the result of `experiment.stamp` on the complete exported template), unique `generation_id`, `returned_model`, `provider` (verified route tag), `finish` (stop or length), unedited `response`, `prompt_tokens` and `completion_tokens`. Verify the actual served revision and quantization against raw receipts. Combine the five files for grading. The reader rejects duplicates, route or request drift, out-of-range usage and incomplete schedules.

The following subcommands require real responses. Supply the same `--goals` value for every step. The default is 500. Only `grade` contacts a worker. Follow [the Daytona procedure](pilot/eval/DAYTONA.md) first. Use only verified free credits after accounting for concurrent reservations, a private ephemeral CPU worker, a hard TTL and confirmed deletion on success or failure. Each invocation runs controls before new jobs. Resume an interrupted file with `--resume`.

* `grade responses.jsonl --attached-daytona -o first.jsonl` grades the selected schedule. Repeat on separate workers with a new output file.
* `replay responses.jsonl first.jsonl second.jsonl -o audit-replay.json` checks disjoint worker IDs, all prediction hashes and every reason. Any discrepancy fails the audit.
* `compare responses.jsonl first.jsonl -o comparison.csv` produces 75 per-level rows and 15 paired changes in the L2 minus L1 gap. In those 15 rows the two arm columns are percentage-point gaps. Positive deltas always mean 32K minus 16K.
