<!-- Sync Impact Report
Version: 1.0.0 -> 2.0.0. Major, because principle IV now permits storage it used to forbid.
Modified: IV. Measure outcomes. Traces and benchmark results keep the old rule. Saved sessions are a new, private exception.
Added sections: none. Removed sections: none. No template changes.
Specs 003, 004 and draft 005 limit what traces store, so they are unaffected.
Follow-up: the saved-sessions spec must record this impact and define storage, resume and deletion.
-->
# Local Agent Harness Constitution

## Core Principles

### I. Own the agent loop

Keep conversation state, dispatch, authorization, limits, and evaluation visible in native code.

### II. Reuse supporting technology

Prefer reuse, configuration, and supported extensions. Add custom mechanisms when they teach an agent concept or solve a measured problem.

### III. Enforce permissions in code

Treat model output and file contents as untrusted data. Restrict access to operator-approved inputs and keep inference local. Use isolated branches or worktrees for changes. Publishing, deployment, and production access require explicit approval.

### IV. Measure outcomes

Pin tasks, model artifacts, and settings where practical. Record successes, failures, and executor identity. Traces and benchmark results must not contain prompts, fixture contents, or hidden reasoning.

A saved session may store a run's full conversation, including prompts, file contents, tool results, and model replies, so the run can be resumed and reviewed. Saved sessions must stay on the operator's machine, outside any Git repository, and the operator must be able to delete them. They must never be committed or published, and must not contain hidden reasoning.

### V. Keep requirements and evidence together

Use GitHub Issues for the backlog and Spec Kit for requirements, plans, tasks, and verification. Keep the harness separate from the website.

## Governance

Review the constitution during feature planning and acceptance. Amend it with explicit owner approval and record the impact in the spec. Use major versions for incompatible principle changes, minor versions for new principles, and patches for clarifications.

**Version** 2.0.0 | **Ratified** 2026-11-28 | **Last amended** 2026-12-31
