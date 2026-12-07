# Lightweight versus standard grammar evaluation

This follow-up to the [routing benchmark](quality.md) evaluates minimal edits to 50 different sentences. The [answer key](../src/tokenwise/data/grammar_eval.yaml) contains ten cases each for agreement, verb forms, punctuation, meaning-sensitive edits, and leaving a correct sentence unchanged. The set is intended for evaluation only.

## Frozen key

The pre-collection review covered all 50 cases. Two agreement prompts were reworded: one admitted a past-tense reading of “fit,” and the other depended on the disputed number of “neither of.” Six acceptable editorial variants were added for introductory commas, expanded contractions, and dash spacing. A test covers the quoted question with an introductory comma. Retain this key for the first paired run and report any later editorial judgments separately.

- Key commit: `4a33e71`
- SHA-256 of `src/tokenwise/data/grammar_eval.yaml`: `5e5b05992a6dd6857ef9a8025f19f7d92d0e676a8fb6e9cfd9a83437e8862fe3`


## Results from the interrupted run

On December 4, 2026, 20 responses were saved from 21 started requests. Haiku and Sonnet
completed the same ten subject–verb agreement cases, the first category in file order.
Every saved answer matched the frozen key. The remaining 40 sentences have no paired
responses. The full 50-case routing decision is pending.

| Model | Exact answers | Input tokens incl. cache writes | Output tokens | Estimated cost |
|---|---:|---:|---:|---:|
| Haiku 5.5 | 10/10 | 6,780 | 306 | $0.00831 |
| Sonnet 5.5 | 10/10 | 6,570 | 160 | $0.02211 |

Haiku saved an estimated **$0.01380 (62.4%)** on the ten paired cases. The scorer applies
the placeholder catalog input rate to all input tokens, including 6,760 cache-write tokens
for Haiku and 6,550 for Sonnet. This estimates the cost of the saved CLI calls. Subscription
charges and the interrupted request are outside this comparison.

**Routing decision.** Keep the current general grammar policy. Replaying the ten exact prompts
offline at commit `419ec2a` gave ten Haiku recommendations from the hybrid classifier used by
`/v1/analyze`. The rules-based completion gateway classified all ten as general and selected
Sonnet. The gateway is the place to evaluate a narrower change for explicit copyediting requests.
These were all agreement corrections; the run supplies no evidence about other edits or
when to leave a sentence unchanged.

The saved [Haiku responses](grammar-agreement/haiku.json) and
[Sonnet responses](grammar-agreement/sonnet.json) contain the verbatim answers, model IDs,
settings and token counts. To reproduce the agreement-only scores offline from the repo root:

```bash
uv run python - <<'PYTHON'
from pathlib import Path
import yaml
from tokenwise.catalog import Tier, default_catalog
from tokenwise.grammar_eval import KEY, score

cases = [c for c in yaml.safe_load(KEY.read_text()) if c["category"] == "agreement"]
for name, tier in [("haiku", Tier.LIGHTWEIGHT), ("sonnet", Tier.STANDARD)]:
    path = Path("docs/grammar-agreement") / f"{name}.json"
    print(score(path, tier, default_catalog(), cases).model_dump_json(indent=2))
PYTHON
```

## Collect paired answers

Use the same model settings where supported. Record the TokenWise commit, API model version, settings and date alongside each run so the comparison can be repeated. Send each sentence as a separate request, with this instruction followed by the sentence:

> Copyedit the sentence for formal written English. Make the smallest correction needed. Preserve meaning, names, numbers, and qualifiers. If the sentence is already correct, return it unchanged. Return just the complete sentence.

Keep the case ID, category and answer key out of the prompt. Save the answer verbatim and the provider-reported input and output tokens for that case. Include refusals and empty answers as returned. A transport error leaves the comparison incomplete until the missing response is obtained.

## Score offline

Save one JSON file per model. This excerpt shows the shape of one saved response. A complete file needs all 50 distinct IDs, in any order.

```json
{
  "model_id": "claude-haiku",
  "responses": [
    {"id": "agreement-01", "answer": "Each of the spare keys has a brass tag.", "input_tokens": 48, "output_tokens": 11}
  ]
}
```

Use the lightweight and standard catalog IDs (currently `claude-haiku` and `claude-sonnet`) in their respective files. Token counts in the example are illustrative. Run:

```bash
uv run tokenwise score-grammar lightweight.json standard.json
```

The JSON report includes correct counts by category, IDs to review, token totals, and estimated USD at catalog rates. Each case earns one point for matching any predeclared answer after normalizing whitespace and curly quotes. The comparison preserves case, punctuation, negation and numbers. A grammatical rewrite that the key omits can still score zero. Review missed IDs side by side and annotate acceptable variants and changes of meaning separately from the frozen score.

`relative_score` is lightweight correct divided by standard correct. `meets_target` requires a relative score of at least 0.95 and strictly lower estimated cost. If standard scores zero, the relative score is null and the target is unmet. Review both absolute scores and meaning-sensitive misses before making a routing decision. With 50 cases, one answer moves absolute accuracy by two percentage points. Catalog prices are placeholders; reported USD is an estimate.

## Codex comparison

The same frozen 50 cases were run through the local Codex CLI on December 5, 2026. Each
model received each sentence once, alternating which model went first. CLI calls ran in
fresh temporary directories with read-only sandboxing, shell and app tools disabled, web
search disabled, and low reasoning effort. The CLI was Codex 0.173.0. Both models completed
all 50 requests.

| Codex model | Exact answers | Input tokens | Cached input tokens | Output tokens |
|---|---:|---:|---:|---:|
| gpt-6-luna | 46/50 (92%) | 488,203 | 390,400 | 665 |
| gpt-6.2-sol | 47/50 (94%) | 590,205 | 495,232 | 663 |

The relative score is 46/47, or 97.9%, above the 95% threshold. TokenWise's target also
requires lower cost. The catalog has Claude prices, not verified Codex prices, so this
comparison cannot establish the cost condition or support changing the router. Token counts
include local Codex prompt overhead and cached input. No USD estimate is reported.

The Codex response archive in grammar-codex/ records each answer and CLI-reported token
counts. The Claude agreement-only archive in grammar-agreement/ is a separate, partial run.
Do not combine the two providers' scores as if they formed one paired run.
