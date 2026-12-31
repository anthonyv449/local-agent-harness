"""The coding agent's tools: read, write, edit, run_tests, and check_tests (specs 004 and 005).

The permission boundary is the working copy's file lists and the task's fixed test command.
"""
from collections.abc import Callable
import re

from . import isolation_check as isolation
from . import mutation_check as mutation
from .coding_tools import CHECK_TOOL, CODING_TOOLS, EDIT_TOOL
from .commands import CommandResult, first_error, module_hint
from .tools import Reminder, ToolResult
from .workspace import WorkingCopy

# General test-writing conventions (--test-guidance). They name no project, library or task.
TEST_GUIDANCE = (
    "\n\nWhen you write tests:"
    "\n- Give every test a known starting state. Reset any shared or module-level state before each test,"
    " so no test depends on what an earlier test left behind."
    "\n- Make every assertion able to fail. Before checking that the code changes a value, set that value"
    " to something else, so the check proves the code did it."
    "\n- Check the exact values the code produces, such as the arguments it passes to a mocked function,"
    " not only that something was called."
    "\n- For each behavior you test, ask what change to the code would break it, and make sure a test would fail."
)


def _refusal_code(error: Exception) -> str | None:
    """The code for a request that was refused on purpose, or None when something broke.

    Refusals are plain errors whose text is a code. Errors from the operating system or a parser carry a
    message instead, which must not reach the trace because it can hold paths or file contents."""
    if isinstance(error, UnicodeError):
        return "not_utf8"
    if type(error) is PermissionError and error.errno is None:
        return str(error) or "path_not_allowed"
    if type(error) is ValueError and re.fullmatch(r"[a-z0-9_]*", str(error)):
        return str(error) or "invalid_arguments"
    return None


class CodingTools:
    def __init__(
        self, workspace: WorkingCopy, run_tests: Callable[[], CommandResult], *,
        allow_text_edits: bool = False, check_on_write: bool = False, module_hints: bool = False,
        read_imports: bool = False, edit_limit: bool = False, test_guidance: bool = False,
        mutation_check: bool = False, isolation_check: bool = False,
        keep_last_passing: bool = False,
        run_single: Callable[[str], CommandResult] | None = None,
    ):
        if isolation_check and run_single is None:
            raise ValueError("The isolation check needs a single-test runner.")
        if keep_last_passing and len(workspace.writable) != 1:
            raise ValueError("A passing checkpoint requires exactly one writable test file.")
        self.workspace = workspace
        self.keep_last_passing = keep_last_passing
        self._last_passing: str | None = None
        self.run_tests = run_tests
        self.run_single = run_single
        self.allow_text_edits = allow_text_edits
        self.check_on_write = check_on_write
        self.module_hints = module_hints
        self.read_imports = read_imports
        self.edit_limit = edit_limit
        self.test_guidance = test_guidance
        self.mutation_check = mutation_check
        self.isolation_check = isolation_check
        self._calls = {"read_file": self._read_file, "write_file": self._write_file, "run_tests": self._run_tests}
        if allow_text_edits:
            self._calls["replace_text"] = self._replace_text
        if mutation_check:
            self._calls["check_tests"] = self._check_tests
        # What this run has done so far. Reminders are based only on this.
        self._reads: set[str] = set()
        self._writes = 0
        self._tested_since_write = False
        self._checked_since_write = False
        self._last_tests_passed: bool | None = None
        self._last_test_error = ""
        self._isolation_note = ""
        self._reminded: set[str] = set()

    def schemas(self) -> list[dict]:
        return [*CODING_TOOLS, *([EDIT_TOOL] if self.allow_text_edits else []),
                *([CHECK_TOOL] if self.mutation_check else [])]

    def instructions(self) -> str:
        files, edits = self.workspace, self.allow_text_edits
        readable = ", ".join(files.readable + files.writable)
        if len(readable) > 1600 and files.patterns:
            readable = "matching text files at the pinned commit: " + ", ".join(files.patterns + files.writable)
        return (
            " You can read these files with read_file: " + readable
            + ". You can write only these with write_file: " + ", ".join(files.writable)
            + ". run_tests runs the task's tests. Run it after your last write, before answering."
            + (" Use replace_text for small fixes instead of rewriting the whole file." if edits else "")
            + (" replace_text is for a snippet; to change most of a file, use write_file." if edits and self.edit_limit else "")
            + (" Every write is followed by an automatic test run, and its result is in the reply."
               if self.check_on_write else "")
            + (TEST_GUIDANCE if self.test_guidance else "")
            + (" After run_tests passes, run check_tests to see whether your tests notice changes to the code,"
               " and strengthen them for what it reports." if self.mutation_check else "")
        )

    def before_answer(self) -> Reminder | None:
        if self._writes == 0 or not self._tested_since_write:
            if self._first("coding_reminder"):
                return Reminder("coding_reminder", (
                    "Write the file before answering." if self._writes == 0 else
                    "Run run_tests after your last write, then answer."
                ), {"writes": self._writes})
        if self._last_tests_passed is False and self._first("failed_test_reminder"):
            return Reminder("failed_test_reminder", (
                "The last test run failed"
                + (f" with: {self._last_test_error}" if self._last_test_error else "")
                + ". Read the files involved, fix the file, and run run_tests again before answering."
                + (f"\n{self._isolation_note}" if self._isolation_note else "")
            ))
        if (self.mutation_check and self._last_tests_passed and self._tested_since_write
                and not self._checked_since_write and self._first("mutation_reminder")):
            return Reminder("mutation_reminder", (
                "Your tests pass. Run check_tests to see whether they notice changes to the code, "
                "then answer."
            ))
        return None

    def _first(self, reminder: str) -> bool:
        if reminder in self._reminded:
            return False
        self._reminded.add(reminder)
        return True

    def execute(self, name: str, args: object) -> ToolResult:
        try:
            content, fields, hint = self._calls[name](args)
        except Exception as error:
            code = _refusal_code(error)
            if code is None:
                # Whatever broke may have changed files, so earlier test results no longer count.
                self._tested_since_write = self._checked_since_write = False
                raise
            return ToolResult(code, hint=(
                "old_text covers most of the file. Use write_file to rewrite it." if code == "edit_too_large" else ""
            ))
        return ToolResult("ok", content, "allowed", hint, fields)

    # Each call returns the text for the model, fields for the trace, and an optional hint.

    def _read_file(self, args) -> tuple[str, dict, str]:
        content = self.workspace.read(args)
        self._reads.add(args["path"])
        return content, {"path": args["path"]}, ""

    def _write_file(self, args) -> tuple[str, dict, str]:
        return self._after_write("Wrote", self.workspace.write(args))

    def _replace_text(self, args) -> tuple[str, dict, str]:
        return self._after_write("Edited", self.workspace.replace(args, max_share=0.5 if self.edit_limit else None))

    def _after_write(self, verb: str, written: dict) -> tuple[str, dict, str]:
        self._writes += 1
        self._tested_since_write = self._checked_since_write = False
        fields = {"path": written["path"], "written_bytes": written["bytes"], "written_lines": written["lines"]}
        content, hint = f"{verb} {written['path']}: {written['lines']} lines.", ""
        if self.read_imports:
            # Read what you import: name allowed files this file imports that were never read.
            unread = [f for f in self.workspace.imports_of(written["path"]) if f not in self._reads]
            fields["unread_imports"] = len(unread)
            if unread:
                hint = ("This file imports " + ", ".join(unread) + ", which you have not read. "
                        "Read it before running the tests.")
        if self.check_on_write:
            # Automatic check: the task's fixed test command, run by the harness.
            check, module_note = self._test()
            fields.update({"check_exit_code": check.exit_code, "check_passed": self._last_tests_passed,
                           "module_hint": bool(module_note)})
            content += (f" Automatic test run: {'passed' if self._last_tests_passed else 'failed'}, "
                        f"{check.counts.get('numPassedTests', 0)} of "
                        f"{check.counts.get('numTotalTests', 0)} tests passed."
                        + (f" First error: {self._last_test_error}" if self._last_test_error else ""))
        return content, fields, hint

    def _test(self) -> tuple[CommandResult, str]:
        """Run the task's tests and remember the result. Also returns any missing-module hint."""
        # Only full runs reach here, never a single-test rerun or a mutation probe.
        # Snapshot before Jest runs: test code can change its own file.
        candidate = None
        if self.keep_last_passing and self._writes:
            candidate = self.workspace.writable_content(self.workspace.writable[0])
        outcome = self.run_tests()
        self._tested_since_write = True
        self._last_tests_passed = (not outcome.timed_out and outcome.exit_code == 0
                                   and outcome.counts.get("numTotalTests", 0) > 0)
        if (candidate is not None and self._last_tests_passed
                and outcome.counts.get("numPassedTests", 0) > 0
                and not outcome.counts.get("numFailedTests") and not outcome.counts.get("numFailedTestSuites")):
            self._last_passing = candidate
        self._last_test_error = module_note = ""
        if not self._last_tests_passed:
            # The first error line, and with module_hints the allowed files named like a missing module.
            error = first_error(outcome.output)
            if self.module_hints:
                module_note = module_hint(error, self.workspace.readable + self.workspace.writable)
            self._last_test_error = f"{error} {module_note}".strip()
        return outcome, module_note

    def restore_last_passing(self) -> bool:
        """Select the last verified edit once the model is done, before any hidden grading."""
        if self._last_passing is None:
            return False
        path = self.workspace.writable[0]
        if self.workspace.writable_content(path) == self._last_passing:
            return False
        self.workspace.restore_checkpoint(path, self._last_passing)
        return True

    def _run_tests(self, args) -> tuple[str, dict, str]:
        if args != {}:
            raise ValueError("invalid_arguments")
        outcome, module_note = self._test()
        fields = {"exit_code": outcome.exit_code, "timed_out": outcome.timed_out, **outcome.counts,
                  "module_hint": bool(module_note)}
        self._isolation_note = ""
        if self.isolation_check and not self._last_tests_passed and not outcome.timed_out:
            # Rerun each failing test alone to tell shared state from a broken test.
            isolated = isolation.check(getattr(outcome, "failed_tests", []), self.run_single)
            self._isolation_note = isolated["note"]
            fields.update({"isolation_checked": isolated["checked"], "order_dependent": isolated["order_dependent"]})
        return (f"Exit code {outcome.exit_code}. Tests passed {outcome.counts.get('numPassedTests', 0)} of "
                f"{outcome.counts.get('numTotalTests', 0)}.\n"
                + (f"{module_note}\n" if module_note else "")
                + (f"{self._isolation_note}\n" if self._isolation_note else "") + outcome.output), fields, ""

    def _check_tests(self, args) -> tuple[str, dict, str]:
        if args != {}:
            raise ValueError("invalid_arguments")
        summary = mutation.check(self.workspace, self.run_tests)
        self._checked_since_write = summary["status"] == "ok"
        fields = {key: summary[key] for key in ("mutants", "caught", "survivors", "not_tried") if key in summary}
        return summary["message"], {**fields, "check_status": summary["status"]}, ""
