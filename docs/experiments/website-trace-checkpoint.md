# Held-out checkpoint

Spec 003, task T023. The held-out and control tasks were locked on 2026-11-28 and had never been run. They ran here for the first time, twice each, with the configuration that passed both tuning tasks.

## Configuration

Qwen3 8B (`qwen3:8b`, digest `500a1f067a9f…`), thinking off, greedy sampling with seed 42, 4096-token context, 1024-token generation cap, 300 s deadline, shared allowlist, and a 20-call tool budget. Strategy flags: `--claim-links --answer-retries 4 --split-member-queries --free-unread-claims --enumerate-routes --retry-empty --route-hint --chain-check`, plus required repository reads, structured read recovery, intent search, constrained candidate reads, and match-first. The pilot events record `grader_assisted: false`. No citation checks, checklist, handler recovery, or missing-link recovery from expected lines were on.

## Changes that produced this configuration

These came after the [model size](website-model-size.md) runs, each tested on the tuning tasks only.

- **Route listing by class name (`--route-hint`).** The system prompt says to find the route by searching the feature name with handler intent, and a rejected route claim repeats that. A logged Article run showed the model searching `ArticleFunctions` with handler intent, which matched no route path or handler name. With the hint on, a handler search for a file's class name lists every route in that file.
- **Chain check (`--chain-check`).** When the UI claim calls a named store method, such as `articleStore.loadArticle(slug)`, a fetch claim must lie inside that method in the store. It uses only the model's own claims and the claimed lines. It is skipped when the UI line names no method, such as a bare `useBookStore()` hook. It rejected Article's claim of the list fetch at `useArticleStore.js:10`, and the model then claimed line 20.
- **Explicit answer fields.** After three accepted claims, the final prompt lists the fields to give: component, store, request path, HTTP method, route template, and handler name. Without it, Article cited all three links correctly but left out the path and handler.

All expected UI and fetch pairs for every task pass the chain check against the pinned commits.

## Tuning tasks

| Task | Run | Checks | Outcome |
|---|---|---:|---|
| Books | [1](website-8b-fields-books.jsonl), [2](website-8b-fields-books-repeat.jsonl) | 8/8, 8/8 | Answer, 15.5 s and 15.1 s |
| Article | [1](website-8b-fields-article.jsonl), [2](website-8b-fields-article-repeat.jsonl) | 8/8, 8/8 | Answer, 74.9 s and 74.2 s |

Each repeat made the same reads and claims in the same order as its first run.

## Held-out and control tasks

| Task | Role | Run 1 | Run 2 |
|---|---|---|---|
| [Writings list](website-checkpoint-writings-list.jsonl) | Held out, near transfer | 8/8, answer, 62.1 s | [8/8](website-checkpoint-writings-list-r2.jsonl), answer, 26.4 s |
| [Article viewed](website-checkpoint-article-viewed.jsonl) | Held out, main | UI only, tool limit, 62.1 s | [Identical](website-checkpoint-article-viewed-r2.jsonl), 42.6 s |
| [No backend](website-checkpoint-no-backend.jsonl) | Control | Unverified citations, 42.3 s | [Identical](website-checkpoint-no-backend-r2.jsonl), 34.8 s |

**Writings list passed both runs.** The model claimed `index.js:22`, `useArticleStore.js:10`, and `ArticleFunctions.cs:41`, after rejected claims on lines 21, 28, and 9, and named `Writings`, `useArticleStore`, `/articles`, `GET`, and `GetArticles`.

**Article viewed failed.** It claimed the UI call correctly at `Article.js:24`, the `postArticleView` call. It never opened `postArticleView` in the store, so it never read the fetch on line 63. It guessed the fetch at `Article.js:19`. It opened `ArticleViewPublisher.cs` 25–30 and claimed line 25 as the route five times. Line 25 is in the handler body, and the trigger is on line 23. The repeated identical rejections used most of its budget. Two `read_candidate` calls also had invalid arguments.

**No backend failed because of the harness, not the model.** The model claimed the Resume loader's call at `index.js:12` and the host-path fetch at `useResumeStore.js:12`, both correct for this screen. Claim mode then requires an accepted route claim before it accepts an answer. This screen has no route, so the model could not satisfy the requirement, and its answers were rejected until the retry limit. The current claim design cannot express a missing link.

## Missing links and rejected repeats (T045, T046)

- **`--allow-missing-links`.** A `claim_missing_link {link: "route"}` tool lets the model declare that a screen has no backend route. The harness accepts it only when the model's accepted fetch loads from the site host (`withHostPath`) and does not call the API (`withApiPath`). The tool and a one-sentence explanation appear only after such a fetch is accepted, so tasks whose fetch calls the API see the same prompt and tools as before. The final prompt for a missing route asks for `route: none` and a statement that no handler serves the screen.
- **`--free-rejected-repeats`.** An identical repeat of a claim rejected for its shape or an unknown file returns the earlier reason and spends no call. Rejections that later reads or claims can change, such as an unread line or a chain mismatch, are not remembered.

Two problems were found and fixed during these runs. Offering the missing-link tool from the first turn changed the prompt for every task, and Article, Writings list, and Article viewed all failed in an aborted batch, so the tool is now offered only when it can apply. The first version of rejected repeats also remembered unread-line rejections, so Books, which claims its route before reading it, was told its later valid claim was already rejected. Traces from those broken versions were not kept.

### Checkpoint with missing links

Configuration as above plus `--allow-missing-links`. Each task ran twice.

| Task | Role | Run 1 | Run 2 |
|---|---|---|---|
| Books | Tuning | [8/8](website-checkpoint3-books.jsonl) | [8/8](website-checkpoint3-books-r2.jsonl) |
| Article | Tuning | [8/8](website-missing-dynamic-article.jsonl) | [8/8](website-checkpoint3-article-r2.jsonl) |
| Writings list | Held out | [8/8](website-checkpoint3-writings-list.jsonl) | [8/8](website-checkpoint3-writings-list-r2.jsonl) |
| No backend | Control | [5/5](website-missing-dynamic-no-backend.jsonl) | [5/5](website-checkpoint3-no-backend-r2.jsonl) |
| Article viewed | Held out | [UI only](website-checkpoint3-article-viewed.jsonl), tool limit | [Identical](website-checkpoint3-article-viewed-r2.jsonl) |

The control now passes. The model claimed the Resume loader's call at `index.js:12` and the host-path fetch at `useResumeStore.js:12`, declared the route missing, and answered with `route: none` and that no Azure Functions handler serves the screen. Article viewed is unchanged from the first checkpoint.

### Adding free rejected repeats

The same configuration plus `--free-rejected-repeats`, one run per task.

| Task | Run 1 | Run 2 |
|---|---|---|
| Books | [8/8](website-rejected-repeats-books.jsonl), 25.7 s | [8/8](website-rejected-repeats-books-r2.jsonl) |
| Article | [8/8](website-rejected-repeats-article.jsonl), 104.9 s | [8/8](website-rejected-repeats-article-r2.jsonl) |
| Writings list | [8/8](website-rejected-repeats-writings-list.jsonl), 55.8 s | [8/8](website-rejected-repeats-writings-list-r2.jsonl) |
| No backend | [5/5](website-rejected-repeats-no-backend.jsonl), 35.6 s | [5/5](website-rejected-repeats-no-backend-r2.jsonl) |
| Article viewed | [UI and route](website-rejected-repeats-article-viewed.jsonl), turn limit, 58.9 s | [UI and route](website-rejected-repeats-article-viewed-r2.jsonl), turn limit |

Each second run made the same tool calls, reads, and claims, in the same order, with the same outcome as its first run.

Rejected repeats moved Article viewed forward. Instead of claiming `ArticleViewPublisher.cs:25` five times, it got one free "already rejected" reply, read lines 21–27, and claimed the route at line 23, the first accepted Article viewed route. It still never opened `postArticleView` in the store. It kept guessing the fetch at `Article.js:19` and ended at the turn limit with two of three links. 
## Final spec 003 configuration

The configuration with `--free-rejected-repeats` is the spec 003 result. It passes Books, Article, Writings list, and the no-backend control twice with identical decisions, and reaches two of three links on Article viewed. Its full command is in the "Adding free rejected repeats" runs above: the checkpoint configuration plus `--allow-missing-links --free-rejected-repeats`.

## Status against spec 003

- **SC-001** is met as written. A configuration without grader knowledge verified all three links on Books, Article, and one held-out task, Writings list, and the no-backend control now passes too. The caveats matter. Writings list was chosen as the near-transfer task and shares the store and route with Article. The main held-out task, Article viewed, failed. The configuration was tuned over many runs on the two tuning tasks.
- **SC-002** is met. Offline tests cover the permission boundary and unchanged defaults. 78 tests pass.
- **SC-003** is met. Every comparison has a note with per-link results and linked raw traces.
- **SC-004** is met for the passing tasks. Each repeat matched its first run decision for decision.
- **SC-005** is met. Each run records its budget, deadline, model, and settings, and budget changes are reported as separate conditions.

## Next steps

- Article viewed: the model claims the UI call, `postArticleView`, but never follows it into the store. Member-name search applies to dotted queries, and its searches here were not dotted. The chain check could name the method in a fetch rejection, as it does when a UI claim exists, but only once a fetch is claimed in the store.
- Treat Article viewed as the open generalization case before milestone 4.
