# LeanAdapt version history

## 1.1.0

* Add offline reviewer and study commands, clearer proof instructions, scoring controls and recorded replay checks.
* Publish paired uncertainty, similar-goal sensitivity analysis, proof efficiency, version history and validation reports.
* Preserve the original dataset and corrected 1.0.1 scores. See [release notes](RELEASE_NOTES.md).

## 1.0.1

* Recognize a single complete inline code wrapper for every model. Preserve the raw prediction hash and bind score files to the format policy.
* Apply previously verified replay results to 132 affected answers. Update the observations, acceptance counts, usage, intervals, leaderboard and explorer. See the [release notes](RELEASE_NOTES.md).
* Keep the original DECEMBER 1.0.0 archive, Lean grader, prompts and sampling protocol.

## 1.0.0

* The DECEMBER distribution contains 9,460 development goals across 19 subjects. It retains the two prompt shards, per-goal credits, notices, overlap flags and ordered selections from the second data candidate. Version labels, citation files, documentation, integrity checks and the ZIP digest changed.
* LeanAdapt ships the origin-v1 grader, a standalone runner, five-model request templates and outcome-based reproduction for the 500-goal benchmark. The Lean grader, worker, routes, observations and estimates match the third software candidate. The CLI now expects the exact DECEMBER 1.0.0 archive.
* The dashboard separates raw counts, weighted rates and paired changes. It supports within-stratum and family-cluster intervals. The earlier 50-theorem pilot remains a separate comparison.

## Compatibility

Development snapshots used different membership rules, verifier versions or prompt pools. The 10,000-goal development archive includes reserved and withheld material. Its 8,696 screened rows differ from the 8,510 screened rows in the distribution. Always identify the dataset version, split, model route and grader hash. Use the matching CLI and ZIP together. The earlier naming and obfuscation experiments are separate studies.
