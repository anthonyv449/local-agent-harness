# Equal-evidence fixture experiment

The pinned Qwen3-4B Instruct Q4_K_M model ran on Ollama 0.40.19 with a 4096-token context, temperature 0, and model seed 42. The benchmark generated 12 fixed synthetic values with fixture seed 42, balanced across plain hex, uppercase with a hyphen, and mixed case. Each pair used the same question and identical evidence text. In the tool condition the model fetched that text through the native read tool. In the direct condition the text followed the question in the user message. The runner warmed the model before measuring and alternated condition order across pairs.

| Condition | Exact matches | Successful tool reads | Median warm latency |
|---|---:|---:|---:|
| Native tool loop | 8/12 | 12/12 | 0.774 s |
| Direct evidence | 12/12 | — | 0.281 s |

Eight pairs were correct in both conditions. Direct evidence alone was correct on the other four. Case-insensitive scoring recovered none of the misses. No trial reported a runtime error.

The gap is associated with the tool-mediated path in this experiment. The conditions also differ in message roles, the tool schema, and the extra inference turn, so the result cannot isolate any one factor. It covers one model and a small synthetic copying task. A follow-up should hold tool selection and the fixture read fixed, then vary only how the read result is presented for the final answer.

Run from the harness directory with `PYTHONPATH=src` and `python benchmarks/equal_evidence.py`. The [raw trace](equal-evidence-v1.jsonl) contains outcomes, timings, and placement metadata without answer text.
