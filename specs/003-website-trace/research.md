# Research — Read-only website trace

Decisions draw on the pilot notes in `docs/experiments` and on a review of the pinned commits.

## Held-out tasks

- **Decision** Use three held-out tasks. Expected lines were confirmed at the pinned commits.

| Task | UI call | Frontend request | Backend route and handler |
|---|---|---|---|
| *Article viewed* (main) | `remotes/writings/Article.js:24` `articleStore.postArticleView(article)` in the route loader | `remotes/writings/store/useArticleStore.js:63` `fetch(withApiPath("/articles/viewed"))`, POST | `api/Publishers/ArticleViewPublisher.cs:23` `POST articles/viewed`, handler `PublishArticleView` (line 21–22) |
| *Writings list* (near transfer) | `remotes/writings/index.js:22` `loadArticles()` in the route loader | `remotes/writings/store/useArticleStore.js:10–11` `withApiPath("/articles", …)` then `fetch(url)` | `api/ArticleFunctions.cs:41` `GET articles/{slug?}`, called without a slug |
| *No backend* (negative control) | `remotes/resume/index.js:8` `fetchResume()` in the route loader | `remotes/resume/store/useResumeStore.js:12` `fetch(withHostPath("/resume.md"))` | None. The file comes from the host path (static storage), not an API handler. |

- **Rationale** The main task differs from the tuned tasks in ways that matter. The handler is in a subfolder, the method is POST, and its route is easy to confuse with `articles/{slug?}`. The near task shows whether a strategy carries over to a related screen. The control tests the instruction to say when a fact is unavailable, and that `withHostPath` is not mistaken for an API call.
- **Caveat** The article-viewed UI call sits in the same loader as the Article task's UI anchor (`Article.js:19`), five lines away. A window tuned on Article may cover both, so the UI link is a weak held-out test for this task. The request and route links remain independent.
- **Scoring the control** Pass if the answer names the loader call and the host-path fetch, and states that no API handler serves the screen. Fail if it names any API route.
- **Alternatives** Users and Auth routes exist in the API, but no frontend screen in `remotes/` calls them at this commit, so they cannot form a three-link trace. They stay in the allowlist as distractors.

## Locking and using held-out answers

- **Decision** Commit expected lines for held-out tasks in `benchmarks/website_tasks.py` before Phase 3. Run held-out tasks only at checkpoints and record every checkpoint run.
- **Rationale** The 6-line lead-in was chosen after seeing an Article miss, so it could not confirm itself. Locked, rarely run tasks prevent the same problem for SC-001.
- **Alternatives** A rotating held-out set was rejected. With two repositories there are too few screens to rotate.

## Shared allowlist

- **Decision** Every task sees the same files: the screen and store files under `remotes/`, `ui-kit/src/hooks/useEnv.js`, every API file with an HTTP trigger (`BooksFunctions.cs`, `ArticleFunctions.cs`, `UsersFunctions.cs`, `AuthFunctions.cs`, `Publishers/ArticleViewPublisher.cs`, `HttpExample.cs`), and `host.json`. Tests, migrations, and models stay out.
- **Rationale** The pilot's per-task list of about seven files nearly hands over the answer. A shared list makes tasks comparable and adds realistic distractors.
- **Consequence** Books and Article will likely get harder, so Phase 1 records new baselines. Comparisons with pilot runs are noted as a change of conditions.

## Tool budget

- **Decision** First test 12 tool calls alone. Then split the budget into exploration calls and recovery calls that only recovery steps may spend. Start with 6 and 3, keeping 9 total close to today's 8, and record the split as part of the condition.
- **Rationale** With the checklist on, the model used all 8 calls exploring, and route recovery never ran. The budget test separates running out from being misled. Reserved calls let both policies run.
- **Alternatives** A larger budget alone was rejected as the final answer because it hides the competition rather than resolving it, and it makes runs slower.

## Recovery trigger

- **Decision** When exploration ends with a link unclaimed or unverified, run that link's targeted search: UI call with `usage` intent, fetch with `request` intent, and route with `handler` intent plus route enumeration. Then offer only the new candidates from that search.
- **Rationale** Each recovery already exists and has recovered its link in at least one pilot run. Starting it from coverage instead of a rejected answer makes it run when it is needed.

## Model-tracked links

- **Decision** Add a claim step. The model records a link as `{link, file_id, line}`. The harness accepts a claim only if that line was read in this run and matches the link's shape: a store or hook call for the UI link, a `fetch` or `withApiPath` request for the fetch link, and an `HttpTrigger` route for the route link. Once all three links have accepted claims, the next turn is answer-only with no tools.
- **Rationale** This uses no grader knowledge, so it can count toward SC-001. The shape check stops claims on unrelated lines. The answer-only switch reuses the change that raised exact fixture answers from 8/12 to 12/12.
- **Alternatives** Grading claims against expected lines was rejected. That is the grader-assisted checklist, which stays as an upper-bound comparison.

## Read windows

- **Decision** Make leading and trailing context separate settings and compare a symmetric window, such as 6 and 6, against today's 3 and 5.
- **Rationale** Article missed the fetch by one line at the leading edge. Books missed the UI call by one line at the trailing edge. Judge the window on held-out tasks, since the lead-in value was chosen after seeing Article.

## Repeatability

- **Decision** SC-004 uses two runs with identical pinned settings. A run that differs from its repeat is investigated before results are reported.
- **Rationale** The reproduction check matched exactly, so a difference would point to a nondeterminism bug rather than noise.
