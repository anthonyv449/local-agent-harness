"""The tool interface (spec 005, contracts/toolset.md)."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase

from agent_harness.coding_toolset import CodingTools
from agent_harness.commands import CommandResult
from agent_harness.runtime import RunError, Turn, run
from agent_harness.tools import Reminder, ToolResult
from agent_harness.workspace import WorkingCopy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_agent import ScriptedModel, call  # noqa: E402


class Lights:
    """A toolset that has nothing to do with code."""

    def __init__(self, name="set_light", error=None):
        self.name, self.error, self.on, self.reminded = name, error, False, False

    def schemas(self):
        return [{"type": "function", "function": {"name": self.name, "parameters": {"type": "object"}}}]

    def instructions(self):
        return f" Use {self.name}."

    def execute(self, name, args):
        if self.error is not None:
            raise self.error
        if not isinstance(args, dict) or type(args.get("on")) is not bool:
            return ToolResult("invalid_arguments")
        self.on = args["on"]
        return ToolResult("ok", "secret room name", "allowed", fields={"on": self.on})

    def before_answer(self):
        if self.on or self.reminded:
            return None
        self.reminded = True
        return Reminder("light_reminder", "Turn the light on first.", {"on": False})


def go(*turns, toolsets, **options):
    model, events = ScriptedModel(*turns), []
    try:
        answer = run(model, "light on", None, events.append, toolsets=toolsets, **options)
    except RunError as error:
        answer = error
    return model, events, answer


class LoopTests(TestCase):
    def test_a_toolset_unrelated_to_code_completes_a_run(self):
        lights = Lights()
        model, events, answer = go(
            Turn("early"), Turn(calls=[call("set_light", on="yes")]), Turn(calls=[call("set_light", on=True)]),
            Turn("done"), toolsets=(lights,))
        self.assertEqual((answer, lights.on), ("done", True))
        self.assertTrue(model.requests[0][0][0]["content"].endswith(" Use set_light."))
        self.assertEqual(model.requests[1][0][-1]["content"], "Turn the light on first.")
        self.assertEqual(model.requests[2][0][-1]["content"], "Tool error: invalid_arguments")
        self.assertEqual(model.requests[3][0][-1]["content"], "secret room name")
        self.assertEqual([(e["tool"], e["status"]) for e in events if e["event"] == "tool"],
                         [("set_light", "invalid_arguments"), ("set_light", "ok")])
        self.assertNotIn("secret room name", json.dumps(events))

    def test_two_toolsets_work_together_and_may_not_share_a_name(self):
        first, second = Lights(), Lights("set_lamp")
        go(Turn(calls=[call("set_light", on=True), call("set_lamp", on=True)]), Turn("done"), toolsets=(first, second))
        self.assertTrue(first.on and second.on)
        for names in (("set_light", "set_light"), ("read_text",)):
            with self.subTest(names=names), self.assertRaisesRegex(ValueError, "Two tools"):
                go(toolsets=tuple(Lights(name) for name in names))

    def test_unknown_and_malformed_tool_names_are_refused_and_not_traced(self):
        for name in ("set_everything", ["set_light"], None):
            with self.subTest(name=name):
                _, events, answer = go(Turn(calls=[call(name)]), Turn("a"), Turn("b"), toolsets=(Lights(),))
                self.assertEqual(answer, "b")
                tool = next(e for e in events if e["event"] == "tool")
                self.assertEqual((tool["tool"], tool["status"]), ("unknown", "unknown_tool"))

    def test_a_crash_is_reported_to_the_model_and_only_its_type_is_traced(self):
        crashes = []
        model, events, answer = go(
            Turn(calls=[call("set_light", on=True)]), Turn("a"), Turn("b"),
            toolsets=(Lights(error=OSError("C:/private/path")),),
            on_tool_crash=lambda name, error: crashes.append((name, str(error))))
        self.assertEqual(answer, "b")
        self.assertIn("tool_crashed. The tool itself failed", model.requests[1][0][-1]["content"])
        self.assertNotIn("private", json.dumps([events, model.requests[1][0]]))
        self.assertEqual(next(e for e in events if e["event"] == "tool")["error"], "OSError")
        self.assertEqual(crashes, [("set_light", "C:/private/path")])

    def test_two_crashes_in_a_row_stop_the_run_but_a_refusal_between_them_does_not_count_as_a_crash(self):
        broken = Lights(error=OSError())
        _, events, answer = go(*[Turn(calls=[call("set_light", on=True)])] * 2, toolsets=(broken,))
        self.assertEqual(str(answer), "tool_crashed")
        self.assertEqual((events[-1]["event"], events[-1]["outcome"]), ("finish", "tool_crashed"))
        _, _, answer = go(Turn(calls=[call("set_light", on=True)]), Turn(calls=[call("nope")]), toolsets=(broken,))
        self.assertEqual(str(answer), "repeated_tool_failure")

    def test_run_errors_and_ctrl_c_still_end_the_run_at_once(self):
        _, _, answer = go(Turn(calls=[call("set_light")]), toolsets=(Lights(error=RunError("deadline")),))
        self.assertEqual(str(answer), "deadline")
        with self.assertRaises(KeyboardInterrupt):
            go(Turn(calls=[call("set_light")]), toolsets=(Lights(error=KeyboardInterrupt()),))


class CodingToolsTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name) / "copy"
        root.mkdir()
        self.copy = WorkingCopy(root, root, ("a.js",), ("new.test.js",))
        self.error = None

    def tests(self):
        if self.error is not None:
            raise self.error
        return CommandResult(0, 0.1, False, "PASS", {"numTotalTests": 1, "numPassedTests": 1}, {})

    def test_refusals_are_codes_and_broken_tools_raise(self):
        tools = CodingTools(self.copy, self.tests)
        (self.copy.root / "a.js").write_bytes(b"\xff\xfea")
        read = {"path": "a.js", "start_line": 1, "line_count": 1}
        self.assertEqual(tools.execute("read_file", read).status, "not_utf8")
        (self.copy.root / "a.js").write_bytes(b"a\x00b")
        self.assertEqual(tools.execute("read_file", read).status, "binary_file")
        self.assertEqual(tools.execute("read_file", {**read, "path": "../a.js"}).status, "path_not_allowed")
        self.assertEqual(tools.execute("write_file", {"path": "new.test.js", "content": "\ud83d"}).status, "not_utf8")
        # A file locked by another program and a broken test report are failures, not refusals.
        for error in (PermissionError(13, "Permission denied", "C:/x"), json.JSONDecodeError("bad", "{", 0),
                      ValueError("invalid literal for int()")):
            self.error = error
            with self.subTest(error=error), self.assertRaises(type(error)):
                tools.execute("run_tests", {})

    def test_after_a_crash_earlier_test_results_no_longer_count(self):
        tools = CodingTools(self.copy, self.tests)
        tools.execute("write_file", {"path": "new.test.js", "content": "x"})
        tools.execute("run_tests", {})
        self.error = OSError()
        with self.assertRaises(OSError):
            tools.execute("run_tests", {})
        self.assertIn("Run run_tests", tools.before_answer().text)

    def test_only_the_latest_passing_full_run_is_kept(self):
        tools = CodingTools(self.copy, self.tests, keep_last_passing=True, allow_text_edits=True)
        path = "new.test.js"
        tools.execute("write_file", {"path": path, "content": "first\r\n"})
        tools.execute("run_tests", {})
        tools.execute("write_file", {"path": path, "content": "better\r\n"})
        tools.execute("run_tests", {})
        self.assertFalse(tools.restore_last_passing())
        tools.execute("replace_text", {"path": path, "old_text": "better", "new_text": "untested"})
        self.assertTrue(tools.restore_last_passing())
        self.assertEqual((self.copy.root / path).read_bytes(), b"better\r\n")
        self.assertFalse(CodingTools(self.copy, self.tests, keep_last_passing=True).restore_last_passing())

    def test_auto_checks_ignore_empty_failed_and_timed_out_runs(self):
        counts = {"numTotalTests": 1, "numPassedTests": 1}
        results = iter([
            self.tests(),
            CommandResult(0, 0, False, "", {"numTotalTests": 0}, {}),
            CommandResult(0, 0, False, "", {"numTotalTests": 1, "numPassedTests": 0}, {}),
            CommandResult(0, 0, False, "", {**counts, "numFailedTestSuites": 1}, {}),
            CommandResult(0, 0, True, "", counts, {}),
        ])
        tools = CodingTools(self.copy, lambda: next(results), keep_last_passing=True, check_on_write=True)
        for content in ("passing", "empty", "skipped", "failed", "timed out"):
            tools.execute("write_file", {"path": "new.test.js", "content": content})
        self.assertTrue(tools.restore_last_passing())
        self.assertEqual(self.copy.writable_content("new.test.js"), "passing")

    def test_no_rollback_without_an_enabled_passing_checkpoint(self):
        failure = CommandResult(1, 0, False, "FAIL", {"numTotalTests": 1, "numFailedTests": 1}, {})
        for enabled in (False, True):
            tools = CodingTools(self.copy, (lambda: failure) if enabled else self.tests,
                                keep_last_passing=enabled)
            tools.execute("write_file", {"path": "new.test.js", "content": "first"})
            tools.execute("run_tests", {})
            tools.execute("write_file", {"path": "new.test.js", "content": "last"})
            self.assertFalse(tools.restore_last_passing())
            self.assertEqual(self.copy.writable_content("new.test.js"), "last")
