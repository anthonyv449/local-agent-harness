"""Read-only access to an operator-selected set of committed source files."""
import os
from pathlib import Path
import re
import shutil
import subprocess

SEARCH_INTENTS = ("auto", "definition", "usage", "request", "handler")
SEARCH = {
    "name": "search_source",
    "description": "Search approved source files by a short literal identifier. Returns file IDs and line numbers.",
    "parameters": {
        "type": "object", "properties": {"query": {"type": "string", "description": "One code identifier or short literal."}},
        "required": ["query"], "additionalProperties": False,
    },
}
READ = {
    "name": "read_source",
    "description": "Read numbered lines from a file ID returned by search_source.",
    "parameters": {
        "type": "object",
        "properties": {
            "file_id": {"type": "string"}, "start_line": {"type": "integer"},
            "line_count": {"type": "integer", "minimum": 1, "maximum": 20},
        },
        "required": ["file_id", "start_line", "line_count"], "additionalProperties": False,
    },
}
READ_CANDIDATE = {
    "name": "read_candidate",
    "description": "Open a search candidate by ID. Optionally read its adjacent window.",
    "parameters": {
        "type": "object",
        "properties": {
            "candidate_id": {"type": "string"},
            "window": {"type": "string", "enum": ["match", "previous", "next"]},
        },
        "required": ["candidate_id"], "additionalProperties": False,
    },
}
LINK_KINDS = ("ui_call", "fetch", "route")
CLAIM = {
    "name": "claim_link",
    "description": (
        "Claim one trace link after reading its line. ui_call: a line in the screen file where the "
        "component or its route loader calls the store, such as store.loadThings() or useThingStore(), "
        "not the line that declares the component or loader. fetch: the store line that sends the "
        "HTTP request, such as fetch(...). route: the backend HttpTrigger line with its Route."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "link": {"type": "string", "enum": list(LINK_KINDS)},
            "file_id": {"type": "string"}, "line": {"type": "integer", "minimum": 1},
        },
        "required": ["link", "file_id", "line"], "additionalProperties": False,
    },
}
CLAIM_MISSING = {
    "name": "claim_missing_link",
    "description": (
        "Declare that a screen has no backend route, after claiming its fetch. Accepted only when the "
        "claimed fetch loads from the site host rather than calling the API."
    ),
    "parameters": {
        "type": "object", "properties": {"link": {"type": "string", "enum": ["route"]}},
        "required": ["link"], "additionalProperties": False,
    },
}
MISSING = ("none", 0)
_API_REQUEST = re.compile(r"\bwithApiPath\s*\(")
_HOST_REQUEST = re.compile(r"\bwithHostPath\s*\(")
# Shape checks use only the claimed line, never expected answers.
_REQUEST = re.compile(r"\b(?:fetch|axios(?:\.\w+)?|withApiPath|withHostPath)\s*\(")
# A call such as store.load(x), useStore(), or loadArticles(). Keywords like async and if are not calls.
_CALL = re.compile(
    r"(?<![\w$.])(?!(?:async|function|if|for|while|switch|catch|return)\b)[A-Za-z_$][\w$]*(?:\.[\w$]+)*\s*\("
)
_DECLARATION = re.compile(
    r"^\s*(?:import\b|export\s+(?:default\s+)?(?:function|class)\b|function\b|class\b"
    r"|(?:export\s+)?(?:const|let|var)\s+[\w$]+\s*=\s*(?:async\s*)?(?:\(|function\b|[\w$]+\s*=>))"
)
# A line whose only store use is getState() reads the store without calling an action (decision T033).
_STATE_ONLY = re.compile(r"\.getState\s*\(\s*\)\s*;?\s*$")
_ROUTE = re.compile(r"\[\s*HttpTrigger\s*\(.*\bRoute\s*=", re.I)
TOOLS = [{"type": "function", "function": definition} for definition in (SEARCH, READ)]
INTENT_SEARCH = {
    **SEARCH,
    "description": "Find source by identifier or literal. Optionally rank matches by intent.",
    "parameters": {
        **SEARCH["parameters"],
        "properties": {
            **SEARCH["parameters"]["properties"],
            "intent": {"type": "string", "enum": list(SEARCH_INTENTS)},
        },
    },
}


class CommittedSources:
    def __init__(
        self, files: dict[str, str], *, rank_search_hits: bool = False,
        intent_search: bool = False, candidate_reads: bool = False,
        enumerate_routes: bool = False, window_lead: int = 3, claim_links: bool = False,
        window_trail: int = 5, split_member_queries: bool = False, route_hint: bool = False,
        chain_check: bool = False, allow_missing_links: bool = False,
    ):
        self._files = {key: text.splitlines() for key, text in files.items()}
        self.rank_search_hits = rank_search_hits
        if candidate_reads and not intent_search:
            raise ValueError("Candidate reads need grouped source search.")
        self.intent_search = intent_search
        self.candidate_reads = candidate_reads
        self.enumerate_routes = enumerate_routes
        # Lines shown before a search hit. Calls that build a request often sit a few
        # lines above the identifier that matched, so a wider lead-in is opt-in.
        if not 1 <= window_lead <= 10:
            raise ValueError("Window lead must be between 1 and 10 lines.")
        self.window_lead = window_lead
        if not 1 <= window_trail <= 10:
            raise ValueError("Window trail must be between 1 and 10 lines.")
        self.window_trail = window_trail
        self.claim_links = claim_links
        # A dotted query such as store.loadThing only matches call sites. Searching the member
        # name also finds its definition in the store.
        self.split_member_queries = split_member_queries
        if route_hint and not enumerate_routes:
            raise ValueError("The route hint needs route enumeration.")
        self.route_hint = route_hint
        if chain_check and not claim_links:
            raise ValueError("The chain check needs link claims.")
        self.chain_check = chain_check
        if allow_missing_links and not claim_links:
            raise ValueError("Missing links need link claims.")
        self.allow_missing_links = allow_missing_links
        self._claims: dict[str, tuple[str, int]] = {}
        self._candidates: dict[str, tuple[str, int, int]] = {}

    def reset_candidates(self) -> None:
        self._candidates.clear()
        self._claims.clear()

    def accepted_claims(self) -> dict[str, tuple[str, int]]:
        return dict(self._claims)

    def claim(self, args: object, observed: dict[str, set[int]]) -> tuple[bool, str, str]:
        """Accept a link claim if its line was read in this run and has the link's shape."""
        if not self.claim_links or not isinstance(args, dict) or set(args) != {"link", "file_id", "line"}:
            raise ValueError("Invalid claim arguments.")
        link, key, line = args["link"], args["file_id"], args["line"]
        if link not in LINK_KINDS or not isinstance(key, str) or type(line) is not int:
            raise ValueError("Invalid claim arguments.")
        if key not in self._files:
            return False, "unknown_file", "That file ID is not in the approved catalog."
        if line not in observed.get(key, set()):
            return False, "unread_line", "Read that line before claiming it."
        text, repo = self._files[key][line - 1], key.split("/", 1)[0]
        # Hints describe only the claimed line's own shape, never where the right line is.
        hint = ""
        if link == "route":
            if repo != "api":
                hint = "A route link must be in the API repository."
            elif not _ROUTE.search(text):
                hint = "That line has no HttpTrigger attribute with a Route."
                if self.route_hint:
                    hint += " Search with intent handler to list the backend HTTP routes."
        elif link == "fetch":
            if repo != "website":
                hint = "A fetch link must be in the website repository."
            elif not _REQUEST.search(text):
                hint = "That line sends no HTTP request such as fetch(...)."
        elif repo != "website" or "/store/" in key or "/stores/" in key:
            hint = "A ui_call link must be in a screen file, not the API or a store file."
        elif _DECLARATION.search(text):
            hint = ("That line declares a component, loader, or import. Claim the line inside it "
                    "that calls the store.")
        elif _REQUEST.search(text):
            hint = "That line sends a request. Claim it as fetch, or claim the screen's call to the store."
        elif not _CALL.search(text):
            hint = "That line makes no call. Claim the line where the screen or its loader calls the store."
        elif _STATE_ONLY.search(text):
            hint = ("That line only reads the store's state. Claim the line that calls a store action "
                    "or the store hook.")
        if hint:
            return False, "shape_mismatch", hint
        if self.chain_check:
            chain = self._chain_problem(link, key, line)
            if chain:
                return False, "chain_mismatch", chain
        self._claims[link] = (key, line)
        return True, "accepted", ""

    def missing_route_possible(self) -> bool:
        """True once the accepted fetch loads from the site host rather than the API."""
        fetch = self._claims.get("fetch")
        if not self.allow_missing_links or fetch is None or fetch == MISSING:
            return False
        text = self._files[fetch[0]][fetch[1] - 1]
        return bool(_HOST_REQUEST.search(text)) and not _API_REQUEST.search(text)

    def claim_missing(self, args: object) -> tuple[bool, str, str]:
        """Accept a missing route only when the accepted fetch does not call the API."""
        if not self.allow_missing_links or args != {"link": "route"}:
            raise ValueError("Invalid missing-link arguments.")
        fetch = self._claims.get("fetch")
        if fetch is None or fetch == MISSING:
            return False, "needs_fetch", "Claim the screen's fetch first."
        text = self._files[fetch[0]][fetch[1] - 1]
        if _API_REQUEST.search(text) or not _HOST_REQUEST.search(text):
            return False, "calls_api", ("The accepted fetch calls the API, so a backend route exists. "
                                        "Find and claim it.")
        self._claims["route"] = MISSING
        return True, "accepted", ""

    def _called_method(self, key: str, line: int) -> str:
        """The store method a UI line calls, such as loadThing in store.loadThing(slug)."""
        names = [name for name in re.findall(r"\.([A-Za-z_$][\w$]*)\s*\(", self._files[key][line - 1])
                 if name != "getState"]
        return names[-1] if names else ""

    def _method_body(self, key: str, name: str) -> range | None:
        lines = self._files[key]
        start = re.compile(r"^(\s*)(?:async\s+)?" + re.escape(name)
                           + r"\s*(?::\s*(?:async\s*)?(?:\(|function\b|[\w$]+\s*=>)|\()")
        for index, text in enumerate(lines):
            match = start.match(text)
            if match:
                indent = len(match[1])
                for end in range(index + 1, len(lines)):
                    stripped = lines[end].strip()
                    if stripped and len(lines[end]) - len(lines[end].lstrip()) <= indent:
                        return range(index + 1, end + 2)
                return range(index + 1, len(lines) + 1)
        return None

    def _chain_problem(self, link: str, key: str, line: int) -> str:
        # Uses only the model's own accepted claims and the claimed lines, never expected answers.
        pairs = {"fetch": "ui_call", "ui_call": "fetch"}
        other = self._claims.get(pairs.get(link, ""))
        if other is None:
            return ""
        (ui_key, ui_line), (fetch_key, fetch_line) = (
            (other, (key, line)) if link == "fetch" else ((key, line), other))
        method = self._called_method(ui_key, ui_line)
        body = self._method_body(fetch_key, method) if method else None
        if body is None or fetch_line in body:
            return ""
        return (f"The UI call uses {method}, and that request is outside {method} in the store. "
                f"Claim the request inside {method}." if link == "fetch" else
                f"The accepted fetch is outside {method}, the store method this line calls.")

    def candidate_ids(self) -> tuple[str, ...]:
        return tuple(self._candidates)

    def route_candidates(self, prior_ids: frozenset[str]) -> tuple[str, ...]:
        return tuple(
            candidate for candidate, (file_id, start, end) in self._candidates.items()
            if candidate not in prior_ids and re.search(
                r"\broute\s*=", "\n".join(self._files[file_id][start - 1:end]), re.I
            )
        )

    def candidate_schema(self, allowed_ids: tuple[str, ...] | None = None) -> dict:
        ids = self.candidate_ids() if allowed_ids is None else allowed_ids
        if not ids or not set(ids) <= self._candidates.keys():
            raise ValueError("Search must issue a candidate before a read.")
        parameters = READ_CANDIDATE["parameters"]
        return {
            **READ_CANDIDATE,
            "parameters": {
                **parameters,
                "properties": {
                    **parameters["properties"],
                    "candidate_id": {"type": "string", "enum": list(ids)},
                },
            },
        }

    def resolve_candidate(self, args: object) -> dict:
        if not self.candidate_reads or not isinstance(args, dict):
            raise ValueError("Candidate read is unavailable.")
        if "candidate_id" not in args or set(args) - {"candidate_id", "window"}:
            raise ValueError("Invalid candidate arguments.")
        key, window = args["candidate_id"], args.get("window", "match")
        if not isinstance(key, str) or key not in self._candidates:
            raise PermissionError("Candidate ID was not issued by search.")
        file_id, start, end = self._candidates[key]
        if window == "previous":
            start, end = max(1, start - 6), start - 1
        elif window == "next":
            start, end = end + 1, min(len(self._files[file_id]), end + 6)
        elif window != "match":
            raise ValueError("Invalid adjacent window.")
        if start > end:
            raise ValueError("No adjacent lines in that direction.")
        return {"file_id": file_id, "start_line": start, "line_count": end - start + 1}

    @classmethod
    def load(
        cls, snapshots: dict[str, tuple[Path, str, tuple[str, ...]]], *,
        rank_search_hits: bool = False, intent_search: bool = False, candidate_reads: bool = False,
        enumerate_routes: bool = False, window_lead: int = 3, claim_links: bool = False,
        window_trail: int = 5, split_member_queries: bool = False, route_hint: bool = False,
        chain_check: bool = False, allow_missing_links: bool = False,
    ):
        git = shutil.which("git")
        if git is None:
            raise ValueError("Git is required.")
        env = dict(os.environ, GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
                   GIT_OPTIONAL_LOCKS="0")
        files = {}
        for repo, (root, commit, paths) in snapshots.items():
            if not re.fullmatch(r"[0-9a-f]{40}", commit):
                raise ValueError("Expected a pinned Git commit.")
            for path in paths:
                ref = f"{commit}:{path}"
                command = [git, "-C", str(root), "cat-file"]
                options = {"check": True, "capture_output": True, "timeout": 5, "env": env}
                size = int(subprocess.run([*command, "-s", ref], **options).stdout)
                if size > 64 * 1024:
                    raise ValueError("Approved source exceeds size limit.")
                blob = subprocess.run([*command, "blob", ref], **options).stdout
                files[f"{repo}/{path}"] = blob.decode("utf-8-sig")
        return cls(files, rank_search_hits=rank_search_hits, intent_search=intent_search,
                   candidate_reads=candidate_reads, enumerate_routes=enumerate_routes,
                   window_lead=window_lead, claim_links=claim_links, window_trail=window_trail,
                   split_member_queries=split_member_queries, route_hint=route_hint,
                   chain_check=chain_check, allow_missing_links=allow_missing_links)

    def call(self, name: str, args: object) -> str:
        if not isinstance(args, dict):
            raise ValueError("Expected an argument object.")
        search_keys = {"query", "intent"} if self.intent_search else {"query"}
        if name == "search_source" and "query" in args and set(args) <= search_keys:
            query = args["query"]
            if not isinstance(query, str) or not 1 <= len(query.strip()) <= 120:
                raise ValueError("Invalid literal query.")
            query = query.casefold().strip()
            note = ""
            if self.split_member_queries and re.fullmatch(r"[\w$]+(?:\.[\w$]+)+", query):
                member = query.rsplit(".", 1)[1]
                note = f"Searched the member name {member} for {query}.\n"
                query = member
            if self.intent_search:
                intent = args.get("intent", "auto")
                if intent not in SEARCH_INTENTS:
                    raise ValueError("Invalid search intent.")
                if intent == "handler" and self.enumerate_routes:
                    return note + self._route_search(query)
                return note + self._intent_search(query, intent)
            if self.rank_search_hits:
                return self._ranked_search(query)
            matches = []
            for key, lines in sorted(self._files.items()):
                file_matches = 0
                for number, line in enumerate(lines, 1):
                    if query in line.casefold():
                        matches.append(f"{key}:{number}: {line[:240]}")
                        file_matches += 1
                        if len(matches) == 16:
                            return "\n".join(matches)
                        if file_matches == 4:
                            break
            return "\n".join(matches) or "No matches."
        if name == "read_source" and set(args) == {"file_id", "start_line", "line_count"}:
            key, start, count = (args[k] for k in ("file_id", "start_line", "line_count"))
            if not isinstance(key, str) or key not in self._files:
                raise PermissionError("Source ID is outside the approved catalog.")
            if type(start) is not int or type(count) is not int or start < 1 or not 1 <= count <= 20:
                raise ValueError("Invalid line range.")
            lines = self._files[key][start - 1:start - 1 + count]
            return "\n".join(f"{key}:{number}: {line[:240]}"
                             for number, line in enumerate(lines, start)) or "No lines in range."
        raise ValueError("Unknown tool or extra arguments.")


    def _ranked_search(self, query: str) -> str:
        def priority(line: str) -> int:
            if re.search(r"\broute\s*=|\[\s*(?:function|httptrigger)\s*\(", line, re.I):
                return 0
            if re.search(r"\b(?:function|export|public|async)\b", line, re.I):
                return 1
            return 2

        files = []
        for key, lines in sorted(self._files.items()):
            hits = [(priority(line), number, line)
                    for number, line in enumerate(lines, 1) if query in line.casefold()]
            if hits:
                files.append((min(hit[0] for hit in hits), key, sorted(hits)))
        results = []
        for _, key, hits in sorted(files)[:4]:
            candidates = "\n".join(f"  {number}: {line.strip()[:160]}"
                                   for _, number, line in hits[:3])
            results.append(f"File ID: {key}\n{candidates}")
        return "\n".join(results) or "No matches."


    def _intent_search(self, query: str, intent: str) -> str:
        exact = re.compile(r"(?<![\w$])" + re.escape(query) + r"(?![\w$])")

        def priority(line: str) -> int:
            route = re.search(r"\broute\s*=|\[\s*(?:function|httptrigger)\s*\(", line, re.I)
            definition = re.search(r"\b(?:function|export|public|class)\b", line, re.I)
            request = re.search(r"\b(?:fetch|withApiPath|axios(?:\.\w+)?|sendAsync)\s*\(", line, re.I)
            call = re.search(r"[\w$.)]+\s*\(", line)
            preferred = {
                "auto": route or definition or request,
                "definition": definition,
                "usage": call and not definition and not route,
                "request": request,
                "handler": route,
            }
            return 0 if preferred[intent] else 1

        files = []
        for key, lines in self._files.items():
            hits = sorted(
                (0 if exact.search(line.casefold()) else 1, priority(line), number)
                for number, line in enumerate(lines, 1) if query in line.casefold()
            )
            if hits:
                files.append((hits[0][:2], key, hits))

        # Give each repository one slot before filling the remaining slots by rank.
        by_rank = sorted(files)
        first_by_repo = {}
        for item in by_rank:
            first_by_repo.setdefault(item[1].split("/", 1)[0], item)
        chosen = list(first_by_repo.values())[:4]
        chosen.extend(item for item in by_rank if item not in chosen and len(chosen) < 4)
        results = []
        windows = []
        for _, key, hits in chosen:
            selected = []
            for _, _, number in hits:
                start, end = max(1, number - self.window_lead), min(len(self._files[key]), number + self.window_trail)
                if any(start <= old_end and end >= old_start for _, old_start, old_end in selected):
                    continue
                selected.append((number, start, end))
                if len(selected) == 2:
                    break
            windows.append((key, selected))
        for rank in range(2):
            for key, selections in windows:
                if rank >= len(selections):
                    continue
                number, start, end = selections[rank]
                lines = self._files[key]
                excerpt = "\n".join(f"  {n}: {lines[n - 1].strip()[:120]}"
                                    for n in range(max(1, number - 1), min(len(lines), number + 1) + 1))
                label = self._candidate_label(key, start, end)
                results.append(f"{label}File ID: {key} | candidate lines {start}-{end}\n{excerpt}")
        return "\n".join(results) or "No matches."


    def _candidate_label(self, file_id: str, start: int, end: int) -> str:
        if not self.candidate_reads:
            return ""
        candidate_id = f"C{len(self._candidates) + 1}"
        self._candidates[candidate_id] = (file_id, start, end)
        return f"Candidate {candidate_id} | "

    def _route_search(self, query: str) -> str:
        term = re.sub(r"[^\w]", "", query)
        if not term:
            return "No matches."
        routes = []
        for key, lines in self._files.items():
            if not key.lower().endswith(".cs"):
                continue
            for index, line in enumerate(lines):
                if not re.match(r"^\s*\[\s*HttpTrigger\s*\(", line):
                    continue
                attribute = "\n".join(lines[index:index + 6]).split(")]", 1)[0]
                route = re.search(r'\bRoute\s*=\s*"([^"\r\n]+)"', attribute)
                if route is None:
                    continue
                path = route[1]
                method_names = re.findall(
                    r'"(get|post|put|patch|delete|head|options)"', attribute[:route.start()], re.I
                )
                first = max(0, index - 12)
                handler = ""
                for declaration in range(index - 1, first - 1, -1):
                    match = re.match(r'^\s*\[\s*Function\s*\(\s*"([^"]+)"', lines[declaration])
                    if match:
                        first, handler = declaration, match[1]
                        break
                segments = re.findall(r"[\w-]+", path.casefold().split("{", 1)[0])
                route_name = "".join(segments)
                handler_name = re.sub(r"[^\w]", "", handler.casefold())
                # With the route hint, a class or file name such as ArticleFunctions lists every
                # route in that file. Kept opt-in so earlier route-enumeration runs reproduce.
                stem = re.sub(r"[^\w]", "", key.rsplit("/", 1)[-1].rsplit(".", 1)[0].casefold())
                if term in segments:
                    priority = 0
                elif term in route_name:
                    priority = 1
                elif term in handler_name:
                    priority = 2
                elif self.route_hint and term == stem:
                    priority = 3
                else:
                    continue
                end = min(len(lines), index + 5)
                methods = "/".join(method.upper() for method in method_names) or "HTTP"
                routes.append((priority, key, first + 1, end, methods, path, handler))
        return "\n".join(
            f"{self._candidate_label(key, start, end)}File ID: {key} | candidate lines {start}-{end}"
            f" | {methods} {path} | {handler or 'handler name unavailable'}"
            for _, key, start, end, methods, path, handler in sorted(routes)[:6]
        ) or "No matches."
