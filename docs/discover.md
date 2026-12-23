# Which answer would teach your AI the most?

[Try both answers](https://263311487-ux.github.io/curious-loop/discover.html) · [中文说明](#中文说明) · [Host setup](hosts.md) · [Source](../curious/discover.py)

You have 24 unknown results and time to check two. Which two? `discover` picks the question, the result to inspect and when to stop. Its reward is the expected drop in prediction error on **other** unresolved cases. The checked result itself earns nothing.

In the [offline demo](../tools/build_discover.py), caching and batching always switched together for the first 24 jobs. Jobs finished fast with both settings on and slowly with both off. Half retried either way. The next 12 jobs separate the settings. Eight use caching alone and four use batching alone. All 24 outcomes are hidden.

| Before the first check | Forecast | Expected reduction in total squared error |
| --- | ---: | ---: |
| Was job 25 fast? | 50% | 1.166 |
| Did job 25 retry? | 50% | 0.004 |

The policy asks about speed. If job 25 was fast, the forecast for another cache-only job rises to 90.5%. If slow, it falls to 9.5%. Either way, the next check goes to job 33, which used batching alone. A limit of one ends exploration before that second check. The page replays all branches of this simulation locally.

## Connect a host

[Install](hosts.md#install-and-try-it) and try the offline example. No model or API key is needed.

```sh
curious-loop discover --demo
curious-loop enable . --discover --preview
```

A host can attach Python `explore` to a result event. It asks the supplied handler only about selected cells. This example gives the host two simulated observations. A missing entry returns `None` and ends the loop.

```python
from curious.discover import explore, simulated

available = {("job_25", "fast"): True, ("job_33", "fast"): False}
result = explore(simulated(), lambda key, target: available.get((key, target)), budget=2)
for step in result["trace"]:
    print(step["id"], step["target"], step["p_true"], step["value"])
print(result["reason"])
```

The host controls authorization, cost, timeout and side effects. Pass only an approved function that checks one result at a time. Return a verified boolean or `None` for unavailable. An unavailable attempt consumes one slot, produces no observation and immediately stops. Exceptions propagate without automatic retry. The callback runs in the caller's process. Never turn a field name into a command. Installing instructions or registering a tool does not schedule work.

For a read-only decision, use `from curious.discover import discover` then `discover(records, budget=2, answers=[])`. Send the same inputs to [Node.js `curiosityDiscover(request, executable)`](../examples/drive.mjs), local MCP `curiosity_discover` or `curious-loop discover` on stdin. These return a decision without calling any handler. A minimal request with too little evidence will stop.

```json
{"records":[{"id":"job_1","conditions":{"cache":true,"batch":false},"results":{"fast":null,"retry":false}}],"budget":1}
```

- Use up to 512 independent records. Each has a unique local ID, the same 1–8 prior boolean conditions and the same 1–8 results. Use disjoint field names and Python identifiers of 1–64 characters. Only a result may be `null`. It means unknown. Do not leak outcomes through features or IDs, repeat a row under a different name or include sensitive data. Keep JSON under 2 MiB.
- The integer `budget` is a limit on checks from 0 to 8, default 1. No target, candidate list or permission is implied. The host defines the scope through the rows, conditions and result fields it supplies.
- On `ask`, the selected `id` and `target` identify the exact result to check. `p_true` is its pre-check forecast. `gain` estimates the total benefit elsewhere. For a permitted check append, for example, `{"id":"job_25","target":"fast","value":true}` to `answers`. Replay the original unchanged records and budget with every answer in order. A different ID, result, duplicate or answer after stopping is rejected. A stateless interface cannot detect a host that silently restarts the episode. Deduplicate calls and respect dismissals in the host.
- `trace` contains earlier selected cells, predictions and verified values. `remaining` tracks the unspent allowance. `profile` shows the best option or exclusion per result while budget remains. Stop reasons include `budget`, `no_peers`, `insufficient_evidence` and `low_gain`. The host must also stop on unavailable evidence, withdrawal or loss of permission.
- To forecast new cases separately, `predict(records, target, conditions)` returns a probability and `predict_many(records, target, contexts)` accepts up to 512 condition dictionaries. Apply verified answers to a copy of the original rows first. Keep forecasts separate from observations.

## How the policy works

1. Fit each result independently on its verified examples. Half the prior weight goes to a truth table. Each exact combination of conditions has a separate latent bit with prior probability 0.5. The rest is split equally among a shared Beta(1,1) rate, one-flag rules including negations, and, when possible, two-flag AND or OR rules with either flag optionally negated. Individual rules within a family start equally likely. The truth table and rules assume a 5% independent error rate. Evidence updates weights by likelihood.
2. For an unknown binary result X, imagine revealing it. How much would the forecasts of all **other** unknowns Y for that result move? The score is the sum over Y of `Cov(X,Y)² / Var(X)` under the posterior predictive distribution. For binary X the conditional mean of Y is affine in X. Its variance equals the expected drop in squared probability error, also called Brier loss. The shared rate and repeated settings each contribute posterior uncertainty. The [tests](../tests/test_discover.py) independently refit both possible futures to verify the optimized calculation.
3. A result needs at least eight observed values and two unknowns. Rank by summed gain, rounded to 12 decimal places. Ties prefer the first input row within each result, then alphabetical result name across results. Ask only for gains of at least 0.05. Each check costs one slot. Refit after each actual answer and select again.

A sum can exceed one. It favors checks that affect many cases. The policy is greedy and values all cases equally. It cannot guarantee the best sequence of checks, infer causes or account for different business costs. It assumes verified rows generalize to hidden cases. Missing features, biased selection, correlated repeats and noise can make a confident update harmful.

## Results

Run [`python -m examples.discover`](../examples/discover.py) from a checkout. Python's `int` accepts `10_024`. An ASCII digits-only regular expression rejects it. The agent independently requested those two checks out of 32 missing results. Mean Brier loss fell from 0.2237 to 0.1430 on 16 additional number strings and two validators. This is a controlled example using real Python functions.

Reproduce the [simulation study](../tools/evaluate_discover.py) with `python -m tools.evaluate_discover --seeds 400 --start-seed 2500`. All methods fit the same model and use at most two checks. Uniform samples unknown cells at random. Uncertainty chooses the forecast closest to 50%. Both spend both checks. Every arm is scored on the same 96 fresh cases, with two outcomes each. The table shows **mean Brier reduction against no checks**. Larger is better. Negative means worse. Each row includes 400 runs, including stops.

| History | Noise | Discover | Uniform | Uncertainty | Discover spent no checks | Discover worse than no checks |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Ambiguous | 5% | +0.04473 | +0.02545 | +0.03806 | 1 | 42 |
| Familiar | 5% | +0.00065 | +0.00067 | +0.00022 | 375 | 7 |
| Majority | 5% | +0.03790 | −0.00958 | −0.02139 | 1 | 45 |
| Ambiguous | 15% | +0.01249 | +0.00431 | +0.00640 | 33 | 116 |
| Familiar | 15% | +0.00031 | +0.00029 | +0.00050 | 249 | 83 |
| Majority | 15% | +0.00871 | −0.01288 | −0.02308 | 33 | 95 |

Each run has three flags, 32 training rows, 24 partially observed jobs with 48 hidden cells and a separate test set. One result is a fair coin. In **Ambiguous**, A and B agree during training. The other result follows A, B, AND or OR with random polarity and independent flips. **Familiar** exposes all eight input combinations in training. **Majority** looks identical to Ambiguous in training, but the third flag breaks ties. Pool counts for AB = 00, 01, 10, 11 are 2, 6, 14, 2 with balanced C. Test cases repeat these frequencies with independent outcomes. All methods share inputs and draws by seed.

During development the simpler model overgeneralized when a third flag mattered. We added the local table and chose its prior after looking at development runs. The published table uses new seeds, with the same scenario design. The rankings can change with seed range and assumptions. The policy sometimes stops when checking would help, and it sometimes makes forecasts worse. Real-world adoption and productivity remain unmeasured.

## 中文说明

[在线试两次核验](https://263311487-ux.github.io/curious-loop/discover.html?lang=zh) · [接入宿主](hosts.md#中文接入) · [真实 Python 示例](../examples/discover.py)

12 次任务里有 24 个未知结果。每个问题看起来都只有五成把握，AI 会先查哪一个？这套算法只给能改善**其他预测**的核验计分。查到答案本身不加分。

在模拟演示里，前 24 次任务的缓存和批处理总是一起打开或关闭。两个设置都打开时任务就快，都关闭时就慢。无论如何，重试都占一半。后来的任务里，8 次只开缓存，4 次只开批处理。查一次速度，模型预计其他预测的平方误差总和能减少约 1.166。查一次重试，预计只能减少 0.004。于是它选了速度。

- 安装后运行 `curious-loop discover --demo`，用 `curious-loop enable . --discover --preview` 预览项目说明。由宿主决定什么时候触发。不启动后台任务，不读取个人聊天，也不修改模型权重。
- [Python 示例](#connect-a-host)中的 `explore(records, check, budget=2)` 会自己挑选一格，调用宿主明确提供的 `check(id, target)`，收到布尔结果后更新判断。若返回 `None`，本次尝试占用一次额度并立即停下。回调在宿主进程中运行，权限、超时和副作用由宿主控制。
- 只想取得下一步建议，可用 Python `discover`、命令行 `curious-loop discover`、Node.js `curiosityDiscover` 或 MCP `curiosity_discover`。传入 `{"records":[...],"budget":2}`。每条只有唯一的 `id`、事前已知的 1–8 个真假条件 `conditions` 和 1–8 个结果 `results`。字段固定，结果可用 `null` 表示未知。最多 512 条独立记录，输入限制 2 MiB。请勿传隐私信息或把答案藏在条件中。
- 每次 `ask` 只核验指定的 ID 和结果。将含有 `id`、`target`、布尔值 `value` 的真实答案按顺序加入 `answers`，保持原记录和预算不变再调用。上限 0–8 次，默认 1 次。额度不代表执行授权。没有权限、用户要求放下、证据不可用或返回 `stop` 都要停下。
- 每个结果至少需要 8 个已知值和 2 个未知值。模型把一半先验权重留给每种条件组合各自的规律，另一半分给总体比例、单条件和双条件规则。对每个待核验结果，分别考虑它为真和为假时，其他预测会变多少。把预期误差降幅相加，最高分达到 0.05 才发问。每次只选一步，拿到答案后重算。详见[公式与假设](#how-the-policy-works)。

### 实测与局限

运行 `python -m examples.discover`。在 32 个未知结果中，AI 选中了两个检查。对同一个字符串 `10_024`，Python 的 `int()` 能成功解析，只允许 ASCII 数字的正则却不匹配。另取 16 个新字符串，两种检查的平均 Brier 误差从 0.2237 降到 0.1430。这是受控实验。

[完整对照表](#results)使用 2,400 组模拟数据，每组最多核验两次，另外用 96 个新样本的 192 个结果打分。5% 噪声、两个条件暂时无法区分时，算法的平均误差比不核验低 0.04473，随机挑选低 0.02545，优先查最没把握的结果低 0.03806。规律已经熟悉时，400 组里有 375 组一次都没查。

开发时发现，简单规则会把只适用于部分组合的结论推广得太远。我们参考早期实验调整了模型，随后换用新随机种子复测。即使如此，15% 噪声、两个条件容易混淆时，400 组中仍有 116 组核验后预测变差。条件遗漏、样本相关、缺失方式和模型假设都会影响收益。模拟结果不能保证实际工作的效果。
