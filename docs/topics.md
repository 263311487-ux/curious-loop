# What affects the next question?

Curious Loop rebuilds a topic profile from explicit reviews in the selected notebook. No account, telemetry or background process is involved. The [interactive example](https://263311487-ux.github.io/curious-loop/topics.html) uses simulated feedback in the current tab only.

## Input

Give an open question a tag like `#latency`, `#cold-start` or `#时延`. For example, in a Markdown note write `- [ ] #latency How long until playback starts?`. A heading alone does not create a question. Each tag counts once per lead. English case and full-width forms are normalized. Different spellings and translations remain separate. For model-generated inquiries, the metric name also counts as a topic.

Use `record ID --memory DIR --result TEXT --evidence TEXT --outcome useful` after a real review. Choose `dismissed` for a distraction or `unclear` for no vote. A review is an immutable report. To start with a clean slate, choose a new memory folder. Keep separate notebooks for separate projects.

## Ranking

1. Changed measurements, explicit follow-ups, pending reweighting checks and new counterexamples come first.
2. For each tagged topic, a useful vote adds one and a dismissed vote subtracts one. At age d days, each vote weighs 2 raised to the power of −d/30. Topic scores are rounded to four decimal places. A missing review date falls back to the lead date. Undated votes have no topic weight.
3. An open candidate gets the mean of its distinct topic scores, clipped to the interval from −1 to +1. Unseen and untagged topics start at zero. A tie uses the existing all-time preference for that type of lead, then the candidate order. A topic affects the order of questions, never the result of an experiment.
4. With `run --surprise`, questions whose tags are all new to this notebook go ahead of other open candidates. A previously surfaced tag counts as seen even without a vote. Repeats are suppressed. Use `--explain` for a breakdown or `interests --memory DIR --json` for the current profile.

With `investigate --prompt` or `investigate --ollama`, the model can see up to eight nonzero topic preferences matching tags or metric names already present in the current input. No unrelated topic names are added. Existing same-source question summaries are still included. [Model privacy](inquiry.md).

## Leave room for a new topic

`run --explore-every N` uses the next open question's position in the selected notebook. Set N to 2–100, use `--memory` and keep the default `--limit 1`. Choose either this option or `--surprise` on any given run. No background process runs. Pass the option again on the next invocation.

The index is one plus the number of saved, top-level open questions and connections, including earlier ones found without this option. Every Nth position applies the same unseen-topic preference as `--surprise`. A note tagged with both an old and a new topic is still familiar. If no eligible fresh topic remains, normal ranking applies. The CLI also considers tags on previously surfaced but unrated questions when deciding what is new.

| With N = 2 | What happens to the next open position |
| --- | --- |
| First open question saved, then voted useful | Position 2 is reserved for exploration |
| Evidence changes, a duplicate is skipped, or the CLI handles a manual follow-up | Position 2 is still next |
| A new topic is available, so a question about it is saved | Position 3 uses normal ranking |
| No new topic is available on the next exploration turn | A new question in a familiar topic can still take that turn |

Model inquiries, reviews, checks, follow-ups and empty passes do not advance the index. `--explain --json` shows `open_index`, `explore_every` and `exploration_due` when this option is active. `unseen_boost` tells you whether the selected question actually received the preference. The explanation is not written to the notebook.

## A small reproducible check

Run `python -m unittest discover -s tests -p test_routing.py` from the checkout. The fixture contains ten synthetic pairs of notes, five English and five Chinese. Each has three unchecked questions with distinct tags. The target tag occurs first in three cases, second in four and third in three.

An unclear review left the target first in 3/10 cases. A useful review put it first in 10/10. All three questions remained available. This checks explicit tag matching and cross-file ranking. It tells us nothing about whether a person would prefer the question, act on it or come back next week.
