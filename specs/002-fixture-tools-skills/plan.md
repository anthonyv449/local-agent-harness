# Implementation Plan — Fixture discovery and trusted skills

Extend native dispatch with an empty-object list_fixtures call that returns sorted catalog IDs. Keep the file reader and its existing checks. Package a single trusted SKILL.md and load its Markdown body only when selected by the operator. Keep the same Ollama model and execution limits.

Run offline permission tests and six paired cases across read-only, discovery, and discovery plus skill. Grade tool usage separately from answer accuracy. The expected IDs remain in the grader.

Use the official Python MCP SDK if a concrete integration warrants it. A future adapter must keep server and tool allowlists in the harness. This feature uses in-process tools and introduces no external dependency.
