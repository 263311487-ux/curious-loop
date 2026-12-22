# Does the README name a script this package defines?

[Open the check](https://263311487-ux.github.io/curious-loop/scripts.html) · [Download the offline page](https://263311487-ux.github.io/curious-loop/downloads.html#scripts) · [中文上手](#中文上手)

Want to follow a missing name into local history? Run `curious-loop trace REPO --script NAME` with the installed CLI and Git 2.45+. [Read the trace](field-notes.md#trace-a-local-repository).

### Paste and recheck

[Open the empty editor](https://263311487-ux.github.io/curious-loop/scripts.html?mode=paste). Choose **Fill example**, then **Check names**. Replace `check` with `lint` in the first box and repeat. The sample is editable and independent of the clean-css records.

For your own check, paste Markdown source with backticks or a labeled shell block. Paste a JSON object containing the complete `scripts` field, such as `{"scripts":{"lint":"eslint ."}}`. A fragment with only the inner keys is ambiguous. The editor requires the outer object. To check a package that omits the field entirely, [choose the full files](https://263311487-ux.github.io/curious-loop/scripts.html?mode=files).

Each input is limited to 1 MiB of UTF-8. Line numbers count from the start of the excerpt. Editing either field removes the prior result and AI prompt. Switching input modes clears both fields. The comparison only covers the supplied material.

### Follow a saved question

1. Try the clean-css example. In this fixed snapshot, [README line 960](https://github.com/clean-css/clean-css/blob/1f0692ee48a68404e9c7f2764d95b863a891f17b/README.md#L960) says `npm run check`. The [four declared names](https://github.com/clean-css/clean-css/blob/1f0692ee48a68404e9c7f2764d95b863a891f17b/package.json#L26-L31) are `browserify`, `bench`, `lint` and `test`.
2. Choose [Compare two commits](https://263311487-ux.github.io/curious-loop/scripts.html?mode=trace) to see the definitions on either side of the change. Choose **Try lint instead**. Changing only `check` to `lint` in a copy of the later example clears the mismatch. The guide mentions JSHint, while `lint` invokes ESLint on `./lib/`. Which files and rules did the author intend to check? [Reproduce with Python](field-notes.md).
3. Choose **Use my files** and select a Markdown README and its corresponding package.json. Use UTF-8 files up to 1 MiB each. The browser compares names locally. It runs no project commands, uploads no files and makes no model calls. For a fresh check after edits, clear the selection and choose both files again.
4. If a name is missing, preview the question before copying it to a trusted AI chat. It includes the missing script name, line number, declared script count and comparison details. File paths, script bodies and full files stay out of the prompt. Even a script name can be private.

Choose **Before**, then **Change**. The entire README is identical across those commits, both manifests say 5.2.4 and only the first defines `check`. **Later** returns to the 5.3.3 snapshot. The page uses abbreviated names and commands from those fixed revisions. [Verify all six original files](field-notes.md#reproduce-with-python-310).

### What counts

The checker looks for literal `npm run NAME` examples in inline code and labeled shell blocks. Matching is case-sensitive. It cites the first occurrence per missing name, up to 128 distinct missing names. Use a smaller excerpt if you exceed that limit.

It skips dynamic names, workspace or prefix selectors, optional runs and the rest of a shell block after a recognized directory change. Arguments after `--` belong to the script. A name match cannot establish whether a command works, what it does or what the upstream project supports today.

To build a standalone copy from the checkout, run `python -m tools.build_scripts comparison.html` with a new output filename.

## 中文上手

[打开中文检查页](https://263311487-ux.github.io/curious-loop/scripts.html?lang=zh) · [下载离线版](https://263311487-ux.github.io/curious-loop/downloads.html#scripts)

想知道差异从哪次提交开始？安装命令行工具后，用 Git 2.45 或更高版本运行 `curious-loop trace REPO --script NAME`。[追查本地仓库](field-notes.md#追查本地仓库)

### 粘贴片段并复查

[打开空白编辑区](https://263311487-ux.github.io/curious-loop/scripts.html?mode=paste&lang=zh)。点「填入示例」，再点「核对脚本名」。把第一个框里的 `check` 改成 `lint` 再核对一次。这是可编辑的练习，独立于 clean-css 的历史记录。

粘贴自己的 Markdown 源文时，请保留行内反引号或标明 Shell 类型的代码块。第二个框需要包含完整 `scripts` 字段的 JSON 对象，例如 `{"scripts":{"lint":"eslint ."}}`。请保留外层大括号，避免只粘贴内部键值时误判为缺少所有脚本。若原清单没有 `scripts` 字段，可以[选择完整文件](https://263311487-ux.github.io/curious-loop/scripts.html?mode=files&lang=zh)。

每份按 UTF-8 编码最多 1 MiB。行号从片段第一行起算。修改任一框会清除旧结果和提示词，切换输入方式会清空两个框。结论只适用于给出的内容。

### 回放 AI 追问

1. 看 clean-css 的固定版本。[指南第 960 行](https://github.com/clean-css/clean-css/blob/1f0692ee48a68404e9c7f2764d95b863a891f17b/README.md#L960)写着 `npm run check`，[脚本清单](https://github.com/clean-css/clean-css/blob/1f0692ee48a68404e9c7f2764d95b863a891f17b/package.json#L26-L31)只声明了 `browserify`、`bench`、`lint` 和 `test`。
2. 点[「对照相邻提交」](https://263311487-ux.github.io/curious-loop/scripts.html?mode=trace&lang=zh)查看前后定义。再点「换成 lint 试试」，只把后续版本副本里的 `check` 换成 `lint`，名称就能对上了。指南提到 JSHint，`lint` 却用 ESLint 检查 `./lib/`。作者想检查哪些文件、使用哪些规则？[用 Python 复验](field-notes.md)。
3. 点「用我的文件」，选择 Markdown 说明文档和对应的 package.json。两份文件均需使用 UTF-8 编码，每份最多 1 MiB。浏览器在本机核对名称，不运行项目命令，不上传文件，不调用模型。文件修改后，点「清空选择」，再重新选取两份文件。
4. 如有缺失，先预览追问，再决定是否复制给信任的 AI。提示词包含缺失的脚本名、原行号、声明数量和核对信息，省略路径、脚本内容和文件全文。脚本名也可能涉及隐私。

依次点「变更前」和「变更时」，两次提交的 README 完全相同，清单版本号都写着 5.2.4，只有前者声明了 `check`。点「后续版本」回到 5.3.3。网页使用这三个固定提交的命令和名称摘录。[复验六份原始文件](field-notes.md#中文复验)

页面识别行内代码和标明 Shell 类型的代码块里直接写出的 `npm run 名称`，区分大小写。每个缺失名称只报首次出现的行号。超过 128 个不同的缺失名称时，请缩小选段。

检查会跳过动态名称、指定工作区或目录前缀的命令、可选执行项，以及同一代码块中识别到切换目录之后的内容。`--` 后面的参数交给脚本处理。名称吻合无法证明命令能执行、功能相同或上游项目现状如何。

在仓库中运行 `python -m tools.build_scripts comparison.html` 可生成离线单文件，请使用尚不存在的输出文件名。
