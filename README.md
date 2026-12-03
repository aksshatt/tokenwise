# TokenWise

Universal AI optimization layer: before a task runs, TokenWise recommends the cheapest model that can do it well, the right reasoning effort, and a token and cost estimate.

See [PRD.md](PRD.md) for the full product requirements.

## Status

Week 1 MVP: rules-based classifier, model catalog, estimator and `POST /v1/analyze`.

## Quick start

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

Model prices in `src/tokenwise/catalog.yaml` are placeholders. Replace them with your contracted prices.

## Development

Strict TDD: one failing test, minimal code to pass, refactor. Work lands as stacked PRs.

```bash
uv run pytest
uv run ruff format --check . && uv run ruff check .
```
