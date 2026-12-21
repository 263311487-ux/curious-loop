import unittest

from curious.docs_probe import discover


MANIFEST = '{"scripts":{"build":"tsc","test":"echo hello","dev:ui":"vite"}}'


def run(text, manifest=MANIFEST):
    return discover(text, "README.md", manifest)


class DocsProbeTests(unittest.TestCase):
    def test_inline(self):
        finding, = run("npm run old\nTry \x60npm run build\x60 then \x60npm run buidl\x60.")
        self.assertEqual(finding["source"], "README.md:2")
        self.assertIn("build", finding["next"])
        self.assertIn("buidl", finding["evidence"])
        self.assertEqual(finding["kind"], "missing-script")
        self.assertEqual(finding["status"], "counterexample")
        self.assertEqual(set(finding), {
            "kind", "status", "source", "question", "observation", "prediction",
            "evidence", "next", "steps",
        })
        for step in finding["steps"]:
            self.assertEqual(set(step), {"label", "detail"})

    def test_shells_and_repeated_examples(self):
        example = """~~~sh
npm run test
$ npm run dev:ui
npm run build:docs -- --port 5000
~~~
\x60\x60\x60bash
npm run build:docs
npm run integration --silent # quick
\x60\x60\x60
"""
        results = run(example)
        self.assertEqual([r["source"] for r in results], ["README.md:4", "README.md:8"])
        self.assertIn("build:docs", results[0]["question"])
        self.assertIn("integration", results[1]["question"])

    def test_ignore_non_shell_and_prose(self):
        self.assertEqual(run("""npm run absent
<!-- \x60npm run absent\x60 -->
<!--
\x60npm run absent\x60
-->
\\\x60npm run absent\x60
~~~python
npm run missing
\x60npm run missing\x60
~~~
~~~
npm run absent
~~~
\x60npm run test\x60
"""), [])

    def test_scope_and_dynamic_exclusions(self):
        commands = """~~~console
npm run --if-present missing
npm run missing --if-present
npm run missing --if-present=true
npm run missing --workspaces
npm run missing --workspace=lib
npm run missing -w lib
npm run missing -wlib
npm run missing --prefix project
npm run missing --global
npm run missing --ws
npm -w lib run missing
npm run $NAME
npm run docs:$NAME
npm run docs-${NAME}
npm run name && echo hi
npm run other || true
npm run foo;echo
npm run test | npm run example
echo "npm run missing"
cd somewhere && npm run missing
npm run test \\
npm run missing
~~~
"""
        self.assertEqual(run(commands), [])

    def test_double_backticks_and_case_sensitive(self):
        finding, = run("\x60\x60 npm run Test \x60\x60")
        self.assertIn("Test", finding["observation"])

    def test_empty_scripts(self):
        result, = run("\x60npm run start\x60", "\ufeff{}")
        self.assertIn("0 declared", result["evidence"])
        self.assertNotIn("Similar", result["next"])
        self.assertEqual(run(""), [])

    def test_invalid_manifest(self):
        for manifest in ["", "NaN", '{"foo":NaN}', "[]", '{"scripts":42}', '{"scripts":null}',
                         '{"scripts":{"dev":[]}}', '{"scripts":{},"scripts":{}}']:
            with self.subTest(manifest=manifest):
                with self.assertRaises(ValueError):
                    run("example", manifest)

    def test_bounded_inputs(self):
        with self.assertRaises(ValueError):
            run("x" * 1048577)
        with self.assertRaises(ValueError):
            run("".join(f"\x60npm run item{i}\x60\n" for i in range(129)))
