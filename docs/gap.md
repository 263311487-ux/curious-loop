# What comparison is missing?

[中文说明](#中文说明) · [Try build 17](https://263311487-ux.github.io/curious-loop/gap.html) · [Connect an agent](hosts.md) · [Source](../curious/gap.py)

Every fast build had both caching and batching on. Every slow one had both off. Sixteen observations still leave two empty cells. Which one could separate the explanations?

```sh
curious-loop gap --demo
curious-loop enable . --gap --preview
```

The engine proposes **cache on, batching off**. If caching predicts speed, the model gives this build a 95% chance of finishing fast. If batching predicts speed, it gives 5%. The replay lets you choose the result, then shows why the **opposite** setting can still be an open question.

## One real check in memory

Run `python -m examples.gap` from a trusted checkout. [The example host](../examples/gap.py) uses Python’s standard CSV writer. We deliberately start with eight values containing both a comma and a quotation mark, and eight containing neither. The two results are whether the writer quotes the field and whether it ends the row with CRLF.

1. The engine selects field quoting and asks what happens with a quotation mark alone. No target or possible tests were supplied.
2. Only after printing the proposal does the host serialize that one new field. The writer quotes it.
3. The comma-only case is still untested. A quotation mark could be sufficient, or either character could be sufficient. Both explanations fit every result so far.

This checks a real library on constructed inputs. The host permits one in-memory call. The core never executes an experiment.

## Host contract

```python
from curious.gap import gap, pair_predictor

records = [
    dict(id=f"job_{i}", conditions=dict(cache=x, batch=x), results=dict(fast=x))
    for i, x in enumerate([False, True] * 8)
]
proposal = gap(records)
assert proposal["action"] == "propose"
print(proposal["question"])
print(proposal["contrast"])
print(proposal["sensitivity"])

# Simulated outcome. In a live host, use only a fresh verified record.
new = dict(id="job_16", conditions=proposal["conditions"], results=dict(fast=True))
forecast = pair_predictor(records + [new], proposal)
print(forecast(dict(cache=False, batch=True)))  # 0.5
```

- Send `{"records":[...]}` to `curious-loop gap` on stdin (UTF-8, 1 MiB, close input), [Node.js](../examples/drive.mjs) `curiosityGap({ records }, executable)` or local MCP `curiosity_gap`. Python accepts the list directly. No files, credentials, network or background work are required.
- Use 0–512 time-ordered, independent, verified records. Each has exactly a unique `id`, 1–8 boolean `conditions` known before measurement and 1–8 boolean `results`. Use disjoint, consistent field names. Names and IDs must satisfy Python `str.isidentifier()` and be 1–64 characters long. Exclude sensitive data, duplicate evidence and fields that encode the answer. Hosts may log arguments.
- On `propose`, `target` names the result and `conditions` specifies one setting absent from the supplied records. `anchor` is an observed setting differing only in `changed`. A proposal can be impractical or even impossible. Check at most one case within existing permissions, otherwise leave it open. If the host already knows which checks are allowed and their cost, [drive](drive.md) can select from that list.
- On `stop`, inspect `reason`. There may be fewer than 16 rows (`short_history`), fewer than two varied conditions (`too_few_conditions`), no untried neighbor (`covered`), no qualifying disagreement (`no_contrast`) or no recent learning progress (`no_progress`). These outcomes do not establish that the problem is solved.
- Optional [experience](learning.md#host-contract) uses result names as topics. Pass it with `gap(records, experience=experience)` or as the `experience` field in the same request. It can prioritize a new topic, favor previously helpful checks, pause a topic or revisit it later. Only compare forecasts recorded before seeing independent outcomes. Keep topic definitions and prediction methods consistent. Experience cannot create a proposal without historical support.
- The request is stateless. Keep a proposal to evaluate it with later evidence. Track attempts and dismissed questions in the host. New records can rule out a proposed setting on the next pass. Do not retry the same inputs to get a new answer.

## How it chooses

1. Fit the [existing binary models](drive.md#the-decision-in-code) separately for each result on the latest 64 records or all available records if fewer. A condition needs at least four observations at each value. A condition or its inverse must match the result at least 85% of the time and have posterior weight ≥0.10.
2. Require each such association to pass a two-sided Fisher test (double the smaller inclusive tail). Multiply by the total number of condition/result pairs, including screened-out fields, and require `adjusted_p ≤ 0.05`. The correction concerns associations in one fixed table under the test assumptions. Repeated searches, duplicate evidence, selected features and time dependence limit its interpretation. It does not establish a causal effect or validate a prediction.
3. Flip one varied condition from a recent observed setting. Exclude every combination present anywhere in the supplied history. Among the surviving settings, require two supported rules that disagree. The strongest opposing pair maximizes the product of their weights times squared forecast difference. The changed field must participate in that pair.
4. Rank by expected information about model identity, `H₂(Σ wᵢpᵢ) − Σ wᵢH₂(pᵢ)`, across the original model family. Require at least 0.04 bits. Return one proposal, using sorted result names and sorted boolean settings to break exact ties. With experience, apply the learned topic priority to each result’s best proposal. The thresholds are design choices.

### What one answer cannot settle

The selection model puts a fixed 5% error on each single-condition rule. Its `p_true` also averages over constant and base-rate alternatives. In the demo, after a fast cache-only build, it estimates a **9.5%** chance that a batch-only build will be fast. A slow result gives **90.5%** instead.

The separate `sensitivity` check flips both competing fields and keeps the others fixed. It compares four equally weighted starting rules on the two signed conditions A and B. These are A, B, A AND B, and A OR B. Each has 5% error. Every correct prediction multiplies a rule's relative odds by 19 compared with a miss. With these priors the two disagreement directions are independent. One direction alone cannot update the other. The demo therefore gives **50%** for the opposite direction with either result. This number depends on those assumptions.

`seen` counts occurrences of the opposite setting in the entire input. `before`, `if_true` and `if_false` use the same latest 63 historical records at most, leaving one slot for a hypothetical result. The Python `pair_predictor` fits the frozen pair on up to 64 verified records and accepts a new condition dictionary. It can still be wrong if the real rule uses other fields, time, or a different interaction. A forecast of 50% does not imply a real coin flip.

## What we measured

Run these commands from a checkout. [The simulation](../tools/evaluate_gap.py) exposes only past records to the selector.

```sh
python -m tools.evaluate_gap --seeds 300 --start-seed 20000
python -m tools.evaluate_gap --short-noise --seeds 3000 --start-seed 20000
```

Each seed supplies 32 different settings with seven boolean conditions and three results. Two hidden conditions always coincide in history. One result follows a hidden single condition, both or either, with 5% flips. The other results are random. All three mechanisms share the exact same histories per seed. A fourth condition uses only random outcomes.

Over 300 fresh histories the selector picked the planted result and split the hidden pair **290 times**, abstaining 10 times. Uniform random selection split the pair 198 times and also chose the planted result 64 times. These are question-selection counts. Since a check reveals all three results, splitting the pair alone can be useful. The selector stayed quiet on all 300 noise histories.

Each active method can see all results from one new setting. Random selection samples uniformly among 96 untried combinations. Evaluate on 16 fresh cases per seed, four per hidden pair setting. Outcomes are freshly drawn even when a setting repeats. The table shows mean Brier error over **all three results**, including abstentions. Lower is better.

| Mechanism | No check, four rules | Random check, four rules | Proposed check, four rules | Proposed check, original model |
| --- | ---: | ---: | ---: | ---: |
| One input | 0.219547 | 0.208550 | 0.207236 | 0.194631 |
| Both required | 0.219547 | 0.212799 | 0.206337 | 0.246267 |
| Either sufficient | 0.219547 | 0.210610 | 0.207012 | 0.244974 |
| Random results | 0.256040 | 0.255894 | 0.256040 | 0.256040 |

All three four-rule comparisons freeze the same pair and result from history before choosing or seeing a check. They use the expanded predictor on that result only. The other forecasts use the original model. Without a proposal all forecasts use the original model. The rightmost column isolates the effect of changing the predictor for the same question. The original model does better when one input suffices and gets worse than no check under both interactions.

In development, a 16-row stress test with eight conditions, two of them identical, and eight independent random results triggered 32 proposals in 1,000 seeds. Adding the multiple-comparison screen reduced that count to zero on those same seeds. A further 3,000 seeds also produced zero. This is a narrow, constructed benchmark. The four alternatives were chosen after observing the original failure, and the new seeds use the same generator. No general performance claim follows.

## 中文说明

[打开互动演示](https://263311487-ux.github.io/curious-loop/gap.html?lang=zh) · [接入宿主](hosts.md#中文接入) · [运行真实 CSV 示例](../examples/gap.py)

过去 16 次构建中，缓存与批处理一起开就快，一起关就慢。算法从历史条件与结果中挑选问题，主动提出只开缓存。两种解释的预测分别是 95% 和 5%。这是简化模型的假设，无法直接说明因果。

**一次实验能回答什么？** 如果只开缓存也快，单条件模型会把「只开批处理也快」的预测从 50% 降至 9.5%。可如果任一项就够，这个推断就不可靠。把缓存、批处理、两者都要、任一即可四种解释放在一起，给它们相同的初始权重和 5% 的错误率，两个方向的预测相互独立。另一格的预测仍为 50%。这个数字取决于模型假设。

**试一次真正的核验。** 在源码目录运行 `python -m examples.gap`。宿主先在内存中用 Python 的 CSV 写入器处理 16 个刻意挑选的字段，逗号与双引号总是一起出现或一起缺席。算法选中「是否给字段加引号」这一结果，先提出只放双引号的对照。宿主随后才写入这个值，看到字段被加上了引号。只有逗号的情形仍未测试。

**输入。** Python 调用 `gap(records)`，命令行 `curious-loop gap` 从标准输入读取 UTF-8 JSON，最多 1 MiB。Node.js 的 `curiosityGap` 和本地 MCP 的 `curiosity_gap` 同样接收 `{"records":[...]}`。每份最多 512 条独立的已核实记录，每条仅含唯一 `id`、事前已知的 `conditions` 和事后核实的 `results`。两组各 1–8 个布尔字段，字段固定、两组名称不重叠。ID 和字段名为 1–64 字符的 Python 标识符。只传授权范围内的非敏感事实。可选的 [experience](learning.md#中文说明) 以结果名为主题，利用过去在新样本上的预测改善调整下一次选题。宿主保存真实反馈。

**算法。** 至少 16 条记录才开始。最近 64 条用于建模，每个条件的真假各至少 4 条。两条相互竞争的规则各自至少符合 85% 的观测、后验权重至少 10%，并通过对全部条件与结果配对校正后的 Fisher 检验。算法从近期一条记录出发，每次只改一项条件，排除整份历史里已经出现过的组合。在能让两条规则产生分歧的组合里，优先选预期信息增益最大的，最低 0.04 比特。没有合格的问题就停手。

`propose` 只是一项建议。宿主确认可行且已获授权后，最多核验一次。不要把建议当命令。对照中的 `sensitivity` 反转两个竞争字段，其他条件不变。为保证比较公平，三个分支都保留相同的最多 63 条历史。`stop` 可能表示样本不足、找不到对照，或过去的检查未带来预测改善。算法没有常驻进程，也不修改模型权重。

**复算结果。** [上表](#what-we-measured)是 300 组新历史，每组 7 个条件、3 个结果。三种有信号的情形共享同一份历史，算法有 290 次选中预设结果并拆开那对同步变化的条件，10 次未提问。随机对照有 198 次拆开条件，其中 64 次也选对结果。这个数字衡量选题。预测另用每组 16 个新样本评估，表中是全部结果的平均 Brier 误差，越低越好。只考虑单条件时，如果必须同时满足两项或任一项即可，查一次反而比不查更差。四规则模型改善了这两个情形，但在单条件情形中牺牲了部分精度。

短样本压力测试中，16 条记录、8 个条件、8 个随机结果，校正前 1,000 组中有 32 组触发提问。加入校正后，这 1,000 组和另外 3,000 组均未提问。四种规则是看到开发集失败后补入的，新种子仍来自同一模拟器。真实任务的误报和预测效果还需要另行验证。
