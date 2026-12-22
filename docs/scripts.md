# Does the README name a script this package defines?

[Open the check](https://263311487-ux.github.io/curious-loop/scripts.html) · [Download the offline page](https://263311487-ux.github.io/curious-loop/downloads.html#scripts) · [中文上手](#中文上手)

Want to follow a missing name into local history? Run `curious-loop trace REPO --script NAME` with the installed CLI and Git 2.45+. [Read the trace](field-notes.md#trace-a-local-repository).

1. Try the clean-css example. In this fixed snapshot, [README line 960](https://github.com/clean-css/clean-css/blob/1f0692ee48a68404e9c7f2764d95b863a891f17b/README.md#L960) says `npm run check`. The [four declared names](https://github.com/clean-css/clean-css/blob/1f0692ee48a68404e9c7f2764d95b863a891f17b/package.json#L26-L31) are `browserify`, `bench`, `lint` and `test`.
2. Choose **Try lint instead**. Changing only `check` to `lint` in the example clears the mismatch. The guide mentions JSHint, while `lint` invokes ESLint on `./lib/`. Which files and rules did the author intend to check? [Reproduce with Python](field-notes.md).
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

1. 看 clean-css 的固定版本。[指南第 960 行](https://github.com/clean-css/clean-css/blob/1f0692ee48a68404e9c7f2764d95b863a891f17b/README.md#L960)写着 `npm run check`，[脚本清单](https://github.com/clean-css/clean-css/blob/1f0692ee48a68404e9c7f2764d95b863a891f17b/package.json#L26-L31)只声明了 `browserify`、`bench`、`lint` 和 `test`。
2. 点「换成 lint 试试」，只把示例里的 `check` 换成 `lint`，名称就能对上了。指南提到 JSHint，`lint` 却用 ESLint 检查 `./lib/`。作者想检查哪些文件、使用哪些规则？[用 Python 复验](field-notes.md)。
3. 点「用我的文件」，选择 Markdown 说明文档和对应的 package.json。两份文件均需使用 UTF-8 编码，每份最多 1 MiB。浏览器在本机核对名称，不运行项目命令，不上传文件，不调用模型。文件修改后，点「清空选择」，再重新选取两份文件。
4. 如有缺失，先预览追问，再决定是否复制给信任的 AI。提示词包含缺失的脚本名、原行号、声明数量和核对信息，省略路径、脚本内容和文件全文。脚本名也可能涉及隐私。

依次点「变更前」和「变更时」，两次提交的 README 完全相同，清单版本号都写着 5.2.4，只有前者声明了 `check`。点「后续版本」回到 5.3.3。网页使用这三个固定提交的命令和名称摘录。[复验六份原始文件](field-notes.md#中文复验)

页面识别行内代码和标明 Shell 类型的代码块里直接写出的 `npm run 名称`，区分大小写。每个缺失名称只报首次出现的行号。超过 128 个不同的缺失名称时，请缩小选段。

检查会跳过动态名称、指定工作区或目录前缀的命令、可选执行项，以及同一代码块中识别到切换目录之后的内容。`--` 后面的参数交给脚本处理。名称吻合无法证明命令能执行、功能相同或上游项目现状如何。

在仓库中运行 `python -m tools.build_scripts comparison.html` 可生成离线单文件，请使用尚不存在的输出文件名。
