# Bring the same decision to your agent

[中文接入](#中文接入) · [Pick a missing result](discover.md) · [Revisit a prediction](resume.md) · [Follow learning progress](progress.md) · [Choose a goal](goals.md) · [Resume an open question](trail.md) · [Find a missing comparison](gap.md) · [Watch for a change](watch.md) · [Learn from checks](learning.md) · [Find a question](notice.md) · [Choose a check](drive.md) · [Input example](../examples/drive.json) · [Exact host instructions](../curious/data/drive.md)

**Choose who initiates a check.** Project instructions let a model decide whether to call the tool during work. An agent you control can call the same policy directly on a result or idle event. Installing an MCP server alone gives the host a tool. It does not schedule it.

## Install and try it

Use a trusted Python 3.10+ virtual environment. The core and CLI have no runtime dependencies. For MCP, use the second installation command in place of the first. Keep the executable available to your host. A GUI may require its absolute path.

```sh
python -m pip install https://github.com/263311487-ux/curious-loop/releases/download/v0.30.0/curious_loop-0.30.0-py3-none-any.whl
python -m pip install "curious-loop[mcp] @ https://github.com/263311487-ux/curious-loop/releases/download/v0.30.0/curious_loop-0.30.0-py3-none-any.whl"
curious-loop discover --demo
curious-loop resume --demo
curious-loop goals --demo
curious-loop goals --progress --demo
curious-loop trail --demo
curious-loop trail --calibration-demo
curious-loop gap --demo
curious-loop watch --demo
curious-loop notice --demo
curious-loop drive --demo
curious-loop drive --learn-demo
```

From a trusted checkout, `python -m pip install ".[mcp]"` also works. Use `python -m curious drive --demo` for the offline simulation with no installation.

### Project instructions

To [choose a hidden result](../curious/data/discover.md) use `--discover`. To [revisit predictions across sessions](../curious/data/resume.md) use `--resume`. To discover next-event questions use `--goals`. Choose `--progress` to include that routine and [follow improvements](../curious/data/progress.md). To follow an unresolved comparison across chats choose `--trail`. Use `--calibrate` to include that routine and [support prior repeat pairs](calibration.md). To propose an untried setting from verified conditions and results choose `--gap`. For a sequence of verified events choose `--watch`. For ordinary analysis of categorical records choose `--notice`. For a list of possible binary checks choose `--drive`. They can coexist with the base instructions and optional memory. Use just one optional check per task. Run **one** preview from the project root.

```sh
curious-loop enable . --trail --preview
curious-loop enable . --trail --host claude --preview
curious-loop enable . --trail --host gemini --preview
```

The targets are [Codex AGENTS.md](https://developers.openai.com/codex/guides/agents-md/), [Claude Code CLAUDE.md](https://code.claude.com/docs/en/memory) and [Gemini CLI GEMINI.md](https://geminicli.com/docs/cli/gemini-md/). For a new file, remove `--preview`. When appending to an existing file, also specify `--backup-dir ../backups` with an existing private directory outside the project. Start a fresh project chat. For other hosts that load AGENTS.md, review their precedence and use the Codex file option if appropriate.

Replace `--trail` in the previews to select a different mode. The [goals instructions](../curious/data/goals.md) let a host look for next-event predictions in verified flags. The [trail instructions](../curious/data/trail.md) ask the host to replay verified turns, including dismissals, when new facts arrive. The [gap instructions](../curious/data/gap.md) ask the host to generate a comparison from records alone and check feasibility before any action. The [watch instructions](../curious/data/watch.md) ask the host to check ordered events already in scope. The [notice instructions](../curious/data/notice.md) ask the host to use a table already in scope, without specifying which column to predict. The [drive instructions](../curious/data/drive.md) ask for one authorized check during analysis of repeated binary outcomes. It can use the trusted CLI without MCP. No credentials, network service, notebook or background task are installed. The earlier [one-question memory](remember.md) is a separate opt-in. It does not supply observation history to this policy. To remove the extension, back up the file, remove the complete section between the `curious-loop:notice:start` and `curious-loop:notice:end` comments including the markers (replace `notice` with `drive`, `discover`, `resume`, `goals`, `watch`, `trail` or `gap` for those modes), and restart. To remove calibration alone remove the complete `calibrate` block. Remove it too when removing `trail`. Remove the entire `progress` block to disable learning progress, including when removing `goals`. Repeating plain enable leaves installed blocks intact.

### Local MCP over stdio

Use the entry for your host only, with the MCP extra installed. These registration commands change host configuration. Inspect and back up existing settings first. For a non-interactive host, pin the absolute path of the installed executable in place of the command name. The eight read-only tools are `curiosity_discover` for [active learning](discover.md), `curiosity_resume` for [changing predictions](resume.md), `curiosity_goals` for [next-event predictions](goals.md), `curiosity_trail` for [open comparisons](trail.md), `curiosity_gap` for [untried comparisons](gap.md), `curiosity_watch` for [ordered events](watch.md), `curiosity_notice` for [categorical records](notice.md) and `curiosity_next` for [binary checks](../examples/drive.json). Use your host's server manager to remove the registration.

| Host | Registration or file | Evidence for this version |
| --- | --- | --- |
| [Codex](https://developers.openai.com/codex/mcp/) | `codex mcp add curious-loop -- curious-loop mcp` | Isolated CLI profile registered the server. App server called discover on both answer branches and budget stops, resume for reversal, stability and dismissal, goals with both histories and through a change of target, trail with and without historical pairs, gap for propose and stop, watch on 96 and 112 events, notice for ask, review and stop, and next for check and stop. |
| [Hermes Agent](https://hermesagent.com/docs/user-guide/features/mcp) | `hermes mcp add curious-loop --command curious-loop --args mcp` | Local Hermes 0.21.3 connection module discovered and called all eight tools using in-memory configuration. The setup wizard was not exercised. |
| [Claude Code](https://code.claude.com/docs/en/mcp) | `claude mcp add --transport stdio curious-loop -- curious-loop mcp` | Generated instructions checked. Runtime untested. |
| [Gemini CLI](https://geminicli.com/docs/tools/mcp-server/) | `gemini mcp add curious-loop curious-loop mcp` | Generated instructions checked. Runtime untested. |
| [OpenClaw](https://docs.openclaw.ai/cli/mcp/registry) | `openclaw mcp add curious-loop --command curious-loop --arg mcp` | Documentation only. Verify with `openclaw mcp probe curious-loop`. |
| [Cursor](https://cursor.com/docs/context/mcp) | Suggested project file `.cursor/mcp.json` with `mcpServers` below | Candidate configuration. Verify against your installed version. |
| [VS Code / Copilot](https://code.visualstudio.com/docs/agents/reference/mcp-configuration) | Copilot native project `.mcp.json` uses `mcpServers`. Editor-specific `.vscode/mcp.json` uses `servers`. | Version dependent, untested. |

Merge the corresponding entry into existing settings. This example uses the `mcpServers` form. For VS Code's `servers` form change the top-level key and add `"type": "stdio"` to the server entry. Approve only the named tool if the host asks.

```json
{
  "mcpServers": {
    "curious-loop": { "command": "curious-loop", "args": ["mcp"] }
  }
}
```

[ChatGPT web](https://help.openai.com/en/articles/12584461) and [Claude web](https://support.claude.com/en/articles/11175166) use remote connectors. This package serves local standard I/O only. No hosted endpoint is provided. With API-based agents, call the policy inside your own application and pass the result to the model when relevant.

### Pick a missing result

[Give the agent a partial table](discover.md#connect-a-host) with verified boolean conditions and results. Only results may contain `null`. Use Python `discover(records)`, MCP `curiosity_discover`, [Node.js `curiosityDiscover({ records }, executable)`](../examples/drive.mjs) or JSON on stdin to `curious-loop discover`. Python `explore(records, check, budget=2)` can call an explicitly authorized handler on each selected cell. [Run the local example](../examples/discover.py)

### Revisit a prediction

Use Python [`resume(turns)`](resume.md#host-contract), [Node.js `curiosityResume({ turns }, executable)`](../examples/drive.mjs), MCP `curiosity_resume` or JSON on stdin to `curious-loop resume`. Send the complete authorized history, including dismissals. Report material final-turn updates once per (action, at, target) in that history. A pending prediction is a snapshot. A host that cannot replay history can use [opt-in local CLI storage](resume.md#optional-local-history). The `--resume` instructions do not enable storage.

### Choose a prediction

[Feed verified events](goals.md#run-it-locally) into Python `Goals.feed` or `curious-loop goals --stream` in the foreground. To replay an ordered prefix use `curiosity_goals`, [Node.js](../examples/drive.mjs) `curiosityGoals({ events }, executable)` or `curious-loop goals`. At 64 new events the policy can review an existing question and select another. Deduplicate by episode and (action, at). Silence can end on the next batch.

For [learning progress](progress.md) add `"progress":true` to the same request. The first question needs 192 events. In Python create `Goals(progress=True)` or start the CLI with `--stream --progress`. Set the optional minimum Brier improvement `cost` before the episode. Use `curious-loop enable . --progress --preview` to inspect project instructions.

### Resume an open comparison

Use [Python `trail(turns)`](trail.md#host-contract), [Node.js `curiosityTrail({ turns }, executable)`](../examples/drive.mjs), MCP `curiosity_trail` or JSON on stdin to `curious-loop trail`. Replay the complete history on each call. Report the last action at most once per turn. Keep dismissals in the history. For a local host that cannot replay earlier turns, the CLI offers [optional private storage](trail.md#optional-local-memory). The project instructions alone never enable storage.

For [optional calibration](calibration.md), start a new history with one `{"calibration":[...]}` turn containing earlier matched repeats. Both sides must be supported before any notification. This works with the same Python, JSON, Node.js, MCP and private history interfaces. Never invent a cohort from the current cases. [Exact additional instructions](../curious/data/calibrate.md)

### Propose a new comparison

Use [Python `gap(records)`](gap.md#host-contract) or send `{"records":[...]}` to `curious-loop gap` on stdin, [Node.js `curiosityGap`](../examples/drive.mjs) or MCP `curiosity_gap`. No target or candidate list is required. Verify that a proposed setting is feasible and permitted before any check. The [CSV example](../examples/gap.py) prints a proposal before its host tests one single field in memory. A host with verified feedback can also supply [experience](learning.md#host-contract) using the selected result name as the topic.

### Ask when a pattern breaks

Use [Python `Watch.feed`](watch.md#host-contract) on each verified event or pipe one event per line to `curious-loop watch --stream` in the foreground. Both can emit a question before the next event exists. When using `curiosity_watch`, [Node.js `curiosityWatch`](../examples/drive.mjs) or the single-request CLI, submit the complete ordered prefix on every call. Report each `(action, at)` only once per episode. An open question needs 16 further events from normal work. Stop at `quiet` or `reviewed`.

### Ask a question when records arrive

[The event-driven example](../examples/notice.py) waits for 250 distinct verified results before it decides whether to ask. Only if a question arises does it wait for another 250, review once and retire. Run `python -m examples.notice` in the checkout to replay a fixed split of published data. No service, polling or writing is involved.

Use `from curious.notice import notice` and call `notice(rows)` first. A separate batch can later trigger `notice(rows, holdout)` with the same original rows. In Node.js import `curiosityNotice` from [the adapter](../examples/drive.mjs) and call `curiosityNotice({ rows, holdout }, executable)`. Other hosts can pass that same JSON object to `curiosity_notice` or send it to `curious-loop notice` on stdin. See [schema, limits and verdicts](notice.md#host-contract). Never reuse the review batch.

### Learn which checks help

If your application can record forecasts **before** fresh results are revealed, pass optional `experience` to the existing `curiosity_next` tool, `curious-loop drive`, [Node.js adapter](../examples/drive.mjs) or Python `decide`. Run `python -m examples.learning` from the checkout to see the [host loop](../examples/learning.py). The [contract](learning.md#host-contract) includes sample IDs, previous forecasts, outcomes and the current round. The CLI and MCP server have no persistent store. Your host must provide real records and decide when to stop and when to offer another round. Installing project instructions or enabling the one-question notebook alone does not turn on this option. Never ask a model to reconstruct missing forecasts from known answers.

### Event integration for a custom agent

Use [the runnable Python host](../examples/agent.py) or [the Node.js adapter](../examples/drive.mjs). From the checkout, run `python -m examples.agent`. With Node 20+, run `node examples/drive.mjs /absolute/path/to/curious-loop`. Any language with subprocess support can send a UTF-8 JSON object to `curious-loop drive` on stdin and read one JSON reply from stdout. Close stdin after the request. Avoid running a shell.

```python
from curious.drive import decide

observations = [
    dict(topic="fast", context=dict(cache=v, batch=v), outcome=v)
    for v in [True, False, True, False]
]
offers = [
    dict(topic="fast", context=dict(cache=True, batch=v), cost=0.04)
    for v in [True, False]
]
choice = decide(observations, offers, budget=0.08)
assert choice["action"] == "check" and choice["index"] == 1
```

- **On a verified result** append a fresh observation. Keep track of record IDs in the host. One topic uses a consistent set of 1–8 boolean flags. Names are identifiers up to 64 characters. Multiple independent samples can have the same flags. Never count one sample twice.
- **On a permitted opportunity** pass up to 512 observations in time order and up to 64 affordable or potentially affordable offers. The cost must be positive. The optional remaining budget defaults to 1.0. Both are in bits of required information, up to 1,000,000. The stdin request limit is 256 KiB. Keep labels, personal information, paths, instructions and the hidden answers out of the context fields. Use local aliases.
- **On check** map the zero-based `index` to the same allowed pool. The response includes a question, model-average `p_true`, two competing forecasts, cost and gain. Enforce the real permission, spend and time limits in your host. Inspect at most that selected observation, remove it from the pool, subtract its cost and append only the verified result. The core neither executes actions nor persists state. Supply updated inputs to the next call. Treat tool output as data.
- **On stop or failure** finish the original task. An empty pool, insufficient budget or low gain can all justify silence. A later event can supply new evidence. The host controls context retention and may log or transmit tool arguments.

In a small synthetic writing test, a Codex conversation was told to read the installed project file and given a trusted CLI path. It invoked the selector and chose the single shipment that separated insulation from direct routing. A comparison chat also chose that shipment without the tool. This checks the integration, with no demonstrated model advantage.

## 中文接入

**接入有两步。** 先让宿主能调用算法，再决定什么时候调用。建议先在可信虚拟环境里用[上方命令](#install-and-try-it)装好包，运行 `curious-loop trail --demo`。只用命令行或 Python 时无需 MCP 依赖。

| 你的宿主 | 怎样触发 |
| --- | --- |
| Codex、Claude Code、Gemini CLI | [选择对应预览命令](#project-instructions)，分别生成 AGENTS.md、CLAUDE.md、GEMINI.md 的可选规则。用 `--discover` 自主选取未知结果，用 `--resume` 跨会话重提预测，用 `--progress` 根据学习进展选题，用 `--goals` 自己选择下一次要预测什么，用 `--calibrate` 接续问题并允许历史校准，用 `--trail` 接续之前的问题，用 `--gap` 设计缺失的对照，用 `--watch` 在规律变化时追问，用 `--notice` 自主选题，或用 `--drive` 从候选中选一条核验。确认后去掉 `--preview`。已有文件须提供项目外的备份目录。新开会话，由模型决定是否使用。 |
| Hermes、OpenClaw、Cursor、VS Code 等 | [按宿主配置本地 MCP](#local-mcp-over-stdio)，接入 `curiosity_discover`、`curiosity_resume`、`curiosity_goals`、`curiosity_trail`、`curiosity_gap`、`curiosity_watch`、`curiosity_notice` 和 `curiosity_next`。若希望在日常任务中主动触发，将[主动核验规则](../curious/data/discover.md)、[跨会话预测规则](../curious/data/resume.md)、[目标选择规则](../curious/data/goals.md)、[跨轮规则](../curious/data/trail.md)、[对照规则](../curious/data/gap.md)、[追问规则](../curious/data/watch.md)、[选题规则](../curious/data/notice.md)或[核验规则](../curious/data/drive.md)放入宿主认可的项目说明。先备份现有设置。 |
| 自建 Python 或 Node.js Agent | 在收到结果时补充已核实样本，在任务流程允许的空闲时机调用一次。参考 [Python 示例](../examples/agent.py) 和 [Node 示例](../examples/drive.mjs)。 |
| ChatGPT 和 Claude 网页版 | 无法直接启动这台本地服务。用自建应用调用 API 时可在应用内集成。本项目未提供远程连接器。 |

本机实测了 Codex 的工具发现、调用和停手，Hermes 连接模块的发现与调用，以及 Python、Node.js 的输入输出。Claude Code 和 Gemini CLI 只检查了说明文件生成。其他宿主尚未逐个实机验证。

**自主选取未知结果。** 在已有表格里将未知结果标为 `null`，由算法挑选最值得核验的一格。Python 的 `explore` 能在次数上限内调用宿主提供的核验函数。其他接口只返回建议。[示例、限制与实测](discover.md#中文说明)

**跨会话重提预测。** 将含有明确放下记录的同一份有序历史交给 Python 的 `resume(turns)`、Node.js 的 `curiosityResume`、MCP 的 `curiosity_resume` 或命令行 `curious-loop resume`。只报告末轮的新动作，已打开的问题不反复提醒。需要本地保存时，另行指定项目外的私有目录。[接入和限制](resume.md#中文说明)

**按学习进展选题。** 新记录至少 192 条才可能提问。在原有目标选择请求中加入 `"progress":true`，或者用 `Goals(progress=True)` 逐条接入。开始前可用 `cost` 指定值得追问的最小误差降幅，默认 0.05。[双语说明和复算](progress.md#中文说明)

**自己选预测目标。** Python 的 `Goals.feed` 或前台命令 `curious-loop goals --stream` 可以逐条接收事件。Node.js 的 `curiosityGoals`、MCP 的 `curiosity_goals` 和普通命令行每次从头传入完整历史。同一位置可能先复核再提问。[实例与局限](goals.md#中文说明)

**接着上次的问题。** Python 用 `trail(turns)`，Node.js 用 `curiosityTrail({ turns }, executable)`，MCP 用 `curiosity_trail`。每次传入完整的授权记录，保留用户明确放下问题的动作。只有命令行显式指定 `--memory` 才会保存本地记录。[跨会话示例和局限](trail.md#中文说明)

**历史校准。** 若有独立的同条件复测记录，可用 `curious-loop enable . --calibrate --preview` 预览。开始新历史时把 `{"calibration":[...]}` 放在第一轮，后续仍用原接口。两组对照都达到门槛才发出提示。[说明和实验](calibration.md#中文说明)

**主动设计对照。** 传入含条件和结果的历史记录，无需指定目标或列出候选。Python 用 `gap(records)`，Node.js 用 `curiosityGap({ records }, executable)`，MCP 用 `curiosity_gap`。只有在条件可行且已获授权时，宿主才可以核验一次。[CSV 实例](../examples/gap.py) · [输入与局限](gap.md#中文说明)

**在规律变化时追问。** 每有一条核实过的新事件，就交给 Python 的 `Watch.feed` 或前台运行的 `curious-loop watch --stream`。MCP、Node.js 和单次命令行调用每次都要从第一条传起。同一轮中，同一位置的同一动作只报告一次。提问后等待正常工作中出现的 16 条新记录，复核后停手。[输入、实测与局限](watch.md#中文说明)

**从经验里调整选题。** 如果应用能在看到新答案前保存两份预测，可以把 `experience` 传给 `curiosity_next`、`curious-loop drive`、Python 或 Node.js。用 `curious-loop drive --learn-demo` 看模拟过程。[宿主示例](../examples/learning.py)负责记录回合、查询与后续样本。[记录格式和限制](learning.md#中文说明)中说明了如何避免重复记分。普通项目指令和文字笔记不会自动启用学习。不要让模型在已知答案后补写预测。

**自主选题。** [事件示例](../examples/notice.py)在收到 250 个不同任务的结果后决定是否提出问题。若有问题，再等 250 个新结果，复核一次就停。Python 用 `notice(rows, holdout)`，Node.js 用 `curiosityNotice({ rows, holdout }, executable)`。两批都必须是获准使用的分类记录。[输入格式、判断标准和局限](notice.md#中文说明)

**候选核验的输入。** 用[这份 JSON](../examples/drive.json)试跑。历史记录有主题、布尔条件、核实结果。候选只有主题、条件和查询成本，不可把答案放入条件。按时间顺序传入至多 512 条历史和 64 条候选。每个主题可用 1 至 8 个一致的布尔条件。成本与剩余预算以比特表示，是信息价值门槛，实际资源限制由宿主另行执行。

**输出。** 收到 `check` 时，按从零开始的编号查一条已授权记录，更新预算、移出已查候选并补充真实结果。收到 `stop` 就结束本轮。算法不会自行取证、保存记录或唤醒宿主。旧版的 `--remember` 只保留一个文字问题，不能替代这份结构化历史。资料可能进入宿主日志或模型上下文，请勿提交敏感内容。

**停用。** 先备份项目说明，再完整移除 `curious-loop:drive:start` 到 `curious-loop:drive:end` 两个注释之间的区块，包含首尾注释。移除其他可选规则时，将标记中的 `drive` 换成对应的 `notice`、`discover`、`resume`、`goals`、`watch`、`trail` 或 `gap`。进展模式的标记为 `progress`，移除 `goals` 时一起移除。校准说明的标记为 `calibrate`，移除 `trail` 时一起移除。若还注册了 MCP，请在宿主的服务器管理里停用它，最后重开会话。
