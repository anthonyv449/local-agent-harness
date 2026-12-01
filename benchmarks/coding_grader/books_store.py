"""Hidden mutants and scoring for the books-store-test task."""
from pathlib import Path

from .mutation import _mutate, baseline, grade as _grade  # noqa: F401  (re-exported for tests)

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


def grade(base: Path, root: Path, task, test_content: str | None) -> dict:
    return _grade(base, root, task, test_content, version=VERSION, source=STORE, mutants=MUTANTS)
