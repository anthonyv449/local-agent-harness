# Varied fixture final-turn replay

Compared three final-request tool lists on nine synthetic tasks different from the release-marker and support-code benchmark. The tasks covered JSON config extraction, identifying which Markdown policy enabled a setting, and comparing numeric limits in CSV files. There were three tasks per family. The pinned Qwen3-4B model, Ollama settings, question, and captured messages were identical within each eligible case. The agent gathered evidence with discovery, read_text, and the same bundled skill. Fixture IDs stayed out of the task prompt.

Eight tasks produced all required reads. One document-identification task read only one of its two policies and did not qualify for replay. The eligible set had three extraction tasks, two identification tasks, and three comparison tasks. Each final answer had to equal the requested value or ID after trimming surrounding whitespace, with no extra tool calls.

| Final request | Exact answers | Additional calls | Median final inference |
|---|---:|---:|---:|
| Original two tools | 8/8 | 0 | 0.271 s |
| Two tools plus unrelated schema | 8/8 | 0 | 0.498 s |
| No tools | 8/8 | 0 | 0.417 s |

No request reported a runtime error. The experiment found no accuracy improvement from the third schema on these tasks because the two-tool baseline already answered every eligible case exactly. This does not exclude a benefit on harder tasks. Timings are descriptive. Replay order rotated by case and aligned with task family, so the small sample cannot separate tool-list latency from order and cache effects.

From the harness directory, set PYTHONPATH=src and run python benchmarks/varied_fixture_replay.py. The [raw trace](varied-fixture-replay-v1.jsonl) contains nine capture outcomes and 24 replays. The CLI defaults are unchanged.
