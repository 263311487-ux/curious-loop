# Curious Loop · 好奇心探索引擎

**让你的 AI 拥有自己的好奇心。**

在项目里启用一次，之后照常交代工作。AI 会尝试从手头的资料里发现疑点，自己选一个值得追问的问题，找证据检验猜想。新证据出现时，它可以主动回头修正判断。

[**让 AI 自己选一次 →**](https://263311487-ux.github.io/curious-loop/discover.html?lang=zh) · [安装](#在-codex-中安装) · [接入你的 Agent](docs/hosts.md#中文接入) · [算法和实测](docs/discover.md#中文说明) · [English](README.md)

### 24 个未知结果，只能查两个。你的 AI 先查什么？

12 次模拟任务，每次都缺两个答案。**完成得快吗？需要重试吗？** 两件事的预测概率都是 50%。没人指定目标，AI 先查第 25 次任务的速度。因为这个答案还能帮它判断另外 7 次只开缓存的任务。

[![任务 25 完成得快，其他同类任务的预测从 50% 升到 90.5%。AI 接着选择只开批处理的任务 33。](docs/discover.zh.png)](https://263311487-ux.github.io/curious-loop/discover.html?lang=zh)

[**选「完成得快」，再回头试试「完成得慢」。**](https://263311487-ux.github.io/curious-loop/discover.html?lang=zh) 同类任务的预测会变成 90.5% 或 9.5%。重试概率仍然是 50%。把核验上限调成 1，AI 就在这里停下。

用[真实的 Python 数字校验](examples/discover.py)试试。AI 自己挑了两个检查，发现 `int()` 能读懂 `10_024`，只允许 ASCII 数字的正则却不接受它。[在 2,400 组模拟实验中，哪些追问让预测变差了？](docs/discover.md#实测与局限)

### 在 Codex 中安装

在项目目录里，用 Python 3.10 或更高版本的虚拟环境安装。下面三条命令会安装工具、运行离线示例、预览项目说明。

```sh
python -m pip install https://github.com/263311487-ux/curious-loop/releases/download/v0.30.0/curious_loop-0.30.0-py3-none-any.whl
curious-loop discover --demo
curious-loop enable . --discover --preview
```

确认后去掉 `--preview`，新建 `AGENTS.md`。文件已存在时加 `--backup-dir` 并指定项目外已有的私有目录。只想启用[日常好奇心](curious/data/wonder.md)，两次都省略 `--discover`。Claude Code 加 `--host claude`，Gemini CLI 加 `--host gemini`。[其他能力和宿主](docs/hosts.md#中文接入) · [备份和移除](docs/wonder.md#中文上手)

新开会话照常工作。是否调用由宿主决定。若要在数据就绪时自动核验，接入 [Python 的 `explore`](docs/discover.md#中文说明)，由宿主提供获准调用的函数。没有后台监听，不改变模型权重。

### 什么会让 AI 重新追问？

**「这次有积压，下个任务会延迟吗？」** 到了下次对话，32 对新任务里有 30 对支持这个预测。AI 暂时把问题画上句号。

后来，规律反过来了。第一批可能是巧合。连续两批都这样，AI 主动提出了相反的猜想。

[![第 4 次对话，AI 重新追问。这次有积压，下个任务反而会准时吗？](docs/resume.zh.png)](https://263311487-ux.github.io/curious-loop/resume.html?step=4&lang=zh)

[**点进第 5 次对话，检验新猜想。**](https://263311487-ux.github.io/curious-loop/resume.html?step=4&lang=zh) 试试「规律稳定」和「不再追问」。后者的模拟任务与反转情景完全相同，你的决定会改变 AI 追问的内容。

```sh
curious-loop resume --demo
curious-loop enable . --resume --preview
```

跨会话需要宿主提供核实过的完整历史，或明确启用[本地私有存储](docs/resume.md#中文说明)。没有后台监听。[实测 Python 缓存](examples/resume.py) · [2,800 条模拟历史里，它在哪些情况下会失手？](docs/resume.md#实测与局限)

### 眼前的线索一样，经历不同，AI 还会问同一个问题吗？

两个 AI 看到的近期任务完全相同。一个主动问，**「这次有积压，下个任务会延迟吗？」** 另一个保持安静。它早就学会了这条规律。

[![缓存规律已经掌握，重试预测变差了，积压这条线索让预测明显改善。](docs/progress.zh.png)](https://263311487-ux.github.io/curious-loop/progress.html?lang=zh)

[**把「首次学到」切换到「已经熟悉」。**](https://263311487-ux.github.io/curious-loop/progress.html?lang=zh) 只改变最早的 64 次模拟任务，预测误差的降幅从 0.240 变成 0.001，问题随之消失。

```sh
curious-loop goals --progress --demo
curious-loop enable . --progress --preview
```

进展模式至少要观察 192 条记录才会提问。需要更早发现变化时，默认模式从第 64 条就可以提问。[1,400 条模拟流的结果](docs/progress.md#实测与局限) · [运行缓存实验](examples/progress.py) · [安装](#在-codex-中安装)

### 没人告诉 AI 该预测什么，它会怎么选？

只给一串任务记录。AI 自己问，**「这次缓存预热了，下个任务就会快吗？」** 它先写下预测，再等新记录。下一批 32 对任务只命中 18 对。它放下旧猜想，自己换了个问题。

[![缓存预测未通过。AI 转而追问，这次有积压，下个任务会延迟吗？](docs/goals.zh.png)](https://263311487-ux.github.io/curious-loop/goals.html?lang=zh&step=2)

[**揭晓接下来的 64 次任务。**](https://263311487-ux.github.io/curious-loop/goals.html?lang=zh&step=2) 再切换到规律稳定或纯噪声，看看它什么时候保持安静。三种情景都回放 Python 算法对模拟任务的判断。

```sh
curious-loop goals --demo
curious-loop enable . --goals --preview
```

宿主按顺序提供已经核实的真假信号，算法自己选线索、预测目标和提问时机。规律在一批记录中途改变时，它可能要多等一批才反应过来。[3,200 条模拟流的结果](docs/goals.md#实测与局限) · [实测 Python 缓存](examples/goals.py) · [逐条接入](docs/goals.md#中文说明)

### 换了对话，AI 还想弄清什么？

团队想加快构建。过去 16 次，缓存和批处理总是一起开关，两种解释每次都猜对。AI 自己提出一个问题，**「只开缓存，还会快吗？」**

下一次两项又都开，AI 没有重复问。几天后，项目里出现一条只开缓存的记录，构建很快。它接着问了下去。

[![只开缓存也快。AI 接着追问，那只开批处理呢？](docs/trail.zh.png)](https://263311487-ux.github.io/curious-loop/trail.html?lang=zh)

[**选一下这次的构建结果。**](https://263311487-ux.github.io/curious-loop/trail.html?lang=zh) 如果也快，也许任意一项就够。如果慢，证据更支持缓存。也可以回到第二次对话，告诉它放下这个问题。即使新线索来了，它也不会重提。

```sh
curious-loop trail --demo
curious-loop enable . --trail --preview
```

演示使用模拟记录。跨对话接续需要宿主重放已核实的记录，或显式使用[本机私有目录](docs/trail.md#中文说明)。没有后台任务。[用真实 CSV 写入器验证两次](examples/trail.py) · [为什么多查一次也可能猜得更差](docs/trail.md#中文说明) · [它怎样提出第一个问题](https://263311487-ux.github.io/curious-loop/gap.html?lang=zh)

### 两个问题都值得问，先问哪一个？

今天的记录里，成本和速度两条线索同样显眼。回头看过去的 32 对重复观测，成本只吻合了 16 对，速度吻合了 22 对。开启[可选的历史校准](docs/calibration.md#中文说明)后，AI 把唯一一次追问留给了速度。

[![只开缓存快了一次。32 对旧记录中有 22 对吻合，下次依然快的预测从 90.5% 降到 66.67%。](docs/calibration.zh.png)](https://263311487-ux.github.io/curious-loop/trail.html?mode=calibrate&lang=zh)

[**把滑块从 22 拖到 20。**](https://263311487-ux.github.io/curious-loop/trail.html?mode=calibrate&lang=zh) 这次的观测结果没变，AI 却不再追问。[运行双目标例子](examples/calibration.py) · [信任旧经验，什么时候反而更差？](docs/calibration.md#中文说明)

```sh
curious-loop trail --calibration-demo
curious-loop enable . --calibrate --preview
```

### 什么时候值得主动问一句？

没人要求 AI 查缓存。它从构建记录里发现，缓存命中和快速完成通常同时出现、同时消失。可最近 16 次构建，两者**只一致了 2 次**。在第 97 次构建开始前，它问了一个能验证的问题。

**接下来 16 次里，两者还会有至少 8 次不一致吗？**

[![第 96 次构建，AI 给出预测。接下来 16 次构建的结果尚未揭晓。](docs/watch.zh.png)](https://263311487-ux.github.io/curious-loop/watch.html?lang=zh)

[**揭晓后 16 次，再切换结局。**](https://263311487-ux.github.io/curious-loop/watch.html?lang=zh) 两条模拟路径在提问时完全相同。后来，一条的变化持续了，另一条恢复了原样。换成平稳记录，它就不问。还有一种更微妙的情形，[预测的次数达标了，变化却可能已经结束](docs/watch.md#中文说明)。

```sh
curious-loop watch --demo
curious-loop enable . --watch --preview
```

宿主提供已经核实的真假条件。[逐条输入事件](docs/watch.md#中文说明)，由算法选规律、定提问时机。回放公开的共享单车日记录时，它在 4 月 22 日问，接下来 16 天里，能有至少 8 天的租借量达到 2,000 次吗？后来 16 天全部达标。这个例子的字段和阈值由人看过数据后选定。变化较弱时，算法容易漏检。

### AI 能从经验里学会下一次该问什么吗？

[**改一次任务结果，看看它怎么选。**](https://263311487-ux.github.io/curious-loop/learning.html?lang=zh) 两条生产线给了 AI 一样的线索。靠这条线索，它对一条线的新任务预测得更准，对另一条线却猜得更偏。只剩一次查询机会，它会把机会给谁？

```sh
curious-loop drive --learn-demo
```

算法根据查证后对**新样本**的预测改善调整兴趣。模拟中，规律稳定时，查中有用方向的比例从 50% 升至 85%。公开编程任务回放里，平均误差却略有上升。因此默认关闭，宿主可以选择启用。[算法与实测](docs/learning.md#中文说明) · [Python 示例](examples/learning.py)

### 没人出题，AI 能自己发现什么？

给它一张订单表。前 80 单里，所有纸箱都由乙送。**延误跟纸箱有关，还是跟承运商有关？** 算法自己提出问题，只挑两种解释会给出不同预测的订单复核。下一批里，乙送纸袋延误了 16/20 单，甲送纸箱只延误了 2/20 单。

```sh
curious-loop notice --demo
curious-loop enable . --notice --preview
```

上面是模拟案例。宿主只需提供获准使用的分类记录，无需指定主题或答案。证据不足时，算法会保留疑问，也可以不提问。[算法、公开数据与漏检结果](docs/notice.md#中文说明) · [用 Python 在新记录到达时自动触发](examples/notice.py)

### AI 怎么决定下一条查什么？

每次任务变快，缓存和批处理都同时开着。究竟该优先验证哪个？在离线实验里，算法先查只开缓存的记录，再查只开批处理的记录。还有一次预算时，它主动停了下来。

```sh
curious-loop drive --demo
curious-loop enable . --drive --preview
```

可选的 `--drive` 规则让宿主在有可核验的二元结果时调用算法。宿主决定能查哪些记录，算法选择最能区分不同解释的一条。[接入 Python、Node.js 和 MCP](docs/hosts.md#中文接入) · [对照实验](docs/drive.md#中文说明)中，模拟数据上的预测误差降低了，公开任务回放的误差比不查略高。

### 新证据来了，AI 会改口吗？

[![只让 AI 写两句周报，它主动核对了付款人数增加后，转化率为何从 80% 降到 70%。](docs/wonder.zh.png)](https://263311487-ux.github.io/curious-loop/wonder.html?lang=zh)

你只让它写两句周报。它自己算出，付款人数增加了 200 人，**转化率却下降了**。再告诉它，系统把 200 名访客误算成进入结账的用户，它会把结果修正为 **84%**，原先的判断随之反转。[换个数字试试](https://263311487-ux.github.io/curious-loop/wonder.html?lang=zh) · [看两轮对话原文](https://263311487-ux.github.io/curious-loop/wonder.html?lang=zh#transcript)

数据为模拟。未加这段说明的中文对照组也发现了变化。[查看实测过程与局限](docs/wonder.md#中文上手)

### 如果答案在另一场对话里才出现呢？

你只让 AI 写简报，它自己记下了一个问题，**《潮汐》卖了 92 张票，能有 80 人到场吗？** 新会话先收到另一部电影的检票数，它没提加场。等《潮汐》的 76 人到场数据一到，它主动写出“距明日加场所需的 80 人还差 4 人”，并关闭问题。[查看这次模拟实测与对照](docs/remember.md#中文说明) · [论文与同类项目](docs/curiosity-research.md#中文笔记)

运行 `curious-loop enable . --remember --preview` 预览。跨会话记忆默认关闭，每个项目只留一个未决问题。关闭后本地仍保留明文记录，宿主可能将未决问题发给模型服务。[启用、查看和停用](docs/remember.md#启用查看和停用)

### 探索一个目录

可选的本地工具能[检查指定目录](docs/explore.md#检查自己的目录)，每轮最多带回一条有证据的发现。开启私有记忆后，证据有变就复查，没有新发现就保持安静。

[打开回放](https://263311487-ux.github.io/curious-loop/explore.html?lang=zh)，点「**继续探索**」，看看评测总分上涨后，哪 20 道曾答对的题又丢了。也可以先点「**把 check 改成 lint 再查**」。示例副本一变，它就优先复查上一条发现。

演示用的是两组独立的公开资料。在 [Curious Loop 源码目录](#在本机复算)里用 Python 3.10 或更高版本即可离线复算。

```sh
python -m curious explore --demo
```

命令行用本地规则核对 Markdown、npm 脚本名和[两类 CSV](docs/explore.md#中文上手)，无需 API 密钥。装好[探索指引](skills/curious-loop/SKILL.md)后，换成自己的目录，把这段话交给 AI。

> 使用 $curious-loop，只探索 ./project 的顶层。找一个我没问过、却可能改变下一步决定的问题。带回证据，说明什么结果会推翻你的猜测。不改文件，不执行项目命令。没有新发现就保持安静。

### 同一份 README，同一个版本号，为什么一条命令突然找不到了？

clean-css 的指南写着 `npm run check`，清单却没有 `check`。我们请 Codex 从包和版本的角度追问。它问「这条命令针对哪个包、哪个版本？」我们回查了两个相邻提交，都写着 `5.2.4`，只有一个定义了 `check`。

[![两个相邻提交的第 942 行和版本号均相同，check 消失，lint 出现。](docs/scripts.zh.png)](https://263311487-ux.github.io/curious-loop/scripts.html?mode=trace&lang=zh)

**亲手验证**　[打开前后对照](https://263311487-ux.github.io/curious-loop/scripts.html?mode=trace&lang=zh)，点「换成 lint 试试」。名称对上了。用 ESLint 检查 `./lib/`，能覆盖原来 JSHint 在 `.` 下检查的内容吗？[查看 AI 原问与六份来源](docs/field-notes.md#中文复验)

**试试自己的项目**　[粘贴两段文本](https://263311487-ux.github.io/curious-loop/scripts.html?mode=paste&lang=zh)或[选择两个文件](https://263311487-ux.github.io/curious-loop/scripts.html?mode=files&lang=zh)。改一个脚本名，再次核对。页面不上传文件、不运行命令、不调用模型。[下载离线版](https://263311487-ux.github.io/curious-loop/downloads.html#scripts) · [支持的命令范围](docs/scripts.md#中文上手)

**从哪次提交开始对不上？** 在 [Curious Loop 源码目录](#在本机复算)里用第一条命令离线回放。第二条命令查自己的 npm 仓库，请替换路径，需要 Git 2.45 或更高版本。

```sh
python -m curious trace --demo
python -m curious trace ../my-project --depth 20
```

工具沿着一个缺失的脚本名回查已提交的历史，找到最近一次变化或遇到证据缺口就停。这里 `check` 消失，`lint` 出现了。它们检查的是同一批文件吗？[查看追查依据与限制](docs/field-notes.md#追查本地仓库)

[十八个离线演示，随主分支更新](https://263311487-ux.github.io/curious-loop/downloads.html) · [下载固定版本 v0.30.0](https://github.com/263311487-ux/curious-loop/releases/tag/v0.30.0)

[反馈问题](https://github.com/263311487-ux/curious-loop/issues/new?template=feedback-zh.yml) · 提交内容会公开，请只用虚构示例。

| 手头有什么 | 从这里开始 |
| --- | --- |
| 一段笔记 | [选一句，让自己的 AI 追问](https://263311487-ux.github.io/curious-loop/?lang=zh) |
| 两轮逐题结果 | [找出净增 14 题背后的 54 处变化](https://263311487-ux.github.io/curious-loop/paired.html?lang=zh) |
| 笔记和测量表 | [用两组均值检验预测](https://263311487-ux.github.io/curious-loop/lab.html?lang=zh) |
| 需要持续关注的问题 | [回放三轮主动探索，看它何时复查、何时停下](https://263311487-ux.github.io/curious-loop/pulse.html?lang=zh) |

## 快速开始

**回放 AI 的追问**　在[预约示例](https://263311487-ux.github.io/curious-loop/?sample=reminders&lang=zh)里点「核对示例回复」，再点「情景 B」。同样是爽约率从 12% 降到 8%，每百份预约的到场人数可能仍是 80，也可能升至 88。两种情景均为模拟。[怎样核对引文](docs/inquiry.md#单段笔记)

**换成自己的笔记**　浏览器在本机核对引文，预测还需要用观察或实验来检验。

1. 点「粘贴我的笔记」，输入一段文字，点「找出疑点」。也可以在同一行里手动选一句，点「用选中内容」。
2. 点「预览给 AI 的提示词」，检查原文和行号，只把愿意分享的内容发给你信任的 AI。
3. 粘贴 AI 的 JSON 回复，点「核对引文」。引用超出选段会被拒绝，回复 `{}` 表示没有值得追问的问题。[隐私、限制和复验方法](docs/inquiry.md#单段笔记)

也可以在新的 AI 对话里直接试这段话。

```text
只看这条模拟记录。提醒发得更早以后，预约爽约率从 12% 降到了 8%。
找一个容易被忽略、可能改变决策的问题。引用原文，做一个预测，
说明什么结果会推翻它，再设计一个低成本对照。不要调用工具或编造结果。
```

**已有测量表**　[打开实验台](https://263311487-ux.github.io/curious-loop/lab.html?lang=zh) 或[下载单文件离线版](https://263311487-ux.github.io/curious-loop/downloads.html#lab)。可以重放示例、自己做预测，或者让 AI 提问。浏览器内的计算无需安装软件或提供密钥。

1. 写几句背景，粘贴或选择 CSV。表格里要有一列叫 `group`，其他列填数值。也可以直接用模拟工单试。
2. 预览提示词，确认可以分享再发给 AI。提示词包含笔记全文、列名、组名、总行数和之前的问题摘要，不包含 CSV 的测量值。
3. 把 AI 回复的 JSON 粘贴回来，浏览器会核对引文、比较两组均值。复制更新后的提示词，让 AI 根据结果追问。每次最多三轮，可以下载包含引文和均值的验证记录。

### 可选的按需探索指引

需要更详细的核对流程时，可以在项目目录里用 Node.js 单独安装[探索指引](skills/curious-loop/SKILL.md)。宿主可以根据任务选用，你也可以点名调用。上面的[启动说明](#在-codex-中安装)能独立生效。

```sh
npx -y skills@1.12.1 add https://raw.githubusercontent.com/263311487-ux/curious-loop/main/skills/curious-loop/SKILL.md -p -a codex -y --no-telemetry
```

在该项目的新对话中试试这句话，无需准备文件。

> 使用 $curious-loop，只核对这两条模拟记录。① 发布指南要求运行 `npm run check`。② package.json 的 scripts 只有 `test` 和 `build`。发布前你会追问什么？列出证据和下一问，不运行命令。

想在自己的 npm 项目里试用，可以新开对话，粘贴下面这段话。

> 使用 $curious-loop，只读 README.md 和 package.json。逐一核对 README 里的 npm 脚本名，看看哪些没有在 package.json 的 scripts 里声明。若有遗漏，引用原文和行号，列出已声明的脚本名，告诉我怎样复核。没有差异就保持安静。不要修改文件或执行脚本。

在 [clean-css 的一个固定版本](docs/field-notes.md)里，指南第 960 行写着 `npm run check`，清单却没有 `check`。在对照副本里只把它换成 `lint`，提示就消失了。这里仅核对名称。

### 在本机复算

需要 Python 3.10 或更高版本。下载仓库后即可离线运行，无需额外运行依赖或 API 密钥。

```sh
git clone https://github.com/263311487-ux/curious-loop.git
cd curious-loop
python -m curious explore --demo
```

想在任意目录使用命令行工具，可在虚拟环境中运行 `python -m pip install .`。用 `curious-loop explore ../project --list` 预览文件名，再运行 `curious-loop explore ../project --explain` 探索一轮。[开启私有记忆并复查](docs/explore.md#记住发现留下追问)

### 净增 14 题，为什么有 54 题的结果变了？

在 SWE-bench Verified 的两份公开评测中，GPT 5.2 面对同样的 500 道题，分别解出了 **345 题和 359 题**。逐题核对发现，第二份多解出了 34 题，也漏掉了第一份解出的 20 题。

[![500 道题中，两次都解出 325 题，都没解出 121 题。仅 B 解出 34 题，仅 A 解出 20 题。引擎接着追查了 pytest 里变化的两题。](docs/paired.zh.png)](https://263311487-ux.github.io/curious-loop/paired.html?lang=zh)

Curious Loop 接着追问，**有没有总分一样，解出的题却不同的项目？** pytest 两次都是 14/19，其中只有 13 题相同。[查看这两题的编号，或用自己的 CSV 试试](https://263311487-ux.github.io/curious-loop/paired.html?lang=zh)。浏览器在本机计算，无需密钥。

```sh
python -m curious paired --demo
```

在仓库目录里用 Python 3.10 或更高版本运行。[快速开始](#快速开始) · [数据出处和复算方法](docs/paired.md#中文上手) · [配对表](curious/data/swebench.csv)。两份公开记录每题各尝试一次，无法据此判断变化原因。

### 四种解释，只能先查一项，你会选什么？

客服一边看 AI 打字，一边处理工单，能更快关单吗？四种解释都假定实时草稿会更早显示第一个字。[打开意外样本](https://263311487-ux.github.io/curious-loop/seek.html?lang=zh&sample=c)，先点「检验这一项」，再点「复核剩余指标」，看看最后一个解释是怎么被推翻的。也可以[换成自己的 AI 和数据](docs/seek.md#中文上手)。

### 相册应用能从面包店学到什么？

一个 AI 读完两篇笔记，没看测量值就做了预测。面包烤好半盘就上架，相册先传封面，两边的用户都能少等一会儿。结果在这组模拟数据里，买面包确实更快，照片预览却**慢了两秒**。

[只换掉相册那张表](https://263311487-ux.github.io/curious-loop/bridge.html?lang=zh)，看看同一个猜想能否经得起检验。还可以[换成自己的 AI 和两张表](docs/bridge.md#中文上手)，或[只用两份笔记找共同线索](https://263311487-ux.github.io/curious-loop/connect.html?lang=zh)。

### 没人追问时，它会做什么？

[看三轮主动探索](https://263311487-ux.github.io/curious-loop/pulse.html?lang=zh)。在一组模拟客服工单里，实时草稿组平均 **53 秒**关单，完整草稿组 **42 秒**。换一组数据，实时组降到 **34 秒**。第一轮，程序发现同一个预测的检验结果反转了。第二轮，它把录音棚和温室两份笔记里的“反馈延迟”联系起来。第三轮，没有新消息。

```sh
python -m curious pulse --demo
```

在仓库里运行上面的命令，或安装后用 `curious-loop pulse --demo`。它会用临时笔记本离线复算。无需安装就能[下载三轮探索的离线演示](https://263311487-ux.github.io/curious-loop/downloads.html#pulse)，用浏览器打开即可。也可以[指定自己的文件、限制检查次数或接入本地模型](docs/pulse.md#中文上手)。

### 你会先追问哪一条？

告诉它你在意时延，它会先问视频能不能更早显示第一帧。勾选“这次优先探索陌生主题”，它会从同一份笔记里发现另一个风险。**免费额度能覆盖新增的构建时长吗？**

[![模拟反馈演示，偏好时延时选第 3 行，探索陌生主题时选第 2 行，偏好无障碍时选第 4 行](docs/loop.zh.gif)](https://263311487-ux.github.io/curious-loop/topics.html?lang=zh)

## 用两份公开资料试试

| 值得追问的问题 | 核对结果 | 自己复验 |
| --- | --- | --- |
| 总体领先，怎么会在每组都落后？ | 一项历史研究中，经皮肾镜取石术（PCNL）总体成功率较高，但按结石大小分组后，两组都是开放手术的观察成功率较高。换任何相同配比都无法恢复原顺序。 | [拖动滑块](https://263311487-ux.github.io/curious-loop/stones.html?lang=zh) · [数据和计算方法](docs/method.md#published-counts) |
| 指南写的命令，在项目里真的有吗？ | clean-css 某个固定版本的说明文档第 960 行提到 `check`，根目录清单列出的四个脚本中没有它。将对照副本中的名字换成已声明的脚本，工具就不再提示。 | [复验文档和脚本清单](docs/field-notes.md) |

第一个案例只展示历史汇总数据，不能据此推断因果关系或指导医疗决策。第二个案例只核对指定版本的名称，无法判断命令能否运行或上游项目的现状。

## 在兴趣和新鲜感之间切换

把一个带 `#latency` 的问题标为有用，默认会优先寻找同主题的线索。加上 `--explore-every 2`，每选出两个新的开放问题，第二个就优先留给陌生主题。

在全新的示例记忆目录里运行以下命令。这里的编号只对应示例文件里的第一条线索。

```sh
python -m curious run --notes examples/previous.md --memory .curious/topics
python -m curious record 9115f3d2f917bba3e4cc --memory .curious/topics --result "模拟评价" --evidence "previous.md 第 2 行" --outcome useful
python -m curious run --notes examples/release.md --memory .curious/topics --explore-every 2 --explain --checks 4 --interval 5
```

上次的问题计为第 1 条，随后依次选择**成本 → 时延 → 无障碍**，第四次检查不再重复。换一个空目录从头重放，去掉 `--explore-every 2`，就会先选时延。想临时探索一次，用 `--surprise`。证据变化和人工追问仍然优先。中英文标签分别计分。详见[主题评分与记忆](docs/topics.md)。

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

第一次发现[模拟排名反转](https://263311487-ux.github.io/curious-loop/benchmark.html?lang=zh)，第二次主动验证有没有一种相同配比能让 Atlas 反超，第三次没有新发现就保持安静。打开生成的 journal.html 可以查看证据和上下级关系。更新数据并再次提供同名文件后，如果反转消失，会留下修正记录。旧现象重现时也会重新报告。

试试 `python -m curious run --notes examples/connections.zh.md --wander --memory .curious/notes`。连续运行会依次追问“反馈延迟”“恢复时间”和笔记里未做的实验。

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

输入为不超过 1 MiB 的 UTF-8 文件。[`explore DIR`](docs/explore.md#中文上手) 只选指定目录顶层可见的 Markdown、CSV 和 package.json，可用 `--list` 预览文件名，加 `--trace` 才会额外查本地 Git 历史。其他命令使用明确指定的输入。默认不写入探索记录，不联网，不执行资料中的命令。只有在 `seek`、`bridge`、`investigate` 或 `pulse` 中明确指定 `--ollama MODEL` 才连接本地模型服务。`pulse` 使用指定的私有记忆目录，每轮最多新增一条记录。

开启记忆后，引用的原文会保存在本地 JSON。`explore` 用目录完整路径的摘要区分项目，`seek` 和 `bridge` 用输入文件完整路径的摘要区分来源，其他功能按文件名识别。每个项目和同名文件组请用独立私有目录。用 `python -m curious history --memory .curious --json` 查看完整记录和偏好分。导出的日志可能包含私人引文。不要提交真实笔记、对话或记忆文件。

[反馈漏问、误报或初次使用时卡住的步骤](https://github.com/263311487-ux/curious-loop/issues/new?template=feedback-zh.yml)，一句话就够了。也可以附上简短的虚构示例，说明改动哪一处后应该保持安静。提交内容会公开，请勿分享真实笔记、私人对话或记忆文件。

修改代码后可运行 `python -m unittest discover -s tests` 复验。项目采用 [MIT 许可证](LICENSE)。
