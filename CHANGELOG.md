# Curious Loop releases

## 0.30.0

- [Choose two results out of 24](https://263311487-ux.github.io/curious-loop/discover.html). A check earns credit only for improving predictions on other unresolved cases. Try `curious-loop discover --demo`.
- [Connect a host](docs/discover.md). Python `explore` can invoke an approved callback. The CLI, Node.js and read-only MCP tool `curiosity_discover` replay observations without performing checks. Preview with `curious-loop enable . --discover --preview`.
- [Run real Python number checks](examples/discover.py) and [reproduce 2,400 simulations](docs/discover.md#results). A shared rule can overgeneralize. The model now also considers a separate outcome for each combination of conditions.

## 0.29.0

- [Replay five chats](https://263311487-ux.github.io/curious-loop/resume.html). The agent can reopen a prediction once after a strong reversal. Dismissing a flag rules it out for the rest of that history.
- Try `curious-loop resume --demo` or preview `curious-loop enable . --resume --preview`. [Python, Node.js, CLI and MCP](docs/resume.md) accept authorized history. Only the explicit CLI `--memory` option writes local history.
- [Measure actual Python cache hits](examples/resume.py) and [compare 2,800 simulated histories](docs/resume.md#results). Short reversals can prompt premature questions and high noise hides real changes.

## 0.28.0

- [Change only the first 64 jobs](https://263311487-ux.github.io/curious-loop/progress.html). Compare a familiar prediction with one the agent has just learned. Try `curious-loop goals --progress --demo`.
- [Use learning progress](docs/progress.md) on the existing Python, CLI, Node.js and MCP goals interfaces. Preview with `curious-loop enable . --progress --preview`. The feature is optional. Existing requests keep their behavior.
- [Reproduce the cache example](examples/progress.py) and [compare selectors on 1,400 simulated streams](docs/progress.md#paired-simulations). The progress mode avoids many familiar questions but can miss late changes.

## 0.27.0

- [Watch the agent choose a goal](https://263311487-ux.github.io/curious-loop/goals.html). It predicts one fact about the next event, tests the frozen forecast and can choose a different target. Try `curious-loop goals --demo`.
- [Connect live events or replay a prefix](docs/goals.md#run-it-locally) with Python, CLI, Node.js or the local `curiosity_goals` MCP tool. Preview optional instructions with `curious-loop enable . --goals --preview`.
- [Measure a Python cache](examples/goals.py) and [compare 3,200 synthetic streams](docs/goals.md#results). A mid-batch switch delayed discovery and a common clock produced strong predictions without a causal link.

## 0.26.0

- [Adjust past agreement](https://263311487-ux.github.io/curious-loop/trail.html?mode=calibrate) while the latest build stays fast. Run `curious-loop trail --calibration-demo` to replay all 33 settings offline.
- [Prioritize a repeatable question](examples/calibration.py) with optional historical pairs on the existing trail interfaces. Preview the host routine with `curious-loop enable . --calibrate --preview`. Existing histories keep their behavior.
- [Compare forecasts on fresh samples](docs/calibration.md#results). Calibration helped with 20% label noise, lost a little at 5% and performed poorly when noisy history was followed by much cleaner data.

## 0.25.0

- [Resume an open comparison](docs/trail.md) across turns. Try `curious-loop trail --demo` or [choose both outcomes](https://263311487-ux.github.io/curious-loop/trail.html). Dismiss a question to silence it for that history.
- Replay authorized observations with [Python, Node.js, JSON or local MCP](docs/hosts.md) and `curiosity_trail`. Preview project instructions with `curious-loop enable . --trail --preview`. The CLI also offers explicit private storage with `--memory`.
- [Run two checks against a CSV writer](examples/trail.py) and [measure the value of another observation](tools/evaluate_trail.py). Forecast error fell in the low-noise simulation and rose under heavier noise.

## 0.24.0

- [Design one missing comparison](docs/gap.md) from past conditions and results alone. Try `curious-loop gap --demo` or [choose the outcome of build 17](https://263311487-ux.github.io/curious-loop/gap.html).
- Connect [Python, Node.js, JSON stdin or local MCP](docs/hosts.md) with `curiosity_gap` and optional feedback. Preview project instructions with `curious-loop enable . --gap --preview`.
- [Run an in-memory CSV check](examples/gap.py) and [compare forecasts](tools/evaluate_gap.py) allowing for interactions. A single-switch forecast got worse when either input was sufficient or both were necessary.

## 0.23.0

- [Replay two identical histories](https://263311487-ux.github.io/curious-loop/watch.html) or run `curious-loop watch --demo`. See the question at build 96, then reveal 16 new results that confirm or overturn the prediction.
- [Feed your agent one result at a time](docs/watch.md) with Python `Watch.feed` or `curious-loop watch --stream`. The JSON, Node.js and local MCP `curiosity_watch` interfaces replay one episode. [Preview optional instructions](docs/hosts.md) with `curious-loop enable . --watch --preview`.
- Compare [seven simulations](tools/evaluate_watch.py) and [a chronological replay of daily bike rentals](tools/replay_watch.py). Strong reversals often triggered a question. Weak shifts rarely met the prediction. Try `python -m tools.evaluate_watch --offset 8` to see why meeting a count prediction can still leave persistence uncertain.

## 0.22.0

- [Try the bilingual replay](https://263311487-ux.github.io/curious-loop/learning.html) or run `curious-loop drive --learn-demo`. Change one outcome to see how the next choice changes.
- [Learn which checks helped](docs/learning.md) with optional `experience` on Python, JSON, Node.js and MCP `curiosity_next`. Track the change in prediction error on fresh cases. The existing policy stays the default.
- Compare [four simulated environments](tools/evaluate_learning.py) with a [public task replay](tools/replay_learning.py). The adaptive policy improved on the stable simulation and slightly increased error on the public replay.

## 0.21.0

- [Find one question in categorical records](docs/notice.md) with `curious-loop notice --demo`. No target, topic or candidate list required. An optional fresh batch reviews the original question once.
- [Connect the host](docs/hosts.md) using `curious-loop enable . --notice --preview`, Python, Node.js, JSON stdin or local MCP tool `curiosity_notice`. [One event-driven example](examples/notice.py) replays 500 published task pairs.
- [Reproduce the tests](tools/evaluate_notice.py) on shuffled controls, three signal strengths and two optional UCI datasets. Weak associations were frequently missed.

## 0.20.0

- [Choose the next observation](docs/drive.md) from binary outcomes with `curious-loop drive --demo`. The selector weighs expected information gain against cost and can stop early.
- [Connect a host](docs/hosts.md) through Python, JSON stdin or the optional local MCP tool `curiosity_next`. Preview the new instructions with `curious-loop enable . --drive --preview`. Added a Gemini CLI target alongside Codex and Claude Code.
- [Reproduce the comparison](tools/evaluate_drive.py) on synthetic data and 500 public task pairs. The mixed simulation improved. Mean error on the public replay was slightly higher than with no lookup.

## 0.19.0

- [Keep one question across chats](docs/remember.md) with `curious-loop enable . --remember`. Preview first. The optional local notebook retains closed records and is shared across enabled hosts for that project.
- [See the screening experiment](docs/remember.md#中文说明) and [research notes](docs/curiosity-research.md). A different film left the question open. A matching headcount changed the briefing.
- In [local multi-round note inquiries](docs/inquiry.md#use-a-local-model), the next prompt now carries the prediction and falsifier from this run. Saved summaries and numeric inputs keep their previous disclosure limits.

## 0.18.0

**Give your AI a mind that wonders.** 让你的 AI 拥有自己的好奇心。

- [Enable a project routine](docs/wonder.md) with `curious-loop enable PROJECT`. Preview the exact instructions first with `--preview`. Codex uses AGENTS.md and Claude Code uses CLAUDE.md. Appending to existing instructions requires a verified external backup.
- The [optional skill](skills/curious-loop/SKILL.md) can now guide a check during ordinary writing and analysis. The host chooses whether to use it.
- [Try the two-turn replay](https://263311487-ux.github.io/curious-loop/wonder.html). Inspect the saved responses and change a count to test the conclusion. A comparison chat also spotted the issue without the routine.

## 0.17.0

- [Explore one folder](docs/explore.md) with `curious-loop explore DIR`. Preview eligible names with `--list` and inspect the decision with `--explain`. Local checks cover documented npm scripts, paired outcomes, grouped counts and Markdown notes.
- Add a private `--memory` directory to revisit changed results, follow a review and skip repeats. Use `--trace` for a separate local history check when a missing script surfaces. The [agent instructions](skills/curious-loop/SKILL.md) now cover this workflow.
- [Choose when to change one word](https://263311487-ux.github.io/curious-loop/explore.html) in a sample README and see what gets checked next. Run `curious-loop explore --demo` offline or [download the bilingual replay](https://263311487-ux.github.io/curious-loop/downloads.html#explore).

## 0.16.0

- [Follow a saved AI question](https://263311487-ux.github.io/curious-loop/scripts.html) about a missing npm script into two adjacent clean-css commits. Compare the old and new definitions, then change one name in a copy of the later guide. The fixed excerpts and comparison run offline.
- [Paste Markdown and a package.json excerpt](https://263311487-ux.github.io/curious-loop/scripts.html?mode=paste) without preparing files. Edit either field to clear earlier results and the AI prompt. Pasted JSON must include `scripts` and line numbers refer to the excerpt.
- Direct links open [the comparison](https://263311487-ux.github.io/curious-loop/scripts.html?mode=trace) or [the file picker](https://263311487-ux.github.io/curious-loop/scripts.html?mode=files). These links carry no personal input.

## 0.15.0

- Run `curious-loop trace --demo` to replay a clean-css change offline. The guide stayed the same. Which check now covers the same files and rules?
- Run `curious-loop trace REPO` with Git 2.45+ to find when one documented npm script began to disagree with the root manifest. The command follows the first parent, stops at gaps and never runs project scripts. [Evidence, examples and limits](docs/field-notes.md#trace-a-local-repository)
- Save [eight offline demos](https://263311487-ux.github.io/curious-loop/downloads.html) from GitHub Pages. The catalog follows the main branch. Release attachments preserve each version.

## 0.14.0

- [Check a README against package.json](https://263311487-ux.github.io/curious-loop/scripts.html) in the browser. Trace a missing name across three clean-css commits, then check two local files and preview one question for your AI. No command execution, uploads or model calls.
- [Reproduce the history](docs/field-notes.md) with `python -m tools.verify_scripts`. Two identical READMEs and the same package version give different answers because the declared scripts changed.
- The CLI and browser skip the remainder of a shell block after a recognized directory change. Flags after `--` are treated as arguments to the script. [Supported examples and limits](docs/scripts.md)
- Create a standalone HTML page with `python -m tools.build_scripts comparison.html` in a checkout.

## 0.13.0

- [Compare two outcomes for one prediction](https://263311487-ux.github.io/curious-loop/?sample=support). Tickets drop by 30% in both. What happens to unresolved problems? All six saved replies now include two simulated scenarios, a calculated difference and a follow-up question. [Assumptions and arithmetic](docs/inquiry.md#one-note)
- Editing the reply hides the scenarios. They appear only for the matching built-in reply and never on personal notes. A reply with extra prose now explains how to isolate the JSON.
- Jump to the [Codex setup](README.md#install-for-codex) and try a read-only check in a project. Report a missed question with a public issue form in [English](https://github.com/263311487-ux/curious-loop/issues/new?template=feedback.yml) or [简体中文](https://github.com/263311487-ux/curious-loop/issues/new?template=feedback-zh.yml). Use invented examples only.

## 0.12.0

- [Start with a single note](https://263311487-ux.github.io/curious-loop/?sample=support). Find a passage locally or select your own. Preview one excerpt and its original line number before asking an AI to propose a test.
- Check the reply against the selected passage. Replay six saved English and Chinese responses to synthetic notes. A quote match leaves the prediction open. [Limits and examples](docs/inquiry.md#one-note)
- Save the notebook offline with `python -m tools.build_home notebook.html` in a checkout. The [topic preference demo](https://263311487-ux.github.io/curious-loop/topics.html) is still available.

## 0.11.0

- [Look behind a benchmark score](https://263311487-ux.github.io/curious-loop/paired.html). Two published SWE-bench Verified runs differ by 14 solved tasks overall. Inspect the 34 gains and 20 losses and see which tasks changed even when the group score stayed the same.
- Compare your own matched outcomes in an offline browser or with `curious-loop paired --csv pairs.csv --json`. The page lets you preview a follow-up for your agent. Export a standalone copy with `curious-loop paired --html comparison.html`.
- [Verify the public data](docs/paired.md#reproduce) against the two pinned result files. The demo works without network access or model calls.

## 0.10.0

- [Choose the next check](https://263311487-ux.github.io/curious-loop/seek.html?sample=c) from two to six competing explanations. Seek compares their predictions before looking at the results. Try the three synthetic samples in a browser or save the offline demo with `curious-loop seek --html seek.html`.
- Run `curious-loop seek --demo --unexpected`, then add `--audit`. The last candidate fails an extra check. [Reproduce all 27 combinations](docs/seek.md#what-early-stopping-misses) or supply a proposal from your own agent.
- Save a proposal with `--memory DIR`. Both `seek --recheck` and Pulse reuse the saved limit, tie order and audit setting. New feedback can break ties on new proposals. A repeated submission keeps an existing audit.

## 0.9.0

- [Test a cross-domain analogy](https://263311487-ux.github.io/curious-loop/bridge.html) with two notes and two tables. Replay a saved proposal or paste one from your own agent. The browser checks both quotations and both predictions locally. Download a standalone copy or create one with `curious-loop bridge --html experiment.html`.
- Run `curious-loop bridge --demo`, then add `--alternate` to change the second synthetic sample while keeping the predictions fixed. [Use your own inputs](docs/bridge.md) with a saved JSON reply or an explicit local Ollama call.
- Revisit a saved pair with `bridge --recheck` or `pulse --table A.csv --second-table B.csv`. Rechecks use the original predictions, preserve both earlier comparisons and stay quiet on unchanged results.

## 0.8.0

- [Paste two notes](https://263311487-ux.github.io/curious-loop/connect.html) in English or Chinese. Inspect both excerpts, compare strict and loose screening and copy a prompt to design an experiment. The page works offline. Create your own copy with `curious-loop connect --html notes.html`.
- Compare two files without saving anything using `curious-loop connect A.md B.md`. Pulse now filters weak cross-file matches by default. Use `--explain` to see the number withheld, or `--loose` to allow them.
- [Reproduce the comparison](docs/connect.md#what-we-measured) on 24 unseen synthetic pairs. The default stayed silent on all 12 negatives and missed six positives. Loose mode found 11 of 12 target phrases and reported seven negatives.

## 0.7.0

- [Watch three passes](https://263311487-ux.github.io/curious-loop/pulse.html) or run `curious-loop pulse --demo` offline. A saved prediction changes verdict, two notes suggest an analogy and the third pass stays quiet.
- [Pulse](docs/pulse.md) revisits predictions when the evidence changes, checks the original quotation and preserves the prediction direction. It also connects passages across explicitly named notes. Every reported pass adds at most one entry to a private notebook.
- Limit foreground checks and optional Ollama generations separately. An empty or repeated proposal leaves a local stop marker so an unchanged context can stay quiet after a restart.

## 0.6.0

- [Try your own inputs](https://263311487-ux.github.io/curious-loop/lab.html) in the bilingual prediction lab. Paste notes and a numeric CSV, replay the example, ask your own agent or make a prediction yourself.
- Verify the quotation, compare group means exactly and pass the verdict back for a different question. A session ends after at most three checks. Download selected results as JSON.
- Run `curious-loop lab --html lab.html` to save a standalone file for offline use. The browser does not send your notes or CSV to a service. Review the [prompt contents and limits](docs/inquiry.md#browser-lab) before sharing anything.

## 0.5.0

- Give an agent room to explore. `run --memory DIR --explore-every 2 --explain` favors an unseen topic on every second new open question. The count survives restarts. Reviews and evidence checks do not consume turns. Existing notebooks work unchanged. [Ranking rules](docs/topics.md)
- Try [the interactive notebook](https://263311487-ux.github.io/curious-loop/). Switch between following a topic and exploring an unfamiliar one. Copy a self-contained prompt with three simulated notes.
- Reproduce [a historical ranking reversal](https://263311487-ux.github.io/curious-loop/stones.html) with `python -m curious demo --case stones --loop`. The package includes four published counts. The result is descriptive and cannot guide medical care. [Sources and calculation](docs/method.md#published-counts)
- Compare a [pinned setup guide and a package manifest](docs/field-notes.md) with a control. No upstream code runs.

The default demo remains synthetic. Python 3.10+ is required for the CLI. The standalone agent skill can work without it.

## 0.4.0

Learn from explicit topic votes, explain the next question and use `--surprise` to explore once.

## 0.3.0

Ask a model to make a prediction using the notes and column names, then check that prediction against withheld numeric rows.

## 0.2.0

Revisit earlier comparisons, link a follow-up to its evidence and export an offline exploration journal.
