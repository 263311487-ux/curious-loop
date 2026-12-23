# Which questions were worth asking?

[Try the interactive replay](https://263311487-ux.github.io/curious-loop/learning.html) · [中文说明](#中文说明) · [Python host](../examples/learning.py) · [Selector](../curious/learning.py) · [Connect your agent](hosts.md)

**Did a check help the agent predict something it had never seen?** This is the testable part of our working idea that curiosity can be expressed as an algorithm. The agent can learn from the consequences of looking something up, even without a user rating. This experiment measures one form of useful exploration. It cannot establish subjective motivation.

## Change one result

In a simulation, all fast jobs use caching and batching together. All slow jobs use neither. Two production lines have the same ambiguous history. The host permits a check on each line. Both run fast with caching alone.

For a **different** job with batching alone, the predicted probability of running fast drops from 50% to 9.5%. Now reveal what happened.

| New job | Error before | Error after | Gain |
| --- | ---: | ---: | ---: |
| A ran fast | 0.250 | 0.819 | −0.569 |
| B ran slowly | 0.250 | 0.009 | +0.241 |

Next time both lines offer equally informative checks, the selector prefers B. Swap the outcomes and it prefers A. Each line has only one feedback observation. Treat this as a demonstration of sensitivity, with very little evidence about the lines. The browser switches between four outcomes [computed in Python](../tools/build_learning.py) when the page was built.

## How past checks influence the next one

1. **Make a prediction that can fail.** Reserve a fresh feedback batch before a query. For the same cases, compare two forecasts from the same model, one with the chosen observation and one without it. Freeze both before reading any feedback answers. Avoid cherry-picking the cases that improved.
2. **Measure progress.** For binary outcome `y`, compute `(before − y)² − (after − y)²`. Average over the batch. This signed change in Brier score is one check's gain. An unexpected observation that makes the next predictions worse receives negative credit. Only the chosen topic earns a record.
3. **Discount stale experience.** For a check from round `t` and current round `r`, set `w = 2^(-(r − t − 1)/4)`. Topic progress is `sum(w × gain) / (1 + sum(w))`. A neutral prior of one check pulls sparse estimates toward zero. The most recent result counts more when both raw gains are identical.
4. **Respect the original constraints.** [Drive](drive.md) still excludes over-budget and low-information checks. Within a topic, the best eligible net information gain wins. Across topics, try an unseen eligible topic first, then revisit the longest neglected eligible topic after eight rounds. Otherwise follow the highest progress, using net information gain then input order to break ties. The progress score and bit costs stay in separate units.
5. **Pause.** A topic with at least two completed checks and nonpositive progress waits until due for a revisit. If all eligible topics are paused, return `stop` with reason `no_progress`. A stop does not start another round. Only a new host event can do that. No process runs between calls.

The half-life, revisit interval and two-check minimum are design choices. A stream of new topics can crowd out existing ones. Sparse or biased feedback can reward the wrong topic. A recurring name must denote comparable checks, outcomes and costs. If those change, start a new history.

## Host contract

Run `curious-loop drive --learn-demo` after [installation](hosts.md#install-and-try-it). In a checkout, run `python -m examples.learning` to see the same host choose A and B, then change the third question when new results are reversed.

The optional `experience` field works with the existing [drive request](../examples/drive.json), Python `drive.decide(..., experience=...)`, the [Node adapter](../examples/drive.mjs) and local MCP tool `curiosity_next`. Leave it out to keep the original behavior. This example shows the field's value alone, with illustrative numbers.

```json
{
  "round": 2,
  "lessons": [
    {
      "round": 1,
      "topic": "fast",
      "check_id": "check_1",
      "samples": [
        {"id": "later_1", "before": 0.5, "after": 0.095, "outcome": false}
      ]
    }
  ]
}
```

- Start at round 1 with an empty list. Advance only on a new permitted opportunity. Keep up to 64 completed checks in strictly increasing past rounds, at most one per round. Gaps are allowed. The current round is an integer up to 1,000,000,000.
- Every lesson has a topic and 1–32 samples. Use distinct local identifiers across all check and sample IDs, up to 64 characters, using Python identifier syntax. Keep personal details and paths out. Forecasts are numbers in [0, 1]. Outcomes are verified booleans. The CLI request limit remains 256 KiB.
- In Python, call `forecast_pair(observations, checked, contexts)` from `curious.learning` with the original history, a single newly verified observation and a mapping from fresh IDs to boolean contexts for that same topic. Add each `outcome` **later**. The [host example](../examples/learning.py) shows the order. External forecasters can supply their own pairs if they use a consistent model and protocol.
- The host must keep the original predictions, verify IDs against the source, separate evaluation labels, enforce budget and supply each lesson once. The tool can reject duplicate IDs in a request but cannot detect relabeled cases or a forecast reconstructed after the fact. Never turn the answer to the check itself into a learning reward. If a check has no fresh outcomes, leave that round out of the lessons.
- On a decision with `learning`, inspect each affordable topic's mode, number of checks and progress. Age counts rounds since the last completed check. The original information and budget gates still apply. The selector is stateless. It does not persist personal data, retrain a language model or create a timer. Existing project instructions and the opt-in notebook do not capture this data automatically.

## Evidence and counterexamples

From a checkout, run both offline experiments with Python 3.10+.

```sh
python -m tools.evaluate_learning
python -m tools.replay_learning
```

### Simulation

[Generator and scoring](../tools/evaluate_learning.py) use 50 paired seeds, 32 rounds each, two topics and at most one check per round at cost 0.04. Each topic begins every round with the same 16 unambiguous examples where two flags agree. Only their disagreement cases are uncertain. On the useful topic one flag predicts the result with 95% accuracy, with the relevant flag redrawn for each task. The other topic behaves like a fair coin on disagreement cases. The host reserves eight feedback cases per check and scores 16 **separate** cases per topic, including topics never queried.

Cells show mean Brier error / checks per 32 rounds. Lower error is better. The fixed selector breaks ties by the shuffled offer order. The shuffled-credit control randomly reassigns feedback between topics each round while scoring the actual check.

| Scenario | No check | Fixed selector | With experience | Shuffled credit |
| --- | ---: | ---: | ---: | ---: |
| Useful topic stays the same | 0.2500 / 0 | 0.2484 / 32 | **0.1945 / 29.62** | 0.2352 / 24.56 |
| Useful topic switches halfway | 0.2500 / 0 | 0.2469 / 32 | **0.2061 / 28.84** | 0.2345 / 24.36 |
| Both topics random on disagreements | **0.2500 / 0** | 0.3330 / 32 | 0.2780 / 10.46 | 0.2850 / 13.64 |
| Useful topic redrawn every round | 0.2500 / 0 | 0.2500 / 32 | 0.2482 / 20.86 | 0.2500 / 24.22 |

On the stable sequence, 85.3% of adaptive queries reached the useful topic versus 49.7% for the fixed policy. After the switch, the proportion of **all rounds** reaching the useful topic was 58% in rounds 17–24 and 77% in rounds 25–32. On pure noise, never checking won. Under random reassignment of the useful topic, the mean error difference of 0.0018 was smaller than its paired standard error of 0.0034. The generator deliberately favors repeated structure. These results do not imply general improvement.

### Public task replay

[Replay code](../tools/replay_learning.py) uses [500 published SWE-bench Verified pairs](paired.md#sources-and-limits). Given an A result, predict B. Eight repositories have at least 14 tasks each. For each shuffle, deal seven distinct tasks per participating repository per round. Use two warmup tasks, one offer, two reserved for feedback and two for final scoring. Stop when fewer than two repositories remain. This assigns 294 distinct tasks per split across 10 rounds, with 84 final scores. Only past lessons carry across rounds. The 50 shuffles reuse public tasks, have no chronological interpretation and reset experience each time.

| Policy | Mean Brier | Checks per split |
| --- | ---: | ---: |
| No check | 0.146877 | 0 |
| Fixed selector | **0.139488** | 10 |
| With experience | 0.140725 | 9.76 |

The adaptive policy changed four choices per split on average. It beat the fixed selector on 18 splits and lost on 32. **The mean error increased.** No programming model was rerun. The effect on everyday agent work remains unknown. This is why experience remains opt-in.

## 中文说明

**万物皆代码，底层皆算法。** 我们把这句话当作研究起点，先验证一个具体问题。AI 能否根据过去查证的实际收益，学会下一次该把精力花在哪儿？

[动手改一次结果](https://263311487-ux.github.io/curious-loop/learning.html?lang=zh)。模拟中，两条生产线都发现只开缓存就快。对另一项只开批处理的新任务，跑得快的预测概率从 50% 降到 9.5%。若新任务实际很慢，预测误差减少 0.241。若实际很快，误差反而增加 0.569。把两条线的结果对调，下一次的选择也会反过来。

**怎么学。** 每次查询前预留独立样本。对同一批新样本，分别用加入和未加入查询结果的模型预测，先保存预测，再揭晓答案。平均收益为 `(查前概率 − 真实结果)² − (查后概率 − 真实结果)²` 的均值，保留负数。每次查证记一次，旧记录的权重每四轮减半，另加一次零收益作为初始值。

**怎么选。** 先按原有预算和信息价值过滤。合格主题中优先试未查过的，再回访至少八轮未查的，其他按近期收益排序。一个主题至少查过两次且加权收益不为正时暂停，直到下次回访。没有值得查的就停。新主题不断涌入时，老主题可能排不上。

**怎样接入。** [安装](hosts.md#中文接入)后用 `curious-loop drive --learn-demo` 看模拟。将[上面的 JSON](#host-contract)作为 `experience`，传给现有 `drive` 命令、MCP 工具 `curiosity_next` 或 Python、Node.js 接口。省略就保留原策略。宿主提供当前轮次和最近至多 64 条过去的查证记录，严格按轮递增，每轮至多一次，每次含 1 至 32 个新样本。编号须唯一，概率在 0 到 1 之间，结果为布尔值。宿主负责验真、去重、权限、存储与触发。不要拿刚查到的答案给自己打分，也不要知道答案后补写预测。[Python 示例](../examples/learning.py)展示完整顺序。

**实测边界。** 每种模拟做 50 组，每组 32 轮。规律稳定时，实际查中有效主题的比例从 49.7% 提高到 85.3%。有用主题中途互换，换位后的前八轮有 58% 查中，最后八轮恢复到 77%，分母包含停手轮次。两个主题的分歧样本都随机时，平均查询次数从 32 次降到 10.46 次，预测仍不及完全不查。公开编程任务的 50 次重复切分中，新策略对原策略 18 胜 32 负，平均误差从 0.139488 升到 0.140725。

这是一种可检验的行为机制。它依赖宿主提供真实反馈，不会修改大模型权重，不能据此判断 AI 有主观感受。