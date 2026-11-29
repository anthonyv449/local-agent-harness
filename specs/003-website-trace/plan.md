# Implementation Plan — Read-only website trace

**Branch** `003-website-trace` | **Date** 2026-11-28 | **Spec** [spec.md](spec.md)

**Roadmap** Milestone 3. Meeting SC-001 opens milestone 4.

## Summary

Make the website trace a fair, held-out measurement, then fix the two failure modes the pilot isolated. First, give every task the same wider set of approved files, record new baselines, and lock the answers for held-out tasks before further tuning. Second, stop exploration from starving recovery by reserving part of the tool budget for recovery and starting a link's recovery as soon as it is known to be missing. Third, replace the grader-assisted checklist with links the model claims itself and the harness verifies from read lines, then switch to a tool-free answer turn once all three are claimed. Judge the result on Books, Article, and held-out tasks.

## Technical Context

- **Language** Python 3.12, standard library only, as in specs 001 and 002.
- **Inference** Local Ollama 0.40.19 on loopback, `qwen3:4b-instruct-2507-q4_K_M` pinned by digest, 4096-token context, temperature 0, seed 42, generation cap 1024 for website tasks.
- **Source access** Git blobs read with `git cat-file` at the pinned commits `bc8b54fc` (website) and `e5ab641c` (API). No working-tree reads.
- **Testing** `unittest` offline suite with scripted models. Live runs through `benchmarks/website_read_only.py`.
- **Platform** Windows 11, Radeon RX 6600, PowerShell 5.1. Traces are JSON Lines in UTF-8.
- **Budgets today** 8 tool calls, 10 turns, 120 s per run, at most 2 citation recoveries.
- **Scale** Two repositories, about 15 frontend screen and store files and about 8 API files with HTTP triggers in the shared allowlist.

No open clarifications remain. Decisions are recorded in [research.md](research.md).

## Constitution Check

| Principle | Status |
|---|---|
| I. Own the agent loop | Pass. Budget split, recovery triggering, link claims, and the answer-only switch live in `runtime.py` and the benchmark, not in prompts alone. |
| II. Reuse supporting technology | Pass. Reuses the existing intent search, route enumeration, candidate reads, and the answer-only turn proven in spec 001. No new dependency. |
| III. Enforce permissions in code | Pass. The allowlist widens but stays operator-approved and pinned. Claims are checked against lines actually read. Model output and source text stay untrusted. Work happens on this feature branch. |
| IV. Measure outcomes | Pass. Every condition is pinned and recorded, failures included. Held-out answers are committed before strategy work. Traces store metadata only. |
| V. Keep requirements and evidence together | Pass. Experiment notes link to this spec. Held-out tasks and the shared allowlist are recorded in the data model. |

Post-design re-check: still passes. The grader-assisted checklist is kept only as a labeled upper-bound condition (spec FR-008), so it does not count as evidence for SC-001.

## Project Structure

### Documentation

```text
specs/003-website-trace/
├── spec.md
├── plan.md            # this file
├── research.md        # decisions and rationale
├── data-model.md      # tasks, links, allowlist, budgets, claims, traces
├── quickstart.md      # how to validate each phase
├── contracts/
│   ├── benchmark-cli.md   # flags and their dependencies
│   └── source-tools.md    # model-facing tool and claim schemas
└── checklists/requirements.md
```

### Source code

```text
src/agent_harness/
├── committed_sources.py   # allowlist, pinned reads, search windows, candidates
└── runtime.py             # loop, budgets, recovery triggers, claims, answer-only switch
benchmarks/
├── website_read_only.py   # tasks, grading, conditions, shared allowlist
└── website_tasks.py       # new: task definitions and locked held-out answers
tests/test_agent.py        # offline coverage for every new policy
docs/experiments/          # one note and raw traces per comparison
```

Task definitions move out of the benchmark into `website_tasks.py` so the held-out answers live in one reviewable, committed place.

## Phases

1. **Shared allowlist and new baselines.** One allowlist for all tasks. Rerun the route-enumeration configuration on Books and Article and record the new baseline.
2. **Lock held-out tasks.** Add the article-viewed, Writings list, and no-backend tasks with expected lines, commit them, then leave them unrun until a checkpoint.
3. **Budget test.** Rerun the grader-assisted checklist with 12 tool calls and no other change.
4. **Reserved recovery.** Split the budget into exploration and recovery calls, and start a missing link's targeted search when exploration ends.
5. **Model-tracked links.** The model claims each link with a file and line. The harness checks the line was read and has the right shape, then requests a tool-free answer once all three are claimed.
6. **Window edges.** Configure leading and trailing context together and compare a symmetric window.
7. **Checkpoint.** Run the best configuration on every task, including held-out ones, twice, against SC-001 and SC-004.

Each phase ends with offline tests, a live comparison against the latest baseline, and an experiment note.

## Complexity Tracking

No constitution violations to justify.
