# Explicit fixture requirements

On Ollama 0.40.19 with the pinned Qwen3-4B baseline, the single-fixture CLI task read site-config once and returned QUARTZ-4817 after a tool-free final request. The two-fixture task read site-config and support-config in one model turn and then returned both QUARTZ-4817 and BIRCH-9273 in the final answer. The traces showed the final-answer request after one and two successful reads, respectively.

Offline tests cover sequential and batched tool calls, duplicate reads, failed reads, early answers, and unexpected calls after tools are disabled. The live checks cover one example per task size.
