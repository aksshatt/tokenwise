# TokenWise

Universal AI optimization layer: before a task runs, TokenWise recommends the cheapest model that can do it well, the right reasoning effort, and a token and cost estimate.

See [PRD.md](PRD.md) for the full product requirements.

[Demo walkthrough](docs/demo.md) · [Demo video](docs/media/tokenwise-demo.mp4) · [Answer benchmark](docs/quality.md)

## Architecture

```mermaid
flowchart LR
    CLI[CLI or analyze API] --> R[Hybrid classifier and recommender]
    R --> P[Model, effort and cost estimate]
    C[Completion API] --> G[Gateway with rules-based routing]
    G --> K[Exact cache]
    G --> PR[Provider router]
    PR --> A[Anthropic Messages]
    PR --> O[OpenAI Responses]
    X[Context suggestion API] --> XR[Keyword ranking and token budget]
    G --> L[(SQLite usage log)]
    L --> U[Usage and savings API]
    L --> D[Rails and Hotwire dashboard]
```

## Status

Week 1: rules-based classifier, model catalog, estimator, `POST /v1/analyze`.
Week 2: effort clamping, CLI wrapper, gateway core (cache + escalation), usage log, hybrid ML classifier.
Week 3: Anthropic completions, usage and savings API, benchmark, Docker Compose, and Rails reporting.

### Classifier accuracy (5-fold stratified CV, 308 tasks, seed 0)

| Classifier | Correct | Accuracy |
|---|---:|---:|
| Keyword rules | 85/308 | 27.6% |
| ML (TF-IDF + logistic regression) | 268/308 | 87.0% |
| Hybrid (ML if confidence ≥ 0.2, else rules) | 269/308 | 87.3% |

The set contains the original 92 examples plus 216 synthetic additions, with 34–35 tasks per
category. Synthetic prompts can make cross-validation optimistic; these scores are not a measure of
accuracy on real user requests.

## Quick start

Run `docker compose up --build` and open http://localhost:8000/docs. Compose binds the API to
localhost and persists SQLite usage in a named volume. Analysis and usage reporting run offline
when no provider key is set. Set `ANTHROPIC_API_KEY` and/or `OPENAI_API_KEY` before startup to
enable paid completions for the configured providers.
With one key, recommendations use that provider's catalog; with both keys, the gateway can route
across both catalogs.

To run directly with Python and uv:

```bash
uv sync
uv run uvicorn tokenwise.api:app --reload
```

```bash
curl -s -X POST localhost:8000/v1/analyze \
  -H 'content-type: application/json' \
  -d '{"task": "Correct the grammar in this paragraph"}'
```

```json
{
  "category": "grammar",
  "tier": "lightweight",
  "effort": "minimal",
  "model_id": "claude-haiku",
  "estimate": {"input_tokens": 10, "output_tokens": 300, "reasoning_tokens": 0},
  "estimated_cost_usd": 0.00151
}
```

The response also includes up to three other capable models, ranked by estimated cost. Candidates
must meet the task tier and have a context window large enough for the estimated input. If the
catalog has no model at the required tier or no model can fit the estimated input, the API returns
`422`. Alternatives are cost comparisons only; the catalog does not yet contain measured per-model
quality scores. The `confidence` field is the classifier's uncalibrated maximum class score. Scores
below `0.7` raise the minimum recommended tier by one; this is a conservative heuristic, not a
calibrated probability guarantee. `complexity` is a category-based 1–5 heuristic: grammar and rename
are 1, documentation 2, CRUD/UI/general 3, complex debugging 4, and repository analysis/architecture
5. It is not a separate complexity model.

## Gateway completions

Set `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, or both in the API server environment to enable the
corresponding completion providers. The gateway routes each recommended model to its provider.
Set `TOKENWISE_ALLOWED_MODELS` to a comma-separated model ID allowlist to restrict both
`/v1/analyze` recommendations and `/v1/complete` routing, for example:

```bash
export TOKENWISE_ALLOWED_MODELS="claude-haiku,claude-sonnet"
```

The setting applies to API requests and standalone CLI analysis and launches. If no allowed model
meets a task's capability or context requirements, the API returns `403`; the CLI exits with status
`2` and does not launch the tool.
Set `TOKENWISE_MAX_EFFORT` to `minimal`, `low`, `medium`, `high`, or `max` to cap reasoning effort
in API analysis, provider requests, and CLI analysis and launches. Models without a supported effort
at or below the cap are skipped.
For category-specific caps, set `TOKENWISE_MAX_EFFORT_BY_CATEGORY` to a JSON object, such as
`{"architecture":"medium","grammar":"minimal"}`. If both settings apply, the stricter cap wins.
To choose where SQLite stores usage, set `TOKENWISE_USAGE_DB` to a writable file path. It defaults
to `tokenwise-usage.db` in the server's working directory.

```bash
curl -s -X POST localhost:8000/v1/complete \
  -H 'content-type: application/json' \
  -d '{"task": "Correct the grammar in this paragraph", "user": "priya"}'
```

A cache miss sends the task to the configured provider for its selected model and can incur charges.
The response contains `text`, `model_id`, `attempts`, `validated`, and `cache_hit`. When a task asks
for JSON output, the API checks JSON syntax and escalates invalid output to the next available tier.
Other outputs pass the default validator; this is not a general quality judge. The cache matches
exact task text for the same user in one server process and clears on restart. Set `"cache": true`
on a completion request to opt in; it is off by default. SQLite records usage under
the supplied user label, including cache hits at zero cost.
For a task category, five or more feedback responses per model enable a smoothed helpful-without-retry
rate in `/v1/analyze`, gateway model ranking, and CLI recommendations. They weigh estimated cost by
this observed rate. The CLI reads feedback only when its `TOKENWISE_USAGE_DB` file already exists.
Feedback is self-reported and is not a controlled quality benchmark.

## CLI

```bash
uv run tokenwise analyze "Rename variable usr to user"   # print recommendation JSON
uv run tokenwise run claude "Rename variable usr to user" # launch Claude Code with the recommended model
uv run tokenwise analyze --tool codex "Rename variable usr to user"
uv run tokenwise run codex "Rename variable usr to user" # launch Codex CLI with model and effort
```

`run` prints the plan to stderr first, for example
`tokenwise → model: haiku | effort: minimal | estimated cost: $0.0015`. Claude Code is launched with
`--model` and `--effort`; since Claude Code's CLI starts at `low`, TokenWise `minimal` maps to
`--effort low`. Codex launches `codex exec` with the selected model and `model_reasoning_effort`.
Codex model selection is available for the verified `gpt-6-luna` and `gpt-6.2-sol` IDs. Advanced
tasks need a Codex model at the advanced tier, which is not configured yet.

Claude prices in `src/tokenwise/catalog.yaml` remain placeholders. The Codex entries use published
OpenAI API list rates for estimated costs, which may differ from Codex CLI quota or subscription
billing. Replace catalog prices with your contracted rates. See OpenAI's [GPT-6 Luna pricing](https://developers.openai.com/api/docs/models/gpt-6-luna), [GPT-6.2 Sol pricing](https://developers.openai.com/api/docs/models/gpt-6.2-sol), and [Codex CLI configuration reference](https://developers.openai.com/codex/config-reference/).

## Prompt optimization

Preview a conservative rewrite without calling a model:

```bash
uv run tokenwise optimize-prompt "Please update the README. Please update the README."
```

The JSON output includes the original and proposed prompts, a unified diff, extracted requirements
from both versions, whether the proposal passed the preservation check, and estimated token savings.
The heuristic removes a leading “Please” and exact duplicates while preserving multiline and bullet
formatting. Fenced code blocks stay unchanged and are checked verbatim. Requirements are compared as
normalized sentences or lines, so paraphrases fail closed; this check is not a semantic proof. Token
counts use the project’s chars-per-token estimate.

The same preview is available at `POST /v1/optimize` with `{"prompt": "..."}`. Blank prompts
return `422`; the endpoint makes no model or provider call.

## Context suggestions

`POST /v1/context` ranks supplied files against a task and suggests whole files that fit a token
budget. Send each file's path and content; the default budget is 4,000 tokens.

```bash
curl -s -X POST localhost:8000/v1/context \
  -H 'content-type: application/json' \
  -d '{"task":"Fix grammar validation in the API","files":[{"path":"src/tokenwise/api.py","content":"..."},{"path":"README.md","content":"..."}],"token_budget":4000}'
```

The offline heuristic ranks exact task-term overlap in file paths and contents, then includes
transitive Python import dependencies found among the supplied files. It selects whole files without exceeding
the budget and omits files with no keyword match or import link. Token counts use the project's
chars-per-token estimate. It does not use embeddings, and the caller supplies the file contents.

## Chat history and paste review

`POST /v1/history/review` estimates a supplied chat history or paste at roughly four characters per
token, identifies JSON and log-like content, and flags text over an 8,000-token budget. You can
override `token_budget`. The endpoint returns trim guidance only; it does not summarize or retain the
submitted text.

```bash
curl -s -X POST localhost:8000/v1/history/review \
  -H 'content-type: application/json' \
  -d '{"history":"ERROR request failed\n...","token_budget":8000}'
```

## Grammar evaluation

Compare two saved runs on 50 grammar cases with `uv run tokenwise score-grammar lightweight.json standard.json`. See the [answer collection and scoring guide](docs/grammar-evaluation.md).

## Offline routing benchmark

Run `uv run tokenwise benchmark` to reproduce this report. The 200 synthetic prompts cover
eight task templates with 25 variations each. They are separate from the 92 training examples.
Tier matches compare the recommended tier with the category label. Both cost estimates use the
same predicted token counts and catalog rates. The routed estimate can use Codex API list rates;
Codex CLI subscription or quota billing may differ. The advanced baseline is Claude Opus because
no advanced Codex model is configured.

| Tasks | Tier matches | Routed estimate | Advanced estimate | Estimated savings |
|---:|---:|---:|---:|---:|
| 200 | 151/200 | $86.220658 | $112.493325 | $26.272667 |

A separate 18-call Claude Code evaluation scored **191/200** exact answers for routed models and **200/200** for always advanced. See the [batched evaluation method and limitations](docs/quality.md).

The estimated reduction is 20.38%. To score answers against the fixture keys, configure
`ANTHROPIC_API_KEY` and explicitly run `uv run tokenwise benchmark --live` (400 paid
requests for the full set). Use `--dataset path.csv` for a smaller set with columns
`text,category,answer`. Exact answers are compared after stripping surrounding whitespace.

## Rails dashboard

Start the Python API and the dashboard with the same absolute `TOKENWISE_USAGE_DB` file path.
The dashboard opens that file read-only. With Ruby 3.2.2 and Bundler installed, run:

```bash
cd dashboard
bundle install
bundle exec rackup -s puma -o 127.0.0.1 -p 3000
```

Open http://127.0.0.1:3000 and select **Refresh report** after a completion. To group users and
set monthly USD budgets, export these variables before starting Rails:

```bash
export TOKENWISE_TEAMS='{"priya":"Platform"}'
export TOKENWISE_BUDGETS='{"teams":{"Platform":50},"users":{"priya":20}}'
```

The page shows lifetime spend, estimated savings, simple tasks routed to an advanced model, and
on-screen budget alerts at 50%, 80%, and 100% of monthly spend. Spend is grouped by user, team,
model, category, and provider. Use **Download CSV** to export user, model, category, and provider
totals, or **Download monthly CSV** for current-month totals from dated usage. Budget alerts are
advisory.
The dashboard also flags a spend spike when recent 7-day average spend is at least twice the prior
23-day daily average; this is an advisory threshold, not an automated alert delivery.
CSV text fields that could be interpreted as spreadsheet formulas are prefixed with an apostrophe.
The dashboard also summarizes submitted helpfulness and retry feedback by model and task category.
It includes daily spend for the last 30 days and weekly spend for the last 12 weeks when usage rows
have UTC timestamps. Weekly buckets start on Monday in UTC.
Monthly totals use UTC timestamps recorded since this dashboard version. Run locally on loopback;
the dashboard and reporting endpoints have no authentication layer.

## User feedback

Clients can record whether a routed answer helped and whether the user had to retry. The endpoint
stores only the user label, model, task category, and two outcome flags; it does not store the task
or answer text. API analysis, gateway routing, and CLI recommendations use feedback-informed ranking
after a model and category have enough responses. The CLI reads the database configured by
`TOKENWISE_USAGE_DB` and does not create it for analysis requests.

```bash
curl -s -X POST localhost:8000/v1/feedback \
  -H 'content-type: application/json' \
  -d '{"user":"priya","model_id":"claude-haiku","category":"grammar","helpful":true,"retried":false}'
```

## Development

Strict TDD: one failing test, minimal code to pass, refactor. Work lands as stacked PRs.

```bash
uv run pytest
uv run ruff format --check . && uv run ruff check .
```
