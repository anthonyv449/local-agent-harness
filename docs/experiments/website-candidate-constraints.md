# Candidate ID constraints and repeat-read hints

Repeated the two pinned website tasks from the [candidate window comparison](website-candidate-reads.md) with the same local model and read budgets. The new option exposes the IDs issued in the current run as an enum in both the tool schema and structured selection. The dispatcher continues to reject unissued IDs. When a native call proposes an unknown ID, the harness can attempt one structured reselection. If a proposed window is already completely observed, it returns a hint pointing to the prior range and suggests choosing another candidate or an unread adjacent window. No file is opened again for that request.

| Task | Earlier candidate run | Constrained candidate run |
|---|---|---|
| Books | Five reads, with two repeated ranges. Covered the fetch but missed the UI and route anchors. | Five successful reads, no repeated windows or unknown IDs. All three required citation anchors were missed. Tool limit at 21.41 s. |
| Article | Two unknown IDs rejected. No successful reads. | Three successful reads, one in each relevant file. All three required anchors were missed. Turn limit at 24.88 s. |

Neither constrained run fully traced the endpoint. The constraints improved call validity in this comparison. They did not improve line-range relevance. The constrained Books run selected adjacent windows around its best evidence instead of the requested lines. Article used a range starting at line 21, immediately after the fetch at line 20, and opened API lines 25–33 instead of the route at line 41. No live run hit the new duplicate-hint branch because neither repeated a fully read range. A scripted offline test verified that branch, along with the dynamic enum and the invalid-ID recovery path.

Compare the [Books trace](website-candidate-constraints-books.jsonl) and [Article trace](website-candidate-constraints-article.jsonl). Run the earlier candidate benchmark with --constrain-candidates added to reproduce. All 40 offline tests passed. Both checkout snapshots and the CLI defaults stayed the same.
