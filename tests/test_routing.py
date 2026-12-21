"""Paired CLI checks for explicit hashtag routing across two files.

The target is the line carrying the seed's tag. This measures whether a vote
changes the order of open questions, not the quality of the questions.
"""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from test_cli import call


# Seed question, expected one-based line in next.md, three competing questions.
CASES = (
    ("#latency Do thumbnails delay the first frame?", 2, (
        "#layout Do captions wrap on a narrow screen?",
        "#latency Does preloading cut the wait for playback?",
        "#storage Do old previews expire overnight?",
    )),
    ("#错题 合并班级后会漏掉旧记录吗？", 3, (
        "#排课 调课会保留原教室吗？",
        "#签到 请假学生会被算作缺勤吗？",
        "#错题 复习列表会收录第二次答错的题吗？",
    )),
    ("#budget Does the estimate include weekend shifts?", 1, (
        "#budget Will a second venue push spending over the cap?",
        "#travel Can the last bus serve both venues?",
        "#sound Will the back row hear the speaker?",
    )),
    ("#字幕 自动换行会分开人名吗？", 2, (
        "#音量 片尾是否比正片响？",
        "#字幕 两倍速播放时对白还同步吗？",
        "#画质 暗场出现了多少色块？",
    )),
    ("#access Can a keyboard user open the map?", 1, (
        "#access Does the screen reader announce a new stop?",
        "#fares Are return tickets cheaper than two singles?",
        "#routes Does the detour still pass the library?",
    )),
    ("#库存 展品归还后会自动入库吗？", 3, (
        "#导览 闭馆后还能听到讲解吗？",
        "#照明 午后玻璃上有反光吗？",
        "#库存 两个展厅借用同一件展品时会重复计数吗？",
    )),
    ("#search Can readers find titles with an apostrophe?", 2, (
        "#loans Do renewals change the return date?",
        "#search Are pen names indexed alongside legal names?",
        "#printing Can the receipt fit on one page?",
    )),
    ("#耗电 待机一晚损失多少电量？", 1, (
        "#耗电 开启定位会缩短多少续航时间？",
        "#图标 深色模式下能看清路标吗？",
        "#通知 静音时仍会振动吗？",
    )),
    ("#retention Do new members come back the next day?", 3, (
        "#checkout Can a guest use a voucher?",
        "#pricing Does the annual plan include tax?",
        "#retention Are readers still active a month after joining?",
    )),
    ("#时区 出发时间会随手机设置改变吗？", 2, (
        "#座位 车厢变化后还能连座吗？",
        "#时区 跨日航班的抵达日期按当地时间显示吗？",
        "#餐食 临时改签是否保留原餐单？",
    )),
)


class TestRouting(TestCase):
    def cli(self, *args):
        code, out, err = call(*args, "--json")
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def first(self, seed, questions, outcome):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            old, new = root / "seed.md", root / "next.md"
            old.write_text(f"- [ ] {seed}\n", encoding="utf8")
            new.write_text("".join(f"- [ ] {q}\n" for q in questions), encoding="utf8")
            memory = ("--memory", root / "memory")
            lead, = self.cli("run", "--notes", old, *memory)
            self.cli("record", lead["id"], *memory, "--result", "Reviewed",
                     "--evidence", "seed.md:1", "--outcome", outcome)
            rows = self.cli("run", "--notes", new, *memory, "--limit", 3)
            self.assertCountEqual([r["observation"] for r in rows], questions)
            return rows[0]["source"]

    def test_one_vote_across_files(self):
        for seed, target, questions in CASES:
            tag = seed.split()[0]
            with self.subTest(tag=tag):
                self.assertEqual(questions[target - 1].split()[0], tag)
                self.assertEqual(self.first(seed, questions, "unclear"), "next.md:1")
                self.assertEqual(self.first(seed, questions, "useful"), f"next.md:{target}")
