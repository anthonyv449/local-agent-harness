"""Website tracing tasks, approved file lists, and locked expected lines.

Expected lines stay in the grader. Held-out and control tasks were locked on 2026-11-28
before further strategy work (spec 003, research.md). Run them only at checkpoints.
"""
from dataclasses import dataclass
import re

FRONT_COMMIT = "bc8b54fc321bc1d521a2204c035fa7d72fd3ca91"
API_COMMIT = "e5ab641ca461aff4d019f3d967abd5f69d4da85b"

# The pilot's per-task lists. Kept so earlier experiments stay reproducible.
PILOT_WEBSITE_FILES = (
    "remotes/books/index.js", "remotes/books/store/useBookStore.js",
    "ui-kit/src/hooks/useEnv.js", "remotes/writings/store/useArticleStore.js",
)
PILOT_API_FILES = ("BooksFunctions.cs", "ArticleFunctions.cs", "host.json")

# One list for every task: screen and store files, the env helper, and every API file
# with an HTTP trigger. Users and Auth routes have no frontend caller and act as distractors.
SHARED_WEBSITE_FILES = (
    "remotes/books/index.js", "remotes/books/store/useBookStore.js",
    "remotes/home/index.js", "remotes/home/stores/useImageStore.js",
    "remotes/resume/index.js", "remotes/resume/store/useResumeStore.js",
    "remotes/writings/Article.js", "remotes/writings/index.js",
    "remotes/writings/store/useArticleStore.js", "ui-kit/src/hooks/useEnv.js",
)
SHARED_API_FILES = (
    "ArticleFunctions.cs", "AuthFunctions.cs", "BooksFunctions.cs", "HttpExample.cs",
    "Publishers/ArticleViewPublisher.cs", "UsersFunctions.cs", "host.json",
)

API_HANDLERS = (
    "SearchBooks", "GetArticles", "CreateArticle", "UpdateArticle", "DeleteArticle",
    "PublishArticleView", "GetUsers", "CreateUser", "UpdateUser", "DeleteUser",
)


@dataclass(frozen=True)
class Task:
    id: str
    role: str  # tuning, held-out, or control
    question: str
    keyword: str
    links: tuple[tuple[str, str, frozenset[int]], ...]
    facts: dict[str, str]
    method: str | None
    required_repos: frozenset[str]
    pilot_extra: tuple[str, ...] = ()


def _links(ui, fetch, route):
    labels = ("UI call into the store", "frontend HTTP request", "backend route and handler")
    return tuple((label, path, frozenset(lines)) for label, (path, lines) in zip(labels, (ui, fetch, route)))


_TRACE = (
    "Give the component, the frontend store and request path, and the backend HTTP method, "
    "route template and handler name. Cite the committed UI, store, and API lines. "
)

TASKS = {
    "books": Task(
        "books", "tuning",
        "Trace the website's Books React screen to the Azure Functions handler that supplies its books. "
        + _TRACE + 'Start with search_source({"query":"Books"}). Verify the relevant excerpts before answering.',
        "Books",
        # Line 20 is the loader's loadBooks call, the same kind of anchor as Article.js:19.
        # Added 2026-11-29 after review. Lines 25 and 29 are the component's hook and effect call.
        _links(("website/remotes/books/index.js", {20, 25, 29}),
               # Fetch rule for every task: the store line that builds the request URL or sends
               # it. Line 12 builds the URL, line 13 sends it (decision T038, 2026-11-29).
               ("website/remotes/books/store/useBookStore.js", {12, 13}),
               ("api/BooksFunctions.cs", {45})),
        {"component": "Books", "store": "useBookStore", "client_path": "/books", "handler": "SearchBooks"},
        "GET", frozenset({"website", "api"}),
    ),
    "article": Task(
        "article", "tuning",
        # Aligned with the Books wording on 2026-11-29 (task T032). Earlier Article runs used:
        # "...to its Azure Functions handler. Give the component, frontend store and request path,
        # backend HTTP method, route template, and handler name. Cite the committed UI call,
        # fetch call, and API trigger."
        "Trace the website's individual Article React screen to the Azure Functions handler that "
        "supplies its article. "
        + _TRACE + 'Start with search_source({"query":"Article"}). Verify the relevant excerpts before answering.',
        "Article",
        _links(("website/remotes/writings/Article.js", {19}),
               ("website/remotes/writings/store/useArticleStore.js", {20}),
               ("api/ArticleFunctions.cs", {41})),
        {"component": "Article", "store": "useArticleStore", "client_path": "/articles/", "handler": "GetArticles"},
        "GET", frozenset({"website", "api"}), ("remotes/writings/Article.js",),
    ),
    "article-viewed": Task(
        "article-viewed", "held-out",
        "Trace how the website's individual Article screen records that an article was viewed, "
        "to the Azure Functions handler that receives that record. "
        + _TRACE + 'Start with search_source({"query":"Article"}). Verify the relevant excerpts before answering.',
        "Article",
        _links(("website/remotes/writings/Article.js", {24}),
               ("website/remotes/writings/store/useArticleStore.js", {63}),
               ("api/Publishers/ArticleViewPublisher.cs", {23})),
        {"component": "Article", "store": "useArticleStore", "client_path": "/articles/viewed",
         "handler": "PublishArticleView"},
        "POST", frozenset({"website", "api"}),
    ),
    "writings-list": Task(
        "writings-list", "held-out",
        "Trace the website's Writings screen, which lists articles, to the Azure Functions handler "
        "that supplies the list. "
        + _TRACE + 'Start with search_source({"query":"Writings"}). Verify the relevant excerpts before answering.',
        "Writings",
        _links(("website/remotes/writings/index.js", {22}),
               ("website/remotes/writings/store/useArticleStore.js", {10, 11}),
               ("api/ArticleFunctions.cs", {41})),
        {"component": "Writings", "store": "useArticleStore", "client_path": "/articles", "handler": "GetArticles"},
        "GET", frozenset({"website", "api"}),
    ),
    "no-backend": Task(
        "no-backend", "control",
        "Trace the website's Resume screen to wherever it loads its content. Give the component, the "
        "frontend store and the request it makes. If an Azure Functions handler serves it, give its HTTP "
        "method, route template and handler name. If none does, say so. Cite the committed lines you read. "
        'Start with search_source({"query":"Resume"}). Verify the relevant excerpts before answering.',
        "Resume", (),
        {"component": "Resume", "store": "useResumeStore", "client_path": "resume.md"},
        None, frozenset({"website"}),
    ),
}

_NO_BACKEND = re.compile(
    r"\b(?:no|not|none|without|doesn['’]t|does not|isn['’]t|is not)\b[^.\n]{0,80}"
    r"\b(?:api|backend|azure function|handler|endpoint)",
    re.I,
)
_API_ROUTE = re.compile(r"\b(?:GET|POST|PUT|PATCH|DELETE)\s+/?(?:api/)?(?:articles|books|users|auth)\b", re.I)


def grade_control(answer: str) -> dict[str, bool]:
    """Score the no-backend control: name the host-path load and deny an API handler."""
    names_handler = any(re.search(r"\b" + name + r"\b", answer) for name in API_HANDLERS)
    return {
        "component": bool(re.search(r"\bResume\b", answer)),
        "store": "useResumeStore" in answer,
        "host_path_request": "resume.md" in answer,
        "states_no_backend": bool(_NO_BACKEND.search(answer)),
        "names_no_api_route": not names_handler and not _API_ROUTE.search(answer),
    }
