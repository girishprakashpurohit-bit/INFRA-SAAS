# Services Reference — Infra SaaS

Complete description of every service, component, API endpoint, data model, and internal module.

---

## Table of Contents

1. [Service 1 — Agent](#1-agent-service)
2. [Service 2 — Monitoring](#2-monitoring-service)
3. [Service 3 — Dashboard](#3-dashboard-frontend)
4. [Shared — Pricing Data](#4-shared-pricing-data)
5. [Infrastructure — Docker Compose](#5-docker-compose)
6. [Database Schema](#6-database-schema)

---

## 1. Agent Service

**Container port:** `8001` → host `8001`  
**Framework:** FastAPI + Uvicorn  
**Entry point:** [agent/main.py](agent/main.py)

The Agent is the AI brain of the platform. It accepts a plain-English workload description, uses an LLM (or rule-based fallback) to extract structured constraints, scores and ranks candidate cloud stacks against those constraints and a cost budget, then renders ready-to-use Terraform HCL and a Dockerfile for the chosen stack.

### Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Returns `{"status":"ok","service":"agent"}` |
| `POST` | `/api/analyze` | Parse requirements, score stacks, return ranked options |
| `POST` | `/api/iac/generate` | Render Terraform HCL + Dockerfile for a chosen stack |

---

#### `POST /api/analyze`

**File:** [agent/routers/analyze.py](agent/routers/analyze.py)

**Request body:**
```json
{
  "description": "RAG pipeline for 10k daily users, sub-2s latency",
  "monthly_budget_usd": 500.0,
  "region": "us-east-1"
}
```

**Response:**
```json
{
  "parsed_requirements": {
    "daily_users": 10000,
    "latency_ms": 2000,
    "use_case": "rag_pipeline",
    "needs_gpu": false,
    "data_storage_gb": 100,
    "availability": "standard"
  },
  "options": [
    {
      "rank": 1,
      "name": "AWS Fargate (Managed Containers)",
      "components": ["ECS Fargate (2 tasks)", "RDS PostgreSQL t3.medium", "ElastiCache Redis t3.micro", "ALB"],
      "monthly_cost_usd": 142.35,
      "pros": ["Zero server management", "Auto-scales easily", "Pay per use"],
      "cons": ["More expensive than raw EC2", "Cold start latency possible"],
      "best_for": "Teams who want managed infra with low ops overhead"
    }
  ],
  "recommended": "AWS Fargate (Managed Containers)"
}
```

**What happens internally:**
1. `parse_requirements(description)` in [llm_chain.py](agent/services/llm_chain.py) calls GPT-4o-mini (or rule-based fallback) to produce a structured constraints dict
2. `score_stacks(constraints, budget, region)` in [cost_model.py](agent/services/cost_model.py) filters and ranks all 4 stack templates

---

#### `POST /api/iac/generate`

**File:** [agent/routers/iac.py](agent/routers/iac.py)

**Request body:**
```json
{
  "stack_name": "fargate-rag",
  "region": "us-east-1",
  "instance_type": "t3.medium"
}
```

**Response:**
```json
{
  "terraform_hcl": "terraform {\n  required_providers { ... }",
  "dockerfile": "FROM python:3.12-slim AS base\n..."
}
```

Templates are rendered via Jinja2 from [agent/templates/](agent/templates/). The generator looks for `{stack_name}.tf.j2` first; falls back to `generic.tf.j2` if not found.

---

### Internal Modules

#### `services/llm_chain.py` — Requirement Parser

Converts free-form text into a structured JSON constraints object.

| Mode | When | How |
|---|---|---|
| **LLM mode** | `OPENAI_API_KEY` is set | LangChain `ChatOpenAI` calls `gpt-4o-mini` with a system prompt specifying the exact JSON schema to return |
| **Fallback mode** | No API key | `_rule_based_parse()` uses regex patterns to extract user counts, latency, use-case keywords, GPU hints |

Extracted fields:

| Field | Type | Example |
|---|---|---|
| `daily_users` | int | `10000` |
| `latency_ms` | int | `2000` |
| `use_case` | string | `rag_pipeline`, `api_server`, `ml_training`, `chatbot`, `batch_processing` |
| `needs_gpu` | bool | `false` |
| `data_storage_gb` | int | `100` |
| `availability` | string | `standard`, `high`, `critical` |

---

#### `services/cost_model.py` — Stack Scorer

Scores 4 candidate stack templates against the parsed constraints.

**Available stacks:**

| Stack ID | Display Name | Instance | Best For |
|---|---|---|---|
| `fargate-rag` | AWS Fargate (Managed Containers) | t3.medium × 2 | Low-ops RAG/API teams |
| `kubernetes-rag` | Self-Hosted Kubernetes (EKS) | m5.large × 3 | Teams with K8s expertise |
| `serverless-api` | Serverless (Lambda + API Gateway) | t3.micro × 1 | Low-traffic, event-driven |
| `gpu-inference` | GPU Inference Cluster (EC2 g4dn) | g4dn.xlarge × 2 | LLM inference needing GPU |

**Cost formula:**
```
monthly_cost = price_per_hr × 730 hours × task_count × overhead_factor
```

`overhead_factor` accounts for RDS, Redis, load balancer costs on top of compute.

**Scoring:** lower cost wins; stacks over budget are penalised by 2×.  
**Filters:** GPU stacks are skipped if `needs_gpu=false`; stacks whose `max_latency_ms` is stricter than the requirement are excluded.

---

#### `services/iac_generator.py` — Template Renderer

Uses Jinja2 to render infrastructure templates. Per-stack templates take priority; `generic` is the fallback.

| Template | Variables | Output |
|---|---|---|
| [templates/terraform/generic.tf.j2](agent/templates/terraform/generic.tf.j2) | `region`, `instance_type`, `stack_name` | Terraform HCL with VPC, subnet, EC2, security group |
| [templates/docker/generic.dockerfile.j2](agent/templates/docker/generic.dockerfile.j2) | `stack_name` | Multi-stage Dockerfile with non-root user, layer caching |

---

## 2. Monitoring Service

**Container port:** `8002` → host `8002`  
**Framework:** FastAPI + Uvicorn + aiosqlite  
**Entry point:** [monitoring/main.py](monitoring/main.py)

The Monitoring service is the observability backbone. It persists all infrastructure metrics and LLM token usage to SQLite, streams live metrics to the dashboard over Server-Sent Events, runs anomaly detection on every incoming metric, tracks LLM budget burn rate, and serves cost optimization recommendations.

On startup it automatically runs two background tasks:
- `init_db()` — creates SQLite tables if they don't exist
- `start_simulator()` — begins generating synthetic infrastructure metrics every second

### Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Returns `{"status":"ok","service":"monitoring"}` |
| `POST` | `/api/metrics` | Ingest one metric reading (from real exporter or simulator) |
| `GET` | `/api/metrics/stream` | SSE stream — pushes live metric snapshots every second |
| `GET` | `/api/metrics/history` | Last N data points for a named metric (chart pre-fill) |
| `POST` | `/api/tokens/record` | Record one LLM token usage event |
| `GET` | `/api/tokens/summary` | Aggregated token counts, cost by model, budget status |

---

#### `POST /api/metrics`

**File:** [monitoring/routers/metrics.py](monitoring/routers/metrics.py)

Accepts one metric reading. Runs spike detection before inserting into SQLite.

```json
{ "name": "cpu_pct", "value": 87.3, "host": "web-01" }
```

Returns `{"stored": true, "spike_detected": true/false}`.

---

#### `GET /api/metrics/stream`

Server-Sent Events endpoint. The browser connects once and receives a JSON event every second:

```
data: {"cpu_pct":42.1,"mem_pct":38.5,"gpu_pct":0,"latency_ms":321.4,"error_rate":0.4,"ts":1718880000.0}
```

Each event is a 5-second rolling average of all metrics from SQLite.

---

#### `GET /api/tokens/summary?hours=24`

Returns per-model token breakdown + budget projection:

```json
{
  "totals": { "prompt": 45200, "completion": 12800, "cost": 0.1672, "requests": 87 },
  "by_model": [
    { "model": "gpt-4o-mini", "total_prompt": 45200, "total_completion": 12800, "total_cost": 0.1672, "requests": 87 }
  ],
  "budget_used_pct": 0.33,
  "projected_exhaustion_hours": 1842.0,
  "overrun_risk": false
}
```

---

### Internal Modules

#### `services/simulator.py` — Workload Simulator

Generates synthetic infrastructure metrics using a day-shaped sinusoidal curve plus Gaussian noise. Runs as an `asyncio` background task.

| Metric | Formula |
|---|---|
| `cpu_pct` | `load × 60 + N(0,5)` + spike `+40` |
| `mem_pct` | `load × 50 + N(0,3)` + spike `+20` |
| `gpu_pct` | `load × 70 + N(0,8)` + spike `+25` (30% chance of 0) |
| `latency_ms` | `load × 800 + N(0,50)` + spike `+500` |
| `error_rate` | `N(0.5, 0.3)` + spike `+5` |

Load factor: `0.2 + 0.8 × sin(π × (hour−6) / 12)` — peaks at midday, troughs at midnight.  
Spike injection: 2% random chance per tick, up to 5 total spikes per run.

---

#### `services/anomaly.py` — Spike Detection & Budget Tracker

**`RollingStats`** — maintains a 60-sample sliding window per metric.  
Spike detection: `(value - mean) > 3σ` (3-sigma z-score test).

**`BudgetTracker`** — tracks cumulative LLM spend against a monthly cap.

| Property | Description |
|---|---|
| `budget_used_pct` | `(total_cost / budget) × 100` |
| `seconds_to_exhaustion` | `remaining_budget / smoothed_rate` |
| `is_overrun_projected(horizon)` | True if exhaustion arrives within `horizon` seconds |

Burn rate uses exponential smoothing: `S_t = 0.3 × rate_t + 0.7 × S_{t-1}`.  
A global singleton `BudgetTracker` is shared across all requests in the process.

---

#### `services/token_accounting.py` — Cost Calculator

Calculates per-call LLM cost from [pricing-data/llm_pricing.json](pricing-data/llm_pricing.json):

```
cost = (prompt_tokens × input_cost_per_token) + (completion_tokens × output_cost_per_token)
```

Default fallback rates: `$2/1M` input, `$6/1M` output (roughly gpt-4o-mini pricing).

Also provides a `@track_tokens` decorator to wrap any async LLM-calling function and automatically record the event.

---

#### `db/database.py` — SQLite Initialisation

Creates two tables on startup (idempotent — uses `CREATE TABLE IF NOT EXISTS`).  
DB file: `monitoring/db/infra_saas.db` (persisted via Docker named volume `monitoring_db`).

---

## 3. Dashboard (Frontend)

**Container port:** `5173` → host `5173`  
**Stack:** React 18, Vite, Recharts, lucide-react  
**Entry point:** [dashboard/src/main.jsx](dashboard/src/main.jsx)

Single-page app with two top-level tabs:

| Tab | Content |
|---|---|
| **Live Monitor** | System Health charts + Token Budget panel + Optimization Recommendations |
| **Analyze Requirements** | Free-text input form → ranked stack cards with IaC generation |

All API calls are proxied through Vite's dev server to `http://agent:8001` and `http://monitoring:8002` (avoids CORS in development).

---

### Components

#### `SystemHealth.jsx`

**File:** [dashboard/src/components/SystemHealth.jsx](dashboard/src/components/SystemHealth.jsx)

Connects to `GET /api/metrics/stream` via `EventSource`. Maintains a 60-point rolling window of metric readings and renders them as `Recharts LineChart` time-series graphs.

Displays live badge for each metric:

| Metric | Threshold for ⚠ HIGH |
|---|---|
| CPU % | > 80 |
| Memory % | > 85 |
| GPU % | > 90 |
| Latency ms | > 1500 |
| Error rate | > 2 |

---

#### `TokenBudget.jsx`

**File:** [dashboard/src/components/TokenBudget.jsx](dashboard/src/components/TokenBudget.jsx)

Fetches `GET /api/tokens/summary` on mount, then subscribes to a budget SSE stream for live updates.

Renders:
- **Donut chart** — prompt tokens vs completion tokens split
- **Budget bar** — percentage of monthly budget consumed (green → amber → red)
- **Stats grid** — total cost, request count, projected exhaustion time
- **Per-model breakdown** table

---

#### `Recommendations.jsx`

**File:** [dashboard/src/components/Recommendations.jsx](dashboard/src/components/Recommendations.jsx)

Polls `GET /api/tokens/recommendations` every 10 seconds (recommendations change slowly — no need for SSE). Renders actionable cost-saving cards, each with a `savings_hint` message.

---

#### `AnalyzeForm.jsx`

**File:** [dashboard/src/components/AnalyzeForm.jsx](dashboard/src/components/AnalyzeForm.jsx)

- Three **example prompt chips** to get started quickly
- Free-text `<textarea>` for workload description
- Monthly budget `<input>`
- On submit: `POST /api/analyze` → renders ranked `StackCard` components
- Each card shows: rank, name, monthly cost, component list, pros/cons, best-for text
- (IaC generation button calls `POST /api/iac/generate` and displays the HCL + Dockerfile)

---

## 4. Shared — Pricing Data

Static JSON files mounted into both the Agent and Monitoring containers at `/pricing-data/`.

| File | Used By | Contents |
|---|---|---|
| [pricing-data/ec2_pricing.json](pricing-data/ec2_pricing.json) | Agent / cost_model.py | `{ "t3.medium": { "price_per_hr": 0.0416 }, ... }` |
| [pricing-data/azure_vm_pricing.json](pricing-data/azure_vm_pricing.json) | Reserved for Azure stack support | Azure VM $/hr by instance type |
| [pricing-data/llm_pricing.json](pricing-data/llm_pricing.json) | Monitoring / token_accounting.py | `{ "gpt-4o-mini": { "input_cost_per_token": 0.00000015, ... } }` |

These files are the single source of truth for all cost calculations. Updating them is the only change needed to reflect new cloud/LLM pricing.

---

## 5. Docker Compose

**File:** [docker-compose.yml](docker-compose.yml)

```
agent      → builds ./agent,      port 8001:8000
monitoring → builds ./monitoring, port 8002:8000, volume: monitoring_db
dashboard  → node:20-alpine,      port 5173:5173, npm install && npm run dev --host
```

The `monitoring_db` named volume ensures the SQLite database survives container restarts.

Both `agent` and `monitoring` receive the `.env` file and the `pricing-data/` folder via bind mounts.

---

## 6. Database Schema

**Location:** `monitoring/db/infra_saas.db` (SQLite)

### `metrics`

Stores infrastructure telemetry — one row per metric reading.

| Column | Type | Description |
|---|---|---|
| `id` | INTEGER PK | Auto-increment |
| `ts` | REAL | Unix timestamp |
| `name` | TEXT | `cpu_pct`, `mem_pct`, `gpu_pct`, `latency_ms`, `error_rate` |
| `value` | REAL | Numeric reading |
| `host` | TEXT | Host identifier (default: `sim-01`) |

Indexes on `ts` and `name` for fast time-range queries.

### `token_events`

Stores every LLM API call with full token accounting.

| Column | Type | Description |
|---|---|---|
| `id` | INTEGER PK | Auto-increment |
| `ts` | REAL | Unix timestamp |
| `request_id` | TEXT | UUID per request |
| `model` | TEXT | e.g. `gpt-4o-mini` |
| `prompt_tokens` | INTEGER | Input token count |
| `completion_tokens` | INTEGER | Output token count |
| `api_tokens_used` | INTEGER | Non-LLM API call tokens |
| `cost_usd` | REAL | Calculated cost |
| `user_id` | TEXT | User identifier (default: `anonymous`) |
| `anomaly_flag` | INTEGER | `1` if anomaly was detected |

Indexes on `ts`, `user_id`, and `model` for efficient aggregation queries.
