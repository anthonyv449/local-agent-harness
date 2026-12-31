# Decisions

- **Native loop with Ollama**. The harness owns chat state and tool dispatch. Ollama provides inference and templating. Start on Vulkan and verify placement with a real run.
- **Fixture catalog**. Model-supplied IDs resolve against a fixed operator-approved catalog. This makes authorization testable before repository access.
- **Standard-library transport**. Milestone 1 uses fixed loopback HTTP with a bounded response body and caller deadline. This keeps the CLI runnable with the installed Python.
- **Saved sessions in SQLite**. Coding runs save their conversation to one local file outside any Git repository. SQLite ships with Python, keeps completed writes after a crash, and can be searched across runs, which later memory work needs. Traces stay separate because they are committed to a public repository.
