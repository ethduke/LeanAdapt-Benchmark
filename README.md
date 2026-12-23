# LeanAdapt 1.1.0 · DECEMBER 500

[DECEMBER dataset](https://huggingface.co/datasets/ethduke/DECEMBER) · [Leaderboard and proof inspector](https://huggingface.co/spaces/ethduke/LeanAdapt) · [Release downloads](https://github.com/ethduke/LeanAdapt-Benchmark/releases)

Can a model still prove the same theorem after its usual helper is forbidden? This kit reproduces the five-model analysis and grades new submissions under the same origin-v1 policy. The [release notes](RELEASE_NOTES.md) summarize the results and limitations. See [CITATION.cff](CITATION.cff) for software citation metadata.

Download both ZIP files and `SHA256SUMS` from the [v1.1.0 release](https://github.com/ethduke/LeanAdapt-Benchmark/releases/tag/v1.1.0). The automatically generated source archives omit the wheel and dataset. Extract `LeanAdapt-1.1.0.zip` and keep the original `DECEMBER-1.0.0.zip` alongside the extracted directory. The runner verifies the exact data archive digest. The data archive remains separate with its own source-specific license terms. Use a clean Python 3.12 environment outside the development repository.

Expected SHA-256 for `DECEMBER-1.0.0.zip`

`c696324486aec9449d3d821ad09b474eabbcc45374c08db3474c9164a4205561`

## New in 1.1.0

The software and audit tools are version 1.1.0. **The five-model scores remain the corrected 1.0.1 results.** No new model answers were generated. All versions use DECEMBER 1.0.0.

- [Proof efficiency](https://ethduke-leanadapt.static.hf.space/#efficiency) compares tokens, recorded cost and shared successes. Completion curves describe observed lengths under the 16K cap.
- [Benchmark Health](https://ethduke-leanadapt.static.hf.space/#health) and [version history](https://ethduke-leanadapt.static.hf.space/#history) show evidence, open questions and the 75 score comparisons. See the [downloadable report](src/leanadapt/study/health-report.json) and [validation snapshot](src/leanadapt/study/validation.html).
- [Reviewer guide](src/leanadapt/study/REVIEW.md) covers two recorded grading replays, 37 controls, paired model intervals and similar theorem families. [Limitations](src/leanadapt/study/LIMITATIONS.md) describe public exposure and sampling uncertainty.
- [Study guide](src/leanadapt/study/README.md) explains revised instructions, blind review forms and the 16K versus 32K plan. Human judgments and the budget experiment remain pending. The frozen protocol retains its original `candidate-no-inference` label.

After installing the wheel as shown below, use Python 3.12 and NumPy 1.26.4 to reproduce the evidence and export the proposed study locally.

```sh
leanadapt-review --data ../DECEMBER-1.0.0.zip
leanadapt-study --data ../DECEMBER-1.0.0.zip plan -o plan
```

The classic `leanadapt` CLI below keeps the published 1.0.1 prompts and protocol. Use `leanadapt-study` for the new instructions. Neither command sends model requests.

## Historical scoring correction in 1.0.1

The [corrected leaderboard](src/leanadapt/assets/leaderboard.csv) compares all 75 rates and ranks with 1.0.0. The [regrade counts](src/leanadapt/assets/outcomes.csv) show 43 additional passes on 132 submissions. See the [paired results](src/leanadapt/assets/paired.csv) and [usage](src/leanadapt/assets/usage.csv).

The same parser applies to every model. One pair of backticks around the entire term is treated as Markdown. The raw UTF-8 limit of 32,768 bytes and all proof checks still apply. Save original answers exactly as received. New scores include the format policy. Use a new score file when migrating from 1.0.0, which remains available for historical comparisons.

## Reproduce the results offline

```sh
cd LeanAdapt-1.1.0
shasum -a 256 -c SHA256SUMS
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --no-index ./leanadapt-1.1.0-py3-none-any.whl
python format_tests.py
leanadapt --data ../DECEMBER-1.0.0.zip check
leanadapt --data ../DECEMBER-1.0.0.zip reproduce --points-only -o points
```

For both 95% intervals install NumPy 1.26.4 in the environment. The `stats` extra pins this version. If working offline, install it from a local wheel cache first.

```sh
python -m pip install 'numpy==1.26.4'
leanadapt --data ../DECEMBER-1.0.0.zip reproduce -o results
```

Expect 12,500 matched observations, 15 model-by-track rows in `paired.csv` and five rows in `usage.csv`. The program recalculates the numbers and checks them against the archived tables. Reproduction runs locally without a model, provider credentials or Lean. Use a new output path for each command. The check includes both the 2,500 unique prompt hashes and the mapping to all five models.

* **Corrected outcomes.** Of 12,500 scheduled answers, 1,673 passed and 7,018 hit the completion limit. The run reused 400 matching smoke responses and collected 12,100 more. The kit contains reduced observations, excluding answer text, receipts, account identifiers, raw family labels and private reference proofs. It can reproduce the statistics independently. Regrading the historical text requires separate access to the original predictions.
* **Scope.** The 500 goals contain 109 full theorems, 229 intermediate steps and 162 library reconstructions. The sample targeted the earlier 7,823-goal evidence-eligible population across 57 track-by-subject strata. See the DECEMBER dataset card for selection, overlap and adjudication. Public library exposure and related tasks limit generalization.
* **Estimates.** Acceptance is weighted by stratum population divided by sample size within each track. The primary contrast is L2 minus L1 and the secondary contrast is L4 minus L2. Both use matched goals. Gains and losses are raw discordant counts. Truncations and format failures remain in the denominator. Infrastructure interruptions leave incomplete files.
* **Uncertainty.** The first bootstrap resamples goals within strata. The second resamples 430 families as clusters across tracks. Both preserve matched cells, use 10,000 draws, and share a NumPy random stream seeded with 12017. The order of family digests preserves the original draw order. Intervals describe goal sampling. One generation per cell gives no estimate of rerun variation. Sensitivity columns remove pairs affected by retries or overloads and renormalize the original weights. Historical costs cover retained responses and include allocated batch charges, excluding failed transfers.

## Prepare a new comparison

```sh
leanadapt protocol
leanadapt --data ../DECEMBER-1.0.0.zip export --split showcase --limit 2 -o example.jsonl
for model in gpt glm ink nano deep
do
  leanadapt --data ../DECEMBER-1.0.0.zip requests --model "$model" -o "$model.requests.jsonl"
done
```

These commands write templates only. Running inference is an independent, potentially billable step. Preserve the request metadata locally. Each model file has 2,500 rows in the recorded per-model order. Merge by the numeric part of `custom_id` to reconstruct the original interleaved schedule. Each request uses one user message, temperature zero, high reasoning effort and 16,384 total completion tokens including reasoning. Do not append other levels, solutions or tools. Keep the complete prompt, including long allowlists.

| Alias | Model | Historical route |
|---|---|---|
| gpt | openai/gpt-oss-120b | Nebius |
| glm | zai-org/GLM-5.3-Flash | Nebius |
| ink | thinkingmachines/inkling-2-mini | OpenRouter · Chutes FP4 |
| nano | nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B | Nebius |
| deep | deepseek/deepseek-v4.1-flash-1214 | OpenRouter Batch · Sail Research FP4 |

For the first four routes use the `body` object as a chat completion request. For DeepSeek, copy the `deep_batch` envelope from `leanadapt protocol` and set `requests` to an array of `{custom_id, body}` entries. The archived receipt reported revision `deepseek/deepseek-v4.1-flash-20261214`. Log any route or availability change separately. Do not silently substitute a model. Use the first complete response per slot. Different generations can change the results even at temperature zero.

### Prediction contract

Write one JSONL file per model. Given a request record `q` and its matched chat completion `reply`, convert it with the following code. For Batch, first join each response body by its custom ID. Check returned provider, revision, generation ID uniqueness and token use against your run log before converting.

```python
def prediction(q, reply):
    choice = reply["choices"][0]
    finish = choice["finish_reason"]
    if finish not in ("stop", "length"):
        raise ValueError("incomplete provider result")
    return {
        **{k: q[k] for k in ("task", "level", "attempt", "sha256", "model")},
        "finish": finish,
        "response": choice["message"]["content"] or "",
    }
```

Keep the answer unchanged, including invalid proof text. Use `length` for exhausted budgets. Missing provider responses require recovery before validation. The CLI checks the exact schema, one attempt per selected cell, a single model, and the prompt hashes. Record sampling and provider metadata separately.

```sh
leanadapt --data ../DECEMBER-1.0.0.zip validate gpt.jsonl
```

## Grade and report

Live grading requires a checked private Daytona sandbox. Follow [the setup and cleanup procedure](pilot/eval/DAYTONA.md) first. The CLI never creates a sandbox, sends inference requests or falls back to local Lean. The model supplies only a proof term after `:=`. Lean checks the target type, kernel proof, allowed axioms, syntax and tactic expansions. L1 restricts automation. L2 adds the transitive helper ban. L3 and L4 narrow direct references. Mathlib stays imported. The grade command runs five synthetic controls before its first live batch. The historical experiment used 25 development controls per session, which are outside this kit.

```sh
leanadapt --data ../DECEMBER-1.0.0.zip evaluate gpt.jsonl -o gpt.scores.jsonl
leanadapt --data ../DECEMBER-1.0.0.zip report gpt.scores.jsonl --intervals -o gpt.paired.csv
```

Repeat per model. For interrupted verification, repeat `evaluate` with `--resume` after a fresh sandbox check. The runner verifies completed prediction hashes, format policy and grader identity before continuing. Failed batches contribute no fabricated verdicts. Keep score files trusted and retain the predictions used to produce them. Reporting checks score structure and completeness. It cannot authenticate third-party scores.

The default selection is `baseline`. Apply identical `--split`, `--track` and `--limit` arguments to all steps of a subset run. The 100-goal `showcase` is nested in the baseline. Subset reports are unweighted descriptive results without bootstrap intervals. For weighted track estimates, grade the entire baseline.

## Version and attribution

Use **LeanAdapt contributors (2026). LeanAdapt 1.1.0 with DECEMBER 1.0.0**. Report the archive and wheel checksums, policy hash, prompts, sampling configuration, model revision, route and budget. The kit includes source, worker, setup script and offline observations. Project code and original contributions are covered by LICENSE and NOTICE. Preserve DECEMBER's separate per-goal attributions and notices. The verifier is research software. Run it in an isolated environment with no mounted secrets.
