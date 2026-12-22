# Let your agent ask, then check its prediction

## One note

[Open the notebook](https://263311487-ux.github.io/curious-loop/) · [单段笔记](#单段笔记)

Choose a saved example or bring your own note. In the [help-link example](https://263311487-ux.github.io/curious-loop/?sample=support), the agent suggests following up with people who never reached the help page. Asking only people who filed a ticket could hide the very problem we want to measure.

The [three examples in each language](../home.js) use synthetic observations. Six separate Codex chats each received a single numbered passage and instructions to propose a check. The English and Chinese replies were produced independently. **Check a sample reply** loads the saved JSON and checks its quote in your browser. The proposed controls were never run. A new agent may pick a different question or return `{}`.

Switch between **Scenario A** and **Scenario B**. The [invented numbers and follow-up questions](../sample-checks.js) illustrate what the original note leaves open. The displayed change is the last row's right value minus its left value. No statistical or causal inference is made.

| Sample | Held fixed | Scenario A | Scenario B |
| --- | --- | --- | --- |
| Help link | Per 100 attempts, tickets fall from 20 to 14 and help opens from 60 to 45 | Unresolved problems rise from 8 to 15 | Unresolved problems fall from 8 to 5 |
| Reminders | 100 bookings, no replacements or rescheduling, no-shows fall from 12 to 8 | Cancellations rise from 8 to 12. Attendance stays at 80 | Cancellations fall to 4. Attendance rises to 88 |
| Preview | Saving immediately takes 9 seconds. Try waiting 3 seconds before clicking | 6 seconds after the click, 9 from preview opening | 9 seconds after the click, 12 from preview opening |

These scenarios appear only when all six fields match the selected sample reply. Edits hide the simulation until you check the original reply again. Personal notes never trigger it. The feedback link opens a public GitHub issue form with only the template name in the URL. Submit invented examples only.

1. **Use my note** accepts up to 24 KiB of UTF-8 text and 500 lines. **Find a lead** looks for contrasts, causal language, absolute claims, unfinished checks, questions and numerical changes, in that order. It keeps the first occurrence of an identical quote. The English and Chinese rules in [note-leads.js](../curious/lab/note-leads.js) can miss good questions and misread context. They skip common Markdown headings, completed tasks, fenced code and sentences with URLs or backticks. They cannot detect secrets.
2. **Use selection** works even if no rule matches. Highlight 4–400 printable characters on one line. Review the quote beside the copy button. The prompt contains instructions, a JSON shape and one passage with its original line number. It omits other passages. Shorten the selection if it includes anything private. The page makes no model calls and stores no notes. Clipboard history and any chat you choose to use have their own privacy settings.
3. Paste a single JSON reply up to 16 KiB. The browser accepts one optional JSON code fence. It verifies the six fields, original line number and exact contiguous quote inside the selected passage. Each string must contain 1–400 printable characters on one line, with at least four characters in the quote. It cannot verify the quality of the prediction or the truth of the claim. A response of `{}` ends the check.

To replay a proposal in Python, save the full original note and the unfenced JSON in separate local files. The CLI checks against the whole cited line. The page also checks that the quote came from the selected passage. The CLI's `investigate --prompt` sends the **whole numbered note** to standard output. Review it before pasting into a chat.

```sh
python -m curious investigate --notes note.md --proposal reply.json --json
python -m tools.build_home notebook.html
```

The second command builds the offline notebook from the checkout. Use a new filename. Links to other demos require a connection. Example links include only one of three fixed sample names and an optional language flag. Your own text never goes in a link.

## 单段笔记

[打开预约提醒示例](https://263311487-ux.github.io/curious-loop/?sample=reminders&lang=zh)。三条中英文模拟笔记分别交给六次独立的 Codex 对话，每次只给一条带行号的原句。点「核对示例回复」可以查看保存的预测、推翻条件和对照方案。中英文回复各自生成，提出的实验都没有实际执行。

切换「情景 A」和「情景 B」。[数字和后续追问](../sample-checks.js)均为演示编写。页面用表格最后一行的右列减左列，展示差值。这里只做描述性比较，未检验因果关系，也未计算预约预测要求的置信区间。

| 示例 | 两种情景的共同条件 | 情景 A | 情景 B |
| --- | --- | --- | --- |
| 帮助入口 | 每组 100 人，工单从 20 减到 14，打开帮助页的从 60 人减到 45 人 | 24 小时后未解决且未提工单的从 8 人增到 15 人 | 同一指标从 8 人减到 5 人 |
| 预约提醒 | 每组 100 份原始预约，无改期或补位，爽约从 12 人降到 8 人 | 提前取消从 8 人增到 12 人，到场仍是 80 人 | 提前取消减到 4 人，到场增至 88 人 |
| 首帧预览 | 每组 100 人，首帧从第 4 秒提前至第 1 秒，都在第 9 秒开放保存 | 过早点击的从 20 人增到 35 人 | 过早点击的从 20 人减到 14 人 |

只有回复的六个字段与当前示例完全吻合，才会显示模拟数据。编辑后需要重新核对，自己的笔记不会触发模拟。反馈链接只指定表单模板，自己提交的内容会在 GitHub 公开，请只用虚构示例。

点「粘贴我的笔记」后，最多输入 24 KiB、500 行。点「找出疑点」，页面按转折、因果、绝对说法、待核实事项、问句、数值变化的顺序筛选，只保留重复引文第一次出现的位置。规则可能漏掉问题，也无法识别隐私。可以手动选中同一行里的 4 至 400 个可打印字符，点「用选中内容」。

提示词只带当前选段和原行号。确认可分享后再复制到信任的 AI 对话。网页不调用模型，不持久保存笔记。回复上限 16 KiB，需包含六个指定字段，也可以返回 `{}` 停止。网页只核对格式、行号和引文，无法验证预测。剪贴板和外部 AI 的隐私设置由相应服务决定。命令行的 `investigate --prompt` 会输出整份编号笔记，分享前请重新检查。

## Browser lab

[Open the lab](https://263311487-ux.github.io/curious-loop/lab.html) or run `python -m curious lab --html experiment.html` in a checkout to write a standalone HTML file. Use a fresh filename. Open it in a recent browser with JavaScript enabled. No local server or Python process needs to stay running. The HTML file attached to the release contains the same synthetic inputs and bundled scripts.

**Replay** checks two saved predictions against eight synthetic tickets. **Predict myself** turns a line you select into the source for a comparison. **Ask an AI** prepares a prompt for a chat of your choice. The page itself makes no model calls. Review what would be shared, copy it to a fresh chat, then paste the JSON response back. A single JSON code fence is accepted. The CLI expects plain JSON.

For a custom run, select **Use my data**. A simple input might say “The team expects reminders to shorten the wait. Could reminders also cause more support requests?” Use two or more observations per group, in a table like this one.

```csv
group,wait_days,requests
reminder,2,1
reminder,4,2
none,5,0
none,3,0
```

- A prediction cites a line from the notes and selects one metric, two groups and a direction. The browser checks the quote and computes exact means from decimal input. A tie fails either strict prediction.
- Copy the refreshed prompt to continue after a surprise. Changing the wording or swapping the two groups cannot make the same comparison new. The lab stops at three checks, when no group and metric combinations remain, or when the model returns `{}`. Editing the inputs starts over.
- The prompt contains **all notes**, metric names, group names, total row count, and earlier questions, tests and verdicts. The lab omits raw measurement cells, per-group counts and computed means. Text or names you supply may reveal sensitive information or the answer. Review each prompt before copying. Anything you paste into a model follows that service’s policies.
- No upload, telemetry, local storage or background job is used by the page. Inputs and results stay in page memory. Clipboard history, browser extensions and files you download are outside the page’s control. The optional results JSON contains quoted excerpts, predictions, group counts and means. It omits the raw CSV. Each `checks[i].proposal` can be saved as plain JSON and replayed with the same notes and table in the CLI.
- Use a new matched sample for independent verification. Trying multiple questions on one table is exploratory. A match does not demonstrate cause, significance or model quality.

## Start without a model server

```sh
python -m curious investigate --notes examples/pilot.md --table examples/pilot.csv --prompt
```

Give only the printed prompt to an agent. It contains numbered notes, group and column names, a total row count, and up to six earlier question summaries from the same notebook and input basenames. It also includes up to eight nonzero preference scores for tags or metrics already present in this input. It omits numeric cells, computed means and per-group counts. The notes, names and previous answers can still give away outcomes. Use new evaluation data and a separate model context for a blind test.

Save one JSON reply in a new file, then use it in place of the supplied example below. A model can opt out by returning `{}`. The command does not execute suggested code, read paths from the reply or accept a model's proposed verdict.

```sh
python -m curious investigate --notes examples/pilot.md --table examples/pilot.csv --proposal examples/pilot.proposal.json --memory .curious/pilot
python -m curious history --memory .curious/pilot --html .curious/pilot/report.html
```

To replay a sequence, add a second or third `--proposal FILE` in order. Reusing a notebook suppresses repeated comparisons. Replaying an earlier question before a fresh one attaches the new lead to the first. Use a new filename for each HTML export.

## Use a local model

This is optional. With a trusted Ollama server running and a compatible model already installed, substitute its exact local name for MODEL.

```sh
python -m curious investigate --notes examples/pilot.md --table examples/pilot.csv --ollama MODEL --rounds 2 --memory .curious/pilot-local
```

The CLI contacts only 127.0.0.1 on port 11434. It checks /api/show for remote models before using /api/generate. It never installs a model or tries a fallback provider. You must trust the local service and its logging and forwarding settings. Set OLLAMA_NO_CLOUD=1 on the server for an independent restriction. The model must support JSON output and disabled thinking. Allow at most 1–3 generation requests, 1,024 generated tokens each and a 90-second socket timeout per operation. This is a request bound, not a total wall-clock limit. An empty or duplicate model reply stops the loop. Invalid output aborts the batch before writing its leads.

With no table, the model can ask a broader question. The CLI verifies an exact quotation and leaves the question open. [Example proposal](../examples/garden.proposal.json)

Try `python -m curious investigate --notes examples/garden.md --ollama MODEL --rounds 2`. The second prompt includes the first prediction and what would disprove it. It asks for the cheapest observation that could distinguish that prediction from another explanation. The model can return `{}` to stop. The CLI does not run the proposed check.

Only note replies generated in the current run contribute these two fields. Saved notebook summaries and numeric prompts keep their existing fields.

```sh
python -m curious investigate --notes examples/garden.md --proposal examples/garden.proposal.json
```

## What the check establishes

- Supply up to 500 lines and 24 KiB of UTF-8 notes. A proposal cites one exact substring of 4–400 printable characters on one 1-based line. Matching a quote does not establish that the question makes sense.
- The optional numeric table is a UTF-8 CSV up to 1 MiB with a group column and 1–16 numeric columns. Supply 2–64 groups with at least two complete rows each, at most 10,000 rows total. Decimal values are bounded to 30 digits, exponent magnitude 18 and at most 18 decimal places.
- Each test predicts that the left group's arithmetic mean is strictly greater (gt) or strictly less (lt) than the right group's. The code compares exact fractions. A tie contradicts a strict prediction. A matching mean is descriptive evidence for this sample. No confidence, effect mechanism or significance is inferred.
- With memory, the same metric and pair of groups in one input scope count as one comparison. Rewording or reversing it cannot produce a second result on the same table. A changed table can be retested with the same direction. The entire table text is fingerprinted, so even changes to unrelated rows or formatting can trigger a recheck. Use different notebooks for unrelated same-named inputs.
- Follow-up questions after seeing a verdict are exploratory. Testing another metric on the same eight observations is not an independent replication. The saved [first](../examples/pilot.proposal.json) and [second](../examples/pilot.followup.json) questions came from a separate agent that saw the notes and schema. It was told the first prediction failed before the second round. The public demo replays those questions with synthetic data, without live model calls.
