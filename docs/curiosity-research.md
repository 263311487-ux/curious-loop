# What counts as useful curiosity?

[中文笔记](#中文笔记) · [Project instructions](../curious/data/wonder.md) · [Weekly update and control](wonder.md)

While doing ordinary work, the agent picks one question that could change the deliverable and checks it against available evidence. [Cross-chat memory](remember.md) is **off by default**. It can bring one open question, its prediction and the observation that would overturn it into a new chat.

## Four ideas and their limits

- **Choose a question.** [Mazzaccara et al.][eig] rank questions by expected uncertainty reduction. Prefer a check that separates plausible explanations. Their game uses a closed set and yes/no answers. We have no calibrated score for open tasks. [Code][eig-code]
- **Test a prediction.** [WorldLLM][world] seeks observations its current hypotheses predict poorly, then revises them. The experiments used a simple text game. Directly rewarding learning progress sometimes produced too little signal to guide exploration. [Code][world-code]
- **Use the clue.** [Engländer et al.][notice] measure discovery, investigation and task success separately. They planted complete solutions. Everyday clues can be irrelevant or misleading.
- **Check what lasts.** [Amayuelas et al.][persist] propose that improved predictions should guide later actions beyond the context window. Recalling a saved prediction alone cannot establish learning.

## Related projects

[SuperSuperCandice/curiosity-loop][map] picks gaps in a knowledge map and flags entries over 60 days old for review. [florianmodel/curiosity][heart] lets an OpenClaw agent choose a topic during a heartbeat and record an outcome or a reason to stay quiet. [cognition-exoskeleton][semantic] uses semantic similarity to revive open questions. Here the trigger is the user's current task.

## A test that could fail

Blindly score repeated, matched tasks with and without the instructions, holding model, tools and budget fixed. Score five behaviors separately. Did the answer address an unprompted decision, use decisive evidence, revise only when warranted, respect an exact-output request, and revisit a prediction after restart only with relevant evidence? Vary the restart option independently. Count distracting follow-ups and missed corrections. If neither improves, report no demonstrated gain. The Chinese control also corrected the weekly update.

## 中文笔记

在[日常任务](wonder.md#中文上手)中，AI 自己选一个能改变交付结果的问题，用手头证据核对。[跨会话记忆](remember.md#中文说明)**默认关闭**。启用后可以带入一个未决问题、一条待检验的预测和能推翻它的条件。

- **选题。** [Mazzaccara 等][eig]用预期信息增益挑问题。可以优先核对能区分两种合理解释的事实。论文限定候选集和是非题，开放任务缺少可靠的量化分数。[代码][eig-code]
- **检验预测。** [WorldLLM][world]主动寻找当前假设难以预测的观察，再修正假设。实验限于简单文字游戏，直接用学习进步做奖励时曾因信号稀少而失效。[代码][world-code]
- **追查线索。** [Engländer 等][notice]分开衡量看见线索、采取调查行动和完成任务。实验预置了完整解答，日常线索也可能无关或误导。
- **检验持续性。** [Amayuelas 等][persist]提出，预测能力的改善应能跨越上下文窗口，影响后续行动。能复述旧预测还不足以证明发生了学习。

[SuperSuperCandice/curiosity-loop][map]从知识地图选题，标记超过 60 天没更新的条目供复核。[florianmodel/curiosity][heart]在 OpenClaw 定时唤醒时独立选题，记录行动或保持安静的理由。[cognition-exoskeleton][semantic]用语义相似度唤起未决问题。Curious Loop 把选题放在用户当下交代的工作里。

**如何验证。** 固定模型、工具和预算，重复运行相同任务，盲评启用和未启用说明的输出。分别检查是否选中用户没点名的关键问题、核对决定性证据、有依据才修正、按指定格式及时停止，以及重启后只在相关证据出现时复查。单独切换跨会话选项，统计多余追问和漏改次数。两项都没改善，就报告未证实增益。周报案例中，中文对照也修正了判断。

[eig]: https://arxiv.org/html/2406.17453v3
[eig-code]: https://github.com/dmazzaccara/LearningToAsk
[world]: https://arxiv.org/html/2506.06725v3
[world-code]: https://github.com/flowersteam/WorldLLM
[notice]: https://arxiv.org/html/2604.17609v1
[persist]: https://arxiv.org/html/2611.10501v1
[map]: https://github.com/SuperSuperCandice/curiosity-loop/blob/edcf6297b32b18e6c9842c7d687a4bf3cdd44905/skill.md#L96-L179
[heart]: https://github.com/florianmodel/curiosity/blob/8098f45dae2e8aa57c017d561a21d4e15f98326e/src/prompt.ts#L31-L41
[semantic]: https://github.com/valentiners/cognition-exoskeleton/blob/62b965f3f9642e637485fbd31efdb643ccf40c1c/voiceofsoul/curiosity.py#L193-L234
