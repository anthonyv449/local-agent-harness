# Third schema on the final turn only

Used the pinned Qwen3-4B model and the same 12 seeded hidden-ID cases as the [third-tool control](finish-schema-control-v1.md). The native agent gathered evidence with only list_fixtures and read_text. When both required reads had succeeded, the runner captured the next model request. Case 1 read only one required fixture and did not qualify for replay.

For each of the 11 eligible cases, the runner replayed the same messages and model settings with three different tool lists. Neither third tool appeared in the system message or the evidence-gathering stage. The replay kept the two original tools and optionally appended either finish_evidence or the unrelated get_display_mode schema. Replay order rotated by case. Proposed calls would be counted without execution.

| Final request | Both exact | Individual values exact | Additional calls | Median final inference |
|---|---:|---:|---:|---:|
| Original two tools | 2/11 | 13/22 | 0 | 0.639 s |
| Original two plus finish_evidence | 11/11 | 22/22 | 0 | 0.826 s |
| Original two plus get_display_mode | 11/11 | 22/22 | 0 | 0.826 s |

The third schema recovered the same nine misses in both conditions. No replay failed or proposed a tool call. Adding the schema only on the answer turn was sufficient for this set of successful two-read histories. The test does not measure recovery from incomplete retrieval, establish the mechanism, or generalize beyond this pinned model and synthetic task. Timing covers the final Ollama request and can reflect prompt cache effects.

From the harness directory, set PYTHONPATH=src and run python benchmarks/final_third_schema.py. The [raw trace](final-third-schema-v1.jsonl) contains 12 capture outcomes and 33 replays. The CLI defaults stayed the same.
