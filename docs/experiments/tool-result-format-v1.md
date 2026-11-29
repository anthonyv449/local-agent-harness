# Tool-result format experiment

Replayed the final request for each of the 12 seeded fixture tasks from the equal-evidence experiment with the same pinned Qwen3-4B model and Ollama settings. For each pair, the native loop captured a single successful tool read. Both replays reused the exact same conversation, tool schema, and result text. The JSON condition encoded the result as a one-field object with a `text` key. Order alternated by case.

| Tool result | Exact matches | Median final inference |
|---|---:|---:|
| Plain text | 8/12 | 0.354 s |
| JSON envelope | 8/12 | 0.367 s |

Seven cases passed in both conditions and three missed in both. JSON recovered case 8 and lost case 2. Ignoring letter case recovered no misses, and there were no unexpected additional tool calls. All 24 replays ran. These timings cover only the final Ollama request.

This wrapper produced no net gain on this sample. The result supports testing a different variable next, such as whether to re-offer the tool schema on the final turn, while keeping the captured message history and tool result fixed.

From the harness directory, set `PYTHONPATH=src` and run `python benchmarks/tool_result_format.py`. The [raw trace](tool-result-format-v1.jsonl) records scores and timings without fixture values or answers.
