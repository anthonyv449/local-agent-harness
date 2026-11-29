# Tasks — Fixture-only agent

## Phase 1 — Setup

- [x] T001 Define package and ignore rules in pyproject.toml and .gitignore.

## Phase 2 — Foundations

- [x] T002 Define the model contract and bounded event loop in src/agent_harness/runtime.py.

## Phase 3 — User Story 1

- [x] T003 [US1] Verify the tool round trip, access boundary, and stop conditions in tests/test_agent.py.
- [x] T004 [US1] Implement the fixture catalog and permission checks in src/agent_harness/fixtures.py.
- [x] T005 [US1] Connect Ollama and the CLI in src/agent_harness/ollama.py and src/agent_harness/__main__.py.

## Phase 4 — Verification

- [x] T006 Document usage in README.md and add benchmarks/fixture_baseline.py.
- [x] T007 Record live evidence in docs/experiments/fixture-baseline.md.

Setup precedes the runtime contract. Policy and protocol tests use independent inputs. Verify the scripted round trip before running the live baseline.

## Phase 5 — Explicit fixture requirements

- [x] T008 [US2] Track required reads and issue a tool-free final request in src/agent_harness/runtime.py.
- [x] T009 [US2] Expose repeatable fixture requirements in src/agent_harness/__main__.py and document them in README.md.
- [x] T010 [US2] Verify single, sequential, and batched reads plus failure paths in tests/test_agent.py. Record live one- and two-fixture checks in docs/experiments/required-fixtures.md.
