"""
Router: Token accounting endpoints + recommendation triggers
Member 2 — Feature C, Steps C3 + C6 + C7
Learning: SQL aggregations, rule-based recommendation engine
"""
import time
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
import asyncio
import json
import aiosqlite
from pydantic import BaseModel
from db.database import DB_PATH
from services.token_accounting import record_token_event, compute_cost
from services.anomaly import get_budget_tracker

router = APIRouter()


class TokenEventRequest(BaseModel):
    model: str
    prompt_tokens: int
    completion_tokens: int
    user_id: str = "anonymous"
    api_tokens_used: int = 0


# --- Record a token event (called by agent service after each LLM call) ---
@router.post("/tokens/record")
async def record_tokens(req: TokenEventRequest):
    cost = await record_token_event(
        req.model, req.prompt_tokens, req.completion_tokens,
        req.user_id, req.api_tokens_used,
    )
    tracker = get_budget_tracker()
    tracker.record_cost(cost)
    return {"cost_usd": cost, "budget_used_pct": tracker.budget_used_pct}


# --- Aggregated summary ---
@router.get("/tokens/summary")
async def token_summary(hours: int = 24):
    since = time.time() - hours * 3600
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row

        # Per-model breakdown
        cur = await db.execute(
            """SELECT model,
                      SUM(prompt_tokens)     as total_prompt,
                      SUM(completion_tokens) as total_completion,
                      SUM(cost_usd)          as total_cost,
                      COUNT(*)               as requests
               FROM token_events WHERE ts >= ?
               GROUP BY model""",
            (since,),
        )
        by_model = [dict(r) for r in await cur.fetchall()]

        # Totals
        cur2 = await db.execute(
            """SELECT SUM(prompt_tokens) as prompt, SUM(completion_tokens) as completion,
                      SUM(cost_usd) as cost, COUNT(*) as requests
               FROM token_events WHERE ts >= ?""",
            (since,),
        )
        totals = dict(await cur2.fetchone())

    tracker = get_budget_tracker()
    secs = tracker.seconds_to_exhaustion

    return {
        "totals": totals,
        "by_model": by_model,
        "budget_used_pct": tracker.budget_used_pct,
        "projected_exhaustion_hours": round(secs / 3600, 1) if secs else None,
        "overrun_risk": tracker.is_overrun_projected(),
    }


# --- SSE stream: token events in real time ---
@router.get("/tokens/stream")
async def stream_tokens():
    """
    Learning C7: push token events to the dashboard in real time via SSE.
    Dashboard polls this to update the token budget panel live.
    """
    async def generator():
        last_id = 0
        while True:
            async with aiosqlite.connect(DB_PATH) as db:
                db.row_factory = aiosqlite.Row
                cur = await db.execute(
                    "SELECT * FROM token_events WHERE id > ? ORDER BY id LIMIT 10",
                    (last_id,),
                )
                rows = await cur.fetchall()

            if rows:
                last_id = rows[-1]["id"]
                for row in rows:
                    yield f"data: {json.dumps(dict(row))}\n\n"

            # Also push the summary snapshot every 2 seconds
            tracker = get_budget_tracker()
            snapshot = {
                "type": "budget_snapshot",
                "budget_used_pct": tracker.budget_used_pct,
                "overrun_risk": tracker.is_overrun_projected(),
            }
            yield f"data: {json.dumps(snapshot)}\n\n"
            await asyncio.sleep(2)

    return StreamingResponse(generator(), media_type="text/event-stream")


# --- Recommendation engine ---
RECOMMENDATION_RULES = [
    {
        "id": "prompt_heavy",
        "check": lambda s: (s["totals"].get("prompt") or 0) > 3 * (s["totals"].get("completion") or 1),
        "message": "Your prompt tokens are 3x the completion tokens. Consider compressing your system prompt.",
        "savings_hint": "Could save 30–40% on LLM input costs.",
    },
    {
        "id": "overrun_risk",
        "check": lambda s: s.get("overrun_risk"),
        "message": "At current burn rate, your token budget will be exhausted within 24 hours.",
        "savings_hint": "Reduce request frequency or switch to a smaller model.",
    },
    {
        "id": "expensive_model",
        "check": lambda s: any(
            "gpt-4" in str(m.get("model", "")) and m.get("requests", 0) > 100
            for m in (s.get("by_model") or [])
        ),
        "message": "You're using GPT-4 for high-volume requests. Switch to gpt-4o-mini for classification tasks.",
        "savings_hint": "Projected savings: 40–60% on LLM costs.",
    },
]


@router.get("/tokens/recommendations")
async def get_recommendations():
    summary = await token_summary()
    fired = []
    for rule in RECOMMENDATION_RULES:
        try:
            if rule["check"](summary):
                fired.append({"id": rule["id"], "message": rule["message"], "savings_hint": rule["savings_hint"]})
        except Exception:
            pass
    return {"recommendations": fired, "total": len(fired)}
