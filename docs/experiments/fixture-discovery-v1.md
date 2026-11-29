# Fixture discovery benchmark

Six seeded tasks per condition used the same prompt without fixture IDs. Each catalog contained a release fixture, support fixture, and unrelated diagnostics fixture. The model was the pinned Qwen3-4B Instruct Q4_K_M on Ollama 0.40.19. Condition order rotated between cases. The expected IDs remained in the grader. The explicit required-fixture mode was disabled to keep the IDs hidden.

| Mode | Listed IDs | Read both required fixtures | Returned both exact values | Exact fields | Median elapsed |
|---|---:|---:|---:|---:|---:|
| Read only | 0/6 | 0/6 | 0/6 | 0/12 | 0.82 s |
| Discovery | 0/6 | 0/6 | 0/6 | 0/12 | 0.79 s |
| Discovery + skill | 6/6 | 5/6 | 1/6 | 6/12 | 1.95 s |

The model ignored the discovery schema when it was merely offered. With the bundled guidance it listed the catalog on every task and usually retrieved both facts. Exact copying remained unreliable even after successful reads. Since the skill contains both tool-selection and copying instructions, this comparison measures their combined effect. The live CLI also verified that discovery, the skill, and explicit required reads can coexist. That smoke test returned both exact fixture values after the tool-free final turn.

The [raw trace](fixture-discovery-v1.jsonl) records per-run observations. Run from the harness directory with PYTHONPATH=src and python benchmarks/fixture_discovery.py.

## Integration and writing tools

- [Agent Skills](https://agentskills.io/specification) supplies the bundled skill format. The loader supports the controlled subset needed here. The operator selects a registered resource and the harness loads only its instruction body.
- The [official MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) is an MIT-licensed candidate for client sessions and tool invocation. The fixture experiment requires no separate server. A live integration remains pending a concrete authorized server and tool list.
- [Humanizer](https://github.com/blader/humanizer) is a candidate source of editing instructions. [Humanize](https://github.com/actually-useful-ai/humanize) targets Claude Code. Its wording guidance could be evaluated separately from the plugin integration. [Vale](https://github.com/vale-cli/vale) provides a repeatable prose-linting baseline. This was a documentation review. Third-party skill installation, license and dependency review for imported content, and scored writing comparisons remain future work. Score those comparisons on accuracy, clarity, concision, and maintainability.
