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
                tool, = (await client.list_tools()).tools
                self.assertEqual(tool.name, "curiosity_next")
                self.assertTrue(tool.annotations.read_only_hint)
                self.assertFalse(tool.annotations.open_world_hint)
                self.assertEqual(set(tool.input_schema["properties"]), set(inputs) | {"budget"})

                for options, action in (({}, "check"), ({"budget": 0}, "stop")):
                    args = inputs | options
                    reply = await client.call_tool(tool.name, args)
                    self.assertFalse(reply.is_error, reply)
                    self.assertEqual(reply.structured_content["action"], action)
                    self.assertEqual(reply.structured_content, decide(**args))

                for invalid in (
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
