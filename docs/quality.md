# Batched Claude Code answer benchmark

| Policy | Cases scored | Exact answers | Accuracy |
|---|---:|---:|---:|
| TokenWise recommendation | 200 | 191 | 95.5% |
| Always advanced | 200 | 200 | 100.0% |

The routed policy retained 95.5% of the advanced policy's exact-answer score on this set.
The separate offline cost estimate showed a 20.38% reduction, below the PRD's 40% target.
The batched run did not measure per-task costs or invoices.

## Method

The dataset contains 25 variations on each of eight short task templates. The text differs from
the training set. Repetition within each template limits what the result says about other work.
Each policy answered the same 200 cases. The routed policy used the CLI aliases from the local
hybrid recommendation. The baseline used Opus. Cases were grouped by policy and alias in CSV
order and split into batches of at most 25. Batch composition therefore differs between policies.

Claude Code ran in a fresh temporary directory with tools disabled, strict MCP configuration,
empty setting sources, session persistence disabled, and JSON output. The prompt asked for a
JSON object mapping case IDs to answers and provided only IDs and questions. The grader checked
that all IDs were present, then compared each value converted to a string and stripped of
surrounding whitespace with the stored answer. The run used 18 CLI calls.

The [batch record](quality-batches.json) lists zero-based CSV row IDs, model IDs reported by
Claude Code, and score counts. The [offline report](benchmark.md) can be regenerated with
`uv run tokenwise benchmark`. The optional Messages API mode scores individual requests and
uses provider token counts. Its results may differ from the batched CLI run.
