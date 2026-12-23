# Is one fast build enough to ask another question?

[Move the slider](https://263311487-ux.github.io/curious-loop/trail.html?mode=calibrate) · [Host setup](hosts.md) · [中文说明](#中文说明)

A cache-only build finished quickly. What would another one do? The original model assumes a 5% error rate. If the underlying outcome is equally likely to be fast or slow, two independent runs agree with probability 0.95² + 0.05² = **90.5%**.

Now imagine 22 of 32 earlier pairs agreed. The same observation gives a **66.67%** forecast under the optional repeat model. With only 20 matches the model backs off to **50%** and keeps the question quiet. The [four-rule weight](trail.md#how-the-choice-works) of 90.25% in the original review answers a separate question.

## Try it

From [an installed package](hosts.md#install-and-try-it) use `curious-loop trail --calibration-demo`. From a checkout use `python -m examples.calibration` to compare two possible questions. In [this simulation](../examples/calibration.py) speed and cost are tied on current data. Without the older cohort the alphabetical tie-break chooses cost. With the cohort, agreement on cost is too weak, leaving speed.

```python
from curious.calibration import example
from curious.trail import trail

# Simulated paired history, 16 current builds, then one fast cache-only build.
past, current, solo = example(22)
decision = trail([past, current, solo])
assert decision["action"] == "follow"
assert decision["conditions"] == {"cache": False, "batch": True}
observed, missing = decision["comparisons"]
assert observed["p_true"] == 0.66666667
assert missing["p_true"] == 0.5
assert trail([example(20)[0], current, solo])["action"] == "quiet"
```

## Host contract

Start a **new** [trail](trail.md#host-contract) with one optional `{"calibration":[...]}` turn. Use the same JSON on stdin, [Node.js](../examples/drive.mjs) or local MCP `curiosity_trail`. For [local storage](trail.md#optional-local-memory) send that turn first on its own. An exact retry consumes no new slot. A different cohort cannot replace it. Without this turn the original behavior is unchanged.

- Use only authorized, earlier measurements that are comparable to today's. Pair observations before looking at outcomes. Each consecutive pair measures one underlying case twice, independently, at the same settings. Different cases may have different underlying outcomes. Use disjoint IDs and the same field names throughout. Never group unrelated records by matching outcomes or count a duplicate as a repeat.
- The cohort counts toward the limits of 64 turns, 512 total rows and 2 MiB. Its size is returned as `calibration_records`. These rows do not count toward the 16 fresh discovery rows, supply any current answers or disqualify an untried setting. The host must enforce chronology, independence and the meaning of the pairs.
- Each comparison in `map` keeps a `stage`. The two settings have separate calibration counts and forecasts. An unsupported comparison remains inspectable but has no question or leader. Only the top-level `action` is a notification. A `quiet` turn can still show a completed comparison in the map. Never surface it as a prompt.
- A supported review still names the best-fitting rule by votes on the current observations. A tie has a null leader. The calibrated review always has `weight: null`. The probability of a repeated measurement cannot establish which explanation is true.
- Preview `curious-loop enable . --calibrate --preview` for Codex. Add `--host claude` or `--host gemini` for those project files. This includes the trail routine. [Setup and removal](hosts.md#project-instructions) work for fresh files and existing trail installations. No data collection, scheduling or memory is enabled by the preview or the instructions.

## Decision rule

For each result and exact combination of settings, count n historical pairs and m matches. The two sides are screened separately.

1. Require at least eight pairs. Each starting outcome must occur at least twice and account for at least one eighth of starts. This guard rejects extreme imbalance. It was added after testing an all-false history and left the reported simulation scores unchanged.
2. Use the one-sided 95% Wilson lower bound on m/n with z = 1.64485. Require a bound strictly above 0.5. At n = 32 this means at least 21 matches. This is a screening heuristic, with no simultaneous guarantee over multiple topics.
3. For a passing side set q = (m + 2) / (n + 4), the mean under a Beta(2, 2) prior. Otherwise set q = 0.5. The returned `calibration.reason` is `supported`, `too_few_pairs`, `imbalanced_starts` or `weak_agreement`.
4. A fresh observation of true gives a next-case forecast of q. False gives 1 − q. Before an observation use 0.5. For multiple observations on a side, average these forecasts without compounding the evidence. The map freezes at review as in ordinary trail.
5. Ask, follow up or review only when **both** sides pass. Keep the original priority among eligible changes and honor dismissals. The original question discovery step still uses its fixed error assumption. Calibration changes notification eligibility and repeat forecasts after discovery.

**Limitations.** The repeat model assumes similar reliability for positive and negative starts and across cohorts. A skewed base rate can inflate agreement even when runs are independent. The guard only catches extreme skew. A change in build settings, measurement, population or noise can invalidate the estimate. Leave calibration off when the necessary pairs are unavailable. Do not reinterpret silence as evidence that the issue is settled.

## Results

Run from the checkout with no network or model.

```sh
python -m tools.evaluate_calibration
python -m tools.evaluate_calibration --start-seed 600
```

The [experiment](../tools/evaluate_calibration.py) draws 32 past pairs per setting, each sharing a fair hidden bit with independent label flips. The cohort has no information about which of the four rules holds in today's [simulated builds](../tools/evaluate_trail.py). Each trial supplies both new observations even if the agent stayed quiet. Freeze both forecasts, then score 32 fresh balanced cases. All trials count. The metric is mean squared probability error (Brier score, lower is better). Always predicting 50% scores 0.2500.

| Past noise → current noise | Seeds | Fixed | Calibrated | Follow-ups / 800 |
| --- | --- | ---: | ---: | ---: |
| 5% → 5% | 400–599 | 0.0867 | 0.0905 | 800 |
| 5% → 5% | 600–799 | 0.0843 | 0.0881 | 800 |
| 20% → 20% | 400–599 | 0.2588 | 0.2274 | 371 |
| 20% → 20% | 600–799 | 0.2640 | 0.2289 | 378 |
| 50% → 50% | 400–599 | 0.4161 | 0.2519 | 3 |
| 50% → 50% | 600–799 | 0.4147 | 0.2519 | 6 |
| 5% → 20% | 400–599 | 0.2588 | 0.2437 | 800 |
| 5% → 20% | 600–799 | 0.2640 | 0.2486 | 800 |
| 20% → 5% | 400–599 | 0.0867 | 0.1690 | 371 |
| 20% → 5% | 600–799 | 0.0843 | 0.1672 | 378 |

Each row has 200 trials per rule. Scenarios with the same current noise reuse those same test streams. There are 8,000 comparisons across 4,800 distinct test streams. At 20% noise in both cohorts, the paired mean differences were −0.0314 and −0.0351 with standard errors of 0.0035 and 0.0036 by trial. The fixed model wins when its assumption is right. Old noisy data can suppress useful questions after conditions improve. Even on pure noise, nine follow-ups slipped through in 1,600 trials and the neutral forecast did slightly better. These are simulator results. Human usefulness and model performance in real projects remain unmeasured.

## 中文说明

[拖动滑块](https://263311487-ux.github.io/curious-loop/trail.html?mode=calibrate&lang=zh) · [宿主接入](hosts.md#中文接入) · [可运行的 Python 例子](#try-it)

只开缓存的构建快了一次。下次还会快吗？原模型假设独立出错率为 5%，两次观测一致的概率是 0.95² + 0.05² = 90.5%。若过去 32 对同条件复测中有 22 对吻合，校准后的预测为 66.67%。只有 20 对吻合时，模型把预测退回 50%，不再追问另一种设置。这里预测下一次观测，和原版复盘时四种解释中的 90.25% 权重含义不同。

**试用。** 安装后运行 `curious-loop trail --calibration-demo` 查看全部 33 档结果。在源码目录运行 `python -m examples.calibration`。演示中，今天的成本和速度线索同样显眼，旧算法按名称先选了成本。独立复测里成本只有 16 对吻合，速度有 22 对，于是校准后先问速度。

**接入。** 用 `curious-loop enable . --calibrate --preview` 预览，已包含跨轮追问。宿主从新的历史开始，第一轮可传入 `{"calibration":[...]}`，随后使用[原有轮次格式](trail.md#中文说明)。Python、Node.js、标准输入和本地 MCP 共用同一格式。使用私有目录时，单独提交校准轮，完全相同的重试不会占用新轮次。历史数据不参与当前选题或投票，但计入 64 轮、512 条记录和 2 MiB 总上限。没有校准轮时保持原行为。

**每相邻两条为一对。** 必须事先配好，每对针对同一个案例，在相同条件下独立测两次。只能用经过授权、能代表当前环境的早期记录。每条编号不同，字段一致。不能根据结果挑选、重新配对或把同一条记录复制两遍。宿主须确保这些条件成立。

**什么时候跟进。** 每个结果的两组条件分开计算。各组至少 8 对，每对的首次结果中，真和假各至少有 2 次且各占至少八分之一。吻合率的单侧 95% Wilson 下界还要高于一半。通过后，用（吻合对数 + 2）除以（总对数 + 4）估计重复概率。一次真取该概率，一次假取其补数，多次取平均，没有观测或未过门槛时取 50%。只有两组都通过才会提示。宿主只响应顶层动作，保持安静时不要把状态表里的进度当成新消息。完成后按当时的记录保留快照。校准过的复盘不提供解释权重，平票不选赢家。

**实测与边界。** [上表与复算命令](#results)覆盖 4,800 份不同的模拟测试流，共 8,000 次比较。每次都给两条新证据，即使没有追问也在随后 32 个新样本上计分。20% 噪声下误差下降，5% 时略有上升。纯噪声时 1,600 次中仍追问了 9 次，始终预测 50% 的误差还略低。过去嘈杂、现在变稳定时，旧经验会压住有价值的追问。模型假定真假两侧的重复性相近，严重偏斜保护无法排除所有误判。没有独立、可比的历史记录时，请使用原模式。模拟结果不能证明真实项目中的普遍提升。
