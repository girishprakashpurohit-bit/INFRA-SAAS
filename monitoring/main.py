"""
Member 2 — Monitoring Service
Entry point: uvicorn main:app --reload --port 8002
"""
import asyncio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routers.metrics import router as metrics_router
from routers.tokens import router as tokens_router
from services.simulator import start_simulator
from db.database import init_db

app = FastAPI(title="Monitoring API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(metrics_router, prefix="/api")
app.include_router(tokens_router, prefix="/api")


@app.on_event("startup")
async def startup():
    await init_db()
    # Start the background workload simulator automatically
    asyncio.create_task(start_simulator())


@app.get("/health")
def health():
    return {"status": "ok", "service": "monitoring"}
