# Feature Specification — Fixture-only agent

**Feature Branch** `001-fixture-agent`  
**Status** Implemented and verified. See the [baseline results](../../docs/experiments/fixture-baseline.md).

## User Scenarios & Testing

### User Story 1 — Answer from an approved fixture (Priority P1)

A developer asks for an unpublished value in a synthetic fixture. The model requests a tool, observes the approved fixture data, and answers with the exact value.

**Independent Test** Run a scripted model against a temporary fixture, then repeat with the pinned local model.

### Edge Cases

Unknown tool or fixture, malformed arguments, reparse points, invalid UTF-8, large files, repeated failures, backend timeout, and exhausted budgets.

## Requirements

### Functional Requirements

- **FR-001** Expose a CLI for a local task and keep conversation history for the run.
- **FR-002** Offer a single structured tool that reads an approved fixture by opaque ID.
- **FR-003** Enforce bounded reads and independent authorization before opening fixture content.
- **FR-004** Bound model turns, tool attempts, repeated failures, response size, and run time.
- **FR-005** Record structured execution metadata without raw prompts, results, or hidden reasoning.
- **FR-006** Support deterministic tests and an opt-in live baseline against the same fixture tasks.

### Key Entities

A run contains chat messages and limits. A fixture ID identifies an approved file. A tool observation is returned to the model as data.

## Success Criteria

- **SC-001** A live trace shows an authorized tool call followed by the exact answer.
- **SC-002** Offline tests verify the round trip, refusal paths, and termination.
- **SC-003** The experiment records pinned model and runtime identity, placement, timings, token counts, and task outcomes.

## Assumptions

Fixture files and their directory are operator controlled, with no concurrent untrusted writers. The operator starts the local inference server.

### User Story 2 — Require an explicit set of fixtures (Priority P2)

The operator can list required fixture IDs. The run must retain read capability until each ID has a successful observation. Duplicate and unsuccessful reads do not satisfy missing IDs. A premature answer fails the run. After satisfying the set, the harness requests a final answer with no tools and preserves all tool observations.
