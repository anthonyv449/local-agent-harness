from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase

from agent_harness.coding_toolset import CodingTools
from agent_harness.commands import CommandResult, exact_name_pattern
from agent_harness.isolation_check import check


def result(passed: bool, failed=()) -> CommandResult:
    counts = {"numTotalTests": 2, "numFailedTests": 0 if passed else len(failed) or 1}
    return CommandResult(0 if passed else 1, 0.1, False, "", counts, {}, list(failed))


class IsolationTests(TestCase):
    def test_tests_passing_alone_are_reported_as_sharing_state(self):
        ran = []

        def run_single(name):
            ran.append(name)
            return result(name == "error keeps markdown empty")

        summary = check(["error keeps markdown empty", "bad assertion", "error keeps markdown empty"], run_single)
        self.assertEqual(ran, ["error keeps markdown empty", "bad assertion"])
        self.assertEqual((summary["checked"], summary["order_dependent"]), (2, 1))
        self.assertIn("pass when run on their own", summary["note"])
        self.assertIn("- error keeps markdown empty", summary["note"])
        self.assertNotIn("bad assertion", summary["note"])

    def test_tests_failing_alone_point_at_the_test_itself(self):
        summary = check(["a", "b"], lambda name: result(False, [name]))
        self.assertEqual(summary["order_dependent"], 0)
        self.assertIn("also fail when run on their own", summary["note"])

    def test_nothing_to_check(self):
        self.assertEqual(check([], lambda name: result(True))["note"], "")

    def test_at_most_five_tests_are_rerun(self):
        ran = []
        check([str(n) for n in range(9)], lambda name: ran.append(name) or result(False))
        self.assertEqual(len(ran), 5)

    def test_name_pattern_matches_one_full_name_exactly(self):
        import re
        pattern = exact_name_pattern("loadBooks (204) sets empty? [x] / y")
        self.assertTrue(pattern.startswith("^") and pattern.endswith("$"))
        self.assertIsNotNone(re.match(pattern, "loadBooks (204) sets empty? [x] / y"))
        self.assertIsNone(re.match(pattern, "loadBooks (204) sets empty? [x] / y and more"))


class IsolationLoopTests(TestCase):
    def test_failing_run_gets_the_note_in_the_result_and_reminder_only_with_the_flag(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from test_coding import FAKE_INSTALL, Owner
        from test_agent import ScriptedModel, call
        from agent_harness.runtime import Turn, run
        from agent_harness.workspace import WorkingCopy, prepare_base
        failing = result(False, ["shared"])
        with TemporaryDirectory() as folder:
            owner = Owner(Path(folder))
            base = prepare_base(owner.path, owner.commit, Path(folder) / "work", install=[FAKE_INSTALL])
            copy = WorkingCopy.create(base, Path(folder) / "work", readable=("store.js",),
                                      writable=("tests/new.test.js",))
            try:
                for enabled in (True, False):
                    singles = []
                    model = ScriptedModel(
                        Turn(calls=[call("write_file", path="tests/new.test.js", content="x\n")]),
                        Turn(calls=[call("run_tests")]), Turn("done"), Turn("done"))
                    events = []
                    run(model, "t", None, events.append, tool_limit=4,
                        toolsets=(CodingTools(copy, lambda: failing, isolation_check=enabled,
                                              run_single=lambda name: singles.append(name) or result(True)),))
                    test_result = model.requests[2][0][-1]["content"]
                    reminder = model.requests[3][0][-1]["content"]
                    self.assertEqual("Isolation check" in test_result, enabled)
                    self.assertEqual("Isolation check" in reminder, enabled)
                    self.assertEqual(singles, ["shared"] if enabled else [])
                    tool = next(e for e in events if e.get("tool") == "run_tests")
                    self.assertEqual(tool.get("order_dependent"), 1 if enabled else None)
            finally:
                copy.delete()
