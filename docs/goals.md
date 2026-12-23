# What will your AI wonder about next?

[Interactive replay](https://263311487-ux.github.io/curious-loop/goals.html) · [中文说明](#中文说明) · [Python source](../curious/goals.py) · [Connect a host](hosts.md)

Feed the agent ordered facts. Leave out the question, the target column and any list of candidates. On the simulated jobs below, it picks speed, writes down a prediction and tests it on future jobs. When that prediction fails, it picks a different target.

| After job | Evidence available now | What the agent does |
| --- | --- | --- |
| 64 | Cache warmth matches **next** job speed in 30 of 32 pairs. | Ask whether it will predict speed better than the current job's speed does. |
| 128 | The match falls to 18/32. The forecast also loses to the baseline. | Reject the old rule. Ask whether a backlog predicts a delay next time. |
| 192 | The new rule gets 30/32 right. Probability error falls from 0.268 to 0.059 against its baseline. | Mark the new prediction supported and stay quiet. |

[Try a stable pattern instead](https://263311487-ux.github.io/curious-loop/goals.html?scenario=stable&step=2). The first 64 jobs and question are identical. The answer changes. [Try noise](https://263311487-ux.github.io/curious-loop/goals.html?scenario=noise) to see silence.

For fewer questions about familiar rules, [compare older and newer forecasts](progress.md). This optional mode needs three batches before the first question.

### Run it locally

```sh
curious-loop goals --demo
curious-loop goals --demo stable
curious-loop goals --demo noise
curious-loop enable . --goals --preview
```

In a checkout, replace `curious-loop` with `python -m curious`. For event-driven behavior call the policy directly when the host verifies a result. Here the generator stands in for the host.

```python
from curious.goals import Goals, simulated

session = Goals()
for event in simulated("switch"):
    for update in session.feed(event):
        print(update["at"], update["action"], update.get("question") or update["verdict"])
```

A foreground process can pipe one UTF-8 JSON event per line into `curious-loop goals --stream`. The first line might look like this.

```json
{"id":"job_1","facts":{"cache_warm":true,"fast":false,"backlog":false,"on_time":true}}
```

- Keep 1–8 boolean flags with identical names throughout one episode. Use Python identifiers of 1–64 characters for names and IDs. Reusing an ID with unchanged facts adds no evidence. A conflicting ID fails. Keep distinct IDs for genuinely different observations only.
- The CLI accepts up to 512 lines of 16 KiB each in stream mode. Updates flush at batch boundaries without waiting for the next line. The Python session accepts 512 distinct events. Both keep state only in memory.
- For replay send `{"events":[...]}` as UTF-8 JSON to `curious-loop goals` on stdin (1 MiB), [Node.js](../examples/drive.mjs) `curiosityGoals({ events }, executable)` or MCP `curiosity_goals`. Python `from curious.goals import goals` takes the list directly. Replay at most 512 records from the beginning in original order. Hosts can impose tighter message limits.
- The response includes `seen`, `status` and all previous `updates`. Deduplicate by episode, action **and** position. A review and a new question can share one position. Status is `learning` before 64, `waiting` with an open prediction, `quiet` with none open and `complete` at 512. More events can break silence. Only `complete` ends the episode.
- Use authorized, non-sensitive observations already available during normal work. Stop on dismissal. The host decides what to reveal and when to call. This routine reads no files, runs no experiments and schedules no work. [Project instructions](../curious/data/goals.md) are optional. They depend on a host following them.

### How a goal earns a test

1. Split each 64 new events into 32 disjoint pairs (1→2, 3→4, …). Ignore transitions across pairs. Try each directed pair of different fields, in both directions of association. A hit means equality for `same` and inequality for `opposite`. Require at least 24 hits and at least six true and six false values for both the current source X and the next target Y.
2. Check whether the target's current value Z already explains the association. Within each Z group, hold the margins fixed and permute Y. The exact one-sided tail counts assignments with at least the observed total hits across both groups. Multiply by `2 × fields × (fields − 1) × 7` and require `adjusted_p ≤ 0.05`. This includes both signs, retired directions and all seven possible discovery batches. The calculation assumes exchangeable labels within strata under the null. Time trends and dependent samples can violate that assumption.
3. Compare two forecasts for Y. One groups pairs by X, the other by Z. The estimated probability of true per group is `(true_count + 1) / (count + 2)`. Leave out each pair in turn and average squared probability errors (Brier score, lower is better). Require a reduction of at least 0.05. Pick the greatest reduction, breaking ties after rounding to 12 decimals by smaller adjusted tail, then field names. This is a selection score on the discovery batch.
4. Freeze the winning rule and both forecasts refit on all 32 pairs. `p_next_true` and `baseline_p_next_true` each list the false bin first and the true bin second. The next 32 pairs alone determine the review. `gain` equals `baseline_brier − brier`. The hit count scores the suggested equality or inequality. The Brier score uses the frozen probabilities.
5. If either X or Y lacks six of each value, return `inconclusive`. Otherwise support needs at least 24 hits, gain ≥ 0.05 and a one-sided conditional `review_p ≤ 0.05` for the frozen direction. This last check is per review. Reject if hits < 20 or gain ≤ 0. Remaining cases are inconclusive. Retire the ordered field pair for this episode regardless of outcome, even if the sign later reverses. A review batch can also suggest the next question, always tested one batch later. The final batch is reserved for review.

Use [watch](watch.md) to detect a broken same-event expectation or [gap](gap.md) to propose an untried setting when conditions and results have known roles. Goals searches a limited family of next-event predictions. It cannot infer causal effects, decide what your project values or measure subjective curiosity.

### Results

In a checkout, run `python -m examples.goals` for [an actual Python LRU cache](../examples/goals.py) under three controlled workloads. Each pair starts cold with a random first key. Initially the second lookup always requests A. The engine selects “first key A → second lookup hits”. Keep requesting A and it scores 32/32 on new pairs (supported). Randomize that second key and it scores 19/32 (rejected). Always repeat the first key and every second lookup hits, so the outcome has no variation (inconclusive).

Run `python -m tools.evaluate_goals --seeds 400` for [3,200 simulated streams](../tools/evaluate_goals.py). The eight scenarios reuse seeds 0–399. Each stream has 512 events and eight flags. The planted source, target and sign are random. Signals apply to every transition. The policy sees only the events. Brier averages include every review, including wrong guesses, and exclude silence. They measure performance on selected questions.

| Scenario | Streams with a question / 400 | Streams with any support / 400 | Reviews | Baseline → selected Brier |
| --- | ---: | ---: | ---: | --- |
| Independent random flags | 4 | 0 | 4 | 0.2458 → 0.3581 |
| Independent flags with 95% persistence | 0 | 0 | 0 | — |
| Shared probability ramp from 5% to 95% | 1 | 1 | 1 | 0.2730 → 0.1917 |
| Staggered readings of a weekly clock | 400 | 400 | 405 | 0.2397 → 0.0459 |
| Stable signal, 5% flips | 400 | 400 | 404 | 0.2626 → 0.0510 |
| Stable signal, 20% flips | 311 | 254 | 313 | 0.2590 → 0.1631 |
| Switch at event 65, 5% flips | 400 | 400 | 791 | 0.2606 → 0.2224 |
| Switch during events 66–128, 5% flips | 400 | 400 | 794 | 0.2601 → 0.1343 |

The switch replaces both fields. At a batch boundary, **367/400** streams chose the correct first rule at 64, rejected it and asked about the new rule at 128, then supported that rule at 192. With a uniformly random switch during the second batch, only **65/400** completed that exact sequence. The old rule can still describe much of a mixed batch. By 256 the new rule had support in 400/400 and 387/400 respectively, regardless of the old verdict. At 20% flips just 76/400 picked the correct rule at 64 and 254/400 supported it by the end.

The clock example has two sensors driven by the same weekly schedule, each with 2% noise. One predicts the other without causing it. Real event streams can have this problem. Replaying the first 512 daily records of [UCI Bike Sharing](https://doi.org/10.24432/C5W894) with the [four existing flags](watch.md#daily-bike-rentals) produced **zero questions**. Reproduce with the following optional network call from a checkout. [Fanaee-T, H. (2013), CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The thresholds were previously selected after inspecting this dataset.

```sh
python -c "from tools.replay_watch import fetch,event; from curious.goals import goals; print(goals([event(r) for r in fetch()[:512]]))"
```

## 中文说明

[按学习进展选题](progress.md#中文说明) · [试试三种情景](https://263311487-ux.github.io/curious-loop/goals.html?lang=zh) · [接入宿主](hosts.md#中文接入) · [算法源码](../curious/goals.py)

把工作中已获授权的有序记录交给 AI，不指定要预测哪一列，也不用列候选问题。模拟任务里，它先问缓存预热能否预测下个任务的速度。换一批任务，原规律只命中 18/32，概率预测也输给了只看速度的基准。它放下原问题，转而预测积压能否预示下次延迟。再看一批，命中 30/32，概率误差从基准的 0.268 降到 0.059。

在本地运行 `curious-loop goals --demo`，或加 `stable`、`noise` 比较稳定规律和纯噪声。用 `curious-loop enable . --goals --preview` 预览项目规则。模型是否主动调用取决于宿主。若要每到一条记录就触发，使用[上面的 Python 示例](#run-it-locally)，或在前台运行 `curious-loop goals --stream`，每行传入一条 JSON 事件。每行最多 16 KiB，最多 512 行。

- 每条事件只有 `id` 和 `facts`。所有事件共用 1–8 个真假字段。字段名和 ID 用 1–64 个字符的 Python 标识符。重复 ID 不重复计数，同一个 ID 内容变化会报错。
- Python 的 `goals(events)` 接收列表。命令行 `curious-loop goals`、Node.js 的 `curiosityGoals` 和 MCP 的 `curiosity_goals` 接收 `{"events":[...]}`。每次从头按原序传入，最多 512 条，命令行单次输入上限 1 MiB。不要输入隐私资料，也不要另行采集数据来凑批次。
- `updates` 包含历史动作。按本轮、动作、位置一起去重，同一位置可能先复核再发问。`learning` 表示还没攒够首批，`waiting` 表示等待复核，`quiet` 表示暂时没有新问题，`complete` 表示本轮结束。宿主负责提供历史并尊重用户叫停。工具不保存历史，也不在后台运行。

### 问题从哪里来

每 64 条新事件按原序组成 32 对，取第 1→2、3→4 条，以此类推。对不同字段的所有有向组合，分别检查同向和反向规律。当前信号 X 和下一条目标 Y 都要有至少 6 次真和 6 次假。规律至少命中 24 对。按目标当前值 Z 分组，在组内保持真假总数不变，计算随机排列能取得至少这么多次命中的单侧精确概率。乘上两个方向、所有有向组合和 7 个可提问批次后，仍需不超过 0.05。时间趋势、样本依赖会破坏组内可交换假设。

分别用 X 和 Z 的真假分组，以「真值次数加一，除以总次数加二」估计 Y 为真的概率。每次留出一对，用其余 31 对做预测。比较两套预测的概率均方误差（Brier 分数），挑出比基准至少降低 0.05、且改善最大的线索。用整批重新估计两套概率并固定下来，下一批才用于验证。

复核时，X 或 Y 缺少足够正反例就判为证据不足。否则要同时命中至少 24 对、误差比基准低至少 0.05，且该方向的单次条件检验 p 值不超过 0.05 才获支持。命中少于 20 对或误差没有改善就否定，其余保留判断。每个有向字段组合只问一次，即使后来方向翻转也不重问。复核时可以从这批数据找下一个问题，但必须再等一批才能验证。

### 实测与局限

- `python -m examples.goals` 实测 Python 缓存。每对查询开始前清空缓存，先随机查一个键，再固定查 A。AI 选出“第一次查 A 能预测下一次命中”。后续仍固定查 A 时命中 32/32。第二次随机查时只命中 19/32，原预测被否定。每次重复查同一个键时，第二次总能命中，缺少反例，证据不足。
- `python -m tools.evaluate_goals --seeds 400` 可复算[上表](#results)的 3,200 条模拟流。八种情景共用 400 个种子。每条有 512 个事件、8 个字段。每次变化都换掉原来的两个字段。5% 噪声下，变化恰逢批次边界时，367/400 在第 64 条选对、128 条否定旧规律并提出正确的新问题、192 条验证新规律。变化随机发生在第 66–128 条时，仅 65/400 做到。只看第 256 条前是否验证了新规律，两者分别是 400/400 和 387/400。固定批次会延迟反应。
- 20% 噪声时，400 条稳定规律中最终只验证了 254 条。纯噪声下提问 4 次，都没通过复核。两种读数跟随同一周历时，400 条都出现了受支持的预测，二者之间没有因果作用。上表的平均误差只计算实际发问并复核的记录。
- 使用原有四个字段回放 UCI 共享单车前 512 天，算法一次也没问。这套算法能在给定的真假信号里选择预测目标，无法据此推断主观体验或真实项目收益。
