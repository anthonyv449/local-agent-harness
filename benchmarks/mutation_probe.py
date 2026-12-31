"""Operator check: run the agent-facing test checks on a given test file, outside any agent run.

Usage:
  python benchmarks/mutation_probe.py --task books-store-test --test path\\to\\test.js            (mutation check)
  python benchmarks/mutation_probe.py --task books-store-test --test path\\to\\test.js --isolation (isolation check)
"""
import argparse
import json
import os
import time
from pathlib import Path

from coding_tasks import TASKS

from agent_harness import isolation_check
from agent_harness.commands import exact_name_pattern, run_jest
from agent_harness.mutation_check import check
from agent_harness.workspace import WorkingCopy, base_path, default_root, verify_base


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--website", type=Path, default=os.environ.get("LAH_WEBSITE", Path.home() / "Code" / "personal-website"))
    parser.add_argument("--task", choices=tuple(TASKS), required=True)
    parser.add_argument("--test", type=Path, required=True)
    parser.add_argument("--isolation", action="store_true", help="Run the isolation check instead.")
    args = parser.parse_args()
    task = TASKS[args.task]
    root = default_root()
    base = base_path(root, args.website, task)
    verify_base(base, task.commit)
    copy = WorkingCopy.create(base, root, readable=task.readable, writable=task.writable)
    try:
        copy.write({"path": task.writable[0], "content": args.test.read_text(encoding="utf-8")})
        run_all = lambda: run_jest(copy.root, copy.meta, task.test_paths, timeout=120)
        started = time.monotonic()
        if args.isolation:
            full = run_all()
            summary = isolation_check.check(
                full.failed_tests,
                lambda name: run_jest(copy.root, copy.meta, task.test_paths, timeout=120,
                                      name_pattern=exact_name_pattern(name)))
            summary["failed_in_full_run"] = full.failed_tests
            message = summary.pop("note") or "All tests pass; nothing to isolate."
        else:
            summary = check(copy, run_all)
            message = summary.pop("message")
        summary["seconds"] = round(time.monotonic() - started, 1)
        summary["changed_files"] = copy.changed_files()
        print(json.dumps(summary))
        print(message)
    finally:
        copy.delete()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
