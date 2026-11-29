# Fixture baseline

Windows 11, Radeon RX 6600, Ollama 0.40.19, `qwen3:4b-instruct-2507-q4_K_M`, digest `0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`. Context 4096, generation cap 512, temperature 0, model seed 42.

| Suite | Tools off, correct | Tools on, correct | Successful fixture reads |
|---|---:|---:|---:|
| [v1 — original prompt](fixture-baseline-v1.jsonl) | 0/3 | 2/3 | 3/3 |
| [v2 — verbatim instruction](fixture-baseline-v2.jsonl) | 0/3 | 1/3 | 3/3 |
| [v3 — seeded fixtures and literal scoring](fixture-baseline-v3.jsonl) | 0/3 | 1/3 | 3/3 |

Each mode uses the same two tasks and values within a suite. The release marker runs cold and warm. The support code runs warm. The tool-off trials have no access to the values. The first two suites generated unseeded values and matched case-insensitively. The third suite is reproducible with fixture seed 42 and matches case-sensitively. Because the fixture values differed between suites, these runs cannot isolate the effect of prompt wording.

The seeded run scored the support code correctly after an authorized read. Both release-marker answers missed the literal value despite successful reads. The normal CLI also read its approved fixture and returned the exact marker `QUARTZ-4817`. This meets the live round-trip criterion. Each suite returned a nonzero exit code because the benchmark flags any incorrect tool-enabled answer.

Ollama reported 100% GPU placement, with about 2.96 GiB of model allocations in VRAM. The seeded tool-enabled trials completed in 6.31 s cold and 0.69–0.73 s warm, at 69.16–69.84 generated tokens/s. These traces record timings, usage, and outcomes without raw fixture values or answers.

The first sandboxed CLI attempt could not reach loopback. Host loopback access succeeded and the approved model was downloaded. No benchmarks used a remote model.
