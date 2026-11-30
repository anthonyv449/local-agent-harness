# Feature Specification — Read-only website trace

**Feature Branch** `003-website-trace`  
**Created** 2026-11-28  
**Status** Implemented and verified on 2026-11-29. SC-001 to SC-005 are met as written. Reproduce with `--preset spec003`. The main held-out task, Article viewed, still fails and is recorded as an open generalization gap. See the [held-out checkpoint](../../docs/experiments/website-trace-checkpoint.md). Pilot work began before this spec existed, and the experiments below are its evidence history.  
**Roadmap** Milestone 3, comparing context retrieval strategies on real committed source. Meeting this spec is the entry gate for milestone 4, the website coding task.

**Input** Measure whether the local agent can trace a website feature from the React screen, through the frontend store and its HTTP request, to the Azure Functions handler that serves it, with every link cited from source it actually read.

## User Scenarios & Testing

### User Story 1 — Trace a feature from UI to backend (Priority P1)

A developer names a website screen. The agent finds the component's call into its store, the store's HTTP request, and the backend route and handler. It answers with all three links and cites a line it opened for each one.

**Why this priority** It is the capability this feature exists to measure, and milestone 4 depends on it.

**Independent Test** Run the Books and Article tracing tasks against the approved snapshots with the pinned local model. Grade each link against the expected source lines and the lines the run opened.

**Acceptance Scenarios**

1. **Given** the approved snapshots and a tracing task, **When** the agent answers, **Then** the answer names the component, store, request path, HTTP method, route template, and handler, and cites a line for each of the three links.
2. **Given** an answer that cites a line the run never opened, **When** it is graded, **Then** that citation does not count as evidence.
3. **Given** an answer that is missing a link, **When** recovery budget remains, **Then** the harness says which links lack evidence without revealing unread file names or line numbers.

### User Story 2 — Keep source access inside an operator-approved boundary (Priority P1)

The operator chooses the repositories, the pinned commits, and the files the agent may see. The agent cannot read anything else, cannot change the checkouts, and cannot reach the running site or its endpoints.

**Why this priority** The project's rules require a specified permission boundary before an agent tool exists. These tools were added during the pilot without one.

**Independent Test** Offline tests issue reads outside the approved list, malformed ranges, unissued candidate IDs, and oversized files, then confirm each is refused and changes nothing.

**Acceptance Scenarios**

1. **Given** a file outside the approved list, **When** the agent requests it, **Then** the request is refused and recorded.
2. **Given** a checkout whose working tree differs from the pinned commit, **When** the agent reads, **Then** it sees only the committed content.
3. **Given** any run, **When** it finishes, **Then** both checkouts are unchanged and no network request has left the machine.

### User Story 3 — Compare retrieval strategies under identical conditions (Priority P2)

The operator turns on one retrieval or recovery strategy at a time and compares it with a baseline on the same tasks, snapshots, model, settings, and budgets.

**Why this priority** Milestone 3 is a comparison of retrieval strategies. Most pilot changes recovered one link and lost another, so isolated comparisons are how progress is judged.

**Independent Test** Run a baseline and one strategy on both tasks, then confirm the traces record the configuration, reads, coverage, outcome, and timing.

**Acceptance Scenarios**

1. **Given** a strategy is off, **When** the harness runs, **Then** its behavior matches the default.
2. **Given** a completed comparison, **When** it is documented, **Then** the note records successes and failures, links the raw traces, and states what the comparison cannot separate.

### Edge Cases

- A search returns no matches, or only matches the model has already read.
- A read window ends one line before or after the line that carries the link.
- The model answers before reading all three links, repeats a read, or proposes an ID that search never issued.
- The tool, turn, generation, or time budget runs out while a link is still missing.
- Several backend routes match the feature name, and only one serves the screen.
- A recovery step and a progress message compete for the same tool budget.

## Requirements

### Functional Requirements

- **FR-001** Resolve every source read against an operator-approved list of files at pinned commits. Refuse anything else.
- **FR-002** Read committed content only. Never read the working tree, run the website, call an endpoint, or write to a checkout.
- **FR-003** Bound file size, read length, search results, tool calls, turns, generated tokens, and run time.
- **FR-004** Let the agent search the approved files and open numbered line ranges or issued search candidates.
- **FR-005** Count a citation as evidence only when the run opened that line.
- **FR-006** Grade each tracing task by link: UI call into the store, frontend HTTP request, and backend route and handler.
- **FR-007** Keep every retrieval and recovery strategy opt-in, with defaults unchanged.
- **FR-008** Label any strategy that uses grader knowledge, such as which expected lines have been read, and exclude it from SC-001.
- **FR-009** Record configuration, model identity, read ranges, link coverage, outcome, and timing for each run without storing source excerpts or answer text.
- **FR-010** Include at least one held-out tracing task that was not used while developing strategies.

### Key Entities

- **Approved snapshot** A repository, a pinned commit, and the list of files the agent may read from it.
- **Tracing task** A question about one screen, plus the expected source lines for each of its three links, which stay in the grader.
- **Link** One step of the trace with its expected anchor lines.
- **Strategy** An opt-in change to search, reading, recovery, or progress reporting.
- **Run trace** The metadata record for one run.

## Success Criteria

- **SC-001** With a configuration that uses no grader knowledge, the agent returns all three links with verified citations on Books, Article, and at least one held-out task.
- **SC-002** Offline tests verify that every refused request in User Story 2 changes nothing, and that defaults are unchanged when strategies are off.
- **SC-003** Every comparison reports per-link coverage and outcome for both conditions, with the raw traces linked from its note.
- **SC-004** A configuration that meets SC-001 also meets it on a repeat run with the same pinned settings.
- **SC-005** Runs finish inside the recorded budgets. A change to any budget is reported as its own condition.

## Scope

Read-only analysis of the personal website frontend and API at pinned commits. Out of scope: editing code, running the website, calling endpoints, reading the working tree, and other repositories. Code changes on the website belong to milestone 4 and need their own spec.

## Assumptions

- The pinned Qwen3-4B Instruct model, Ollama runtime, 4096-token context, and sampling settings from earlier experiments stay fixed unless a comparison changes them. Qwen3 8B (digest `500a1f067a9f…`) was approved on 2026-11-29 as a model-size condition.
- At temperature 0 with a fixed seed, repeated runs on this machine give identical traces, as the reproducibility check showed.
- The operator approves the snapshot file lists and adds held-out tasks from the same two repositories.
- Route detection targets Azure Functions C# route attributes. Other frameworks are out of scope.

## Evidence history

These pilot experiments predate the spec and are its baseline: [read-only pilot](../../docs/experiments/website-read-only.md), [generation cap](../../docs/experiments/website-generation-cap.md), [read focus](../../docs/experiments/website-read-focus.md), [structured read](../../docs/experiments/website-structured-read.md), [citation recovery](../../docs/experiments/website-citation-recovery.md), [candidate reads](../../docs/experiments/website-candidate-reads.md), [candidate constraints](../../docs/experiments/website-candidate-constraints.md), [match-first](../../docs/experiments/website-match-first.md), [handler intent](../../docs/experiments/website-handler-intent.md), [route enumeration](../../docs/experiments/website-route-enumeration.md), [trace coverage](../../docs/experiments/website-trace-coverage.md), [shared allowlist](../../docs/experiments/website-shared-allowlist.md), [tool budget](../../docs/experiments/website-tool-budget.md), [reserved recovery](../../docs/experiments/website-reserved-recovery.md), the [Books anchor correction](../../docs/experiments/website-books-anchor.md), [link claims](../../docs/experiments/website-link-claims.md), [Article search and window edges](../../docs/experiments/website-article-search.md), [Article claims and member-name search](../../docs/experiments/website-article-claims.md), and [model size](../../docs/experiments/website-model-size.md). With Qwen3 8B and model-claimed links, Books, Article, and the Writings list held-out task pass with no grader-assisted option and repeat exactly. The no-backend control also passes once a missing route can be declared with evidence. Article viewed still fails, with the UI call and route claimed but not the fetch. See the [held-out checkpoint](../../docs/experiments/website-trace-checkpoint.md).
