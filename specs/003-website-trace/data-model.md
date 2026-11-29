# Data Model — Read-only website trace

## Approved snapshot

| Field | Rule |
|---|---|
| repository | `website` or `api` |
| commit | Full 40-character SHA, pinned per repository |
| files | Shared allowlist from [research.md](research.md). Each file at most 64 KiB. |

The allowlist is the same for every task in a comparison. A change to it is a new condition.

## Tracing task

| Field | Rule |
|---|---|
| id | `books`, `article`, `article-viewed`, `writings-list`, or `no-backend` |
| role | `tuning`, `held-out`, or `control` |
| question | Names the screen. Gives no file names or line numbers beyond the starting search term. |
| links | Three links for traced tasks. None for the control. |
| expected facts | Component, store, request path, HTTP method, route template, handler name |

Held-out and control tasks are committed before strategy work begins and are run only at checkpoints.

## Link

| Field | Rule |
|---|---|
| kind | `ui_call`, `fetch`, or `route` |
| file_id | Repository-prefixed path in the allowlist |
| anchor lines | Set of acceptable lines. Kept in the grader. |
| shape | Pattern a claimed line must match: store or hook call, request call, or HTTP trigger route |

## Budget

| Field | Rule |
|---|---|
| exploration calls | Calls available to the model's own searches and reads |
| recovery calls | Calls reserved for harness-started recovery. Zero means no reservation. |
| turns, generation cap, deadline | As in Technical Context unless the condition changes them |

## Link claim

| Field | Rule |
|---|---|
| link | One of the three link kinds |
| file_id, line | Must name a line read in this run |
| status | `accepted` when read and shape match, otherwise `rejected` with a reason |

State per link: `missing` → `claimed` → `accepted` or `rejected`. A rejected link returns to `missing`. When all three are `accepted`, the run moves to the answer-only turn.

## Run trace

One JSON Lines file per run, UTF-8. It records the pilot configuration, model digest and runtime, each inference's metrics, each tool call's decision and read range, claim and recovery events, the final outcome, and the per-link check results. It never stores source excerpts or answer text.
