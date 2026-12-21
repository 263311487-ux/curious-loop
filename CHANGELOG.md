# Curious Loop releases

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
