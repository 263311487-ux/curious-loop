# What was I still trying to understand?

[Four simulated chats](https://263311487-ux.github.io/curious-loop/trail.html) · [Connect a host](hosts.md) · [中文说明](#中文说明)

A team wants to know which build setting to keep. In 16 observations, caching and batching always change together. One observation with caching alone can test a guess, but it leaves another explanation alive. If the build was fast, perhaps **either** setting works. If slow, perhaps **both** are necessary.

The agent can save a question before either answer is known. A later observation can trigger the next question without the user picking a topic. The host supplies the evidence and controls every action. Installing instructions alone gives the model no new access to earlier chats.

[Optional calibration](calibration.md) uses a separate earlier cohort of matched repeats to decide whether to ask. Below is the original behavior when no cohort is supplied.

## Host contract

With [the package installed](hosts.md#install-and-try-it), run this complete simulated example in Python.

```python
from curious.trail import trail

def build(i, cache, batch, fast):
    return dict(id=f"build_{i}", conditions=dict(cache=cache, batch=batch),
                results=dict(fast=fast))

turns = [dict(records=[build(i, x, x, x) for i, x in enumerate([False, True] * 8)])]
assert trail(turns)["action"] == "ask"
turns.append(dict(records=[build(16, True, True, True)]))
assert trail(turns)["action"] == "quiet"
turns.append(dict(records=[build(17, True, False, True)]))
assert trail(turns)["conditions"] == dict(cache=False, batch=True)
turns.append(dict(records=[build(18, False, True, False)]))
assert trail(turns)["leader"] == "cache"
assert trail(turns[:1] + [dict(dismiss="fast")] + turns[1:])["action"] == "quiet"
```

For an actual check run `python -m examples.trail` from the checkout. The [host](../examples/trail.py) starts with 16 deliberately paired inputs to Python’s CSV writer. A repeated record produces silence. The writer quotes a field containing only a double quote and also one containing only a comma. Both observations support the **either** rule for these settings. The example supplies its own permission and two-check limit.

Send `{"turns":[...]}` to `curious-loop trail` on stdin, [Node.js `curiosityTrail(input, executable)`](../examples/drive.mjs) or local MCP `curiosity_trail`. These interfaces replay a complete ordered history from one project on each call and keep no state. Never send private text, credentials or personal information. Host logs may retain inputs.

- Use up to 64 turns and 512 total records including repeats. Limit JSON to 2 MiB of UTF-8. Each turn has exactly `records` or `dismiss`. A dismissal names a known result, only on the user's explicit request.
- Each independent observation has a stable local `id`, 1–8 boolean `conditions` known in advance and 1–8 verified boolean `results`. Use the same disjoint field sets throughout. Names and IDs are identifiers of 1–64 characters. Preserve IDs on retry. Changed data under the same ID is rejected.
- Return only the latest action, with the one-based turn `at` (0 for empty history), count of unique `records`, `dismissed` names and a `map` of comparisons. Interrupt at most once per history and turn. Replaying an identical prefix returns the same action. Use the map for inspection, never as a queue of notifications.

| Action | Meaning |
| --- | --- |
| `ask` | Two explanations fit. The first missing combination appears in `conditions`. |
| `quiet` | No new stage to report. A duplicate ID never adds a vote. |
| `follow` | One missing combination arrived. The other becomes the question, even if the answers arrived out of order. |
| `review` | Both settings were observed. This result is a snapshot at completion. Later rows cannot reopen it. |
| `dismissed` | The named result leaves the map for the rest of this history. Keep the dismissal in every replay. |

### How the choice works

1. Start with the [gap selection criteria](gap.md), including the 16-record minimum, latest 64 rows for fitting, and correction over all input and output pairs. Require that **both** contrasting settings are absent from the entire history. Freeze one comparison per eligible result, including all other condition values.
2. Compare later observations against these exact settings. A turn can supply either or both. Keep separate true and false counts until the first turn that covers both. A matched setting may be infeasible to reproduce. Never run an experiment on a suggestion alone.
3. When several results advance together, surface a completed review before a follow-up, then a new question. Break ties by earlier opening, higher original information gain rounded to eight decimals, then result name. All transitions remain visible in the map. No extra message is sent for a change of counts alone.
4. On review, compare the two signed rules A and B, A AND B, and A OR B. Use equal starting weights and assume independent 5% errors. Only fresh matches in the two frozen settings vote. For a rule with h matches, its relative weight is 19 raised to the power of h minus the largest match count. Normalize the four weights. Ties for first return null for `leader`, `model` and `weight`. Use `model` (first, second, and, or) to disambiguate fields named both or either.

One observation per side gives the leading rule 90.25% of the weight. That number depends on the assumed error rate and the four alternatives. It measures neither causation nor real-world reliability. Other variables, shifts in conditions or correlated errors can overturn the interpretation. A completed comparison is a historical record. It does not monitor for subsequent drift.

## Optional local memory

For a host with permission to save records locally, run from the same project directory each time. Choose an existing dedicated private folder outside and separate from that project. Use mode 0700 on POSIX. On Windows check its inherited permissions yourself. Only use a trusted local filesystem.

```sh
curious-loop trail --memory ../private-trail < first-turn.json
curious-loop trail --memory ../private-trail < next-turn.json
curious-loop trail --memory ../private-trail --show
```

These are shell redirections. In PowerShell use `Get-Content -Raw first-turn.json | curious-loop trail --memory ../private-trail` with UTF-8 input. Each file holds **one turn**, for example the first and third elements of the Python list above. `--show` reads the current snapshot without writing or raising a new notification. Repeated IDs and repeated dismissals consume no space or turn. The counter tracks saved turns only.

Each accepted turn creates a numbered plain JSON file in a subdirectory keyed by working directory and filesystem identity. Moving the project can change that key. The files are readable by anyone with access. A checksum catches accidental edits and misplaced entries. It provides no protection against malicious changes or removal of the last file. Concurrent writes to the same slot fail rather than replacing an entry. Check the current snapshot before retrying. Up to 64 saved turns, 512 distinct records and 2 MiB including metadata. Back up and archive a full history before starting a separate study. Dismissals and closed records remain on disk. Never drop dismissals to resume an abandoned question. The [text notebook](remember.md) is separate. Nothing polls or loads private history automatically.

## What we measured

Run both commands from the checkout. The second uses another 200 seeds per rule.

```sh
python -m tools.evaluate_trail
python -m tools.evaluate_trail --start-seed 200
```

The [simulation](../tools/evaluate_trail.py) starts with the same 16 clean builds, repeats one ID alongside another clean build and supplies both missing results unconditionally. Each row below contains 200 trials for each of four possible rules. Split results and 32 fresh, balanced holdout labels per trial flip independently at the stated rate. Lower mean squared probability error (Brier score) is better.

| Seeds | Label error | Leading rule correct | One check | Two checks |
| --- | ---: | ---: | ---: | ---: |
| 0–199 | 5% | 730/800 | 0.1649 | 0.0812 |
| 200–399 | 5% | 738/800 | 0.1665 | 0.0790 |
| 0–199 | 20% | 524/800 | 0.2575 | 0.2686 |
| 200–399 | 20% | 502/800 | 0.2565 | 0.2717 |

Across these 3,200 designed trials, replaying `gap` on all unique records repeated the first question and never asked for the reverse after the first answer. The frozen comparison stayed quiet on the second turn and asked for the reverse every time. This tests one deliberately repeated pattern. It says little about how often such patterns occur.

Both score columns use the same [four-rule predictor](../curious/gap.py) with a fixed 5% error assumption. They measure the value of the second observation separately from the question policy. **At 20% noise it hurt.** A single observation moves the forecast for its setting from 0.5 to 0.905 or 0.095. When two independent labels flip at rate p, they disagree with probability 2p(1−p). At p = 0.20 the expected score on that setting is 0.009025 + 0.81 × 0.32 = 0.268225, worse than staying at 0.5 (score 0.25). Avoid using one result to justify a consequential decision.

## 中文说明

若有独立的历史复测记录，可以[加入校准](calibration.md#中文说明)，让过去的吻合程度影响是否追问。以下为未提供校准数据时的行为。

[体验四次模拟对话](https://263311487-ux.github.io/curious-loop/trail.html?lang=zh) · [接入宿主](hosts.md#中文接入) · [可直接运行的 Python 例子](#host-contract)

16 次构建中，缓存和批处理总是一起开关。只开缓存也快，可能说明关键在缓存，也可能随便开一项就够。只开缓存很慢，也可能是批处理重要，或两项缺一不可。两种情况下，「只开批处理呢？」都值得保留。宿主交来下一条相关记录时，算法会自己接续这个问题。

**试跑。** 安装后运行 `curious-loop trail --demo` 查看四种结局和放下问题的分支。在源码目录运行 `python -m examples.trail` 可以看到真实的 CSV 写入行为。程序先选出一个未试组合，再看写入器是否给字段加引号，最后检查另一个组合。只含逗号和只含双引号都会触发加引号。

**接入。** 运行 `curious-loop enable . --trail --preview` 预览项目说明。Python 用 `trail(turns)`。命令行 `curious-loop trail`、Node.js 和 MCP `curiosity_trail` 每次接收完整的 `{"turns":[...]}`，默认不保存。每轮只有 `records` 或 `dismiss`。例如用户明确放下后，追加 `{"dismiss":"fast"}`，以后重放时保留这一轮。宿主控制调用时机与权限，没有后台唤醒。

- 最多 64 轮，共 512 条记录，重复也算入输入上限。UTF-8 JSON 最大 2 MiB。每条要有稳定的 `id`、事先知道的 `conditions` 和已核实的 `results`。两组各 1 至 8 个固定布尔字段，名称不交叠。字段和编号用 1 至 64 个字符的标识符。同一编号的相同记录只计一次，冲突则报错。不要提交隐私资料。
- 只返回最后一轮。每段历史的同一轮 `at` 最多提示一次。首次缺少两个对照时可能 `ask`，没有进展就 `quiet`。先来任何一边，都能 `follow` 追问另一边。两边齐了就 `review`，同时到也可以。放下后返回 `dismissed`，该历史内不再追问这一结果。多个目标同时变化时，依次优先复盘、追问、新问题。再按先开启、原始信息增益高、名称顺序选择。其余状态可在 `map` 查看。
- 沿用[选择对照的门槛](gap.md#中文说明)，只在两个组合都没出现过时开启。每个结果只冻结一组对照。其他条件也必须完全一致。复盘只统计开启后这两格的真实记录，保存截至两边齐全那轮的快照。之后的新样本不改写已完成的判断。
- 比较两条可能带取反的规则、两者都成立、任一成立。四种解释起始权重相同，假设独立出错率 5%。每多猜对一次，相对权重乘 19。并列第一时不选赢家。各看一次后，领先解释的权重为 90.25%。这依赖给定模型与假设，无法证明因果。

**跨进程保存。** 经授权可在同一项目目录用 `curious-loop trail --memory ../private-trail`，每次从标准输入接收单轮 JSON。目录须在项目外，事先创建并限本人访问。POSIX 上要求 0700，Windows 需自行确认权限。追加 `--show` 只读当前快照。每个项目按所在路径和目录标识分开保存，移动项目可能无法继续读取。重复提交不占轮次。最多保留 64 个有效轮次、512 个独立编号，含元数据共 2 MiB。文件为明文，放下后原始记录仍保留。校验和可发现部分意外修改，不能防恶意篡改或尾部丢失。并发写入同一位置会报错，请先查看状态。与旧版文字笔记分开，默认不启用。

**实验与失败。** [上表](#what-we-measured)给出两组独立种子的 3,200 次模拟。在这个特意设计的场景，逐轮重跑旧算法总是重复第一问，之后没再提出反向对照。新算法都在第二轮保持安静，第三轮接着问。两组都无条件收到两条结果。用同一个预测器在每次试验的 32 个新样本上比较，多看一次在 5% 噪声时降低了误差，在 20% 时两组都变差。原因是预测器固定假设 5% 错误率，一次观察就把概率从 50% 推到 90.5% 或 9.5%。这些结果只衡量设定场景中的提问行为和额外证据的作用，无法证明模型普遍变得更聪明或有主观体验。
