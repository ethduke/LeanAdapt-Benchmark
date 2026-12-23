# How much do similar statements affect the leaderboard?

**The order of all five models held across all 15 track and level combinations in both checks.** The largest change in a score was 1.53 percentage points. Similarity mattered more for the size of some policy gaps. On reconstructions, DeepSeek's L2 minus L1 gap moved from −9.42 to −6.78 points under the broader omission.

| Diagnostic on 1.0.1 | Goals retained | Largest absolute score shift | Largest absolute L2 minus L1 shift | Changed ranks |
|---|---:|---:|---:|---:|
| Omit both ends of every directly linked baseline pair | 488 | 1.49 pp | 1.51 pp | 0 of 75 |
| Also omit goals linked through other public statements | 478 | 1.53 pp | 2.64 pp | 0 of 75 |

These retrospective sensitivity checks leave DECEMBER 1.0.0, the published scores, source families and 1.1.0 study plan unchanged. Both scenarios remove whole goals for every model and level. Within each track and subject the original population count is divided by the remaining sample size. All strata retain observations. The same archived outcomes, including length and format failures, feed both calculations. Differences use the reference estimator's four-decimal rates. The table measures sensitivity to these selections. It cannot establish that any score was inflated.

## Which goals are similar?

The scan covers all 9,460 public goals once, independent of model outcomes. None of the 500 baseline goals has a normalized or strict match to another public goal. A broader screen links 108 baseline goals to at least one public neighbor. Only six pairs have both endpoints on the leaderboard. Three of those pairs already share a source family.

| First goal | Second goal | What to inspect | Same source family |
|---|---|---|---|
| dec010_0253 | dec010_0266 | Both reassociate compositions under quantifiers with `forall_congr` blocked. The homology data and quantifiers differ. | No |
| dec07_0218 | dec07_0735 | Measurability of a constant combined with a variable, using subtraction versus supremum. | No |
| dec010_0982 | dec07_1818 | Eccentricity bounded below by graph radius versus above by extended diameter. | Yes |
| dec010_0678 | dec08_0112 | Inversion preserves a subspace. The second goal adds a left inverse and asks for surjectivity. | Yes |
| dec010_1680 | reconstruct_1850 | Shared identity and composition assumptions, with a proposition equality versus a typeclass conclusion. | Yes |
| dec07_1309 | reconstruct_931 | Transposition with different matrix properties and implication directions. | No |

These notes describe visible statements. No pair has been adjudicated as mathematically equivalent. Common assumptions can dominate similarity. Different encodings, context, synonyms and alternative formulations can hide overlap.

## How the screen works

1. Verify the public archive digest and read `screened` and `other_dev`. Strip each theorem name, tokenize its declaration, normalize common binder names and universe variables, and fold some implicit delimiters. This adapts the historical DECEMBER heuristic. It is sensitive to syntax and has no Lean elaboration or proof search.
2. Flag identical normalized sequences at any length. For the 176 goals shorter than 16 tokens this is the only test. For longer sequences form sets of consecutive four-token windows. Compute Jaccard similarity as intersection size divided by union size. A shared rare-first ordering lets the implementation skip pairs that cannot reach 0.50. There are 44,741,070 possible unordered pairs.
3. Use Python's `SequenceMatcher` with `autojunk=False` in both directions. The higher ratio sets the flag. The lower ratio is retained for inspection. The strict cutoffs use DECEMBER's 0.68 Jaccard and 0.90 sequence thresholds. The exploratory tier widens these to 0.50 and 0.85. Both cutoffs must be met before rounding. LeanAdapt maintainers chose these thresholds for screening.
4. Across the archive the three exclusive tiers contain 6 normalized, 199 strict and 1,904 additional broader pairs. Four strict pairs are within the screened split and pass the sequence cutoff in only one direction. None touches the baseline. Filter [all pairs](pairs.csv) by `tier=strict` and both split columns equal to `screened` to inspect them.
5. Connect all flagged pairs, including across splits. A path can join two baseline goals via statements outside the 500, even when the two endpoints are dissimilar. The largest group spans 86 goals. Use these groups to flag possible dependencies when sampling new splits. Inspect the actual statements before excluding goals.

## Uncertainty and reproduction

For a separate uncertainty check, keep all 500 goals and merge their original 430 source families wherever a similarity path connects them. This yields 423 groups. The pinned estimator resamples whole groups 10,000 times with seed 12017, keeping model and level outcomes together. All 15 pointwise 95% intervals for L2 minus L1 retain their original inclusion or exclusion of zero. Resampling uses a new group order and count, so small changes in endpoints can reflect simulation noise. These intervals cover goal sampling, leaving model generation variance unmeasured.

From the extracted kit directory run `python3 -IB family_audit.py --data ../../../../DECEMBER-1.0.0.zip` with Python 3.12 and NumPy 1.26.4 to reproduce and compare all five report files offline. Add `-o new-directory` to save a separate copy.

- [Summary and hashes](summary.json) counts pairs by the number of endpoints in the baseline.
- [Pair inventory](pairs.csv) includes track, split, shared blocked helpers and a component identifier. A shared helper alone never creates an edge.
- [Baseline map](baseline.csv) gives original source families, surface components and combined groups. The smallest goal name identifies a component.
- [Scores and ranks](scores.csv) compares each omission with the corrected leaderboard.
- [Policy gaps](gaps.csv) separates omission estimates from the two full-sample bootstrap intervals.
