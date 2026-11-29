# Generation cap and model-selected repository reads

The model received the same Books tracing task and a suggested starting search term. Neither native condition supplied source excerpts, file IDs, or line ranges. The operator approved a seven-file catalog from the two pinned commits used in the [read-only pilot](website-read-only.md). The model, prompt, tools, 4096-token context, and sampling settings were fixed for the two cap trials. Each run warmed the model with the same short request.

| Condition | Searches | File reads | Outcome | Agent elapsed |
|---|---:|---:|---|---:|
| [512 generated tokens](website-generation-cap-512.jsonl) | 1 | 0 | Generation limit | 9.44 s |
| [1024 generated tokens](website-generation-cap-1024.jsonl) | 1 | 0 | Answer failed route and citation checks | 8.09 s |
| [1024 with required repository reads](website-required-reads-v1.jsonl) | 2 | 0 | Required source reads missing | 16.52 s |

At 1024, the second response finished after 462 reported generated tokens. It named the store as the component and the API class as the handler, and did not cite the route trigger. The separate opt-in read requirement asked the model to open one file from each checkout while letting it choose every file ID and range. The first premature answer was rejected and retried once. The model made a second search but opened no files, so the harness reported missing evidence.

This pilot gives the model source access without excerpt injection. It does not establish successful autonomous tracing or arbitrary repository-wide search. The failure observed here was the transition from search results to explicit reads. A next controlled comparison could narrow the offered tools to read_source for one turn after a useful search, while the model still decides what to open. The standard CLI generation cap remains 512. All 26 offline tests passed.
