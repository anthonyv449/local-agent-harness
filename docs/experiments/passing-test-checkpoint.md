# Keeping the last passing test file — 2026-12-31

## Spec 005 T008: comparison before the checkpoint

On Windows, `c9f2280` ([PR #12](https://github.com/anthonyv449/local-agent-harness/pull/12)),
website `bc8b54fc`, local Ollama 0.40.25, `qwen3-coder:30b` (`06c1097efce0`),
`--preset isolated`, seed 42, temperature 0, 600 seconds per attempt. The scores below
are from the six hidden mutations per task, not the agent's `check_tests` tool.

- [Spec 004](coding-limits-and-models.md): Books passed on the real store and caught 5/6
  in all three runs. Resume passed the hidden grader in two of three runs (6/6).
- Both December 31 pairs on the PR head: Books passed 5/5 Jest tests but caught 3/6
  (credentials, empty 204, error status). Resume passed 4/4, then added a failing
  fifth test and timed out. The final file failed on the real store, so it earned 0/6.
  The new assertion expected a failed reload to clear previously loaded markdown.

This is a comparison, not evidence that the toolset refactor caused the lower scores.
The earlier baseline also predates changes to the agent's mutation feedback.

## Separate experiment: `--keep-last-passing`

Use the same settings and add one flag. No changes to prompts, model budgets or graders.

```powershell
$env:PYTHONPATH = 'src;benchmarks'
python benchmarks/coding_task.py run --website <website-checkout> --task resume-store-test --preset isolated --keep-last-passing --keep --trace-out resume-checkpoint.jsonl
```

Live runs in order, each in a fresh copy:

1. Resume: last Jest run 3/4, no full pass to restore, model timeout, 0/6.
2. Books: 5/5, model answered, 3/6, same three mutations as before. No restore.
3. Resume after Books, matching the original run order: 5/5, model timeout, 6/6.
   The fifth test passed this time. The checkpoint did not need to restore anything.

**Scripted regression, not a live score:** Used the first four tests from the retained
failing Resume file, then the complete five-test file, then a scripted model timeout.
This reconstructs the failure pattern, not the exact earlier edit. Real Jest passed 4/4,
then failed 1 of 5. The harness restored the four-test version before grading and the
unchanged hidden grader scored it 6/6. The recorded outcome remained `model_timeout`.

Existing suites and the owner checkout were unchanged. The checkpoint only protects
against a failing or untested later edit in the same attempt. It cannot choose between
two passing edits by hidden score, or recover a run that never passed. The live trials
do not establish a higher pass rate or replace spec 005's later three-run comparison.
