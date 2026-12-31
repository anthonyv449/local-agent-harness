# Contract — Toolset

```python
@dataclass
class ToolResult:
    status: str                 # "ok", a refusal code, or "tool_crashed"
    content: str = ""           # for the model
    decision: str = "denied"    # "allowed" once the permission check passes
    hint: str = ""              # short advice for the model
    fields: dict = field(default_factory=dict)  # for the trace; never contents

@dataclass
class Reminder:
    event: str                  # trace event name
    text: str                   # sent to the model as a user message
    fields: dict = field(default_factory=dict)

class Toolset(Protocol):
    def schemas(self) -> list[dict]: ...
    def instructions(self) -> str: ...
    def execute(self, name: str, args: object) -> ToolResult: ...
    def before_answer(self) -> Reminder | None: ...
```

## The toolset

- Treats `args` as untrusted and checks permission before acting.
- Returns a refusal for a bad request, as a short code. It raises only when something is broken. A message from the operating system or a parser is never used as a code, because it can hold paths or contents.
- Keeps its own state, such as whether tests ran since the last write. One instance serves one run.
- Gives each reminder at most once.

## The loop

`run(..., toolsets=(...), on_tool_crash=None)`

- Calls `execute` only for names in `schemas()`. Any other name is `unknown_tool`. Two toolsets may not offer the same name.
- Applies the tool budget, deadline, and two-failures-in-a-row rule to every toolset.
- Turns any unexpected exception into `tool_crashed`, records only the exception's type, and tells the model the tool failed. Two in a row end the run with the error `tool_crashed`, which the command reports as `environment_error`. `RunError` and Ctrl+C still end the run at once.
- Passes the full error to `on_tool_crash`. The coding command prints it to stderr and keeps it in the saved session as a `tool_crash` event, never in the trace.
- Calls `before_answer` when the model answers without a tool call. A reminder continues the run.
