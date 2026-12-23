# What makes your AI ask again?

[Try five chats](https://263311487-ux.github.io/curious-loop/resume.html) · [中文说明](#中文说明) · [Host setup](hosts.md) · [Source](../curious/resume.py)

In the demo, a backlog initially predicts a delay on the next job. Later, the same clue predicts an on-time finish. When is that change worth your attention?

| Jobs seen | Reversal | Stable | Dismissed at 192 |
| --- | --- | --- | --- |
| 192 | Ask about a delay | Same | Cancel the question |
| 256 | Supported on 30/32 new pairs | Same | Quiet |
| 320 | Wait after one changed batch | Quiet | Quiet |
| 384 | Ask about the opposite prediction | Quiet | Quiet |
| 448 | Supported on 30/32 new pairs | Quiet | Quiet |

The [page builder](../tools/build_resume.py) runs the Python policy on simulated jobs. The host supplies events and decides when to invoke it. No chat history is collected by the page. No background service or model training is involved.

```sh
curious-loop resume --demo
curious-loop resume --demo stable
curious-loop resume --demo dismiss
curious-loop enable . --resume --preview
```

## Host contract

After [installing](hosts.md#install-and-try-it), try this in Python. Each invocation starts with an empty model. Replace the simulated turns with authorized evidence from one project.

```python
from curious.resume import resume, simulated

history = []
for turn in simulated("reverse"):
    history.append(turn)
    state = resume(history)
    for update in state["updates"]:
        print(update["at"], update["action"], update.get("verdict", update.get("direction")))
```

Send the same history as `{"turns":[...]}` to MCP `curiosity_resume`, [Node.js](../examples/drive.mjs) `curiosityResume({ turns }, executable)` or `curious-loop resume` on standard input. The [project instructions](../curious/data/resume.md) let the model decide when to check. For a guaranteed call, connect your own verified-result handler. These interfaces write no history by default.

```json
{"turns":[{"events":[{"id":"job_1","facts":{"backlog":true,"on_time":false}}]}]}
```

- Supply the complete ordered history, up to 64 turns. Each turn contains up to 512 events or a single explicit user choice like `{"dismiss":"on_time"}`. The flag must already exist. Preserve every dismissal. It cancels an open question involving that flag and excludes it as either predictor or outcome for this history.
- Use stable local IDs and the same 1–8 boolean flags throughout. Names and IDs are Python identifiers of 1–64 characters. No personal or sensitive information. Keep JSON requests within 2 MiB. A reused ID with different facts is an error. Identical repeats add no evidence. Drop empty turns and retries from future requests to conserve the 64 input slots.
- Process only the final turn's `updates`. One turn can contain multiple actions. Combine related actions and report each material (action, at, target) once per history. An identical full replay returns identical actions. Appending a duplicate-only turn emits none. A `dismissed` action acknowledges the choice silently. The `pending` snapshot can persist between calls and is never a new alert.
- `learning` means fewer than 192 distinct events. `waiting` means a question is open. `quiet` can change on the next batch. Stop at `complete` after 2,048 distinct events or 64 effective turns. On turn 64 no new question can open. Finish any pending review with enough evidence or explicitly dismiss its topic. A partial final batch that strands a review is refused. A last-slot dismissal is always honored and any other open question expires without a verdict.

## Optional local history

For a CLI host that cannot replay earlier observations, choose a private existing directory separate from the project, neither inside it nor an ancestor. Run from the same project root every time. Use 0700 permissions and your own directory on POSIX. On Windows, restrict directory access to your account. Use a fresh location for each independent history.

```sh
curious-loop resume --memory ../private < turn.json
curious-loop resume --memory ../private --show
```

The first command reads **one turn** such as `{"events":[{"id":"job_1","facts":{"backlog":true,"on_time":false}}]}`, without a `turns` wrapper. In PowerShell use `Get-Content -Raw turn.json | curious-loop resume --memory ../private` with UTF-8 input. The second command returns a snapshot without writing or repeating an alert.

- Storage is opt-in, append-only **plaintext** including original events and dismissals. Each saved turn includes a checksum. The total limit is 4 MiB with metadata. Empty retries write nothing. If two writers race, retry the failed turn after checking the current history. A checksum detects accidental changes and provides no encryption or authentication.
- The namespace depends on the working directory path and filesystem identity. Moving the project can start a fresh history. Keep the storage location consistent and outside version control. The [comparison history](trail.md) and [text notebook](remember.md) are separate.
- Older observations rotate out of the active forecast. They remain in history for replay and deduplication. Dismissal controls future questions and leaves stored events intact. Follow your own retention policy for the entire history and any backups. Never silently discard a dismissal or reset a history to get another chance to ask.

## What changes the question

Every 64 distinct events form 32 disjoint pairs, even across chat boundaries. For each ordered pair of different flags, predict the second event's outcome using the first event's clue. The policy chooses both flags. Keep pairs independent of each other. Dependence, hand-picked boundaries and repeated tuning can invalidate the statistical checks.

1. Use the [learning progress rule](progress.md) with fixed minimum gain 0.05. Train the older predictor on one batch and the newer predictor and own-state baseline on the next. On a third batch require the newer model to beat **both** forecasts by at least 0.05 mean squared probability error. Require sufficient variation, 24/32 directional matches and the conditional test adjusted across both signs, all ordered pairs and 29 selection opportunities. For two flags the multiplier is 116.
2. Before ranking, exclude dismissed flags and previously asked pairs. Allow one exception per ordered pair, regardless of its earlier verdict. At least 192 new events must have arrived since the original question. The direction must reverse, and both the recent training batch and the scoring batch must reach 24/32 matches for the new direction. If the rule changes too soon, evidence of improvement can disappear before reopening becomes eligible.
3. Freeze at most one winning prediction. An `ask` that reopens a question carries `reopened: true`, `previous_at` and `previous_direction`. With 64 more events, review the frozen prediction first. A `supported` verdict needs coverage, 24/32 matches, both gains and an unadjusted conditional tail at most 0.05 on this new batch. A `rejected` or `inconclusive` result does not justify the prediction. A new question can follow a review in the same turn.

This estimates predictive relationships. It cannot tell you what caused the change. The adjustment covers selection within one bounded history. It gives no guarantee across all reviews, repeated histories or alternative feature choices.

## Results

Run `python -m examples.resume` from a checkout to measure a [one-entry Python cache](../examples/resume.py). Every pair starts cold. The first key is random. The second starts random, then becomes A for three batches and B for three. The agent selects the first key to predict a hit. It correctly predicts 32/32 fresh pairs in each direction. Dismissing hits at 192 suppresses both reviews and the reopening. This is a controlled workload.

Run [`python -m tools.evaluate_resume --seeds 200 --start-seed 0`](../tools/evaluate_resume.py) to reproduce 2,800 simulations. Each cell contains 200 streams of 704 events, **including silent streams**. The same seeds are paired across seven scenarios and two noise levels. Each independent pair carries one familiar perfect rule, two noise flags and, after event 64, a new rule with random predictor, outcome and sign. Noise independently flips that new rule's outcome.

| Sustained reversal after | Noise | Correctly reopened | Reopened and supported | Both original and reopening supported | Any supported reversed rule | Same policy with permanent retirement |
| --- | --- | --- | --- | --- | --- | --- |
| 256 | 5% | 173 | 173 | 172 | 187 | 14 |
| 288 | 5% | 177 | 177 | 175 | 191 | 14 |
| 512 | 5% | 171 | 171 | 169 | 185 | 14 |
| 256 | 15% | 20 | 18 | 18 | 69 | 51 |
| 288 | 15% | 22 | 18 | 16 | 57 | 39 |
| 512 | 15% | 24 | 24 | 21 | 61 | 37 |

The first question selected the planted predictor, outcome and sign at 192 in 185/200 streams at 5% noise and 66/200 at 15%. Of those, 183 and 58 earned support at 256 without dismissal. A correct reopening requires the original signed question before reversal and its exact opposite afterward. The final two columns also count a first discovery after reversal. The comparison changes only the permission to reuse an ordered pair.

**The failure cases matter.** Stable histories and reversals lasting only one batch had zero reopenings. When the reversal lasted two batches and ended just before review, it triggered 173/200 reopenings at 5% noise and 18/200 at 15%. None passed the next review. Dismissing the outcome at 192 prevented any later question or review involving it in all 400 dismissal histories. High noise hid many genuine changes. These simulations do not measure user satisfaction or real-world success.

## 中文说明

[切换三种情景](https://263311487-ux.github.io/curious-loop/resume.html?lang=zh) · [宿主接入](hosts.md#中文接入) · [代码](../curious/resume.py)

在模拟任务里，AI 自己选中「积压」和「准时」这两个字段。第 192 条时它问，有积压是否预示着下个任务会延迟？第 256 条时，新的 32 对任务中有 30 对支持这个猜想。到第 320 条，一批记录指向了相反的规律。它先等了一批。第 384 条才重新追问，第 448 条用新数据复核。选「不再追问」后，同一批新数据也不会让它再提这个话题。

- 运行 `curious-loop resume --demo`，加 `stable` 或 `dismiss` 试另两条路径。用 `curious-loop enable . --resume --preview` 预览宿主说明。是否触发由宿主决定。想每次新结果到来都运行，就把调用接进自己的结果处理流程。工具不在后台采集数据。
- 按[上面的输入示例](#host-contract)，Python 使用 `resume(turns)`，Node.js 使用 `curiosityResume({ turns }, executable)`，MCP 使用 `curiosity_resume`，命令行用 `curious-loop resume`。每次重放同一项目获准使用的完整历史。最多 64 轮，每轮至多 512 条事件，合计最多 2,048 条不同事件，JSON 请求控制在 2 MiB 以内。每条的本地 ID 和字段名都是 1–64 个字符的 Python 标识符，固定使用 1–8 个真假字段。勿传隐私或敏感信息。
- 相同 ID 和内容不重复计数，内容冲突则报错。后续请求省略空轮和重复提交的轮次。只报告最后一轮 `updates` 里有实际影响的新动作，按历史、动作、位置、目标去重。`pending` 是快照。只有用户明确要求放下时，才追加如 `{"dismiss":"on_time"}` 的记录。它会取消相关待验证问题，在这份历史中一直排除涉及该字段的预测。
- 默认不保存历史。需要跨进程接续时，可在同一个项目根目录使用 `curious-loop resume --memory ../private`，每次只从标准输入接收一轮。加 `--show` 只查看快照。请提前准备与项目互不包含的私有目录，POSIX 用 0700，Windows 自行限制访问。原始记录和放下决定都会**明文保存**，含校验信息共限 4 MiB。旧数据会退出预测窗口，但仍留在历史中。放下不会删除文件。详见[本地存储](#optional-local-history)。
- 每 64 条分成 32 个不重叠的相邻对，各对之间应相互独立。沿用[学习进展算法](progress.md#中文说明)，新预测的平均平方误差要比旧预测和仅看目标自身的预测都低至少 0.05，还须通过覆盖和多重检验。已问过的有向字段组合，至少再等 192 条，且相反方向连续两批各命中至少 24 对，才有机会重提一次。再等 64 条独立数据复核，区分支持、否定、证据不足。复核不证明因果关系。
- 达到 2,048 条或 64 个有效轮次就结束。最后一轮不再开新问题。如仍需复核，最后一轮须提供足量记录，或明确放下该问题。最后一轮明确放下其他字段时，未完成的问题也会到期，不能算作已验证。

### 实测与局限

[完整对照表](#results)包含 2,800 条模拟历史，每组 200 条，沉默也计入分母。对第 256 条后持续反转的规律，5% 噪声下有 173 条重提并获新证据支持，15% 噪声下只有 18 条。若将反转后才首次发现规律的情况也算上，前者共 187 条获得支持，禁止重提时为 14 条。噪声较高时两者分别为 69 条和 51 条。

稳定和只变化一批的情景均未重提。变化持续两批、恰好在复核前消失时，两种噪声下分别有 173 和 18 条触发了重提，复核通过数均为零。400 条明确放下的历史中，没有再收到涉及该字段的提问或复核。运行 `python -m examples.resume` 可实测 Python 缓存，两个方向各在新数据上命中 32/32。这些结果来自模拟和受控实验，实际工作收益仍需验证。
