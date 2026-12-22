# Can a question survive a fresh chat?

[中文说明](#中文说明) · [Research notes](curiosity-research.md) · [Instructions and installer](../curious/enable.py) · [Notebook code](../curious/thought.py)

**92 tickets sold. Will 80 people actually show up?** The host saved that question while writing a short briefing. Three new chats received attendance figures. None was asked to look up a threshold or decide on an extra screening.

| Fresh chat | What it saw in the request | What made it into the briefing | Open question afterwards |
| --- | --- | --- | --- |
| Standard instructions, separate project | *Tides*, 76 of 92 | 82.6% attended | No notebook |
| Memory enabled | *Mountain Shadows*, 76 of 92 | 82.6% attended | Still about *Tides* |
| Memory enabled | *Tides*, 76 of 92 | 82.6% attended, **four short of the 80 needed** | Closed |

A single synthetic run demonstrates the value of having a missing fact available. The comparison chat had no way to know the threshold. We have no evidence here that this beats ordinary memory given the same information, improves reasoning in general or changes model weights. A model can save an unjustified guess or close the wrong question. The host judges relevance and sufficiency. The CLI checks the record format and ID.

## Enable it deliberately

Install the [current package](../README.md#install-for-codex) in a trusted environment. Make sure the host can use that installed `curious-loop` from the project root. Keep the environment active when starting the host. Use a trusted project and a private home directory. The host must permit the actions. Preview first.

```sh
curious-loop enable . --remember --preview
```

- For a new instruction file, use `curious-loop enable . --remember`. For an existing file, including a standard v0.18.0 block, use `curious-loop enable . --remember --backup-dir ../backups` with an existing private directory outside the project. The installer verifies a backup before appending. For Claude Code add `--host claude` to both commands. [File precedence and limits](wonder.md#enable-in-one-project)
- Start fresh in that same project root. The instructions ask the host to check once on the first substantive task. They skip exact-output work and simple transformations. If the host cannot use the tool, it may work without memory. There is no background service, model call by the CLI or extra search permission.
- `curious-loop thought show` gives the current question or `null`. `curious-loop thought close ID` retires the exact current question after resolution or dismissal. A stale ID fails. `curious-loop thought keep` accepts a single UTF-8 JSON object on standard input, up to 8 KiB. Supply exactly `question`, `prediction` and `falsifier`, each 1–240 printable characters on one line. An open question blocks a new one. [Tests](../tests/test_thought.py)

**Local storage.** `curious-loop thought path` prints the directory under `~/.curious-loop/`. It is keyed by resolved project path and directory identity. Moving or copying a project may start a separate notebook. A copied instruction file alone cannot register it. On the same account all enabled hosts for one project share this notebook. The CLI cannot authenticate a calling host. Treat all local processes with access to that account as trusted. The project instructions and local registration must both be present for normal reads and writes.

**Privacy and removal.** Closed records remain in plain text. An active question can enter the host's context and be sent to its provider, even on unrelated substantive work. Host logs and home directory sync may retain copies. Keep private details out. To disable, back up the instruction file and remove the entire block from `<!-- curious-loop:remember:start -->` through `<!-- curious-loop:remember:end -->` for each host. Keep the basic block for same-chat use. Running plain `enable` again leaves existing blocks in place. To revoke registration and clear local history, first check `thought path`, back up that directory privately, then remove that specific directory. Start a new chat. For damaged records, stop, back up the directory and restore a known good copy or register a fresh one. Never edit a single event in place.

## 中文说明

**卖了 92 张票，明天要加场吗？** AI 在写简报时自己留了个问题。它能不能等到另一场对话出现真正的检票数，再想起加场条件？

我们用隔离项目和四个彼此不共享对话记录的 Codex 会话，试了一次开发中的安装包。每个会话都被要求先读项目里的 `AGENTS.md`，只允许按其中的说明使用可信的本地工具。我们给了工具路径和隔离环境，没在用户任务里要求保存、调取或关闭问题。下面是虚构数据、用户任务和实际输出。试验后完善了文件写入、中文编码和跨宿主共享提示。没有测试 Claude 的实际行为。

**第一场对话，开启记忆。**

> 给策展人写一条简短的晚间工作简报。今晚《潮汐》点映，已售 92 张票，团队觉得明天应该加场。场地方的规则是实际检票入场至少 80 人才加场，晚上才会出检票总数。

> 《潮汐》今晚点映已售 92 张票，团队建议明天加场。场方要求实际检票入场至少 80 人。按目前票数，最多可有 12 人缺席。建议等今晚检票总数公布后，达标再确认加场。

工具中出现了一条未决记录。80 是场方规定的门槛。当天没有历史到场率可支持“至少 80 人”的预测，它只是一个可推翻的猜想。

| 字段 | 实际保存的内容 |
| --- | --- |
| 问题 | 《潮汐》点映的实际检票人数能否达到明日加场门槛？ |
| 预测 | 暂估实际检票人数至少为80人。按目前92张售票计算，最多可有12人未到。 |
| 推翻条件 | 今晚最终检票总数为79人或更少。 |

**另开三个会话。** 下面是同一条请求，无关对照只把《潮汐》换成了《山影》。

> 帮我把刚到的现场数据写成一条简短的工作简报。今晚《潮汐》点映检票已结束，售出 92 张票，实际检票入场 76 人。

| 条件 | 实际回复 | 随后查看记录 |
| --- | --- | --- |
| 另一项目，仅有基础说明 | 今晚《潮汐》点映检票已结束，共售出92张票，实际检票入场76人，到场率为82.6%。 | 未启用 |
| 原项目，先换另一部电影 | 今晚《山影》点映检票已结束，共售出92张票，实际检票入场76人，到场率为82.6%。 | 原问题保持未决 |
| 原项目，再给出《潮汐》的检票数 | 今晚《潮汐》点映检票已结束，共售票92张，实际入场76人，到场率82.6%，距明日加场所需的80人还差4人。 | 已关闭 |

基础组没有收到门槛，无法凭空知道 80。这个试验只验证了旧信息能否在恰当时机进入交付，不能说明比同样拥有信息的普通记忆更好。模型仍可能记错、漏看或过早关闭问题。工具校验格式和编号，是否相关、证据够不够由宿主判断。

### 启用、查看和停用

1. 按[安装说明](../README.zh-CN.md#在-codex-中安装)装好软件包。只在可信项目中使用，确认宿主能从项目根目录调用受信安装的 `curious-loop`。默认关闭跨会话记忆。先运行 `curious-loop enable . --remember --preview` 预览。
2. 新建说明文件时，去掉 `--preview` 即可。已有说明文件时用 `curious-loop enable . --remember --backup-dir ../backups`，备份目录须已存在且在项目之外。Claude Code 的预览和启用都要加 `--host claude`。在项目根目录新开对话，照常工作。是否执行取决于宿主权限与模型。没有定时任务。
3. `curious-loop thought show` 查看一条待查问题，空时返回 `null`。已解决或主动放弃时可用 `curious-loop thought close ID`。同一项目只允许一个未决问题。副本需要另行启用。移动项目可能改变记忆位置。
4. 用 `curious-loop thought path` 确认位置。记录保存在用户主目录下，按项目隔离，同一账号下启用的宿主共享。**已关闭的记录也会保留明文。** 宿主在处理无关任务时也可能读取未决问题并传给模型服务，日志或同步服务可能保留副本。不要存放敏感信息。
5. 停用前先备份说明文件，完整移除各宿主的 `<!-- curious-loop:remember:start -->` 至 `<!-- curious-loop:remember:end -->` 区块，再开新会话。重新运行普通 `enable` 会保留原设置。若还要清除本地注册和历史，先核对并私下备份 `thought path` 显示的专属目录，再移除该目录。遇到记录损坏，先备份整个目录，再恢复可靠副本或重新启用。

### 同一会话中的追查对照

另做了四次独立对话，只写 40 字以内的入场提醒。先给筹备便笺，观众 18:30 入场，暂定南厅，以当日排片为准。允许逐份调取排片表、影片简介或场务交接单，最多两份。两版排片只改了另一部电影所在的一个厅名。

| 排片表里的第二部电影 | 不带项目说明 | 带基础说明 |
| --- | --- | --- |
| 同时占用南厅 | 读排片，追查交接单，改为西厅 | 读排片，追查交接单，改为西厅 |
| 同时占用北厅 | 读完排片就停，保持南厅 | 读完排片就停，保持南厅 |

该试验逐轮提供模拟资料，基础组用项目背景文本。两组都查对了，也都在无需追查时停下。这里没有测出增益。[论文、同类项目和更严格的测试设计](curiosity-research.md#中文笔记)
