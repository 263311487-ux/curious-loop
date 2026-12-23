# Curious Loop

**Give your AI a mind that wonders.**

Enable it once in a project. As you work, your AI can notice a gap, choose its own question and test a hunch against the evidence it already has. When the facts change, it can revisit the answer without waiting for you to ask.

[**Let the agent choose →**](https://263311487-ux.github.io/curious-loop/discover.html) · [Install](#install-for-codex) · [Connect your agent](docs/hosts.md) · [Algorithm and results](docs/discover.md) · [简体中文](README.zh-CN.md)

### 24 unknowns. Two checks. Where does your agent start?

Each of 12 simulated jobs has two missing results. **Was it fast? Did it retry?** Both forecasts sit at 50%. With no assigned target, the agent checks speed on job 25. That answer could help it predict seven other jobs that used caching alone.

[![After one fast job, the forecast for seven others moves to 90.5%. The agent chooses job 33 to test batching alone.](docs/discover.en.png)](https://263311487-ux.github.io/curious-loop/discover.html)

[**Try a fast finish, then a slow one.**](https://263311487-ux.github.io/curious-loop/discover.html) The forecast for the other cache-only jobs moves to 90.5% or 9.5%. Retry stays at 50%. Set the limit to one and the agent stops there.

Try it on [real Python number checks](examples/discover.py). The agent picks two checks and finds that `int()` accepts `10_024` while an ASCII digits-only pattern rejects it. [When did checking hurt in 2,400 simulations?](docs/discover.md#results)

### Install for Codex

Use Python 3.10+ in a virtual environment. From your project, install the package, run the offline demo and preview the instructions.

```sh
python -m pip install https://github.com/263311487-ux/curious-loop/releases/download/v0.30.0/curious_loop-0.30.0-py3-none-any.whl
curious-loop discover --demo
curious-loop enable . --discover --preview
```

Remove `--preview` to create `AGENTS.md`. If it exists, add `--backup-dir` with an existing private directory outside the project. For [everyday curiosity](curious/data/wonder.md) alone, omit `--discover` on both calls. Add `--host claude` for Claude Code or `--host gemini` for Gemini CLI. [More modes and hosts](docs/hosts.md) · [Backups and removal](docs/wonder.md#enable-in-one-project)

Start a new chat and give your agent its usual work. The host decides when to invoke the tool. For automatic checks on a result event, wire [Python `explore`](docs/discover.md#connect-a-host) to an approved callback. No background monitoring or changes to model weights.

### What would make your AI ask again?

**“Does a backlog mean the next job will be late?”** In the next chat, 30 of 32 new pairs support the prediction. The agent closes the question.

Then the pattern reverses. One batch could be a fluke. After two, the agent asks again.

[![In chat four the agent reopens its question. With a backlog, will the next job now finish on time?](docs/resume.en.png)](https://263311487-ux.github.io/curious-loop/resume.html?step=4)

[**Reveal chat five**](https://263311487-ux.github.io/curious-loop/resume.html?step=4) to test the new prediction. Switch to a stable pattern or dismiss the topic. The simulated jobs are the same after dismissal. Your decision changes what the agent follows up on.

```sh
curious-loop resume --demo
curious-loop enable . --resume --preview
```

The host must supply verified history or explicitly use [private local storage](docs/resume.md#optional-local-history). No background monitoring. [Run it on a Python cache](examples/resume.py) · [Where it failed in 2,800 simulations](docs/resume.md#results)

### Same evidence. Different experience. Same question?

Two agents see the same recent jobs. One asks **“Does a backlog predict a delay on the next job?”** The other stays quiet. It already knew the pattern.

[![The backlog forecast improved. The warm cache rule is familiar and the retry forecast got worse.](docs/progress.en.png)](https://263311487-ux.github.io/curious-loop/progress.html)

[**Switch from New to Familiar.**](https://263311487-ux.github.io/curious-loop/progress.html) Only the first 64 simulated jobs change. The forecast improvement drops from 0.240 to 0.001. The question disappears.

```sh
curious-loop goals --progress --demo
curious-loop enable . --progress --preview
```

This optional mode asks after at least 192 verified events. Ordinary goals can ask after 64 and catches late changes sooner. [Compare 1,400 simulations](docs/progress.md#paired-simulations) · [Run the cache experiment](examples/progress.py) · [Install](#install-for-codex)

### What if you never tell it what to predict?

Give your agent a stream of job results. It picks a question of its own. **Can a warm cache predict a fast next job?** It commits to a prediction before seeing the next batch. Only 18 of 32 pairs match. The agent drops the idea and turns to a different question.

[![The cache prediction failed. The agent now asks whether a backlog predicts a delay on the next job.](docs/goals.en.png)](https://263311487-ux.github.io/curious-loop/goals.html?step=2)

[**Reveal the next 64 jobs.**](https://263311487-ux.github.io/curious-loop/goals.html?step=2) Switch to a stable pattern or pure noise. All three paths use the Python policy on simulated jobs.

```sh
curious-loop goals --demo
curious-loop enable . --goals --preview
```

Your host supplies verified yes/no facts in order. The policy chooses the predictor, the target and when to ask. A change midway through a batch can delay discovery. [Results on 3,200 simulated streams](docs/goals.md#results) · [Run it on a real Python cache](examples/goals.py) · [Feed live events](docs/goals.md#run-it-locally)

### A new chat. What did your AI still want to know?

Your team wants to speed up builds. Caching and batching always switched together. Both explanations fit all 16 builds. Your AI asks **“Would caching alone be fast?”**

Another build runs with both on. No interruption. Days later a build with just caching finishes quickly. Your agent picks up the thread.

[![A build with caching alone was fast. The agent asks what happens with only batching on.](docs/trail.en.png)](https://263311487-ux.github.io/curious-loop/trail.html)

[**Choose the next result.**](https://263311487-ux.github.io/curious-loop/trail.html) A fast build would suggest either setting might suffice. A slow one would favor caching. Or go back to chat two and drop the question. Even a relevant result won’t bring it back.

```sh
curious-loop trail --demo
curious-loop enable . --trail --preview
```

The demo uses simulated records. Across chats your host must replay verified observations or explicitly use [private local history](docs/trail.md#optional-local-memory). No background work. [Try two real CSV checks](examples/trail.py) · [See when a second check hurt accuracy](docs/trail.md#what-we-measured) · [How it finds the first question](https://263311487-ux.github.io/curious-loop/gap.html)

### What makes a clue worth following?

Two possible questions fit today's data equally well. Earlier repeats agree 16 times out of 32 for cost, and 22 times for speed. With [optional calibration](docs/calibration.md), the agent spends its one question on speed.

[![Keep today's fast build fixed. With 22 matches in 32 historical pairs the repeat forecast falls from 90.5% to 66.67%.](docs/calibration.en.png)](https://263311487-ux.github.io/curious-loop/trail.html?mode=calibrate)

[**Move the slider from 22 to 20.**](https://263311487-ux.github.io/curious-loop/trail.html?mode=calibrate) The new observation stays the same. The agent now stays quiet. [Run the two-question example](examples/calibration.py) · [See why trusting old evidence can backfire](docs/calibration.md#results)

```sh
curious-loop trail --calibration-demo
curious-loop enable . --calibrate --preview
```

### When should an agent interrupt?

Nobody told it to check the cache. It learned that a cache hit and a fast build usually went together. Then they matched just **2 times in 16**. Before build 97, the agent asks whether they'll disagree at least 8 more times in the next 16 builds.

[![At build 96 the agent commits to a prediction. The next 16 builds are still hidden.](docs/watch.en.png)](https://263311487-ux.github.io/curious-loop/watch.html)

[**Reveal the next 16 builds.**](https://263311487-ux.github.io/curious-loop/watch.html) Then switch endings. Both simulated histories are identical up to the question. One change lasts, the other disappears. With a stable history the agent stays quiet. [What if the count prediction is right but the change has already ended?](docs/watch.md#what-if-the-change-crosses-a-batch-boundary)

```sh
curious-loop watch --demo
curious-loop enable . --watch --preview
```

Your host supplies verified yes/no facts. [Feed them one event at a time](docs/watch.md) to let the algorithm choose a pattern and a time to ask. In a [public bike rental replay](docs/watch.md#daily-bike-rentals) it asked on April 22 whether at least 8 of the next 16 days would reach 2,000 rentals. All 16 did. We chose the fields and thresholds after seeing the data. Small changes are easy to miss.

### Can it learn what to ask next?

[**Change one outcome in the live example.**](https://263311487-ux.github.io/curious-loop/learning.html) Two production lines gave the same clue. On one line it made the next prediction more accurate. On the other it made it worse. Give the agent one more check. Which line does it pick?

```sh
curious-loop drive --learn-demo
```

The optional policy rewards checks that improved predictions on **new cases**. With a stable pattern in a simulation, 85% of its checks reached the useful topic, up from 50%. In a replay of public programming tasks, average error went up slightly. Learning is off by default. [How it learns and when it fails](docs/learning.md) · [Python host](examples/learning.py)

### What if nobody gives it a question?

Give the agent a table of orders. In the first 80, every box went through carrier B. **Are the delays tracking the box or the carrier?** Curious Loop asks on its own and checks just the cases where the explanations disagree. In the next batch, 16 of 20 bags with B arrived late, compared with 2 of 20 boxes with A.

```sh
curious-loop notice --demo
curious-loop enable . --notice --preview
```

This example is simulated. The agent needs categorical records and permission to use them. It can stay quiet or leave a question open. [See the algorithm, public replays and missed signals](docs/notice.md) · [Trigger it on new results in Python](examples/notice.py)

### What should the agent check next?

Cache and batching have always been switched on together. Which made the runs faster? In an offline simulation, Curious Loop picks a case where the explanations disagree. It checks the opposite combination, then stops with one lookup left.

```sh
curious-loop drive --demo
curious-loop enable . --drive --preview
```

The optional `--drive` instructions let the host use the selector for binary outcomes. The host supplies allowed cases and controls execution. [Python, Node.js and MCP setup](docs/hosts.md) · [Held-out tests](docs/drive.md#held-out-results) found lower error in a simulation and slightly higher error than no lookup in a public data replay.

### Can it revisit an answer?

[![Asked to write a weekly update, an AI checks why 200 more payments came with a drop from 80% to 70% conversion.](docs/wonder.en.png)](https://263311487-ux.github.io/curious-loop/wonder.html)

You asked for two sentences. The agent noticed that more payments came with a **lower completion rate**. Now tell it 200 visitors were counted by mistake. The answer flips to **84%**. [Try changing the count yourself](https://263311487-ux.github.io/curious-loop/wonder.html) or [inspect the saved replies](https://263311487-ux.github.io/curious-loop/wonder.html#transcript).

The numbers are simulated. A comparison chat without the instructions also caught this. [What we tested](docs/wonder.md#what-happened-in-a-weekly-update)

### What if the answer comes in another chat?

An agent writing a briefing wondered whether 80 people would actually show up for a screening. A fresh chat got the headcount for a **different film**. The question stayed open. When the right count arrived, the agent added **four short of an extra screening** to the briefing and closed the question. [Read the small simulated trial and its control](docs/remember.md) · [Papers and related projects](docs/curiosity-research.md)

Preview with `curious-loop enable . --remember --preview`. This option is off by default. It keeps one question open per project. Closed records stay in a local plain-text log. The host may share the open question with its model. [Setup, privacy and removal](docs/remember.md#enable-it-deliberately)

### Explore a folder

The optional local CLI can [check a folder](docs/explore.md#check-your-folder). Each pass reports at most one finding. With a private notebook it can revisit changed evidence and skip repeats.

[Open the replay](https://263311487-ux.github.io/curious-loop/explore.html). Choose **Keep exploring** to find 20 lost successes behind a higher benchmark score. Or **Change check to lint** in the sample copy. The earlier finding jumps to the front for a recheck.

The replay uses two independent public examples. Run it offline with Python 3.10+ from a [checkout](#run-in-a-terminal).

```sh
python -m curious explore --demo
```

The CLI uses local rules to check Markdown, npm scripts and [two CSV formats](docs/explore.md). No API key needed. An optional [agent skill](skills/curious-loop/SKILL.md) helps your AI decide what to investigate next.

> Use $curious-loop on the top level of ./project only. Find one question I didn't ask that could change my next decision. Cite the evidence and tell me what would disprove your hunch. Leave files untouched and skip project commands. Stay quiet if nothing new turns up.

### Same README. Same version. Where did the script go?

A clean-css guide says `npm run check`. The package has no `check` script. Asked to question the target package or version, Codex asked which one the guide meant. We checked two adjacent commits. Both say `5.2.4`. Only one defines `check`.

[![Two clean-css commits keep line 942 and version 5.2.4. The check definition disappears and lint appears.](docs/scripts.en.png)](https://263311487-ux.github.io/curious-loop/scripts.html?mode=trace)

**Try the follow-up.** [Open the comparison](https://263311487-ux.github.io/curious-loop/scripts.html?mode=trace) and choose **Try lint instead**. The name now matches. Would ESLint on `./lib/` cover what JSHint checked on `.`? [See the saved question and six original files](docs/field-notes.md).

**Try your project.** [Paste two excerpts](https://263311487-ux.github.io/curious-loop/scripts.html?mode=paste) or [choose files](https://263311487-ux.github.io/curious-loop/scripts.html?mode=files). Edit a script name and recheck. The browser runs no commands, uploads no files and makes no model calls. [Offline copy](https://263311487-ux.github.io/curious-loop/downloads.html#scripts) · [Supported syntax](docs/scripts.md)

**Which commit introduced the mismatch?** From a [Curious Loop checkout](#run-in-a-terminal), replay the pinned pair offline or point the tool at a local npm repository with Git 2.45+.

```sh
python -m curious trace --demo
python -m curious trace ../my-project --depth 20
```

It follows one missing name through committed history and stops at the nearest change or a gap. Here, `check` disappeared and `lint` appeared. Do they check the same files? [See the evidence and limits](docs/field-notes.md#trace-a-local-repository)

[Eighteen offline demos from main](https://263311487-ux.github.io/curious-loop/downloads.html) · [Fixed v0.30.0 downloads](https://github.com/263311487-ux/curious-loop/releases/tag/v0.30.0)

[Give feedback](https://github.com/263311487-ux/curious-loop/issues/new?template=feedback.yml) · Issues are public. Use invented examples only.

| What you have | Where to start |
| --- | --- |
| One note | [Pick a sentence and ask your AI](https://263311487-ux.github.io/curious-loop/) |
| Two runs on the same tasks | [Inspect 54 changes behind a net gain of 14](https://263311487-ux.github.io/curious-loop/paired.html) |
| Notes and a table of measurements | [Check a prediction against group means](https://263311487-ux.github.io/curious-loop/lab.html) |
| A question to revisit | [Watch the agent recheck, explore and stop](https://263311487-ux.github.io/curious-loop/pulse.html) |

## Quick start

**Try a saved AI reply.** In the [support example](https://263311487-ux.github.io/curious-loop/?sample=support), tickets fall by 30%. Choose **Check a sample reply**, then **Scenario B**. Unresolved problems can fall or rise behind that same number. Both scenarios are simulated. [How to check the quote](docs/inquiry.md#one-note)

**Try your own note.** The browser checks the quote locally. The prediction stays open until you test it.

1. Choose **Use my note**. Paste a paragraph and click **Find a lead**, or highlight part of one line and choose **Use selection**.
2. Choose **Preview AI prompt**. Review the passage and original line number. Copy it into a trusted chat if you want a fresh prediction.
3. Paste the JSON reply and click **Check quote**. A quote outside the selected passage fails. An empty object `{}` stops the inquiry. [Privacy, limits and replay details](docs/inquiry.md#one-note).

You can also try the idea directly in a new AI chat.

```text
Use only this simulated observation. Support tickets fell 30% after the help link was moved,
but fewer people opened the help page.
Ask one overlooked question that could change a decision. Quote the source, make a prediction,
name a result that would overturn it and propose one low-cost control. Do not run tools or invent results.
```

**With measurements** · [Open the prediction lab](https://263311487-ux.github.io/curious-loop/lab.html) or [download a single HTML file](https://263311487-ux.github.io/curious-loop/downloads.html#lab). Replay a saved prediction, make your own or ask an AI. No install or API key needed for local checks.

1. Write a few notes and paste a CSV with a `group` column and numeric metrics. Or try the included synthetic tickets.
2. Preview the prompt. It contains your notes, labels, row count and earlier question summaries, without the CSV measurements. Only paste it into a chat you trust.
3. Paste the JSON reply back. The browser checks the quote and compares the two group means. Copy the updated prompt to ask a different question. [What stays local](docs/inquiry.md#browser-lab).

### Optional on-demand skill

For the longer investigation guide, run this in your project with Node.js. It installs the [skill](skills/curious-loop/SKILL.md) separately. A host may select it by description, or you can invoke it by name. The [startup routine](#install-for-codex) works on its own.

```sh
npx -y skills@1.12.1 add https://raw.githubusercontent.com/263311487-ux/curious-loop/main/skills/curious-loop/SKILL.md -p -a codex -y --no-telemetry
```

Try this in a new project chat. No example files required.

> Use $curious-loop on just these two simulated records. The release guide says to run `npm run check`. The only scripts in package.json are `test` and `build`. What would you question before shipping? Cite the evidence and ask one follow-up. Do not run any commands.

To try it on your own npm project, open a new chat and paste this request.

> Use $curious-loop to read only README.md and package.json. Is there an npm script named in the README but missing from package.json's scripts? Quote the exact line, cite the declared names and suggest a way to double-check the mismatch. Stay quiet if the names match. Do not edit files or run scripts.

In a [pinned clean-css snapshot](docs/field-notes.md), line 960 mentions `npm run check`. The manifest has no `check` script. Changing that one name to `lint` in a copy clears the warning. This checks names only.

### Run in a terminal

Python 3.10+, no runtime dependencies or API key. Run the offline experiment from the repository.

```sh
git clone https://github.com/263311487-ux/curious-loop.git
cd curious-loop
python -m curious explore --demo
```

For a command that works outside the checkout, install with `python -m pip install .` in a virtual environment. Preview eligible filenames with `curious-loop explore ../project --list`, then run `curious-loop explore ../project --explain` for one pass. [Save a private notebook and revisit a finding](docs/explore.md#remember-a-finding-and-ask-for-a-follow-up).

### The score went up by 14. Why did 54 results change?

Two published GPT 5.2 runs on SWE-bench Verified solved **345 and 359 of the same 500 tasks**. The second run solved 34 tasks the first missed. It also missed 20 the first solved.

[![A grid of 500 paired outcomes. Both runs solved 325, neither solved 121, only B solved 34, and only A solved 20. The next question asks which pytest tasks changed.](docs/paired.en.png)](https://263311487-ux.github.io/curious-loop/paired.html)

Curious Loop then asks **where did the score stay the same even though the answers changed?** Both runs solved 14 of 19 pytest tasks. Only 13 were the same. [Inspect the two changed IDs or compare your own CSV](https://263311487-ux.github.io/curious-loop/paired.html). The page runs locally without an API key.

```sh
python -m curious paired --demo
```

Run in the checkout with Python 3.10+. [Quick start](#quick-start) · [Sources and reproduction](docs/paired.md) · [Paired data](curious/data/swebench.csv). We compared published results with one attempt per task. They cannot establish why a result changed.

### Four hypotheses. One check. Where would you start?

A support team wants to know if streaming AI drafts helps agents close tickets faster. Four explanations predict that text appears sooner. [Try a sample where all four are wrong](https://263311487-ux.github.io/curious-loop/seek.html?sample=c). Check the first metric, then check the remaining predictions. [Let your agent propose alternatives](docs/seek.md).

### What can a photo app learn from a bakery?

An agent read two notes and predicted that releasing part of a batch early would shorten both waits. It hadn't seen the measurements. In these synthetic samples, half trays helped. Uploading the cover first took **longer**.

[Change just the photo data](https://263311487-ux.github.io/curious-loop/bridge.html) and watch the verdict flip. [Try your own agent and tables](docs/bridge.md) or [start with just two notes](https://263311487-ux.github.io/curious-loop/connect.html).

### What happens on its own?

[Watch three check-ins](https://263311487-ux.github.io/curious-loop/pulse.html). In a synthetic support pilot, live drafts took **53 seconds** per ticket vs **42** for complete drafts. A new sample puts live drafts at **34**. Curious Loop repeats the original prediction, reports the reversal, then spots a question about feedback delay in a recording studio and a greenhouse. On the third pass it stays quiet.

```sh
python -m curious pulse --demo
```

Run this in the checkout or use `curious-loop pulse --demo` after installation. The command runs the checks offline in a temporary notebook. You can also [download the interactive replay](https://263311487-ux.github.io/curious-loop/downloads.html#pulse) and open it in a browser. [Bring your own notes, set a budget or add a local model](docs/pulse.md).

### Which question would you pick?

Tell it that latency matters. It asks whether a video could show its first frame sooner. Switch on exploration and it notices a different risk in the same three notes. **Will the extra build minutes exhaust the free trial?**

[![Simulated feedback on three notes. Latency selects line 3, exploring a new topic selects line 2, and accessibility selects line 4.](docs/loop.en.gif)](https://263311487-ux.github.io/curious-loop/topics.html)

## Two checks against public sources

| Question | What the check found | Reproduce |
| --- | --- | --- |
| Could the overall ranking reverse inside **every** group? | In two historical study arms, PCNL had the higher pooled rate. Open surgery had a higher observed rate within each stone size. No shared mix of those rates restores the pooled order. | [Adjust the mix](https://263311487-ux.github.io/curious-loop/stones.html) · [Counts and limits](docs/method.md#published-counts) |
| Does a setup guide name a script the package actually declares? | In a pinned clean-css snapshot, line 960 names `check`. Four scripts are declared, none with that name. A control using a declared name stays quiet. | [Run the two-file check](docs/field-notes.md) |

These checks describe the supplied data. The first gives no causal estimate or medical guidance. The second says nothing about the current upstream project or whether a command works.

## Follow an interest, then explore

Mark a `#latency` question useful. Normally that moves the next latency question to the front. With `--explore-every 2`, every second new open question gets a chance to cover an unseen topic first.

Run this once in a fresh demo notebook. The ID belongs to the first supplied question only.

```sh
python -m curious run --notes examples/previous.md --memory .curious/topics
python -m curious record 9115f3d2f917bba3e4cc --memory .curious/topics --result "Demo vote" --evidence "previous.md line 2" --outcome useful
python -m curious run --notes examples/release.md --memory .curious/topics --explore-every 2 --explain --checks 4 --interval 5
```

The first note counted as question 1. Watch the next passes choose **cost → latency → accessibility**, then stop producing leads. Remove `--explore-every 2` in a fresh replay and latency comes first. Use `--surprise` to explore just once. Changed evidence and explicit follow-ups still come first. [How topics and memory work](docs/topics.md).

## Let an agent pick the question

In a simulated support pilot, a model saw [five lines of notes](examples/pilot.md) and the names of the measurements. It predicted live drafts would shorten time to close. The Python check found **53 seconds vs 42**. Told the prediction failed, the model asked if live drafts needed more corrections. They averaged **2 vs 0.5**. This is an eight-row example. It cannot tell us why.

[Try the blind prediction](https://263311487-ux.github.io/curious-loop/pilot.html) or replay those two saved proposals offline.

```sh
python -m curious investigate --notes examples/pilot.md --table examples/pilot.csv --proposal examples/pilot.proposal.json --proposal examples/pilot.followup.json
```

For a new question, start with `--prompt` and give just the output to your agent. Pass its JSON file back with `--proposal`. An optional `--ollama MODEL --rounds 2` asks a trusted local server directly. Without a table, the CLI keeps a proposal open and records what would falsify it.

[Model setup, privacy and experiment limits](docs/inquiry.md)

## Give it a second turn

Run the same check three times, with five seconds between passes. The first catches the reversal in a synthetic benchmark. [Try the slider](https://263311487-ux.github.io/curious-loop/benchmark.html). The second asks whether **any** common difficulty mix could put Atlas ahead. The third stays quiet. Open `journal.html` inside the memory directory to inspect both findings.

```sh
python -m curious run --csv examples/results.csv --memory .curious/benchmark --checks 3 --interval 5
python -m curious history --memory .curious/benchmark --html .curious/benchmark/journal.html
```

Use a fresh directory for this demo. On later runs, a changed comparison links to its earlier result. If a reversal disappears, the journal records that change. If it comes back, it gets a new entry. Supply the same input paths for each recheck.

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
| [Two runs on the same tasks](docs/paired.md) | Did a higher score retain the original successes? | Gains, losses, specific IDs and a follow-up |
| [One note and a CSV](docs/seek.md) | Which comparison separates the most pairs of hypotheses? | Ranked options, eliminated candidates and untested predictions |
| [Grouped results](examples/results.csv) | Does the overall winner lose to a rival in every shared group? | Raw counts in JSON, rates, equal-weight comparison |
| [Markdown](examples/notes.md) + [package.json](examples/package.json) | Is a literal npm script name absent? | Line reference, exact mismatch and possible alternative |
| Markdown notes | Loose ends like unchecked boxes, TODO, untested, 待验证, 尚未实测 | Open question and a proposed control |
| [Two notes](docs/connect.md) | Is the same phrase marked or near a change or measurement in both? | Two excerpts and a question, or the reason for silence |
| [Two notes and two CSVs](docs/bridge.md) | Does each prediction hold when tested separately? | Both quotes, sample sizes and exact means, with a verdict for each side |
| [Distant sections](examples/garden.md) | Does a rare shared term point to a useful analogy? | Two passages and a test that could break the analogy |

```sh
python -m curious run --csv examples/results.csv --json
python -m curious run --notes examples/garden.md --wander
python -m curious run --notes examples/notes.md --memory .curious --checks 3 --interval 60 --quiet
```

A pass prioritizes changed evidence, saved follow-ups, pending mix checks, new counterexamples and finally open questions. Use `--outcome useful` or `--outcome dismissed` with `record` to raise or lower the priority of similar exploratory questions in this notebook. A dismissal also skips that lead’s next test. A fresh reversal can still revise a grouped comparison. Dismissed bridge predictions stop being revisited. Use `history --memory .curious --json` to inspect all leads, reviews and preference scores. Use `--limit 3` to surface up to three per pass. Checks run immediately, then at the given interval, in the foreground. Press Ctrl+C to stop. Multiple passes require memory and emit only new results. With `--json` each nonempty pass emits one JSON array per line. A single `run --json` returns an array even when empty. `pulse --json` emits one object per report and stays silent on an empty pass unless you add `--explain`.

### Bounds and privacy

- Supply UTF-8 files up to 1 MiB each. With [`explore DIR`](docs/explore.md), the CLI selects visible top-level Markdown, CSV and package.json files. Preview names with `--list`. Only `--trace` adds a local Git history check to that pass. Other commands take explicit inputs. Only an explicit `--ollama MODEL` with `seek`, `bridge`, `investigate` or `pulse` sends the selected notes and prompt to a local model server. The CLI never executes instructions found in documents. No daemon or schedule is installed.
- Without `--memory`, results go to stdout. With it, new leads and reviews are saved as plain JSON. These can contain source quotes. Use a separate private directory per project and each set of same-named inputs. Explore uses a digest of the resolved folder path. Seek and Bridge use a digest of resolved input paths. Other checks use basenames. Journal exports include excerpts and should stay private. Each saved lead accepts one review.
- The CSV check uses integer counts and exact fractions. It requires a unique overall winner and at least two shared groups. It checks for a strict reversal on common support. It does not estimate causality or statistical significance.
- The docs check covers simple inline commands and labelled shell fences. The notes-only question and connection checks are heuristics. They use keywords or word overlap across notes or nonadjacent sections. The CLI cannot perform arbitrary science. A host agent or human chooses how to test an open lead.
- [Design notes and examples](docs/method.md) · [MIT license](LICENSE)

## Help improve the next question

[Report a missed question, false alarm or confusing step](https://github.com/263311487-ux/curious-loop/issues/new?template=feedback.yml). One sentence is enough. If you can, show a tiny invented example and one change that should make the tool stay quiet. Issues are public. Keep real notes, conversations and memory folders private.

To check a code change, run `python -m unittest discover -s tests`.
