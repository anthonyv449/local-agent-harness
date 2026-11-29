# Contract — Model-facing source tools

All tools are offered through native tool calls. Arguments are untrusted. Every call is checked against the allowlist and pinned commits.

## Existing tools

- `search_source {query, intent?}` returns grouped candidate windows. `intent` is one of `auto`, `definition`, `usage`, `request`, or `handler`.
- `read_source {file_id, start_line, line_count ≤ 20}` returns numbered lines.
- `read_candidate {candidate_id, window?}` opens an issued candidate or an adjacent window. With constrained candidates, `candidate_id` is limited to issued IDs.

## New: claim_link

```json
{"link": "ui_call | fetch | route", "file_id": "<allowlisted id>", "line": 1}
```

- Accepted only if `line` was returned by a successful read in this run and matches the link's shape.
- Returns `accepted` or `rejected` with a reason: `unread_line`, `shape_mismatch`, or `unknown_file`. The reason never names an expected line.
- Spends one exploration call.
- After all three links are accepted, the next request offers no tools and asks for the final answer.

## Recovery calls

Harness-started recovery searches and their follow-up reads spend recovery calls, not exploration calls. The model may still choose among the candidates a recovery search returns.
