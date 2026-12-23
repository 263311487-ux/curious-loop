# What if nobody gives the agent a question?

[中文说明](#中文说明) · [Host setup](hosts.md) · [Algorithm](../curious/notice.py) · [Event example](../examples/notice.py) · [Evaluation](../tools/evaluate_notice.py)

An agent sees orders with three fields. Nobody designates a target. In the first 80 orders, all boxes went through carrier B. Boxes arrived late 32 times out of 40. Bags arrived late 4 times out of 40. **Which pattern survives when the carriers switch packaging?**

| Simulated cases | Delayed | What can they tell us? |
| --- | ---: | --- |
| B with boxes, first batch | 32/40 | Carrier and package agree |
| A with bags, first batch | 4/40 | Carrier and package agree |
| B with bags, fresh batch | 16/20 | Only B predicts the higher rate |
| A with boxes, fresh batch | 2/20 | Only the box predicts the higher rate |

The two explanations diverge on just 40 of the next 80 orders. Those records favor the carrier grouping. Neither the counts nor the comparison establish a cause. The other 40 records cannot separate the explanations.

```sh
curious-loop notice --demo
curious-loop enable . --notice --preview
```

Both commands work after [installation](hosts.md#install-and-try-it). For a checkout, replace `curious-loop` with `python -m curious`. The preview prints the optional project instructions. A model can choose to use the tool. To trigger it reliably on new records, call the policy from a host event.

## Host contract

```python
from curious.notice import notice

def batch(crossed):
    return [
        {"carrier": c, "package": p if crossed else ("box" if c == "B" else "bag"),
         "delayed": "yes" if i < (16 if c == "B" else 2) else "no"}
        for c in ("A", "B") for p in ("bag", "box") for i in range(20)
    ]

rows = batch(False)
first = notice(rows)
print(first["question"])
review = notice(rows, batch(True))
assert first["question"] == review["question"]
assert review["favored"]["field"] == "carrier"
```

- **Choose the split in advance.** Supply an array of verified independent records as `rows`. Optionally supply `holdout` for one review. Keep the original discovery data unchanged. Hold out a whole later batch or independent set of entities. Keep repeated measurements of the same unit together. Avoid uploading personal information, logs or free text. Labels and results are untrusted data.
- **Use a consistent schema.** Each batch has up to 4,096 records. Each record has the same 2–16 fields. Use strings of 1–64 letters, numbers, internal spaces, periods, hyphens or underscores for names and categories. Use local aliases as needed. Omit identifiers. A label with many distinct values is usually unhelpful. No topic, outcome or candidate list is required.
- **Call once per stage.** Use Python as above, the [Node.js adapter](../examples/drive.mjs), MCP `curiosity_notice` or pass a UTF-8 JSON object with `rows` and optional `holdout` to `curious-loop notice` on stdin (2 MiB maximum). With both batches available, one call suffices. The tool does no networking, scheduling, file reading or memory writes. The host may log or transmit inputs.
- **Act on the result.** A `stop` means there is no question to pursue. An `ask` includes the question, proposed check, target, groups and discovery counts. On `review`, read the verdict. Pairs in `match` and `other` are [target hits, group size]. A signed `gap` is the first rate minus the second. For competing explanations, these are the first-only and second-only groups in review. Their shared discovery group was identical.
- **Protect the holdout.** The stateless function recomputes the same question from the same discovery rows. The caller must ensure fresh IDs, a single review and no tuning or retrying. The function refuses identical ordered batches. It cannot detect shuffled copies, overlaps or correlated observations. See [Observer](../examples/notice.py) for an in-memory host that deduplicates event IDs, triggers on batch boundaries and retires after one review or an early stop.

## How the algorithm commits

1. Use discovery data only. Split each eligible field into one category versus the rest, using just one split for a binary field. Skip constants, fields with more than 12 levels and splits with fewer than 20 records on either side. Group identical and complementary partitions, including opposite encodings.
2. Across different fields, rank pairs of distinct partitions by squared phi, `(n h − a b)² / [a b (n−a) (n−b)]`. Here `a` and `b` are group sizes and `h` is their overlap among `n` rows. Prefer the side with more equivalent descriptions as the grouping. With equal counts choose the direction with larger absolute rate gap. Sorted names and values break remaining ties. At most the first two equivalent grouping descriptions enter the question. A duplicated encoding can still be mistaken for a competing explanation.
3. Keep only the highest-ranked pair. Require an absolute gap of at least 10 percentage points and a two-sided Fisher exact p-value times the number of eligible cross-field comparisons at most 0.05. Count comparisons before merging aliases. Use twice the smaller inclusive tail, capped at one, with a numerical floor of 1e-300. These conservative screening thresholds are design choices. The winning discovery gap can be inflated by selection.
4. Freeze the target, grouping, direction and thresholds. Use only fresh cases for the review. A simple association is `repeated` if its direction persists, the absolute gap reaches 10 points and the two-sided p-value is at most 0.05. Otherwise it is `not_repeated` when groups are large enough. In a tie between two groupings, compare only the two kinds of disagreement. A clear gap in either direction yields `distinguished` and a favored grouping. An unresolved tie, fewer than 20 observations on either side, a new category in a selected field or an identical batch yields `insufficient`. No runner-up gets another chance.
5. Treat the results as descriptive unless the sampling assumptions hold. A p-value concerns independence under fixed margins. It cannot prove a minimum true effect or causality. Multiple runs on overlapping data invalidate a single-review interpretation. The tool does not infer intent, recognize every confounder or discover arbitrary multi-field interactions. For a known binary outcome and a choice of allowed observations, try [drive](drive.md).

## What happened in tests

From a checkout, run the default benchmark offline, vary signal strength, or explicitly enable downloads of two public CSVs. The last command verifies the source bytes against pinned SHA-256 values in memory.

```sh
python -m examples.notice
python -m tools.evaluate_notice
python -m tools.evaluate_notice --agreement 0.65
python -m tools.evaluate_notice --agreement 0.55
python -m tools.evaluate_notice --public
```

Each simulation uses seeds 0–199, eight binary fields, 160 discovery rows and 160 fresh rows. The planted pair varies by seed. A fair independent pair agrees half the time. The other fields are independent fair draws.

| Scenario | Asked / 200 | Selected the planted pair | Passed review on that pair |
| --- | ---: | ---: | ---: |
| All independent | 7 | — | 0 patterns repeated |
| 80% agreement | 200 | 200 | 200 |
| 65% agreement | 157 | 155 | 150 |
| 55% agreement | 12 | 2 | 0 |

All seven noise questions failed review. The same screening rule misses many weak signals. These are finite simulations with a known structure. They give no guarantee of a zero false-positive rate or better real-world decisions.

| Public replay | What the algorithm saw | What it did |
| --- | --- | --- |
| [500 published SWE-bench task pairs](paired.md#sources-and-limits) | Fixed shuffle with seed 0. 250 tasks per batch. Task IDs stay in the host. | Asked whether tasks solved by B also had a higher A success rate. The discovery counts were 168/188 vs 8/62. The fresh counts were 157/171 vs 12/79. The association repeated. This says nothing about which setting is better. |
| [Solar Flare (1989), UCI](https://doi.org/10.24432/C5530G) | 323 observations from 1969, then 1,066 from 1978. Omitted all three flare counts. | Two sunspot codes picked the same 65 original rows. The selected area category appeared in 17/65 vs 227/258. Only two later rows separated the codes, both on the same side. Verdict was insufficient. The later data had more error correction. |
| [Bohanec, M. (1988), Car Evaluation, UCI](https://doi.org/10.24432/C5JP48) | Removed the rule-generated class, shuffled with seed 0 and split 864/864. The full grid contains every input combination once. | No question on the first half. The second half was never used for review. |

Both UCI datasets are [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The linked [script](../tools/evaluate_notice.py) records the sources, excluded columns and splits. These are illustrative replays. We knew the public datasets during development. Shared repositories, classification rules and changes in recording practices limit independence and interpretation.

**A small host trial.** Two separate Codex sessions received the same simulated exhibition records and a request for a two-sentence staffing update. One was asked to read the previewed instructions and had a trusted CLI. It called `notice` and compared waits within ticket types. Both sessions recommended staffing desk B. This shows a possible trigger, with no demonstrated improvement in the decision.

## 中文说明

只给一批分类记录，算法会自己挑一个可复核的问题。模拟订单里，前 80 单中，乙只送纸箱，延误 32/40 单。甲只送纸袋，延误 4/40 单。两种解释都符合记录。下一批 80 单里，算法只比较解释有分歧的 40 单。乙送纸袋延误 16/20 单，甲送纸箱延误 2/20 单。结果更支持按承运商区分，无法据此认定延误原因。

- **接入。** [安装后](hosts.md#中文接入)运行 `curious-loop notice --demo`。用 `curious-loop enable . --notice --preview` 预览项目规则。宿主模型自行判断是否调用。若希望按记录数固定触发，可用 [Python 事件示例](../examples/notice.py)。它在内存里按事件编号去重，收到一批就考虑提问，收到下一批就复核，然后停止。无后台任务。
- **输入。** 主动把资料分成两批。用首批 `rows` 选题，预先留好独立的 `holdout`，只验证一次。每批至多 4,096 行，每行 2 至 16 个相同的分类字段。字段名和值用 1 至 64 个字符的字符串，允许字母、数字、中文、内部空格、点、连字符和下划线。命令行从标准输入接收至多 2 MiB 的 UTF-8 JSON。只传非敏感、经核实、获准使用的资料。宿主可能保存或转发输入。
- **选题。** 跳过常量、超过 12 个类别的列和任一组不足 20 条的划分。把同一批记录的等价划分合并，包括反向编码。在不同列之间按二元相关系数的平方排序。第一名须相差至少 10 个百分点，且双侧 Fisher 精确检验的 p 值乘以合并前的可比组合数后不超过 0.05。最多取两个等价分组作比较。选不出就停。
- **复核。** 问题、方向和门槛都在首批确定。新批次里，两组各至少 20 条，方向相同、差距至少 10 个百分点且双侧 p 值不超过 0.05，才标记为复现。若两种解释原先重合，只比较预测有分歧的记录，判断更支持哪种分组。没有足够证据就保留疑问。不会拿同一批记录换题再试。完全相同的有序批次会被拒绝，打乱后的副本和部分重叠需由宿主排除。
- **实测。** 200 组纯随机数据中，7 次提问均未复现。植入两列取值相同概率为 80%、65%、55% 的关系，各跑 200 轮，分别有 200、150、0 轮选中并复现。弱信号很容易漏掉。公开的 500 对编程任务中，算法发现两次运行常解出相同任务。太阳观测的两种分类在后续 1,066 行里只有 2 行出现分歧，证据不足。汽车数据去掉评分后，算法没提问。[上方表格](#what-happened-in-tests)列出来源和复现命令。
- **边界。** 一次模拟排班周报试写中，加载可选规则的 Codex 自行调用工具，按票种核对了等待比例。对照组也建议支援同一柜台。这个例子验证了触发路径，尚未证明能改善决策。相关性无法证明因果。若同一个体反复出现、样本相关或采集方式变化，请只作描述性比较。