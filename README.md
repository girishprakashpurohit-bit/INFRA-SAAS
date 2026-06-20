# Infra SaaS

An AI-powered infrastructure recommendation and monitoring platform. Describe your workload in plain English and get ranked cloud stack options, auto-generated Terraform + Dockerfile IaC, and real-time token/cost monitoring — all running locally via Docker Compose.

---

## Architecture

Three services work together:

```
┌─────────────────────────────────────────────────────────┐
│                     Dashboard (port 5173)                │
│              React + Vite + Recharts frontend            │
└──────────────┬──────────────────────┬───────────────────┘
               │                      │
               ▼                      ▼
┌──────────────────────┐  ┌───────────────────────────────┐
│  Agent Service       │  │  Monitoring Service            │
│  (port 8001)         │  │  (port 8002)                   │
│                      │  │                                │
│  • /api/analyze      │  │  • /api/metrics                │
│  • /api/iac/generate │  │  • /api/tokens/record          │
│                      │  │  • /api/tokens/summary         │
│  LangChain + OpenAI  │  │  SQLite + anomaly detection    │
└──────────────────────┘  └───────────────────────────────┘
```

| Service | Tech | Port |
|---|---|---|
| **Agent** | FastAPI, LangChain, OpenAI, Jinja2 | 8001 |
| **Monitoring** | FastAPI, SQLite (aiosqlite), Prometheus | 8002 |
| **Dashboard** | React 18, Vite, Recharts, lucide-react | 5173 |

---

## Features

- **Infra Analysis** — POST a free-form workload description; an LLM (or rule-based fallback) extracts structured constraints and a cost model returns ranked cloud stack options.
- **IaC Generation** — Pick a recommended stack and receive ready-to-use Terraform HCL + Dockerfile rendered from Jinja2 templates.
- **Token & Cost Accounting** — Every LLM call is recorded to SQLite with prompt/completion token counts, per-model cost breakdowns, and budget burn-rate projections.
- **Anomaly Detection** — Background budget tracker flags overrun risk and projects time to budget exhaustion.
- **Workload Simulator** — Built-in simulator generates realistic traffic so you can explore monitoring features without live traffic.

---

## Prerequisites

- [Docker](https://docs.docker.com/get-docker/) & Docker Compose v2
- (Optional) An OpenAI API key — the agent falls back to a rule-based parser without one

---

## Quick Start

### 1. Clone & configure

```bash
git clone <repo-url>
cd infra-saas
cp .env.example .env          # then edit .env
```

**.env** (minimum):

```env
OPENAI_API_KEY=sk-...         # optional — omit to use rule-based fallback
MONTHLY_BUDGET_USD=50.0       # budget cap tracked by monitoring service
```

### 2. Start all services

```bash
docker compose up --build
```

| URL | Description |
|---|---|
| http://localhost:5173 | Dashboard UI |
| http://localhost:8001/docs | Agent API (Swagger) |
| http://localhost:8002/docs | Monitoring API (Swagger) |

### 3. Analyze a workload

Open the dashboard or call the API directly:

```bash
curl -X POST http://localhost:8001/api/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "description": "RAG pipeline for 10k daily users, sub-2s latency",
    "monthly_budget_usd": 500,
    "region": "us-east-1"
  }'
```

### 4. Generate IaC

```bash
curl -X POST http://localhost:8001/api/iac/generate \
  -H "Content-Type: application/json" \
  -d '{
    "stack_name": "fargate-rag",
    "region": "us-east-1",
    "instance_type": "t3.medium"
  }'
```

---

## Project Structure

```
infra-saas/
├── docker-compose.yml
├── pricing-data/              # Static pricing JSON (AWS EC2, Azure VM, LLM models)
│   ├── ec2_pricing.json
│   ├── azure_vm_pricing.json
│   └── llm_pricing.json
│
├── agent/                     # Service 1 — FastAPI + LangChain
│   ├── main.py
│   ├── requirements.txt
│   ├── routers/
│   │   ├── analyze.py         # POST /api/analyze
│   │   └── iac.py             # POST /api/iac/generate
│   ├── services/
│   │   ├── llm_chain.py       # Requirement parsing (LLM or rule-based)
│   │   ├── cost_model.py      # Stack scoring & ranking
│   │   └── iac_generator.py   # Jinja2 template rendering
│   ├── templates/
│   │   ├── terraform/generic.tf.j2
│   │   └── docker/generic.dockerfile.j2
│   └── tests/
│
├── monitoring/                # Service 2 — FastAPI + SQLite
│   ├── main.py
│   ├── requirements.txt
│   ├── routers/
│   │   ├── metrics.py         # GET /api/metrics
│   │   └── tokens.py          # POST /api/tokens/record, GET /api/tokens/summary
│   ├── services/
│   │   ├── token_accounting.py
│   │   ├── anomaly.py         # Budget tracker & overrun detection
│   │   └── simulator.py       # Background traffic simulator
│   └── db/
│       └── database.py        # SQLite init & connection
│
└── dashboard/                 # Service 3 — React + Vite
    ├── package.json
    ├── vite.config.js
    └── src/
        ├── App.jsx
        ├── components/
        │   ├── AnalyzeForm.jsx
        │   ├── Recommendations.jsx
        │   ├── SystemHealth.jsx
        │   └── TokenBudget.jsx
        └── main.jsx
```

---

## Development

### Run services individually (without Docker)

**Agent:**
```bash
cd agent
pip install -r requirements.txt
uvicorn main:app --reload --port 8001
```

**Monitoring:**
```bash
cd monitoring
pip install -r requirements.txt
uvicorn main:app --reload --port 8002
```

**Dashboard:**
```bash
cd dashboard
npm install
npm run dev
```

### Run tests

```bash
# Agent tests
cd agent && pytest tests/ -v

# Dashboard tests
cd dashboard && npm test
```

---

## API Reference

### Agent Service (`http://localhost:8001`)

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Health check |
| `POST` | `/api/analyze` | Parse requirements & rank stacks |
| `POST` | `/api/iac/generate` | Generate Terraform + Dockerfile |

### Monitoring Service (`http://localhost:8002`)

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Health check |
| `GET` | `/api/metrics` | System & infrastructure metrics |
| `POST` | `/api/tokens/record` | Record an LLM token usage event |
| `GET` | `/api/tokens/summary` | Aggregated token & cost summary |

Full interactive docs at `/docs` on each service.

---

## Environment Variables

| Variable | Service | Default | Description |
|---|---|---|---|
| `OPENAI_API_KEY` | Agent | — | OpenAI key; omit to use rule-based fallback |
| `MONTHLY_BUDGET_USD` | Monitoring | `50.0` | Monthly LLM cost budget cap |
| `PRICING_DATA_PATH` | Agent | `/pricing-data` | Path to pricing JSON files |

---

## License

MIT
