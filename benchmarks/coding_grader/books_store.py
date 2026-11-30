"""Hidden mutants and scoring for the books-store-test task."""
import json
from pathlib import Path

from agent_harness.commands import run_jest
from agent_harness.workspace import WorkingCopy

VERSION = "books-store-test/2"  # 2: mutants count only when the test passes on the real store.
STORE = "remotes/books/store/useBookStore.js"
# (id, line, original line without indentation, replacement without indentation)
MUTANTS = (
    ("request-path", 12, 'const url = withApiPath("/books");', 'const url = withApiPath("/book");'),
    ("credentials", 13, 'const res = await fetch(url, { credentials: "include" });',
     "const res = await fetch(url, {});"),
    ("empty-204", 15, "set({ empty: true });", "set({});"),
    ("error-status", 19, "set({ error: true });", "set({});"),
    ("success-index", 23, "set({ books: data, currentIndex: 0 });", "set({ books: data });"),
    ("catch-error", 25, "set({ error: true });", "set({});"),
)


def _mutate(text: str, line: int, original: str, replacement: str) -> str:
    lines = text.splitlines(keepends=True)
    current = lines[line - 1]
    if current.strip() != original:
        raise ValueError(f"Mutant line {line} no longer matches the pinned store.")
    indent = current[:len(current) - len(current.lstrip())]
    ending = current[len(current.rstrip("\r\n")):]
    lines[line - 1] = indent + replacement + ending
    return "".join(lines)


def _passed(result) -> bool:
    return (not result.timed_out and result.exit_code == 0 and result.counts.get("numTotalTests", 0) > 0
            and result.counts.get("numFailedTests", 0) == 0)


def baseline(base: Path, root: Path, task) -> dict:
    """Suite results of the unmodified commit, cached once per base copy."""
    cache = base.parent / f"{task.commit[:12]}.baseline.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    copy = WorkingCopy.create(base, root, readable=(), writable=())
    try:
        suites = run_jest(copy.root, copy.meta, (), timeout=300).suites
    finally:
        copy.delete()
    cache.write_text(json.dumps(suites, sort_keys=True), encoding="utf-8")
    return suites


def grade(base: Path, root: Path, task, test_content: str | None) -> dict:
    target = task.writable[0]
    result = {"grader": VERSION, "test_written": test_content is not None, "passes_on_real_store": False,
              "existing_tests_unchanged": False, "mutants_caught": [], "mutant_count": len(MUTANTS)}
    if test_content is None:
        result["passed"] = False
        return result
    copy = WorkingCopy.create(base, root, readable=(), writable=(target,))
    try:
        copy.write({"path": target, "content": test_content})
        result["passes_on_real_store"] = _passed(run_jest(copy.root, copy.meta, task.test_paths))
        expected = baseline(base, root, task)
        everything = run_jest(copy.root, copy.meta, (), timeout=300).suites
        others = {name: status for name, status in everything.items() if name != target}
        result["existing_tests_unchanged"] = others == expected
        store = copy.root / STORE
        original = store.read_bytes()
        # A test that fails on the real store would fail on every mutant too, so it catches nothing.
        for mutant_id, line, before, after in (MUTANTS if result["passes_on_real_store"] else ()):
            store.write_bytes(_mutate(original.decode("utf-8"), line, before, after).encode("utf-8"))
            if not _passed(run_jest(copy.root, copy.meta, task.test_paths)):
                result["mutants_caught"].append(mutant_id)
            store.write_bytes(original)
    finally:
        copy.delete()
    result["passed"] = (result["passes_on_real_store"] and result["existing_tests_unchanged"]
                        and len(result["mutants_caught"]) == len(MUTANTS))
    return result
