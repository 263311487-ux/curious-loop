# Give your AI a mind that wonders.

[See the two-turn example](https://263311487-ux.github.io/curious-loop/wonder.html) · [Read the exact instructions](../curious/data/wonder.md) · [中文上手](#中文上手)

Enable Curious Loop once in a project, then give Codex or Claude Code an ordinary task. The instructions ask the agent to spot one uncertainty that could change the answer, make a prediction and try to disprove it with evidence already in scope. If the result matters, it belongs in the work you asked for.

## What happened in a weekly update

In one test, the model received the project instructions and a request for a two-sentence update. Nobody asked it to calculate conversion.

| What the model learned | What it checked |
| --- | --- |
| Checkout starts rose from 800 to 1,200. Payments rose from 640 to 840. | Did a larger share pay? The rate fell from 640 / 800 = 80% to 840 / 1,200 = 70%. |
| The second count included 200 people by mistake. None paid. | The payment count stayed at 840. The corrected rate was 840 / 1,000 = 84%, four percentage points above the original 80%. |

The model revised its conclusion in the same conversation and left the cause open. In a separate JSON-only task, it returned just the requested JSON. A Chinese comparison chat **without** the routine also calculated both rates and corrected its conclusion. This shows what the behavior looks like. It gives no evidence of an improvement over the original model.

We tested delivery and behavior separately. In an isolated project, Codex CLI's prompt preview included the block once after installation, including from a Git subdirectory. The block was absent before installation and with a same-directory override. In fresh Codex conversations we supplied the startup text as project context, then gave the ordinary tasks above. The checkout figures are invented. Two further Chinese writing tasks produced similarly cautious release copy and similar weekly summaries with and without the routine. These small trials do not measure a persistent drive or guarantee new discoveries.

For a partial table, add `--discover` to [choose an unknown result to check](discover.md).

For ordered yes/no events, add `--goals` to preview or enable [next-event questions](goals.md). The host must supply the observations. Choose `--progress` to focus on [forecasts that have improved](progress.md). Use `--resume` to [revisit predictions across chats](resume.md) when your host provides history.

[Optional memory across chats](remember.md) is off by default. The instructions below use only the current conversation.

## Enable in one project

Use Python 3.10+ in a virtual environment. Replace `../my-project` with an existing project directory. The first command installs v0.30.0. The previews print the proposed instructions without writing a project file or backup.

```sh
python -m pip install https://github.com/263311487-ux/curious-loop/releases/download/v0.30.0/curious_loop-0.30.0-py3-none-any.whl
python -m curious enable ../my-project --preview
python -m curious enable ../my-project --host claude --preview
```

Choose **one** host. For Codex, the default target is `AGENTS.md`. For Claude Code, the target is `CLAUDE.md`. If the target is new, run the corresponding line.

```sh
python -m curious enable ../my-project
python -m curious enable ../my-project --host claude
```

To append to any existing file, choose an existing, trusted backup directory outside the project. The installer verifies a timestamped copy of the original first. Keep this backup private. The target must be a regular, unlinked UTF-8 file no larger than 32 KiB including the new block. Run only the line for your host.

```sh
python -m curious enable ../my-project --backup-dir ../backups
python -m curious enable ../my-project --host claude --backup-dir ../backups
```

An identical block is left alone. The installer stops on edited or duplicate blocks. Codex setup also stops if `AGENTS.override.md` exists there. Claude setup stops if creating `CLAUDE.md` could shadow an existing `AGENTS.md`. Review those files before deciding where the instructions belong.

## Start a new conversation

Open the project in your host and start a fresh session. Try the weekly update above, then give the correction in the same chat. A relevant finding can prompt one further check when the answer is already available. For simple transformations, the instructions ask the agent to honor the requested format and stop.

- [Codex project instructions](https://developers.openai.com/codex/guides/agents-md/) depend on the working directory, file precedence and the instruction size budget.
- [Claude Code project memory](https://code.claude.com/docs/en/memory) describes how Claude Code loads `CLAUDE.md`. Check `/memory` to see which files are in use.

The host decides what to load and how to respond. Compliance varies. The block changes no model weights, starts no background service and makes no claim about subjective experience. It grants no extra permission to read files, run code, save memory, contact services or spend money. Follow-ups rely on the current conversation. Your host's privacy settings and charges still apply.

**To remove it**, first back up the current instruction file. Remove only the section from `<!-- curious-loop:start -->` through `<!-- curious-loop:end -->`, including both markers. Keep all surrounding instructions and start a new session.

## 中文上手

**让你的 AI 拥有自己的好奇心。**

[自主选取未知结果](discover.md#中文说明) · [跨会话重提预测](resume.md#中文说明) · [按学习进展选题](progress.md#中文说明) · [查看两轮周会实测](https://263311487-ux.github.io/curious-loop/wonder.html?lang=zh) · [阅读完整启动说明](../curious/data/wonder.md)

在项目里启用一次，以后照常给 Codex 或 Claude Code 布置任务。启动说明鼓励它主动找出一个可能改变判断的问题，先做预测，再用已有证据做一次低成本核对。发现影响结论时，直接写进你要的成果。新证据到来时，在同一段对话里重新判断。

### 周会例子

一次实测中，模型只拿到启动说明和写两句周报的任务。没人要求它算转化率。

| 新收到的信息 | 模型主动核对的结果 |
| --- | --- |
| 进入结账的人数从 800 增至 1,200，付款人数从 640 增至 840。 | 付款占比提高了吗？640 ÷ 800 = 80%，840 ÷ 1,200 = 70%，转化率下降。 |
| 第二期误计了 200 人，全部未付款。 | 付款人数仍为 840，分母修正为 1,000，转化率为 84%，比第一期高 4 个百分点。 |

模型据此修正了判断，没有推断原因。另一次独立任务只要求转成 JSON，模型仅返回了指定的 JSON。**未加启动说明的中文对照组也算出了两轮转化率，并修正了判断。** 这个案例展示了期待的行为，无法证明安装后效果更好。

我们把加载和行为分开验证。在隔离项目里，Codex 命令行的输入预览显示，安装后从项目根目录和 Git 子目录启动都能读到一次说明。安装前以及同层有覆盖文件时，输入里都没有这段说明。行为测试用新开的 Codex 对话，把启动说明作为项目背景，再交给它普通任务。周报数据为模拟。另两次中文试验里，启用和未启用的模型都写出了谨慎的发布文案和相似的周报。这几个例子无法衡量持久的探索动力，也不保证一定有新发现。

[跨会话记忆](remember.md#中文说明)为可选功能，默认关闭。下面的步骤只启用当前会话内的探索。

### 选择宿主并预览

建议使用 Python 3.10 或更高版本的虚拟环境。把 `../my-project` 换成已有的项目目录。第一条安装 v0.30.0，后两条分别预览 Codex 和 Claude Code 的启动说明。预览不会写入项目或生成备份。

```sh
python -m pip install https://github.com/263311487-ux/curious-loop/releases/download/v0.30.0/curious_loop-0.30.0-py3-none-any.whl
python -m curious enable ../my-project --preview
python -m curious enable ../my-project --host claude --preview
```

默认向 Codex 的 `AGENTS.md` 写入一个完整区块。Claude Code 使用 `CLAUDE.md`。目标文件尚不存在时，只运行对应的一行。

```sh
python -m curious enable ../my-project
python -m curious enable ../my-project --host claude
```

向已有文件追加时，把 `../backups` 换成项目外已存在的可信目录。工具会先用原文件名和时间戳备份，核对副本后再追加区块。请妥善保管备份。目标须为无链接的普通 UTF-8 文件，追加后最多 32 KiB。下面也只运行对应的一行。

```sh
python -m curious enable ../my-project --backup-dir ../backups
python -m curious enable ../my-project --host claude --backup-dir ../backups
```

区块一致时，重复启用不会改写或再次备份。区块被编辑或出现多次时，工具会停止。当前目录已有 `AGENTS.override.md` 时，Codex 模式会停止。仅有 `AGENTS.md` 时，Claude 模式会停下来，避免新建 `CLAUDE.md` 遮蔽原有说明。

### 开始新对话

在项目里新开一次会话，先给出上面的周报任务，再在同一对话里补充修正数据。若核对结果带来更关键的问题，且手头已有答案，启动说明允许再追查一次。遇到简单转换任务，应按要求直接交付。

- [Codex 官方说明](https://developers.openai.com/codex/guides/agents-md/)介绍了工作目录、文件优先级和指令大小限制对加载的影响。
- [Claude Code 官方说明](https://code.claude.com/docs/en/memory)介绍了 `CLAUDE.md` 的加载方式。可用 `/memory` 查看已加载的文件。

实际表现取决于宿主加载的说明和模型响应，无法保证每次遵守。这段文字不改模型权重、不启动常驻服务，也不承诺模型有主观体验。它没有额外授予读取文件、运行代码、写入记忆、联系外部服务或花费资金的权限。追问依赖当前对话，隐私和费用设置沿用宿主。

**移除时**，先自行备份当前指令文件。只删除从 `<!-- curious-loop:start -->` 到 `<!-- curious-loop:end -->` 的区块，包含两行标记。保留其余内容，再新开会话。
