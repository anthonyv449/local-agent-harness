from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from agent_harness.commands import CommandResult
from agent_harness.mutation_check import called_names, check, function_spans, mutants_for

STORE = """import { create } from "zustand";

export const useStore = create((set, get) => ({
  items: [],
  error: false,

  load: async () => {
    try {
      const res = await fetch("/items", { credentials: "include" });
      if (res.status === 204) {
        set({ items: [] });
        return;
      }
      set({ items: await res.json(), error: false });
    } catch {
      console.error("failed");
      set({ error: true });
    }
  },

  other: () => {
    set({ items: [1] });
  },
}));
"""
TEST = "import { useStore } from '../store';\ntest('x', async () => { await useStore.getState().load(); });\n"


class GeneratorTests(TestCase):
    def test_only_functions_the_test_calls_are_mutated(self):
        names = called_names(TEST)
        self.assertIn("load", names)
        self.assertEqual(function_spans(STORE, names), [(6, 18)])
        lines = {m.line for m in mutants_for(STORE, names)}
        self.assertTrue(lines and all(8 <= line <= 18 for line in lines))

    def test_rules_cover_calls_conditions_and_literals_but_not_logging(self):
        mutants = mutants_for(STORE, {"load"})
        kinds = {(m.line, m.kind) for m in mutants}
        self.assertIn((9, "string"), kinds)
        self.assertIn((10, "negate"), kinds)
        self.assertIn((10, "number"), kinds)
        self.assertIn((11, "remove"), kinds)
        self.assertIn((17, "remove"), kinds)
        self.assertIn((17, "boolean"), kinds)
        self.assertNotIn(16, {m.line for m in mutants})  # console.error is left alone
        negate = next(m for m in mutants if m.kind == "negate")
        self.assertEqual(negate.after.strip(), "if (!(res.status === 204)) {")

    def test_without_a_matching_function_the_whole_file_is_used(self):
        self.assertTrue(mutants_for(STORE, {"nothing"}))


class FakeWorkspace:
    def __init__(self, root: Path):
        self.root = root
        self.readable = ("store.js",)
        self.writable = ("tests/store.test.js",)
        (root / "tests").mkdir()
        (root / "store.js").write_text(STORE, encoding="utf-8")
        (root / "tests" / "store.test.js").write_text(TEST, encoding="utf-8")

    def imports_of(self, path):
        return ["store.js"]


def result(passed: bool) -> CommandResult:
    counts = {"numTotalTests": 1, "numFailedTests": 0 if passed else 1}
    return CommandResult(0 if passed else 1, 0.1, False, "", counts, {})


class CheckTests(TestCase):
    def test_reports_survivors_and_restores_the_file_exactly(self):
        with TemporaryDirectory() as folder:
            workspace = FakeWorkspace(Path(folder))
            original = (workspace.root / "store.js").read_bytes()
            seen = []

            def run_tests():
                text = (workspace.root / "store.js").read_text(encoding="utf-8")
                seen.append(text)
                # This fake test only notices the request path changing.
                return result('"/items"' in text)

            summary = check(workspace, run_tests)
            self.assertEqual(summary["status"], "ok")
            self.assertEqual(summary["caught"], 1)
            self.assertEqual(summary["survivors"], summary["mutants"] - 1)
            self.assertIn("Your tests still pass when", summary["message"])
            self.assertIn("line 11: `set({ items: [] });` removed", summary["message"])
            self.assertEqual((workspace.root / "store.js").read_bytes(), original)
            self.assertEqual(len(seen), summary["mutants"] + 1)

    def test_failing_tests_are_not_checked(self):
        with TemporaryDirectory() as folder:
            workspace = FakeWorkspace(Path(folder))
            summary = check(workspace, lambda: result(False))
            self.assertEqual(summary["status"], "tests_fail")

    def test_file_is_restored_when_a_run_fails(self):
        with TemporaryDirectory() as folder:
            workspace = FakeWorkspace(Path(folder))
            original = (workspace.root / "store.js").read_bytes()
            calls = []

            def run_tests():
                calls.append(1)
                if len(calls) == 2:
                    raise RuntimeError("jest crashed")
                return result(True)

            with self.assertRaises(RuntimeError):
                check(workspace, run_tests)
            self.assertEqual((workspace.root / "store.js").read_bytes(), original)
