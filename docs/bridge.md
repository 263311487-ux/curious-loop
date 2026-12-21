# Test an analogy with two samples

[Start in your browser](https://263311487-ux.github.io/curious-loop/bridge.html) · [中文上手](#中文上手)

The [bakery](../examples/bakery.md) waits for a full tray. The [photo app](../examples/photos.md) waits for every upload. What if each delivered the first usable item sooner?

A separate agent saw the two English notes, column names, group labels and row counts. It did not see the measurements. It [predicted shorter waits in both settings](../examples/batch.proposal.json). The demo replays that answer, with a translation in the Chinese view. The notes and numbers are invented to illustrate a contrast.

| Sample | Compare these means | Predicted | Observed | Verdict |
| --- | --- | --- | --- | --- |
| [Bakery](../examples/bakery.csv) | Half tray vs full tray | Lower | 4 vs 7 minutes | Held |
| [Photos](../examples/photos.csv) | Cover first vs all images | Lower | 5 vs 3 seconds | Failed |
| [Alternate photos](../examples/revised/photos.csv) | Cover first vs all images | Lower | 2 vs 3 seconds | Held |

Each group has four rows. One failed prediction breaks the claim that **both** waits are shorter in these samples. Only the second table changes in the alternate run. The two comparisons never mix minutes with seconds. Agreement does not establish the mechanism, a causal effect or statistical significance. A useful next measurement would be how long the app spends preparing the cover before upload.

## Ask your agent

1. Open **Use my data** or edit the example. Enter two notes and a numeric CSV for each. Put measurements only in the CSVs.
2. Preview the prompt. It includes **both full notes**, numbered lines, metric names, group names and total row counts. The program leaves out the numeric cells. Review the text and labels for sensitive details or hints at results. A pasted-table check cannot detect all rewritten data.
3. Give just that prompt to a fresh chat you trust. Paste the JSON back. The browser makes no model requests. Sharing a prompt yourself is subject to your chat provider's policies.
4. Check the cited lines and ask whether the predictions follow from the proposed mechanism. The program verifies exact quotations and arithmetic. It cannot judge the reasoning. Edit either table to repeat a prediction. Editing a note clears the proposed answer.

A reply may be `{}` to abstain. Otherwise supply exactly the fields in the [example](../examples/batch.proposal.json). Use one contiguous quote of 4–400 printable characters per cited line, two different groups in each table and one metric per comparison. `lt` and `gt` mean strictly lower and higher. A tie fails either prediction. An invalid reply produces an error and no partial result.

## Reproduce from a checkout

```sh
python -m curious connect examples/bakery.md examples/photos.md --json
python -m curious bridge --demo
python -m curious bridge --demo --alternate
python -m curious bridge --html offline.html
```

The notes-only filter picks up the weak word “even” and stays quiet. Bridge takes an agent's proposal without requiring overlapping words. This example shows a difference in workflow. It does not measure how often either method finds a useful analogy.

Use the first command below to generate a prompt. The second uses the archived answer. Replace the JSON filename with your own agent's reply for a new experiment. The two `--notes` and two `--table` options pair in order.

```sh
python -m curious bridge --notes examples/bakery.md --notes examples/photos.md --table examples/bakery.csv --table examples/photos.csv --prompt
python -m curious bridge --notes examples/bakery.md --notes examples/photos.md --table examples/bakery.csv --table examples/photos.csv --proposal examples/batch.proposal.json --memory .curious/pair --json
```

An explicit `--ollama MODEL` can replace `--proposal FILE` for one generation on a trusted server at `127.0.0.1:11434`. It receives the same prompt, including **both notes**. Use a locally installed model and check the [server and privacy precautions](inquiry.md). No model is involved in arithmetic or rechecks.

## Revisit the original predictions

When data updates **at the same paths**, rerun with the same private notebook. Choose one of the commands below. An unchanged sample produces `[]` with the first command. The second also looks for other local leads.

```sh
python -m curious bridge --notes examples/bakery.md --notes examples/photos.md --table examples/bakery.csv --table examples/photos.csv --memory .curious/pair --recheck --json
python -m curious pulse --notes examples/bakery.md --notes examples/photos.md --table examples/bakery.csv --second-table examples/photos.csv --memory .curious/pair --checks 2 --interval 5 --explain
```

- With `--memory`, each new result saves both quotes, the proposal, filenames, counts, means and path digests in plain JSON. Keep it private. The CLI reads only the paths you explicitly select. Changing a file's location starts a different pair. Swapping both pairs together preserves their original roles.
- A recheck keeps the original tests. It can relocate a moved quote if the new location is unique. Missing quotes, metrics or groups skip that pair. A changed mean or count can yield a linked result. A dismissed prediction stays retired. Each pass reports at most one new result, prioritizing changed verdicts.
- [Pulse](pulse.md) with `--second-table` rechecks pairs locally. It accepts exactly two notes and disallows `--ollama`. There is no background service.

## Limits

Use four distinct, printable filenames. Each UTF-8 note is limited to 8 KiB and 200 lines. Each CSV needs a `group` column, 1–16 numeric columns, 2–64 groups with at least two observations each, at most 10,000 rows and 1 MiB. Two copies of the same table are rejected even if reordered or reformatted. This cannot establish independence or detect shared observations across different datasets. The JSON reply is limited to 16 KiB.

## 中文上手

[打开中文实验](https://263311487-ux.github.io/curious-loop/bridge.html?lang=zh)。先点“检验两项预测”，再点“替换表 B 再试”。前后使用同一条提案，只有相册的测量值变了。面包店每组四次观察，半盘与整盘平均等 4 和 7 分钟。相册里先传封面与全部上传原先是 5 和 3 秒，换表后是 2 和 3 秒。

这些都是模拟材料。另一位 AI 只看到英文笔记、列名、分组名和行数，没看到测量值。页面重放它的[提案](../examples/batch.proposal.json)，中文为翻译。两边均值分开计算，只要一边相反或持平，“两边都更快”的预测就没有在这组样本中成立。即使两边都符合，也不能证明原因相同。值得追问的是，相册在上传前花了多长时间处理封面？

1. 点“用自己的数据”，填两篇笔记和两张表。每篇笔记最多 8 KiB、200 行。每张表要有 `group` 列和数值列，至少两组，每组至少两行。重新排序或格式化同一张表仍算重复。
2. 预览提示词。它包含**两篇笔记全文**、列名、组名和行数。测量值请只放在表里，避免写在笔记或标签中。页面不会自动联系模型。把提示词发给可信的新对话前，请先检查内容。
3. 将 AI 返回的 JSON 粘贴回来。它可以用 `{}` 表示没有值得检验的类比。程序逐字核对两处引文，检验两项均值预测。请自己判断这个类比有没有道理。编辑表格可以保留同一份预测再测，修改笔记会清空提案。
4. 在命令行里可以用 `python -m curious bridge --demo` 复算，加 `--alternate` 切换第二份数据。上面的完整命令中，`--prompt` 只打印提问材料，`--proposal` 读取保存的回复。只有显式选择 `--ollama MODEL` 才会把两篇笔记和表结构发给指定的本机服务。
5. 使用 `--memory` 保存后，原路径的数据更新时用 `--recheck` 复查。也可以用 [Pulse](pulse.md#中文上手) 定时检查有限轮次。复查不调用模型，预测方向不变，均值或样本量没变就不新增结果。笔记本含引文和计算结果，请保持私密。
