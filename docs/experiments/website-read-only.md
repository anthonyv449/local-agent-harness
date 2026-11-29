# Read-only website pilot

The pilot used seven explicitly selected committed files across local website snapshot bc8b54fc321bc1d521a2204c035fa7d72fd3ca91 and API snapshot e5ab641ca461aff4d019f3d967abd5f69d4da85b. The source adapter read fixed Git blobs and exposed literal search and numbered read ranges from that catalog. It did not read working-tree files, run the site, or call an API endpoint. Qwen3-4B ran through the local Ollama server. The retained traces contain metadata and rubric checks.

## Verified path

- The Books component uses useBookStore and calls loadBooks in remotes/books/index.js lines 24–29.
- loadBooks calls withApiPath("/books") and fetches the URL without title or author query parameters in remotes/books/store/useBookStore.js lines 10–13.
- The SearchBooks Azure Functions handler declares GET on route template books in BooksFunctions.cs lines 43–45. It returns Bad Request if both title and author are blank at lines 48–54.
- If the frontend's configured base or host fallback resolves to this handler without adding query parameters, the pinned frontend request meets that 400 branch. This is a source-level finding. No deployed routing or live behavior was tested.

## Outcomes

| Run | Outcome |
|---|---|
| [Initial native run](website-read-only-baseline.jsonl) | One literal search returned no matches. The model reported searching for the entire “Books React screen” phrase and stopped. |
| [Native retry](website-read-only-search-guided.jsonl) | An identifier search returned matches after tighter search guidance and per-file hit caps. The next response hit the generation limit before a final answer. |
| [Evidence-only control](website-read-only-evidence-control.jsonl) | Preselected numbered excerpts yielded the expected component, store, path, method, handler, and citations. The model also added an inaccurate qualifier suggesting empty filters determine handler invocation. Routing and validation are distinct. |

The control initially failed one citation check because the grader recognized only individual line numbers. It now recognizes ranges and the rerun passed all eight automated checks. Manual review still found the query-filter qualifier error. The pilot has not demonstrated an autonomous end-to-end trace.

From the harness directory, set PYTHONPATH=src and run python benchmarks/website_read_only.py with --frontend and --api set to the approved checkout paths. Add --evidence-control to replay the guided comparison. All 24 offline tests passed.
