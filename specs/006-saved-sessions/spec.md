# Feature Specification — Saved sessions

**Feature Branch** `006-saved-sessions`  
**Created** 2026-12-31  
**Status** User Stories 1 and 2 implemented and tested offline. Not yet run with a live model. User Story 3 (resume) is not started.  
**Roadmap** Groundwork for the memory increment in milestones 6–9. Numbered 006 because 005 is the any-repository draft.

**Input** Save each run's full conversation in a database, so the agent can later learn from past runs.

## Constitution impact

This feature needed an amendment. Version 1.0.0 of principle IV forbade storing prompts and file contents anywhere. Version 2.0.0, approved by the owner on 2026-12-31, allows them only in saved sessions, under these limits:

| Limit in principle IV | How it is enforced |
|---|---|
| Stay on the operator's machine | Local file only. No code sends it anywhere. |
| Outside any Git repository | `check_path` refuses the path before anything is created |
| The operator can delete them | `delete` command. Deleted rows are overwritten in the file. |
| Never committed or published | Follows from the location. Traces keep their old rule. |
| No hidden reasoning | The Ollama client already drops it. The store drops a `thinking` field as well. |

Specs 003, 004, and draft 005 limit what traces store. Those limits are unchanged.

## User Scenarios & Testing

### User Story 1 — Keep what happened in a run (Priority P1)

Each coding run leaves a private record of its conversation, diff, outcome, and grade.

**Acceptance Scenarios**

1. **Given** a run that ends with an answer, **When** its session is read back, **Then** it holds every message the model was sent, in order, then the answer, the diff, and the grade.
2. **Given** a run that crashes or is killed, **When** its session is read back, **Then** everything up to that point is there, including the tool call that was running.
3. **Given** any run, **When** its trace is read, **Then** the trace holds no prompt, file content, or model text.
4. **Given** a save that fails partway, **When** the run continues, **Then** its result is unaffected and the trace records `session_save_failed` once.

### User Story 2 — Review and delete sessions (Priority P1)

The operator can list, read, export, and delete sessions from the command line.

**Acceptance Scenarios**

1. **Given** several sessions, **When** one is deleted, **Then** its text is gone from the database file and the others are unchanged.
2. **Given** an ID that matches no session or more than one, **When** it is passed to `delete`, **Then** nothing is deleted.

### User Story 3 — Resume an unfinished run (Priority P2, not started)

Saved messages are not enough to resume. `run()` also keeps counters and flags in memory, such as tool calls used and whether tests ran since the last write, and the run's working copy must survive. A plan for this story must cover all three.

## Requirements

- **FR-001** Save each message when it joins the conversation, and an assistant's tool calls before any of them runs.
- **FR-002** Record the task ID, repository path, commit, model, settings, outcome, and grade with each session. Give each retry its own session.
- **FR-003** Refuse a database path inside any Git repository, before loading the model.
- **FR-004** Never store reasoning text. Tool crashes are stored in full as `tool_crash` events (spec 005, FR-025).
- **FR-005** Never let a failed save change a run's result. After a failure, save nothing more in that session, so it has no hidden gap.
- **FR-006** Save by default for coding runs, with `--no-save-session` to turn it off. Fixture and tracing runs save nothing.
- **FR-007** Use only the standard library. Refuse a database written by a different schema version.

## Out of scope

- **Memory.** Nothing reads sessions back into a prompt. When that is built, sessions from held-out tasks must not feed it, or those tasks stop being held out. The task ID is stored with each session so they can be excluded.
- **Encryption.** The file is as private as the operator's account. Anything running as that user can read it, including tests the agent wrote (see spec 004 on isolation).
- **Forensic deletion.** Deleting overwrites the rows in the database file. It does not wipe temporary files SQLite has already removed, or backups.
