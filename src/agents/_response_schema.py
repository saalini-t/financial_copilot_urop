"""The one response contract of BASELINE, RAG and PERSONALIZED_LITE
(docs/experiment_protocol_v2.md section 7).

The schema is sent to Ollama as `format`, which constrains the *shape* of the
output. It cannot say whether the content makes sense, so every response is
checked again here: shape first, then meaning. Passing both does not make a
recommendation correct.
"""

from __future__ import annotations

import hashlib
import json

from src.agents.baseline import _parse_model_json

SCHEMA_VERSION = "model-response-1.0"
# Property order is the order the model is made to write them: the prompts' order.
RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "decision": {"type": "string"},
        "explanation": {"type": "string"},
        "abstain": {"type": "boolean"},
        "abstention_reason": {"type": ["string", "null"]},
    },
    "required": ["decision", "explanation", "abstain", "abstention_reason"],
    "additionalProperties": False,
}
SCHEMA_SHA256 = hashlib.sha256(json.dumps(RESPONSE_SCHEMA).encode()).hexdigest()


def parse_response(raw: str) -> dict:
    """Shape check: BASELINE's own parser, then exactly the schema's fields.
    Raises ValueError."""
    payload = _parse_model_json(raw)
    expected = set(RESPONSE_SCHEMA["properties"])
    missing, extra = expected - set(payload), set(payload) - expected
    if missing or extra:
        raise ValueError(f"model output JSON has missing keys {sorted(missing)} and unexpected keys {sorted(extra)}")
    return payload


def semantic_problem(payload: dict) -> tuple[str, str] | None:
    """Meaning check, the rules the prompts state. Returns (category, detail)."""
    decision = payload["decision"].strip()
    explanation = payload["explanation"].strip()
    reason = (payload["abstention_reason"] or "").strip()
    if not payload["abstain"] and not decision:
        return "empty_decision", "no decision and no abstention"
    if not explanation:
        return "invalid_response", "blank explanation"
    if any(text.startswith("<") and text.endswith(">") for text in (decision, explanation, reason)):
        return "invalid_response", "a template placeholder was returned as a value"
    if payload["abstain"] and decision:
        return "invalid_response", "abstained but also gave a decision"
    if payload["abstain"] and not reason:
        return "invalid_response", "abstained without a reason"
    if not payload["abstain"] and reason:
        return "invalid_response", "gave a decision and an abstention reason"
    return None
