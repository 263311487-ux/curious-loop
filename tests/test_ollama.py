"""Exercise the local model adapter without a running server or model."""

from http.client import BadStatusLine
import json
from unittest import TestCase
from unittest.mock import MagicMock, patch

from curious import ollama


LOCAL = {"details": {"format": "gguf"}}
PROMPT = "Sample note: 种子需要光照吗？"
MODEL = "sample/qwen3:4b-q4_K_M"


def response(data, status=200):
    reply = MagicMock(status=status)
    reply.__enter__.return_value = reply
    reply.read.return_value = data if isinstance(data, bytes) else json.dumps(data).encode()
    return reply


class TestOllama(TestCase):
    def setUp(self):
        connection = patch("curious.ollama.HTTPConnection", autospec=True)
        self.client = connection.start()
        self.addCleanup(connection.stop)
        self.conn = self.client.return_value

    def test_prompt_only_sent_to_generation_on_loopback(self):
        answer = '{"question":"Do seeds need light?"}'
        replies = [response(LOCAL), response({"done": True, "thinking": "ignored", "response": answer})]
        self.conn.getresponse.side_effect = replies
        self.assertEqual(ollama.propose(PROMPT, MODEL), answer)
        self.assertEqual(self.client.call_count, 2)
        for call in self.client.call_args_list:
            self.assertEqual(call.args, ("127.0.0.1", 11434))
            self.assertGreater(call.kwargs["timeout"], 0)
        show, generate = self.conn.request.call_args_list
        self.assertEqual(show.args[:2], ("POST", "/api/show"))
        self.assertEqual(json.loads(show.args[2]), {"model": MODEL})
        self.assertEqual(generate.args[:2], ("POST", "/api/generate"))
        self.assertEqual(generate.args[3]["Content-Type"], "application/json")
        data = json.loads(generate.args[2])
        self.assertEqual(data["prompt"], PROMPT)
        self.assertEqual(data["model"], MODEL)
        self.assertEqual(data["format"], "json")
        self.assertIs(data["stream"], False)
        self.assertIs(data["think"], False)
        self.assertIs(data["truncate"], False)
        self.assertLessEqual(data["options"]["temperature"], 0.3)
        self.assertGreater(data["options"]["num_predict"], 0)
        for reply in replies:
            reply.read.assert_called_once_with(1024 * 1024 + 1)
        self.assertEqual(self.conn.close.call_count, 2)

    def test_requires_explicit_local_name_before_connecting(self):
        for model in (None, "", " ", "../model", "http://example.org", "x" * 129,
                      "qwen:cloud", "gpt-oss:120b-cloud", "model-CLOUD:latest"):
            with self.subTest(model=model), self.assertRaises(ValueError):
                ollama.propose(PROMPT, model)
        self.client.assert_not_called()

    def test_invalid_and_oversized_prompts_never_sent(self):
        for prompt in (None, " ", "\ud800", "中" * 24000, "x" * 65536, "x" * 65537):
            with self.assertRaises(ValueError):
                ollama.propose(prompt, MODEL)
        self.client.assert_not_called()

    def test_no_prompt_sent_for_unknown_or_remote_alias(self):
        for data in ({}, {"details": {}}, {**LOCAL, "remote_host": "example.org"},
                     {**LOCAL, "remote_model": "other"}):
            self.conn.reset_mock()
            self.conn.getresponse.return_value = response(data)
            with self.subTest(data=data), self.assertRaises(ValueError):
                ollama.propose(PROMPT, MODEL)
            self.conn.request.assert_called_once()
            self.assertEqual(json.loads(self.conn.request.call_args.args[2]), {"model": MODEL})

    def test_no_redirect_no_model_pull_no_server_error_echo(self):
        for status in (307, 404, 500):
            reply = response({"error": PROMPT}, status)
            self.conn.reset_mock()
            self.conn.getresponse.return_value = reply
            with self.subTest(status=status), self.assertRaises(ValueError) as error:
                ollama.propose(PROMPT, MODEL)
            self.assertNotIn(PROMPT, str(error.exception))
            self.conn.request.assert_called_once()
            reply.read.assert_not_called()

    def test_invalid_and_truncated_responses_are_not_proposals(self):
        for data in (b"\xff", b"{", b"[" * 3000, b" " * (1024 * 1024 + 1),
                     [], {"error": PROMPT}, {"done": False, "response": PROMPT},
                     {"done": True, "done_reason": "length", "response": PROMPT},
                     {"done": True, "response": 42}, {"done": True, "response": ""}):
            self.conn.getresponse.side_effect = [response(LOCAL), response(data)]
            with self.assertRaises(ValueError) as error:
                ollama.propose(PROMPT, MODEL)
            self.assertNotIn(PROMPT, str(error.exception))

    def test_errors_sanitized_and_connection_closed(self):
        for failure in (TimeoutError, ConnectionRefusedError, BadStatusLine):
            self.conn.reset_mock()
            self.conn.getresponse.side_effect = [response(LOCAL), failure(PROMPT)]
            with self.subTest(failure=failure), self.assertRaisesRegex(ValueError, "Ollama") as error:
                ollama.propose(PROMPT, MODEL)
            self.assertNotIn(PROMPT, str(error.exception))
            self.assertTrue(error.exception.__suppress_context__)
            self.assertEqual(self.conn.close.call_count, 2)
