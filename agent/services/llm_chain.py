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
from the user's description.

Return ONLY valid JSON matching this schema exactly. Do not include markdown fences,
backticks, explanation text, or any content outside the JSON object.

Output schema:
{
  "daily_users": <int>,
  "latency_ms": <int>,
  "use_case": <string>,
  "needs_gpu": <bool>,
  "data_storage_gb": <int>,
  "availability": <string>
}

If a value is not mentioned, use a sensible default.

Example output:
{
  "daily_users": 10000,
  "latency_ms": 2000,
  "use_case": "rag_pipeline",
  "needs_gpu": false,
  "data_storage_gb": 100,
  "availability": "high"
}
"""


async def parse_requirements(description: str) -> dict:
    """
    Calls the LLM to parse free-form text into structured constraints.
    Falls back to a rule-based parser only if the OpenAI API is unavailable or if
    the response cannot be parsed as valid JSON.
    """
    api_key = os.getenv("OPENAI_API_KEY")

    if api_key:
        try:
            from langchain_openai import ChatOpenAI
            from langchain.schema import SystemMessage, HumanMessage

            llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
            messages = [
                SystemMessage(content=SYSTEM_PROMPT),
                HumanMessage(content=description),
            ]
            response = await llm.ainvoke(messages)
            content = response.content.strip()
            json_text = _extract_json_from_text(content)
            return json.loads(json_text)
        except Exception as e:
            print(f"LLM parsing failed ({type(e).__name__}: {str(e)}). Raw response:\n{response.content if 'response' in locals() else 'NO RESPONSE'}")
            print("Falling back to rule-based parser")
            return _rule_based_parse(description)
    else:
        return _rule_based_parse(description)


def _extract_json_from_text(text: str) -> str:
    """Extract and repair the first JSON object from the LLM response."""
    import re

    cleaned = text.strip()

    if "```json" in cleaned:
        cleaned = cleaned.split("```json", 1)[1]
    elif "```" in cleaned:
        cleaned = cleaned.split("```", 1)[1]
    cleaned = cleaned.strip()

    # Remove comments and markdown leftovers
    cleaned = re.sub(r"//.*?$", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"/\*.*?\*/", "", cleaned, flags=re.DOTALL).strip()

    start = cleaned.find("{")
    if start < 0:
        raise ValueError("No JSON object found in LLM response")
    cleaned = cleaned[start:]

    # Find the first balanced JSON object
    depth = 0
    in_string = False
    escape = False
    end_index = None
    for index, char in enumerate(cleaned):
        if escape:
            escape = False
            continue
        if char == "\\":
            escape = True
            continue
        if char == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                end_index = index + 1
                break

    if end_index is None:
        raise ValueError("Could not extract a balanced JSON object from LLM response")

    json_text = cleaned[:end_index].strip()

    # Repair simple JSON formatting issues
    json_text = re.sub(r",\s*([}\]])", r"\1", json_text)
    json_text = re.sub(r"(?m)(?P<prefix>[{,\s])(?P<key>[A-Za-z_][A-Za-z0-9_]*)\s*:", r"\g<prefix>\"\g<key>\":", json_text)
    json_text = re.sub(r"'([^']*)'", r'"\1"', json_text)
    json_text = re.sub(r"\bNone\b", "null", json_text)
    json_text = re.sub(r"\bTrue\b", "true", json_text)
    json_text = re.sub(r"\bFalse\b", "false", json_text)

    return json_text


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
