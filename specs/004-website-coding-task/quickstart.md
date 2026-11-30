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
