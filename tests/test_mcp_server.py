"""Check the optional MCP transport through an actual host-to-CLI stdio session."""

import asyncio
from importlib.util import find_spec
from pathlib import Path
import sys
from unittest import TestCase, skipUnless
from unittest.mock import patch

from curious.mcp_server import serve


class TestOptionalSDK(TestCase):
    def test_missing_sdk_explains_install(self):
        with patch.dict(sys.modules, {"mcp": None}):
            with self.assertRaisesRegex(ValueError, "mcp extra from the same trusted wheel or checkout"):
                serve()


@skipUnless(find_spec("mcp") and find_spec("mcp.server.mcpserver"), "requires the MCP 2.x extra")
class TestMCPServer(TestCase):
    def test_stdio_decisions_and_strict_inputs(self):
        asyncio.run(self.exchange())

    async def exchange(self):
        import anyio
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        from curious.drive import decide
        from curious.gap import gap
        from curious.notice import notice
        from curious.watch import simulated, watch

        server = StdioServerParameters(
            command=sys.executable,
            args=["-B", "-X", "utf8", "-m", "curious", "mcp"],
            cwd=Path(__file__).resolve().parents[1],
        )
        history = [
            {"topic": "delay", "context": {"rain": flag, "holiday": flag}, "outcome": flag}
            for flag in (True, False)
        ] * 3
        check = {"topic": "delay", "context": {"rain": True, "holiday": False}, "cost": 0.04}
        inputs = {"observations": history, "candidates": [check]}
        with anyio.fail_after(30):
            async with stdio_client(server) as streams, ClientSession(*streams) as client:
                await client.initialize()
                tools = {t.name: t for t in (await client.list_tools()).tools}
                self.assertEqual(set(tools), {"curiosity_next", "curiosity_notice", "curiosity_watch",
                                              "curiosity_gap", "curiosity_trail", "curiosity_goals",
                                              "curiosity_resume", "curiosity_discover"})
                tool = tools["curiosity_next"]
                self.assertEqual(tool.name, "curiosity_next")
                self.assertTrue(tool.annotations.read_only_hint)
                self.assertFalse(tool.annotations.open_world_hint)
                self.assertEqual(set(tool.input_schema["properties"]), set(inputs) | {"budget", "experience"})

                for options, action in (({}, "check"), ({"budget": 0}, "stop")):
                    args = inputs | options
                    reply = await client.call_tool(tool.name, args)
                    self.assertFalse(reply.is_error, reply)
                    self.assertEqual(reply.structured_content["action"], action)
                    self.assertEqual(reply.structured_content, decide(**args))

                sample = dict(id="new", before=0.5, after=0.9, outcome=False)
                lesson = dict(round=1, topic="delay", check_id="original", samples=[sample])
                experience = dict(round=2, lessons=[lesson])
                request = inputs | dict(experience=experience, candidates=[check, check | {"topic": "new_topic"}])
                learned = await client.call_tool(tool.name, request)
                self.assertFalse(learned.is_error, learned)
                self.assertEqual(learned.structured_content, decide(**request))
                self.assertEqual(learned.structured_content["index"], 1)
                for invalid in (
                    {"experience": None},
                    {"experience": "{}"},
                    {"experience": dict(experience, round=True)},
                    {"experience": dict(experience, round=1)},
                    {"experience": dict(experience, score=0.2)},
                    {"experience": dict(experience, lessons=[dict(lesson, samples=[dict(sample, before=True)])])},
                    {"experience": dict(experience, lessons=[dict(lesson, samples=[dict(sample, outcome=0)])])},
                    {"candidates": [check | {"outcome": False}]},
                    {"candidates": [{"topic": "delay", "context": check["context"]}]},
                    {"candidates": [check | {"cost": True}]},
                    {"candidates": [check | {"cost": 0}]},
                    {"observations": "[]"},
                    {"outcome": True},
                    {"observations": [history[0] | {"outcome": "false"}]},
                    {"observations": [history[0] | {"context": {"rain": 1, "holiday": True}}]},
                    {"budget": "0.5"},
                ):
                    with self.subTest(invalid=invalid):
                        result = await client.call_tool(tool.name, inputs | invalid)
                        self.assertTrue(result.is_error)

                tool = tools["curiosity_notice"]
                self.assertTrue(tool.annotations.read_only_hint)
                self.assertFalse(tool.annotations.open_world_hint)
                self.assertEqual(set(tool.input_schema["properties"]), {"rows", "holdout"})
                rows = [dict(a=str(i // 30), b=str(int(i % 30 < (25 if i >= 30 else 5))))
                        for i in range(60)]
                for args in (dict(rows=[]), dict(rows=rows), dict(rows=rows, holdout=rows[::-1])):
                    reply = await client.call_tool(tool.name, args)
                    self.assertFalse(reply.is_error, reply)
                    self.assertEqual(reply.structured_content, notice(**args))
                for args in (dict(rows="[]"), dict(rows=[], holdout=None), dict(rows=[], budget=1),
                             dict(rows=[dict(a="yes", b=1)]), dict(rows=rows, holdout="[]"),
                             dict(rows=[dict(a="yes", b=True)]), dict(rows=rows, holdout=[{"x": "1"}])):
                    with self.subTest(args=args):
                        self.assertTrue((await client.call_tool(tool.name, args)).is_error)

                tool = tools["curiosity_watch"]
                self.assertTrue(tool.annotations.read_only_hint)
                self.assertFalse(tool.annotations.open_world_hint)
                self.assertEqual(set(tool.input_schema["properties"]), {"events"})
                for events in ([], simulated("burst")[:96], simulated("shift"), simulated("burst")):
                    reply = await client.call_tool(tool.name, {"events": events})
                    self.assertFalse(reply.is_error, reply)
                    self.assertEqual(reply.structured_content, watch(events))
                for args in (dict(events="[]"), dict(events=[], budget=1),
                             dict(events=[dict(id="e", facts=dict(a=1))]),
                             dict(events=[dict(id="e", facts=dict(a=True), outcome=False)])):
                    self.assertTrue((await client.call_tool(tool.name, args)).is_error)

                tool = tools["curiosity_gap"]
                self.assertTrue(tool.annotations.read_only_hint)
                self.assertFalse(tool.annotations.open_world_hint)
                self.assertEqual(set(tool.input_schema["properties"]), {"records", "experience"})
                history = [dict(id=f"job_{i}", conditions=dict(cache=x, batch=x), results=dict(fast=x))
                           for i, x in enumerate([True, False] * 8)]
                for records, action in (([], "stop"), (history, "propose")):
                    reply = await client.call_tool(tool.name, {"records": records})
                    self.assertFalse(reply.is_error, reply)
                    self.assertEqual(reply.structured_content, gap(records))
                    self.assertEqual(reply.structured_content["action"], action)
                lessons = [dict(round=i, topic="fast", check_id=f"checked_{i}",
                                samples=[dict(id=f"fresh_{i}", before=0.5, after=0.9, outcome=False)])
                           for i in (1, 2)]
                experience = dict(round=3, lessons=lessons)
                reply = await client.call_tool(tool.name, dict(records=history, experience=experience))
                self.assertFalse(reply.is_error, reply)
                self.assertEqual(reply.structured_content, gap(history, experience=experience))
                self.assertEqual(reply.structured_content["action"], "stop")
                self.assertEqual(reply.structured_content["reason"], "no_progress")
                bad_sample = dict(lessons[0]["samples"][0], outcome=0)
                for invalid in (None, "{}", dict(experience, round="3"), dict(experience, extra=True),
                                dict(experience, lessons=[dict(lessons[0], samples=[bad_sample])])):
                    with self.subTest(experience=invalid):
                        reply = await client.call_tool(tool.name, dict(records=history, experience=invalid))
                        self.assertTrue(reply.is_error)
                row = history[0]
                for args in (dict(records="[]"), dict(records=[], target="fast"),
                             dict(records=[], candidates=[]), dict(records=[row | dict(extra=True)]),
                             dict(records=[row | dict(conditions=dict(cache=1))]),
                             dict(records=[row | dict(results=dict(fast="false"))]),
                             dict(records=[row | dict(results=dict(cache=True))])):
                    with self.subTest(args=args):
                        self.assertTrue((await client.call_tool(tool.name, args)).is_error)

                await self.check_trail(client, tools["curiosity_trail"], history)
                await self.check_calibration(client, tools["curiosity_trail"])
                await self.check_goals(client, tools["curiosity_goals"])
                await self.check_progress(client, tools["curiosity_goals"])
                await self.check_resume(client, tools["curiosity_resume"])
                await self.check_discover(client, tools["curiosity_discover"])

    async def check_discover(self, client, tool):
        from curious.discover import discover, simulated

        self.assertTrue(tool.annotations.read_only_hint)
        self.assertTrue(tool.annotations.idempotent_hint)
        self.assertFalse(tool.annotations.destructive_hint)
        self.assertFalse(tool.annotations.open_world_hint)
        self.assertEqual(set(tool.input_schema["properties"]), {"records", "budget", "answers"})
        self.assertEqual(tool.input_schema["required"], ["records"])
        rows = simulated()
        first = discover(rows)
        self.assertEqual(first["action"], "ask")
        answer = dict(id=first["id"], target=first["target"], value=True)
        for args in (dict(records=[]), dict(records=rows), dict(records=rows, budget=0),
                     dict(records=rows, answers=[answer]), dict(records=rows, answers=[], budget=8),
                     dict(records=rows, answers=[dict(answer, value=False)], budget=2), dict(records=rows)):
            reply = await client.call_tool(tool.name, args)
            self.assertFalse(reply.is_error, reply)
            self.assertEqual(reply.structured_content, discover(**args))

        row = dict(id="job", conditions=dict(cache=True), results=dict(fast=None))
        for invalid in (dict(records="[]"), dict(answers="[]"), dict(answers=None), dict(target="fast"),
                        dict(candidates=[]), dict(budget=None), dict(budget=True), dict(budget=9),
                        dict(budget=-1), dict(budget="1"), dict(budget=1.5), dict(unknown=False),
                        dict(records=[dict(row, extra=True)]), dict(records=[dict(row, conditions=dict(cache=None))]),
                        dict(records=[dict(row, results=dict(fast=1))]),
                        dict(records=[dict(row, results=dict(fast="null"))]),
                        dict(answers=[dict(answer, value=1)]), dict(answers=[dict(answer, value=None)]),
                        dict(answers=[dict(answer, extra=True)]), dict(answers=[answer], budget=0),
                        dict(answers=[dict(answer, id="wrong")]), dict(answers=[answer, answer], budget=2)):
            with self.subTest(invalid=invalid):
                reply = await client.call_tool(tool.name, {"records": rows, **invalid})
                self.assertTrue(reply.is_error)

        # Supplementary-plane letters use four UTF-8 bytes each.
        flags = {"\U00020000" * 63 + str(i): True for i in range(8)}
        results = {"\U00020001" * 63 + str(i): None for i in range(8)}
        large = [dict(id=f"job{i}", conditions=flags, results=results) for i in range(512)]
        reply = await client.call_tool(tool.name, dict(records=large))
        self.assertTrue(reply.is_error)
        self.assertIn("2 MiB", reply.content[0].text)

    async def check_resume(self, client, tool):
        from curious.resume import resume, simulated

        self.assertTrue(tool.annotations.read_only_hint)
        self.assertTrue(tool.annotations.idempotent_hint)
        self.assertFalse(tool.annotations.destructive_hint)
        self.assertFalse(tool.annotations.open_world_hint)
        self.assertEqual(set(tool.input_schema["properties"]), {"turns"})
        self.assertEqual(tool.input_schema["required"], ["turns"])
        turns = simulated("reverse")
        dismissed = simulated("dismiss")
        for history, actions in ((turns[:2], []), (turns[:3], ["ask"]), (turns[:3] + [turns[2]], []),
                                 (turns[:4], ["review"]), (dismissed[:4], ["dismissed"]), (dismissed, []),
                                 (turns[:6], ["ask"]), (turns, ["review"]), (turns[:3], ["ask"])):
            with self.subTest(size=len(history), actions=actions):
                reply = await client.call_tool(tool.name, dict(turns=history))
                self.assertFalse(reply.is_error, reply)
                self.assertEqual(reply.structured_content, resume(history))
                self.assertEqual([item["action"] for item in reply.structured_content["updates"]], actions)

        event = dict(id="a", facts=dict(first=True, second=False))
        first = dict(events=[event])
        for args in (dict(turns="[]"), dict(turns=[first], memory=None), dict(turns=[first], cost=0.05),
                     dict(turns=[{}]), dict(turns=[first] * 65), dict(turns=[dict(events=[event] * 513)]),
                     dict(turns=[dict(first, dismiss="first")]), dict(turns=[first, dict(dismiss=False)]),
                     dict(turns=[first, dict(dismiss="first", extra=0)]), dict(turns=[dict(events="[]")]),
                     dict(turns=[dict(events=[dict(event, outcome=True)])]),
                     dict(turns=[dict(events=[dict(event, facts=dict(first=1))])]),
                     dict(turns=[dict(events=[dict(event, facts=dict(first="false"))])])):
            with self.subTest(invalid=str(args)[:100]):
                self.assertTrue((await client.call_tool(tool.name, args)).is_error)

        # Replays can exceed the byte limit even with a single distinct event.
        large = dict(id="a", facts={"雨" * 64: True})
        reply = await client.call_tool(tool.name, dict(turns=[dict(events=[large] * 512)] * 20))
        self.assertTrue(reply.is_error)
        self.assertIn("2 MiB", reply.content[0].text)

    async def check_goals(self, client, tool):
        from curious.goals import goals, simulated

        self.assertTrue(tool.annotations.read_only_hint)
        self.assertTrue(tool.annotations.idempotent_hint)
        self.assertFalse(tool.annotations.destructive_hint)
        self.assertFalse(tool.annotations.open_world_hint)
        self.assertEqual(set(tool.input_schema["properties"]), {"events", "progress", "cost"})
        self.assertEqual(tool.input_schema["required"], ["events"])
        self.assertNotIn("default", tool.input_schema["properties"]["cost"])
        events = simulated("switch")
        for size in (0, 63, 64, 128, 192, 64):
            prefix = events[:size]
            reply = await client.call_tool(tool.name, dict(events=prefix))
            self.assertFalse(reply.is_error, reply)
            self.assertEqual(reply.structured_content, goals(prefix))
            if size == 128:
                actions = [(item["action"], item["at"]) for item in reply.structured_content["updates"]]
                self.assertEqual(actions, [("ask", 64), ("review", 128), ("ask", 128)])
        event = dict(id="a", facts=dict(first=True, second=False))
        for args in (dict(events="[]"), dict(events=[], target="second"), dict(events=[], candidates=[]),
                     dict(events=[dict(event, outcome=True)]), dict(events=[dict(event, facts=dict(first=0))]),
                     dict(events=[event, dict(event, facts=dict(first=False, second=True))]),
                     dict(events=[event] * 513)):
            with self.subTest(invalid=str(args)[:90]):
                self.assertTrue((await client.call_tool(tool.name, args)).is_error)

    async def check_progress(self, client, tool):
        from curious.goals import goals
        from curious.progress import simulated

        events = simulated("shift")
        for size, options in ((64, dict(progress=False)), (191, dict(progress=True)),
                              (192, dict(progress=True)), (256, dict(progress=True, cost=0.05)),
                              (320, dict(progress=True)), (320, dict(progress=True, cost=1)),
                              (320, dict(progress=True, cost=0.01))):
            with self.subTest(size=size, options=options):
                request = dict(events=events[:size], **options)
                result = await client.call_tool(tool.name, request)
                self.assertFalse(result.is_error, result)
                self.assertEqual(result.structured_content, goals(**request))
                self.assertEqual("profile" in result.structured_content, options["progress"])
                if size == 256:
                    updates = result.structured_content["updates"]
                    self.assertEqual([(u["action"], u["at"]) for u in updates],
                                     [("ask", 192), ("review", 256), ("ask", 256)])
        for options in (dict(progress=1), dict(progress=0), dict(progress="true"), dict(progress=None),
                        dict(cost=0.05), dict(progress=False, cost=0.05), dict(progress=True, cost=None),
                        dict(progress=True, cost=True), dict(progress=True, cost="0.05"),
                        dict(progress=True, cost=0.009), dict(progress=True, cost=1.1),
                        dict(progress=True, profile=[]), dict(progress=True, target="fast")):
            with self.subTest(options=options):
                result = await client.call_tool(tool.name, dict(events=[], **options))
                self.assertTrue(result.is_error, options)

    async def check_trail(self, client, tool, history):
        from curious.trail import trail

        self.assertTrue(tool.annotations.read_only_hint)
        self.assertTrue(tool.annotations.idempotent_hint)
        self.assertFalse(tool.annotations.open_world_hint)
        self.assertEqual(set(tool.input_schema["properties"]), {"turns"})
        first = dict(records=history)
        solo = dict(id="solo", conditions=dict(cache=True, batch=False), results=dict(fast=True))
        other = dict(id="other", conditions=dict(cache=False, batch=True), results=dict(fast=False))
        turns = [first, first, dict(records=[solo]), dict(records=[other])]
        dismissed = [first, dict(dismiss="fast")]
        for prefix, action in (([], "quiet"), (turns[:1], "ask"), (turns[:2], "quiet"),
                               (turns[:3], "follow"), (turns, "review"), (dismissed, "dismissed"),
                               (dismissed + turns[2:3], "quiet"), (turns[:1], "ask")):
            with self.subTest(action=action, length=len(prefix)):
                reply = await client.call_tool(tool.name, dict(turns=prefix))
                self.assertFalse(reply.is_error, reply)
                self.assertEqual(reply.structured_content, trail(prefix))
                self.assertEqual(reply.structured_content["action"], action)
                self.assertEqual(reply.structured_content["at"], len(prefix))
                if action == "review":
                    self.assertEqual(reply.structured_content["leader"], "cache")

        for args in (dict(turns="[]"), dict(turns=[], target="fast"), dict(turns=[{}]),
                     dict(turns=[first] * 65), dict(turns=[first] * 33),
                     dict(turns=[first, dict(first, dismiss="fast")]),
                     dict(turns=[first, dict(dismiss="fast", extra=True)]),
                     dict(turns=[first, dict(dismiss=False)]),
                     dict(turns=[dict(records=[dict(solo, extra=True)])]),
                     dict(turns=[dict(records=[dict(solo, conditions=dict(cache=1))])]),
                     dict(turns=[dict(records=[dict(solo, results=dict(fast="false"))])]),
                     dict(turns=[first, dict(records=[dict(solo, id=history[0]["id"])])])):
            with self.subTest(args=args):
                self.assertTrue((await client.call_tool(tool.name, args)).is_error)

    async def check_calibration(self, client, tool):
        from curious.calibration import example
        from curious.trail import trail

        # Each setting has 24 agreeing pairs and 8 disagreeing pairs.
        start, first, solo = example(24)
        past = start["calibration"]
        other = dict(id="other", conditions=dict(cache=False, batch=True), results=dict(fast=False))
        turns = [start, first, solo, dict(records=[other])]
        for n, action in enumerate(("quiet", "ask", "follow", "review"), 1):
            with self.subTest(calibration_turn=n):
                reply = await client.call_tool(tool.name, dict(turns=turns[:n]))
                self.assertFalse(reply.is_error, reply)
                self.assertEqual(reply.structured_content, trail(turns[:n]))
                self.assertEqual(reply.structured_content["action"], action)
                self.assertEqual(reply.structured_content["at"], n)
                if n == 1:
                    self.assertEqual(reply.structured_content["map"], [])
                if action == "review":
                    for item in reply.structured_content["map"][0]["comparisons"]:
                        self.assertAlmostEqual(item["p_true"], (26 if item["true"] else 10) / 36)

        uncertain = [*example(16), turns[-1]]
        reply = await client.call_tool(tool.name, dict(turns=uncertain))
        self.assertFalse(reply.is_error, reply)
        self.assertEqual(reply.structured_content, trail(uncertain))
        self.assertEqual(reply.structured_content["action"], "quiet")
        self.assertEqual(reply.structured_content["map"][0]["stage"], "review")

        for reason, invalid in (
            ("out of order", [first, start]),
            ("repeated calibration", [start, start]),
            ("reused ID", [start, first, dict(records=[past[0]])]),
            ("duplicate ID", [dict(calibration=[past[0], past[0]])]),
            ("different conditions", [dict(calibration=[past[0], past[64]])]),
            ("incomplete pair", [dict(calibration=past[:-1])]),
            ("mixed turn", [dict(start, records=[])]),
            ("unexpected key", [dict(start, target="fast")]),
            ("string", [dict(calibration="[]")]),
            ("missing conditions", [dict(calibration=[dict(id="a", results=dict(fast=True))])]),
            ("integer flag", [dict(calibration=[dict(past[0], results=dict(fast=1)), past[1]])]),
            ("extra field", [dict(calibration=[dict(past[0], extra=True), past[1]])]),
        ):
            with self.subTest(reason=reason):
                self.assertTrue((await client.call_tool(tool.name, dict(turns=invalid))).is_error)
