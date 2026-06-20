"""
Tests for Member 1 — Agent Service
Learning checkpoint A8: testing LLM chains with mocked responses
Run: pytest tests/ -v
"""
import pytest
from services.llm_chain import _rule_based_parse
from services.cost_model import score_stacks


# --- Test rule-based parser ---
def test_parse_rag_pipeline():
    result = _rule_based_parse("We're building a RAG pipeline for 10,000 daily users with sub-2s latency")
    assert result["daily_users"] == 10000
    assert result["latency_ms"] == 2000
    assert result["use_case"] == "rag_pipeline"


def test_parse_defaults():
    result = _rule_based_parse("A simple REST API")
    assert result["daily_users"] > 0
    assert result["use_case"] == "api_server"
    assert result["needs_gpu"] is False


def test_parse_gpu_detection():
    result = _rule_based_parse("LLM inference server with GPU acceleration")
    assert result["needs_gpu"] is True


# --- Test cost model ---
def test_score_stacks_returns_ranked_options():
    constraints = {"daily_users": 10000, "latency_ms": 2000, "use_case": "rag_pipeline",
                   "needs_gpu": False, "data_storage_gb": 100, "availability": "high"}
    options = score_stacks(constraints, budget_usd=500, region="us-east-1")
    assert len(options) >= 1
    # Should be ranked: rank 1 is cheapest within budget
    assert options[0].rank == 1
    assert options[0].monthly_cost_usd > 0


def test_score_stacks_gpu_excluded_when_not_needed():
    constraints = {"daily_users": 1000, "latency_ms": 3000, "use_case": "api_server",
                   "needs_gpu": False, "data_storage_gb": 50, "availability": "standard"}
    options = score_stacks(constraints, budget_usd=200, region="us-east-1")
    names = [o.name for o in options]
    assert not any("GPU" in n for n in names)
