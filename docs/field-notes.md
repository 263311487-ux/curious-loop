# When did the guide and the package disagree?

[Inspect the three revisions](https://263311487-ux.github.io/curious-loop/scripts.html) · [Check your own files](scripts.md) · [中文复验](#中文复验)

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

**Try a control.** In the later example, change only `check` to `lint`. The name mismatch disappears. The tools and target paths differ. Which files and rules should contributors check? Names alone cannot answer that. The comparison makes no claim about current upstream behavior, published npm packages or whether the scripts succeed.

## Reproduce with Python 3.10+

Run from a Curious Loop checkout. The [verifier](../tools/verify_scripts.py) reads six files from GitHub into memory, checks their SHA-256 digests, compares the full inputs to the abbreviated browser examples and tests the one-word control. It does not install npm packages or execute project commands.

```sh
python -m tools.verify_scripts
```

For a local copy, place each original README.md and package.json in a subdirectory named by its full commit ID, retaining the original bytes. Use `python -m tools.verify_scripts --directory ROOT`. To check a single selected pair with the CLI, run `python -m curious run --notes README.md --manifest package.json` from a checkout with the appropriate paths.

## 中文复验

在[后续版本](https://263311487-ux.github.io/curious-loop/scripts.html?lang=zh)中，指南第 960 行要求执行 `npm run check`，清单里却没有 `check`。中文 AI 对话只拿到了上面四项信息和网页生成的指令，追问“指南第 960 行的 `npm run check` 针对哪个包、哪个版本？”，并建议核对执行目录和清单。

指南先让读者克隆 clean-css，进入仓库根目录。我们继续回查历史，发现 2022 年 3 月 29 日的一次提交前后，两份 README 逐字节相同，清单里的版本号同为 5.2.4。第 942 行的命令在父提交中有定义，到了子提交却找不到了。**只报版本号，无法分清这两个状态。**

点「后续版本」再点「换成 lint 试试」。名称能对上，原来的 JSHint 和后来的 ESLint 采用的工具与目标路径却不同，实际覆盖范围仍需核实。以上结论只适用于列出的固定提交。

在 Curious Loop 仓库里运行 `python -m tools.verify_scripts`，可从 GitHub 读取六份文件，复验原文、脚本名称和单词替换对照。它不执行上游命令。网页使用命令与名称摘录，可[离线核对自己的两个文件](scripts.md#中文上手)。
