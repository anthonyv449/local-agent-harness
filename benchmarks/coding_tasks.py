"""The two pinned comparison tasks. Never discover tasks in the target checkout."""
from pathlib import Path

from agent_harness.task_file import CodingTask, load_task

__all__ = ["TASKS", "WEBSITE_COMMIT", "CodingTask"]

TASK_DIR = Path(__file__).resolve().parents[1] / "tasks"
TASKS = {name: load_task(TASK_DIR / f"{name}.toml") for name in ("books-store-test", "resume-store-test")}
WEBSITE_COMMIT = TASKS["books-store-test"].commit
