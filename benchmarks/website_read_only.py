"""Run a bounded, read-only frontend-to-API trace on the approved snapshots."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

from agent_harness.committed_sources import INTENT_SEARCH, READ, READ_CANDIDATE, SEARCH, CommittedSources
from agent_harness.ollama import OllamaModel, request
from agent_harness.runtime import RunError, Turn, run

FRONT_COMMIT = "bc8b54fc321bc1d521a2204c035fa7d72fd3ca91"
API_COMMIT = "e5ab641ca461aff4d019f3d967abd5f69d4da85b"
TASK = (
    "Trace the website's Books React screen to the Azure Functions handler that supplies its books. "
    "Give the component, the frontend store and request path, and the backend HTTP method, "
    "route template and handler name. Cite the committed UI, store, and API lines. "
    'Start with search_source({"query":"Books"}). Verify the relevant excerpts before answering.'
)


BOOKS_LINKS = (
    ("UI call into the store", "website/remotes/books/index.js", {25, 29}),
    ("frontend HTTP request", "website/remotes/books/store/useBookStore.js", {13}),
    ("backend route and handler", "api/BooksFunctions.cs", {45}),
)


ARTICLE_TASK = (
    "Trace the website's individual Article React screen to its Azure Functions handler. "
    "Give the component, frontend store and request path, backend HTTP method, route template, "
    "and handler name. Cite the committed UI call, fetch call, and API trigger. "
    'Start with search_source({"query":"Article"}). Verify the relevant excerpts before answering.'
)
ARTICLE_LINKS = (
    ("UI call into the store", "website/remotes/writings/Article.js", {19}),
    ("frontend HTTP request", "website/remotes/writings/store/useArticleStore.js", {20}),
    ("backend route and handler", "api/ArticleFunctions.cs", {41}),
)


def cites_line(
    answer: str, path: str, candidates: set[int], *, observed: set[int] | None = None,
) -> bool:
    link = r"(?::|#L|\x60?(?:\s*\(|\s*,\s*|\s+at\s+)lines?\s+)"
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frontend", type=Path, required=True)
    parser.add_argument("--api", type=Path, required=True)
    parser.add_argument("--evidence-control", action="store_true")
    parser.add_argument("--generation-cap", type=int, choices=(512, 1024), default=512)
    parser.add_argument("--warm-up", action="store_true")
    parser.add_argument("--require-repository-reads", action="store_true")
    parser.add_argument("--focus-read-after-search", action="store_true")
    parser.add_argument("--structured-read-recovery", action="store_true")
    parser.add_argument("--rank-search-hits", action="store_true")
    parser.add_argument("--intent-search", action="store_true")
    parser.add_argument("--check-source-citations", action="store_true")
    parser.add_argument("--task", choices=("books", "article"), default="books")
    parser.add_argument("--candidate-reads", action="store_true")
    parser.add_argument("--constrain-candidates", action="store_true")
    parser.add_argument("--match-first", action="store_true")
    parser.add_argument("--handler-intent-recovery", action="store_true")
    parser.add_argument("--handler-query", choices=("model", "task-keyword"), default="model")
    parser.add_argument("--enumerate-routes", action="store_true")
    parser.add_argument("--link-checklist", action="store_true")
    parser.add_argument("--window-lead", type=int, choices=range(3, 11), default=3,
                        metavar="{3..10}")
    args = parser.parse_args()
    if args.link_checklist and not args.check_source_citations:
        parser.error("The link checklist needs citation checks.")
    if args.window_lead != 3 and not args.intent_search:
        parser.error("Window lead applies to intent search windows.")
    if args.enumerate_routes and not args.handler_intent_recovery:
        parser.error("Route enumeration applies to handler-intent recovery.")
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
    task_text, links = (TASK, BOOKS_LINKS) if args.task == "books" else (ARTICLE_TASK, ARTICLE_LINKS)
    additional = ("remotes/writings/Article.js",) if args.task == "article" else ()
    if args.evidence_control and any((args.require_repository_reads, args.focus_read_after_search,
                                      args.structured_read_recovery, args.check_source_citations)):
        parser.error("Source tool policies apply only to native tool runs.")

    if args.structured_read_recovery and not args.require_repository_reads:
        parser.error("Structured read recovery needs required repository reads.")

    def record(event):
        print(json.dumps(event), flush=True)

    try:
        sources = CommittedSources.load({
            "website": (args.frontend, FRONT_COMMIT, (
                "remotes/books/index.js", "remotes/books/store/useBookStore.js",
                "ui-kit/src/hooks/useEnv.js", "remotes/writings/store/useArticleStore.js",
            ) + additional),
            "api": (args.api, API_COMMIT, ("BooksFunctions.cs", "ArticleFunctions.cs", "host.json")),
        }, rank_search_hits=args.rank_search_hits, intent_search=args.intent_search,
            candidate_reads=args.candidate_reads, enumerate_routes=args.enumerate_routes,
            window_lead=args.window_lead)
        model = OllamaModel(num_predict=args.generation_cap)
        digest = model.verify_local_model(10)
        version = request("/api/version", 10)["version"]
        if args.warm_up:
            OllamaModel().chat([{"role": "user", "content": "Reply with OK."}], [], 60)
    except (OSError, ValueError, subprocess.SubprocessError, RunError) as error:
        record({"event": "setup_failure", "code": getattr(error, "code", type(error).__name__)})
        return 1

    record({"event": "pilot", "task": args.task, "model": model.name, "digest": digest, "runtime": version,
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
            "link_checklist": args.link_checklist, "window_lead": args.window_lead})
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
                    metrics=selection.metrics)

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
                        metrics=response.metrics)
    def select_source_action(messages: list[dict], timeout: float) -> Turn:
        nonlocal handler_attempted, before_handler_search
        if args.handler_intent_recovery and handler_needed and not handler_attempted:
            handler_attempted = True
            metrics = {}
            if args.handler_query == "task-keyword":
                query = args.task.title()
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
            }}], metrics=metrics)
        search = INTENT_SEARCH if args.intent_search else SEARCH
        schema = {"oneOf": [
            {"type": "object", "properties": {
                "name": {"type": "string", "enum": [tool["name"]]},
                "arguments": tool["parameters"],
            }, "required": ["name", "arguments"], "additionalProperties": False}
            for tool in (available_read_tool(), search)
        ]}
        selection = model.chat(
            [*messages, {"role": "user", "content": (
                "Choose one action to find the missing link. Read a relevant candidate range, "
                "or search for a better identifier. Output only the structured action."
            )}], [], timeout, response_schema=schema,
        )
        try:
            action = json.loads(selection.content)
        except (ValueError, RecursionError):
            raise RunError("malformed_source_action") from None
        if not isinstance(action, dict) or action.get("name") not in (read_tool["name"], "search_source"):
            raise RunError("malformed_source_action")
        return Turn(calls=[{"function": action}], metrics=selection.metrics)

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
            answer = run(model, task, None, record)
        else:
            required = frozenset({"website", "api"}) if args.require_repository_reads else frozenset()
            answer = run(
                HandlerFollowup() if args.handler_intent_recovery else model,
                task_text, None, record, sources=sources, required_source_repos=required,
                focus_read_after_search=args.focus_read_after_search,
                select_source_read=select_source_read if args.structured_read_recovery else None,
                constrain_candidates=args.constrain_candidates, match_first=args.match_first,
                select_source_action=select_source_action if args.check_source_citations else None,
                check_source_answer=verify_source_answer if args.check_source_citations else None,
                source_progress=(lambda reads: link_progress(reads, links)) if args.link_checklist else None,
            )
    except RunError:
        return 1
    # Score presence of the facts and verified anchor lines separately.
    component, store, path, handler = (
        ("Books", "useBookStore", "/books", "SearchBooks") if args.task == "books"
        else ("Article", "useArticleStore", "/articles/", "GetArticles")
    )
    facts = {
        "component": bool(re.search(r"\b" + re.escape(component) + r"\b", answer)),
        "store": store in answer,
        "client_path": path in answer,
        "http_method": bool(re.search(r"\bGET\b", answer, flags=re.I)),
        "handler": handler in answer,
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
