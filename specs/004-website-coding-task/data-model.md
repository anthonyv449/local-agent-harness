# Data Model — Website coding task

## Coding task

| Field | Rule |
|---|---|
| id | `books-store-test` for the first task |
| repository and commit | `website`, `bc8b54fc321bc1d521a2204c035fa7d72fd3ca91` |
| text | The task text in [research.md](research.md#first-task) |
| readable files | Fixed list, relative to the working copy |
| writable files | Fixed list. The first task has one new file. |
| test command | Fixed. Jest on `remotes/books/tests` with the harness configuration. |
| grader | Hidden mutants and pass rule from research.md |

## Base copy

| Field | Rule |
|---|---|
| commit | Pinned commit |
| lockfile hash | SHA-256 of `package-lock.json` at preparation |
| dependency count | Number of files under `node_modules` at preparation |
| location | Harness-owned folder outside the owner's checkouts |

## Working copy

| Field | Rule |
|---|---|
| id | Unique per run |
| source | Tracked files of the base copy, plus a link to its `node_modules` |
| state | `created` → `running` → `graded` → `kept for review` or `deleted` |

## Write

| Field | Rule |
|---|---|
| path | Must be on the task's writable list |
| size | At most 16 KiB |
| recorded | Path, byte count, line count. Never the content. |

## Command result

| Field | Rule |
|---|---|
| command | Always the task's fixed test command |
| exit code, duration | Recorded |
| Jest counts | Suites and tests passed and failed, read from Jest's JSON output |
| output to the model | Truncated to a fixed size |

## Grade

| Field | Rule |
|---|---|
| passes on real store | Yes or no |
| mutants caught | Count out of six, plus which ones |
| existing tests | Pass or fail |
| files changed | Must equal the writable list |
| owner checkout unchanged | Yes or no |
