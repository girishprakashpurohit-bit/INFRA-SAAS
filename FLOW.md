# Complete Request Flow — Infra SaaS

This document traces every step from a user typing a query in the browser to the final response, highlighting what is **mocked/simulated today** and what to swap for **production readiness**.

---

## Flow 1 — Analyze Workload & Get Recommendations

```
User types description in browser
        │
        ▼
[Dashboard — AnalyzeForm.jsx]
POST http://localhost:8001/api/analyze
{
  "description": "RAG pipeline for 10k daily users, sub-2s latency",
  "monthly_budget_usd": 500,
  "region": "us-east-1"
}
        │
        ▼
[Agent Service — routers/analyze.py]
  parse_requirements(description)
        │
        ├── OPENAI_API_KEY set? ──YES──▶ LangChain → GPT-4o-mini
        │                                returns structured JSON constraints
        │
        └── NO (fallback) ──────────▶ _rule_based_parse()  ◀── MOCK
                                       regex keyword matching
        │
        ▼
  constraints = {
    "daily_users": 10000,
    "latency_ms": 2000,
    "use_case": "rag_pipeline",
    "needs_gpu": false,
    "data_storage_gb": 100,
    "availability": "standard"
  }
        │
        ▼
[Agent Service — services/cost_model.py]
  score_stacks(constraints, budget=500, region="us-east-1")
        │
        ├── reads pricing-data/ec2_pricing.json  ◀── MOCK (static file)
        ├── filters stacks by latency + GPU constraints
        ├── calculates monthly_cost = price_hr × 730h × tasks × overhead
        └── sorts by score (penalises over-budget options)
        │
        ▼
  ranked options: [fargate-rag, serverless-api, kubernetes-rag]
        │
        ▼
[Dashboard — Recommendations.jsx]
  renders ranked cards with cost, pros/cons, "Generate IaC" button
```

---

## Flow 2 — Generate Infrastructure as Code

```
User clicks "Generate IaC" for chosen stack
        │
        ▼
[Dashboard]
POST http://localhost:8001/api/iac/generate
{
  "stack_name": "fargate-rag",
  "region": "us-east-1",
  "instance_type": "t3.medium"
}
        │
        ▼
[Agent Service — routers/iac.py]
        │
        ├── generate_terraform(stack_name, region, instance_type)
        │     └── Jinja2 renders agent/templates/terraform/generic.tf.j2
        │
        └── generate_dockerfile(stack_name)
              └── Jinja2 renders agent/templates/docker/generic.dockerfile.j2
        │
        ▼
  Response: { "terraform_hcl": "...", "dockerfile": "..." }
        │
        ▼
[Dashboard]
  displays copyable HCL + Dockerfile
  user runs: terraform init → terraform plan → terraform apply
```

---

## Flow 3 — Real-time Metrics (Monitoring Dashboard)

```
[Monitoring Service — services/simulator.py]   ◀── MOCK (entire service)
  Background task running every 1 second:
  • sinusoidal load curve simulates hour-of-day traffic
  • gaussian noise added to cpu, mem, gpu, latency, error_rate
  • 2% random spike injection for anomaly testing
  • inserts rows into SQLite metrics table
        │
        ▼
[Monitoring Service — routers/metrics.py]
GET /api/metrics/stream  (Server-Sent Events)
  • reads last 5-second average per metric from SQLite every 1s
  • streams: data: {"cpu_pct":42.1,"mem_pct":38.5,...}\n\n
        │
        ▼
[Dashboard — SystemHealth.jsx]
  EventSource("/api/metrics/stream")
  live-updates Recharts line graphs
```

---

## Flow 4 — Token & Cost Accounting

```
[Any LLM call in Agent Service]
        │
        ▼
POST http://localhost:8002/api/tokens/record   ◀── manually called (not auto-hooked yet)
{
  "model": "gpt-4o-mini",
  "prompt_tokens": 312,
  "completion_tokens": 87,
  "user_id": "anonymous"
}
        │
        ▼
[Monitoring Service — services/token_accounting.py]
  compute_cost(model, prompt_tokens, completion_tokens)
    └── reads pricing-data/llm_pricing.json   ◀── MOCK (static file)
  record_token_event() → INSERT INTO token_events (SQLite)
  BudgetTracker.record_cost(cost)
    └── exponential smoothing → burn rate → projected exhaustion time
        │
        ▼
GET /api/tokens/summary?hours=24
  • per-model cost breakdown
  • budget_used_pct
  • projected_exhaustion_hours
        │
        ▼
[Dashboard — TokenBudget.jsx]
  renders budget gauge + model cost table
```

---

## What Is Mocked Today vs Production Swap

| # | What | Location | Current Mock | Production Swap |
|---|---|---|---|---|
| 1 | **LLM requirement parser** | [agent/services/llm_chain.py](agent/services/llm_chain.py) | `_rule_based_parse()` — keyword regex when no API key | Set `OPENAI_API_KEY` in `.env`. Same code path activates real LangChain call. No code change needed. |
| 2 | **EC2/Azure pricing data** | [pricing-data/ec2_pricing.json](pricing-data/ec2_pricing.json), [azure_vm_pricing.json](pricing-data/azure_vm_pricing.json) | Static JSON files hand-curated at build time | Replace file contents by calling [AWS Pricing API](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/price-changes.html) or [Azure Retail Prices API](https://learn.microsoft.com/en-us/rest/api/cost-management/retail-prices/azure-retail-prices) on a schedule (e.g. daily cron). No service code changes needed. |
| 3 | **LLM token pricing** | [pricing-data/llm_pricing.json](pricing-data/llm_pricing.json) | Static JSON with hardcoded $/token rates | Fetch from [OpenAI pricing page](https://openai.com/api/pricing/) or [LiteLLM cost map](https://github.com/BerriAI/litellm/blob/main/model_prices_and_context_window.json) on deploy. |
| 4 | **Infra metrics source** | [monitoring/services/simulator.py](monitoring/services/simulator.py) | `start_simulator()` — pure Python sinusoidal math generating fake CPU/mem/latency | Replace with a real metrics exporter. Options: (a) [Prometheus node_exporter](https://github.com/prometheus/node_exporter) → scrape `/metrics` endpoint; (b) [AWS CloudWatch](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/WhatIsCloudWatch.html) → poll via boto3; (c) push from your app via `POST /api/metrics`. Remove `asyncio.create_task(start_simulator())` from [monitoring/main.py](monitoring/main.py). |
| 5 | **Token recording hook** | [agent/services/llm_chain.py](agent/services/llm_chain.py) | Token events are **not** automatically sent to monitoring; must be called manually | Use the `@track_tokens` decorator already in [monitoring/services/token_accounting.py](monitoring/services/token_accounting.py), or add an `httpx.post` call inside `parse_requirements()` after the LLM returns. |
| 6 | **Database** | [monitoring/db/database.py](monitoring/db/database.py) | SQLite file on local disk (`infra_saas.db`) | Swap `aiosqlite` for `asyncpg` + PostgreSQL. Update `DB_PATH` connection string. Schema DDL is plain SQL — portable with minor dialect changes. |
| 7 | **Auth / multi-tenancy** | All routers | No auth — all endpoints open | Add [FastAPI OAuth2 / JWT middleware](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/) at the router level. `user_id` field already exists in token events table. |
| 8 | **IaC templates** | [agent/templates/](agent/templates/) | Single `generic.tf.j2` / `generic.dockerfile.j2` used as fallback for all stacks | Add per-stack templates: `fargate-rag.tf.j2`, `kubernetes-rag.tf.j2`, etc. The generator already looks for `{stack_name}.tf.j2` first before falling back. |

---

## Data Store Layout

```
monitoring/db/infra_saas.db   (SQLite)
├── metrics          (ts, name, value, host)          ← infra metrics stream
└── token_events     (ts, request_id, model,           ← LLM usage & cost
                      prompt_tokens, completion_tokens,
                      cost_usd, user_id, anomaly_flag)
```

---

## Environment Variables That Control Mock vs Real

```env
# .env

# --- Mock OFF: activates real LLM parsing ---
OPENAI_API_KEY=sk-...

# --- Controls budget projection in anomaly.py ---
MONTHLY_BUDGET_USD=50.0

# --- Path to pricing JSON files (swap contents for real data) ---
PRICING_DATA_PATH=/pricing-data
```
