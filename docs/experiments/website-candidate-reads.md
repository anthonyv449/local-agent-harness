# Candidate-ID reads versus manual source ranges

Compared four native runs using the same pinned website and API commits, Ollama model, intent-aware ranking, search windows, and citation checks. The Books and Article tasks each ran once per read interface. All runs used the same generation, context, and tool budgets. No source excerpts or filenames were supplied in the task.

Search generates ranked windows around matching lines and can show two distinct regions in one file. The manual condition displayed the windows and accepted read_source with a file ID and line range. The candidate condition added run-local IDs and offered read_candidate in place of read_source. It can open the suggested window or up to six adjacent lines in the same approved file. Unknown IDs are rejected. Citations count only lines returned by a successful read.

| Task | Read interface | Successful reads | Required lines observed | Outcome |
|---|---|---:|---:|---|
| Books | [Manual ranges](website-candidate-reads-books-ranges.jsonl) | 4 | 3/3 | Reached the turn limit on the read that completed coverage. |
| Books | [Candidate IDs](website-candidate-reads-books-candidates.jsonl) | 5 | 1/3 | Reached the turn limit after repeating the store and backend windows. |
| Article | [Manual ranges](website-candidate-reads-article-ranges.jsonl) | 2 | 1/3 | Reached the tool limit before opening the API. |
| Article | [Candidate IDs](website-candidate-reads-article-candidates.jsonl) | 0 | 0/3 | Two requests used unknown candidate IDs and were denied. |

For Books, the candidate window included the frontend fetch, but stopped one line short of the accepted UI-to-store anchor. Both backend reads reopened lines 55–63 instead of the route declaration. For Article, the manual read from the store began one line after the frontend fetch. The candidate path removed range arithmetic but still required the model to copy an issued ID and select useful evidence.

The experiment did not complete a fully cited trace in any condition. Keep candidate reads opt-in. A future comparison can test whether short structured selection limited to the latest valid IDs, and returning a duplicate-read hint, reduces these two observed failure modes. All 38 offline tests passed. Neither website checkout or the standard CLI defaults changed.
