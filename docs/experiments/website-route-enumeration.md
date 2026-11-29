# Route enumeration during handler recovery

Replayed the Books and Article tasks on the same approved committed snapshots, pinned Qwen3-4B model, generation and context settings, and normal tool budgets. Both conditions used the task keyword for handler-intent recovery. The difference was how handler search produced candidates. The prior condition ranked literal source hits. The experimental condition enumerated explicit C# HttpTrigger route attributes first and ranked route segments and nearby Function names against the keyword. The model still chose which candidate to open.

| Task | Prior handler ranking | Route enumeration | Full trace with enumeration |
|---|---|---|---|
| Books | One eligible window. Opened the correct route. | One eligible window. Opened BooksFunctions.cs lines 43–49 and observed the trigger on line 45. | Incomplete. Opened the frontend fetch but missed the UI call. |
| Article | No eligible window. Backend route missed. | Five eligible windows. Opened ArticleFunctions.cs lines 39–45 and observed GET articles/{slug?} on line 41. | Incomplete. Missed the frontend UI call and fetch. |

Enumeration recovered the Article backend link without opening more files outside the existing allowlist. The model chose the correct GET handler from several Article routes. The run still reached the tool limit without complete frontend evidence. Books coverage stayed at two of three required links. Neither condition called an HTTP endpoint or modified a checkout.

The scanner handles explicit Azure Functions C# route attributes in the supplied catalog. These two tasks do not establish broader C# or framework coverage. Reproduce with the handler recovery benchmark and add --handler-query task-keyword --enumerate-routes. The option is experimental and the CLI defaults stayed the same.

[Books trace](website-route-enumeration-books.jsonl) · [Article trace](website-route-enumeration-article.jsonl). All 44 offline tests passed.

A later rerun reproduced both traces exactly. See the [trace coverage](website-trace-coverage.md) note.
