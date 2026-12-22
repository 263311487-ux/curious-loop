# The score went up. Which tasks disappeared?

[Explore all 500 pairs](https://263311487-ux.github.io/curious-loop/paired.html) · [中文上手](#中文上手)

Two published GPT 5.2 runs scored 69.0% and 71.8% on SWE-bench Verified. The second solved 14 more tasks in total. Does that mean it kept all 345 original successes and added 14?

| On the same 500 tasks | B solved | B missed | Total |
| --- | ---: | ---: | ---: |
| A solved | 325 | **20** | 345 |
| A missed | **34** | 121 | 155 |
| Total | 359 | 141 | 500 |

**34 − 20 = 14** more successes, but **34 + 20 = 54** different outcomes. Six of twelve repositories have at least one task solved only by A. Seven have at least one solved only by B. A repository can be in both sets.

## Follow the unchanged score

Select **Inspect pytest**. Both runs solved 14 of its 19 tasks. They share only 13 successes. Open the two source files below and search for these IDs.

| Task | A | B |
| --- | --- | --- |
| `pytest-dev__pytest-6197` | Solved | Missed |
| `pytest-dev__pytest-5787` | Missed | Solved |

**Would these two changes repeat?** For a follow-up, run each task multiple times under both settings with the same evaluator, environment and budget. Include a task that both solved as a control. Record every attempt. If the direction varies within a setting, revise any explanation that depends on a consistent difference. No such reruns were performed here.

## Sources and limits

The example uses the [SWE-bench experiments archive](https://github.com/SWE-bench/experiments/tree/40f164d5b8f1d249bf95a6df8b74b577fd8e519d/evaluation/verified) at `40f164d5b8f1d249bf95a6df8b74b577fd8e519d`. Both entries specify `gpt-5.2-2025-12-11`, mini-SWE-agent 1.17.2 and one attempt. A and B denote comparison order.

| Record | Reasoning effort in metadata | Source files |
| --- | --- | --- |
| A · GPT 5.2 (2025-12-11) | Unspecified | [Outcomes](https://github.com/SWE-bench/experiments/blob/40f164d5b8f1d249bf95a6df8b74b577fd8e519d/evaluation/verified/20251211_mini-v1.17.2_gpt-5.2-2025-12-11/per_instance_details.json) · [Metadata](https://github.com/SWE-bench/experiments/blob/40f164d5b8f1d249bf95a6df8b74b577fd8e519d/evaluation/verified/20251211_mini-v1.17.2_gpt-5.2-2025-12-11/metadata.yaml) |
| B · GPT 5.2 (2025-12-11) (high) | high | [Outcomes](https://github.com/SWE-bench/experiments/blob/40f164d5b8f1d249bf95a6df8b74b577fd8e519d/evaluation/verified/20251211_mini-v1.17.2_gpt-5.2-2025-12-11-high/per_instance_details.json) · [Metadata](https://github.com/SWE-bench/experiments/blob/40f164d5b8f1d249bf95a6df8b74b577fd8e519d/evaluation/verified/20251211_mini-v1.17.2_gpt-5.2-2025-12-11-high/metadata.yaml) |

We compared existing results. We did not rerun the models. “Verified” names the benchmark split. Neither the label nor a single pair of outcomes tells us what caused the difference. The files do not establish the effort setting of A or that other conditions were identical. Treat the task IDs as leads for replication. Avoid using these counts as a general model ranking.

The [derived CSV](../curious/data/swebench.csv) contains only task IDs, the repository prefix before the final numeric suffix and two binary outcomes from `resolved`. The task sets must match exactly. The [verification script](../tools/verify_paired.py) compares the original bytes against pinned SHA-256 digests, joins by ID, sorts by ID and checks every row against the distributed table. It does not run upstream code or write files.

## Reproduce

From a Python 3.10+ checkout, the following commands are offline. The first gives a short report and a follow-up. The second includes all changed IDs. The third creates a standalone page using the public example.

```sh
python -m curious paired --demo
python -m curious paired --csv curious/data/swebench.csv --json
python -m curious paired --html comparison.html
```

To check the sources independently, choose one command below. The first downloads the two pinned JSON files from the GitHub API. The second accepts local copies in A, B order with their original bytes intact.

```sh
python -m tools.verify_paired
python -m tools.verify_paired --files run-a.json run-b.json
```

## Try your own runs

Prepare one UTF-8 CSV containing the same tasks scored twice. Check the IDs in both original runs before joining. A missing observation must never become a zero. The page and CLI cannot detect a task omitted from the paired file. Use `group` to mark a repository, test suite or category. Use one constant group if you have no categories.

```csv
task,group,before,after
issue-1,parser,1,0
issue-2,parser,0,1
issue-3,docs,1,1
issue-4,docs,0,0
```

Paste these rows under **Try your own CSV** or open a local file. In the terminal use `python -m curious paired --csv pairs.csv --json`. The four rows give two successes in each run, with one loss and one gain in the parser group. For a control, set every `after` equal to its `before`. The score stays the same and the change list becomes empty.

- Use the exact header above. Each row needs a globally unique task ID, a group, and two values of `0` (missed) or `1` (solved). IDs and groups are case-sensitive and must have 1–120 printable characters after trimming outer spaces. Maximum 1 MiB, 10,000 tasks, 100 groups.
- With `--json` the CLI returns an array with one record. `[0].comparison.groups` holds the group counts. `[0].comparison.changes` contains every flip in input order. A lost task contradicts full retention (`counterexample`). Without losses, retention is `measured` if A solved any task, otherwise `inconclusive`.
- The follow-up prioritizes groups with equal scores and changed outcomes. It picks the one with the most changes, breaking ties by group name, then shows the first loss and gain in file order. If no such group exists, it checks the group with the most losses. No model selects the question.
- The page computes locally and makes no model calls. **Preview a question for your agent** includes counts, the chosen group and up to two task IDs. Inspect the text before sharing it. The page never sends it to an agent. The CLI prints results without creating a notebook.

## 中文上手

[打开逐题对比](https://263311487-ux.github.io/curious-loop/paired.html?lang=zh)，点「查看 pytest 的变化」。两次都解出了 19 题中的 14 题，只有 13 题是共同解出的。A 解出了 `pytest-dev__pytest-6197`，B 没解出。另一题 `pytest-dev__pytest-5787` 刚好相反。可以展开「预览给 AI 的追问」，检查其中的统计、组名和任务编号后再决定是否复制。

完整的 500 题里，两边都解出 325 题，都没解出 121 题。仅 A 解出 20 题，仅 B 解出 34 题。相减是净增 14 题，相加是 54 题结果不同。工具会优先寻找总分没变、实际结果却变了的组，按变化数从多到少选择，同分按组名排序。没有这类组时，会优先看丢题最多的组。

这是对[两份公开记录](#sources-and-limits)的复算。它们使用同一模型标识和相同版本的 mini-SWE-agent，每题各尝试一次。只有 B 明确标注了 high，A 的推理强度未注明。我们没有重跑模型，也无法根据这一对结果推断变化原因。可以在相同环境和预算下重复测这两题，另选一道双方都解出的题作对照。

想试自己的结果，点「用自己的 CSV 试试」，选择本地文件或粘贴[四列数据](#try-your-own-runs)。`before` 对应 A，`after` 对应 B，1 表示解出，0 表示未解。先核对两份原始记录的任务 ID 集合完全相同，再按 ID 合并。缺失记录不能补零。每个任务 ID 在整张表内必须唯一，每行要有分组。上限为 1 MiB、10,000 题和 100 组。浏览器在本机计算，不会上传表格。

在仓库运行 `python -m curious paired --demo` 可离线复现。用 `python -m curious paired --csv pairs.csv --json` 读取自己的配对表。需要核对原始数据时，运行 `python -m tools.verify_paired`，它会从 GitHub 获取固定版本的两份 JSON，校验文件、配对并逐行比对。已有本地副本时可用 `--files run-a.json run-b.json` 离线核验。
