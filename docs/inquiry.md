# Let your agent ask, then check its prediction

## Start without a model server

```sh
python -m curious investigate --notes examples/pilot.md --table examples/pilot.csv --prompt
```

Give only the printed prompt to an agent. It contains numbered notes, group and column names, a total row count, and up to six earlier question summaries from the same notebook and input basenames. It also includes up to eight nonzero preference scores for tags or metrics already present in this input. It omits numeric cells, computed means and per-group counts. The notes, names and previous answers can still give away outcomes. Use new evaluation data and a separate model context for a blind test.

Save one JSON reply in a new file, then use it in place of the supplied example below. A model can opt out by returning `{}`. The command does not execute suggested code, read paths from the reply or accept a model's proposed verdict.

```sh
python -m curious investigate --notes examples/pilot.md --table examples/pilot.csv --proposal examples/pilot.proposal.json --memory .curious/pilot
python -m curious history --memory .curious/pilot --html .curious/pilot/report.html
```

To replay a sequence, add a second or third `--proposal FILE` in order. Reusing a notebook suppresses repeated comparisons. Replaying an earlier question before a fresh one attaches the new lead to the first. Use a new filename for each HTML export.

## Use a local model

This is optional. With a trusted Ollama server running and a compatible model already installed, substitute its exact local name for MODEL.

```sh
python -m curious investigate --notes examples/pilot.md --table examples/pilot.csv --ollama MODEL --rounds 2 --memory .curious/pilot-local
```

The CLI contacts only 127.0.0.1 on port 11434. It checks /api/show for remote models before using /api/generate. It never installs a model or tries a fallback provider. You must trust the local service and its logging and forwarding settings. Set OLLAMA_NO_CLOUD=1 on the server for an independent restriction. The model must support JSON output and disabled thinking. Allow at most 1–3 generation requests, 1,024 generated tokens each and a 90-second socket timeout per operation. This is a request bound, not a total wall-clock limit. An empty or duplicate model reply stops the loop. Invalid output aborts the batch before writing its leads.

With no table, the model can ask a broader question. The CLI verifies an exact quotation and leaves the question open. [Example proposal](../examples/garden.proposal.json)

```sh
python -m curious investigate --notes examples/garden.md --proposal examples/garden.proposal.json
```

## What the check establishes

- Supply up to 500 lines and 24 KiB of UTF-8 notes. A proposal cites one exact substring of 4–400 printable characters on one 1-based line. Matching a quote does not establish that the question makes sense.
- The optional numeric table is a UTF-8 CSV up to 1 MiB with a group column and 1–16 numeric columns. Supply 2–64 groups with at least two complete rows each, at most 10,000 rows total. Decimal values are bounded to 30 digits, exponent magnitude 18 and at most 18 decimal places.
- Each test predicts that the left group's arithmetic mean is strictly greater (gt) or strictly less (lt) than the right group's. The code compares exact fractions. A tie contradicts a strict prediction. A matching mean is descriptive evidence for this sample. No confidence, effect mechanism or significance is inferred.
- With memory, the same metric and pair of groups in one input scope count as one comparison. Rewording or reversing it cannot produce a second result on the same table. A changed table can be retested with the same direction. The entire table text is fingerprinted, so even changes to unrelated rows or formatting can trigger a recheck. Use different notebooks for unrelated same-named inputs.
- Follow-up questions after seeing a verdict are exploratory. Testing another metric on the same eight observations is not an independent replication. The saved [first](../examples/pilot.proposal.json) and [second](../examples/pilot.followup.json) questions came from a separate agent that saw the notes and schema. It was told the first prediction failed before the second round. The public demo replays those questions with synthetic data, without live model calls.
