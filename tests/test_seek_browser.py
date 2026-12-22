"""Replay adaptive metric selection with both the offline browser core and Python."""

import json
from pathlib import Path
import shutil
import subprocess
from unittest import TestCase, skipUnless

from curious import holdout, seek


SAMPLES = json.loads(Path("curious/data/seek.json").read_text(encoding="utf8"))


def browser(method, cases):
    script = """
const api = require('./curious/seek/seek-core.js')
const [method, cases] = JSON.parse(require('node:fs').readFileSync(0, 'utf8'))
if (method === 'sample') {
  for (const args of cases) {
    const copy = api.sample(...args)
    copy.csv = 'edited'
    copy.proposal.hypotheses[0].prediction.close_s = 'edited'
  }
}
console.log(JSON.stringify(cases.map(args => api[method](...args))))
"""
    output = subprocess.check_output(["node", "-e", script], input=json.dumps([method, cases]),
                                     encoding="utf8", timeout=20)
    return json.loads(output)


def synthetic(csv, predictions):
    columns = holdout.Table(csv).columns
    hypotheses = [{"name": f"Case {i}", "prediction": dict(zip(columns, signs.split(), strict=True))}
                  for i, signs in enumerate(predictions)]
    proposal = dict(SAMPLES["en"]["proposal"], left="A", right="B", hypotheses=hypotheses)
    return {"csv": csv, "proposal": proposal}


@skipUnless(shutil.which("node"), "Node is optional for browser parity checks")
class SeekBrowser(TestCase):
    def compare(self, cases):
        replies = browser("run", cases)
        for index, (args, actual) in enumerate(zip(cases, replies, strict=True)):
            sample, *options = args
            with self.subTest(index=index, options=options):
                expected = seek.plan(sample["proposal"], holdout.Table(sample["csv"]), *options)
                self.assertEqual(actual, expected)
        return replies

    def test_samples_are_independent_deep_copies(self):
        self.assertEqual(browser("sample", [[], ["en"], ["zh"]]),
                         [SAMPLES["en"], SAMPLES["en"], SAMPLES["zh"]])

    def test_both_languages_and_tables_at_each_budget_and_preference(self):
        cases = [[dict(sample, csv=sample[source]), budget, prefer]
                 for sample in SAMPLES.values() for source in ("csv", "alternative", "unexpected")
                 for budget in range(4) for prefer in ("", "first_text_s", "close_s", "corrections")]
        for (sample, budget, prefer), result in zip(cases, self.compare(cases), strict=True):
            alternative = sample["csv"] == sample["alternative"]
            with self.subTest(question=sample["proposal"]["question"], alternative=alternative,
                              budget=budget, prefer=prefer):
                order = ["close_s", "corrections"]
                if prefer == "corrections":
                    order.reverse()
                choices = [{"metric": name, "score": 5} for name in order]
                choices.append({"metric": "first_text_s", "score": 0})
                steps = result["steps"]
                self.assertEqual(steps[0]["choices"] if steps else result["nextChoices"], choices)
                needed = 2 if alternative or prefer == "corrections" else 1
                self.assertEqual([step["metric"] for step in steps], order[:min(needed, budget)])
                if budget < needed:
                    self.assertEqual(result["stop"], "budget")
                    self.assertTrue(result["nextChoices"])
                else:
                    self.assertEqual(result["stop"], "isolated")
                    self.assertEqual(result["remaining"], [1] if alternative else [3])
                    self.assertEqual(result["nextChoices"], [])

    def test_audit_checks_all_unused_metrics_even_after_a_contradiction(self):
        samples = [dict(sample, csv=sample[source]) for sample in SAMPLES.values()
                   for source in ("csv", "unexpected")]
        plans = self.compare([[sample] for sample in samples])
        cases = list(zip(samples, plans, strict=True))
        for (sample, plan), actual in zip(cases, browser("audit", cases), strict=True):
            unexpected = sample["csv"] == sample["unexpected"]
            with self.subTest(question=sample["proposal"]["question"], unexpected=unexpected):
                self.assertEqual(plan["remaining"], [3])
                self.assertEqual(actual, seek.audit(sample["proposal"], holdout.Table(sample["csv"]), plan))
                steps = actual["steps"]
                self.assertEqual([s["metric"] for s in steps], ["first_text_s", "corrections"])
                remaining = [] if unexpected else [3]
                self.assertEqual([s["after"] for s in steps], [remaining, remaining])
                self.assertEqual(actual["remaining"], remaining)
                for step in steps:
                    self.assertNotIn("choices", step)

    def test_rerank_until_third_comparison_with_exact_means(self):
        # Each of three rivals disagrees with the first on exactly one metric.
        sample = synthetic(
            "group,z,b,a,x,y\nA,.1,1,-.5,0,0\nA,.2,1.000000000000000001,0,0,0\n"
            "B,.15,1,-.1,0,0\nB,.15,1,-.2,0,0\nB,.15,1,-.2,0,0",
            ["eq gt lt eq eq", "gt gt lt eq eq", "eq lt lt eq eq", "eq gt eq eq eq"])
        full, limited, preferred = self.compare([[sample], [sample, 2], [sample, 3, "y"]])
        steps = full["steps"]
        self.assertEqual([step["metric"] for step in steps], ["z", "b", "a"])
        self.assertEqual([step["after"] for step in steps], [[0, 2, 3], [0, 3], [0]])
        self.assertEqual([step["choices"][0]["score"] for step in steps], [3, 2, 1])
        self.assertEqual([(s["observed"], s["leftMean"], s["rightMean"]) for s in steps],
                         [("eq", "0.15", "0.15"), ("gt", "1.0000000000000000005", "1"),
                          ("lt", "-0.25", "-1/6")])
        self.assertEqual(limited, {"steps": steps[:2], "remaining": [0, 3], "stop": "budget",
                                   "nextChoices": steps[2]["choices"]})
        self.assertEqual([step["metric"] for step in preferred["steps"]], ["z", "b", "a"])

    def test_first_result_changes_which_metric_is_worth_checking_next(self):
        # The initial split is 2:2. Only one of the other two metrics
        # separates each surviving pair, and the pairs need different metrics.
        hypotheses = ["lt lt lt", "lt gt lt", "gt lt lt", "gt lt gt"]
        cases = [[synthetic(f"group,x,y,z\nA,{x},1,1\nA,{x},1,1\nB,2,2,2\nB,2,2,2",
                            hypotheses)] for x in (1, 3)]
        low, high = self.compare(cases)
        self.assertEqual(low["steps"][0]["choices"], high["steps"][0]["choices"])
        self.assertEqual([s["metric"] for s in low["steps"]], ["x", "y"])
        self.assertEqual([s["metric"] for s in high["steps"]], ["x", "z"])
        self.assertEqual((low["remaining"], high["remaining"]), ([0], [2]))

    def test_terminal_states_take_precedence_over_budget(self):
        csv = "group,x,y\nA,1,2\nA,2,4\nB,1,3\nB,2,3"
        cases = [[synthetic(csv, predictions), budget] for predictions, budget in (
            (["gt lt", "lt lt"], 1),
            (["eq lt", "eq lt", "gt lt"], 1),
            (["eq lt", "eq lt"], 0),
            (["eq lt", "lt lt"], 1),
        )]
        results = self.compare(cases)
        self.assertEqual([(r["stop"], r["remaining"], len(r["steps"])) for r in results],
                         [("contradiction", [], 1), ("indistinguishable", [0, 1], 1),
                          ("indistinguishable", [0, 1], 0), ("isolated", [0], 1)])
        for result in results:
            self.assertEqual(result["nextChoices"], [])
