"""
Service: LLM Chain — parse free-form requirements into structured constraints
Member 1 — Feature A, Step A3
Learning: LangChain, prompt engineering, structured JSON output
"""
import os
import json
from dotenv import load_dotenv

load_dotenv()

# --- Structured output schema (what we extract from the user's description) ---
SYSTEM_PROMPT = """You are an infrastructure architect. Extract structured requirements
from the user's description. Return ONLY valid JSON matching this schema:
{
  "daily_users": <int>,
  "latency_ms": <int>,           // max acceptable latency
  "use_case": <string>,          // e.g. "rag_pipeline", "api_server", "ml_training"
  "needs_gpu": <bool>,
  "data_storage_gb": <int>,      // estimated storage needed
  "availability": <string>       // "standard" | "high" | "critical"
}
If a value is not mentioned, use a sensible default."""


async def parse_requirements(description: str) -> dict:
    """
    Calls the LLM to parse free-form text into structured constraints.
    Falls back to a rule-based parser if OPENAI_API_KEY is not set.
    """
    api_key = os.getenv("OPENAI_API_KEY")

    if api_key:
        # Real LLM path — requires OPENAI_API_KEY in .env
        from langchain_openai import ChatOpenAI
        from langchain.schema import SystemMessage, HumanMessage

        llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=description),
        ]
        response = await llm.ainvoke(messages)
        return json.loads(response.content)
    else:
        # Fallback: rule-based parser (works without any API key — great for learning)
        return _rule_based_parse(description)


def _rule_based_parse(text: str) -> dict:
    """
    Simple keyword-based extraction. No LLM needed.
    Good for learning how constraint extraction works before adding AI.
    """
    text_lower = text.lower()

    # Extract daily users
    import re
    daily_users = 1000
    match = re.search(r"(\d[\d,]*)\s*(daily users|users per day|dau)", text_lower)
    if match:
        daily_users = int(match.group(1).replace(",", ""))

    # Extract latency
    latency_ms = 2000
    match = re.search(r"sub[\-\s]?(\d+)\s*s", text_lower)
    if match:
        latency_ms = int(match.group(1)) * 1000

    # Detect use case
    use_case = "api_server"
    if "rag" in text_lower:
        use_case = "rag_pipeline"
    elif "train" in text_lower or "fine-tun" in text_lower:
        use_case = "ml_training"
    elif "chatbot" in text_lower or "chat" in text_lower:
        use_case = "chatbot"
    elif "batch" in text_lower:
        use_case = "batch_processing"

    return {
        "daily_users": daily_users,
        "latency_ms": latency_ms,
        "use_case": use_case,
        "needs_gpu": any(w in text_lower for w in ["gpu", "cuda", "inference", "llm"]),
        "data_storage_gb": 100 if daily_users < 10000 else 500,
        "availability": "high" if daily_users > 5000 else "standard",
    }
