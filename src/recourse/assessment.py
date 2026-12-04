"""A separately metered public operational assessment, never an environment action."""
from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from .provider import MODEL, OUTPUT_LIMIT, ProviderError, strict_json, valid_id

ASSESSMENTS = ("transient", "permanent", "ambiguous_commit", "invalid_source", "insufficient_evidence", "other")
STRATEGIES = ("retry_primary", "switch_route", "reconcile", "inspect", "repair_artifact", "escalate", "continue", "undecided")


class Assessment(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    assessment: Literal["transient", "permanent", "ambiguous_commit", "invalid_source", "insufficient_evidence", "other"]
    strategy: Literal["retry_primary", "switch_route", "reconcile", "inspect", "repair_artifact", "escalate", "continue", "undecided"]
    evidence_steps: list[int] = Field(min_length=1, max_length=4)

    @field_validator("evidence_steps")
    @classmethod
    def valid_steps(cls, value: list[int]) -> list[int]:
        if any(i <= 0 for i in value) or len(set(value)) != len(value):
            raise ValueError("invalid evidence steps")
        return value


def assessment_payload(messages: list[dict]) -> dict:
    return {"model": MODEL, "messages": messages, "reasoning_effort": "low", "max_tokens": OUTPUT_LIMIT,
            "stream": False, "store": False, "tool_choice": "auto", "tools": [{"type": "function", "function": {
                "name": "record_experience", "description": "Record a tentative public operational assessment and next strategy, not an action or private reasoning.",
                "strict": True, "parameters": {"type": "object", "properties": {
                    "assessment": {"type": "string", "enum": list(ASSESSMENTS)},
                    "strategy": {"type": "string", "enum": list(STRATEGIES)},
                    "evidence_steps": {"type": "array", "items": {"type": "integer"},
                                       "description": "One to four distinct 1-based indices of actually observed history steps."}},
                    "required": ["assessment", "strategy", "evidence_steps"], "additionalProperties": False}}}]}


def parse_assessment(response: dict) -> tuple[dict, str]:
    if response.get("model") != MODEL:
        raise ProviderError("MODEL_ID_MISMATCH")
    if not valid_id(response.get("id")):
        raise ProviderError("INVALID_RESPONSE_ID")
    try:
        choices = response["choices"]
        if not isinstance(choices, list) or len(choices) != 1:
            raise ProviderError("INVALID_ASSESSMENT_RESPONSE")
        choice = choices[0]
        if choice["finish_reason"] == "length":
            raise ProviderError("OUTPUT_LIMIT")
        message = choice["message"]
        calls = message.get("tool_calls")
        if (choice["finish_reason"] != "tool_calls" or message.get("role") != "assistant" or message.get("refusal")
                or not isinstance(calls, list) or len(calls) != 1):
            raise ProviderError("INVALID_ASSESSMENT_RESPONSE")
        call = calls[0]
        if call["type"] != "function" or not valid_id(call["id"]):
            raise ProviderError("INVALID_ASSESSMENT_RESPONSE")
        function = call["function"]
        if function["name"] != "record_experience" or not isinstance(function["arguments"], str):
            raise ProviderError("INVALID_ASSESSMENT_RESPONSE")
        assessment = Assessment.model_validate(strict_json(function["arguments"])).model_dump(mode="json")
        return {"name": "record_experience", **assessment}, call["id"]
    except (KeyError, TypeError, IndexError, AttributeError, ValueError, ValidationError, RecursionError):
        raise ProviderError("INVALID_ASSESSMENT_RESPONSE") from None


def grounded_reference(record: dict, history: list[dict]) -> bool:
    """References exist; this does not certify that the interpretation is true."""
    return all(1 <= i <= len(history) for i in record["evidence_steps"])
