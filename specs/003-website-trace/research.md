# Research — Read-only website trace

Decisions draw on the pilot notes in `docs/experiments` and on a review of the pinned commits.

## Held-out tasks

- **Decision** Use three held-out tasks.
  1. *Article viewed* (main). The article store posts to `/articles/viewed` (`useArticleStore.js:63`), served by `POST articles/viewed` in `Publishers/ArticleViewPublisher.cs:23`. The UI line that triggers it is found while locking the answer.
  2. *Writings list* (near transfer). `writings/index.js` loads the list through `withApiPath("/articles")` (`useArticleStore.js:10`), served by `GET articles/{slug?}` (`ArticleFunctions.cs:41`) without a slug.
  3. *No backend* (negative control). The Resume screen. Neither the Resume nor Home store calls `withApiPath` at the pinned commit. The correct answer reports that no API handler serves the screen. Confirm while locking the answer, and score separately because it has no three links.
- **Rationale** The main task differs from the tuned tasks in ways that matter. The handler is in a subfolder, the method is POST, and its route is easy to confuse with `articles/{slug?}`. The near task shows whether a strategy carries over to a related screen. The control tests the instruction to say when a fact is unavailable.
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
