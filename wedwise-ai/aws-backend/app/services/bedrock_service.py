"""Amazon Bedrock AI advisor for seating recommendations, explanations, and gift suggestions.

IMPORTANT: Amazon Bedrock NEVER enforces physical seating constraints or writes seat rows directly.
It receives ONLY anonymized structural metadata (zero phone numbers, emails, or tokens) and returns
advisory recommendations. Every actual allocation is strictly validated by seating_engine.py.
"""
import json

from ..config import get_settings
from .auth_service import ServiceNotConfiguredError


def get_bedrock_advice(context_summary: dict, focus: str = "seating", question: str = "") -> dict:
    s = get_settings()
    if not s.bedrock_configured:
        raise ServiceNotConfiguredError(
            "BEDROCK_NOT_CONFIGURED",
            "Amazon Bedrock is not configured. Set BEDROCK_MODEL_ID and ensure the IAM role has bedrock:InvokeModel permission.",
        )
    import boto3

    client = boto3.client("bedrock-runtime", region_name=s.bedrock_region)
    system_prompt = (
        "You are WedWise AI, a luxury wedding seating planning assistant. "
        "Provide concise, practical, JSON-formatted advice ONLY based on the anonymized seating/gift summary provided. "
        "Never invent seat capacities or bypass wheelchair/emergency rules; clearly flag when organiser approval is needed. "
        "Respond strictly with valid JSON containing keys: 'headline' (string), 'explanation' (string), "
        "'recommendations' (array of 3-5 short actionable strings), and 'warnings' (array of strings)."
    )
    user_payload = {
        "focus": focus,
        "organiser_question": question[:400] if question else f"Give best {focus} recommendations.",
        "anonymized_context": context_summary,
    }
    resp = client.converse(
        modelId=s.bedrock_model_id,
        system=[{"text": system_prompt}],
        messages=[{"role": "user", "content": [{"text": json.dumps(user_payload)}]}],
        inferenceConfig={"maxTokens": 600, "temperature": 0.3},
    )
    raw_text = ""
    for block in resp.get("output", {}).get("message", {}).get("content", []):
        if "text" in block:
            raw_text += block["text"]
    raw_text = raw_text.strip()
    try:
        # Strip optional ```json markdown fences
        if raw_text.startswith("```"):
            raw_text = raw_text.split("\n", 1)[1].rsplit("```", 1)[0].strip()
        parsed = json.loads(raw_text)
        return {
            "model_id": s.bedrock_model_id,
            "focus": focus,
            "headline": str(parsed.get("headline") or "AI Seating Insights"),
            "explanation": str(parsed.get("explanation") or ""),
            "recommendations": [str(x) for x in parsed.get("recommendations", [])][:6],
            "warnings": [str(x) for x in parsed.get("warnings", [])][:4],
            "constraint_guarantee": "Advisory only — deterministic backend solver enforces all capacity and wheelchair rules.",
        }
    except Exception:
        return {
            "model_id": s.bedrock_model_id,
            "focus": focus,
            "headline": "AI Seating Insights",
            "explanation": raw_text[:1200],
            "recommendations": [],
            "warnings": [],
            "constraint_guarantee": "Advisory only — deterministic backend solver enforces all capacity and wheelchair rules.",
        }
