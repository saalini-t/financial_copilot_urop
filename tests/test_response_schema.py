"""Structured output: one schema, strict shape and meaning checks. No live model."""

import json

import pytest
import requests

from experiments.run_experiment import run_record
from src.agents._llm_client import LLMResponse
from src.agents._response_schema import RESPONSE_SCHEMA, SCHEMA_SHA256, SCHEMA_VERSION
from src.agents._runtime import BoundedOllamaClient, ModelCallError
from src.models.experiment import ConfigurationName as C
from src.models.scenario import Scenario
from src.models.user import User
from tests.test_pipeline_integration import FakeRetriever

MODEL_CONFIGS = [C.BASELINE, C.RAG, C.PERSONALIZED_LITE]
USER = User(
    user_id="U999901", age=30, monthly_income=80000, monthly_expenses=50000, savings=120000, assets=120000,
    liabilities=0, risk_tolerance="moderate", investment_horizon_years=10, emergency_fund_target=300000,
    liquidity_requirements=100000, financial_literacy="medium",
)
SCENARIO = Scenario(
    scenario_id="S-TEST", scenario_type="BUDGETING", user_id=USER.user_id,
    question="How should I plan my monthly budget?", expected_decision_type="BUDGETING",
)


def _reply(**changes):
    base = {"decision": "Save more", "explanation": "Because.", "abstain": False, "abstention_reason": None}
    base.update(changes)
    return json.dumps({k: v for k, v in base.items() if v != "<drop>"})


ABSTENTION = _reply(decision="", abstain=True, abstention_reason="no data")


class Model:
    def __init__(self, raw=None, failure=None):
        self.raw, self.failure = raw, failure

    def count_tokens(self, prompt):
        return len(prompt.split())

    def generate(self, prompt, *, temperature=0.0):
        if self.failure:
            raise self.failure
        return LLMResponse(raw_text=self.raw, model="m")


def _record(configuration, model):
    return run_record(
        configuration, SCENARIO, {USER.user_id: USER}, "r", manifest={}, llm_client=model,
        retriever=FakeRetriever() if configuration == C.RAG else None,
    )


@pytest.mark.parametrize("configuration", MODEL_CONFIGS)
@pytest.mark.parametrize("raw,status", [(_reply(), "decision"), (ABSTENTION, "abstention")])
def test_valid_responses(configuration, raw, status):
    record = _record(configuration, Model(raw))
    assert record["status"] == status and record["error"] is None
    assert record["raw_model_output"] == raw


INVALID = {
    "empty decision": (_reply(decision=""), "empty_decision"),
    "blank decision": (_reply(decision="  "), "empty_decision"),
    "blank explanation": (_reply(explanation=" "), "invalid_response"),
    "placeholder": (_reply(decision="<a short phrase naming your recommended action>"), "invalid_response"),
    "abstains with decision": (_reply(abstain=True, abstention_reason="x"), "invalid_response"),
    "abstains without reason": (_reply(decision="", abstain=True), "invalid_response"),
    "decides with reason": (_reply(abstention_reason="x"), "invalid_response"),
    "no explanation": (_reply(explanation="<drop>"), "malformed_response"),
    "null explanation": (_reply(explanation=None), "malformed_response"),
    "no decision": (_reply(decision="<drop>"), "malformed_response"),
    "no abstain": (_reply(abstain="<drop>"), "malformed_response"),
    "no abstention_reason": (_reply(abstention_reason="<drop>"), "malformed_response"),
    "decision is number": (_reply(decision=3), "malformed_response"),
    "abstain is string": (_reply(abstain="false"), "malformed_response"),
    "reason is number": (_reply(abstention_reason=1), "malformed_response"),
    "extra field": (_reply(confidence=0.9), "malformed_response"),
    "array": ("[1]", "malformed_response"),
    "incomplete": ('{"decision": "Save', "malformed_response"),
    "not json": ("Sure! Save more.", "malformed_response"),
}


@pytest.mark.parametrize("configuration", MODEL_CONFIGS)
@pytest.mark.parametrize("raw,category", INVALID.values(), ids=INVALID.keys())
def test_invalid_responses_are_errors(configuration, raw, category):
    record = _record(configuration, Model(raw))
    assert record["status"] == "error" and record["error"]["category"] == category
    assert record["parsed_output"] is None and record["experiment_output"] is None
    assert record["raw_model_output"] == raw


@pytest.mark.parametrize("configuration", MODEL_CONFIGS)
@pytest.mark.parametrize("category", ["timeout", "backend_unreachable", "backend_http_error", "response_truncated"])
def test_runtime_failures_are_errors(configuration, category):
    record = _record(configuration, Model(failure=ModelCallError(category, "x", raw='{"decision": "Sa')))
    assert record["status"] == "error" and record["error"]["category"] == category


class Reply:
    status_code, text = 200, ""

    def json(self):
        return {"response": _reply(), "done_reason": "stop", "prompt_eval_count": 1}


class Client(BoundedOllamaClient):
    def count_tokens(self, prompt):
        return 1


def test_all_three_configurations_send_the_same_schema_and_settings(monkeypatch):
    sent = []
    monkeypatch.setattr(requests, "request", lambda method, url, **kw: sent.append(kw["json"]) or Reply())
    records = [_record(c, Client(model="qwen2.5:3b")) for c in MODEL_CONFIGS]
    assert [body["format"] for body in sent] == [RESPONSE_SCHEMA] * 3
    assert len({json.dumps(body["options"], sort_keys=True) for body in sent}) == 1
    assert sent[0]["options"]["temperature"] == 0.0
    for record in records:
        assert record["response_schema"] == {"version": SCHEMA_VERSION, "sha256": SCHEMA_SHA256}
        assert record["model_call"]["runtime_settings"]["format"] == SCHEMA_VERSION


def test_rule_based_records_claim_no_schema():
    record = run_record(C.FULL_COPILOT, SCENARIO, {USER.user_id: USER}, "r", manifest={}, retriever=FakeRetriever())
    assert record["response_schema"] is None
