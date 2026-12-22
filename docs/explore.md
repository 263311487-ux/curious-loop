# One folder, one discovery at a time

[Try the replay](https://263311487-ux.github.io/curious-loop/explore.html) · [Download one HTML file](https://263311487-ux.github.io/curious-loop/downloads.html#explore) · [中文上手](#中文上手)

**What happens if you change one word after the first finding?** Choose **Change check to lint**. The next pass revisits the README before moving on to the evaluation results. Restart and leave the files alone to see when the tool goes quiet.

The page replays decisions computed by the local planner using two independent public examples. It has no access to your folder. From a Curious Loop checkout with Python 3.10+, run the four-pass replay offline.

```sh
python -m curious explore --demo
```

| When you edit the sample README | Pass 1 | Pass 2 | Pass 3 | Pass 4 |
| --- | --- | --- | --- | --- |
| After pass 1 (`early`) | Missing script | Recheck | Paired results | Quiet |
| After pass 2 (`later`, CLI demo) | Missing script | Paired results | Recheck | Quiet |
| Leave it alone (`same`) | Missing script | Paired results | Quiet | — |

- [clean-css 5.3.3](field-notes.md) has `npm run check` on README line 960. The manifest lists `browserify`, `bench`, `lint` and `test`. The replay uses excerpts. Changing the example to `lint` in a copy clears the name mismatch. Whether the tools check the same files and rules remains open.
- [Two published SWE-bench Verified runs](paired.md#sources-and-limits) solved 345 and 359 of the same 500 tasks. The net gain of 14 includes 34 gains and 20 losses. Each task had one attempt per run. The counts alone cannot explain why an outcome changed.

## Check your folder

Replace `../project` with a directory you trust. Use `--list` to preview eligible filenames without opening project files. The next command reads the current files once, runs local checks and saves no notebook.

```sh
python -m curious explore ../project --list
python -m curious explore ../project --explain
```

Each pass reports at most one finding. Changed evidence takes priority, followed by applicable review requests, then fresh leads in the order below. Use `--explain` to see the scope, unsupported CSV headers and quiet passes. Use `--json` for one object per pass. A quiet pass prints nothing by default and means the supported checks found nothing new.

| Input | What can trigger a finding |
| --- | --- |
| `README.md` and `package.json` | A [recognized npm script name](scripts.md#what-counts) has no exact match |
| `task,group,before,after` | A [paired task](paired.md#try-your-own-runs) went from 1 to 0 |
| `variant,group,successes,trials` | The overall winner loses in every shared group, with at least two shared groups |
| Markdown notes | A specific shared clue across notes, then open items such as `- [ ]` or `TODO` |

Only visible top-level regular files qualify. Use UTF-8 and distinct names ignoring case. The directory may have up to 4,096 entries. Each file is limited to 1 MiB, with up to 12 `.md` files totaling 1 MiB, eight `.csv` files and one `package.json`. The scan skips linked files and subdirectories. Choose a directory path free of symlinks and junctions. No project commands or models run.

The planner considers the first 32 open items per note. A missing input cannot establish that an earlier discrepancy disappeared. An invalid file with a recognized schema can stop a pass. Check the exit status before interpreting silence. The notebook uses a digest of the resolved folder path, so a moved project starts a separate history.

## Remember a finding and ask for a follow-up

Use a separate private notebook. The first pass runs immediately. Later passes rescan the folder and skip unchanged findings. Multiple passes require `--memory`. Choose 1–60 passes and 5–3,600 seconds between them. The defaults are one pass and 60 seconds.

```sh
python -m curious explore ../project --memory ../private-book --checks 3 --interval 10 --explain
python -m curious history --memory ../private-book
```

Replace `ID` with a saved finding ID and supply your own observation. Each finding accepts one review. A follow-up can surface while the finding remains current. A dismissed review suppresses its follow-up. Use a new filename for the offline journal. Keep both the notebook and journal private because they can include excerpts and your review.

```sh
python -m curious record ID --memory ../private-book --result "Checked the guide" --evidence "The setup section uses the root package" --follow-up "Which files should the check cover?"
python -m curious explore ../project --memory ../private-book --explain
python -m curious history --memory ../private-book --html ../private-book/journal.html
```

## When did the script disappear?

Use Git 2.45+ and a local repository root. Add `--trace` on the first pass if you want a separate check of committed history.

```sh
python -m curious explore ../project --trace --explain
python -m curious trace ../project --script check --depth 20
```

The first command checks working files. Only a newly reported missing script triggers up to 20 first-parent comparisons starting at committed `HEAD`. The history check ignores staged and unstaged edits. With `--memory`, the notebook saves the finding only. The trace appears separately in the output. An unchanged finding already in memory skips the trace. Use the second command with your script name to [inspect history directly](field-notes.md#trace-a-local-repository).

## 中文上手

[打开中文回放](https://263311487-ux.github.io/curious-loop/explore.html?lang=zh) · [下载单文件离线版](https://263311487-ux.github.io/curious-loop/downloads.html#explore)

第一轮后点「把 check 改成 lint 再查」，看看工具会先复查哪条证据。网页回放的是本地程序根据两组独立公开资料算出的结果，不读取你的目录。在 Curious Loop 源码目录用 Python 3.10 或更高版本运行 `python -m curious explore --demo`，可离线重放第二种顺序。

| 何时改示例副本 | 第一轮 | 第二轮 | 第三轮 | 第四轮 |
| --- | --- | --- | --- | --- |
| 第一轮后改（`early`） | 脚本名缺失 | 复查 | 逐题对比 | 无新发现 |
| 第二轮后改（`later`，命令行演示） | 脚本名缺失 | 逐题对比 | 复查 | 无新发现 |
| 保持原样（`same`） | 脚本名缺失 | 逐题对比 | 无新发现 | — |

- [clean-css 5.3.3 的摘录](field-notes.md#中文复验)里，README 第 960 行写着 `npm run check`，清单只声明了 `browserify`、`bench`、`lint` 和 `test`。把副本中的 `check` 改为 `lint`，名称差异消失。两者检查的文件和规则是否相同，仍需验证。
- [两次 SWE-bench Verified 公开评测](paired.md#中文上手)在相同的 500 题中分别解出 345 和 359 题。净增 14 题，其中新增 34 题、丢了 20 题。每题每轮只尝试一次，无法据此推断变化原因。

### 检查自己的目录

把 `../project` 换成选定的目录。第一条只列出符合条件的文件名，不打开项目文件。第二条读取当前文件，说明检查范围、跳过的 CSV 表头和选择依据。默认只查一次，不保存记忆、不运行项目脚本、不调用模型。

```sh
python -m curious explore ../project --list
python -m curious explore ../project --explain
```

每轮最多报告一条。先复查有变化的证据，再处理仍适用的人工追问，然后依次检查以下线索。没有新发现时默认不输出。加 `--json` 可让每轮输出一行 JSON。

1. `README.md` 中[可识别的 npm 脚本名](scripts.md#中文上手)在 `package.json` 里找不到。
2. 表头为 `task,group,before,after` 的逐题结果中，有任务从 1 变为 0。
3. 表头为 `variant,group,successes,trials` 的汇总表中，总体领先者在每个共同分组都落后，且至少有两个共同分组。
4. 两份笔记有具体的共同线索，或笔记里有 `- [ ]`、`待核实` 等未解决事项。

只读顶层可见的普通 UTF-8 文件，跳过链接和子目录。目录路径不能经过符号链接或联接点。顶层最多 4,096 个条目，文件名忽略大小写后须各不相同。每份最多 1 MiB，`.md` 最多 12 份且合计不超过 1 MiB，另可有 8 份 `.csv` 和一份 `package.json`。

每份笔记最多考虑前 32 个未解决事项。缺少输入文件时，工具不会认定之前的差异已经消失。如果识别出表头但遇到无效数据，本轮可能报错停止。先确认命令执行成功，再判断是否没有新发现。记忆用目录完整路径的摘要区分项目，移动目录会开始另一段记录。

### 记住发现，留下追问

另选一个私有目录保存记忆。第一轮立即开始，之后每隔 10 秒重新扫描一次，共三轮。多轮检查需要 `--memory`。可查 1 到 60 轮，间隔 5 到 3,600 秒，默认间隔 60 秒。

```sh
python -m curious explore ../project --memory ../private-book --checks 3 --interval 10 --explain
python -m curious history --memory ../private-book
```

把 `ID` 换成已保存的发现编号，填写自己的实际复核结果与依据。每条发现只能复核一次。证据仍适用时，后续探索可以接着问。标为 `--outcome dismissed` 会取消这次追问。导出日志时请用新文件名。记忆和日志可能含原文与复核内容，请妥善保管。

```sh
python -m curious record ID --memory ../private-book --result "已查阅指南" --evidence "安装说明使用根目录的包" --follow-up "这条命令应该检查哪些文件？"
python -m curious explore ../project --memory ../private-book --explain
python -m curious history --memory ../private-book --html ../private-book/journal.html
```

### 追查脚本名从何时开始缺失

使用 Git 2.45 或更高版本，指定本地仓库根目录。想在首次发现时追查历史，就在第一轮加上 `--trace`。

```sh
python -m curious explore ../project --trace --explain
python -m curious trace ../project --script check --depth 20
```

第一条先检查工作区。只有本轮报告了脚本名缺失，才从已提交的 `HEAD` 沿第一父提交最多比较 20 次。暂存区和工作区的改动不参与历史比较。使用 `--memory` 时，记忆只保存发现，追查结果单独输出。已记住的同一条差异不会重复触发追查。需要再查时，换成实际脚本名，用第二条命令[直接核对历史](field-notes.md#追查本地仓库)。
