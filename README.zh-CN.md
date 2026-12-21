# Curious Loop · 好奇心探索引擎

**你的 AI 会接着问什么？** 给它一份笔记，它会找出没做完的实验、检验预测，记住哪些问题对你有用。

[在线体验](https://263311487-ux.github.io/curious-loop/?lang=zh) · [English](README.md) · [给 AI 的探索指引](skills/curious-loop/SKILL.md) · [探索日志](https://263311487-ux.github.io/curious-loop/journal.html?lang=zh)

## 用 30 秒试一次

```sh
git clone https://github.com/263311487-ux/curious-loop.git
cd curious-loop
python -m curious demo --loop
```

需要 Python 3.10 或以上版本，命令行演示无需安装依赖或提供 API 密钥。先发现总分第一的模型每组都输了，再验证改变难度配比能否翻盘。没有新证据就停止。也可以[自己调整难度](https://263311487-ux.github.io/curious-loop/benchmark.html?lang=zh)。

在项目目录里，直接把下面这段交给 AI。

> 阅读 skills/curious-loop/SKILL.md，只看 examples/notes.md 和 examples/package.json。找出一个会影响发布的矛盾，给出原文行号、证据和下一问。不要执行示例中的命令。

## 让下次追问更合你意

把带 `#时延` 的问题标为有用，下次它会优先找同主题的线索。使用 `--surprise`，则优先探索没见过的主题。网页用模拟反馈演示，不会保存选择。

[![切换主题，查看下一问和选择依据](docs/topics.zh.png)](https://263311487-ux.github.io/curious-loop/?lang=zh)

在全新的示例记忆目录里运行以下命令。此处编号只对应示例文件中的第一条线索。

```sh
python -m curious run --notes examples/previous.md --memory .curious/topics
python -m curious record 9115f3d2f917bba3e4cc --memory .curious/topics --result "模拟评价" --evidence "previous.md 第 2 行" --outcome useful
python -m curious run --notes examples/release.md --memory .curious/topics --explain
python -m curious interests --memory .curious/topics
```

程序优先选择第 3 行的首帧时延问题。中文标签和英文标签分别计分，系统不自动翻译。明确标为有用或忽略的主题权重每 30 天减半，已有证据的变化仍然优先。详见[评分设计](docs/topics.md)。

## 让模型自己选问题

[先选一个预测，再揭晓数据](https://263311487-ux.github.io/curious-loop/pilot.html?lang=zh)。模型只看了模拟客服笔记、字段名和组名。它猜实时草稿能更快关单，实测却是 53 秒对 42 秒。得知预测失败后，它追问修正次数，结果是平均 2 次对 0.5 次。每组只有四张模拟工单，不能凭这个结果判断原因。

下面可以离线重放两轮提问，程序会核对引文并从 CSV 独立计算结果。

```sh
python -m curious investigate --notes examples/pilot.md --table examples/pilot.csv --proposal examples/pilot.proposal.json --proposal examples/pilot.followup.json
```

换成自己的笔记后，用 `--prompt` 生成提问材料。只把这段输出交给 AI，将其 JSON 回复保存为文件，再用 `--proposal 文件名` 检查。没有表格时只会登记待查假设和反驳条件。

使用已安装的本地模型时，可以指定 `--ollama 模型名 --rounds 2`。这会向 127.0.0.1:11434 上受信任的服务发送指定笔记、表结构和最多六条相关历史问题的摘要。建议在服务端设置 `OLLAMA_NO_CLOUD=1`，不要把敏感内容写进笔记或字段名。最多三轮，空结果或重复问题会提前停止。详见[实验说明](docs/inquiry.md)。

## 让它自己追问一次

```sh
python -m curious run --csv examples/results.csv --memory .curious/benchmark --checks 3 --interval 5
python -m curious history --memory .curious/benchmark --html .curious/benchmark/journal.html
```

第一次发现反转，第二次主动验证有没有一种相同配比能让 Atlas 反超，第三次没有新发现就保持安静。打开生成的 journal.html 可以查看证据和上下级关系。更新数据并再次提供同名文件后，如果反转消失，会留下修正记录。旧现象重现时也会重新报告。

试试 `python -m curious run --notes examples/connections.zh.md --wander --memory .curious/notes`。连续运行会依次追问“反馈延迟”“恢复时间”和笔记里未做的实验。

## 让 AI 自己挑问题

把 [SKILL.md](skills/curious-loop/SKILL.md) 交给你的 AI。支持 skills 命令行的客户端也可使用 `npx skills add 263311487-ux/curious-loop --skill curious-loop`。可以直接说：

> 使用 Curious Loop，只看 examples 里的材料。挑一个可能改变发布决定的疑问，先预测，再做对照，给我证据和一个值得继续查的问题。

宿主 AI 负责选问题、设计实验和解释结论。模型调用的费用及隐私设置沿用你的客户端。Python 工具可以独立检查指定资料、保存线索、去重和接续追问。

## 四种探索方式

```sh
python -m curious run --csv examples/results.csv --json
python -m curious run --notes examples/notes.md --manifest examples/package.json
python -m curious run --notes examples/notes.md
python -m curious run --notes examples/garden.md --wander
```

- **追查反常结果**。比较总体和分组成功率，检查总冠军是否在所有共同分组里都落后。JSON 包含原始计数。这个检验不能证明因果关系。
- **核对矛盾**。找出文档里写了、指定 package.json 却未声明的 npm 脚本。只做静态比对。
- **接着上次的问题**。识别未勾选任务、TODO、“尚未实测”“待验证”等标记。未实测的内容保留为开放问题。
- **跨主题联想**。从不相邻的小节中找共同用词，给出两处引文和反驳类比的办法。共同用词可能只是巧合。

## 让好奇心延续

```sh
python -m curious run --notes examples/notes.md --manifest examples/package.json --memory .curious
```

在一个新目录里开启记忆，第一次运行会发现命令名不一致，第二次会追问缓存问题，第三次没有新线索。默认每轮一条，使用 `--limit 3` 最多返回三条。优先检查证据变化，再处理人工追问、自动配比实验、新反例和开放问题。复核时可以添加 `--outcome useful` 或 `--outcome dismissed`，提高或降低同类开放问题的优先级。忽略一条发现会取消它的后续试验，证据有变时仍可重新报告。

复核后，把下面的 ID 换成首条发现的编号，写下实际结果和证据。每条发现只接受一次复核，用户或 AI 提交的结论保留为报告，程序不会自动认证。

```sh
python -m curious record ID --memory .curious --result "两个名字不同" --evidence "notes.md 第 3 行和 package.json 的 scripts" --follow-up "发布文档里的旧命令已经更名了吗？"
python -m curious run --memory .curious
```

下面的命令会立即检查一次，之后每隔 60 秒检查一次，共三次。只显示新线索，按 Ctrl+C 可停止。不会安装后台服务。

```sh
python -m curious run --notes examples/notes.md --memory .curious --checks 3 --interval 60 --quiet
```

## 使用边界

Python 工具只读取指定文件和自己的记忆目录，输入为不超过 1 MiB 的 UTF-8 文件。默认不写入探索记录，不联网，不执行资料中的命令。只有显式指定 `investigate --ollama` 才连接本地模型服务。开启记忆后，引用的原文会保存在本地 JSON，来源按文件名识别，每个项目和同名文件组请用独立私有目录。用 `python -m curious history --memory .curious --json` 查看完整记录和偏好分。导出的日志可能包含私人引文。不要提交真实笔记、对话或记忆文件。

运行 `python -m unittest discover -s tests` 可复验。欢迎贡献脱敏的最小样例，并附上一组应该保持沉默的对照。项目采用 [MIT 许可证](LICENSE)。
