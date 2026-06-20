"""
Member 1 — Agent Service
Entry point: uvicorn main:app --reload --port 8001
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routers.analyze import router as analyze_router
from routers.iac import router as iac_router

app = FastAPI(title="Infra Agent API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],  # Vite dev server (Member 3)
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(analyze_router, prefix="/api")
app.include_router(iac_router, prefix="/api")


@app.get("/health")
def health():
    return {"status": "ok", "service": "agent"}
