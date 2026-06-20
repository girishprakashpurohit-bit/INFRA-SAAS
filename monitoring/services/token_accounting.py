"""
Service: Token Accounting — intercepts LLM calls and records usage
Member 2 — Feature C, Steps C2 + C3
Learning: Python decorators, cost calculation from pricing DB
"""
import json
import time
import uuid
from functools import wraps
from pathlib import Path
import aiosqlite

DB_PATH = Path(__file__).parent.parent / "db" / "infra_saas.db"
PRICING_PATH = Path(__file__).parent.parent.parent / "pricing-data" / "llm_pricing.json"

# Load LLM pricing once at import time
_llm_pricing: dict = {}
try:
    _llm_pricing = json.loads(PRICING_PATH.read_text())
except Exception:
    pass


def compute_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    """
    Calculate USD cost for a single LLM call.
    Learning: cost = (prompt_tokens * input_price) + (completion_tokens * output_price)
    """
    info = _llm_pricing.get(model, {})
    input_cost  = info.get("input_cost_per_token",  0.000002)   # default $2/1M
    output_cost = info.get("output_cost_per_token", 0.000006)   # default $6/1M
    return (prompt_tokens * input_cost) + (completion_tokens * output_cost)


async def record_token_event(
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
    user_id: str = "anonymous",
    api_tokens_used: int = 0,
    anomaly_flag: int = 0,
):
    """Persist one token event to the DB. Called after every LLM call."""
    cost = compute_cost(model, prompt_tokens, completion_tokens)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """INSERT INTO token_events
               (ts, request_id, model, prompt_tokens, completion_tokens,
                api_tokens_used, cost_usd, user_id, anomaly_flag)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (time.time(), str(uuid.uuid4()), model, prompt_tokens,
             completion_tokens, api_tokens_used, cost, user_id, anomaly_flag),
        )
        await db.commit()
    return cost


def track_tokens(model: str = "gpt-4o-mini", user_id: str = "anonymous"):
    """
    Decorator — wrap any async function that calls an LLM.
    Expects the wrapped function to return a dict with keys:
      prompt_tokens, completion_tokens
    Learning: Python decorator pattern, async wrappers
    """
    def decorator(fn):
        @wraps(fn)
        async def wrapper(*args, **kwargs):
            result = await fn(*args, **kwargs)
            pt = result.get("prompt_tokens", 0)
            ct = result.get("completion_tokens", 0)
            await record_token_event(model, pt, ct, user_id)
            return result
        return wrapper
    return decorator
