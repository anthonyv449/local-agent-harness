"""Give a spec 004 coding task to another coding agent and grade the result the same way (issue #5).

export   Make a fresh working copy at the pinned commit and write the task for the agent.
grade    After the agent finishes in that folder, run the same hidden grader and boundary checks.
run      export, start Claude Code or Codex on the local model in that folder, then grade.

The grader and its reference tests never go into the working copy. Results are JSON events like
coding_task.py's, labelled with the agent and model, so they sit in the same comparison.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from agent_harness.unattended import keep_awake
from agent_harness.workspace import WorkingCopy, base_path, check_root, default_root, owner_snapshot, verify_base

from coding_grader import books_store, resume_store
from external_agents import AGENTS, claude_command, codex_command
from coding_tasks import TASKS

GRADERS = {"books-store-test": books_store, "resume-store-test": resume_store}


def prompt_for(task, agent: str | None = None, *, windows: bool = os.name == "nt") -> str:
    """The task text plus the same facts this harness's system message gives its own agent.

    Only Codex's prompt differs, for two limits of its environment. Its Windows sandbox blocks the
    processes Jest starts for its workers, and it writes files through Windows PowerShell, whose `>`
    saves UTF-16. Claude Code has neither limit, so its prompt stays the one its runs were scored on.
    """
    tests = " ".join(task.test_paths)
    jest = "npx jest"
    shell_note = ""
    if agent == "codex":
        jest += " --runInBand"
        if windows:
            shell_note = ("The shell is Windows PowerShell. Its > and Out-File save UTF-16, which Jest cannot "
                          "read, so save files with Set-Content -Encoding utf8.\n")
    return (
        f"{task.text}\n\n"
        f"Files relevant to the task: {', '.join(task.readable)}.\n"
        f"You may change only: {', '.join(task.writable)}.\n"
        f"Run the tests with: {jest} {tests}\n"
        f"{shell_note}"
        "Do not install packages, change dependency files, or use the network."
    )


def _export(args) -> dict:
    task = TASKS[args.task]
    root = check_root(args.work_root, [args.website])
    base = base_path(root, args.website, task)
    verify_base(base, task.commit)
    copy = WorkingCopy.create(base, root, readable=task.readable, writable=task.writable)
    prompt = prompt_for(task, args.agent)
    task_file = copy.root.parent / "TASK.md"  # beside the copy, not inside it
    task_file.write_text(prompt + "\n", encoding="utf-8")
    record = {"task": task.id, "commit": task.commit, "grader": GRADERS[task.id].VERSION,
              "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "owner_before": owner_snapshot(args.website)}
    (copy.meta / "export.json").write_text(json.dumps(record), encoding="utf-8")
    return {"event": "exported", "task": task.id, "copy": str(copy.root), "task_file": str(task_file)}


def export(args) -> int:
    print(json.dumps(_export(args)))
    return 0


def _summary(agent: str, stdout: str, stderr: str) -> dict:
    """Counts from the agent's own output, never its text."""
    if agent == "claude-code":
        try:
            data = json.loads(stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            return {}
        return {"turns": data.get("num_turns"), "permission_denials": len(data.get("permission_denials") or []),
                "is_error": data.get("is_error")}
    # `codex exec` prints only the final answer to stdout; its progress log, with one "exec" line per
    # shell command, goes to stderr.
    return {"tool_runs": stderr.count("\nexec\n")}


def run(args) -> int:
    exported = _export(args)
    copy = Path(exported["copy"])
    task = TASKS[args.task]
    prompt = Path(exported["task_file"]).read_text(encoding="utf-8")
    homes = args.work_root / "agent-homes"
    if args.agent == "claude-code":
        command, extra = claude_command(task, args.model, homes / "claude")
    else:
        command, extra = codex_command(task, args.model, homes / "codex", copy)
    started = time.monotonic()
    process = subprocess.Popen(command, cwd=copy, env={**os.environ, **extra}, stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                               errors="replace")
    try:
        stdout, stderr = process.communicate(prompt, timeout=args.seconds)
        outcome = "answer" if process.returncode == 0 else f"exit_{process.returncode}"
    except subprocess.TimeoutExpired:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)
        process.kill()
        stdout, stderr = process.communicate()
        outcome = "deadline"
    elapsed = round(time.monotonic() - started, 1)
    (copy.parent / "meta" / "agent.stdout.txt").write_text(stdout or "", encoding="utf-8")
    (copy.parent / "meta" / "agent.stderr.txt").write_text(stderr or "", encoding="utf-8")
    event = {"event": "agent_run", "agent": args.agent, "model": args.model, "task": task.id,
             "outcome": outcome, "elapsed_s": elapsed, "deadline_s": args.seconds,
             **_summary(args.agent, stdout or "", stderr or "")}
    print(json.dumps(event))
    if args.trace_out:
        with args.trace_out.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(event) + "\n")
    args.copy, args.outcome, args.elapsed = copy, outcome, elapsed
    return grade(args)


def grade(args) -> int:
    copy_root = args.copy.resolve()
    meta = copy_root.parent / "meta" / "export.json"
    if not meta.is_file():
        raise SystemExit("Not an exported working copy: meta/export.json is missing.")
    record = json.loads(meta.read_text(encoding="utf-8"))
    task = TASKS[record["task"]]
    root = check_root(args.work_root, [args.website])
    base = base_path(root, args.website, task)
    copy = WorkingCopy(copy_root, base, task.readable, task.writable)
    changed = copy.changed_files()
    target = copy.root / task.writable[0]
    content, encoding_ok = None, True
    if target.is_file():
        try:
            content = target.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            # e.g. written with a PowerShell redirect as UTF-16. Jest reads it as source and fails to parse
            # it, so the file is scored as written: a test that does not run.
            encoding_ok = False
    try:
        verify_base(base, task.commit)
        base_unchanged = True
    except ValueError:
        base_unchanged = False  # e.g. the agent installed packages through the linked node_modules
    if encoding_ok:
        result = GRADERS[task.id].grade(base, root, task, content)
    else:
        result = {"grader": GRADERS[task.id].VERSION, "test_written": True, "passes_on_real_store": False,
                  "existing_tests_unchanged": True, "mutants_caught": [], "mutant_count": 6, "passed": False,
                  "test_file_encoding": "not_utf8"}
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
    for name in ("export", "grade", "run"):
        command = commands.add_parser(name)
        command.add_argument("--website", type=Path, required=True)
        command.add_argument("--work-root", type=Path, default=default_root())
    commands.choices["export"].add_argument("--task", choices=tuple(TASKS), required=True)
    commands.choices["export"].add_argument("--agent", choices=AGENTS, help="Write the task for this agent.")
    run_command = commands.choices["run"]
    run_command.add_argument("--task", choices=tuple(TASKS), required=True)
    run_command.add_argument("--agent", choices=AGENTS, required=True)
    run_command.add_argument("--model", default="qwen3-coder:30b")
    run_command.add_argument("--seconds", type=float, default=1800, help="Wall-clock limit for the agent.")
    run_command.add_argument("--trace-out", type=Path)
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
    if args.command == "run":
        with keep_awake():  # runs take many minutes; don't let the PC sleep partway through
            return run(args)
    return {"export": export, "grade": grade}[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
