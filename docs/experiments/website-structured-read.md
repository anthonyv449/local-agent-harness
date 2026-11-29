# Structured read recovery and ranked search

Ran two native Books traces on the same pinned local website and API commits with Qwen3-4B, a 1024-token generation cap, and the existing requirement for a read from each repository. The prompts supplied no excerpts, paths, or line ranges. After the model attempted to answer from search results, the harness asked once for a JSON object containing a model-selected file ID, start line, and line count. The dispatcher validated and executed it under the usual policy. Subsequent requests used the normal search and read tools.

| Search configuration | Successful file reads | Correct handler and route | Citation review | Elapsed |
|---|---:|---|---|---:|
| [Original search](website-structured-read-baseline.jsonl) | 3 | No. The model gave the class, BooksFunctions, as the handler. | API route declaration was missing. | 32.19 s |
| [Ranked search](website-structured-read-ranked.jsonl) | 3 | Yes. SearchBooks, HTTP GET, route template books. | Correct UI and API lines. The frontend fetch itself had no exact line citation. | 25.94 s |

Ranked search preserves literal matching. It groups and bounds matches by file, ranking framework route attributes and source declarations ahead of incidental text. In this task it surfaced the backend route and function attributes that the previous top-of-file hits obscured. The structured step elicited valid reads in both runs, and the later reads were chosen by the model through normal calls. The manual review verified the ranked answer against committed source.

The original rubric missed some valid prose citations. Its matcher now accepts common line-reference phrasing. Even with that correction, the ranked answer did not satisfy the full citation requirement because it only cited the store definition and left the fetch line unnumbered. This is a one-task comparison on a seven-file allowlist, with no live endpoint requests or checkout edits.

To reproduce, run benchmarks/website_read_only.py with the approved checkout paths, --generation-cap 1024, --warm-up, --require-repository-reads, and --structured-read-recovery. Repeat with --rank-search-hits. Both options are opt-in. All 31 offline tests passed.
