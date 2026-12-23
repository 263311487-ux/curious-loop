# When should the agent ask?

[中文说明](#中文说明) · [Try the replay](https://263311487-ux.github.io/curious-loop/watch.html) · [Install and connect a host](hosts.md) · [Implementation](../curious/watch.py)

The host sends observations as ordinary work produces them. The algorithm chooses a pattern, commits to a prediction when the pattern breaks and checks it once. The host decides which facts matter to the task and whether to surface the question. No model call is needed.

## Try two possible futures

```sh
curious-loop watch --demo shift
curious-loop watch --demo burst
curious-loop watch --demo stable
```

The first two simulated histories have identical records through build 96. The agent learned that `cache_hit` and `fast` usually agree. They agreed on 30 of the 32 reference builds and only 2 of the most recent 16. The agent asks **“Will cache_hit and fast disagree in at least 8 of the next 16 events?”**

| Builds 97–112 | Matches | Result |
| --- | ---: | --- |
| Sustained shift | 2/16 | Prediction met. The change persisted into the new batch. |
| Short burst | 15/16 | Prediction missed. The change did not recur at that scale. |

The stable example never triggers a question. The website replays [precomputed Python outputs](../tools/build_watch.py) and hides later observations visually. The following Python example actually withholds them from the algorithm.

```python
from curious.watch import Watch, simulated

session = Watch()
for event in simulated("shift")[:96]:
    update = session.feed(event)
    if update:
        print(update["question"])
assert session.status == "waiting"

# Supply only the next 16 events, once available.
for event in simulated("burst")[96:]:
    update = session.feed(event)
    if update:
        print(update["verdict"])  # not_repeated
```

## Host contract

Use a single in-memory `Watch()` per episode. In your existing handler for verified results, call `session.feed(event)` once per record. It returns `None`, an `ask` or a `review`. Stop at `quiet` or `reviewed`. No file, network, timer or background service is required. A restart forgets the episode.

```json
{"id":"job_1","facts":{"cache_hit":true,"fast":false}}
```

- Use chronological order and 1–8 consistent boolean fields. IDs and field names must satisfy Python `str.isidentifier()` and be 1–64 characters. Repeating the same ID and facts adds no evidence. Reusing an ID with different facts fails. Count each independent case once. Only pass authorized, non-sensitive facts. Hosts may log tool arguments.
- For live input, run `curious-loop watch --stream` in the foreground. Write one UTF-8 JSON event per line, up to 16 KiB including the newline and up to 512 lines including duplicates. Read stdout concurrently. It flushes one JSON line for each update without waiting for EOF and can exit early at a terminal state. Check exit status. With insufficient evidence, the stream may end without a question or without a review.
- For replay, pass an array of at most 512 events to Python `from curious.watch import watch` then `watch(events)`. Send `{"events":[...]}` to `curious-loop watch` on stdin (UTF-8, 1 MiB, close input), [Node.js](../examples/drive.mjs) `curiosityWatch({ events }, executable)` or [local MCP](hosts.md#local-mcp-over-stdio) `curiosity_watch`. Supply the entire authorized prefix each time. The response contains `seen` (distinct IDs across the whole input), `status` and `updates`. The whole request is validated even after a terminal decision.
- Report each `(action, at)` only once per episode. Positions count distinct events from 1. Combine simultaneous updates into one finding. At `waiting`, let the next 16 results arrive through normal work. Never fetch extra records to fill a batch. [Optional project rules](../curious/data/watch.md) can be previewed with `curious-loop enable . --watch --preview`. Loading instructions does not wire up an event stream.

## The decision rule

1. **Learn.** Use events 1–32 to identify a usual value of one field or agreement or disagreement of two fields. A pair is eligible only if each field has at least six true and six false values. Freeze rules that match at least 29 of 32. With no rules, stop.
2. **Set a reference.** Use events 33–64 only as the comparison batch. Continue with rules matching at least 24 of 32. With no survivors, stop.
3. **Decide whether to ask.** Inspect non-overlapping blocks of 16 ending at 80, 96, …, 496. Require at most 8 matches. Compare each rule's reference and recent match counts with [Fisher's exact test](../curious/notice.py) using twice the smaller inclusive tail, capped at one. Require `p × rules × 27 ≤ 0.05`, counting every rule frozen in step 1. At the first qualifying block take the smallest p. Ties follow single fields then pairs, in sorted field order. Ask whether the next block will contain at least 8 exceptions. With no question after 27 looks, stop.
4. **Review once.** Use only the next 16 distinct events. `observed` counts matches to the old rule across all 16, and `last_eight` counts them in the final 8. At most 8 matches overall meets the count prediction (`prediction_met`). Call the change `persisted` only if the prediction holds **and** there are at most 4 matches in the final 8. With 12–16 matches overall return `not_repeated`. Otherwise return `insufficient`. The review is a descriptive threshold. There is no retry, switch of topic or second significance test.

This is a narrow choice among patterns with a fixed question template. The multiple-comparison bound concerns false questions within one episode under independent, identically distributed events and a fixed input design. Repeated restarts, correlated records, post hoc feature selection and seasonal trends can invalidate that interpretation. Silence can mean too little history, no qualifying rule, a missed change or a change after the final look.

## Seven simulations

Run `python -m tools.evaluate_watch` from a checkout. [The generator](../tools/evaluate_watch.py) uses 200 seeds per condition, eight boolean fields and 512 events. Except for independent noise, a hidden pair agrees with probability 95% before any intervention. Changes start at event 193, exactly on a block boundary. The algorithm receives no field names to target.

| Condition | Asked | Persisted | Did not recur | Uncertain |
| --- | ---: | ---: | ---: | ---: |
| Independent noise | 0 | 0 | 0 | 0 |
| Stable 95% | 0 | 0 | 0 | 0 |
| Force a mismatch at 193 | 0 | 0 | 0 | 0 |
| 5% for 16 events | 188 | 0 | 188 | 0 |
| 5% thereafter | 189 | 189 | 0 | 0 |
| 50% thereafter | 188 | 98 | 7 | 83 |
| 75% thereafter | 57 | 2 | 34 | 21 |

A baseline that learns the strongest pair at ≥90% agreement in the first 32 and asks at the first mismatch after 64 interrupted 189 of the 200 stable streams. For the sustained reversal, watch found the correct pair after a median of 16 new events among the 189 hits. At 75% agreement the corresponding median was 128. The prediction demands a large change. A missed prediction can coexist with a real, smaller change. These counts describe this generator and alignment only.

### What if the change crosses a batch boundary?

Run `python -m tools.evaluate_watch --offset 8` to start the same interventions at event 201. The short reversal spans events 201–216. A question at 208 leaves eight changed events in the review. Even if all eight subsequent events return to normal, the prediction can still be right.

With this offset the short reversal triggered 137 questions in 200 trials. **71 met the count prediction, yet none passed the persistence check.** Of the 137 reviews, 106 were uncertain and 31 did not repeat. The sustained reversal still passed both checks 189 times. We added the final-eight rule after observing this failure, so this is a development check on the same seeds. There is a cost. In the original 50% condition, 113 predictions were met but only 98 changes were classified as persistent. Even a passing review says nothing about permanence beyond those 16 events.

## Daily bike rentals

Run `python -m tools.replay_watch --public` to download the [UCI Bike Sharing dataset](https://doi.org/10.24432/C5W894) by H. Fanaee-T (2013), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The [script](../tools/replay_watch.py) verifies the archive and CSV digests, checks 731 consecutive days and supplies the first 512 in order. It converts each day to four flags for working day, at least 2,000 rentals, normalized temperature ≥0.5 and casual rentals ≥25% of the total. No dataset is bundled.

From January 1, 2011, the first two batches reached 2,000 rentals on 0/32 and 6/32 days. The next three reached it on 11/16, 11/16 and 13/16 days. On **April 22**, the algorithm asked whether at least 8 of the next 16 days would reach 2,000. From April 23 through May 8, **all 16 did**, including 10 working and 6 other days. The original expectation was below 2,000, so `observed` is `[0,16]`.

This exploratory replay uses fields and cutoffs chosen after inspecting the data. It starts in winter. Seasonality and time dependence limit statistical interpretation. The result cannot identify a cause or establish predictive performance on new data.

## 中文说明

[打开中文演示](https://263311487-ux.github.io/curious-loop/watch.html?lang=zh) · [接入宿主](hosts.md#中文接入) · [查看规则](../curious/data/watch.md)

宿主负责把工作中已经核实的事实按时间顺序交给算法。算法自己从这些条件里挑出规律、决定何时提问，并在下一批新数据上复核一次。它能选择的规律有限，问题用固定句式表达。宿主决定是否把发现写进答复。

**先看同一个问题的两种结局。** 运行 `curious-loop watch --demo shift` 和 `curious-loop watch --demo burst`。前 96 条模拟记录完全相同。缓存命中和快速完成在参照期一致了 30/32 次，最近却只一致了 2/16 次。引擎在第 96 条就问，接下来 16 次还会有至少 8 次不一致吗？一个结局只一致了 2 次，另一个恢复到 15 次。换成 `--demo stable` 则全程不问。网页展示 Python 预先算好的回放。[上方示例](#try-two-possible-futures)可以逐条输入，提问时尚未送入复核数据。

**接入。** 每轮创建一个 `Watch()`，用 `session.feed(event)` 接收单条记录。每条只有 `id` 和 `facts`，后者包含固定的 1–8 个真假条件。名字和 ID 要符合 Python 标识符规则，长度 1–64。相同 ID 和事实只计一次，同一 ID 对应不同事实会报错。只传获准使用的非敏感记录。每轮最多 512 个不同事件，重启后遗忘，不启动后台任务。

- 实时模式用 `curious-loop watch --stream`，每行一条 UTF-8 JSON，含换行最多 16 KiB，含重复行最多 512 行。同步读取输出，有新动作就立即输出一行。到达终态时可能提前退出。输入结束前证据不足就让问题保持未决。
- 回放模式用 Python `watch(events)`、命令行 `curious-loop watch`、Node.js 的 `curiosityWatch` 或 MCP 的 `curiosity_watch`。后三者传 `{"events":[...]}`，每次从第一条开始，数组最多 512 条。单次命令行输入上限 1 MiB。返回的 `seen` 统计整份输入的不同 ID，`updates` 包含此前动作，宿主按每轮的动作和位置去重。若一次拿到提问和复核，只汇报合并后的发现。
- `curious-loop enable . --watch --preview` 预览项目规则。装上规则后由宿主决定何时调用。需要每次结果到来都触发时，把逐条接口接到应用已有的事件处理函数。不要为凑数额外取证。

**判断过程。** 前 32 条选出至少符合 29 次的规律，包括单列通常为真或假、两列通常相同或相反。配对时每列的真、假各至少 6 次。第 33–64 条单独作参照，至少符合 24 次才继续。从第 65 条起，每 16 条检验一次，最多 27 次。原规律符合次数降到 8 次或更少，且 Fisher 精确检验的双侧结果乘以最初选出的规律数和 27 后不超过 0.05，才在当批选出最显著的一条发问。每轮最多一问。

提问后只用随后 16 条复核。符合旧规律不超过 8 次，代表整批预测达标。还需要最后 8 条中符合旧规律的次数不超过 4 次，才判定变化持续。整批符合旧规律 12–16 次表示变化未以该幅度重现。其他情况均为证据不足。复核是描述性判断。收到 `quiet` 或 `reviewed` 就停止。只有固定输入设计、记录独立同分布等假设成立时，才可解释单轮误报上限。

**实验。** [上表](#seven-simulations)每组 200 次，均为 512 条、8 个真假字段。变化从第 193 条开始，恰好对齐批次。持续反转时，189 次问对了字段且下一批达到预测。短暂反转时，188 次提问都在下一批得到“未重现”。一致概率从 95% 降到 75% 时，只有 57 次提问、2 次达到预测。未达到预测仍可能存在小幅变化。

**预测达标，变化也可能已经结束。** 运行 `python -m tools.evaluate_watch --offset 8` 把变化推迟 8 条。短暂反转跨过提问时刻，随后 16 条的前半段仍在反转，后半段可能已经恢复。200 组中有 137 组提问，71 组达到整批预测，加入后半段检查后没有一组判为持续。106 组证据不足，31 组未重现。持续反转仍有 189 组通过。后半段规则是看到这个问题后增加的，使用了同一组随机种子，不能当作独立验证。代价是原本一致概率降到 50% 的那组实验中，113 次达到预测，只有 98 次被判为持续。

**公开数据。** [共享单车回放](#daily-bike-rentals)按日期输入工作日、租借量、温度和临时用户占比四项条件。2011 年 4 月 22 日，引擎问接下来 16 天里，能否有至少 8 天租借量达到 2,000 次。4 月 23 日至 5 月 8 日，16 天全达标。旧规律是低于 2,000 次，所以符合旧规律的天数为零。字段和阈值是在看过数据后选定的，冬季起点、季节变化和日期间的相关性都可能影响结果。这次回放只能展示行为，不能据此推断原因或泛化能力。
