<!-- Sync Impact Report: initial ratification, v1.0.0. Five principles added. No template changes. -->
# Local Agent Harness Constitution

## Core Principles

### I. Own the agent loop

Keep conversation state, dispatch, authorization, limits, and evaluation visible in native code.

### II. Reuse supporting technology

Prefer reuse, configuration, and supported extensions. Add custom mechanisms when they teach an agent concept or solve a measured problem.

### III. Enforce permissions in code

Treat model output and file contents as untrusted data. Restrict access to operator-approved inputs and keep inference local. Use isolated branches or worktrees for changes. Publishing, deployment, and production access require explicit approval.

### IV. Measure outcomes

Pin tasks, model artifacts, and settings where practical. Record successes, failures, and executor identity without storing prompts, fixture contents, or hidden reasoning.

### V. Keep requirements and evidence together

Use GitHub Issues for the backlog and Spec Kit for requirements, plans, tasks, and verification. Keep the harness separate from the website.

## Governance

Review the constitution during feature planning and acceptance. Amend it with explicit owner approval and record the impact in the spec. Use major versions for incompatible principle changes, minor versions for new principles, and patches for clarifications.

**Version** 1.0.0 | **Ratified** 2026-11-28 | **Last amended** 2026-11-28
