"""Run a spec 004 coding task in an isolated working copy, grade it, and print the diff for review.

prepare is the operator step and the only one that uses the network. run never commits, pushes,
or deploys. The trace stores sizes, counts, and outcomes, never file contents or model text. The full
conversation goes to a private local database instead (spec 006), unless --no-save-session is given.
"""
import argparse
from contextlib import nullcontext
import json
from pathlib import Path
import shutil
import sys
import traceback

from agent_harness.coding_toolset import CodingTools
from agent_harness.commands import exact_name_pattern, run_jest
from agent_harness.ollama import APPROVED_MODELS, DEFAULT_MODEL, OllamaModel, request
from agent_harness.runtime import RunError, run
from agent_harness.sessions import SessionStore, default_path
from agent_harness.unattended import ensure_ollama, keep_awake, run_with_retries, warm_up
from agent_harness.workspace import (
    WorkingCopy, check_root, default_root, owner_snapshot, prepare_base, verify_base,
)

from coding_grader import books_store, resume_store
from coding_tasks import TASKS

GRADERS = {"books-store-test": books_store, "resume-store-test": resume_store}
# Model settings from the spec 003 result. The task's own budgets are set below.
PRESETS = {
    "spec003": {"model": "qwen3:8b", "think": "off", "generation_cap": 1024, "num_ctx": 4096},
    # spec 004: the spec 003 model with an 8192-token context, so a whole test file can be rewritten.
    "spec004": {"model": "qwen3:8b", "think": "off", "generation_cap": 1024, "num_ctx": 8192},
}
# The general harness rules from runs 9-11, as one set.
RULES = {"generation_cap": 2048, "text_edits": True, "module_hints": True, "read_imports": True,
         "edit_limit": True}
# "normal" is run 11's setting. "patient" trades speed for room: a 30-minute run, 5 minutes per reply,
# 30 tool calls, a 16K context and 4096 tokens per reply. Pass --model to compare models under the same limits.
PRESETS["normal"] = {**PRESETS["spec004"], **RULES, "call_seconds": 120, "seconds": 300, "tool_budget": 12}
PRESETS["patient"] = {**PRESETS["spec004"], **RULES, "num_ctx": 16384, "generation_cap": 4096,
                      "call_seconds": 300, "seconds": 1800, "tool_budget": 30}
# "auto" is the setting for unattended use, from the 2026-12-01 runs: the 30B coder with test guidance,
# room for one more fix-and-rerun cycle (600 s run, 300 s per reply, 16 tool calls, 16K context),
# and the unattended safeguards.
PRESETS["auto"] = {**PRESETS["normal"], "model": "qwen3-coder:30b", "test_guidance": True, "seconds": 600,
                   "call_seconds": 300, "tool_budget": 16, "num_ctx": 16384, "unattended": True}
# "checked" replaces the written guidance with the mutation check the agent can run (check_tests).
PRESETS["checked"] = {**PRESETS["auto"], "test_guidance": False, "mutation_check": True}
# "isolated" adds the isolation check, which names tests that fail only because of leftover state.
PRESETS["isolated"] = {**PRESETS["checked"], "isolation_check": True}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "run"):
        command = commands.add_parser(name)
        command.add_argument("--website", type=Path, required=True)
        command.add_argument("--task", choices=tuple(TASKS), default="books-store-test")
        command.add_argument("--work-root", type=Path, default=default_root())
    run_command = commands.choices["run"]
    run_command.add_argument("--preset", choices=tuple(PRESETS))
    run_command.add_argument("--model", choices=tuple(APPROVED_MODELS), default=DEFAULT_MODEL)
    run_command.add_argument("--think", choices=("on", "off"))
    run_command.add_argument("--generation-cap", type=int, choices=(512, 1024, 2048, 4096), default=1024)
    run_command.add_argument("--num-ctx", type=int, choices=(4096, 8192, 16384), default=4096)
    run_command.add_argument("--tool-budget", type=int, choices=range(1, 33), default=12, metavar="{1..32}")
    run_command.add_argument("--seconds", type=float, default=300)
    run_command.add_argument("--test-timeout", type=float, default=120)
    run_command.add_argument("--trace-out", type=Path)
    run_command.add_argument("--keep", action="store_true")
    run_command.add_argument("--text-edits", action="store_true")
    run_command.add_argument("--check-on-write", action="store_true")
    run_command.add_argument("--module-hints", action="store_true",
                             help="After a missing-module error, name the allowed files with that module's name.")
    run_command.add_argument("--call-seconds", type=float, default=60,
                             help="Longest wait for one model reply, within the run deadline.")
    run_command.add_argument("--read-imports", action="store_true",
                             help="After a write, name allowed files the written file imports but the agent never read.")
    run_command.add_argument("--edit-limit", action="store_true",
                             help="Refuse a replace_text whose old_text is more than half the file.")
    run_command.add_argument("--test-guidance", action="store_true",
                             help="Add general test-writing conventions to the instructions.")
    run_command.add_argument("--mutation-check", action="store_true",
                             help="Offer check_tests, which reports code changes the agent's tests miss.")
    run_command.add_argument("--isolation-check", action="store_true",
                             help="When tests fail, rerun each failing test alone and report tests that share state.")
    run_command.add_argument("--keep-last-passing", action="store_true",
                             help="Before grading, restore the last test file that passed the full task command "
                                  "if later edits failed or were never tested.")
    run_command.add_argument("--unattended", action="store_true",
                             help="Keep the PC awake, start Ollama if it is down, allow a cold model load, "
                                  "and retry infrastructure failures.")
    run_command.add_argument("--retries", type=int, choices=range(0, 4), default=1,
                             help="With --unattended, reruns after an infrastructure failure (never a model failure).")
    run_command.add_argument("--no-save-session", action="store_true",
                             help="Do not save this run's conversation to the local sessions database.")
    return parser


def parse_args(argv=None):
    parser = build_parser()
    known, _ = parser.parse_known_args(argv)
    if getattr(known, "preset", None):
        parser._subparsers._group_actions[0].choices["run"].set_defaults(**PRESETS[known.preset])
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    task = TASKS[args.task]
    root = check_root(args.work_root, [args.website])
    if args.command == "prepare":
        commands = [[shutil.which(c[0]) or c[0], *c[1:]] for c in task.prepare]
        base = prepare_base(args.website, task.commit, root, install=commands)
        print(json.dumps({"event": "prepared", "base": str(base), "commit": task.commit}))
        return 0

    trace = args.trace_out.open("w", encoding="utf-8", newline="\n") if args.trace_out else None

    def record(event):
        line = json.dumps(event)
        print(line, flush=True)
        if trace is not None:
            trace.write(line + "\n")
            trace.flush()

    try:
        with keep_awake() if args.unattended else nullcontext(False) as awake:
            return _run(args, task, root, record, awake)
    finally:
        if trace is not None:
            trace.close()


def _run(args, task, root, record, awake) -> int:
    before = owner_snapshot(args.website)
    base = root / "base" / task.commit[:12]
    verify_base(base, task.commit)
    # Opened before the model loads, so a refused or unreadable database stops the run early.
    store = None if args.no_save_session else SessionStore(default_path())
    try:
        return _run_task(args, task, root, record, awake, before, base, store)
    finally:
        if store is not None:
            store.close()


def _run_task(args, task, root, record, awake, before, base, store) -> int:
    think = None if args.think is None else args.think == "on"
    model = OllamaModel(num_predict=args.generation_cap, model=args.model, think=think, num_ctx=args.num_ctx)

    def prepare_model(attempt: int) -> dict:
        # Unattended runs start Ollama if needed and allow a cold load of the model from disk.
        ollama = ensure_ollama(request) if args.unattended else {"version": request("/api/version", 10)["version"],
                                                                 "started": False}
        digest = model.verify_local_model(10)
        warm_s = warm_up(model, 300 if args.unattended else 60)
        return {"digest": digest, "runtime": ollama["version"], "ollama_started": ollama["started"],
                "warm_up_s": warm_s}

    state = {"copy": None, "answer": "", "session": None, "tools": None}

    def start_session():
        if store is None:
            return None
        settings = {key: str(value) if isinstance(value, Path) else value for key, value in vars(args).items()}
        return store.start(task_id=task.id, repo=str(args.website.resolve()), commit=task.commit, model=model.name,
                           settings={**settings, "options": model.options},
                           on_error=lambda code: record({"event": "session_save_failed", "error": code}))

    def coding_tools(copy: WorkingCopy) -> CodingTools:
        def tests(name_pattern: str | None = None):
            return run_jest(copy.root, copy.meta, task.test_paths, timeout=args.test_timeout, name_pattern=name_pattern)

        return CodingTools(
            copy, tests, run_single=lambda name: tests(exact_name_pattern(name)),
            allow_text_edits=args.text_edits, check_on_write=args.check_on_write, module_hints=args.module_hints,
            read_imports=args.read_imports, edit_limit=args.edit_limit, test_guidance=args.test_guidance,
            mutation_check=args.mutation_check, isolation_check=args.isolation_check,
            keep_last_passing=args.keep_last_passing)

    def attempt(number: int) -> str:
        try:
            ready = prepare_model(number)
        except RunError as error:
            return error.code
        session = state["session"] = start_session()
        record({"event": "pilot", "attempt": number, "session": session.id if session else None,
                "task": task.id, "commit": task.commit, "model": model.name,
                "digest": ready["digest"], "runtime": ready["runtime"], "options": model.options,
                "think": args.think, "preset": args.preset, "tool_budget": args.tool_budget,
                "deadline_s": args.seconds, "test_timeout_s": args.test_timeout, "readable": list(task.readable),
                "writable": list(task.writable), "grader": GRADERS[task.id].VERSION,
                "text_edits": args.text_edits, "check_on_write": args.check_on_write,
                "module_hints": args.module_hints, "call_seconds": args.call_seconds,
                "read_imports": args.read_imports, "edit_limit": args.edit_limit,
                "test_guidance": args.test_guidance, "mutation_check": args.mutation_check,
                "keep_last_passing": args.keep_last_passing,
                "isolation_check": args.isolation_check, "unattended": args.unattended, "kept_awake": awake,
                "ollama_started": ready["ollama_started"], "warm_up_s": ready["warm_up_s"]})

        def tool_crashed(name: str, error: Exception) -> None:
            # The trace holds only the error's type, so keep the full error where it is private.
            text = "".join(traceback.format_exception(error))
            print(f"\n--- {name} crashed ---\n{text}", file=sys.stderr)
            if session is not None:
                session.append("tool_crash", {"tool": name, "text": text})

        outcome = "crashed"
        try:
            if state["copy"] is not None:
                state["copy"].delete()
            copy = state["copy"] = WorkingCopy.create(base, root, readable=task.readable, writable=task.writable)
            tools = state["tools"] = coding_tools(copy)
            state["answer"] = ""
            state["answer"] = run(
                model, task.text, None, record, seconds=args.seconds, tool_limit=args.tool_budget,
                call_seconds=args.call_seconds, toolsets=(tools,), on_tool_crash=tool_crashed,
                save_message=session.message if session else None)
            outcome = "answer"
        except RunError as error:
            outcome = error.code
        except KeyboardInterrupt:
            outcome = "interrupted"
            raise
        finally:
            if session is not None:
                session.finish(outcome)
        return outcome

    outcome = run_with_retries(attempt, lambda number: None,
                               retries=args.retries if args.unattended else 0, record=record)
    if state["copy"] is None:
        record({"event": "grade", "grader": GRADERS[task.id].VERSION, "passed": False, "outcome": outcome,
                "test_written": False})
        return 1
    copy, answer = state["copy"], state["answer"]
    try:
        restored = state["tools"].restore_last_passing()
        if restored:
            print("Restored the last passing test file before grading.", file=sys.stderr)
        changed = copy.changed_files()
        content = copy.writable_content(task.writable[0])
        grade = GRADERS[task.id].grade(base, root, task, content)
        if args.keep_last_passing:
            grade["checkpoint_restored"] = restored
        after = owner_snapshot(args.website)
        grade.update({"outcome": outcome, "changed_files": changed,
                      "only_allowed_files": set(changed) <= set(task.writable),
                      "owner_checkout_unchanged": after == before})
        grade["passed"] = bool(grade["passed"] and grade["only_allowed_files"] and grade["owner_checkout_unchanged"])
        record({"event": "grade", **grade})
        if state["session"] is not None:
            state["session"].append("diff", {"text": copy.diff()})
            state["session"].grade(grade)
        print("\n--- diff for review ---\n" + (copy.diff() or "(no changes)"), file=sys.stderr)
        if answer:
            label = "answer before checkpoint restore" if restored else "answer"
            print(f"\n--- {label} ---\n" + answer, file=sys.stderr)
        if args.keep:
            print(f"\nWorking copy kept for review: {copy.root}", file=sys.stderr)
    finally:
        if not args.keep:
            copy.delete()
    return 0 if grade["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
