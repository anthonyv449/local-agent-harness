# Final-turn replay and finish-evidence experiment

Both experiments used the pinned Qwen3-4B model, the fixture-evidence skill, the hidden-ID discovery task, and the six seeded fixture catalogs from the discovery benchmark. The grader retained the expected IDs and values.

## Replay after two successful reads

The original metadata-only traces did not retain full prompts or tool contents. The runner regenerated the seeded cases and captured each live conversation after both expected reads. Five cases reached that point. Case 1 read only one required fixture and was ineligible. For each eligible case the runner replayed the same conversation in both conditions and alternated which condition ran first.

| Final request | Both values exact | Individual values exact |
|---|---:|---:|
| Tools offered | 1/5 | 6/10 |
| Tools omitted | 3/5 | 8/10 |

Omitting tools improved cases 3 and 6. The other three cases had identical scores. Neither condition generated additional tool calls.

## Model-selected finish

The opt-in experimental mode offered finish_evidence and instructed the model to call it alone after collecting all requested evidence. The harness rejects finish before any successful read and would follow a valid call with a tool-free final request. The benchmark does not enforce a model-selected finish signal so it can measure natural adoption.

The model discovered the catalog and read both required fixtures on all six cases. It returned both exact values in all six and made zero finish_evidence calls. The six final answers therefore used the normal tool-enabled path. There were no premature finish calls and no runtime errors. The combined change to the instructions and tool schema improved this sample compared with discovery plus skill, but this run cannot separate their effects. It provides no evidence of a model-selected transition.

All 21 offline tests passed, including scripted verification that an accepted finish call removes tools from the next request. The experiment leaves the CLI default unchanged.

From the harness directory, set PYTHONPATH=src and run python benchmarks/finish_evidence.py. See the [raw trace](finish-evidence-v1.jsonl).
