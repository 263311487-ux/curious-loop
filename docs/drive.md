# Which observation would change your mind?

[中文说明](#中文说明) · [Connect your agent](hosts.md) · [Algorithm](../curious/drive.py) · [Reproduce the results](../tools/evaluate_drive.py)

Every fast run had caching and batching enabled together. Every slow run had both disabled. One more run with both on tells us little. **Check a run with caching on and batching off.** The two rules finally predict different outcomes.

Run `curious-loop drive --demo` after [installation](../README.md#install-for-codex). This offline simulation offers a familiar pattern, a noisy signal and the tangled pair above. The selector receives 48 observations and 12 possible checks. It only sees an answer after selecting a check.

| Decision | Predicted probability of a fast run | Expected information | Simulated observation |
| --- | ---: | ---: | --- |
| Cache on, batch off | 50.0% | 0.714 bits | Fast |
| Cache off, batch on | 9.5% | 0.167 bits | Slow |
| Stop | — | Best remaining gain below 0.001 bits | One lookup still affordable |

The first result supports the cache rule. The next choice tests its converse on fresh data. This cannot establish that caching caused the speedup.

## The decision in code

A host supplies observed outcomes and the next cases it may inspect. The engine constructs competing explanations from the available flags. Nobody has to write a question or a list of hypotheses. If a useful case exists, the engine formulates a question about it.

1. **Fit a small model per topic.** Use the most recent 64 observations in supplied order. Put equal prior mass on three families. The first predicts a constant true or false. The second follows any one flag or its inverse. Each family splits its mass uniformly among its rules. Each rule allows a fixed 5% error. The third family ignores flags and learns an independent success rate with a uniform Beta(1,1) prior. Its predictive probability after `s` successes in `n` trials is `(s+1)/(n+2)`.
2. **Update beliefs.** Multiply each prior by the likelihood of the observed sequence and normalize in log space. For a candidate, let `w_i` be the posterior weight of model i, `p_i` its prediction, and `p = Σ w_i p_i`. All three families enter the forecast. The returned contrast highlights the pair maximizing `w_i w_j (p_i − p_j)²`.
3. **Measure learnable uncertainty.** Calculate `gain = H₂(p) − Σ w_i H₂(p_i)`, where `H₂` is binary entropy in bits. This is mutual information between the next outcome and model identity. It excludes uncertainty about parameters within the base-rate model. Two highly confident opposing rules give a large gain. Once only the noisy baseline matters, the gain approaches zero, even near a 50/50 forecast.
4. **Choose or abstain.** Among affordable candidates with gain at least 0.01 bits, maximize `gain − cost`. Require a positive result. An exact tie goes to the first candidate. Cost is the minimum information a lookup should buy, expressed in bits. The demo uses 0.04 per lookup. These thresholds and priors are design choices.
5. **Close the loop in the host.** A real observation changes the next posterior. A repeated call with the same data changes nothing. The host controls the trigger, record IDs, evidence source, budget, history and any persistence. Stop on `no_candidates`, `budget` or `low_gain`. New contradictory observations can make a previously settled question useful again. No background process checks for them.

This is a bounded active learning policy. It does not invent missing flags, infer interactions such as XOR, estimate causal effects, understand arbitrary text or update LLM weights. Its score measures expected discrimination among the supplied model families. A better forecast on fresh data is a **separate test**.

## Held-out results

Run from a checkout with Python 3.10+. Add `--json` for machine-readable output.

```sh
python -m tools.evaluate_drive
python -m tools.evaluate_drive --paired
```

All policies use the same predictor, starting observations, candidate pool and hidden outcomes per split. Each active policy can reveal at most six labels at 0.04 each. Only the proposed policy may voluntarily stop early. The score is mean squared probability error on separate labels (Brier score, lower is better). Each cell gives **Brier / mean lookups**.

| Policy | Mixed simulation | Fair coins only | Published task replay |
| --- | ---: | ---: | ---: |
| No lookup | 0.17012 / 0 | 0.27806 / 0 | 0.113555 / 0 |
| Random | 0.13737 / 6 | 0.27388 / 6 | 0.113593 / 6 |
| Highest predictive entropy | 0.13129 / 6 | 0.27915 / 6 | **0.112256 / 6** |
| Curious Loop | **0.12290 / 3.63** | 0.27372 / 2.16 | 0.114608 / 4.48 |

**Synthetic test.** Across 100 seeds, three topics each have 16 history rows, 12 candidates and 12 held-out rows with six boolean flags. The mixed generator contains a noisy single-flag rule, another rule with a confounded flag in the history and a fair coin. This favors the model's assumptions. The policy spent 0.74 lookups on the coin on average. Under all-noise it still queried 2.16 times. Constant 0.5 forecasts would score 0.25 there, beating all four policies.

**Public replay.** Use the [500 paired SWE-bench Verified records](paired.md#sources-and-limits) already in this repository. For each of 50 shuffles, predict outcome B using repository as topic and outcome A as the only flag. Start with 250 known labels, offer 50, reserve 200 for evaluation. These are repeated splits of the same tasks. No model was rerun and no solver performance was measured. Curious Loop beat no lookup on 28 splits, tied on 3 and lost on 19. **Mean prediction error increased slightly.** Differentiating explanations can spend scarce checks on a small topic that contributes little to aggregate prediction quality.

## 中文说明

**所有快的任务都同时开了缓存和批处理，所有慢的任务都同时关了两者。下一条查什么？**

运行 `curious-loop drive --demo`，算法在三类模拟记录中自己选了「开缓存、关批处理」。缓存假设预测快的概率是 95%，批处理假设只给 5%。实际结果是快。它接着反过来查「关缓存、开批处理」，观察到慢。此时还有一次预算，它选择停止。这两次观察支持缓存假设，不能证明因果。

**怎么算。** 每个主题取最近 64 条已核实记录。常量规则、单个条件或其反向、忽略条件的随机基线，各分到三分之一的初始权重。前两类允许 5% 出错。随机基线用成功次数估计概率。观察结果到达后，按贝叶斯规则更新每种解释的权重。

先算整体预测的不确定性，再减去各解释内部不确定性的加权平均，得到这次观察预计能帮我们分清多少种解释，单位为比特。若各解释都认为结果接近抛硬币，查一次也难以区分它们。算法只考虑付得起、信息增益至少为 0.01 比特且超过查询成本的候选，选出净收益最高的一条。同分按输入顺序。阈值与先验均为工程选择。

**如何验证。** 上表的数字是留出数据的概率预测误差和平均查询次数，误差越低越好。运行上面的两条命令即可复测。合成环境让数据规律符合模型假设，算法平均查 3.63 次，误差 0.12290。纯噪声里仍查了 2.16 次，效果逊于始终预测 50%。

将[公开的 500 条任务结果](paired.md)重复切分 50 次，用仓库和第一次运行结果预测第二次运行结果。每次 250 条历史、50 条候选、200 条留出。算法平均查 4.48 次，误差 0.114608，略高于不查的 0.113555。**能区分解释，不保证整体预测更准。** 这项试验没有重新运行任何编程模型。

**边界。** 目前仅处理能表示为真假的结果和条件。解释范围限于常量、单一条件和随机基线。宿主提供真实记录、候选、调用机会和权限。算法选择查哪一条或停手。它不会在宿主休眠后自行运行，也没有证明模型产生了主观体验。[接入各类宿主](hosts.md#中文接入)
