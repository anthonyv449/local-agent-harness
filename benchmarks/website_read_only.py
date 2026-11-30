"""Run a bounded, read-only frontend-to-API trace on the approved snapshots."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

from agent_harness.committed_sources import (
    CLAIM, INTENT_SEARCH, LINK_KINDS, READ, READ_CANDIDATE, SEARCH, CommittedSources,
)
from agent_harness.ollama import APPROVED_MODELS, DEFAULT_MODEL, OllamaModel, request
from agent_harness.runtime import RunError, Turn, run

from website_tasks import (
    API_COMMIT, FRONT_COMMIT, PILOT_API_FILES, PILOT_WEBSITE_FILES, SHARED_API_FILES,
    SHARED_WEBSITE_FILES, TASKS, grade_control,
)

BOOKS_LINKS = TASKS["books"].links
TASK = TASKS["books"].question


def cites_line(
    answer: str, path: str, candidates: set[int], *, observed: set[int] | None = None,
) -> bool:
    # Accepts path:12, `path`:12, path#L12, and "path (line 12)" style citations.
    link = r"(?:\x60?:|#L|\x60?(?:\s*\(|\s*,\s*|\s+at\s+)lines?\s+)"
    pattern = re.escape(path) + link + r"([0-9]{1,7})(?:\s*[-\u2013\u2014]\s*(?:L)?([0-9]{1,7}))?"
    for first, last in re.findall(pattern, answer):
        start, end = int(first), int(last or first)
        if observed is not None and (
            end - start + 1 > len(observed)
            or not all(line in observed for line in range(start, end + 1))
        ):
            continue
        if any(start <= target <= end for target in candidates):
            return True
    return False


def check_citations(
    answer: str, reads: dict[str, set[int]], links=BOOKS_LINKS,
) -> tuple[str, bool] | None:
    missing_reads = []
    missing_cites = []
    observed_cites = []
    for label, path, expected in links:
        observed = reads.get(path, set())
        available = observed & expected
        if not available:
            missing_reads.append(label)
            continue
        refs = ", ".join(f"{path}:{line}" for line in sorted(available))
        observed_cites.append(f"{label} ({refs})")
        if not cites_line(answer, path, expected, observed=observed):
            missing_cites.append(label)
    if not missing_reads and not missing_cites:
        return None
    feedback = "Return the complete trace, including all three links. Format citations as file_id:line."
    if missing_reads:
        feedback += (
            " Still missing a source read for: " + ", ".join(missing_reads)
            + ". Choose a relevant file and line range, or refine the search for that link."
        )
    if observed_cites:
        feedback += " Observed citation anchors: " + "; ".join(observed_cites) + "."
    return feedback, not missing_reads


def link_progress(reads: dict[str, set[int]], links=BOOKS_LINKS) -> str:
    # Grader-assisted: whether a read covered an anchor comes from the expected lines.
    # Only link labels reach the model, never unread file IDs or line numbers.
    done = [label for label, path, expected in links if reads.get(path, set()) & expected]
    open_links = [label for label, _, _ in links if label not in done]
    if not open_links:
        return ("Link checklist: every required link now has source evidence. "
                "Answer with all three links and cite each as file_id:line.")
    return ("Link checklist. Read so far: " + (", ".join(done) or "none")
            + ". Still missing source evidence for: " + ", ".join(open_links)
            + ". Search or read for the missing links before answering.")


# The spec 003 result, confirmed twice on all five tasks (docs/experiments/website-trace-checkpoint.md).
# Checkout paths are not part of a preset. Flags given on the command line still apply.
PRESETS = {
    "spec003": {
        "generation_cap": 1024, "warm_up": True, "require_repository_reads": True,
        "structured_read_recovery": True, "intent_search": True, "candidate_reads": True,
        "constrain_candidates": True, "match_first": True, "shared_allowlist": True,
        "claim_links": True, "tool_budget": 20, "answer_retries": 4, "split_member_queries": True,
        "model": "qwen3:8b", "think": "off", "free_unread_claims": True, "enumerate_routes": True,
        "retry_empty": True, "route_hint": True, "chain_check": True, "seconds": 300,
        "allow_missing_links": True, "free_rejected_repeats": True,
    },
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frontend", type=Path, required=True)
    parser.add_argument("--api", type=Path, required=True)
    parser.add_argument("--evidence-control", action="store_true")
    parser.add_argument("--generation-cap", type=int, choices=(512, 1024, 2048, 4096), default=512)
    parser.add_argument("--num-ctx", type=int, choices=(4096, 8192, 16384), default=4096)
    parser.add_argument("--sampling", choices=("greedy", "qwen-thinking"), default="greedy")
    parser.add_argument("--warm-up", action="store_true")
    parser.add_argument("--require-repository-reads", action="store_true")
    parser.add_argument("--focus-read-after-search", action="store_true")
    parser.add_argument("--structured-read-recovery", action="store_true")
    parser.add_argument("--rank-search-hits", action="store_true")
    parser.add_argument("--intent-search", action="store_true")
    parser.add_argument("--check-source-citations", action="store_true")
    parser.add_argument("--task", choices=tuple(TASKS), default="books")
    parser.add_argument("--shared-allowlist", action="store_true")
    parser.add_argument("--trace-out", type=Path)
    parser.add_argument("--tool-budget", type=int, choices=range(1, 33), default=8, metavar="{1..32}")
    # Wall-clock deadline per run. 120 s matches every earlier experiment; raise it with this flag.
    parser.add_argument("--seconds", type=float, default=120)
    parser.add_argument("--recovery-budget", type=int, choices=range(0, 32), default=0, metavar="{0..31}")
    parser.add_argument("--recover-missing-links", action="store_true")
    parser.add_argument("--claim-links", action="store_true")
    parser.add_argument("--answer-retries", type=int, choices=range(0, 9), default=2, metavar="{0..8}")
    parser.add_argument("--free-repeat-reads", action="store_true")
    parser.add_argument("--search-guidance", action="store_true")
    parser.add_argument("--claim-progress", action="store_true")
    parser.add_argument("--split-member-queries", action="store_true")
    parser.add_argument("--claim-actions", action="store_true")
    parser.add_argument("--model", choices=tuple(APPROVED_MODELS), default=DEFAULT_MODEL)
    parser.add_argument("--think", choices=("on", "off"))
    parser.add_argument("--free-unread-claims", action="store_true")
    parser.add_argument("--retry-empty", action="store_true")
    parser.add_argument("--route-hint", action="store_true")
    parser.add_argument("--chain-check", action="store_true")
    parser.add_argument("--allow-missing-links", action="store_true")
    parser.add_argument("--free-rejected-repeats", action="store_true")
    parser.add_argument("--window-trail", type=int, choices=range(3, 11), default=5, metavar="{3..10}")
    parser.add_argument("--candidate-reads", action="store_true")
    parser.add_argument("--constrain-candidates", action="store_true")
    parser.add_argument("--match-first", action="store_true")
    parser.add_argument("--handler-intent-recovery", action="store_true")
    parser.add_argument("--handler-query", choices=("model", "task-keyword"), default="model")
    parser.add_argument("--enumerate-routes", action="store_true")
    parser.add_argument("--link-checklist", action="store_true")
    parser.add_argument("--window-lead", type=int, choices=range(3, 11), default=3,
                        metavar="{3..10}")
    parser.add_argument("--preset", choices=tuple(PRESETS))
    return parser


def parse_args(argv: list[str] | None = None) -> tuple[argparse.ArgumentParser, argparse.Namespace]:
    parser = build_parser()
    known, _ = parser.parse_known_args(argv)
    if known.preset:
        parser.set_defaults(**PRESETS[known.preset])
    return parser, parser.parse_args(argv)


def main():
    parser, args = parse_args()
    if not 1 <= args.seconds <= 900:
        parser.error("--seconds must be between 1 and 900.")
    if args.recovery_budget >= args.tool_budget:
        parser.error("The recovery budget must be smaller than the tool budget.")
    if args.claim_links and (args.link_checklist or args.check_source_citations or args.handler_intent_recovery):
        parser.error("Link claims replace the grader-assisted checklist, citation checks, and handler recovery.")
    if args.free_repeat_reads and not args.constrain_candidates:
        parser.error("Free repeat reads need constrained candidates.")
    if args.split_member_queries and not args.intent_search:
        parser.error("Member query splitting applies to intent search.")
    if args.route_hint and not (args.claim_links and args.enumerate_routes):
        parser.error("The route hint needs link claims and route enumeration.")
    if (args.allow_missing_links or args.free_rejected_repeats) and not args.claim_links:
        parser.error("Missing links and free rejected repeats need link claims.")
    if args.chain_check and not args.claim_links:
        parser.error("The chain check needs link claims.")
    if args.claim_actions and not args.claim_links:
        parser.error("Claim actions need link claims.")
    if args.claim_progress and not args.claim_links:
        parser.error("Claim progress needs link claims.")
    if args.window_trail != 5 and not args.intent_search:
        parser.error("Window trail applies to intent search windows.")
    if args.search_guidance and not (args.claim_links and args.intent_search):
        parser.error("Search guidance needs link claims and intent search.")
    if args.claim_links and not args.candidate_reads:
        parser.error("Link claims need candidate reads.")
    if args.recovery_budget and not (args.check_source_citations or args.claim_links):
        parser.error("Reserved recovery needs citation checks or link claims.")
    if args.recover_missing_links and not (args.recovery_budget and args.constrain_candidates):
        parser.error("Missing-link recovery needs a recovery budget and constrained candidates.")
    if args.link_checklist and not args.check_source_citations:
        parser.error("The link checklist needs citation checks.")
    if args.window_lead != 3 and not args.intent_search:
        parser.error("Window lead applies to intent search windows.")
    if args.enumerate_routes and not (args.handler_intent_recovery or args.recover_missing_links
                                      or args.claim_links):
        parser.error("Route enumeration applies to handler-intent or missing-link recovery.")
    if args.handler_query != "model" and not args.handler_intent_recovery:
        parser.error("Handler query mode requires handler-intent recovery.")
    if args.handler_intent_recovery and not (args.constrain_candidates and args.check_source_citations):
        parser.error("Handler recovery needs constrained candidates and citation checks.")
    if args.match_first and not args.candidate_reads:
        parser.error("Match-first requires candidate reads.")
    if args.constrain_candidates and not args.candidate_reads:
        parser.error("Candidate constraints require candidate reads.")
    if args.candidate_reads and (not args.intent_search or args.evidence_control):
        parser.error("Candidate reads require native intent search.")
    if args.evidence_control and args.task != "books":
        parser.error("Preselected excerpts are available only for the Books control.")
    task = TASKS[args.task]
    task_text, links = task.question, task.links
    if task.role != "tuning" and not args.shared_allowlist:
        parser.error("Held-out and control tasks run only with the shared allowlist.")
    if args.link_checklist and not links:
        parser.error("The control task has no links for a checklist.")
    if args.shared_allowlist:
        website_files, api_files = SHARED_WEBSITE_FILES, SHARED_API_FILES
    else:
        website_files, api_files = PILOT_WEBSITE_FILES + task.pilot_extra, PILOT_API_FILES
    if args.evidence_control and any((args.require_repository_reads, args.focus_read_after_search,
                                      args.structured_read_recovery, args.check_source_citations)):
        parser.error("Source tool policies apply only to native tool runs.")

    if args.structured_read_recovery and not args.require_repository_reads:
        parser.error("Structured read recovery needs required repository reads.")

    trace = args.trace_out.open("w", encoding="utf-8", newline="\n") if args.trace_out else None

    def record(event):
        line = json.dumps(event)
        print(line, flush=True)
        if trace is not None:
            trace.write(line + "\n")
            trace.flush()

    try:
        sources = CommittedSources.load({
            "website": (args.frontend, FRONT_COMMIT, website_files),
            "api": (args.api, API_COMMIT, api_files),
        }, rank_search_hits=args.rank_search_hits, intent_search=args.intent_search,
            candidate_reads=args.candidate_reads, enumerate_routes=args.enumerate_routes,
            window_lead=args.window_lead, claim_links=args.claim_links, window_trail=args.window_trail,
            split_member_queries=args.split_member_queries, route_hint=args.route_hint,
            chain_check=args.chain_check, allow_missing_links=args.allow_missing_links)
        think = None if args.think is None else args.think == "on"
        model = OllamaModel(num_predict=args.generation_cap, model=args.model, think=think,
                            num_ctx=args.num_ctx, sampling=args.sampling)
        digest = model.verify_local_model(10)
        version = request("/api/version", 10)["version"]
        if args.warm_up:
            # Warm the model under test, not the default model.
            OllamaModel(model=args.model, think=think, num_ctx=args.num_ctx, sampling=args.sampling).chat(
                [{"role": "user", "content": "Reply with OK."}], [], 60)
    except (OSError, ValueError, subprocess.SubprocessError, RunError) as error:
        record({"event": "setup_failure", "code": getattr(error, "code", type(error).__name__)})
        return 1

    record({"event": "pilot", "task": args.task, "task_role": task.role,
            "allowlist": "shared" if args.shared_allowlist else "pilot", "model": model.name, "digest": digest, "runtime": version,
            "options": model.options, "commits": {"website": FRONT_COMMIT, "api": API_COMMIT},
            "mode": "evidence_control" if args.evidence_control else "native_tools",
            "require_repository_reads": args.require_repository_reads,
            "focus_read_after_search": args.focus_read_after_search,
            "structured_read_recovery": args.structured_read_recovery,
            "rank_search_hits": args.rank_search_hits, "intent_search": args.intent_search,
            "check_source_citations": args.check_source_citations, "candidate_reads": args.candidate_reads,
            "constrain_candidates": args.constrain_candidates, "match_first": args.match_first,
            "handler_intent_recovery": args.handler_intent_recovery,
            "handler_query": args.handler_query, "enumerate_routes": args.enumerate_routes,
            "link_checklist": args.link_checklist, "window_lead": args.window_lead,
            "tool_budget": args.tool_budget, "deadline_s": args.seconds,
            "recovery_budget": args.recovery_budget, "recover_missing_links": args.recover_missing_links,
            "claim_links": args.claim_links, "answer_retries": args.answer_retries,
            "free_repeat_reads": args.free_repeat_reads, "search_guidance": args.search_guidance,
            "claim_progress": args.claim_progress, "window_trail": args.window_trail,
            "split_member_queries": args.split_member_queries, "claim_actions": args.claim_actions,
            "think": args.think, "sampling": args.sampling, "free_unread_claims": args.free_unread_claims,
            "retry_empty": args.retry_empty, "route_hint": args.route_hint, "chain_check": args.chain_check,
            "allow_missing_links": args.allow_missing_links,
            "free_rejected_repeats": args.free_rejected_repeats,
            "preset": args.preset,
            "grader_assisted": bool(args.check_source_citations or args.link_checklist
                                    or args.handler_intent_recovery)})
    read_tool = READ_CANDIDATE if args.candidate_reads else READ

    def available_read_tool() -> dict:
        return sources.candidate_schema() if args.constrain_candidates else read_tool

    def select_source_read(messages: list[dict], timeout: float) -> Turn:
        selection = model.chat(
            [*messages, {"role": "user", "content": (
                "Choose one relevant candidate ID from the search results to open. "
                if args.candidate_reads else
                "Choose one relevant file ID from the search results and a line range to inspect. "
                "Return only the requested structured read selection."
            )}],
            [], timeout, response_schema=available_read_tool()["parameters"],
        )
        try:
            arguments = json.loads(selection.content)
        except (ValueError, RecursionError):
            raise RunError("malformed_read_selection") from None
        return Turn(calls=[{"function": {"name": read_tool["name"], "arguments": arguments}}],
                    metrics=selection.metrics, recovery=True)

    handler_needed = handler_attempted = False
    before_handler_search = None

    def parse_action(text: str) -> dict:
        try:
            parsed = json.loads(text)
        except (ValueError, RecursionError):
            raise RunError("malformed_source_action") from None
        if not isinstance(parsed, dict):
            raise RunError("malformed_source_action")
        return parsed

    def verify_source_answer(answer: str, reads: dict[str, set[int]]) -> tuple[str, bool] | None:
        nonlocal handler_needed
        if not links:
            return None
        _, path, expected = links[-1]
        handler_needed = not (expected & reads.get(path, set()))
        return check_citations(answer, reads, links)

    class HandlerFollowup:
        name = model.name

        def chat(self, messages, tools, timeout):
            nonlocal before_handler_search
            if before_handler_search is None:
                return model.chat(messages, tools, timeout)
            ids = sources.route_candidates(before_handler_search)
            before_handler_search = None
            record({"event": "handler_candidate_followup", "candidate_count": len(ids)})
            if not ids:
                return model.chat(messages, tools, timeout)
            schema = sources.candidate_schema(ids)["parameters"]
            schema["properties"] = {"candidate_id": schema["properties"]["candidate_id"]}
            response = model.chat(
                [*messages, {"role": "user", "content": (
                    "Choose one of the handler search candidates that declares the requested HTTP route."
                )}], [], timeout, response_schema=schema,
            )
            selection = parse_action(response.content)
            if set(selection) != {"candidate_id"} or selection["candidate_id"] not in ids:
                raise RunError("invalid_handler_candidate")
            return Turn(calls=[{"function": {"name": "read_candidate", "arguments": selection}}],
                        metrics=response.metrics, recovery=True)
    def select_source_action(messages: list[dict], timeout: float) -> Turn:
        nonlocal handler_attempted, before_handler_search
        if args.handler_intent_recovery and handler_needed and not handler_attempted:
            handler_attempted = True
            metrics = {}
            if args.handler_query == "task-keyword":
                query = task.keyword
            else:
                selection = model.chat(
                    [*messages, {"role": "user", "content": (
                        "The backend trigger is still unverified. Pick a short feature or route identifier "
                        "for a handler-intent search. Return only the literal query."
                    )}], [], timeout, response_schema=SEARCH["parameters"],
                )
                query = parse_action(selection.content).get("query")
                metrics = selection.metrics
            if not isinstance(query, str) or not query.strip() or len(query.strip()) > 120:
                raise RunError("invalid_handler_query")
            before_handler_search = frozenset(sources.candidate_ids())
            record({"event": "handler_intent_recovery_requested"})
            return Turn(calls=[{"function": {
                "name": "search_source", "arguments": {"query": query, "intent": "handler"},
            }}], metrics=metrics, recovery=True)
        search = INTENT_SEARCH if args.intent_search else SEARCH
        schema = {"oneOf": [
            {"type": "object", "properties": {
                "name": {"type": "string", "enum": [tool["name"]]},
                "arguments": tool["parameters"],
            }, "required": ["name", "arguments"], "additionalProperties": False}
            for tool in (available_read_tool(), search, *((CLAIM,) if args.claim_links else ()))
        ]}
        selection = model.chat(
            [*messages, {"role": "user", "content": (
                "Choose one action to find the missing link. Read a relevant candidate range, "
                "search for a better identifier"
                + (", or claim a link whose line you have read" if args.claim_links else "")
                + ". Output only the structured action."
            )}], [], timeout, response_schema=schema,
        )
        try:
            action = json.loads(selection.content)
        except (ValueError, RecursionError):
            raise RunError("malformed_source_action") from None
        allowed = (read_tool["name"], "search_source", *(("claim_link",) if args.claim_links else ()))
        if not isinstance(action, dict) or action.get("name") not in allowed:
            raise RunError("malformed_source_action")
        return Turn(calls=[{"function": action}], metrics=selection.metrics, recovery=True)

    link_intents = {0: "usage", 1: "request", 2: "handler"}
    recovery_state = {"tried": set(), "pending": None}

    def link_missing(index: int, reads: dict[str, set[int]]) -> bool:
        if args.claim_links:
            # Uses only the model's own accepted claims, never expected lines.
            return LINK_KINDS[index] not in sources.accepted_claims()
        # Grader-assisted, like the citation checks: missing links come from expected lines.
        _, path, expected = links[index]
        return not expected & reads.get(path, set())

    def claim_progress(reads: dict[str, set[int]]) -> str:
        # Not grader-assisted: reports only the model's own accepted claims.
        accepted = sources.accepted_claims()
        missing = [kind for kind in LINK_KINDS if kind not in accepted]
        # Wait until both repositories have been opened, so progress does not cut exploration short.
        if not missing or not {key.split("/", 1)[0] for key in reads} >= {"website", "api"}:
            return ""
        return ("Accepted claims so far: " + (", ".join(accepted) or "none") + ". Still unclaimed: "
                + ", ".join(missing) + ". If a line you have read is one of these links, claim it now.")

    def claim_feedback(answer: str, reads: dict[str, set[int]]) -> tuple[str, bool] | None:
        missing = [kind for kind in LINK_KINDS if kind not in sources.accepted_claims()]
        if not missing:
            return None
        return ("Claims are still needed for: " + ", ".join(missing) + ". Read the line for each "
                "link, then call claim_link before answering.", False)

    def recover_missing_links(messages: list[dict], reads: dict[str, set[int]], timeout: float):
        pending = recovery_state["pending"]
        recovery_state["pending"] = None
        if pending is not None:
            index, before = pending
            ids = (sources.route_candidates(before) if link_intents[index] == "handler"
                   else tuple(i for i in sources.candidate_ids() if i not in before))
            record({"event": "link_recovery_candidates", "link": index, "candidate_count": len(ids)})
            if ids:
                schema = sources.candidate_schema(ids)["parameters"]
                schema["properties"] = {"candidate_id": schema["properties"]["candidate_id"]}
                response = model.chat([*messages, {"role": "user", "content": (
                    f"Choose the search candidate most likely to contain the {links[index][0]}."
                )}], [], timeout, response_schema=schema)
                selection = parse_action(response.content)
                if set(selection) != {"candidate_id"} or selection["candidate_id"] not in ids:
                    raise RunError("invalid_recovery_candidate")
                return Turn(calls=[{"function": {"name": "read_candidate", "arguments": selection}}],
                            metrics=response.metrics, recovery=True)
        for index, (_, path, expected) in enumerate(links):
            if index in recovery_state["tried"] or not link_missing(index, reads):
                continue
            recovery_state["tried"].add(index)
            recovery_state["pending"] = (index, frozenset(sources.candidate_ids()))
            record({"event": "link_recovery_search", "link": index, "intent": link_intents[index]})
            return Turn(calls=[{"function": {"name": "search_source", "arguments": {
                "query": task.keyword, "intent": link_intents[index],
            }}}], recovery=True)
        return None

    try:
        if args.evidence_control:
            selections = (
                ("website/remotes/books/index.js", 15, 17),
                ("website/remotes/books/store/useBookStore.js", 1, 17),
                ("api/BooksFunctions.cs", 43, 9),
            )
            observations = []
            for key, start, count in selections:
                observation = sources.call("read_source", {
                    "file_id": key, "start_line": start, "line_count": count,
                })
                observations.append(observation)
            task = (
                TASK.split("Start with", 1)[0]
                + "Use these numbered source excerpts as data. Keep the answer to three bullets.\n\n"
                + "\n\n".join(observations)
            )
            answer = run(model, task, None, record, seconds=args.seconds)
        else:
            required = task.required_repos if args.require_repository_reads else frozenset()
            answer = run(
                HandlerFollowup() if args.handler_intent_recovery else model,
                task_text, None, record, sources=sources, required_source_repos=required,
                focus_read_after_search=args.focus_read_after_search,
                select_source_read=select_source_read if args.structured_read_recovery else None,
                constrain_candidates=args.constrain_candidates, match_first=args.match_first,
                # In claim mode the action step uses no grader lines: handler recovery stays off.
                select_source_action=(select_source_action
                                      if args.check_source_citations or args.claim_actions else None),
                check_source_answer=(verify_source_answer if args.check_source_citations
                                     else claim_feedback if args.claim_links else None),
                source_progress=((lambda reads: link_progress(reads, links)) if args.link_checklist
                                 else claim_progress if args.claim_progress else None),
                tool_limit=args.tool_budget, seconds=args.seconds,
                recovery_tool_limit=args.recovery_budget, max_answer_retries=args.answer_retries,
                free_repeat_reads=args.free_repeat_reads, search_guidance=args.search_guidance,
                free_unread_claims=args.free_unread_claims, retry_empty_reply=args.retry_empty,
                free_rejected_repeats=args.free_rejected_repeats,
                on_exploration_exhausted=recover_missing_links if args.recover_missing_links else None,
            )
    except RunError:
        return 1
    # Score presence of the facts and verified anchor lines separately.
    if not links:
        facts = grade_control(answer)
    else:
        facts = {
            "component": bool(re.search(r"\b" + re.escape(task.facts["component"]) + r"\b", answer)),
            "store": task.facts["store"] in answer,
            "client_path": task.facts["client_path"] in answer,
            "http_method": bool(re.search(r"\b" + task.method + r"\b", answer, flags=re.I)),
            "handler": task.facts["handler"] in answer,
        }
        facts.update({
            f"{name}_anchor": cites_line(answer, file_id.split("/", 1)[1], expected)
            for name, (_, file_id, expected) in zip(("ui", "store", "api"), links)
        })
    record({"event": "checks", **facts})
    # The answer is reviewed directly. Persistent trace contains metadata and checks only.
    print(answer, file=sys.stderr)
    return 0 if all(facts.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
