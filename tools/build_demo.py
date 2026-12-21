"""Generate the public journal with in-memory evidence from two fixed examples."""

import argparse
from html import escape
from pathlib import Path

from curious import engine, experiment, followup, journal, wander


ZH = [
    [
        "给每组相同权重，Atlas 还会领先吗？",
        "Atlas 总分第一。汇总两个难度组的成绩，Atlas 为 83%，Birch 为 37%。",
        "预测两个难度各占一半时，Atlas 仍会领先。",
        "Birch 在两个难度组都胜出。各占一半时排名反转，Birch 65%，Atlas 55%。",
        "真实用户会遇到怎样的难度分布？换一种配比再算一次。",
        "汇总试验", "两个组汇总后，Atlas 83%，Birch 37%。",
        "分组比较", "简单题 Birch 100% 对 Atlas 90%。难题 Birch 30% 对 Atlas 20%。",
        "均分权重", "取两组成功率的平均值，Birch 65%，Atlas 55%。",
    ], [
        "换一种相同的难度配比，Atlas 能反超吗？",
        "汇总分数由 Atlas 领先，但两个难度组都是 Birch 领先。",
        "除非某一组 Atlas 获胜或打平，否则 Birch 将保持领先。",
        "不能。在这组观测数据里，只要两者难度配比相同，Birch 就领先 10 个百分点。",
        "停止调整比例。决策前，用同一批新题复测。",
        "比较各组成功率", "简单题 10/10 减去 81/90，难题 27/90 减去 2/10，差距都是 10 个百分点。",
        "求差距的范围", "使用相同权重时，总差距是各组差距的加权平均值。某一组的差距小于零时可能反转，等于零时可能平局。",
        "检查样本量", "最小分组只有 10 次试验。这些界限只描述现有样本，仍存在抽样误差。",
    ], [
        "后台任务和温室种植中，“冷却”起着相同的作用吗？",
        "只有这两节都出现了 cooldown 一词。",
        "如果类比成立，调整冷却条件会让两边的结果朝相同的方向变化。",
        "两段文字用了同一个词。是否存在相同机制，仍待验证。",
        "各找一组改变冷却条件前后的数据。如果变化方向相反，就要重新审视这个类比。",
        None, "“较长的冷却间隔能错开密集的请求。”", None, "“经历热应激后，根系需要降温。”",
        "检验类比", "先分别定义这个词。若两个含义不同，就放弃这条联想。",
    ]
]


def build():
    csv = Path("examples/results.csv")
    notes = Path("examples/garden.md")
    rows = engine.select(experiment.discover(engine.read(csv), csv.name), 1)
    rows += engine.select([followup.investigate(rows[0])], 1)
    rows += engine.select(wander.discover(engine.read(notes), notes.name), 1)
    if len(rows) != 3 or rows[1]["bounds_pp"] != {"lower": "10", "upper": "10"}:
        raise ValueError("Unexpected example. Review the landing page before publishing.")
    html = journal.render(rows, [])
    for row, translations in zip(rows, ZH, strict=True):
        texts = [row[key] for key in ("question", "observation", "prediction", "evidence", "next")]
        for step in row["steps"]:
            texts.extend((step["label"], step["detail"]))
        for en, zh in zip(texts, translations, strict=True):
            if zh:
                html = html.replace(escape(en), f'<span lang="en">{escape(en)}</span><span lang="zh">{escape(zh)}</span>')
    return html.replace("<footer>", '<footer><a href="./index.html">← Curious Loop</a> · ')


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    target = Path("journal.html")
    if args.check:
        if target.read_text(encoding="utf8") != build():
            raise SystemExit("Sample journal is out of date")
    else:
        with target.open("x", encoding="utf8", newline="\n") as out:
            out.write(build())
