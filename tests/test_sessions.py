from contextlib import closing, redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from agent_harness import coding, sessions
from agent_harness.commands import CommandResult
from agent_harness.runtime import RunError, Turn, run
from agent_harness.sessions import SessionStore, check_path
from agent_harness.workspace import prepare_base

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "benchmarks"), str(ROOT / "tests")]
import coding_task  # noqa: E402
from test_agent import ScriptedModel, call  # noqa: E402
from test_coding import FAKE_INSTALL, Owner  # noqa: E402

DETAILS = {"task_id": "t", "repo": "/repo", "commit": "c" * 40, "model": "m", "settings": {"seconds": 1}}


class Folder(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.path = self.folder / "private" / "sessions.db"

    def store(self):
        store = SessionStore(self.path)
        self.addCleanup(store.close)
        return store


class StoreTests(Folder):
    def test_messages_come_back_in_order_after_reopening(self):
        sent = [{"role": "user", "content": "café ✓"}, {"role": "assistant", "content": "", "tool_calls": [call("run_tests")]}]
        with closing(SessionStore(self.path)) as store:
            session = store.start(**DETAILS)
            for message in sent:
                session.message(message)
            session.append("diff", {"text": "+x"})
            session.finish("answer")
            session.grade({"passed": True, "mutant_count": 6})
        store = self.store()
        self.assertEqual(store.messages(session.id), sent)
        row = store.find(session.id[:5])
        self.assertEqual((row["outcome"], row["passed"], row["event_count"]), ("answer", 1, 3))
        self.assertEqual(json.loads(row["settings"]), {"seconds": 1})

    def test_half_an_emoji_from_a_cut_off_reply_is_saved_and_shown(self):
        store = self.store()
        session = store.start(**DETAILS)
        message = {"role": "assistant", "content": "done \ud83d"}
        session.message(message)
        self.assertEqual(store.messages(session.id), [message])
        shown = subprocess.run([sys.executable, "-m", "agent_harness.sessions", "show", session.id], capture_output=True,
                               env={**os.environ, "PYTHONPATH": str(ROOT / "src"), "LAH_SESSIONS_DB": str(self.path)})
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn(b"done \\ud83d", shown.stdout)

    def test_reasoning_is_never_saved(self):
        store = self.store()
        session = store.start(**DETAILS)
        session.message({"role": "assistant", "content": "answer", "thinking": "private-reasoning"})
        self.assertEqual(store.messages(session.id), [{"role": "assistant", "content": "answer"}])
        self.assertNotIn(b"private-reasoning", self.path.read_bytes())

    def test_a_path_inside_any_git_repository_is_refused_and_creates_nothing(self):
        (self.folder / ".git").write_text("gitdir: elsewhere")  # A worktree has a .git file, not a folder.
        with self.assertRaises(PermissionError):
            SessionStore(self.path)
        self.assertFalse(self.path.parent.exists())

    def test_a_path_deep_inside_a_clone_is_refused(self):
        (self.folder / "clone" / ".git").mkdir(parents=True)
        with self.assertRaises(PermissionError):
            check_path(self.folder / "clone" / "docs" / "sessions.db")
        self.assertEqual(check_path(self.folder / "sessions.db"), (self.folder / "sessions.db").resolve())

    def test_delete_removes_only_that_session_and_its_text(self):
        store = self.store()
        gone, kept = store.start(**DETAILS), store.start(**DETAILS)
        gone.message({"role": "user", "content": "forget-this-text " * 400})
        kept.message({"role": "user", "content": "keep-this-text"})
        store.delete(gone.id)
        self.assertEqual([row["id"] for row in store.all()], [kept.id])
        self.assertEqual(store.events(gone.id), [])
        data = self.path.read_bytes()
        self.assertNotIn(b"forget-this-text", data)
        self.assertIn(b"keep-this-text", data)

    def test_a_failed_save_is_reported_once_and_does_not_raise(self):
        store, errors = self.store(), []
        session = store.start(**DETAILS, on_error=errors.append)
        store.db.execute("DROP TABLE events")
        session.message({"role": "user", "content": "a"})
        session.message({"role": "user", "content": "b"})
        self.assertEqual(errors, ["OperationalError"])

    def test_a_newer_database_version_is_refused(self):
        self.store().db.execute("PRAGMA user_version = 99")
        with self.assertRaisesRegex(ValueError, "version 99"):
            SessionStore(self.path)


class LoopTests(TestCase):
    def test_saving_is_opt_in_and_matches_what_the_model_saw(self):
        turns = lambda: (Turn(calls=[call("read_text", file_id="site-config")]), Turn("done"))  # noqa: E731
        saved, events, plain = [], [], []
        model, unsaved = ScriptedModel(*turns()), ScriptedModel(*turns())
        run(model, "task", lambda _: "secret value", events.append, save_message=saved.append)
        run(unsaved, "task", lambda _: "secret value", plain.append)
        self.assertEqual(saved[:-1], model.requests[-1][0])
        self.assertEqual(saved[-1], {"role": "assistant", "content": "done"})
        self.assertEqual([r[0] for r in model.requests], [r[0] for r in unsaved.requests])
        # The trace is unchanged by saving, and still holds no contents.
        self.assertEqual([e["event"] for e in events], [e["event"] for e in plain])
        self.assertNotIn("secret value", json.dumps(events))

    def test_a_crash_inside_a_tool_keeps_the_call_that_caused_it(self):
        saved = []

        def broken(_):
            raise RuntimeError("tool died")

        with self.assertRaises(RuntimeError):
            run(ScriptedModel(Turn(calls=[call("read_text", file_id="x")])), "task", broken,
                lambda event: None, save_message=saved.append)
        self.assertEqual(saved[-1]["tool_calls"][0]["function"]["name"], "read_text")


class CodingRunTests(Folder):
    """The whole run command, with a scripted model and a fake grader and test command."""

    def run_task(self, *turns, tests=None, extra=()):
        owner = Owner(self.folder)
        work = self.folder / "work"
        prepare_base(owner.path, owner.commit, work, install=[FAKE_INSTALL])
        task = SimpleNamespace(id="demo", commit=owner.commit, text="Write the test.", readable=("store.js",),
                               prepare=(FAKE_INSTALL,), links=("node_modules",), timeout=120,
                               config="jest.config.js", digest="demo",
                               writable=("tests/new.test.js",), test_paths=("tests",))
        self.graded = []

        def grade(base, root, task, content):
            self.graded.append(content)
            return {"passed": True}

        grader = SimpleNamespace(VERSION="demo/1", grade=grade)
        model = ScriptedModel(*turns)
        model.options = {"num_ctx": 4096}
        model.verify_local_model = lambda timeout: "digest"
        passing = CommandResult(0, 0.1, False, "PASS", {"numTotalTests": 1, "numPassedTests": 1}, {})
        out, trace = io.StringIO(), self.folder / "trace.jsonl"
        with patch.dict(coding_task.TASKS, {"books-store-test": task}), \
                patch.dict(coding_task.GRADERS, {"demo": grader}), \
                patch.object(coding, "OllamaModel", lambda **k: model), \
                patch.object(coding, "request", lambda *a: {"version": "0"}), \
                patch.object(coding, "warm_up", lambda *a: 0), \
                patch.object(coding, "run_jest", tests or (lambda *a, **k: passing)), \
                patch.dict(os.environ, {"LAH_SESSIONS_DB": str(self.path)}), \
                redirect_stdout(out), redirect_stderr(io.StringIO()):
            try:
                self.code = coding_task.main(["run", "--website", str(owner.path), "--work-root", str(work),
                                              "--trace-out", str(trace), *extra])
            finally:
                self.trace = trace.read_text(encoding="utf-8")

    WRITE = call("write_file", path="tests/new.test.js", content="test('unique-body', () => {});\n")

    def test_a_run_saves_its_conversation_diff_and_grade_but_the_trace_does_not(self):
        self.run_task(Turn(calls=[self.WRITE]), Turn(calls=[call("run_tests")]), Turn("all finished"))
        self.assertEqual(self.code, 0)
        store = self.store()
        (row,) = store.all()
        self.assertEqual((row["task_id"], row["outcome"], row["passed"]), ("demo", "answer", 1))
        roles = [m["role"] for m in store.messages(row["id"])]
        self.assertEqual(roles, ["system", "user", "assistant", "tool", "assistant", "tool", "assistant"])
        diff = [e for e in store.events(row["id"]) if e["type"] == "diff"]
        self.assertIn("unique-body", diff[0]["payload"]["text"])
        self.assertIn(row["id"], self.trace)
        for text in ("unique-body", "all finished", "Write the test."):
            self.assertNotIn(text, self.trace)

    def test_timeout_after_a_regression_grades_only_the_checkpoint_and_keeps_the_timeout(self):
        results = iter([
            CommandResult(0, 0, False, "PASS", {"numTotalTests": 4, "numPassedTests": 4}, {}),
            CommandResult(1, 0, False, "FAIL", {"numTotalTests": 5, "numPassedTests": 4, "numFailedTests": 1}, {}),
        ])
        broken = call("write_file", path="tests/new.test.js", content="broken-edit")
        self.run_task(Turn(calls=[self.WRITE]), Turn(calls=[call("run_tests")]),
                      Turn(calls=[broken]), Turn(calls=[call("run_tests")]), RunError("model_timeout"),
                      tests=lambda *a, **k: next(results), extra=("--keep-last-passing", "--keep"))
        self.assertEqual(self.graded, ["test('unique-body', () => {});\n"])
        (kept,) = (self.folder / "work" / "runs").glob("*/copy/tests/new.test.js")
        self.assertEqual(kept.read_text(encoding="utf-8"), self.graded[0])
        store = self.store()
        (row,) = store.all()
        self.assertEqual(row["outcome"], "model_timeout")
        self.assertTrue(json.loads(row["grade"])["checkpoint_restored"])
        (diff,) = [e["payload"]["text"] for e in store.events(row["id"]) if e["type"] == "diff"]
        self.assertIn("unique-body", diff)
        self.assertNotIn("broken-edit", diff)
        self.assertIn('"checkpoint_restored": true', self.trace)
        self.assertNotIn("unique-body", self.trace)
        self.assertNotIn("broken-edit", self.trace)

    def test_a_model_failure_and_a_crash_are_recorded(self):
        def broken(*args, **kwargs):
            raise OSError("gone")

        def harness_bug(*args, **kwargs):
            raise RuntimeError("bug in the harness, not a tool")

        for turns, tests, patches, outcome in (
            ((RunError("model_timeout"),), None, None, "model_timeout"),
            ((Turn(calls=[call("run_tests")]),) * 2, broken, None, "tool_crashed"),
            ((), None, harness_bug, "crashed"),
        ):
            with self.subTest(outcome=outcome):
                self.setUp()
                if patches is None:
                    self.run_task(*turns, tests=tests)
                else:
                    with patch.object(coding, "CodingTools", patches), self.assertRaises(RuntimeError):
                        self.run_task(*turns, tests=tests)
                self.assertEqual(self.store().all()[0]["outcome"], outcome)

    def test_a_tool_crash_is_kept_in_full_in_the_session_but_not_in_the_trace(self):
        results = iter([OSError("private detail"), CommandResult(0, 0.1, False, "PASS", {"numTotalTests": 1}, {})])

        def flaky(*args, **kwargs):
            result = next(results)
            if isinstance(result, Exception):
                raise result
            return result

        self.run_task(Turn(calls=[self.WRITE]), Turn(calls=[call("run_tests")]), Turn(calls=[call("run_tests")]),
                      Turn("ok"), tests=flaky)
        self.assertEqual(self.code, 0)
        store = self.store()
        (crash,) = [e for e in store.events(store.all()[0]["id"]) if e["type"] == "tool_crash"]
        self.assertIn("OSError: private detail", crash["payload"]["text"])
        self.assertIn('"error": "OSError"', self.trace)
        self.assertNotIn("private detail", self.trace)

    def test_a_failed_save_does_not_change_the_result(self):
        def break_database(*args, **kwargs):
            with closing(sqlite3.connect(self.path)) as db:
                db.execute("DROP TABLE events")
            return CommandResult(0, 0.1, False, "PASS", {"numTotalTests": 1, "numPassedTests": 1}, {})

        self.run_task(Turn(calls=[self.WRITE]), Turn(calls=[call("run_tests")]), Turn("ok"), tests=break_database)
        self.assertEqual(self.code, 0)
        self.assertEqual(self.trace.count("session_save_failed"), 1)

    def test_a_database_in_a_repository_stops_the_run_before_the_model_loads(self):
        self.path = self.folder / "owner" / "sessions.db"
        with self.assertRaises(PermissionError):
            self.run_task()  # No scripted turns: any model call would raise StopIteration instead.
        self.assertEqual(self.trace, "")
        self.assertFalse(self.path.exists())

    def test_saving_can_be_turned_off(self):
        self.run_task(Turn(calls=[self.WRITE]), Turn(calls=[call("run_tests")]), Turn("ok"),
                      extra=("--no-save-session",))
        self.assertEqual(self.code, 0)
        self.assertFalse(self.path.exists())


class CommandTests(Folder):
    def command(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with patch.dict(os.environ, {"LAH_SESSIONS_DB": str(self.path)}), redirect_stdout(out), redirect_stderr(err):
            return sessions.main(list(args)), out.getvalue(), err.getvalue()

    def test_list_show_export_and_delete(self):
        with closing(SessionStore(self.path)) as store:
            session = store.start(**DETAILS)
            session.message({"role": "assistant", "content": "", "tool_calls": [call("run_tests")]})
            session.message({"role": "tool", "tool_name": "run_tests", "content": "PASS ✓"})
        self.assertIn("unfinished", self.command("list")[1])
        shown = self.command("show", session.id[:6])[1]
        self.assertIn("tool run_tests", shown)
        self.assertIn("PASS ✓", shown)
        self.assertEqual(len(self.command("export", session.id)[1].splitlines()), 2)
        self.assertEqual(self.command("delete", session.id)[0], 0)
        self.assertEqual(self.command("list")[1], "")
        self.assertEqual(self.command("show", session.id)[0], 1)

    def test_reading_never_creates_a_database(self):
        code, _, err = self.command("list")
        self.assertEqual(code, 0)
        self.assertIn("No saved sessions", err)
        self.assertFalse(self.path.exists())

    def test_an_ambiguous_or_empty_id_deletes_nothing(self):
        with closing(SessionStore(self.path)) as store, patch.object(sessions, "uuid4") as new:
            for hexadecimal in ("aa1" + "0" * 29, "aa2" + "0" * 29):
                new.return_value.hex = hexadecimal
                store.start(**DETAILS)
        for prefix in ("aa", ""):
            self.assertEqual(self.command("delete", prefix)[0], 1)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0], 2)
