# Contract — Coding task CLI

```powershell
$env:PYTHONPATH = 'src'
python benchmarks/coding_task.py prepare --website <website checkout>
python benchmarks/coding_task.py run --task books-store-test --preset spec003 --trace-out run.jsonl [--keep]
```

- `prepare` makes or checks the base copy for the pinned commit, including `npm ci`. It is the only step that uses the network, and the operator runs it.
- `run` makes a fresh working copy, runs the agent, grades the result, and prints the diff for review. `--keep` keeps the working copy for the owner. Otherwise it is deleted after grading.
- `run --keep-last-passing` optionally checkpoints the single writable test file in memory per attempt. A full task run (explicit or automatic) must exit successfully without timing out, pass at least one test and report no failures. Neither isolated reruns nor mutation probes qualify. Before grading, restore the latest checkpoint if the file differs. Without a checkpoint, keep the final edit. The grade records `checkpoint_restored`; the outcome still describes the model run. The kept copy, diff and grade must refer to the same file. Only the selected file goes to the hidden grader.
- Exit 0 when the grade passes, 1 otherwise.
- The trace is UTF-8 JSON Lines and stores no file contents or model text.
