"""One discovery question with a frozen direction and a separate decision batch."""

import io
import json
from math import comb
from unittest import TestCase
from unittest.mock import patch

from curious import notice
from examples.notice import Observer, replay
from test_cli import call


def orders(*, crossed=False, by="carrier", reverse=False):
    rows = []
    for carrier, box in ((True, True), (False, False), (True, False), (False, True)):
        if not crossed:
            box = carrier
        risk = carrier if by == "carrier" else box
        for i in range(20):
            late = i < (16 if risk else 2)
            rows.append(dict(carrier="B" if carrier else "A", box="yes" if box else "no",
                             late="yes" if late ^ reverse else "no"))
    return rows


def plain(**options):
    return [{k: v for k, v in row.items() if k != "box"} for row in orders(**options)]


class Selection(TestCase):
    def test_small_exact_tail_including_both_endpoints(self):
        expected = 2 * (comb(5, 4) * comb(5, 1) + 1) / comb(10, 5)
        self.assertAlmostEqual(notice._fisher(10, 5, 5, 4), expected)
        self.assertAlmostEqual(notice._fisher(10, 5, 5, 1), expected)
        self.assertEqual(notice._fisher(10, 5, 0, 0), 1)
        self.assertGreater(notice._fisher(4096, 2048, 2048, 2047), 0)

    def test_question_is_locked_when_the_holdout_is_changed(self):
        rows = plain()
        original = notice.notice(rows)
        self.assertEqual(original["action"], "ask")
        self.assertEqual(original["discovery"]["match"], [32, 36])
        self.assertEqual(original["discovery"]["other"], [8, 44])
        for fresh, expected in ((plain(crossed=True)[::-1], "repeated"),
                                (plain(reverse=True), "not_repeated"),
                                ([dict(row, carrier="B") for row in rows], "not_repeated"),
                                ([dict(row, late="yes") for row in rows], "insufficient"),
                                ([], "insufficient"), (plain(), "insufficient")):
            with self.subTest(expected=expected):
                result = notice.notice(rows, fresh)
                self.assertEqual(result["verdict"], expected)
                self.assertEqual(result["action"], "review")
                self.assertEqual(original, {k: result[k] for k in original} | {"action": "ask"})

    def test_only_disagreements_decide_between_two_explanations(self):
        early = orders()
        discovery = notice.notice(early)
        self.assertEqual([g["field"] for g in discovery["groups"]], ["box", "carrier"])
        self.assertEqual(discovery["discovery"]["comparisons"], 3)
        self.assertEqual(discovery["target"]["field"], "late")
        for by in ("box", "carrier"):
            later = orders(crossed=True, by=by)
            result = notice.notice(early, later)
            self.assertEqual(result["question"], discovery["question"])
            self.assertEqual(result["verdict"], "distinguished")
            self.assertEqual(result["favored"]["field"], by)
            self.assertEqual(sorted([result["review"]["match"], result["review"]["other"]]),
                             [[2, 20], [16, 20]])
            self.assertEqual(notice.notice(early, later[:-1])["verdict"], "insufficient")
            self.assertEqual(notice.notice(early, early[::-1])["reason"], "small_groups")
            for row in later:
                row["late"] = "no"
            self.assertEqual(notice.notice(early, later)["reason"], "unresolved")

    def test_reversed_encoding_and_negative_association(self):
        def flip(rows):
            return [row | dict(carrier="A" if row["carrier"] == "B" else "B") for row in rows]

        result = notice.notice(flip(orders(reverse=True)), flip(orders(crossed=True, reverse=True)))
        self.assertEqual(result["favored"], dict(field="carrier", value="B", equals=False))
        self.assertLess(result["discovery"]["gap"], 0)
        self.assertGreater(result["review"]["gap"], 0)

    def test_no_fallback_to_a_second_pattern(self):
        early = [row | dict(second=str(i % 2), third=str((i % 2) ^ (i % 5 == 0)))
                 for i, row in enumerate(plain())]
        later = [row | dict(second=str(i % 2), third=str(i % 2))
                 for i, row in enumerate(plain(reverse=True))]
        self.assertEqual(notice.notice(early, later)["verdict"], "not_repeated")

    def test_no_questions_from_noise_ids_constants_duplicates_or_small_groups(self):
        for rows in ([], plain()[:39], [dict(k=str(i), k2="constant") for i in range(80)],
                     [dict(x=str(i % 2), y=str(i % 4 < 2)) for i in range(80)],
                     [dict(x=str(i % 2), y=str(1 - i % 2)) for i in range(80)],
                     [dict(x=str(i < 19), y=str(i < 25)) for i in range(80)]):
            self.assertEqual(notice.notice(rows)["action"], "stop")

    def test_field_order_and_row_order_do_not_matter(self):
        rows = [dict(reversed(tuple(row.items()))) for row in reversed(orders())]
        self.assertEqual(notice.notice(orders()), notice.notice(rows))

    def test_asymmetric_gaps_are_oriented_by_margins_before_field_names(self):
        for label in ("a", "z"):
            rows = [{label: str(int(i < 19 or i == 201)), "mid": str(int(i < 200))}
                    for i in range(400)]
            result = notice.notice(rows)
            self.assertEqual(result["action"], "ask")
            self.assertEqual(result["groups"][0]["field"], label)
            self.assertAlmostEqual(result["discovery"]["gap"], 19 / 20 - 181 / 380)

    def test_changed_categories_on_selected_fields_do_not_create_a_new_contrast(self):
        fresh = plain()
        fresh[0]["carrier"] = "C"
        self.assertEqual(notice.notice(plain(), fresh)["reason"], "new_categories")

    def test_multiplicity_can_suppress_a_single_apparent_pattern(self):
        rows = [dict(x=str(i // 40), y=str(int(i % 40 < (26 if i >= 40 else 14))))
                for i in range(80)]
        self.assertEqual(notice.notice(rows)["action"], "ask")
        many = [row | {f"k{j}": str((i >> j) & 1) for j in range(3)}
                for i, row in enumerate(rows)]
        self.assertEqual(notice.notice(many)["action"], "stop")


class Boundaries(TestCase):
    def test_validation(self):
        for bad in (None, {}, [{}], [dict(a="x")], [dict(a=True, b="no")], plain() + [dict(a="x", b="y")],
                    [dict(a="x", b="")], [dict(a="x", b="0" * 65)], [dict(a="x", b="a\nb")],
                    [{"../test": "x", "field": "y"}], [dict(a=" yes", b="no")],
                    [{str(i): "x" for i in range(17)}], plain() * 52):
            with self.assertRaises(ValueError):
                notice.notice(bad)
        with self.assertRaises(ValueError):
            notice.notice(plain(), orders())
        self.assertEqual(notice.notice([{"地区": "华北", "发货": "是"}])["action"], "stop")

    def test_cli_matches_library_and_validates_stdin(self):
        data = dict(rows=orders(), holdout=orders(crossed=True))
        with patch("sys.stdin", io.StringIO(json.dumps(data))):
            code, text, err = call("notice")
            self.assertEqual((code, err), (0, ""))
            self.assertEqual(json.loads(text), notice.notice(**data))
        for raw in ("[]", "{}", '{"rows":[],"rows":[]}', '{"rows":[],"holdout":null}',
                    '{"rows":[],"target":"a"}', "x" * (notice.MAX_BYTES + 1)):
            with patch("sys.stdin", io.StringIO(raw)):
                self.assertEqual(call("notice")[0], 2)

    def test_demo_and_preview(self):
        code, text, err = call("notice", "--demo")
        self.assertEqual((code, err), (0, ""))
        demo = json.loads(text)
        self.assertTrue(demo["simulated"])
        self.assertEqual(demo["favored"]["field"], "carrier")
        self.assertIn("curiosity_notice", call("enable", ".", "--notice", "--preview")[1])

    def test_events_stop_after_one_review_and_ignore_duplicate_ids(self):
        host = Observer(size=80)
        events = []
        for i, row in enumerate(orders() + orders(crossed=True) + plain()):
            message = host.on_result(i, row)
            self.assertIsNone(host.on_result(i, row))
            if message:
                events.append((i, message["action"]))
        self.assertEqual(events, [(79, "ask"), (159, "review")])
        self.assertTrue(host.done)
        self.assertEqual(len(host.seen), 160)

    def test_quiet_host_stops_after_first_batch(self):
        host = Observer(size=40)
        for i in range(40):
            result = host.on_result(i, dict(x="constant", y="also"))
        self.assertEqual(result["action"], "stop")
        self.assertTrue(host.done)
        self.assertIsNone(host.on_result(40, {}))

    def test_public_run_replay(self):
        first, later = replay()
        self.assertEqual(first["question"], later["question"])
        self.assertEqual(later["verdict"], "repeated")
        self.assertEqual(later["review"]["match"], [157, 171])
        self.assertEqual(later["review"]["other"], [12, 79])
