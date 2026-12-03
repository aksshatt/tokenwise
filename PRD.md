# PRD: TokenWise — Universal AI Optimization Layer

| | |
|---|---|
| **Version** | 1.0 (Draft) |
| **Date** | 2026-12-03 |
| **Author** | Akshat Pegwar |
| **Status** | Draft for review |
| **Type** | Portfolio / showcase product (enterprise-ready design) |

---

## 1. Summary

TokenWise is a platform-independent optimization layer that sits between employees and the AI tools they already use (Claude Code, OpenAI Codex, Cursor, GitHub Copilot, Gemini, ChatGPT, raw APIs). Before a task runs, TokenWise analyses it and recommends the best platform, the cheapest model that can do it well, the right reasoning effort, a leaner prompt and the minimum context — with a token and cost estimate. Where the platform allows, it applies those settings automatically and escalates to a stronger model only when quality checks fail.

An organization-level dashboard shows per-employee and per-team spend, flags wasteful patterns, enforces model policies and budgets, and reports real savings.

**Core principle:** best output quality at the minimum necessary compute, tokens and cost — not minimum tokens at any price.

---

## 2. Problem

Organizations now buy AI seats and API credits for many employees. Spend grows fast and is poorly controlled because:

1. **Wrong model selection** — top-tier models used for grammar fixes and renames.
2. **Excess reasoning effort** — high/max thinking on trivial tasks; reasoning tokens are billed but invisible.
3. **Bloated prompts and context** — whole repositories, long chat histories, repeated instructions.
4. **Repeated requests** — the same question asked many times across a team.
5. **No awareness** — employees don't know model capabilities, token costs or what a task "should" cost.
6. **No visibility for admins** — spend is split across vendors, dashboards are per-vendor, nothing links cost to task type or outcome.

**Result:** 30–60% of AI spend is plausibly avoidable (hypothesis, to be validated by the MVP benchmark).

---

## 3. Goals and non-goals

### Goals
- G1. Recommend platform, model, reasoning effort for any task in < 2 s.
- G2. Cut tokens/cost per task by ≥ 40% on a benchmark set, with quality ≥ 95% of the "always top model" baseline.
- G3. Work inside existing workflows (IDE, CLI, browser, API) with minimal change.
- G4. Give admins unified, cross-vendor visibility, policies, budgets and alerts.
- G5. Measure and prove savings (estimated vs actual, quality retained).

### Non-goals (v1)
- Building our own LLM or hosting models.
- Replacing vendors' own chat UIs.
- Reading or storing employee prompt content by default (privacy-first; content logging is opt-in).
- Billing/reselling AI usage.
- Guaranteed automatic control of closed web UIs (see Feasibility).

---

## 4. Users and personas

| Persona | Need | Primary surface |
|---|---|---|
| **Developer** (Priya) | Fast answers, doesn't want to think about models | IDE extension, CLI wrapper |
| **Non-technical employee** (Rohan, marketing) | Writes emails/docs in ChatGPT/Gemini | Browser extension |
| **Engineering manager** | Team spend vs output, coaching | Dashboard (team view) |
| **AI/IT admin** | Policies, budgets, vendor consolidation | Dashboard (admin) |
| **Finance / CFO** | Monthly cost, forecast, savings proof | Reports, exports |
| **Platform engineer** | Apps calling LLM APIs | API gateway |

### Key use cases
1. Developer types a task → gets "Use Sonnet-class, low effort, ~3k tokens, ₹2" → one click applies it in the CLI.
2. Employee pastes a 2,000-word prompt in ChatGPT → extension suggests a 600-word version and a lighter model.
3. App sends API traffic through the gateway → simple calls auto-routed to cheap models, cache hits served free.
4. Admin sees one user burning 40% of the team budget on max-effort renames → alert + coaching tip.
5. Finance exports monthly report: spend by vendor/team, savings vs baseline.

---

## 5. Feasibility by platform (the honest constraint)

The idea is feasible, but the **level of control differs per surface**. TokenWise uses three levels:

- **L1 Advise** — recommend; user applies manually.
- **L2 Apply** — set model/effort/prompt automatically before execution.
- **L3 Route** — intercept the request and route/escalate/cache transparently.

| Platform / surface | Integration path | Control level | Usage data source |
|---|---|---|---|
| **Direct APIs** (Anthropic, OpenAI, Google) | API gateway / proxy (change base URL) | **L3** | Gateway logs (exact) + vendor usage/cost admin APIs |
| **Claude Code** (CLI/IDE) | CLI wrapper, `UserPromptSubmit` hook, settings (`model`, effort), project `CLAUDE.md`; can point at gateway via base URL | **L2–L3** | OpenTelemetry export, gateway logs |
| **OpenAI Codex CLI** | CLI wrapper, `config.toml` (`model`, `model_reasoning_effort`), profiles; custom provider base URL | **L2–L3** | OTel / gateway logs |
| **Cursor** | VS Code-compatible extension (advise), rules files; model picker is manual | **L1–L2** | Team/admin usage exports (where plan provides) |
| **GitHub Copilot** | IDE extension (advise), org model policies in GitHub settings | **L1** (+ admin policy) | Copilot metrics/usage APIs for orgs |
| **ChatGPT / Gemini / Claude.ai web** | Browser extension: analyse text box, rewrite prompt, suggest model; try selecting model in UI (DOM, fragile) | **L1** (best-effort L2) | Vendor enterprise admin consoles/exports; extension-side estimates |

**Key takeaway:** full automatic routing (L3) is only reliable at the API/gateway and for CLIs that accept a custom endpoint. Web and closed IDE tools get advice plus admin-side policy. The product must be honest in UI about which level applies.

---

## 6. Functional requirements — Employee side (Optimizer)

### 6.1 Task intake
- FR-1 Accept task text from any surface (extension, CLI, IDE, web app, gateway).
- FR-2 Optional attachments: file list, repo path, chat history length.
- FR-3 Detect user's available platforms/models from org policy.

### 6.2 Task complexity analysis
- FR-4 Classify task into category (grammar, rename, docs, CRUD, UI bug, complex debug, repo analysis, architecture, data analysis, creative, other).
- FR-5 Score complexity 1–5 and required capability tier: **Lightweight / Standard / Advanced coding / Advanced reasoning**.
- FR-6 Show confidence; low confidence → ask one clarifying question or default one tier higher.

### 6.3 Platform and model recommendation
- FR-7 Recommend best platform (e.g. IDE-native agent for multi-file code edits, chat for writing).
- FR-8 Recommend the cheapest model meeting the tier, from an org-maintained **model catalog** (capability tags, price per 1M input/output/reasoning tokens, context window, supported effort levels).
- FR-9 Show top 3 alternatives with cost and quality trade-off.

### 6.4 Reasoning effort
- FR-10 Map task to effort: minimal / low / medium / high / max.
- FR-11 Translate to platform-specific settings (e.g. thinking budget, `reasoning_effort`, effort flag). Hide unsupported levels.

### 6.5 Prompt optimization
- FR-12 Rewrite prompt: remove filler, duplicate instructions, vague phrasing; keep every requirement.
- FR-13 Show diff (original vs optimized) + token savings; user can accept/edit/reject.
- FR-14 Requirement-preservation check: list extracted requirements from both versions; block rewrite if any are lost.

### 6.6 Context optimization
- FR-15 For code tasks, rank files by relevance (embeddings + import graph + keyword match) and suggest a minimal file set.
- FR-16 Suggest trimming/summarizing long chat history; flag oversized pastes (logs, JSON).
- FR-17 Suggest reusable project instruction files instead of repeating instructions per prompt.

### 6.7 Estimation
- FR-18 Predict input, output and reasoning tokens (range: p50 / p90).
- FR-19 Estimated cost per candidate model and provider; show savings vs org default.

### 6.8 Execution, routing and escalation
- FR-20 One-click "Apply" where L2 supported (writes CLI flags/config, opens tool with settings).
- FR-21 Gateway auto-routing (L3) per policy.
- FR-22 **Smart escalation**: run on cheap model → quality validation → escalate one tier only on failure; cap at policy max.
- FR-23 Exact + semantic cache for repeated requests (gateway only; opt-in per route).

### 6.9 Quality validation
- FR-24 Validators per task type: code compiles/tests pass, JSON schema valid, length/format checks, LLM-as-judge rubric (sampled).
- FR-25 User feedback (thumbs up/down, "had to retry") feeds the router.

### 6.10 Learning
- FR-26 Store task category, chosen model, effort, tokens, cost, outcome (no prompt text unless opted in).
- FR-27 Retrain router periodically; per-org tuning.

---

## 7. Functional requirements — Admin dashboard

| ID | Requirement |
|---|---|
| AD-1 | Spend and tokens by employee, team, org, vendor, model, task category; daily/weekly/monthly |
| AD-2 | Inefficiency detection: top-tier model on low-complexity tasks, high effort on trivial tasks, oversized context, repeat prompts, retry storms |
| AD-3 | Policy engine: allowed models per role/team, max effort per task category, default routing rules |
| AD-4 | Budgets: per user/team monthly token or ₹/$ caps; soft (warn) and hard (block/downgrade at gateway) |
| AD-5 | Alerts: budget thresholds (50/80/100%), spikes vs baseline, policy violations — email/Slack |
| AD-6 | Savings tracking: estimated (recommendations accepted) vs actual (measured), quality retained % |
| AD-7 | Model performance vs complexity matrix: success rate, escalation rate, cost per successful task |
| AD-8 | Reports: employee / team / org; CSV/PDF export; scheduled monthly email |
| AD-9 | Model catalog management: prices, capabilities, enable/disable |
| AD-10 | Roles: Super admin, Admin, Manager (own team), Employee (own data), Finance (read-only cost) |
| AD-11 | Audit log of policy changes |
| AD-12 | Privacy controls: content logging off by default, redaction, retention period |

---

## 8. System architecture

```
                 ┌──────────────── Integration surfaces ────────────────┐
  Browser ext    IDE ext (VS Code/   CLI wrapper (claude,   Apps / SDKs
  (ChatGPT,      Cursor/JetBrains)   codex) + hooks          (API calls)
  Gemini, web)        │                    │                     │
       │              │                    │                     ▼
       └──────────────┴─────────┬──────────┘           ┌──────────────────┐
                                ▼                      │   API Gateway    │
                     ┌────────────────────┐            │ routing, cache,  │
                     │  Optimizer API     │◄──────────►│ escalation, logs │
                     │ (FastAPI, Python)  │            └────────┬─────────┘
                     └─────────┬──────────┘                     │
        ┌────────────┬─────────┼───────────┬──────────────┐     ▼
        ▼            ▼         ▼           ▼              ▼   LLM providers
   Classifier   Prompt      Context     Estimator     Validator (Anthropic,
   (ML model +  optimizer   ranker      (tokens,      (tests,   OpenAI,
   LLM fallback) (small LLM) (embeddings) cost)       judge)    Google…)
        └────────────┴─────────┬───────────┴──────────────┘
                               ▼
                 ┌───────────────────────────┐      ┌──────────────────────┐
                 │ Postgres (+pgvector)      │◄────►│ Usage collectors     │
                 │ Redis (cache, rate limit) │      │ vendor admin APIs,   │
                 └─────────────┬─────────────┘      │ OTel, Copilot metrics│
                               ▼                    └──────────────────────┘
                 ┌───────────────────────────┐
                 │ Admin Dashboard (Rails 8, │
                 │ Hotwire, charts)          │
                 └───────────────────────────┘
```

### Components
| Component | Tech | Responsibility |
|---|---|---|
| Optimizer API | Python, FastAPI, async | Analyse task → recommendation JSON |
| Classifier | scikit-learn / embeddings + logistic regression; LLM fallback for low confidence | Category, complexity, tier, effort |
| Prompt optimizer | Small, cheap LLM + rule-based compression + requirement check | Leaner prompt |
| Context ranker | Embeddings (pgvector), tree-sitter import graph | Minimal file set |
| Estimator | Tokenizers + regression on history | Token/cost ranges |
| Gateway | FastAPI/httpx proxy, SSE streaming, Redis | Route, cache, escalate, log |
| Validator | Test runner hooks, JSON schema, LLM judge | Pass/fail for escalation |
| Usage collectors | Scheduled jobs | Pull vendor usage/cost data |
| Dashboard | Rails 8, Hotwire, Postgres, Sidekiq/Solid Queue | Analytics, policies, budgets, reports |
| Extensions | TypeScript (Chrome MV3, VS Code API) | Capture task, show advice, apply |
| CLI wrapper | Python (`tokenwise run claude "..."`) | Pre-analyse, set flags, forward |

### Core flow
1. Employee enters task → 2. complexity analysis → 3. platform + model selection → 4. effort selection → 5. prompt + context optimization → 6. token/cost estimate → 7. execution (apply/route) → 8. quality validation → 9. escalate only if needed → 10. log to org analytics.

### Recommendation API (example)
```json
POST /v1/analyze
{ "task": "Rename variable usr to user in app/models/order.rb",
  "surface": "claude_code", "files": ["app/models/order.rb"] }

200 OK
{ "category": "rename", "complexity": 1, "tier": "lightweight",
  "platform": "claude_code",
  "model": "haiku-class", "effort": "minimal",
  "optimized_prompt": "Rename `usr` to `user` in app/models/order.rb. No other changes.",
  "context": ["app/models/order.rb"],
  "estimate": { "input_tokens": [900, 1400], "output_tokens": [150, 400],
                "reasoning_tokens": [0, 0], "cost_inr": [0.05, 0.1] },
  "alternatives": [{ "model": "sonnet-class", "cost_inr": [0.4, 0.8] }],
  "control_level": "L2", "confidence": 0.93 }
```

### Data model (core tables)
- `organizations`, `teams`, `users` (role)
- `model_catalog` (provider, model, tier, prices, context_window, effort_levels, enabled)
- `policies` (scope, rules JSON), `budgets` (scope, period, limit, type soft/hard)
- `tasks` (user, surface, category, complexity, tier, recommended_model, applied_model, effort, accepted bool, prompt_hash, created_at)
- `executions` (task, model, input/output/reasoning tokens, cost, latency, cache_hit, escalated_from, validation_result)
- `usage_imports` (vendor, user mapping, tokens, cost, period)
- `alerts`, `audit_logs`, `feedback`

---

## 9. Task complexity and routing logic

### Default mapping (seed rules, refined by ML)
| Employee task | Capability tier | Reasoning effort | Example model class |
|---|---|---|---|
| Correct grammar | Lightweight | Minimal | Haiku / mini / Flash-Lite |
| Rename variables | Lightweight | Minimal | Haiku / mini |
| Generate documentation | Standard | Low | Sonnet / standard GPT / Flash |
| Generate a CRUD API | Standard coding | Low | Sonnet-class |
| Fix a simple UI bug | Standard coding | Low | Sonnet-class |
| Debug complex backend logic | Advanced coding | Medium–High | Opus / top GPT / Pro |
| Analyse an entire repository | Advanced coding | High | Large-context advanced model |
| Design distributed system architecture | Advanced reasoning | High | Opus / top reasoning model |

> Model names are illustrative classes; the live catalog is admin-managed so the product survives model releases.

### Routing algorithm (v1)
1. Rules engine (keywords, file count, diff size, paste size) gives a prior.
2. ML classifier (embeddings → logistic regression) predicts tier + effort with confidence.
3. Confidence < 0.7 → LLM classifier fallback (cheap model).
4. Filter catalog by policy + tier + context window ≥ estimated input.
5. Pick lowest expected cost: `price × p50 tokens`; tie-break on historical success rate.
6. Escalation ladder: tier N → N+1 on validation fail; max 2 escalations; log every step.

---

## 10. Non-functional requirements

| Area | Requirement |
|---|---|
| Latency | Analyse < 2 s p95; gateway overhead < 30 ms p95 (excluding cache miss to provider) |
| Availability | Gateway 99.9%; **fail-open** (if TokenWise is down, requests pass straight to provider) |
| Security | SSO (SAML/OIDC), RBAC, provider keys encrypted (KMS), TLS everywhere, secrets never in logs |
| Privacy | Prompt content not stored by default; hashes + metadata only; PII redaction; configurable retention; self-host option |
| Compliance | Audit logs; data residency option; DPA-ready design |
| Scalability | 10k employees, 1M requests/day per org (gateway horizontally scaled) |
| Accuracy | Recommendation accepted ≥ 70%; escalation rate ≤ 15% |
| Extensibility | New provider/model via catalog + adapter, no code change in router |

---

## 11. Success metrics

| Metric | Target (MVP benchmark) |
|---|---|
| Cost reduction vs "always top model" | ≥ 40% |
| Quality retained (judge + tests) | ≥ 95% of baseline |
| Router tier accuracy (vs labelled set) | ≥ 85% |
| Prompt token reduction (accepted rewrites) | ≥ 25% with 0 lost requirements |
| Recommendation acceptance | ≥ 70% |
| Escalation rate | ≤ 15% |
| Cache hit rate (gateway, repeat-heavy workloads) | ≥ 20% |
| Analyse latency p95 | < 2 s |

---

## 12. Roadmap

### Phase 0 — MVP (3 weeks, Dec 3 – Dec 25, 2026) — portfolio scope
| Week | Deliverables |
|---|---|
| **1** | Optimizer API (FastAPI): rules + LLM classifier, model catalog (YAML), effort mapping, token/cost estimator, prompt optimizer with requirement check. pytest + ruff. |
| **2** | CLI wrapper for Claude Code + Codex (apply model/effort), API gateway with routing, exact cache, smart escalation, usage logging to Postgres. Train ML classifier on labelled set (~300 tasks). |
| **3** | Rails admin dashboard (spend by user/team/model, inefficiency flags, budgets + alerts, savings report). Benchmark: 200 tasks, cost vs quality vs baseline. Docker Compose, README, demo video, GitHub release. |

### Phase 1 — Beta (next 2 months)
- Browser extension (ChatGPT, Gemini, Claude.ai) — advise + prompt rewrite
- VS Code / Cursor extension — advise + context ranking
- Semantic cache, vendor usage importers, Slack alerts, SSO

### Phase 2 — Enterprise
- Copilot metrics + org policy sync, JetBrains plugin
- Self-hosted deployment, data residency, SOC 2 readiness
- Per-org router fine-tuning, forecasting

---

## 13. Risks and mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Closed web/IDE tools block automatic control | Lower savings on those surfaces | Be honest (L1 badge); win via advice + admin policy + vendor org settings |
| Under-powered model hurts quality | Lost trust | Escalation ladder, validators, default up a tier at low confidence |
| Prompt rewrite drops a requirement | Wrong output | Requirement-diff check, user approves rewrite |
| Analysis call itself costs tokens | Erodes savings | Local ML classifier first, cheap model fallback, cache analysis |
| Privacy concerns (seeing prompts) | Adoption blocker | Metadata-only default, on-device analysis option, self-host |
| Vendor ToS / UI changes break extension | Feature breaks | Keep DOM automation optional; rely on official settings/APIs |
| Model catalog goes stale fast | Bad recommendations | Admin-managed catalog, price import jobs, alerts on unknown models |
| Employees bypass tool | Low coverage | Gateway as default endpoint, policy enforcement, show personal savings |

### Competition (existing partial solutions)
- **LLM gateways / observability** (LiteLLM, Portkey, Helicone, OpenRouter): API-only routing, caching, cost logs.
- **Model routers** (NotDiamond, Martian): API-only model selection.
- **Vendor admin consoles** (OpenAI, Anthropic, Copilot, Cursor): single-vendor usage only.

**TokenWise differentiation:** pre-execution advice across **all surfaces** (CLI, IDE, browser, API), reasoning-effort recommendation, prompt + context optimization with requirement preservation, **cross-vendor** org dashboard, and **quality-verified** savings.

---

## 14. Open questions
1. Which surfaces matter most for the first real org: CLI/IDE (devs) or web chat (everyone)?
2. Analysis on-device vs server — accept the latency/accuracy trade-off?
3. Hard budget enforcement: block, or auto-downgrade model?
4. How to map vendor-side usage to employees when vendors expose only seat-level data?
5. Pricing model if commercialized: per seat vs % of savings?

---

## 15. Glossary
- **Tier** — capability class needed (Lightweight, Standard, Advanced coding, Advanced reasoning).
- **Reasoning effort** — how much "thinking" the model spends; billed as reasoning tokens on many platforms.
- **Control level** — L1 Advise, L2 Apply, L3 Route.
- **Escalation** — re-running on a stronger model after a failed quality check.
- **Semantic cache** — reusing an answer for a sufficiently similar earlier request.
