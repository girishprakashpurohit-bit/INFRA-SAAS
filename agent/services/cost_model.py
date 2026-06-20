"""
Service: Cost Model — score and rank infra stacks
Member 1 — Feature A, Steps A4 + A3
Learning: data modeling, cost math, trade-off scoring
"""
import json
from pathlib import Path
from pydantic import BaseModel


class StackOption(BaseModel):
    rank: int
    name: str
    components: list
    monthly_cost_usd: float
    pros: list
    cons: list
    best_for: str

PRICING_PATH = Path(__file__).parent.parent.parent / "pricing-data" / "ec2_pricing.json"

# Candidate stack templates — each maps to one or more EC2 instance types
STACK_TEMPLATES = {
    "fargate-rag": {
        "display": "AWS Fargate (Managed Containers)",
        "components": ["ECS Fargate (2 tasks)", "RDS PostgreSQL t3.medium", "ElastiCache Redis t3.micro", "ALB"],
        "instance_type": "t3.medium",
        "task_count": 2,
        "overhead_factor": 1.35,   # RDS + Redis + ALB overhead
        "pros": ["Zero server management", "Auto-scales easily", "Pay per use"],
        "cons": ["More expensive than raw EC2", "Cold start latency possible"],
        "best_for": "Teams who want managed infra with low ops overhead",
        "use_cases": ["rag_pipeline", "chatbot", "api_server"],
        "max_latency_ms": 3000,
    },
    "kubernetes-rag": {
        "display": "Self-Hosted Kubernetes (EKS)",
        "components": ["EKS cluster (m5.large x3)", "RDS PostgreSQL m5.large", "Redis m5.large", "NLB"],
        "instance_type": "m5.large",
        "task_count": 3,
        "overhead_factor": 1.2,
        "pros": ["Full control", "Cheaper at scale", "Industry standard"],
        "cons": ["High ops complexity", "Needs Kubernetes expertise"],
        "best_for": "Teams comfortable with Kubernetes and infrastructure",
        "use_cases": ["rag_pipeline", "ml_training", "batch_processing"],
        "max_latency_ms": 2000,
    },
    "serverless-api": {
        "display": "Serverless (Lambda + API Gateway)",
        "components": ["Lambda functions", "API Gateway", "DynamoDB", "S3"],
        "instance_type": "t3.micro",    # proxy for Lambda cost
        "task_count": 1,
        "overhead_factor": 0.6,         # Lambda is cheaper at low traffic
        "pros": ["Lowest cost at low traffic", "Zero idle cost", "Instant scale"],
        "cons": ["Cold start latency (~500ms)", "Not ideal for GPU/LLM workloads"],
        "best_for": "Low-traffic APIs and event-driven workloads",
        "use_cases": ["api_server", "batch_processing"],
        "max_latency_ms": 5000,
    },
    "gpu-inference": {
        "display": "GPU Inference Cluster (EC2 g4dn)",
        "components": ["EC2 g4dn.xlarge x2", "ELB", "S3 model storage", "Redis cache"],
        "instance_type": "g4dn.xlarge",
        "task_count": 2,
        "overhead_factor": 1.2,
        "pros": ["Real GPU acceleration", "Best for LLM inference", "Low latency for AI"],
        "cons": ["Expensive", "Requires GPU expertise", "Manual scaling"],
        "best_for": "LLM inference and RAG pipelines needing GPU acceleration",
        "use_cases": ["rag_pipeline", "ml_training", "chatbot"],
        "max_latency_ms": 1000,
    },
}

HOURS_PER_MONTH = 730


def score_stacks(constraints: dict, budget_usd: float, region: str) -> list[StackOption]:
    """
    Scores each stack template against the parsed constraints.
    Returns a ranked list of StackOption objects.
    """
    try:
        pricing = json.loads(PRICING_PATH.read_text())
    except Exception:
        pricing = {}

    scored = []
    for stack_id, tmpl in STACK_TEMPLATES.items():
        # Skip GPU stacks if no GPU needed
        if "gpu" in stack_id and not constraints.get("needs_gpu"):
            continue
        # Skip if latency requirement is stricter than what stack can deliver
        if constraints.get("latency_ms", 9999) < tmpl["max_latency_ms"]:
            continue

        instance = tmpl["instance_type"]
        price_hr = pricing.get(instance, {}).get("price_per_hr", 0.10)
        monthly = round(price_hr * HOURS_PER_MONTH * tmpl["task_count"] * tmpl["overhead_factor"], 2)

        scored.append({
            "stack_id": stack_id,
            "monthly_cost": monthly,
            "tmpl": tmpl,
            # Score: lower cost wins, but penalise if over budget
            "score": monthly if monthly <= budget_usd else monthly * 2,
        })

    # Sort by score (lower is better)
    scored.sort(key=lambda x: x["score"])

    options = []
    for rank, s in enumerate(scored, 1):
        tmpl = s["tmpl"]
        options.append(StackOption(
            rank=rank,
            name=tmpl["display"],
            components=tmpl["components"],
            monthly_cost_usd=s["monthly_cost"],
            pros=tmpl["pros"],
            cons=tmpl["cons"],
            best_for=tmpl["best_for"],
        ))

    return options
