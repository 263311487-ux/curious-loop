# When did the guide and the package disagree?

[Compare the adjacent commits](https://263311487-ux.github.io/curious-loop/scripts.html?mode=trace) · [Check your own files](scripts.md) · [中文复验](#中文复验)

In a [pinned clean-css guide at line 960](https://github.com/clean-css/clean-css/blob/1f0692ee48a68404e9c7f2764d95b863a891f17b/README.md#L940-L962), contributors are told to run `npm run check`. The [root package.json](https://github.com/clean-css/clean-css/blob/1f0692ee48a68404e9c7f2764d95b863a891f17b/package.json#L26-L31) declares `browserify`, `bench`, `lint` and `test`. What could explain the missing name?

## Ask before looking up the history

Two fresh Codex chats, one per language, got the page's question prompt and just this record. They received neither the project name nor the history.

```json
{"line":960,"npmRunName":"check","declaredCount":4,"exactMatch":false}
```

The English reply asked **“Which package and version is the `npm run check` example on line 960 intended for?”** It suggested looking for working directory and version requirements in the guide, then checking the corresponding manifest. The guide says to clone clean-css and enter its root. We followed the version question into the public history and checked a parent commit and its child. The browser itself never fetches these files.

## Same version, different answer

| clean-css snapshot | Manifest version | README instruction | What the root manifest declares |
| --- | --- | --- | --- |
| Before | 5.2.4 | [Line 942](https://github.com/clean-css/clean-css/blob/68b1de69d59eab1023a7f3925bc5590efda9cebb/README.md#L940-L944) · `npm run check` | [`check` runs JSHint on `.`](https://github.com/clean-css/clean-css/blob/68b1de69d59eab1023a7f3925bc5590efda9cebb/package.json#L26-L32) |
| Change | 5.2.4 | [Line 942](https://github.com/clean-css/clean-css/blob/a248a15c5e7e73713ebcc5858978d8ef7d1990d7/README.md#L940-L944) · `npm run check` | [`check` is absent. `lint` targets `./lib/` with ESLint](https://github.com/clean-css/clean-css/blob/a248a15c5e7e73713ebcc5858978d8ef7d1990d7/package.json#L26-L31) |
| Later | 5.3.3 | [Line 960](https://github.com/clean-css/clean-css/blob/1f0692ee48a68404e9c7f2764d95b863a891f17b/README.md#L958-L962) · `npm run check` | [`lint` remains and `check` is absent](https://github.com/clean-css/clean-css/blob/1f0692ee48a68404e9c7f2764d95b863a891f17b/package.json#L26-L31) |

The first two READMEs are byte-for-byte identical. [The March 29, 2022 change](https://github.com/clean-css/clean-css/commit/a248a15c5e7e73713ebcc5858978d8ef7d1990d7) modified the available scripts without changing the manifest version. A version string alone cannot distinguish these two commits.

In the adjacent pair, `check` ran `jshint .` and the new `lint` runs `eslint ./lib/ --ext .js`. The comparison shows these two definitions from the manifests. It omits other changes such as the removal of `prepublish`. The later 5.3.3 snapshot led us to this question and is separate from the adjacent pair.

**Try a control.** In the later example, change only `check` to `lint`. The name mismatch disappears. The tools and target paths differ. Which files and rules should contributors check? Names alone cannot answer that. The comparison makes no claim about current upstream behavior, published npm packages or whether the scripts succeed.

## Trace a local repository

From the Curious Loop checkout, run the first command to replay the two adjacent clean-css records above. It uses saved names, line numbers, version labels and a README digest. The second command checks your own local Git repository. Replace the path with a trusted repository root or bare directory.

```sh
python -m curious trace --demo
python -m curious trace ../my-project --depth 20 --json
```

For a local clean-css checkout containing both commits, reproduce the transition directly with Git 2.45+ and Python 3.10+.

```sh
python -m curious trace ../clean-css --script check --rev a248a15c5e7e73713ebcc5858978d8ef7d1990d7 --depth 1
```

```text
When did the current mismatch for npm run check begin?
TRACED · The example was present on both sides. The manifest dropped its name.
  Parent 68b1de69d59e  README.md:942  declared  version 5.2.4
  Child  a248a15c5e7e  README.md:942  absent  version 5.2.4
  README bytes unchanged
  Added names (clues only)  lint
Next · Do any added scripts cover the same files and rules as the removed one?
First-parent comparisons: 1. No project scripts ran.
```

### How to read the evidence

Start at `HEAD` or supply a full commit ID. The tool picks the first [supported example](scripts.md#what-counts) whose name is missing, or checks the exact name you select with `--script`. It follows the name across line moves for up to 50 first-parent comparisons by default. Choose 1–200 with `--depth`. A merge counts as one step against its first parent. A fix followed by a recurrence starts a new interval.

| JSON status | What the agent can conclude |
| --- | --- |
| `traced` | The adjacent commits bound the current mismatch. A definition disappeared, an example became recognizable, or both. Adding a shell label alone can make an existing command recognizable. |
| `quiet` | No matching discrepancy at the starting commit. No history search follows. |
| `inconclusive` | The depth limit, end of history or a gap stopped the search. There is no verified parent and child pair. |

Only committed root `README.md` and `package.json` are compared, each a regular UTF-8 file up to 1 MiB. Uncommitted changes, including staged changes, are ignored. Invalid starting inputs exit with code 2. Missing or invalid earlier files stop the search. An exhausted shallow history is treated as a gap. There is no checkout, network fetch, model call or script execution.

Use `--json` for full commit IDs, the first recognized line for each snapshot, declaration states and short version labels when available. A traced report shows up to eight added names matching the supported syntax and their total count. Review these details before sharing. No script bodies, commit messages or README passages are included.

## Reproduce with Python 3.10+

Run from a Curious Loop checkout. The [verifier](../tools/verify_scripts.py) reads six files from GitHub into memory, checks their SHA-256 digests, compares the full inputs to the abbreviated browser examples and tests the one-word control. It does not install npm packages or execute project commands.

```sh
python -m tools.verify_scripts
```

For a local copy, place each original README.md and package.json in a subdirectory named by its full commit ID, retaining the original bytes. Use `python -m tools.verify_scripts --directory ROOT`. To check a single selected pair with the CLI, run `python -m curious run --notes README.md --manifest package.json` from a checkout with the appropriate paths.

## 中文复验

[直接对照两个相邻提交](https://263311487-ux.github.io/curious-loop/scripts.html?mode=trace&lang=zh) · [粘贴自己的片段](https://263311487-ux.github.io/curious-loop/scripts.html?mode=paste&lang=zh)

在[后续版本](https://263311487-ux.github.io/curious-loop/scripts.html?lang=zh)中，指南第 960 行要求执行 `npm run check`，清单里却没有 `check`。中文 AI 对话只拿到了上面四项信息和网页生成的指令，追问“指南第 960 行的 `npm run check` 针对哪个包、哪个版本？”，并建议核对执行目录和清单。

指南先让读者克隆 clean-css，进入仓库根目录。我们继续回查历史，发现 2022 年 3 月 29 日的一次提交前后，两份 README 逐字节相同，清单里的版本号同为 5.2.4。第 942 行的命令在父提交中有定义，到了子提交却找不到了。**只报版本号，无法分清这两个状态。**

点「后续版本」再点「换成 lint 试试」。名称能对上，原来的 JSHint 和后来的 ESLint 采用的工具与目标路径却不同，实际覆盖范围仍需核实。以上结论只适用于列出的固定提交。

### 追查本地仓库

在 Curious Loop 源码目录运行第一条命令，离线回放上面两个相邻提交的摘录。第二条命令需要 Git 2.45 或更高版本，请把路径换成自己的本地仓库根目录。若本机已保存上述 clean-css 提交，可以运行[上面的第三条命令](#trace-a-local-repository)直接核对。

```sh
python -m curious trace --demo
python -m curious trace ../my-project --depth 20 --json
```

默认从 `HEAD` 找到第一条缺少定义的[可识别示例](scripts.md#中文上手)，也可以用 `--rev` 指定完整提交编号、用 `--script` 指定区分大小写的脚本名。工具沿第一父提交回查，跟踪同一个名称，忽略行号移动。默认最多比较 50 次，可设为 1 到 200 次。修复后再度出现的差异，从最近一次出现时算起。

- `traced` 表示找到了相邻提交。可能是定义被移除、示例首次被识别，或者两者同时发生。仅给代码块标上 Shell 语言也可能让原有示例被识别。
- `quiet` 表示起点没有对应差异，工具就此停止。
- `inconclusive` 表示达到次数上限、走到历史尽头或遇到证据缺口，无法确定差异从哪次提交开始。浅克隆的历史边界按缺口处理。

只比较已提交的根目录 `README.md` 与 `package.json`，两者都须为普通 UTF-8 文件，每份最多 1 MiB。起点不合要求时返回退出码 2。暂存区和工作区的改动不参与比较。工具不切换版本、不联网补齐历史、不调用模型、不执行项目脚本。结果可能含提交编号、版本号、行号和脚本名，分享前请先检查。

在 Curious Loop 仓库里运行 `python -m tools.verify_scripts`，可从 GitHub 读取六份文件，复验原文、脚本名称和单词替换对照。它不执行上游命令。网页使用命令与名称摘录，可[离线核对自己的两个文件](scripts.md#中文上手)。
