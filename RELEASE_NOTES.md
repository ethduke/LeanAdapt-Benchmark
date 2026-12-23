# LeanAdapt 1.1.0 · Proof efficiency and benchmark audits

[Interactive Space](https://huggingface.co/spaces/ethduke/LeanAdapt) · [Efficiency](https://ethduke-leanadapt.static.hf.space/#efficiency) · [Benchmark Health](https://ethduke-leanadapt.static.hf.space/#health) · [Version history](https://ethduke-leanadapt.static.hf.space/#history)

This software release adds analysis and verification tools. The leaderboard still reports **LeanAdapt 1.0.1** on **DECEMBER 1.0.0**. The same 12,500 recorded answers yielded 1,673 accepted proofs. No new model calls or changes to the dataset were made.

## What changed

- Explore accepted proofs per million completion tokens, historical cost per accepted proof and completion lengths. Filter by track and policy, compare two models on shared passes and download CSV results. Costs include unsuccessful attempts. Batch pricing and tokenization differ across models.
- Compare all 150 pairs of model scores with paired 95% intervals under two resampling methods. These intervals describe goal sampling. Each model produced one answer per prompt.
- Inspect public-source exposure and a sensitivity analysis for similar goals. Removing the flagged goals preserved the model ordering in all 15 track and policy combinations.
- Inspect 37 grader controls and two recorded replays of 5,468 Lean-eligible answers. Both agreed with the archived decisions and reproduced all 75 scores. The offline checker verifies recorded evidence without running Lean.
- Review the evidence behind the Health page, its input validation and score history. The assessment is maintained by LeanAdapt. Epoch has not issued a verdict.
- Generate revised proof instructions, blinded review forms and a matched 16K versus 32K study plan offline. The plan preserves its original status label `candidate-no-inference` and its original hashes.

## Open questions

The budget experiment and independent human review remain pending. The observed completion curves describe the original 16K run. They cannot predict the result of changing the cap. The original Nemotron route was unavailable in the saved provider snapshot. Recheck availability and costs before a future authorized experiment.

## Reproduce

Download `LeanAdapt-1.1.0.zip`, `DECEMBER-1.0.0.zip` and `SHA256SUMS` from the [release](https://github.com/ethduke/LeanAdapt-Benchmark/releases/tag/v1.1.0). Extract the software ZIP alongside the unchanged dataset archive. In a clean Python 3.12 environment with NumPy 1.26.4 installed, run the following from the extracted directory.

```sh
shasum -a 256 -c SHA256SUMS
python -m pip install --no-index ./leanadapt-1.1.0-py3-none-any.whl
leanadapt --data ../DECEMBER-1.0.0.zip check
leanadapt-review --data ../DECEMBER-1.0.0.zip
```

The [review guide](https://github.com/ethduke/LeanAdapt-Benchmark/blob/v1.1.0/src/leanadapt/study/REVIEW.md) explains the evidence and its limits. DECEMBER SHA-256 remains `c696324486aec9449d3d821ad09b474eabbcc45374c08db3474c9164a4205561`.
