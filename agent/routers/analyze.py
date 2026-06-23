"""
Router: POST /api/analyze
Member 1 — Feature A, Step A2 + A6
Accepts free-form requirement text, returns ranked infra recommendations.
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from services.llm_chain import parse_requirements
from services.cost_model import score_stacks, StackOption

router = APIRouter()


class AnalyzeRequest(BaseModel):
    description: str          # e.g. "RAG pipeline for 10k daily users, sub-2s latency"
    monthly_budget_usd: float = 500.0
    region: str = "us-east-1"


class AnalyzeResponse(BaseModel):
    parsed_requirements: dict
    options: list[StackOption]
    recommended: str           # name of top pick


@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze(req: AnalyzeRequest):
    """
    Learning checkpoint A2 + A6:
    1. LLM parses the free-form description into structured constraints
    2. Cost model scores candidate stacks and returns ranked options
    """
    try:
        constraints = await parse_requirements(req.description)
        options = score_stacks(constraints, req.monthly_budget_usd, req.region)
        return AnalyzeResponse(
            parsed_requirements=constraints,
            options=options,
            recommended=options[0].name if options else "none",
        )
    except Exception as e:
        import traceback
        print(f"ERROR in /analyze: {type(e).__name__}: {str(e)}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))
