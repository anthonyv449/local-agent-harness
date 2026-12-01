"""Mutation feedback for agent-written tests (--mutation-check).

The harness makes small, generic changes to the code a test covers, one at a time, reruns the task's
tests, and reports the changes no test noticed. The changes come from fixed rules that know nothing
about any task or grader: remove a call statement, negate a condition, or change one string, number
or boolean. Only the functions the test file calls are changed, and every file is restored exactly.
"""
from dataclasses import dataclass
import re

MAX_MUTANTS = 12
MAX_REPORTED = 5

_CALLED = re.compile(r"\.\s*([A-Za-z_$][\w$]*)\s*\(")
_STRING = re.compile(r"""(["'])((?:(?!\1)[^\\\n]|\\.)*)\1""")
_NUMBER = re.compile(r"(?<![\w$.])(\d+)(?![\w$.])")
_BOOL = re.compile(r"\b(true|false)\b")
_CALL_STATEMENT = re.compile(r"^(await\s+)?[A-Za-z_$][\w$.]*\s*\(.*\)\s*;?$")
_SKIP_PREFIXES = ("import ", "export ", "//", "/*", "*", "console.", "return", "const ", "let ", "var ",
                  "throw ", "if ", "if(", "}", "{")


@dataclass(frozen=True)
class Mutant:
    line: int  # 1-based
    kind: str
    before: str
    after: str

    def describe(self) -> str:
        if self.kind == "remove":
            return f"line {self.line}: `{self.before.strip()}` removed"
        return f"line {self.line}: `{self.before.strip()}` changed to `{self.after.strip()}`"


def called_names(test_text: str) -> set[str]:
    return set(_CALLED.findall(test_text))


def function_spans(source: str, names: set[str]) -> list[tuple[int, int]]:
    """Line spans (0-based, inclusive) of functions or methods in source whose name the test calls."""
    lines = source.splitlines()
    spans = []
    for index, line in enumerate(lines):
        match = re.match(r"\s*(?:async\s+)?(?:function\s+)?([A-Za-z_$][\w$]*)\s*[:=(]", line)
        if not match or match.group(1) not in names or "{" not in "".join(lines[index:index + 3]):
            continue
        depth, started = 0, False
        for end in range(index, len(lines)):
            depth += lines[end].count("{") - lines[end].count("}")
            started = started or "{" in lines[end]
            if started and depth <= 0:
                spans.append((index, end))
                break
    return spans


def _negate_condition(line: str) -> str | None:
    start = line.find("if (")
    if start < 0:
        return None
    depth = 0
    for position in range(start + 3, len(line)):
        depth += {"(": 1, ")": -1}.get(line[position], 0)
        if depth == 0:
            condition = line[start + 4:position]
            return line[:start] + f"if (!({condition}))" + line[position + 1:]
    return None


def mutants_for(source: str, names: set[str]) -> list[Mutant]:
    lines = source.splitlines()
    spans = function_spans(source, names) or [(0, len(lines) - 1)]
    found: list[Mutant] = []
    for first, last in spans:
        for index in range(first + 1, last):  # skip the definition line and the closing brace
            line = lines[index]
            text = line.strip()
            if not text or text.startswith(("//", "/*", "*", "console.", "import ", "export ")):
                continue
            number = index + 1
            if text.startswith(("if (", "} else if (")):
                negated = _negate_condition(line)
                if negated:
                    found.append(Mutant(number, "negate", line, negated))
            if _CALL_STATEMENT.match(text) and not text.startswith(_SKIP_PREFIXES):
                found.append(Mutant(number, "remove", line, line[:len(line) - len(line.lstrip())] + ";"))
            string = _STRING.search(line)
            if string and not text.startswith(("import ", "console.")):
                quote, value = string.group(1), string.group(2)
                changed = line[:string.start()] + quote + value + "_changed" + quote + line[string.end():]
                found.append(Mutant(number, "string", line, changed))
            boolean = _BOOL.search(line)
            if boolean:
                flipped = "false" if boolean.group(1) == "true" else "true"
                found.append(Mutant(number, "boolean", line, line[:boolean.start()] + flipped + line[boolean.end():]))
            numeric = _NUMBER.search(line)
            if numeric:
                bumped = str(int(numeric.group(1)) + 1)
                found.append(Mutant(number, "number", line, line[:numeric.start()] + bumped + line[numeric.end():]))
    return found[:MAX_MUTANTS]


def _apply(source: str, mutant: Mutant) -> str:
    lines = source.splitlines(keepends=True)
    current = lines[mutant.line - 1]
    ending = current[len(current.rstrip("\r\n")):]
    lines[mutant.line - 1] = mutant.after + ending
    return "".join(lines)


def _passed(result) -> bool:
    return (not result.timed_out and result.exit_code == 0 and result.counts.get("numTotalTests", 0) > 0
            and result.counts.get("numFailedTests", 0) == 0)


def check(workspace, run_tests) -> dict:
    """Run the mutation check in the working copy. Returns a summary and the message for the agent."""
    tests = [path for path in workspace.writable if (workspace.root / path).is_file()]
    if not tests:
        return {"status": "no_tests", "message": "Write the test file first."}
    test_text = "\n".join((workspace.root / path).read_text(encoding="utf-8") for path in tests)
    sources = [path for test in tests for path in workspace.imports_of(test)
               if path in workspace.readable and ".test." not in path]
    if not sources:
        return {"status": "no_source", "message": "Your test imports none of the files you may read, so there "
                                                  "is no code under test to check."}
    if not _passed(run_tests()):
        return {"status": "tests_fail", "message": "Your tests do not pass on the real code yet. Fix them with "
                                                   "run_tests first, then run check_tests."}
    names = called_names(test_text)
    total, survivors = 0, []
    for source_path in sources:
        target = workspace.root / source_path
        original = target.read_bytes()
        text = original.decode("utf-8")
        try:
            for mutant in mutants_for(text, names)[:MAX_MUTANTS - total]:
                total += 1
                target.write_bytes(_apply(text, mutant).encode("utf-8"))
                if _passed(run_tests()):
                    survivors.append((source_path, mutant))
        finally:
            target.write_bytes(original)
    caught = total - len(survivors)
    if total == 0:
        return {"status": "no_mutants", "sources": sources, "mutants": 0, "caught": 0, "survivors": 0,
                "message": "Mutation check: found nothing to change in the code your tests call."}
    if not survivors:
        message = f"Mutation check: all {total} changes to the code under test made a test fail."
    else:
        shown = "\n".join(f"- {path} {mutant.describe()}" for path, mutant in survivors[:MAX_REPORTED])
        more = f"\n(and {len(survivors) - MAX_REPORTED} more)" if len(survivors) > MAX_REPORTED else ""
        message = (f"Mutation check: {caught} of {total} changes to the code under test made a test fail. "
                   f"Your tests still pass when:\n{shown}{more}\n"
                   "A test should fail for each of these changes, unless the change cannot affect behavior. "
                   "Add or fix assertions, then run run_tests and check_tests again.")
    return {"status": "ok", "sources": sources, "mutants": total, "caught": caught, "survivors": len(survivors),
            "message": message}
