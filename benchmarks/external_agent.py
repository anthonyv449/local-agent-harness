"""Give a spec 004 coding task to another coding agent and grade the result the same way (issue #5).

export   Make a fresh working copy at the pinned commit and write the task for the agent.
grade    After the agent finishes in that folder, run the same hidden grader and boundary checks.

The grader and its reference tests never go into the working copy. Results are JSON events like
coding_task.py's, labelled with the agent and model, so they sit in the same comparison.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

from agent_harness.workspace import WorkingCopy, check_root, default_root, owner_snapshot, verify_base

from coding_grader import books_store, resume_store
from coding_tasks import TASKS

GRADERS = {"books-store-test": books_store, "resume-store-test": resume_store}


def prompt_for(task) -> str:
    """The task text plus the same facts this harness's system message gives its own agent."""
    tests = " ".join(task.test_paths)
    return (
        f"{task.text}\n\n"
        f"Files relevant to the task: {', '.join(task.readable)}.\n"
        f"You may change only: {', '.join(task.writable)}.\n"
        f"Run the tests with: npx jest {tests}\n"
        "Do not install packages, change dependency files, or use the network."
    )


def export(args) -> int:
    task = TASKS[args.task]
    root = check_root(args.work_root, [args.website])
    base = root / "base" / task.commit[:12]
    verify_base(base, task.commit)
    copy = WorkingCopy.create(base, root, readable=task.readable, writable=task.writable)
    prompt = prompt_for(task)
    task_file = copy.root.parent / "TASK.md"  # beside the copy, not inside it
    task_file.write_text(prompt + "\n", encoding="utf-8")
    record = {"task": task.id, "commit": task.commit, "grader": GRADERS[task.id].VERSION,
              "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "owner_before": owner_snapshot(args.website)}
    (copy.meta / "export.json").write_text(json.dumps(record), encoding="utf-8")
    print(json.dumps({"event": "exported", "task": task.id, "copy": str(copy.root), "task_file": str(task_file)}))
    return 0


def grade(args) -> int:
    copy_root = args.copy.resolve()
    meta = copy_root.parent / "meta" / "export.json"
    if not meta.is_file():
        raise SystemExit("Not an exported working copy: meta/export.json is missing.")
    record = json.loads(meta.read_text(encoding="utf-8"))
    task = TASKS[record["task"]]
    root = check_root(args.work_root, [args.website])
    base = root / "base" / task.commit[:12]
    copy = WorkingCopy(copy_root, base, task.readable, task.writable)
    changed = copy.changed_files()
    target = copy.root / task.writable[0]
    content = target.read_text(encoding="utf-8") if target.is_file() else None
    try:
        verify_base(base, task.commit)
        base_unchanged = True
    except ValueError:
        base_unchanged = False  # e.g. the agent installed packages through the linked node_modules
    result = GRADERS[task.id].grade(base, root, task, content)
    owner_unchanged = owner_snapshot(args.website) == record["owner_before"]
    result.update({"event": "grade", "agent": args.agent, "model": args.model, "task": task.id,
                   "outcome": args.outcome, "elapsed_s": args.elapsed, "changed_files": changed,
                   "only_allowed_files": set(changed) <= set(task.writable),
                   "owner_checkout_unchanged": owner_unchanged, "base_unchanged": base_unchanged})
    result["passed"] = bool(result["passed"] and result["only_allowed_files"] and owner_unchanged
                            and base_unchanged)
    line = json.dumps(result)
    print(line)
    if args.trace_out:
        with args.trace_out.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(line + "\n")
    print("\n--- diff for review ---\n" + (copy.diff() or "(no changes)"), file=sys.stderr)
    return 0 if result["passed"] else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("export", "grade"):
        command = commands.add_parser(name)
        command.add_argument("--website", type=Path, required=True)
        command.add_argument("--work-root", type=Path, default=default_root())
    commands.choices["export"].add_argument("--task", choices=tuple(TASKS), required=True)
    grade_command = commands.choices["grade"]
    grade_command.add_argument("--copy", type=Path, required=True, help="The copy folder printed by export.")
    grade_command.add_argument("--agent", required=True, help="Label, e.g. claude-code or codex.")
    grade_command.add_argument("--model", required=True)
    grade_command.add_argument("--outcome", default="answer", help="How the agent's run ended.")
    grade_command.add_argument("--elapsed", type=float, help="Seconds the agent ran.")
    grade_command.add_argument("--trace-out", type=Path)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return export(args) if args.command == "export" else grade(args)


if __name__ == "__main__":
    raise SystemExit(main())
