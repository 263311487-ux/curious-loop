# Curious Loop · 好奇心探索引擎

让 AI 主动追一个你可能忘了问的问题。它可以重拾没做完的实验、检查一条看似确定的结论，把反例、证据和下一步疑问带回来。

[English](README.md) · [给 AI 的探索指引](skills/curious-loop/SKILL.md) · [原始数据](examples/results.csv) · [设计说明](docs/method.md)

**总成功率 83% 对 37%，该上线 Atlas 吗？** 拆开难度后，Birch 在简单题和难题上都赢了。两个模型拿到的题目比例不同。给双方各一半简单题、一半难题，结果变成 Birch 65%，Atlas 55%。

![模拟实验中模型排名发生反转](docs/experiment.png)

## 先试一次

需要 Python 3.10 或更高版本。命令行工具无需安装依赖，也不需要 API 密钥。

```sh
git clone https://github.com/263311487-ux/curious-loop.git
cd curious-loop
python -m curious demo
```

在本机打开 [index.html](index.html)，点右上角“中文”，自己调节难度。数据为模拟样本，最小分组只有十次试验，真实决策前应使用同一套题复测。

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

在一个新目录里开启记忆，第一次运行会发现命令名不一致，第二次会追问缓存问题，第三次没有新线索。默认每轮一条，使用 `--limit 3` 最多返回三条。优先级依次为已测得的矛盾、上次留下的追问、跨主题联想和普通待查事项。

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

Python 工具只读取指定文件和自己的记忆目录，输入为不超过 1 MiB 的 UTF-8 文件。默认不写入探索记录，不联网，不执行资料中的命令。开启记忆后，引用的原文会保存在本地 JSON，每个项目请用独立私有目录。不要提交真实笔记、对话或记忆文件。

运行 `python -m unittest discover -s tests` 可复验。欢迎贡献脱敏的最小样例，并附上一组应该保持沉默的对照。项目采用 [MIT 许可证](LICENSE)。
