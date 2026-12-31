# Roadmap

- **0** Assess Windows hardware, inference, and project tooling.
- **1** Build and measure a read-only fixture agent. [Spec 001](specs/001-fixture-agent/spec.md), done.
- **2–3** Add approved tools and skills, then compare context retrieval strategies. Tools and skills: [spec 002](specs/002-fixture-tools-skills/spec.md), done. Retrieval on real source: [spec 003](specs/003-website-trace/spec.md), done. One held-out task, Article viewed, is an open generalization gap.
- **4–5** Pilot a website coding task and compare with external coding agents. Pilot: [spec 004](specs/004-website-coding-task/spec.md), done. `qwen3-coder:30b` with the isolation and mutation checks writes passing tests on both tasks; the held-out task passes the grader, Books reaches 5 of 6 mutants. Next: a general coding-task command for any repository (spec 005), then the milestone 5 comparison with external agents and Amazon Ergo ([issue #5](https://github.com/anthonyv449/local-agent-harness/issues/5)).
- **6–9** Evaluate memory, planning, coordination, scheduled maintenance, and additional agents as separate increments. Groundwork for memory: [spec 006](specs/006-saved-sessions/spec.md) saves each coding run's conversation, diff, and grade in a private local database. Resuming a run and learning from past runs are not built yet.
