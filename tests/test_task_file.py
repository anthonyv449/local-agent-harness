"""Spec 005 phase 2: use an unfamiliar checkout, not the benchmark registry."""
import io
import json
import sys
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from test_agent import ScriptedModel, call
from test_coding import Owner, git

from agent_harness import coding
from agent_harness.commands import CommandResult
from agent_harness.runtime import Turn
from agent_harness.task_file import load_task
from agent_harness.workspace import WorkingCopy, base_path, verify_base

INSTALL = [
    sys.executable, "-c",
    ("from pathlib import Path; p=Path('node_modules/jest/bin/jest.js'); "
     "p.parent.mkdir(parents=True); p.write_text('placeholder'); Path('libs').mkdir()"),
]
TASK = f"""version = 1
id = "demo"
text = "Write a unique demo test."
[files]
read = ["store.js"]
write = ["tests/new.test.js"]
[prepare]
commands = [{json.dumps(INSTALL)}]
link = ["node_modules", "libs"]
[test]
runner = "jest"
config = "test-config.js"
timeout_seconds = 17
paths = ["tests/new.test.js"]
suite = ["tests"]
"""


class TaskFileTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.file = self.root / "operator.toml"
        self.file.write_text(TASK, encoding="utf-8")

    def test_unknown_keys_and_invalid_settings_are_rejected(self):
        for old, new in [
            ("version = 1", "version = true"), ("version = 1", "version = 2"),
            ('id = "demo"', 'id = "BAD"'), ("text =", 'commit = "abc"\ntext ='),
            ("text =", "unknown = 1\ntext ="), ("read =", "extra = 3\nread ="),
            ("commands =", "other = 3\ncommands ="), ("paths =", "command = []\npaths ="),
            ('"jest"', '"command"'), ("17", "0"), ('["tests/new.test.js"]', "[]"),
            (json.dumps(INSTALL), '"not an argv"'), ('"libs"', '"node_modules/sub"'),
            ("[files]", "[acceptance]\nfiles = []\n[files]"),
        ]:
            with self.subTest(new=new), self.assertRaises(ValueError):
                self.file.write_text(TASK.replace(old, new), encoding="utf-8")
                load_task(self.file)

    def test_refuse_paths_before_any_copy_or_model_call(self):
        for name in ("../test", "/test", "C:/test", "C:test", "a\\b", "a/./b", "a//b",
                     ".GIT/config", ".git /HEAD", "CON", "test:stream", "src/**js",
                     ".env.local", "local.settings.json", "keys/file.pem", "LIBS/a", "node_modules/jest"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.file.write_text(TASK.replace('"store.js"', json.dumps(name)), encoding="utf-8")
                load_task(self.file)
        with patch.object(coding, "execute") as execute, redirect_stderr(io.StringIO()):
            self.assertEqual(coding.main(["run", "--task", str(self.file), "--repo", str(self.root / "repo")]), 2)
            execute.assert_not_called()
        self.file.write_text(TASK.replace('"store.js"', '"tests/*.js"'), encoding="utf-8")
        self.assertEqual(load_task(self.file).readable, ("tests/*.js",))
        self.file.write_text(TASK.replace('"store.js"', '"src/**/*.js"'), encoding="utf-8")
        self.assertEqual(load_task(self.file).readable, ("src/**/*.js",))
        with self.assertRaises(ValueError):
            self.file.write_text(TASK.replace('write = ["tests/new.test.js"]', 'write = ["tests/*.js"]'),
                                 encoding="utf-8")
            load_task(self.file)

    def test_task_must_live_outside_target(self):
        with self.assertRaisesRegex(ValueError, "outside"):
            load_task(self.file, self.root)

    def test_benchmark_compatibility(self):
        tasks = Path(__file__).resolve().parents[1] / "tasks"
        for name, target in [("books", "useBookStore"), ("resume", "fetchResume")]:
            task = load_task(tasks / f"{name}-store-test.toml")
            self.assertEqual(task.commit, "bc8b54fc321bc1d521a2204c035fa7d72fd3ca91")
            self.assertEqual(task.writable, (f"remotes/{name}/tests/{target}.test.js",))
            self.assertEqual(len(task.readable), 6)
            self.assertEqual(task.links, ("node_modules",))
            self.assertNotIn("\n", task.text)


class TaskCommandTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = Owner(self.root).path
        for name in ("test-config.js", ".env.local", "local.settings.json", "private.key"):
            (self.repo / name).write_text("fixture", encoding="utf-8")
            git(self.repo, "add", name)
        git(self.repo, "commit", "-qm", "config and synthetic secrets")
        self.commit = git(self.repo, "rev-parse", "HEAD")
        self.work = self.root / "work"
        self.file = self.root / "operator.toml"
        self.file.write_text(TASK, encoding="utf-8")
        self.task = replace(load_task(self.file), commit=self.commit)
        self.base = base_path(self.work, self.repo, self.task)

    def command(self, name, *args):
        output, error = io.StringIO(), io.StringIO()
        with redirect_stdout(output), redirect_stderr(error):
            code = coding.main([name, "--repo", str(self.repo), "--task", str(self.file),
                                "--work-root", str(self.work), *args])
        self.err = error.getvalue()
        self.events = [json.loads(line) for line in output.getvalue().splitlines()]
        return code

    def test_base_selection_and_omissions(self):
        self.assertEqual(self.command("prepare"), 0, self.err)
        self.assertIn("uncommitted", self.err)
        self.assertIn("prepare:", self.err)
        self.assertEqual(len(self.base.name), 12)
        self.assertNotEqual(self.base, base_path(self.work, self.root / "another", self.task))
        for task in (replace(self.task, prepare=()), replace(self.task, links=()), replace(self.task, commit="b" * 40)):
            self.assertNotEqual(self.base, base_path(self.work, self.repo, task))
        work = WorkingCopy.create(self.base, self.work, readable=(), writable=())
        self.assertEqual(work.omitted, 3)
        for name in (".env.local", "local.settings.json", "private.key"):
            self.assertFalse((work.root / name).exists())
        self.assertEqual(work.changed_files(), [])
        self.assertEqual((work.root / "libs").resolve(), self.base / "libs")
        (work.root / "libs/new").write_text("changed", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "dependencies"):
            verify_base(self.base, self.commit)
        work.delete()
        self.assertTrue((self.base / "libs/new").exists())

    def test_run_uses_prepared_commit_and_never_claims_acceptance(self):
        self.assertEqual(self.command("run"), 2)
        self.assertFalse(self.work.exists())
        self.assertEqual(self.command("prepare"), 0, self.err)
        git(self.repo, "commit", "-qam", "move head after preparation")
        model = ScriptedModel(Turn(calls=[call("write_file", path=self.task.writable[0], content="demo-body")]),
                              Turn(calls=[call("run_tests")]), Turn("done"))
        model.verify_local_model = lambda timeout: "digest"
        model.options = {}
        success = CommandResult(0, 0.1, False, "PASS", {"numTotalTests": 1, "numPassedTests": 1},
                                {"tests/old.test.js": "passed"})
        trace = self.root / "trace.jsonl"
        with patch.object(coding, "OllamaModel", return_value=model), \
                patch.object(coding, "request", return_value={"version": "test"}), \
                patch.object(coding, "warm_up", return_value=0), \
                patch.object(coding, "run_jest", return_value=success) as jest:
            self.assertEqual(self.command("run", "--trace-out", str(trace), "--no-save-session"), 3, self.err)
        self.assertEqual(jest.call_count, 4)
        self.assertEqual(jest.call_args.kwargs, {"timeout": 17, "config_path": "test-config.js"})
        pilot = next(e for e in self.events if e["event"] == "pilot")
        self.assertEqual(pilot["commit"], self.commit)
        self.assertEqual(pilot["task_hash"], self.task.digest)
        self.assertEqual(self.events[-1]["outcome"], "unverified")
        self.assertEqual(self.events[-1]["omitted_files"], 3)
        self.assertTrue(self.events[-1]["owner_checkout_unchanged"])
        self.assertNotIn("demo-body", trace.read_text(encoding="utf-8"))
        self.assertFalse((self.repo / self.task.writable[0]).exists())

    def test_zero_baseline_tests_stop_before_model(self):
        self.assertEqual(self.command("prepare"), 0, self.err)
        with patch.object(coding, "OllamaModel") as model, \
                patch.object(coding, "run_jest", return_value=CommandResult(0, 0, False, "", {}, {})):
            self.assertEqual(self.command("run", "--no-save-session"), 2, self.err)
            model.assert_not_called()
        self.assertEqual(self.events[-1]["outcome"], "environment_error")
