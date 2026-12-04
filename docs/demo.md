# TokenWise walkthrough

[Watch the 40-second demo](media/tokenwise-demo.mp4). The recording uses synthetic account data and runs without provider credentials.

## 1. Recommend a model

From the repository root:

```bash
uv sync --locked
uv run tokenwise analyze "Correct the grammar in this paragraph"
uv run tokenwise benchmark
```

Look for the recommended model and effort. In the benchmark, compare the estimated cost columns, then compare the answer scores in the [quality report](quality.md).

## 2. Create an isolated demo log

Use a temporary directory so this walkthrough never adds sample spend to a real usage log. Keep the same shell for the remaining steps.

```bash
export TOKENWISE_USAGE_DB="$(mktemp -d)/demo.db"
export TOKENWISE_TEAMS='{"priya":"Platform","rohan":"Design"}'
export TOKENWISE_BUDGETS='{"teams":{"Platform":2},"users":{"priya":2}}'
uv run python - <<'PY'
import os
from pathlib import Path
from contextlib import closing
from tokenwise.usage import UsageEntry, UsageLog

with closing(UsageLog(Path(os.environ["TOKENWISE_USAGE_DB"]))) as log:
    for user, model, category, cost, baseline in [
        ("priya", "claude-sonnet", "crud_api", 1.65, 4.25),
        ("rohan", "claude-haiku", "grammar", 0.08, 1.20),
        ("rohan", "claude-haiku", "grammar", 0, 1.20),
    ]:
        log.record(UsageEntry(user=user, model_id=model, category=category,
            input_tokens=1000 if cost else 0, output_tokens=500 if cost else 0,
            cost_usd=cost, cache_hit=cost == 0, escalations=0), baseline_usd=baseline)
PY
```

These illustrative ledger entries place Platform above 80% of its monthly budget. New logs start empty.

## 3. Open the dashboard

```bash
cd dashboard
bundle install
bundle exec rackup -s puma -o 127.0.0.1 -p 3000
```

Visit http://127.0.0.1:3000. The sample produces $1.7300 in spend and $4.9200 in estimated savings. Select **Refresh report** to reload the tables. Press Ctrl-C to stop the server.

## 4. Inspect the same data through the API

In the same shell:

```bash
cd ..
uv run uvicorn tokenwise.api:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/v1/usage/by-user, http://127.0.0.1:8000/v1/usage/by-model, or http://127.0.0.1:8000/v1/usage/savings. The completion endpoint can write real provider usage when an Anthropic API key is configured.
