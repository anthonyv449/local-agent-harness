# Read-focused turn after repository search

Repeated the Books trace with the same seven-file committed catalog, pinned Ollama model, 4096-token context, 1024-token generation cap, and repository-read requirement. Neither condition supplied source excerpts, file IDs, or line ranges in the task. Both runs warmed the model before timing.

The experimental flag offers only read_source on the next request after a search with results. Empty searches keep both tools available. The normal tool list resumes after the focused turn. During the focused turn the dispatcher denies calls to other tools.

| Condition | Searches | Source reads | Outcome | Elapsed |
|---|---:|---:|---|---:|
| [Both tools throughout](website-read-focus-control.jsonl) | 2 | 0 | Required source reads missing | 16.08 s |
| [Read-focused turn after search](website-read-focus-focused.jsonl) | 1 | 0 | Required source reads missing | 15.01 s |

The focused run received matches, saw only read_source on the next turn, and returned ordinary answer text. The evidence requirement rejected that answer and allowed one retry. The model still did not request a read. A smaller tool list alone did not elicit the desired action.

The next comparison could require structured read selection on the focused turn, with the model choosing the approved file ID and line range and the dispatcher enforcing the same checks. The existing read-focus flag remains opt-in. All 29 offline tests passed. The source checkouts and CLI defaults stayed the same.
