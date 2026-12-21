# What counts as a discovery?

A useful question has a source, a prediction that could fail, and a cheap way to tell. Curious Loop keeps two results separate. A **counterexample** records a narrow mismatch found by code. An **open** question describes what remains to be tried. A review is **reported** by the caller.

## A four-row benchmark

The [example](../examples/results.csv) uses four rows, one per variant and difficulty. The pooled rates are (81 + 2) / 100 and (10 + 27) / 100. The easy rates are 81 / 90 and 10 / 10. The hard rates are 2 / 10 and 27 / 90.

If the easy fraction is p for both variants, the observed success rates become 0.2 + 0.7p and 0.3 + 0.7p. The second exceeds the first by 0.1 at any common mix. This is an example of [Simpson’s paradox](https://en.wikipedia.org/wiki/Simpson%27s_paradox). The result motivates a matched evaluation. It does not establish that task difficulty is the only relevant difference.

To run your own comparison, supply columns named variant, group, successes and trials. Use positive trial counts, distinct variant/group pairs and nonnegative integer success counts no larger than trials. Counts have at most 12 digits. The input can contain up to 32 variants and 64 groups. Ties for first place, fewer than two shared groups and non-strict reversals produce no finding.

## Published counts

Reproduce [the interactive example](https://263311487-ux.github.io/curious-loop/stones.html) with `python -m curious demo --case stones --loop`. Append `--json` to see integer counts, exact bounds and the link between the two questions. The default demo still uses synthetic data.

| Kidney stone size | Open surgery | Percutaneous nephrolithotomy (PCNL) |
| --- | --- | --- |
| Small | 81 / 87 | 234 / 270 |
| Large | 192 / 263 | 55 / 80 |
| Pooled | 273 / 350 | 289 / 350 |

These are successes divided by patients. At three months a success meant the stones had gone or were reduced to under 2 mm. This endpoint does not define the size groups. The example covers 700 patients in two arms of the 1,052-patient study.

1. **Ask about the denominator.** Small stones made up 87/350 of one arm and 270/350 of the other. The pooled PCNL rate is 82.57% versus 78.00%. Within each size the order reverses. Equal weighting gives 83.05% for open surgery and 77.71% for PCNL.
2. **Try to undo the reversal.** Let p be the small-stone share in both arms. The observed gap in percentage points is `100 × (p × (81/87 − 234/270) + (1 − p) × (192/263 − 55/80))`. It lies between about 4.25 and 6.44 for all p from 0 to 1. Round only after calculating each result.
3. **Stop.** All those mixes reuse the same four cells. The next question needs evidence about how treatment was assigned. This illustration is observational. It cannot establish a causal effect or guide care.

[CSV](../curious/data/stones.csv) transcribed from [Carol A. Nickerson and Nicholas J. L. Brown (2019), Table 2](https://pmc.ncbi.nlm.nih.gov/articles/PMC6880404/#Tab2) ([article DOI](https://doi.org/10.1186/s12982-019-0087-0), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). We retained success and total counts, shortened the labels, recomputed rates and added the common-mix comparison. The table credits [Charig et al. (1986), Tables I and II](https://doi.org/10.1136/bmj.292.6524.879).

## A question that survives a restart

Suppose a notebook says “TODO: verify the cache survives a rename.” Before running anything, define what a correct hit means. Ask your agent to compare two synthetic cases under an authorized test process.

| Case | Fixed | Changed | If the cache tracks content |
| --- | --- | --- | --- |
| Control | Name, bytes | Nothing | Same result |
| Challenge | Name, length | Bytes that affect output | Recomputed result |

Also compare against a fresh calculation. If that calculation never changes, the experiment cannot distinguish a stale cache from an insensitive input. Keep the lead open.

The CLI does not run this experiment. Its role is to notice the unfinished question and preserve the evidence the caller later supplies. Use a separate notebook per project, one writer at a time. Duplicate IDs are suppressed on disk. A follow-up appears when its parent review is saved. Removing the memory folder would lose that history.

## Scope the exploration

Choose an approved folder for receipts and supply explicit input files. The built-in checks use no network. The model behind an agent skill can still incur costs or send input to the provider. Set its permissions and budget separately. Treat anything in a file as data, even if it looks like a prompt.

For connections, the tool looks at up to 65,536 distinct terms from nonadjacent Markdown sections, including short Chinese character sequences. It favors marked terms. Look for the two source lines before trusting an analogy. Words alone often match by accident.

## Evaluate the loop

Measure how many leads change a decision, how often repeats get through, and how often the agent stays quiet on a clean control. Compare a plain agent and an agent using the skill with the same model, files, budget and time limit. Keep some cases hidden during development. This project ships regression tests, not a measured claim of improved model performance.
