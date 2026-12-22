# What should an agent check first?

[Try the surprise sample](https://263311487-ux.github.io/curious-loop/seek.html?sample=c) · [中文上手](#中文上手)

Four explanations predict that a live draft shows the first word sooner. If you want to tell them apart, that prediction is useless. If you want to catch an assumption **all four got wrong**, it can be the most important one to check.

## Try three samples

Click **Check this metric**, then **Check remaining metrics** when only one explanation remains. Switch samples to run the same predictions against different measurements. The page runs locally and uses three bundled simulations. It makes no model calls.

| Sample | Live vs complete, mean close time | Automatic checks with default settings | After checking every prediction |
| --- | --- | --- | --- |
| [A](../examples/pilot.csv) | 53 vs 42 seconds | Close time leaves D | D fits all three directions |
| [B](../examples/revised/pilot.csv) | 34 vs 42 seconds | Close time leaves A and B. More edits leave B | B fits all three |
| [C](../examples/unexpected/pilot.csv) | 53 vs 42 seconds | Close time leaves D | First text takes 9 vs 6 seconds. No scenario fits |

Each group has four simulated tickets. The letters follow the order of the [saved scenarios](../examples/pilot.hypotheses.json). Matching the direction of a mean cannot establish a mechanism, statistical significance or a result in another sample.

```sh
python -m curious seek --demo
python -m curious seek --demo --alternate --budget 1
python -m curious seek --demo --unexpected --audit
python -m curious seek --demo --prefer corrections --json
python -m curious seek --html offline-seek.html
```

Use Python 3.10+ from the checkout. After installation, replace `python -m curious` with `curious-loop`. Export to a new filename.

## Bring your own agent

Start with a short Markdown note and a numeric CSV. Keep measurements out of the note. The first command prints a prompt containing **the entire numbered note**, column names, group labels and row count. Inspect those before sharing the prompt. Numeric cells stay local. The second command runs a saved answer. For a new experiment, substitute your agent's JSON file.

```sh
python -m curious seek --notes examples/pilot.md --table examples/pilot.csv --prompt
python -m curious seek --notes examples/pilot.md --table examples/pilot.csv --proposal examples/pilot.hypotheses.json --audit --memory .curious/seek --json
```

- Use separate UTF-8 inputs with distinct filenames. The note can have up to 500 lines and 24 KiB. The CSV needs a `group` column, 1–16 numeric metrics, 2–64 groups and at least two observations per group. Maximum 10,000 data rows and 1 MiB.
- The agent can abstain with `{}`. Otherwise it supplies one question, an exact 4–400 character quote on its cited line, two distinct group labels and 2–6 named hypotheses. Each predicts the left mean relative to the right mean on **every** metric. Use `lt` for lower, `eq` for exactly equal or `gt` for higher. See the [JSON shape](../examples/pilot.hypotheses.json). Limit the reply to 16 KiB.
- To request one generation from a trusted local Ollama server, replace `--proposal FILE` with `--ollama MODEL`. It receives the same prompt at `127.0.0.1:11434`. Review [model privacy](inquiry.md) first. The tool verifies the quote and arithmetic. Assess the plausibility of the explanations yourself.

## Read the result

For each metric, count the pairs of remaining hypotheses that predict different directions. Pick the largest count. In the first round, close time and edits each separate five of six pairs. First text separates zero. Break ties with `--prefer METRIC` or, by default, explicit topic feedback in the notebook and then CSV column order. Feedback on a Seek result applies to the first selected metric.

Compare the two exact means, eliminate every mismatch, then score the unused metrics again. Stop at zero or one remaining candidate, no more disagreements, or the automatic limit (`--budget 1` to `3`, default 3). This limit counts **comparisons**. The local parser validates and aggregates the whole CSV up front. Only the predictions and tie order enter the first choice.

`--audit` separately checks every unused metric, even beyond the automatic limit. In JSON, `plan.remaining` gives the zero-based indices at the early stop. The top-level `remaining` includes any audit. Read `untested` alongside the status.

| Status | Meaning |
| --- | --- |
| `inconclusive` | Predictions remain unchecked or multiple candidates still fit |
| `counterexample` | Every candidate conflicts with at least one check |
| `measured` | One candidate matches all directions in this sample |

## Revisit a saved proposal

After the initial run with `--memory`, try either command. Keep both input paths and the private notebook the same. The first returns up to one changed result or `[]`. The second can also find [other leads](pulse.md).

```sh
python -m curious seek --notes examples/pilot.md --table examples/pilot.csv --memory .curious/seek --recheck --json
python -m curious pulse --notes examples/pilot.md --table examples/pilot.csv --memory .curious/seek --explain
```

Rechecks use the original hypotheses and the last saved limit, tie order and audit setting. No model is called. A change confined to untested metrics can pass unnoticed without an audit. A dismissed result, missing quote or incompatible schema skips that test. An unchanged check stays quiet. Each revision links to its predecessor. Keep the notebook private since records include quotes and comparisons.

Resubmitting the same proposal inherits its policy. To add an audit or change one setting, rerun with `--proposal FILE` and the desired flag. Omitting `--audit` later keeps an existing audit. Use a separate notebook for an independent run. New feedback affects ties on new proposals.

## What early stopping misses

```sh
python -m tools.evaluate_seek
python -m tools.evaluate_seek --json
```

Three mean comparisons with three possible directions each give 27 patterns. We count each once. The table totals the number of candidates left **after one comparison** across each set of patterns.

| Patterns | Count | First text first | Close time first | Edits first | Seek |
| --- | ---: | ---: | ---: | ---: | ---: |
| Match a scenario on all metrics | 4 | 16 | 6 | 6 | 6 |
| Match none | 23 | 20 | 30 | 30 | 30 |
| All | 27 | 36 | 36 | 36 | 36 |

In this example, always checking close time and then edits if needed reproduces all 27 default paths. It gives no evidence of an advantage over that fixed order. A [separate branching test](../tests/test_seek_browser.py) shows how a different set of hypotheses can change the second choice based on the first result.

With early stopping, three patterns eliminate every candidate. **Of the 24 patterns that leave one, 20 contradict that candidate on an unchecked metric.** An audit matches the full comparison on all 27. These counts describe this constructed example. Real-world frequencies are unknown.

## 中文上手

[打开意外样本](https://263311487-ux.github.io/curious-loop/seek.html?lang=zh&sample=c)。点「检验这一项」，实时组平均 53 秒关单，完整组 42 秒。四种解释里只有 D 预测实时组关单更慢。再点「复核剩余指标」，实时组平均 9 秒才显示第一个字，完整组只用 6 秒，四种解释都猜错了。切换到样本 A，D 能通过三项检查。样本 B 则需要先查关单时间，再查修改次数，最后剩下 B。每组只有 4 张模拟工单，方向吻合不能证明因果关系。

在仓库里用 Python 3.10 或更高版本运行以下命令。第一条不需要模型。第二条生成给 AI 的提示词。第三条复用[保存的提案](../examples/pilot.hypotheses.json)，也可以换成自己的 JSON。最后一条用相同路径和记忆目录复查，结果没变会返回 `[]`。

```sh
python -m curious seek --demo --unexpected --audit
python -m curious seek --notes examples/pilot.md --table examples/pilot.csv --prompt
python -m curious seek --notes examples/pilot.md --table examples/pilot.csv --proposal examples/pilot.hypotheses.json --audit --memory .curious/seek --json
python -m curious seek --notes examples/pilot.md --table examples/pilot.csv --memory .curious/seek --recheck --json
```

提示词包含全部带行号的笔记、列名、组名和行数。测量值留在本机。别把测量值写进笔记，分享前先检查内容。笔记限 24 KiB、500 行。CSV 需要 `group` 列和 1 至 16 个数值列，至少两组，每组至少两行。可把 `--proposal FILE` 换成 `--ollama MODEL`，向受信任的本地服务发起一次请求。

AI 需要给出原文引句、两个组名和 2 至 6 种解释。每种解释都要预测每项指标的左组均值比右组低（`lt`）、相同（`eq`）还是高（`gt`）。缺少合理依据时可以返回 `{}`。

每对解释只要预测不同，该指标就得一分。程序先查得分最高的一项，排除不符合的解释，再给剩余指标打分。同分时，`--prefer corrections` 让修改次数优先。没有手动指定时参考记忆中的明确反馈，再按表头顺序选择。对一次探索的反馈只记在首个选中指标上。

`--budget 1` 至 `3` 限制自动比较次数，默认 3 次。本机会先读完整张表。只剩一种解释但仍有指标没查时，结果是 `inconclusive`（暂无定论）。`--audit` 会额外检查全部未查指标，次数单列。全部解释都被排除时返回 `counterexample`。只有一个解释且所有方向都符合样本时返回 `measured`。

[Pulse](pulse.md#中文上手) 也能复查。复查沿用最近保存的次数上限、同分顺序和复核设置，跳过已驳回的记录，不请求模型。再次提交同一提案时可显式修改上限或同分偏好，也能补开完整复核。漏写 `--audit` 会保留已开启的复核。没开启复核时，只有未查指标发生变化就可能没有提醒。记忆里有原文和结果，请保存在私有目录。

### 复算全部组合

在仓库运行 `python -m tools.evaluate_seek`。三个指标各有更低、相同、更高三种方向，共 27 种组合，每种只计一次。3 种会直接排除所有解释，24 种在提前停止时剩下一种解释，**其中 20 种会在复核时被推翻**。全部 27 种的复核结果都与逐项核对一致。这些组合在现实中出现的频率未知。

这组例子里，固定先查关单时间、必要时再查修改次数，也能复现全部 27 条路径。它说明了提前停止的局限，不能证明动态选择比固定顺序更优。[另一个测试](../tests/test_seek_browser.py)只改变第一次比较的结果，展示第二次选择怎样随之改变。
