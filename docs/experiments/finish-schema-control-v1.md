# Third tool schema control

Compared three tool lists on the same 12 paired hidden-ID cases from the [neutral prompt test](finish-schema-neutral-v1.md). Used the pinned Qwen3-4B model, Ollama 0.40.19, the original fixture-evidence skill, and the same sampling options. The runner verified the same system-message SHA-256 digest across all three conditions. Each case reused the same question and fixture contents, and condition order rotated.

All three conditions offered list_fixtures and read_text. The finish condition also offered finish_evidence. The unrelated condition replaced that entry in the same position with get_display_mode, described as returning the CLI display mode. The third-tool schemas had identical empty-object arguments. Only their names and descriptions differed. Neither tool was named in the system message. The control existed only as a schema and the runner would record and reject any attempted call.

| Tool list | Read both | Both exact | Individual values exact | Third-tool calls | Median elapsed |
|---|---:|---:|---:|---:|---:|
| Finish schema | 12/12 | 12/12 | 24/24 | 0 | 1.95 s |
| No third tool | 11/12 | 2/12 | 13/24 | — | 1.92 s |
| Unrelated schema | 12/12 | 12/12 | 24/24 | 0 | 1.95 s |

Both third-tool variants recovered the same ten misses. Nine of those misses had both successful reads in the two-tool condition. No requests failed and no third tool was attempted. The evidence-completion meaning of finish_evidence was unnecessary for this measured improvement. The experiment does not establish why the extra schema helped, whether other third tools would do the same, or whether the effect generalizes beyond this fixture task and model.

A follow-up could replay identical captured two-read conversations with each of the three tool lists. That would hold the read history fixed and test whether offering the third schema only on the answer turn is sufficient.

From the harness directory, set PYTHONPATH=src and run python benchmarks/finish_schema_control.py. The [raw trace](finish-schema-control-v1.jsonl) records all 36 run outcomes and call attempts. All 21 offline tests passed. The CLI defaults are unchanged.
