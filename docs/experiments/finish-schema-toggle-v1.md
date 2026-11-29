# Finish-evidence schema toggle

Ran 12 paired hidden-ID cases with the pinned Qwen3-4B baseline and the same fixture-evidence skill. The two conditions reused the exact question, catalog, model settings, and system message. The runner verified the system-message SHA-256 digest matched in every pair. Both prompts retained the instruction to call finish_evidence after gathering the requested facts. The only request configuration change was whether the finish_evidence schema appeared in the tool list. Discovery and read_text were available in both conditions. Run order alternated by case.

| Condition | Read both | Both exact | Individual values exact | Finish calls attempted | Median elapsed |
|---|---:|---:|---:|---:|---:|
| Finish schema offered | 12/12 | 12/12 | 24/24 | 0 | 1.91 s |
| Finish schema omitted | 11/12 | 5/12 | 16/24 | 0 | 1.94 s |

Offering the schema recovered seven cases. Five cases passed in both conditions. On the six original cases, the schema-offered and schema-omitted conditions scored 6/6 and 1/6. On the six newer cases, they scored 6/6 and 4/6. Six of the seven misses with the schema omitted occurred after both reads succeeded. No run reported a runtime error.

This isolates schema presence under the shared prompt for this benchmark. The omitted condition still refers to an unavailable tool, so the comparison cannot distinguish a useful schema effect from a penalty for that mismatch. No evidence-completion transition occurred. A change in rendered model input or subsequent generation is plausible, but this benchmark does not establish the mechanism or generalization.

From the harness directory, set PYTHONPATH=src and run python benchmarks/finish_schema_toggle.py. The [raw trace](finish-schema-toggle-v1.jsonl) records the paired scores and attempted calls. The CLI defaults are unchanged.
