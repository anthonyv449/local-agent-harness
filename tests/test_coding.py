import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

from agent_harness.coding_toolset import TEST_GUIDANCE, CodingTools
from agent_harness.commands import GUARD, jest_config
from agent_harness.workspace import (
    MAX_WRITE, WorkingCopy, check_root, owner_snapshot, prepare_base, verify_base,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
import coding_tasks  # noqa: E402

FAKE_INSTALL = [sys.executable, "-c",
                "import pathlib; p = pathlib.Path('node_modules/pkg'); p.mkdir(parents=True); "
                "(p / 'index.js').write_text('module.exports = 1')"]


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True,
                          text=True).stdout.strip()


class Owner:
    """A temporary owner checkout with one commit, ignored node_modules, and an uncommitted edit."""

    def __init__(self, folder: Path):
        self.path = folder / "owner"
        self.path.mkdir()
        git(self.path, "init", "-q")
        git(self.path, "config", "user.email", "t@example.invalid")
        git(self.path, "config", "user.name", "T")
        (self.path / "store.js").write_text("export const a = 1;\n", encoding="utf-8")
        (self.path / "package-lock.json").write_text("{}", encoding="utf-8")
        (self.path / ".gitignore").write_text("node_modules/\n", encoding="utf-8")
        (self.path / "tests").mkdir()
        (self.path / "tests" / "keep.txt").write_text("x", encoding="utf-8")
        git(self.path, "add", ".")
        git(self.path, "commit", "-q", "-m", "pinned")
        self.commit = git(self.path, "rev-parse", "HEAD")
        (self.path / "store.js").write_text("export const a = 2; // owner's work in progress\n", encoding="utf-8")


class WorkspaceTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.folder = Path(self.temp.name)
        self.owner = Owner(self.folder)
        self.root = self.folder / "work"

    def tearDown(self):
        self.temp.cleanup()

    def copy(self, readable=("store.js",), writable=("tests/new.test.js",)):
        base = prepare_base(self.owner.path, self.owner.commit, self.root, install=[FAKE_INSTALL])
        return WorkingCopy.create(base, self.root, readable=readable, writable=writable)


    def test_runs_leave_the_owner_checkout_unchanged(self):
        before = owner_snapshot(self.owner.path)
        work = self.copy()
        work.write({"path": "tests/new.test.js", "content": "test('x', () => {});\n"})
        work.delete()
        self.assertEqual(owner_snapshot(self.owner.path), before)
        self.assertIn("store.js", before["status"])

    def test_copy_uses_the_pinned_commit_and_links_dependencies(self):
        work = self.copy()
        self.assertEqual((work.root / "store.js").read_text(encoding="utf-8"), "export const a = 1;\n")
        self.assertTrue((work.root / "node_modules" / "pkg" / "index.js").is_file())
        self.assertEqual(work.changed_files(), [])
        work.delete()
        self.assertTrue((work.base / "node_modules" / "pkg" / "index.js").is_file())
        self.assertFalse(work.root.parent.exists())

    def test_base_check_catches_changes(self):
        base = prepare_base(self.owner.path, self.owner.commit, self.root, install=[FAKE_INSTALL])
        (base / "node_modules" / "pkg" / "extra.js").write_text("1", encoding="utf-8")
        with self.assertRaises(ValueError):
            verify_base(base, self.owner.commit)
        (base / "node_modules" / "pkg" / "extra.js").unlink()
        (base / "store.js").write_text("changed", encoding="utf-8")
        with self.assertRaises(ValueError):
            verify_base(base, self.owner.commit)

    def test_work_root_must_be_outside_the_owner_checkout(self):
        for bad in (self.owner.path / "work", self.owner.path, self.folder):
            with self.assertRaises(PermissionError):
                check_root(bad, [self.owner.path])
        self.assertEqual(check_root(self.root, [self.owner.path]), self.root.resolve())

    def test_writes_and_reads_are_limited_to_the_allowlists(self):
        work = self.copy()
        result = work.write({"path": "tests/new.test.js", "content": "a\nb\n"})
        self.assertEqual(result, {"path": "tests/new.test.js", "bytes": 4, "lines": 2})
        self.assertEqual(work.changed_files(), ["tests/new.test.js"])
        self.assertIn("+a", work.diff())
        self.assertIn("store.js:1: export const a = 1;",
                      work.read({"path": "store.js", "start_line": 1, "line_count": 5}))
        bad_paths = ["store.js", "../owner/store.js", "tests/../store.js", "/tests/new.test.js",
                     "tests\\new.test.js", "node_modules/pkg/index.js", "tests/other.test.js", "", 3]
        for path in bad_paths:
            with self.assertRaises(PermissionError, msg=path):
                work.write({"path": path, "content": "x"})
        for path in ("tests/keep.txt", "../owner/store.js", "package-lock.json"):
            with self.assertRaises(PermissionError, msg=path):
                work.read({"path": path, "start_line": 1, "line_count": 1})
        with self.assertRaises(ValueError):
            work.write({"path": "tests/new.test.js", "content": "x" * (MAX_WRITE + 1)})
        self.assertIn("store.js:1:", work.read({"path": "store.js", "start_line": 1, "line_count": 500}))
        for bad in (0, -1, "10"):
            with self.assertRaises(ValueError):
                work.read({"path": "store.js", "start_line": 1, "line_count": bad})
        self.assertEqual(work.changed_files(), ["tests/new.test.js"])
        work.delete()

    @skipUnless(os.name == "nt", "Junction escape test needs Windows")
    def test_a_planted_link_cannot_redirect_a_write(self):
        import _winapi
        work = self.copy()
        outside = self.folder / "outside"
        outside.mkdir()
        shutil.rmtree(work.root / "tests")
        _winapi.CreateJunction(str(outside), str(work.root / "tests"))
        with self.assertRaises(PermissionError):
            work.write({"path": "tests/new.test.js", "content": "x"})
        self.assertEqual(list(outside.iterdir()), [])
        os.rmdir(work.root / "tests")
        work.delete()


class CommandTests(TestCase):
    @skipUnless(shutil.which("node"), "Node is required")
    def test_network_guard_blocks_connections(self):
        script = (
            "require(" + repr(str(GUARD)) + ");"
            "const out = [];"
            "for (const f of [() => require('http').get('http://example.com'),"
            " () => require('https').request('https://example.com'),"
            " () => require('net').connect(80, 'example.com'),"
            " () => new (require('net').Socket)().connect(80, 'example.com')]) {"
            " try { f(); out.push('open'); } catch (e) { out.push('blocked'); } }"
            "global.fetch('http://example.com').then(() => out.push('open'), () => out.push('blocked'))"
            ".then(() => console.log(out.join(',')));"
        )
        result = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.stdout.strip(), "blocked,blocked,blocked,blocked,blocked")

    def test_harness_config_extends_the_repository_config_with_the_guard(self):
        with TemporaryDirectory() as folder:
            config = jest_config(Path(folder) / "copy", Path(folder)).read_text(encoding="utf-8")
        self.assertIn("jest.config.js", config)
        self.assertIn("network_guard.js", config)
        self.assertIn("watchman: false", config)


class CodingTaskTests(TestCase):
    def test_books_task_writes_one_new_file_and_hides_the_grader(self):
        task = coding_tasks.TASKS["books-store-test"]
        self.assertEqual(task.writable, ("remotes/books/tests/useBookStore.test.js",))
        self.assertTrue(set(task.writable).isdisjoint(task.readable))
        self.assertFalse(any("grader" in path for path in task.readable + task.writable))


@skipUnless(os.environ.get("LAH_WEBSITE"), "Set LAH_WEBSITE to the website checkout to run Jest")
class JestIntegrationTests(TestCase):
    """Runs the real website Jest setup in a working copy. Prepares the base copy on first use."""

    def test_real_requests_fail_and_mocked_fetch_works(self):
        from agent_harness.commands import run_jest
        website = Path(os.environ["LAH_WEBSITE"])
        task = coding_tasks.TASKS["books-store-test"]
        before = owner_snapshot(website)
        base = prepare_base(website, task.commit, Path(os.environ.get("LAH_WORK_ROOT", Path.home()
                            / ".local-agent-harness" / "work")),
                            install=[[shutil.which(c[0]) or c[0], *c[1:]] for c in task.prepare])
        work = WorkingCopy.create(base, base.parent.parent, readable=task.readable,
                                  writable=task.writable)
        try:
            work.write({"path": task.writable[0], "content": (
                "import http from 'http';\n"
                "test('real request is blocked', () => {\n"
                "  expect(() => http.get('http://example.com')).toThrow('blocked by the agent harness');\n"
                "});\n"
                "test('mocked fetch works', async () => {\n"
                "  global.fetch = jest.fn(() => Promise.resolve({ ok: true }));\n"
                "  await expect(fetch('/books')).resolves.toEqual({ ok: true });\n"
                "});\n"
            )})
            result = run_jest(work.root, work.meta, task.test_paths)
            self.assertFalse(result.timed_out, result.output)
            self.assertEqual(result.exit_code, 0, result.output)
            self.assertEqual(result.counts["numPassedTests"], 2, result.output)
        finally:
            work.delete()
        self.assertEqual(owner_snapshot(website), before)


class GraderUnitTests(TestCase):
    def test_mutants_keep_line_endings_and_check_the_pinned_line(self):
        from coding_grader.books_store import _mutate
        text = "a\r\n    const x = 1;\r\nb\r\n"
        self.assertEqual(_mutate(text, 2, "const x = 1;", "const x = 2;"), "a\r\n    const x = 2;\r\nb\r\n")
        with self.assertRaises(ValueError):
            _mutate(text, 1, "const x = 1;", "y")


class CodingLoopTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        owner = Owner(Path(self.temp.name))
        base = prepare_base(owner.path, owner.commit, Path(self.temp.name) / "work", install=[FAKE_INSTALL])
        self.copy = WorkingCopy.create(base, Path(self.temp.name) / "work", readable=("store.js",),
                                       writable=("tests/new.test.js",))

    def tearDown(self):
        self.copy.delete()
        self.temp.cleanup()

    def test_agent_writes_runs_tests_and_answers(self):
        from agent_harness.commands import CommandResult
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from test_agent import ScriptedModel, call
        from agent_harness.runtime import Turn, run
        runs = []

        def fake_tests():
            runs.append(1)
            return CommandResult(0, 0.1, False, "PASS", {"numTotalTests": 1, "numPassedTests": 1}, {})

        model = ScriptedModel(
            Turn(calls=[call("read_file", path="store.js", start_line=1, line_count=5)]),
            Turn(calls=[call("write_file", path="tests/new.test.js", content="test('x', () => {});\n")]),
            Turn("done early"),
            Turn(calls=[call("run_tests")]),
            Turn("done"),
        )
        events = []
        answer = run(model, "task", None, events.append, tool_limit=6,
                     toolsets=(CodingTools(self.copy, fake_tests),))
        self.assertEqual(answer, "done")
        self.assertEqual(len(runs), 1)
        self.assertIn("Run run_tests after your last write", model.requests[3][0][-1]["content"])
        write = next(e for e in events if e.get("tool") == "write_file")
        self.assertEqual((write["written_lines"], write["path"]), (1, "tests/new.test.js"))
        self.assertNotIn("content", json_dump(events))

    def test_refused_writes_change_nothing(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from test_agent import ScriptedModel, call
        from agent_harness.runtime import Turn, run
        model = ScriptedModel(Turn(calls=[call("write_file", path="store.js", content="hacked")]),
                              Turn("give up"), Turn("give up"))
        events = []
        run(model, "task", None, events.append, tool_limit=4,
            toolsets=(CodingTools(self.copy, lambda: None),))
        tool = next(e for e in events if e.get("tool") == "write_file")
        self.assertEqual((tool["decision"], tool["status"]), ("denied", "path_not_allowed"))
        self.assertEqual(self.copy.changed_files(), [])


def json_dump(events):
    import json
    return json.dumps(events)


@skipUnless(os.environ.get("LAH_WEBSITE"), "Set LAH_WEBSITE to run the grader against Jest")
class GraderIntegrationTests(TestCase):
    def test_reference_catches_every_mutant_and_an_empty_test_catches_none(self):
        from agent_harness.workspace import default_root
        from coding_grader import books_store
        task = coding_tasks.TASKS["books-store-test"]
        root = default_root()
        base = root / "base" / task.commit[:12]
        verify_base(base, task.commit)
        reference = (Path(__file__).resolve().parents[1] / "benchmarks" / "coding_grader" / "reference"
                     / "useBookStore.test.js").read_text(encoding="utf-8")
        good = books_store.grade(base, root, task, reference)
        self.assertTrue(good["passed"], good)
        self.assertEqual(len(good["mutants_caught"]), 6)
        empty = books_store.grade(base, root, task, "test('placeholder', () => {});\n")
        self.assertFalse(empty["passed"])
        self.assertEqual(empty["mutants_caught"], [])

    def test_held_out_reference_catches_every_mutant_and_an_empty_test_catches_none(self):
        from agent_harness.workspace import default_root
        from coding_grader import resume_store
        task = coding_tasks.TASKS["resume-store-test"]
        root = default_root()
        base = root / "base" / task.commit[:12]
        verify_base(base, task.commit)
        reference = (Path(__file__).resolve().parents[1] / "benchmarks" / "coding_grader" / "reference"
                     / "fetchResume.test.js").read_text(encoding="utf-8")
        good = resume_store.grade(base, root, task, reference)
        self.assertTrue(good["passed"], good)
        self.assertEqual(len(good["mutants_caught"]), 6)
        empty = resume_store.grade(base, root, task, "test('placeholder', () => {});\n")
        self.assertFalse(empty["passed"])
        self.assertEqual(empty["mutants_caught"], [])


class FailedTestReminderTests(TestCase):
    def test_one_reminder_after_a_failing_run(self):
        from agent_harness.commands import CommandResult
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from test_agent import ScriptedModel, call
        from agent_harness.runtime import Turn, run
        with TemporaryDirectory() as folder:
            owner = Owner(Path(folder))
            base = prepare_base(owner.path, owner.commit, Path(folder) / "work", install=[FAKE_INSTALL])
            copy = WorkingCopy.create(base, Path(folder) / "work", readable=(), writable=("tests/new.test.js",))
            results = iter([CommandResult(1, 0.1, False, "Cannot find module 'x'", {"numTotalTests": 0}, {}),
                            CommandResult(0, 0.1, False, "PASS", {"numTotalTests": 2, "numPassedTests": 2}, {})])
            model = ScriptedModel(
                Turn(calls=[call("write_file", path="tests/new.test.js", content="x")]),
                Turn(calls=[call("run_tests")]), Turn("gave up"),
                Turn(calls=[call("write_file", path="tests/new.test.js", content="y")]),
                Turn(calls=[call("run_tests")]), Turn("fixed"),
            )
            events = []
            self.assertEqual(run(model, "t", None, events.append, tool_limit=6,
                                 toolsets=(CodingTools(copy, lambda: next(results)),)), "fixed")
            self.assertEqual(sum(e["event"] == "failed_test_reminder" for e in events), 1)
            self.assertIn("failed with: Cannot find module 'x'", model.requests[3][0][-1]["content"])
            copy.delete()


class CodingPresetTests(TestCase):
    def test_spec004_preset_uses_the_larger_context(self):
        import coding_task
        args = coding_task.parse_args(["run", "--website", "w", "--preset", "spec004"])
        self.assertEqual((args.model, args.think, args.num_ctx, args.generation_cap), ("qwen3:8b", "off", 8192, 1024))
        args = coding_task.parse_args(["run", "--website", "w", "--preset", "spec003"])
        self.assertEqual(args.num_ctx, 4096)

    def test_normal_and_patient_presets_share_the_rules_and_differ_in_limits(self):
        import coding_task
        normal = coding_task.parse_args(["run", "--website", "w", "--preset", "normal"])
        patient = coding_task.parse_args(["run", "--website", "w", "--preset", "patient",
                                          "--model", "qwen3:8b"])
        for args in (normal, patient):
            self.assertTrue(args.text_edits and args.module_hints and args.read_imports and args.edit_limit)
            self.assertFalse(args.check_on_write)
        limits = lambda a: (a.seconds, a.call_seconds, a.tool_budget, a.num_ctx, a.generation_cap)
        self.assertEqual(limits(normal), (300, 120, 12, 8192, 2048))
        self.assertEqual(limits(patient), (1800, 300, 30, 16384, 4096))

    def test_task_text_names_jest_and_the_example(self):
        task = coding_tasks.TASKS["books-store-test"]
        self.assertIn("Use Jest", task.text)
        self.assertIn("remotes/home/tests/useImageStore.test.js", task.text)
        self.assertIn("remotes/home/tests/useImageStore.test.js", task.readable)


class FirstErrorTests(TestCase):
    def test_first_error_line_is_extracted_without_colour_codes(self):
        from agent_harness.commands import first_error
        output = ("FAIL x\n  \x1b[1mÃ¢â€”Â Test suite failed to run\x1b[22m\n\n"
                  "    Cannot find module '../stores/useBookStore' from 'remotes/books/tests/a.test.js'\n")
        self.assertEqual(first_error(output),
                         "Cannot find module '../stores/useBookStore' from 'remotes/books/tests/a.test.js'")
        self.assertEqual(first_error("PASS everything"), "")

    def test_module_hint_names_only_allowed_files_with_the_same_module_name(self):
        from agent_harness.commands import module_hint
        files = ("remotes/books/store/useBookStore.js", "remotes/books/tests/useBookStore.test.js",
                 "remotes/home/tests/useImageStore.test.js")
        error = "Cannot find module '../stores/useBookStore' from 'remotes/books/tests/useBookStore.test.js'"
        self.assertEqual(module_hint(error, files),
                         "Allowed files with that name: remotes/books/store/useBookStore.js.")
        self.assertEqual(module_hint("Cannot find module '../stores/useBookStore.js'", files),
                         "Allowed files with that name: remotes/books/store/useBookStore.js.")
        self.assertEqual(module_hint("Cannot find module 'react-query'", files), "")
        self.assertEqual(module_hint("Expected: 1", files), "")


class TextEditTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        owner = Owner(Path(self.temp.name))
        base = prepare_base(owner.path, owner.commit, Path(self.temp.name) / "work", install=[FAKE_INSTALL])
        self.copy = WorkingCopy.create(base, Path(self.temp.name) / "work", readable=("store.js",),
                                       writable=("tests/new.test.js",))

    def tearDown(self):
        self.copy.delete()
        self.temp.cleanup()

    def test_replace_needs_one_exact_match_in_an_allowed_existing_file(self):
        target = "tests/new.test.js"
        with self.assertRaisesRegex(ValueError, "file_missing"):
            self.copy.replace({"path": target, "old_text": "a", "new_text": "b"})
        self.copy.write({"path": target, "content": "import x from '../stores/a';\nimport y from '../stores/b';\n"})
        with self.assertRaisesRegex(ValueError, "old_text_not_unique"):
            self.copy.replace({"path": target, "old_text": "../stores/", "new_text": "../store/"})
        with self.assertRaisesRegex(ValueError, "old_text_not_found"):
            self.copy.replace({"path": target, "old_text": "missing", "new_text": "x"})
        with self.assertRaises(PermissionError):
            self.copy.replace({"path": "store.js", "old_text": "a", "new_text": "b"})
        with self.assertRaisesRegex(ValueError, "no_change"):
            self.copy.replace({"path": target, "old_text": "'../stores/a'", "new_text": "'../stores/a'"})
        with self.assertRaisesRegex(ValueError, "content_too_large"):
            self.copy.replace({"path": target, "old_text": "'../stores/a'", "new_text": "x" * 20000})
        result = self.copy.replace({"path": target, "old_text": "'../stores/a'", "new_text": "'../store/a'"})
        self.assertEqual(result["lines"], 2)
        self.assertIn("'../store/a'", (self.copy.root / target).read_text(encoding="utf-8"))

    def test_edit_tool_and_automatic_check_are_opt_in(self):
        from agent_harness.commands import CommandResult
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from test_agent import ScriptedModel, call
        from agent_harness.runtime import Turn, run
        checks = iter([CommandResult(1, 0.1, False, "Cannot find module '../stores/a'", {"numTotalTests": 0}, {}),
                       CommandResult(0, 0.1, False, "PASS", {"numTotalTests": 3, "numPassedTests": 3}, {})])
        model = ScriptedModel(
            Turn(calls=[call("write_file", path="tests/new.test.js", content="import a from '../stores/a';\n")]),
            Turn(calls=[call("replace_text", path="tests/new.test.js", old_text="../stores/a", new_text="../store/a")]),
            Turn("done"),
        )
        events = []
        answer = run(model, "t", None, events.append, tool_limit=4,
                     toolsets=(CodingTools(self.copy, lambda: next(checks), allow_text_edits=True, check_on_write=True),))
        self.assertEqual(answer, "done")
        self.assertIn("First error: Cannot find module '../stores/a'", model.requests[1][0][-1]["content"])
        self.assertIn("Automatic test run: passed, 3 of 3", model.requests[2][0][-1]["content"])
        self.assertFalse(any(e["event"] in ("coding_reminder", "failed_test_reminder") for e in events))
        plain = ScriptedModel(Turn("x"), Turn("x"))
        run(plain, "t", None, lambda _: None, tool_limit=2, toolsets=(CodingTools(self.copy, lambda: None),))
        self.assertNotIn("replace_text", [t["function"]["name"] for t in plain.requests[0][1]])

    def test_module_hint_is_opt_in_and_reaches_the_test_result_and_reminder(self):
        from agent_harness.commands import CommandResult
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from test_agent import ScriptedModel, call
        from agent_harness.runtime import Turn, run
        failing = CommandResult(1, 0.1, False, "Cannot find module '../lib/store' from 'tests/new.test.js'",
                                {"numTotalTests": 0}, {})
        hint = "Allowed files with that name: store.js."
        for enabled in (True, False):
            model = ScriptedModel(
                Turn(calls=[call("write_file", path="tests/new.test.js", content="import a from '../stores';\n")]),
                Turn(calls=[call("run_tests")]),
                Turn("done"),
                Turn("done"),
            )
            events = []
            run(model, "t", None, events.append, tool_limit=4,
                toolsets=(CodingTools(self.copy, lambda: failing, module_hints=enabled),))
            test_result = model.requests[2][0][-1]["content"]
            reminder = model.requests[3][0][-1]["content"]
            self.assertEqual(hint in test_result, enabled)
            self.assertEqual(hint in reminder, enabled)
            tool = [e for e in events if e.get("tool") == "run_tests"][0]
            self.assertEqual(tool["module_hint"], enabled)

    def test_imports_of_resolves_relative_imports_to_allowed_files_only(self):
        target = "tests/new.test.js"
        self.copy.write({"path": target, "content": (
            "import a from '../store';\nconst b = require('../store.js');\n"
            "import x from 'react';\nimport y from '../missing';\n")})
        self.assertEqual(self.copy.imports_of(target), ["store.js"])

    def test_edit_limit_refuses_a_snippet_covering_most_of_the_file(self):
        target = "tests/new.test.js"
        text = "import a from '../stores/a';\ntest('x', () => {});\n"
        self.copy.write({"path": target, "content": text})
        with self.assertRaisesRegex(ValueError, "edit_too_large"):
            self.copy.replace({"path": target, "old_text": text, "new_text": text + "\n"}, max_share=0.5)
        result = self.copy.replace({"path": target, "old_text": "'../stores/a'", "new_text": "'../store'"},
                                   max_share=0.5)
        self.assertEqual(result["lines"], 2)

    def test_read_imports_names_unread_imports_after_a_write_and_is_opt_in(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from test_agent import ScriptedModel, call
        from agent_harness.runtime import Turn, run
        notice = "This file imports store.js, which you have not read."
        for enabled, read_first in ((True, False), (True, True), (False, False)):
            turns = ([Turn(calls=[call("read_file", path="store.js", start_line=1, line_count=10)])] if read_first else []) + [
                Turn(calls=[call("write_file", path="tests/new.test.js", content="import a from '../store';\n")]),
                Turn("done"), Turn("done"), Turn("done")]
            model = ScriptedModel(*turns)
            events = []
            run(model, "t", None, events.append, tool_limit=4,
                toolsets=(CodingTools(self.copy, lambda: None, read_imports=enabled),))
            write_result = model.requests[2 if read_first else 1][0][-1]["content"]
            self.assertEqual(notice in write_result, enabled and not read_first)
            write = [e for e in events if e.get("tool") == "write_file"][0]
            self.assertEqual(write.get("unread_imports"), (0 if read_first else 1) if enabled else None)

    def test_test_guidance_is_opt_in_and_names_no_project(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from test_agent import ScriptedModel
        from agent_harness.runtime import Turn, run
        for enabled in (True, False):
            model = ScriptedModel(Turn("x"), Turn("x"), Turn("x"))
            run(model, "t", None, lambda _: None, tool_limit=2,
                toolsets=(CodingTools(self.copy, lambda: None, test_guidance=enabled),))
            self.assertEqual(TEST_GUIDANCE in model.requests[0][0][0]["content"], enabled)
        for word in ("store", "zustand", "book", "resume", "jest", "fetch"):
            self.assertNotIn(word, TEST_GUIDANCE.lower())


class AutoPresetTests(TestCase):
    def test_auto_preset_is_the_unattended_30b_setting(self):
        import coding_task
        args = coding_task.parse_args(["run", "--website", "w", "--preset", "auto"])
        self.assertEqual((args.model, args.seconds, args.call_seconds, args.tool_budget, args.num_ctx),
                         ("qwen3-coder:30b", 600, 300, 16, 16384))
        self.assertTrue(args.unattended and args.test_guidance and args.read_imports and args.text_edits)
        self.assertEqual(args.retries, 1)
        normal = coding_task.parse_args(["run", "--website", "w", "--preset", "normal"])
        self.assertFalse(normal.unattended)


class MutationLoopTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        owner = Owner(Path(self.temp.name))
        base = prepare_base(owner.path, owner.commit, Path(self.temp.name) / "work", install=[FAKE_INSTALL])
        self.copy = WorkingCopy.create(base, Path(self.temp.name) / "work", readable=("store.js",),
                                       writable=("tests/new.test.js",))

    def tearDown(self):
        self.copy.delete()
        self.temp.cleanup()

    def test_check_tool_is_opt_in_and_reminded_once_after_tests_pass(self):
        from agent_harness.commands import CommandResult
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from test_agent import ScriptedModel, call
        from agent_harness.runtime import Turn, run
        passing = CommandResult(0, 0.1, False, "PASS", {"numTotalTests": 1, "numPassedTests": 1,
                                                        "numFailedTests": 0}, {})
        for enabled in (True, False):
            model = ScriptedModel(
                Turn(calls=[call("write_file", path="tests/new.test.js", content="import a from '../store';\n")]),
                Turn(calls=[call("run_tests")]),
                Turn("done"),
                Turn(calls=[call("check_tests")]) if enabled else Turn("done"),
                Turn("done"),
            )
            events = []
            run(model, "t", None, events.append, tool_limit=6,
                toolsets=(CodingTools(self.copy, lambda: passing, mutation_check=enabled),))
            names = [t["function"]["name"] for t in model.requests[0][1]]
            self.assertEqual("check_tests" in names, enabled)
            self.assertEqual(sum(e["event"] == "mutation_reminder" for e in events), 1 if enabled else 0)
            if enabled:
                check = next(e for e in events if e.get("tool") == "check_tests")
                self.assertEqual(check["check_status"], "no_mutants")
                self.assertIn("found nothing to change", model.requests[4][0][-1]["content"])
            self.assertEqual(self.copy.changed_files(), ["tests/new.test.js"])

    def test_checked_preset_swaps_guidance_for_the_mutation_check(self):
        import coding_task
        args = coding_task.parse_args(["run", "--website", "w", "--preset", "checked"])
        self.assertTrue(args.mutation_check and args.unattended)
        self.assertFalse(args.test_guidance)
        self.assertEqual((args.model, args.seconds, args.call_seconds), ("qwen3-coder:30b", 600, 300))

    def test_isolated_preset_adds_the_isolation_check(self):
        import coding_task
        args = coding_task.parse_args(["run", "--website", "w", "--preset", "isolated"])
        self.assertTrue(args.isolation_check and args.mutation_check and args.unattended)
        self.assertFalse(args.test_guidance)
