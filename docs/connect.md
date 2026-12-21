# When is a shared phrase worth a question?

[Compare two notes in your browser](https://263311487-ux.github.io/curious-loop/connect.html) · [中文说明](#中文说明)

A bakery cuts its **batch size** and gets the first loaves to the shelf sooner. A print shop cuts its **batch size** to reduce waiting time. What happens to time-to-first-item in each shop if you halve a batch while keeping the total work fixed? Either shop could spend longer on setup. Measuring both outcomes could break the analogy.

Now imagine the two notes simply mention **Monday**. Switch to the coincidence example. The default filter holds the question back. Select **Allow weak matches** to see what the filter suppressed.

## Try it locally

```sh
python -m curious connect examples/studio.md examples/greenhouse.md
python -m curious connect examples/studio.md examples/greenhouse.md --json
python -m curious connect --html compare.html
```

Use the checkout or replace `python -m curious` with `curious-loop` after installation. The last command creates a new standalone file. Open it with JavaScript enabled. The page works offline and never calls a model. It keeps edits in the current tab as you switch examples. Clear both notes to discard the draft. Review the prompt before pasting it into a chat. It contains the term and excerpts of both notes, which can include nearby text.

The two positive examples have hand-written questions. Editing either note switches to a general question about the shared variable. The term, excerpts and screening decision are computed from the text in both cases. Each browser input is limited to 8 KiB of UTF-8. The CLI accepts two distinctly named notes totaling up to 1 MiB, reads them in filename order and writes no memory.

## How the filter decides

| Reason in JSON | Interpretation |
| --- | --- |
| `marked` | A phrase occurs in both passages and is marked with backticks in at least one. |
| `change` | The term has a nearby change or measurement cue in both sentences, such as “smaller”, “12 cm” or “减半”. |
| `weak` | Wording overlaps without enough supporting cues. Inspect the excerpts or add `--loose` to get a question. |
| `none` | No eligible pair of passages was found. |

Both modes select at most one phrase per pair. The matcher prefers marked terms, then supported matches, then longer spans. It looks within about 36 characters of the term for a cue in the same sentence. It can combine up to three consecutive English words and looks for short Chinese spans. It skips headings, fenced code, completed tasks and matching sentences. A phrase seen in more than two files is excluded. The CLI indexes up to 65,536 distinct candidates. See the [vocabulary](../curious/data/signals.json) and [ranking](../curious/wander.py).

`connect --json` returns the selected term, reason and passages even for a weak match. A null `receipt` means the filter withheld the question. In [Pulse](pulse.md), the same filter applies only to cross-file connections. `pulse --explain` includes `weak_pairs_held`, the count of pairs screened out **before** notebook deduplication. It may include a pair you already saw. `pulse --loose` accepts weak connections, which can use a turn and be saved in your notebook. The original single-note section search is unchanged.

Check that the term denotes the same measurable thing in both sources. A flute's pitch and a startup pitch can both change, yet refer to different things. The matcher cannot reliably resolve meanings or synonyms. A shared term supports a question, never a causal finding.

## What we measured

A separate agent wrote [24 new synthetic pairs](../examples/connection-test.json) without seeing the matcher or the development samples. The set contains six positives and six negatives in each language. We froze the rules before inspecting these results. We count the first term only. A positive requires an exact, case-insensitive match to the labeled phrase. Negative cases should yield no question.

| Outcome on the final set | v0.7 | v0.8 default | v0.8 loose |
| --- | ---: | ---: | ---: |
| Expected phrase on 12 positives | 6 | 5 | 11 |
| Different phrase on 12 positives | 6 | 1 | 1 |
| Silence on 12 positives | 0 | 6 | 0 |
| Report on 12 negatives | 7 | 0 | 7 |
| Silence on 12 negatives | 5 | 12 | 5 |

The default missed six useful pairs, including “water temperature”. Loose mode recovered the terms and also returned seven unwanted matches. Both new modes shortened “pause after each question” to “each question”. These are small, agent-written examples with subjective labels. They measure one matching rule on these pairs. They cannot estimate how often a user finds a question helpful.

```sh
python -m tools.evaluate_connections --set test --loose
python -m tools.evaluate_connections --set initial --loose
python -m tools.evaluate_connections --set revision --loose
```

Add `--json` for the result of every pair. The v0.7 column uses the original loose matcher. We checked its outputs against the v0.7.0 release on all 60 pairs. Python and browser tests compare the terms, reasons, line numbers and excerpts.

We used [20 initial pairs](../examples/connection-cases.json) and [16 revision pairs](../examples/connection-holdout.json) during development. On the first attempt at the 16 pairs, the filter found only two exact terms among eight positives, returned one other term and missed five. That prompted changes to how we recognize quantities, questions and Chinese comparisons. We kept the original labels. Both sets now serve as development examples and are excluded from the final table.

## 中文说明

[打开两段笔记实验页](https://263311487-ux.github.io/curious-loop/connect.html?lang=zh)。先试“同一天的巧合”，再勾选“允许弱关联”，看看原本被过滤的提问。也可以粘贴自己的两段笔记。页面只在本地计算，每段最多 8 KiB。复制给 AI 的提示词会包含两段引文，分享前请先预览。

两个正例的问题是预先写好的。改写笔记后，页面会根据识别到的共同词套用通用问法。共同词、引文和筛选结果始终由程序计算。两处都出现了变化或测量线索，或者至少一处用反引号标出了共同词，程序才会主动追问。相同词可能含义不同，仍需人或 AI 核对。

使用命令行时，`python -m curious connect A.md B.md` 只对照两个文件，不留记忆。加 `--loose` 可以查看较弱的联想。运行 `pulse --explain` 可以看到本轮压下的弱关联对数。这个数字在去重前计算。使用 `pulse --loose` 时，较弱的联想也会参与排序并可能写入记忆。

在独立编写的 24 组中英文模拟笔记里，默认模式没有打扰任何一个反例，但也漏掉了一半正例。手动探索时，宽松模式找到了 12 个目标词中的 11 个，同时产生了 7 个误报。这些数字只描述本组模拟笔记。实际价值需要由使用者判断。
