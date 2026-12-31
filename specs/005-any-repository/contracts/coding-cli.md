# Contract — Coding command

```powershell
python -m agent_harness.coding prepare --repo <checkout> --task <task file>
python -m agent_harness.coding run --repo <checkout> --task <task file> --preset isolated [--trace-out run.jsonl] [--patch-out change.patch] [--keep]
```

`agent-harness-code` is the same command after an install.

- `prepare` prints each preparation command before running it. It is the only step meant to use the network.
- `run` never commits or pushes. It prints the outcome, test counts, files changed, files skipped or left out, ignored new files, network status, and the diff. `--patch-out` writes that Git patch only when the boundary held.
- `run` saves the conversation as spec 006 describes, unless `--no-save-session` is given.
- Model, preset, and limit options match `benchmarks/coding_task.py`. A helper that does not apply to the runner is turned off and recorded.

| Exit code | Meaning |
|---|---|
| 0 | `passed` |
| 1 | `failed` |
| 2 | Bad options or task file, or `environment_error` |
| 3 | `unverified` |
