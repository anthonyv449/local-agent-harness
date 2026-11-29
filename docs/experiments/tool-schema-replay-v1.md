# Tool schema on the final turn

Replayed 12 captured final requests using the pinned Qwen3-4B model, Ollama 0.40.19, and fixture seed 42. Each pair reused the same successful read, assistant tool call, plain-text tool observation, and conversation history. Only the request's tool list changed. Replay order alternated by case.

| Final request | Exact matches | Median final inference |
|---|---:|---:|
| Read tool offered | 8/12 | 0.354 s |
| Empty tool list | 12/12 | 0.373 s |

Eight cases succeeded in both conditions. The empty tool list recovered cases 1, 3, 8, and 12, with no regressions. There were no unexpected additional tool calls. Case-insensitive scoring yielded the same totals.

The empty tool list matched the earlier direct-evidence score while retaining the tool conversation. The experiment isolates sending the schema for this model and runtime. Ollama can render the model prompt differently based on the tool list, so the result does not establish whether tool availability or the rendered template explains the effect. Production behavior was unchanged.

From the harness directory, set `PYTHONPATH=src` and run `python benchmarks/tool_schema_replay.py`. See the [raw trace](tool-schema-replay-v1.jsonl) for all 24 final-request results.
