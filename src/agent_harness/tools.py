"""The interface between the agent loop and its tools (spec 005, contracts/toolset.md).

The loop owns the conversation, budgets, deadlines, trace, and saved messages. A toolset owns its
schemas, its permission checks, and whatever it has to remember during one run.
"""
from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class ToolResult:
    status: str  # "ok", a refusal code such as "path_not_allowed", or "tool_crashed". In the trace.
    content: str = ""  # For the model only.
    decision: str = "denied"  # "allowed" once the toolset's permission check passes.
    hint: str = ""  # Short advice shown to the model with the result.
    fields: dict = field(default_factory=dict)  # Sizes, counts, and paths for the trace. Never contents.


@dataclass
class Reminder:
    event: str  # The trace event's name.
    text: str  # Sent to the model as a user message.
    fields: dict = field(default_factory=dict)


class Toolset(Protocol):
    """One instance serves one run."""

    def schemas(self) -> list[dict]:
        """Tool definitions in the form the model is sent them."""

    def instructions(self) -> str:
        """Text added to the system prompt."""

    def execute(self, name: str, args: object) -> ToolResult:
        """Check and run one call. args is untrusted model output. Bad requests return a refusal.

        Raise only when something is broken. The loop reports that to the model as tool_crashed."""

    def before_answer(self) -> Reminder | None:
        """What the agent still has to do before its answer is accepted. Each reminder is given once."""
