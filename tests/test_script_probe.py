"""Check the offline README inspector against the Python docs probe."""

import json
import shutil
import subprocess
import unittest

from curious.docs_probe import inspect_scripts
from test_docs_probe import MANIFEST


def inspect_in_node(cases):
    js = """
const {inspect} = require('./script-probe.js')
const cases = JSON.parse(require('node:fs').readFileSync(0, 'utf8'))
console.log(JSON.stringify(cases.map(args => {
  try { return inspect(...args) }
  catch (error) { return {error: error.message} }
})))
"""
    raw = subprocess.check_output(["node", "-e", js], input=json.dumps(cases),
                                  encoding="utf8", timeout=15)
    return json.loads(raw)


@unittest.skipUnless(shutil.which("node"), "Node is optional for browser checks")
class ScriptProbeTests(unittest.TestCase):
    def test_excerpt_needs_an_explicit_scripts_object(self):
        text = "A guide\n`npm run lint`"
        options = {"requireScripts": True}
        results = inspect_in_node([
            [text, '{"lint":"PRIVATE"}', language, options] for language in ("en", "zh")
        ] + [
            [text, '{}'],
            [text, '{"scripts":{}}', 'en', options],
            [text, '{"scripts":{"lint":"PRIVATE"}}', 'zh', options],
        ])
        for message in results[:2]:
            self.assertIn("scripts", message["error"])
        self.assertNotIn("PRIVATE", str(results))
        self.assertEqual(results[2], results[3])
        self.assertEqual(results[4], {"examples": [{"line": 2, "name": "lint"}], "scripts": ["lint"]})

    def compare(self, cases):
        results = inspect_in_node(cases)
        for (text, manifest), result in zip(cases, results, strict=True):
            with self.subTest(text=text[:80], manifest=manifest[:60]):
                examples, scripts = inspect_scripts(text, manifest)
                self.assertEqual(result, {
                    "examples": [{"name": key, "line": line} for key, line in examples.items()],
                    "scripts": scripts,
                })

    def test_first_locations_and_markdown_boundaries(self):
        self.compare([(text, MANIFEST) for text in [
            "\ufeff`npm run test` then `npm run docs`\n`npm run test`\n`npm run build`",
            "npm run plain\nTry `` npm run Test `` and `npm run buidl`.",
            "中文说明\r\n~~~shellsession extra\r\n$ npm run dev:ui\n~~~\n`npm run dev:ui`",
            "<!-- `npm run hidden` -->\n<!--\n`npm run ignored`\n-->\n\\`npm run escaped`",
            "~~~python\nnpm run ignored\n`npm run example`\n~~~\n~~~\nnpm run ignored\n~~~",
            "````bash\nnpm run test\n```\nnpm run build\n`````\nnpm run ignored",
            "~~~sh\ncdrom\n# cd somewhere\nnpm run test \\\nnpm run ignored\nnpm run docs\n~~~",
            "🚀\u2028`npm run build`\x85`npm run dev:ui`\x1c`npm run foo`",
            "No literal examples here.", "",
        ]])

    def test_skip_directory_changes_and_workspace_flags_but_keep_forwarding(self):
        cases = []
        for switch in ["cd web", "$ cd packages/web", "chdir ..", "pushd app", "popd",
                       "Set-Location web", "Push-Location web", "Pop-Location", "sl app",
                       "prepare && cd web", "prepare || cd web", "prepare; cd web"]:
            cases.append((f"~~~console\nnpm run root\n{switch}\n$ npm run dev\n~~~\n"
                          "~~~sh\nnpm run dev\n~~~", MANIFEST))
        for flags in ["--prefix /api", "-w", "--workspace web", "--if-present", "--global",
                      "--ws", "--if_present", "-wlib", "--location=project", "--workspaces",
                      "--prefix $DIR", "-w && echo hi", "--workspace lib | cat", "--global; echo"]:
            cases.append((f"`npm run docs {flags}` then `npm run example -- {flags}`", MANIFEST))
        for shell in ["sh", "SHELL", "bash", "zsh", "console", "shellsession", "fish", "powershell", "pwsh"]:
            cases.append((f"~~~{shell}\nnpm run build:docs -- --port 5000\nnpm run dev # comment\n"
                          "npm run $NAME\nnpm run build | cat\nnpm run x || true\n~~~", MANIFEST))
        self.compare(cases)

    def test_declared_order_and_strict_separation_of_names_and_contents(self):
        cases = [
            ("`npm run 9` `npm run __proto__`", '\ufeff{"scripts":{"9":"secret","1":"a","__proto__":"b"}}'),
            ("", '{"other":{"scripts":{"fake":"value"}},"scripts" : {"real":"a","constructor":""}}'),
            ("", r'{"scr\u0069pts":{"a\"b":"value with {} [] and \"x\":","你好":"🪁"}}'),
            ("", '{"nested":[{"dev":"a"},{"dev":"b"}],"foo":"scripts"}'),
            ("`npm run start`", "\ufeff{}"),
        ]
        self.compare(cases)

    def test_invalid_json_never_echoes_private_content(self):
        invalid = [
            "", "NaN", '{"foo":NaN}', "[]", "null", '{"scripts":42}', '{"scripts":null}',
            '{"scripts":{"dev":[]}}', '{"scripts":{},"scripts":{}}', '{"scripts":[]}',
            r'{"scripts":{"dev":"a","d\u0065v":"b"}}', r'{"items":[{"a":1,"\u0061":2}]}',
            r'{"scripts":{},"scr\u0069pts":{}}', '{"foo":"PRIVATE","foo":1}', 'PRIVATE',
            '{"scripts":{"PRIVATE":{}}}', '{"scripts":{"x":"PRIVATE",}}',
        ]
        for value in invalid:
            with self.assertRaises(ValueError):
                inspect_scripts("", value)
        replies = inspect_in_node([["", value, lang] for value in invalid for lang in ("en", "zh")])
        for en, zh in zip(replies[::2], replies[1::2], strict=True):
            self.assertNotEqual(en["error"], zh["error"])
            self.assertRegex(zh["error"], r"[\u4e00-\u9fff]")
            self.assertNotIn("PRIVATE", str((en, zh)))

    def test_input_and_distinct_missing_bounds(self):
        exact = "🌱" * (1048576 // 4)
        names = "".join(f"`npm run item{i}`\n" for i in range(128))
        self.compare([(exact, "{}"), (names + names, "{}"),
                      ("", "{}" + " " * (1048576 - 2)), ("~~~sh\n" + " " * 999999, "{}")])
        invalid = [(exact + "x", "{}"), ("", "{}" + " " * 1048575),
                   (names + "`npm run other`", "{}")]
        for args, result in zip(invalid, inspect_in_node(invalid), strict=True):
            with self.assertRaises(ValueError):
                inspect_scripts(*args)
            self.assertIn("error", result)

    def test_deep_and_long_inputs(self):
        long_name = "\\" * 450000
        deep = '{"a":' + "[" * 2000 + "]" * 2000 + "}"
        depth, long_line = inspect_in_node([
            ("", deep),
            ("    " + "`" * 900000 + "npm", json.dumps({"scripts": {"ok": long_name}})),
        ])
        self.assertIn("error", depth)
        self.assertEqual(long_line, {"examples": [], "scripts": ["ok"]})
