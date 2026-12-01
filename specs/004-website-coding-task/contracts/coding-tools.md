# Contract — Coding tools

All arguments are untrusted. Paths are relative to the working copy and are checked after resolving links and `..`.

## read_file

```json
{"path": "remotes/books/store/useBookStore.js", "start_line": 1, "line_count": 40}
```

Allowed only for the task's readable and writable files. Returns numbered lines. `line_count` is at most 80.

## write_file

```json
{"path": "remotes/books/tests/useBookStore.test.js", "content": "..."}
```

Allowed only for the task's writable files. Replaces the whole file. Content is at most 16 KiB of UTF-8. Returns the byte and line count.

## run_tests

```json
{}
```

Runs the task's fixed test command in the working copy with the network guard, a time limit, and an output limit. Returns the exit code, Jest's pass and fail counts, and truncated output. The agent should run it before answering.

## Refusals

A refused call returns a reason that names the rule, such as `path_not_allowed`, `content_too_large`, or `command_timeout`, and changes nothing.
