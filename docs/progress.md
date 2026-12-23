# What is your AI still learning?

[Change only the early experience](https://263311487-ux.github.io/curious-loop/progress.html) · [中文说明](#中文说明) · [Revisit predictions across chats](resume.md) · [Source](../curious/progress.py) · [Host setup](hosts.md)

Two agents see exactly the same jobs from 65 onward. One has seen the backlog pattern before. The other just learned it. At job 192, the second one asks **“Does a backlog predict a delay on the next job?”** The first stays quiet. You supply ordered facts. Neither agent receives a target, a candidate list or a reward for asking.

Use [ordinary goals](goals.md) for early discovery. Use **progress** when you have enough history and would rather spend your attention on predictions that recently improved. It takes 192 distinct events to ask and 64 more to review. Changes that arrive late can be missed.

## Try both histories

```sh
curious-loop goals --progress --demo
curious-loop goals --progress --demo familiar
curious-loop goals --progress --demo --cost 0.19
curious-loop enable . --progress --preview
```

In a checkout, replace `curious-loop` with `python -m curious`. The demo prints a short simulated timeline. Use `--demo stable` or `--demo noise` to try two other controls. In the [interactive version](https://263311487-ux.github.io/curious-loop/progress.html) the slider replays an entire episode with a different minimum improvement. In real work, set this value before the first event and keep it fixed.

| Job 192, same test cases | Old error | New error | Improvement | Decision at 0.05 |
| --- | ---: | ---: | ---: | --- |
| Warm cache → fast | 0.004 | 0.003 | <0.001 | Already predictable |
| Backlog → delay, new | 0.294 | 0.054 | 0.240 | Ask |
| Backlog → delay, familiar | 0.055 | 0.054 | 0.001 | Stay quiet |
| Remote run → retry | 0.146 | 0.292 | −0.146 | Forecast got worse |

The new backlog forecast also cuts error by **0.183** against using only the current job's punctuality. Both reductions must clear the threshold, so moving it from 0.18 to 0.19 silences the question. At the default threshold the new prediction then gets 30/32 fresh pairs right. The remote signal improves in the meantime. The agent picks that next, checks it at 320 and stops asking.

## Connect an agent

```python
from curious.goals import Goals
from curious.progress import simulated

session = Goals(progress=True, cost=0.05)
for event in simulated("shift"):  # Replace with verified events from the host.
    for update in session.feed(event):
        print(update["at"], update["action"], update.get("question") or update["verdict"])
```

- The event format is [the same as ordinary goals](goals.md#run-it-locally). Use only authorized, non-sensitive data. Each event has one stable local `id` and the same 1–8 boolean `facts`. Repeated IDs add no evidence. Keep distinct observations in their original order. The Python session holds up to 512 distinct events in memory. `curious-loop goals --stream --progress` reads up to 512 UTF-8 JSON lines, each at most 16 KiB, and flushes updates as they arise.
- For replay, use `from curious.goals import goals` then `goals(events, progress=True, cost=0.05)`. Send `{"events":[...],"progress":true,"cost":0.05}` to MCP `curiosity_goals`, [Node.js](../examples/drive.mjs) `curiosityGoals(request, executable)` or `curious-loop goals` on stdin. Supply the full ordered prefix each time, maximum 512 records. Keep requests under 1 MiB. The CLI also accepts `--progress --cost 0.05` with just `events` in JSON. Give each setting once.
- Omit `cost` for 0.05. It measures the smallest useful reduction in mean squared probability error (Brier points), from 0.01 through 1. The host still enforces permissions, money and time limits. This policy spends no money and schedules no work.
- Replay returns `seen`, `status`, `updates`, `cost` and the latest `profile`. Before 192 events the status is `learning` with an empty profile. Then each full batch produces one row per ordered pair of distinct fields. The live session exposes `session.profile`. Use the profile to inspect the decision. Only surface material new `updates`, once per episode and (action, at). A review and an ask can share one position. Stop on dismissal or `complete`. At `quiet`, later events from normal work can prompt another question.
- The optional [project instructions](../curious/data/progress.md) include the goals routine. Existing histories keep their original mode. To trigger the policy reliably, call it from the host's verified-result handler. An MCP registration alone never triggers a check. No weights or preferences are saved across sessions. The host must replay history to reproduce a decision.

## The decision

Split events into disjoint pairs (1→2, 3→4, …), 32 pairs per batch. For each current flag X and different next flag Y, let Z be the current value of that target. A model bins examples by a true/false input and forecasts the probability of Y being true as `(true count + 1) / (bin size + 2)`. These are simple local frequency estimates.

1. **Fit.** Train an older X model on events 1–64. Independently train a newer X model and a Z baseline on 65–128. Freeze all three. The newer model chooses the sign by comparing its true and false bins.
2. **Compare.** Score all three on 129–192. Each loss is the mean of `(predicted probability − outcome)²`. Define `progress = old_brier − brier`, `gain = baseline_brier − brier`, and `score = min(progress, gain)`. A useful but familiar signal has little progress. A surprising mistake alone earns no reward.
3. **Choose.** Require at least six of each value for X and Y in each batch. Ignore a flat new model. Require 24/32 sign matches on the scoring batch and the [conditional test](goals.md#how-a-goal-earns-a-test) given Z. The one-sided tail times `2 × fields × (fields − 1) × 5` must be at most 0.05. This covers both signs and all five opportunities to ask. No tail is computed below 24 hits. Of the pairs with score at least `cost`, select the highest score, breaking ties at 12 places by smaller tail and field names.
4. **Review.** Use the same three models on 193–256, without refitting. Probability arrays in an ask give the false bin first. Support requires enough examples of both values, 24 hits, both reductions at least `cost` and conditional p ≤ 0.05 for this one frozen sign. If either X or Y is too one-sided, return `inconclusive`. Otherwise reject below 20 hits or when either improvement is nonpositive. Remaining cases are inconclusive.
5. **Move on.** Retire the ordered pair, including the other sign, as soon as it is chosen. Slide forward by one whole batch. A review can coincide with scoring another relationship using the next three-batch window. At 512 the policy only reviews. Profile reasons are `selected`, `outscored`, `below_cost`, `weak`, `retired` and `complete`.

The statistical screen checks an association. It does not establish causation or test whether the difference between losses is statistically significant. Dependent observations or a shared clock can make an apparent improvement misleading. Comparing two windows can also reward a temporary shift in the environment. The extra review helps detect reversals.

## Results

### A measured cache

Run [`python -m examples.progress`](../examples/progress.py) in a checkout. A one-entry Python LRU cache starts cold for every pair of lookups. Only the policy for the second key in the first 32 pairs differs. One workload always requests A on the second lookup. The other requests a random second key initially, then A. Their final 192 calls are identical. The first session stays quiet. The second asks whether the first key being A predicts a cache hit, then scores 32/32 on fresh pairs. This is a controlled workload.

### Paired simulations

Run [`python -m tools.evaluate_progress`](../tools/evaluate_progress.py). Seven scenarios share seeds 0–199 for 1,400 streams of 256 events, each with eight flags. All except pure noise contain a perfect, persistent rule. A second rule uses two different flags, with random sign and 5% flips unless stated otherwise. Every transition carries the active rules. The selector never receives the hidden labels.

| Scenario, 200 streams each | Quiet at 192 | Chose new signed rule at 192 | Confirmed new rule at 256 | Ordinary goals confirmed by 256 |
| --- | ---: | ---: | ---: | ---: |
| Independent random flags | 199 | — | — | — |
| Both rules familiar | 199 | — | — | — |
| New rule from 65 | 9 | 191 | 191 | 200 |
| New from 65, 15% flips | 110 | 90 | 74 | 128 |
| Rule reverses at 65 | 8 | 192 | 192 | 170 |
| New rule from 129 | 165 | 34 | 27 | 190 |
| New from 65, reverses after 192 | 9 | 191 | 0 | 194 before reversal |

A correct choice needs the exact source, target and sign. The progress columns count the actual frozen forecasts (`native_new_supported`, default 0.05). Neither control had a supported prediction. Ordinary goals runs continuously from event 1 and can ask earlier. It had already verified 194/200 of the new rules from event 65 by event 192. That early advantage matters, especially if a new pattern arrives late. A reversal after selection defeated every new progress forecast.

**Can prior experience alone change the question?** The familiar, new-from-65 and reversed-at-65 streams are identical from 65 onward. At the same decision point (192), count paired cases where the selector stayed quiet on familiar history and chose the right new rule on the other history.

| Selector | New from 65 / 200 | Reversed at 65 / 200 |
| --- | ---: | ---: |
| Start ordinary goals with just batch 3 | 0 | 0 |
| Exclude every ordered pair qualifying in batch 1 | 184 | 3 |
| Always chase the largest old forecast error | 0 | 0 |
| Progress, threshold 0.05 | 190 | 191 |
| Progress, threshold 0.15 | 140 | 187 |

The snapshot cannot see the difference and the surprise policy always asks. Skipping previously known pairs is a strong simple alternative when the sign stays fixed. It can miss a reversal. On the 191 selected streams with a new rule from 65, mean fourth-batch Brier scores were 0.2518 for the older model, 0.2618 for the own-state baseline and 0.0506 for the newer model. Reversing the rule after selection raised the latter to 0.7757. These means exclude silence.

The script also refits every selected pair on batch 3 to compare choices under the same scoring model. In that comparison, the snapshot often picked the perfect familiar rule and achieved lower error (0.0082 versus 0.0500). Progress prioritizes learning over raw accuracy. On the [same 512 UCI bike rental days](goals.md#results), both modes stayed quiet. These tests cannot establish a general improvement in agent performance or subjective motivation.

## 中文说明

[交互演示](https://263311487-ux.github.io/curious-loop/progress.html?lang=zh) · [跨会话重提预测](resume.md#中文说明) · [宿主接入](hosts.md#中文接入) · [算法源码](../curious/progress.py)

**让两段经历只在开头不同。** 从第 65 次模拟任务起，两个 AI 看到的记录完全一样。第 192 次，刚学会积压规律的 AI 想验证“这次有积压，下个任务会延迟吗”。早就熟悉它的 AI 保持安静。新旧预测的误差降幅分别是 0.240 和 0.001。只看目标自身历史时，两组改善都是 0.183。把门槛从 0.18 提到 0.19，第一组也不再追问。

### 怎么接入

- 运行 `curious-loop goals --progress --demo`，再加 `familiar` 对比早已学会的情景。用 `curious-loop enable . --progress --preview` 预览项目规则。此选项会一并加入普通目标选择规则。原有项目默认不变。
- [Python 示例](#connect-an-agent)用 `Goals(progress=True)` 逐条接收已核实的事件。命令行用 `curious-loop goals --stream --progress`。每条事件只有 `id` 和 `facts`，按原序提供，所有事件使用同样的 1–8 个真假字段。重复 ID 不增加证据。每行最多 16 KiB，最多 512 行。
- 整段回放用 `goals(events, progress=True)`。命令行 `curious-loop goals`、Node.js 的 `curiosityGoals` 和 MCP 的 `curiosity_goals` 都可传 `{"events":[...],"progress":true,"cost":0.05}`。每次从头传入至多 512 条，控制在 1 MiB 以内。可选的 `cost` 是最低误差降幅，范围 0.01–1，默认 0.05。它不代表金钱或执行权限。
- 宿主负责提供已获授权的非敏感记录，按本轮、动作和位置去重，只报告重要的新动作。第一次可能发问要等到第 192 条，复核再等 64 条。需要尽早发现强关联时，用[普通模式](goals.md#中文说明)。需要少重复已学会的规律时，再选进展模式。中途不要更换模式或门槛。工具不自行采集资料、不启动后台任务、不写入跨轮记忆。

### 兴趣如何变化

每 64 条事件按顺序组成 32 对，前一条的信号 X 用来预测后一条的目标 Y，目标当前值记作 Z。用第 1 批训练旧预测，第 2 批分别训练新预测和只看 Z 的基准。每个模型按输入真假分组，用“真值次数加一，除以样本数加二”预测 Y 为真的概率。

在第 3 批上同时检验三套预测。概率均方误差越低越好。取“旧误差减新误差”和“基准误差减新误差”中较小的值作为分数。候选必须同时满足两项改善、样本覆盖、至少命中 24/32 和经多重校正的条件关联检验。每轮只选得分最高的一条。第 4 批复核时继续用原来三套预测，禁止看到答案后重新拟合。每个有向组合只追问一次。下一批窗口向前移动，兴趣可以随经验变化。

`profile` 解释上个完整批次的筛选，`updates` 才是历史动作。关联不能证明因果，两段预测的差异也可能来自环境变化。这里衡量的是在特定数据上可观察的选题行为，无法证明模型有主观感受。

### 实测与局限

[完整数据表](#paired-simulations)可用 `python -m tools.evaluate_progress` 复算。七种情景共用 200 个随机种子，共 1,400 条模拟流。将最早 64 条由熟悉改成新规律尚未出现，后续全部不变，190/200 组从沉默变成选对新规律。简单跳过以前发现的字段组合也能做到 184/200。若旧规律方向相反，两者分别为 191/200 和 3/200。

代价是反应慢。新规律到第 129 条才出现时，第 256 条前进展模式只验证 27/200，普通模式验证了 190/200。若提问后规律立刻反转，191 个预测全部未获支持。纯噪声有一次误问，复核没有通过。用原有四个字段回放公开共享单车数据前 512 天，两种模式都没有提问。

运行 `python -m examples.progress` 可对比两组真实的 Python 缓存调用。只改变前 64 次的查询方式，后面 192 次完全相同。早就遇到这条规律的那组保持安静，最近才遇到的那组主动提问，下一批命中 32/32。这是受控实验，实际项目的收益还需要验证。
