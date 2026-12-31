# Quickstart — Website coding task

## Prerequisites

Python 3.12, Node 24, npm 11, Ollama with `qwen3:8b`, and the owner's website checkout containing commit `bc8b54fc`.

```powershell
$env:PYTHONPATH = 'src'
python -m unittest discover -s tests
```

## Validation by phase

| Phase | Run | Expected |
|---|---|---|
| 1. Working copies | Offline tests, then `coding_task.py prepare` | Base copy created once. The owner's checkout status and HEAD are unchanged. |
| 2. Tools | Offline tests | Writes outside the allowlist, oversized content, and other commands are refused. The network guard makes `fetch` and `http` throw. |
| 3. Grader | Offline test with a reference test file written by the operator | The reference test passes on the real store and fails on all six mutants. An empty test catches none. |
| 4. First live run | `coding_task.py run --task books-store-test --preset spec003 --keep` | A diff for review, the Jest result, and a grade. |
| 5. Repeat | The same command again | The same outcome. |
| 6. Package | Task folder with text and grader | An external agent can take the same task. |

Record each live run in `docs/experiments/` with its trace, and link it from the spec.

## Unattended runs (`--preset auto`)

`auto` is the setting for runs nobody is watching: `qwen3-coder:30b`, the general harness rules, test-writing guidance, a 600 s run with 300 s per reply, 16 tool calls, a 16K context, and the unattended safeguards.

```powershell
$env:PYTHONPATH = "src;benchmarks"
python benchmarks/coding_task.py run --website C:\Users\antho\Code\personal-website `
  --task books-store-test --preset auto --keep --trace-out docs\experiments\my-run.jsonl
```

What `--unattended` (part of `auto`) does:

- **Keeps the PC awake** for the length of the run with a per-process Windows request (`SetThreadExecutionState`), released when the run ends. No power settings are changed.
- **Starts Ollama if it is down**: the Ollama app on Windows, otherwise `ollama serve`, then waits up to 60 s for it to answer.
- **Allows a cold model load**: the warm-up request may take up to 300 s instead of 60 s.
- **Retries infrastructure failures only**: if Ollama becomes unavailable, the run starts again in a fresh working copy, once by default (`--retries`). A run the model fails is never retried. Each attempt has its own `pilot` event with `attempt`, `ollama_started`, `warm_up_s` and `kept_awake`, and a `retry` event records why.

Several runs in a row: `benchmarks\run_matrix.ps1 -Model qwen3-coder:30b -Preset auto -Label <label>`. Progress: `benchmarks\matrix_status.ps1 -Pattern <label>`.

## Test-strength checks

- `--mutation-check` offers `check_tests`: small generic changes to the functions the tests call (remove a call, negate a condition, change a literal, leave out one property of an object passed to a call), at most 20 per check, reporting the ones no test noticed and how many were not tried.
- `--isolation-check`: when tests fail, each failing test is rerun alone; tests that pass alone but fail together are named as sharing state.
- `--preset isolated` turns on both, with the `auto` limits and unattended safeguards.
- By hand: `python benchmarks/mutation_probe.py --task books-store-test --test <file> [--isolation]`.
