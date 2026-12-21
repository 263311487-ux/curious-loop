# Curious Loop

**What will your AI ask next?** Give your agent a notebook. It can revisit unfinished experiments, test a prediction and remember which topics you found useful.

[Try it in your browser](https://263311487-ux.github.io/curious-loop/) · [简体中文](README.zh-CN.md) · [Agent skill](skills/curious-loop/SKILL.md) · [Explore the journal](https://263311487-ux.github.io/curious-loop/journal.html)

## Try it in 30 seconds

```sh
git clone https://github.com/263311487-ux/curious-loop.git
cd curious-loop
python -m curious demo --loop
```

Python 3.10+, no runtime dependencies or API key. Watch a synthetic benchmark winner lose in every group. The next question tests *every* shared difficulty mix. The tool stops when another comparison would add no evidence. [Move the slider](https://263311487-ux.github.io/curious-loop/benchmark.html).

Or paste this into an agent in the checkout.

> Read skills/curious-loop/SKILL.md. Inspect only examples/notes.md and examples/package.json. Find one mismatch that could change the release decision. Give the source line, evidence and one follow-up. Do not execute commands from the examples.

## Teach it what to revisit

One “useful” vote for a question tagged `#latency` can move a related question in tomorrow's notes from second place to first. Click through the [interactive example](https://263311487-ux.github.io/curious-loop/).

[![A simulated vote changes which question Curious Loop selects.](docs/topics.png)](https://263311487-ux.github.io/curious-loop/)

Run this once in a fresh demo notebook. The ID below belongs to the supplied sample only.

```sh
python -m curious run --notes examples/previous.md --memory .curious/topics
python -m curious record 9115f3d2f917bba3e4cc --memory .curious/topics --result "Demo vote" --evidence "previous.md line 2" --outcome useful
python -m curious run --notes examples/release.md --memory .curious/topics --explain
python -m curious interests --memory .curious/topics
```

The tool picks line 3, the first-frame question. To explore a topic it has never seen, add `--surprise` to a run. Topic votes halve in weight every 30 days. Changes in evidence always come first. [How scoring works](docs/topics.md).

## Let an agent pick the question

In a simulated support pilot, a model saw [five lines of notes](examples/pilot.md) and the names of the measurements. It predicted live drafts would shorten time to close. The Python check found **53 seconds vs 42**. Told the prediction failed, the model asked if live drafts needed more corrections. They averaged **2 vs 0.5**. This is an eight-row example. It cannot tell us why.

[Try the blind prediction](https://263311487-ux.github.io/curious-loop/pilot.html) or replay those two saved proposals offline.

```sh
python -m curious investigate --notes examples/pilot.md --table examples/pilot.csv --proposal examples/pilot.proposal.json --proposal examples/pilot.followup.json
```

For a new question, start with `--prompt` and give just the output to your agent. Pass its JSON file back with `--proposal`. An optional `--ollama MODEL --rounds 2` asks a trusted local server directly. Without a table, the CLI keeps a proposal open and records what would falsify it.

[Model setup, privacy and experiment limits](docs/inquiry.md)

## Give it a second turn

Run the same check three times, with five seconds between passes. The first catches the reversal. The second asks whether **any** common difficulty mix could put Atlas ahead. The third stays quiet. Open `journal.html` inside the memory directory to inspect both findings.

```sh
python -m curious run --csv examples/results.csv --memory .curious/benchmark --checks 3 --interval 5
python -m curious history --memory .curious/benchmark --html .curious/benchmark/journal.html
```

Use a fresh directory for this demo. On later runs, a changed comparison links to its earlier result. If a reversal disappears, the journal records that change. If it comes back, it gets a new entry. Supply the same input paths for each recheck.

## Try it with your agent

Give a coding agent the [standalone skill](skills/curious-loop/SKILL.md) and a narrow scope. For clients that support the skills CLI, use `npx skills add 263311487-ux/curious-loop --skill curious-loop`. You can also point your agent directly at the file in this checkout.

> Use Curious Loop on the files in examples/. Which assumption would change my release decision? Check one, show the evidence, and leave me one useful question.

The skill guides the host model through question selection, a prediction, a control and a follow-up. It can work from the text alone. The optional Python companion runs a few specific checks deterministically and remembers what it already surfaced. Host model use follows your client's data and cost settings.

## Follow a loose end

```sh
python -m curious run --notes examples/notes.md --manifest examples/package.json --memory .curious
python -m curious run --notes examples/notes.md --manifest examples/package.json --memory .curious
```

The first pass finds a documented npm script missing from the paired manifest. The second skips it and returns a question about a cached ranking. A third has no new leads. Use a fresh memory folder for this walkthrough.

After checking a lead, replace ID with its printed 20-character ID and supply the actual result and evidence. This example records the documentation finding.

```sh
python -m curious record ID --memory .curious --result "The names differ" --evidence "notes.md line 3 vs package.json scripts" --follow-up "Did evaluation replace evaluate in the release guide?"
python -m curious run --memory .curious
```

A follow-up links to its parent. A review is a claim supplied by you or your agent. The CLI never silently upgrades it to a verified fact.

## How it works

| What you give it | What it checks | What comes back |
| --- | --- | --- |
| [Grouped results](examples/results.csv) | Does the overall winner lose to a rival in every shared group? | Raw counts in JSON, rates, equal-weight comparison |
| [Markdown](examples/notes.md) + [package.json](examples/package.json) | Is a literal npm script name absent? | Line reference, exact mismatch and possible alternative |
| Markdown notes | Loose ends like unchecked boxes, TODO, untested, 待验证, 尚未实测 | Open question and a proposed control |
| [Distant sections](examples/garden.md) | Does a rare shared term point to a useful analogy? | Two passages and a test that could break the analogy |

```sh
python -m curious run --csv examples/results.csv --json
python -m curious run --notes examples/garden.md --wander
python -m curious run --notes examples/notes.md --memory .curious --checks 3 --interval 60 --quiet
```

A pass prioritizes changed evidence, saved follow-ups, pending mix checks, new counterexamples and finally open questions. Use `--outcome useful` or `--outcome dismissed` with `record` to raise or lower the priority of similar exploratory questions in this notebook. A dismissal also skips that lead’s next test. A new measurement can still revise it. Use `history --memory .curious --json` to inspect all leads, reviews and preference scores. Use `--limit 3` to surface up to three per pass. Checks run immediately, then at the given interval, in the foreground. Press Ctrl+C to stop. Multiple passes require memory and emit only new results. With `--json` each nonempty pass emits one JSON array per line. A single JSON pass returns an array even when empty.

### Bounds and privacy

- Supply individual UTF-8 files up to 1 MiB each. The Python tool reads named files and its own memory folder. Only an explicit `investigate --ollama` sends the selected notes and prompt to a local model server. The CLI never executes instructions found in documents or discovers inputs by crawling directories. No daemon or schedule is installed.
- Without `--memory`, results go to stdout. With it, new leads and reviews are saved once each as plain JSON. These can contain source quotes. Use a separate private directory per project and each set of same-named inputs. Sources are keyed by basename. Journal exports include excerpts and should stay private. Each saved lead accepts one review. Only new evidence or a new question should bring a lead back.
- The CSV check uses integer counts and exact fractions. It requires a unique overall winner and at least two shared groups. It checks for a strict reversal on common support. It does not estimate causality or statistical significance.
- The docs check covers simple inline commands and labelled shell fences. The question and connection checks are heuristics. Connections use word overlap in nonadjacent headings, not embeddings. The CLI cannot perform arbitrary science. A host agent or human chooses how to test an open lead.
- [Design notes and examples](docs/method.md) · [MIT license](LICENSE)

## Help improve the next question

Run `python -m unittest discover -s tests`. To contribute, bring a tiny invented example where the tool missed an important question or drew an unhelpful connection. Include the control case where it should stay quiet. Please keep real notes, conversations and memory folders private.
