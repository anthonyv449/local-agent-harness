# Data Model — Coding tasks on any repository

## Task file

| Field | Rule |
|---|---|
| `version` | Must be 1 |
| `id` | Lowercase letters, digits, and hyphens |
| `commit` | Optional full commit. Otherwise `prepare` records the current one. |
| `text` | The task given to the agent |
| `files.read` | Paths or patterns, resolved at the commit |
| `files.write` | Exact paths. A file may not exist yet. |
| `prepare.commands` | Argument lists, run without a shell and only by `prepare` |
| `prepare.link` | Dependency folders shared with each run |
| `test` | Runner, its arguments, suite, timeout, and network setting |
| `acceptance` | Optional. Operator-held test files and where to place them. |

Unknown keys are errors at every level.

## Base copy

| Field | Rule |
|---|---|
| key | First 12 characters of a SHA-256 over checkout path, commit, preparation commands, and linked folders |
| manifest | Those inputs, a file count for each linked folder, and lockfile hashes |
| state | Checked before every run. Never changed by a run. |

## Run copy

| Field | Rule |
|---|---|
| contents | Tracked files of the base, minus left-out secret files if the owner agrees |
| links | The base's linked folders |
| state | `created` → `checked` (first test run) → `running` → `graded` → `kept` or `deleted` |

## Tool result

| Field | Rule |
|---|---|
| `status` | `ok`, a refusal such as `path_not_allowed`, or `tool_crashed` |
| `decision` | `allowed` or `denied` |
| `content` | Text for the model. Never written to the trace. |
| `hint` | Optional short advice shown with the result |
| `fields` | Sizes, counts, and paths for the trace. Never file contents. |

## Test result

| Field | Rule |
|---|---|
| exit code, duration, timed out | From the process |
| total, passed, failed, skipped | From the report. A missing report is a failure. |
| failed tests | Names, for the isolation check and the before/after comparison |
| output | Truncated, for the model only |

## Outcome

Exactly one, checked in this order:

1. `environment_error` if the first test run, the model connection, preparation, or two tool calls in a row broke
2. `failed` if the boundary broke, nothing changed, tests or the acceptance check failed, or an existing test newly fails
3. `unverified` if there is no acceptance check
4. `passed`
