"""
Router: Metrics ingest + SSE stream
Member 2 — Feature B, Steps B2 + B4
Learning: REST ingest endpoint, Server-Sent Events (SSE), async generators
"""
import asyncio
import json
import time
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import aiosqlite
from db.database import DB_PATH
from services.anomaly import check_metric_spike

router = APIRouter()


class MetricPayload(BaseModel):
    name: str         # "cpu_pct" | "mem_pct" | "gpu_pct" | "latency_ms" | "error_rate"
    value: float
    host: str = "sim-01"


# --- B2: Ingest endpoint ---
@router.post("/metrics")
async def ingest_metric(payload: MetricPayload):
    """
    Learning B2: REST endpoint that accepts one metric reading.
    Used by simulators or real exporters to push data in.
    """
    spike = check_metric_spike(payload.name, payload.value)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO metrics (ts, name, value, host) VALUES (?, ?, ?, ?)",
            (time.time(), payload.name, payload.value, payload.host),
        )
        await db.commit()
    return {"stored": True, "spike_detected": spike}


# --- B4: SSE stream endpoint ---
@router.get("/metrics/stream")
async def stream_metrics():
    """
    Learning B4: Server-Sent Events — pushes latest metrics to browser every second.
    The browser connects once and receives a continuous stream of JSON events.
    """
    async def event_generator():
        while True:
            now = time.time()
            window_start = now - 5   # last 5 seconds average

            async with aiosqlite.connect(DB_PATH) as db:
                db.row_factory = aiosqlite.Row
                cursor = await db.execute(
                    """SELECT name, AVG(value) as val
                       FROM metrics
                       WHERE ts >= ?
                       GROUP BY name""",
                    (window_start,),
                )
                rows = await cursor.fetchall()

            snapshot = {row["name"]: round(row["val"], 2) for row in rows}
            snapshot["ts"] = now

            # SSE format: "data: <json>\n\n"
            yield f"data: {json.dumps(snapshot)}\n\n"
            await asyncio.sleep(1)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


# --- Recent history for chart init ---
@router.get("/metrics/history")
async def get_history(metric: str = "cpu_pct", limit: int = 60):
    """Returns last `limit` data points for a given metric. Used to pre-fill charts."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT ts, value FROM metrics WHERE name=? ORDER BY ts DESC LIMIT ?",
            (metric, limit),
        )
        rows = await cursor.fetchall()
    return [{"ts": r["ts"], "value": r["value"]} for r in reversed(rows)]
