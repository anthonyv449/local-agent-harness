# Evidence coverage guidance

Compared three conditions on the same 12 hidden-ID discovery tasks with the same pinned Qwen3-4B model and Ollama settings. Cases 1–6 repeated the previous fixture catalogs. Cases 7–12 were new catalogs from the same seeded generator. Each case used the same question and fixture text across conditions. Condition order rotated.

- Original skill used discovery and the existing fixture-evidence instructions.
- Coverage guidance added one sentence to the skill body: “Before answering, collect evidence for every requested value.”
- Finish tool used the original skill and enabled the earlier finish_evidence setup, which adds both its tool schema and an instruction to call it after gathering evidence.

| Condition | Read both | Both exact, original | Both exact, fresh | Exact fields overall | Median elapsed |
|---|---:|---:|---:|---:|---:|
| Original skill | 11/12 | 1/6 | 1/6 | 13/24 | 1.92 s |
| Coverage guidance | 11/12 | 1/6 | 1/6 | 12/24 | 1.94 s |
| Finish tool | 12/12 | 6/6 | 6/6 | 24/24 | 1.95 s |

All runs used discovery. No run returned a runtime error, and the model never called finish_evidence. The added coverage sentence did not reproduce the improvement. The combined finish-tool condition repeated its performance on fresh cases, but this experiment does not separate the schema from the wording and placement of its associated instruction. The cases share one question template and fixture shape, so the result does not establish generalization to other tasks.

From the harness directory, set PYTHONPATH=src and run python benchmarks/evidence_guidance.py. See the [raw trace](evidence-guidance-v1.jsonl). The runtime and CLI defaults were not changed.
