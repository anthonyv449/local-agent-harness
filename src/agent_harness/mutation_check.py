"""Mutation feedback for agent-written tests (--mutation-check).

The harness makes small, generic changes to the code a test covers, one at a time, reruns the task's
tests, and reports the changes no test noticed. The changes come from fixed rules that know nothing
about any task or grader: remove a call statement, negate a condition, change one string, number or
boolean, or drop one property from an object passed to a call. Only the functions the test file calls are changed, and every file is restored exactly.
"""
from dataclasses import dataclass
import re

MAX_MUTANTS = 20  # every change costs one full test run, inside the agent's own deadline
MAX_REPORTED = 5

_CALLED = re.compile(r"\.\s*([A-Za-z_$][\w$]*)\s*\(")
_STRING = re.compile(r"""(["'])((?:(?!\1)[^\\\n]|\\.)*)\1""")
_NUMBER = re.compile(r"(?<![\w$.])(\d+)(?![\w$.])")
_BOOL = re.compile(r"\b(true|false)\b")
_CALL_STATEMENT = re.compile(r"^(await\s+)?[A-Za-z_$][\w$.]*\s*\(.*\)\s*;?$")
_SKIP_PREFIXES = ("import ", "export ", "//", "/*", "*", "console.", "return", "const ", "let ", "var ",
                  "throw ", "if ", "if(", "}", "{")
_LITERAL_OR_COMMENT = re.compile(
    r"""//[^\n]*|/\*[\s\S]*?\*/|"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|`(?:[^`\\]|\\[\s\S])*`""")
_CALLEE = re.compile(r"(?:(\bfunction)\s*)?([\w$]+|[)\]])\s*$")
_NOT_CALLEES = {"if", "for", "while", "switch", "catch", "with", "function", "return", "await", "typeof"}


@dataclass(frozen=True)
class Mutant:
    line: int  # 1-based
    kind: str
    before: str
    after: str
    dropped: str = ""  # the property a "drop" change takes out

    def describe(self) -> str:
        if self.kind == "remove":
            return f"line {self.line}: `{self.before.strip()}` removed"
        if self.kind == "drop":
            return f"line {self.line}: `{self.dropped}` left out of `{self.before.strip()}`"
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


def _mask(source: str) -> str:
    """The source at the same length, with strings and comments blanked so only real brackets remain."""
    def blank(match: re.Match) -> str:
        filler = " " if match.group().startswith("/") else "_"
        return re.sub(r"[^\n]", filler, match.group())
    return _LITERAL_OR_COMMENT.sub(blank, source)


def _split(masked: str, start: int) -> tuple[int, list[tuple[int, int]]] | None:
    """The closing position of the bracket at start, and the spans between its top-level commas."""
    depth, begin, parts = 0, start + 1, []
    for position in range(start, len(masked)):
        char = masked[position]
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
            if depth == 0:
                return position, [*parts, (begin, position)]
        elif char == "," and depth == 1:
            parts.append((begin, position))
            begin = position + 1
    return None


def _dropped_properties(source: str) -> dict[int, list[Mutant]]:
    """By 1-based line: changes that leave one property out of an object literal passed to a call.

    Changing a value shows that a test reads it. Leaving it out shows that the test would notice the
    code no longer setting it, which fails when the value was already there before the call."""
    masked, lines = _mask(source), source.splitlines()
    found: dict[int, list[Mutant]] = {}
    for paren in (index for index, char in enumerate(masked) if char == "("):
        callee = _CALLEE.search(masked, max(0, paren - 200), paren)
        if not callee or callee.group(1) or callee.group(2) in _NOT_CALLEES:
            continue
        call = _split(masked, paren)
        # A parameter list looks like a call until the body or arrow that follows it.
        if call is None or masked[call[0] + 1:].lstrip().startswith(("{", "=>")):
            continue
        for start, end in call[1]:
            brace = start + len(masked[start:end]) - len(masked[start:end].lstrip())
            if masked[brace:brace + 1] != "{":
                continue
            literal = _split(masked, brace)
            if literal is None or masked[literal[0] + 1:end].strip():
                continue
            for change in _drops_in(masked, lines, literal[1]):
                found.setdefault(change.line, []).append(change)
    return found


def _drops_in(masked: str, lines: list[str], spans: list[tuple[int, int]]) -> list[Mutant]:
    changes = []
    sole = sum(bool(masked[start:end].strip()) for start, end in spans) == 1
    for start, end in spans:
        text = masked[start:end]
        first, last = start + len(text) - len(text.lstrip()), start + len(text.rstrip())
        # A change edits one line, so a property that spans lines is left alone.
        if first >= last or text.lstrip().startswith("...") or "\n" in masked[first:last]:
            continue
        line_start = masked.rfind("\n", 0, first) + 1
        number = masked.count("\n", 0, first)
        line = lines[number]
        # Removing the whole statement already covers an object with a single property.
        if sole and _CALL_STATEMENT.match(line.strip()) and not line.strip().startswith(_SKIP_PREFIXES):
            continue
        cut_start, cut_end = first, last
        if masked[end] == ",":
            if "\n" in masked[last:end]:
                continue
            cut_end = end + 1
            while line[cut_end - line_start:cut_end - line_start + 1] == " ":
                cut_end += 1
        elif masked[start - 1] == "," and "\n" not in masked[start:first]:
            cut_start = start - 1
        after = line[:cut_start - line_start] + line[cut_end - line_start:]
        changes.append(Mutant(number + 1, "drop", line, after, line[first - line_start:last - line_start]))
    return changes


def mutants_for(source: str, names: set[str]) -> list[Mutant]:
    """Every change the rules allow, in source order. check() decides how many to try."""
    lines = source.splitlines()
    drops = _dropped_properties(source)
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
            found.extend(drops.get(number, ()))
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
    return found


def select(candidates: list[tuple[str, Mutant]], limit: int) -> list[tuple[str, Mutant]]:
    """At most limit changes, spread over the lines, so the end of a long function is not left out."""
    seen: dict[tuple[str, int], int] = {}
    ranked = []
    for order, (path, mutant) in enumerate(candidates):
        turn = seen[path, mutant.line] = seen.get((path, mutant.line), 0) + 1
        ranked.append((turn, order))
    return [candidates[order] for order in sorted(order for _, order in sorted(ranked)[:limit])]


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
    candidates = [(path, mutant) for path in sources
                  for mutant in mutants_for((workspace.root / path).read_bytes().decode("utf-8"), names)]
    chosen = select(candidates, MAX_MUTANTS)
    total, not_tried, survivors = len(chosen), len(candidates) - len(chosen), []
    for source_path in sources:
        target = workspace.root / source_path
        original = target.read_bytes()
        text = original.decode("utf-8")
        try:
            for mutant in (mutant for path, mutant in chosen if path == source_path):
                target.write_bytes(_apply(text, mutant).encode("utf-8"))
                if _passed(run_tests()):
                    survivors.append((source_path, mutant))
        finally:
            target.write_bytes(original)
    caught = total - len(survivors)
    if total == 0:
        return {"status": "no_mutants", "sources": sources, "mutants": 0, "caught": 0, "survivors": 0,
                "not_tried": 0,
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
        if any(mutant.kind == "drop" for _, mutant in survivors[:MAX_REPORTED]):
            message += (" When a property can be left out unnoticed, check whether it already had the expected "
                        "value before the call; if so, start that test from a different value.")
    if not_tried:
        message += f" {not_tried} more possible changes were not tried."
    return {"status": "ok", "sources": sources, "mutants": total, "caught": caught, "survivors": len(survivors),
            "not_tried": not_tried, "message": message}
