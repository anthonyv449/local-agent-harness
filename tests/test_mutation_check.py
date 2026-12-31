from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from agent_harness.commands import CommandResult
from agent_harness.mutation_check import (
    MAX_MUTANTS,
    called_names,
    check,
    function_spans,
    mutants_for,
    select,
)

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


def drops(source: str) -> list[tuple[int, str, str]]:
    return [(m.line, m.dropped, m.after.strip()) for m in mutants_for(source, {"run"}) if m.kind == "drop"]


def body(*lines: str) -> str:
    return "\n".join(("function run() {", *lines, "}")) + "\n"


class DropPropertyTests(TestCase):
    def test_each_property_of_an_object_argument_is_left_out_once(self):
        self.assertEqual(drops(body("  update({ first: a, second: 0, third: [1, 2] });")), [
            (2, "first: a", "update({ second: 0, third: [1, 2] });"),
            (2, "second: 0", "update({ first: a, third: [1, 2] });"),
            (2, "third: [1, 2]", "update({ first: a, second: 0 });")])

    def test_a_single_property_is_left_out_only_when_no_statement_removal_covers_it(self):
        self.assertEqual(drops(body("  update({ first: true });")), [])
        self.assertEqual(drops(body("  const r = send(url, { mode: 1 });")),
                         [(2, "mode: 1", "const r = send(url, {  });")])

    def test_objects_over_several_lines(self):
        self.assertEqual(drops(body("  update({", "    first: a, // note, with (brackets {", "    second: 0", "  });")),
                         [(3, "first: a", "// note, with (brackets {"), (4, "second: 0", "")])

    def test_brackets_and_commas_inside_strings_are_ignored(self):
        self.assertEqual(drops(body("  update({ first: \"a, }) {\", second: `b, ${c}` });")), [
            (2, 'first: "a, }) {"', "update({ second: `b, ${c}` });"),
            (2, "second: `b, ${c}`", 'update({ first: "a, }) {" });')])

    def test_only_objects_passed_to_calls_are_changed(self):
        for line in ("  const o = { first: 1, second: 2 };", "  const f = ({ first, second }) => first;",
                     "  function g({ first, second }) { return first; }", "  return { first: 1, second: 2 };",
                     "  if (first) { a, b }", "  update({ ...rest });",
                     "  items.map((x) => { a, b });"):
            self.assertEqual(drops(body(line)), [], line)

    def test_a_property_that_spans_lines_is_left_alone(self):
        self.assertEqual(drops(body("  update({ first: () => {", "    go();", "  }, second: 0 });")),
                         [(4, "second: 0", "} });")])


class SelectTests(TestCase):
    def test_the_limit_is_spread_over_lines_instead_of_cutting_the_end(self):
        source = body(*(f"  update({{ first: {n}, second: true }});" for n in range(10)))
        candidates = [("a.js", m) for m in mutants_for(source, {"run"})]
        self.assertGreater(len(candidates), 12)
        chosen = select(candidates, 12)
        self.assertEqual(len(chosen), 12)
        self.assertEqual({m.line for _, m in chosen}, set(range(2, 12)))
        self.assertEqual(chosen, [c for c in candidates if c in chosen])  # still in source order

    def test_everything_is_kept_within_the_limit(self):
        candidates = [("a.js", m) for m in mutants_for(STORE, {"load"})]
        self.assertEqual(select(candidates, len(candidates)), candidates)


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

    def test_a_value_that_was_already_there_is_reported(self):
        # Reads the value after the call but starts from the same value, so it only sees it change.
        with TemporaryDirectory() as folder:
            workspace = FakeWorkspace(Path(folder))
            store = workspace.root / "store.js"
            store.write_text(body("  update({ items: data, position: 0 });"), encoding="utf-8")
            (workspace.root / "tests" / "store.test.js").write_text("store.run();\n", encoding="utf-8")

            def run_tests(start):
                text = store.read_text(encoding="utf-8")
                position = 0 if "position: 0" in text else 1 if "position: 1" in text else start
                return result("items: data" in text and position == 0)

            weak = check(workspace, lambda: run_tests(start=0))
            self.assertEqual((weak["mutants"], weak["survivors"]), (4, 1))
            self.assertIn("line 2: `position: 0` left out of `update({ items: data, position: 0 });`", weak["message"])
            self.assertIn("start that test from a different value", weak["message"])
            strong = check(workspace, lambda: run_tests(start=2))
            self.assertEqual((strong["mutants"], strong["survivors"]), (4, 0))

    def test_changes_over_the_limit_are_reported_as_not_tried(self):
        with TemporaryDirectory() as folder:
            workspace = FakeWorkspace(Path(folder))
            source = body(*(f"  update({{ first: {n}, second: true }});" for n in range(10)))
            (workspace.root / "store.js").write_text(source, encoding="utf-8")
            (workspace.root / "tests" / "store.test.js").write_text("store.run();\n", encoding="utf-8")
            results = iter([result(True)])
            summary = check(workspace, lambda: next(results, result(False)))
            self.assertEqual((summary["mutants"], summary["survivors"]), (MAX_MUTANTS, 0))
            self.assertEqual(summary["not_tried"], len(mutants_for(source, {"run"})) - MAX_MUTANTS)
            self.assertIn(f"{summary['not_tried']} more possible changes were not tried", summary["message"])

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
