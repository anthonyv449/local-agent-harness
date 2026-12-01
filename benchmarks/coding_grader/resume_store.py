"""Hidden mutants and scoring for the held-out resume-store-test task.

Written after the Books runs and never used to tune the harness. Run it once per harness setting.
"""
from pathlib import Path

from .mutation import grade as _grade

VERSION = "resume-store-test/1"
STORE = "remotes/resume/store/useResumeStore.js"
# (id, line, original line without indentation, replacement without indentation)
MUTANTS = (
    ("request-path", 12, 'const res = await fetch(withHostPath("/resume.md"));',
     'const res = await fetch(withHostPath("/resume.txt"));'),
    ("error-status", 13, 'if (!res.ok) throw new Error("Failed to load resume.md");',
     'if (false) throw new Error("Failed to load resume.md");'),
    ("success-text", 15, "set({ resumeMarkdown: text, loading: false });", "set({ loading: false });"),
    ("success-loading", 15, "set({ resumeMarkdown: text, loading: false });", "set({ resumeMarkdown: text });"),
    ("catch-error", 18, "set({ error: error.message, loading: false });", "set({ loading: false });"),
    ("catch-loading", 18, "set({ error: error.message, loading: false });", "set({ error: error.message });"),
)


def grade(base: Path, root: Path, task, test_content: str | None) -> dict:
    return _grade(base, root, task, test_content, version=VERSION, source=STORE, mutants=MUTANTS)
