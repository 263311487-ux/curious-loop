# What should an agent do between requests?

[Play three simulated check-ins](https://263311487-ux.github.io/curious-loop/pulse.html) · [中文上手](#中文上手)

Run `python -m curious pulse --demo` in the checkout or `curious-loop pulse --demo` after installation. It creates a temporary notebook, replays two saved proposals, runs the real checks without delays and discards the temporary copy. No model or network is needed.

| Pass | Why it spoke or stayed quiet | How to check |
| --- | --- | --- |
| 1 | The prediction “live drafts reduce mean time to close” failed on the first sample and held on the second. | [First sample](../examples/pilot.csv) gives 53 vs 42 seconds. [Second sample](../examples/revised/pilot.csv) changes only four live close times to 31, 33, 35 and 37. Their mean is 34. The corrections comparison is unchanged. |
| 2 | A [studio](../examples/studio.md) and a [greenhouse](../examples/greenhouse.md) both mention feedback delay. | Try reducing the delay in each setting. Does either still overshoot just as often? The shared words alone establish no mechanism. |
| 3 | Both findings are in memory. | The normal command prints nothing. The demo shows this quiet decision. |

All inputs in this replay are synthetic. A difference in eight observations cannot establish why the means changed. The web page illustrates the same sequence on a simulated clock.

## Use a private notebook

Start with a fresh directory. The first command saves two earlier predictions. The second checks the revised sample and two other notes, once immediately and twice more at five-second intervals. The third restores the original table to show the verdict changing back. All files are supplied explicitly.

```sh
python -m curious investigate --notes examples/pilot.md --table examples/pilot.csv --proposal examples/pilot.proposal.json --proposal examples/pilot.followup.json --memory .curious/pulse
python -m curious pulse --notes examples/pilot.md --table examples/revised/pilot.csv --notes examples/studio.md --notes examples/greenhouse.md --memory .curious/pulse --checks 3 --interval 5 --explain
python -m curious pulse --notes examples/pilot.md --table examples/pilot.csv --memory .curious/pulse --explain
python -m curious history --memory .curious/pulse --json
```

For your own notes, a single pass can work with just two named files.

```sh
curious-loop pulse --notes design.md --notes research.md --memory .curious/project --json
```

- Each foreground pass rereads the inputs and saves at most one new receipt. Default to one pass or use `--checks 1` through `60`. The delay between passes is 60 seconds by default. Choose `--interval` between 5 and 3600 seconds. Processing time is additional. Ctrl+C stops the process. It installs no scheduler or service.
- If an existing scheduler runs a single pass, wait for it to finish before starting another in the same directory. With `--json`, each reported pass emits one JSON object with `pass`, `action` and `receipt`. Success with empty output means silence. `--explain` includes quiet events, decision reasons and model generation counts. Read stderr and check the exit code for errors.
- A numeric `--table` needs a `group` column and numeric metrics. Seed predictions with [investigate](inquiry.md) or explicitly enable a model for new ones. A fresh notebook with a table alone has no predictions to revisit. Each latest, undismissed test keeps its original direction. It needs the same filenames and the original quotation on its cited line or at just one new location. Missing quotes, groups or metrics skip that test. Reordering rows or changing only unrelated numbers stays quiet.
- For [competing hypotheses](seek.md), save the initial `seek` run with `--memory DIR`. Pass the same primary note, table paths and notebook to Pulse. Changed survivors take priority over changes in the means alone. Pulse repeats the saved budget, tie order and any extra audit. If the run stopped early without an audit, a change confined to unchecked metrics can go unnoticed.
- For a saved [two-table analogy](bridge.md), use exactly two notes and `--table A.csv --second-table B.csv` in their original pairs. This selects paired rechecks in place of single-table rechecks and rules out `--ollama`. Each note is limited to 8 KiB and 200 lines. Use the same four file paths and notebook as the initial `bridge` call. Other local leads are still eligible.
- Saved predictions with changed verdicts come first, then changed means or sample sizes. Next come changes to grouped `--csv` or documentation `--manifest` checks, requested follow-ups, mix checks, fresh counterexamples and open questions. [Explicit votes](topics.md) inform the open-question ranking. Every third new top-level question or connection favors unseen topics by default. Adjust with `--explore-every 2` through `100`.
- Choose up to 12 distinct UTF-8 notes totaling at most 1 MiB. The first pairs with the table, manifest or optional model. With a table or model, that first note must fit 24 KiB and 500 lines. Avoid reusing a filename across unrelated inputs. Keep a separate private notebook per project. Local JSON can contain excerpts and results. Never publish your private notebook.
- [Cross-note questions](connect.md) now favor marked terms and passages with change or measurement cues on both sides. Use `--loose` to include weaker matches. `--explain` reports the number of pairs filtered before deduplication. Word overlap is a heuristic. Mark a distinctive phrase with backticks in two notes to help the engine spot it. An open receipt is a suggestion for a test. The program never executes instructions in a note.

## A separate agent tried the next question

After the synthetic recheck, a separate agent received the five notes, the available columns and labels, and the two current verdicts. It saw no numerical cells. It chose the only remaining metric, time until first text. We saved its [exact proposal](../examples/pilot.first-text.json). Reproduce the calculation on the revised sample.

```sh
python -m curious investigate --notes examples/pilot.md --table examples/revised/pilot.csv --proposal examples/pilot.first-text.json
```

The live mean was **1.5 seconds**, against **6 seconds** for complete drafts. This is an extra, explicitly requested proposal outside the three-pass replay. It demonstrates the handoff between an agent and the checker. It does not measure a model's general ability to discover useful questions.

## Optional generation

```sh
curious-loop pulse --notes brief.md --table tickets.csv --memory .curious/support --checks 3 --interval 30 --ollama qwen3:4b --model-budget 2 --explain
```

Only use this with a [trusted local Ollama server and installed model](inquiry.md). Each pass tries the local checks first. On an idle pass, it can request one proposal. The generation budget defaults to one per invocation and can be set to 1–3. These limits control calls, not wall-clock time. Each generation also needs a model metadata check. The client connects to loopback. Configure the server itself for local inference.

Only the first note goes into the prompt, alongside any table schema, group labels, row count, up to six recent question summaries and verdicts from the same filenames, and matching topic preferences. Keep measurements and private text out of that note. A model can suggest a question. Local code verifies its quote, validates the comparison and computes the means. Without a table, a proposal stays open.

An empty JSON object or duplicate leaves an empty `.quiet` file in the notebook keyed by a digest of the model and context. Restarting with that context skips the model. Changed notes, schema, recent outcomes or relevant votes can reopen exploration. A malformed response is an error. Silence does not imply the model has exhausted all useful ideas.

## 中文上手

[先看三轮模拟](https://263311487-ux.github.io/curious-loop/pulse.html?lang=zh)。在仓库中运行 `python -m curious pulse --demo`，会用同一批模拟资料、本地算法和临时记忆复算，省去等待时间。

换成你自己的两份笔记，可以这样运行。

```sh
python -m curious pulse --notes design.md --notes research.md --memory .curious/project --checks 3 --interval 60 --explain
```

第一轮立即开始，之后每轮结束等 60 秒再查。每轮最多报一条，默认只检查一次。去掉 `--explain` 后，没有新线索就不输出。Ctrl+C 可以中止。程序不会安装定时任务。一次最多 60 轮，每轮间隔 5 至 3600 秒。

若要复验旧预测，先用 `investigate` 把预测存入同一记忆目录。再给 `pulse` 提供同名的首份笔记和 `--table` 数据表。可以直接复制[上面的四条命令](#use-a-private-notebook)，观察结论翻转、跨笔记联想、静默和恢复旧数据后的再次翻转。已忽略、缺少引文或找不到分组和指标的预测会跳过。共同用词只能提示一个可能的联系。[跨笔记联想](connect.md#中文说明)默认优先选择标记词或两边都出现变化、测量线索的词。用 `--loose` 可以纳入弱关联。

只读取指定资料和项目记忆。最多 12 份笔记，合计不超过 1 MiB。带表格或模型时首份笔记限 24 KiB、500 行。每个项目请分开存放记忆，记录里可能有原文。默认离线。指定 `--ollama MODEL` 后，只有本地线索用完才会请求提问。首份笔记、表结构、分组名、行数、近期问题摘要和结果状态、相关偏好可能发给该服务。只使用可信的本地服务。每轮至多一次生成，整次运行默认一次，可用 `--model-budget 2` 或 `3` 增加。模型拒答或重复时会保存空的标记文件，防止相同上下文在重启后反复调用。

想复查[同一问题的多种解释](seek.md#中文上手)，先用 `seek --memory DIR` 保存提案，再给 Pulse 传入原路径下的首份笔记、表格和同一记忆目录。它沿用原检查上限、同分顺序和复核设置，优先报告候选发生变化的实验。若当初提前停下且未开启完整复核，只有未查指标改变时可能没有提醒。

想自动复查[两份笔记和两张表的类比](bridge.md#中文上手)，请先用 `bridge` 存下两项预测，再向 `pulse` 明确传入原来的两条 `--notes`、`--table A.csv --second-table B.csv` 和同一记忆目录。每篇笔记限 8 KiB、200 行。此时只复查成对的预测，仍会检查其他本地线索，不能同时指定模型。

## Ideas we learned from

[florianmodel/curiosity](https://github.com/florianmodel/curiosity) treats silence as a valid heartbeat decision. [Weaponized Curiosity](https://github.com/AyushRajSinghParihar/weaponized-curiosity) pairs investigations with evidence and budgets. [HypoGeniC](https://github.com/ChicagoHAI/hypothesis-generation) explores how errors inform new hypotheses. [autoresearch](https://github.com/karpathy/autoresearch) illustrates a repeatable experiment within a fixed budget. Curious Loop applies these ideas to explicitly selected local files and a notebook of reproducible comparisons.
