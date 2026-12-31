# Contract — Task file

The [spec](../spec.md#describing-a-task) has a full Jest example. Rules for each part:

## `[files]`

- `read` takes paths and patterns. `*` stays within one folder and `**` crosses folders.
- `write` takes exact paths.
- Paths use `/`, are relative to the repository, and may not contain `..` or point into `.git`.
- Secret files and linked dependency folders are refused even when a pattern matches them.

## `[test]`

| Key | Jest | Command |
|---|---|---|
| `runner` | `"jest"` | `"command"` |
| `paths` | Tests the agent runs | Not used |
| `config` | Optional path, default `jest.config.js` | Not used |
| `command` | Not used | Argument list containing `{report}` |
| `report` | Not used | `"junit"` or `"trx"` |
| `network` | Not needed, guarded | Must be `"unguarded"` |
| `suite` | Paths run before and after the agent | Argument list, in the same form as `command` |
| `timeout_seconds` | Default 120 | Default 120 |

`{report}` becomes a path outside the run copy. It is the only replacement made, and there is no shell.

## `[acceptance]`

```toml
[acceptance]
files = [{ from = "C:/graders/SearchBooksTests.cs", to = "personal-website-api.Tests/SearchBooksAcceptance.cs" }]
```

`from` must be outside the target repository. `to` must not be a file the agent may write. The files are placed only in the fresh grading copy.
