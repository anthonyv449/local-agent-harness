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

## Status against spec 003

- **SC-001** is met as written. A configuration without grader knowledge verified all three links on Books, Article, and one held-out task, Writings list. The caveats matter. Writings list was chosen as the near-transfer task and shares the store and route with Article. The main held-out task, Article viewed, failed. The configuration was tuned over many runs on the two tuning tasks.
- **SC-002** is met. Offline tests cover the permission boundary and unchanged defaults. 78 tests pass.
- **SC-003** is met. Every comparison has a note with per-link results and linked raw traces.
- **SC-004** is met for the passing tasks. Each repeat matched its first run decision for decision.
- **SC-005** is met. Each run records its budget, deadline, model, and settings, and budget changes are reported as separate conditions.

## Next steps

- Let the model state that a link does not exist, accepted only with checkable evidence. For a missing route, that could be a handler-intent search of the API that finds no matching route.
- Refuse a repeat of an identical rejected claim without spending a call, since Article viewed spent four calls on the same rejected line.
- Treat Article viewed as the open generalization case before milestone 4.
