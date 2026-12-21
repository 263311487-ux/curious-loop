# Curious Loop releases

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
