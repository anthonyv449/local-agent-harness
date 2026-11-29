# Finish-evidence schema with a neutral prompt

Ran the same 12 paired hidden-ID tasks from the [schema toggle](finish-schema-toggle-v1.md) using the pinned Qwen3-4B model and settings. Removed the sentence naming finish_evidence before submitting either condition to Ollama. Both conditions used the original fixture-evidence skill and an identical system message, verified by SHA-256. The offered condition included the finish schema alongside the two standard tools. The omitted condition included only discovery and read_text. Pair order alternated.

| Condition | Read both | Both values exact | Individual values exact | Finish calls attempted | Median elapsed |
|---|---:|---:|---:|---:|---:|
| Finish schema offered | 12/12 | 12/12 | 24/24 | 0 | 1.91 s |
| Finish schema omitted | 11/12 | 2/12 | 13/24 | 0 | 1.92 s |

Offering the schema recovered ten cases without a regression. Nine of the ten misses with the schema omitted occurred after both required reads. Both cohorts scored 6/6 offered and 1/6 omitted. All requests finished without a runtime error.

The absent-tool instruction mismatch cannot explain this result because neither condition included that instruction. No evidence completion call occurred. This test shows an effect of including this schema for this model, runtime, prompt, and fixture set. It does not isolate whether the name, description, or another consequence of adding a tool matters.

From the harness directory, set PYTHONPATH=src and run python benchmarks/finish_schema_neutral.py. The [raw trace](finish-schema-neutral-v1.jsonl) records all paired outcomes. The CLI defaults are unchanged.
