"""Operator check: run the agent-facing mutation check on a given test file, outside any agent run.

Usage: python benchmarks/mutation_probe.py --task books-store-test --test path\\to\\test.js
"""
import argparse
import json
from pathlib import Path
import time

from agent_harness.commands import run_jest
from agent_harness.mutation_check import check
from agent_harness.workspace import WorkingCopy, default_root, verify_base

from coding_tasks import TASKS


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", choices=tuple(TASKS), required=True)
    parser.add_argument("--test", type=Path, required=True)
    args = parser.parse_args()
    task = TASKS[args.task]
    root = default_root()
    base = root / "base" / task.commit[:12]
    verify_base(base, task.commit)
    copy = WorkingCopy.create(base, root, readable=task.readable, writable=task.writable)
    try:
        copy.write({"path": task.writable[0], "content": args.test.read_text(encoding="utf-8")})
        started = time.monotonic()
        summary = check(copy, lambda: run_jest(copy.root, copy.meta, task.test_paths, timeout=120))
        summary["seconds"] = round(time.monotonic() - started, 1)
        summary["changed_files"] = copy.changed_files()
        print(json.dumps({k: v for k, v in summary.items() if k != "message"}))
        print(summary["message"])
    finally:
        copy.delete()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
