# Contract — Coding task CLI

```powershell
$env:PYTHONPATH = 'src'
python benchmarks/coding_task.py prepare --website <website checkout>
python benchmarks/coding_task.py run --task books-store-test --preset spec003 --trace-out run.jsonl [--keep]
```

- `prepare` makes or checks the base copy for the pinned commit, including `npm ci`. It is the only step that uses the network, and the operator runs it.
- `run` makes a fresh working copy, runs the agent, grades the result, and prints the diff for review. `--keep` keeps the working copy for the owner. Otherwise it is deleted after grading.
- Exit 0 when the grade passes, 1 otherwise.
- The trace is UTF-8 JSON Lines and stores no file contents or model text.
