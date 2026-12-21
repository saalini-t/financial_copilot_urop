"""Context-window management and run-record error semantics. No live model."""

import pytest
import requests

from experiments.run_experiment import persist_record, run_record
from src.agents import _runtime
from src.agents._llm_client import LLMResponse
from src.agents._runtime import NUM_CTX, PROMPT_BUDGET, BoundedOllamaClient, ModelCallError, fit_passages
from src.models.experiment import ConfigurationName
from src.models.scenario import Scenario
from tests.test_pipeline_integration import FakeRetriever

SCENARIO = Scenario(
    scenario_id="S-TEST", scenario_type="BUDGETING", user_id="U000001",
    question="How should I plan my monthly budget?", expected_decision_type="BUDGETING",
)
ABSTAIN = '{"decision": "", "explanation": "Not enough information.", "abstain": true, "abstention_reason": "no data"}'
DECIDE = '{"decision": "Save more", "explanation": "Because.", "abstain": false, "abstention_reason": null}'


class Passage:
    def __init__(self, rank, size):
        self.retrieval_rank, self.evidence_id, self.retrieved_text = rank, f"p{rank}", "x " * size


def _render(passages):
    return " ".join(p.retrieved_text for p in passages)


def _words(text):
    return len(text.split())


def test_all_passages_kept_when_they_fit():
    _, included, fit = fit_passages([Passage(2, 10), Passage(1, 10)], _render, _words)
    assert [p.evidence_id for p in included] == ["p1", "p2"]
    assert fit["original_prompt_tokens"] == fit["final_prompt_tokens"] == 20
    assert not fit["passages_excluded"]


def test_lowest_ranked_whole_passages_are_dropped_and_recorded():
    size = PROMPT_BUDGET // 2
    prompt, included, fit = fit_passages([Passage(r, size) for r in (1, 2, 3)], _render, _words)
    assert fit["passage_ids_included"] == ["p1", "p2"] and fit["passage_ids_excluded"] == ["p3"]
    assert fit["original_prompt_tokens"] == 3 * size and fit["final_prompt_tokens"] == 2 * size
    assert fit["text_truncated"] is False
    assert prompt == _render(included)  # passages are whole


def test_top_passage_too_large_is_an_error_not_a_cut():
    with pytest.raises(ModelCallError) as caught:
        fit_passages([Passage(1, PROMPT_BUDGET + 1)], _render, _words)
    assert caught.value.category == "context_overflow"


class Client(BoundedOllamaClient):
    def __init__(self):
        super().__init__(model="m")

    def count_tokens(self, prompt):
        return len(prompt.split())


class Reply:
    def __init__(self, status=200, body=None, text=""):
        self.status_code, self._body, self.text = status, body, text

    def json(self):
        return self._body


def _serve(monkeypatch, reply):
    sent = []
    monkeypatch.setattr(requests, "request", lambda method, url, **kw: sent.append(kw) or reply)
    return sent


def test_context_settings_are_sent_explicitly(monkeypatch):
    sent = _serve(monkeypatch, Reply(body={"response": DECIDE, "done_reason": "stop", "prompt_eval_count": 2}))
    client = Client()
    client.generate("two words")
    body = sent[0]["json"]
    assert body["options"]["num_ctx"] == NUM_CTX and body["options"]["num_predict"] > 0
    assert body["truncate"] is False and body["shift"] is False
    assert client.last_call["prompt_tokens_counted"] == 2


def test_oversized_prompt_is_never_sent(monkeypatch):
    sent = _serve(monkeypatch, Reply())
    with pytest.raises(ModelCallError) as caught:
        Client().generate("x " * (PROMPT_BUDGET + 1))
    assert caught.value.category == "context_overflow" and not sent


@pytest.mark.parametrize("reply,category", [
    (Reply(body={"response": "cut off", "done_reason": "length"}), "response_truncated"),
    (Reply(body={"response": " ", "done_reason": "stop"}), "empty_response"),
    (Reply(status=400, text="the prompt is longer than the context length"), "context_overflow"),
    (Reply(status=500, text="boom"), "backend_http_error"),
])
def test_backend_failures_have_categories(monkeypatch, reply, category):
    _serve(monkeypatch, reply)
    with pytest.raises(ModelCallError) as caught:
        Client().generate("hi")
    assert caught.value.category == category


def test_unknown_tokenizer_is_refused_not_guessed(monkeypatch):
    _serve(monkeypatch, Reply(body={"model_info": {"tokenizer.ggml.pre": "llama"}, "template": ""}))
    with pytest.raises(ModelCallError) as caught:
        BoundedOllamaClient(model="other").count_tokens("hi")
    assert caught.value.category == "context_unverifiable"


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
        configuration, SCENARIO, {}, "r", manifest={}, llm_client=model,
        retriever=FakeRetriever() if configuration == ConfigurationName.RAG else None,
    )


MODEL_ONLY = [ConfigurationName.BASELINE, ConfigurationName.RAG]


@pytest.mark.parametrize("configuration", MODEL_ONLY)
@pytest.mark.parametrize("model,stage,category", [
    (Model(failure=ModelCallError("timeout", "timed out")), "model_call", "timeout"),
    (Model(failure=ModelCallError("context_overflow", "too long")), "prompt_construction", "context_overflow"),
    (Model(raw="not json"), "response_parsing", "malformed_response"),
])
def test_failures_are_saved_as_errors_never_abstentions(configuration, model, stage, category):
    record = _record(configuration, model)
    assert record["status"] == "error"
    assert (record["error"]["stage"], record["error"]["category"]) == (stage, category)
    assert record["parsed_output"] is None and record["experiment_output"] is None
    assert record["raw_model_output"] == model.raw
    assert record["audit_record"] is None and record["audit_record_ref"] is None


@pytest.mark.parametrize("configuration", MODEL_ONLY)
def test_a_model_abstention_is_not_an_error(configuration):
    record = _record(configuration, Model(raw=ABSTAIN))
    assert record["status"] == "abstention" and record["error"] is None
    assert record["parsed_output"]["abstention_reason"] and record["raw_model_output"] == ABSTAIN


def test_record_keeps_prompt_hash_retrieval_and_duration():
    record = _record(ConfigurationName.RAG, Model(raw=DECIDE))
    assert record["status"] == "decision" and record["duration_seconds"] >= 0
    assert record["retrieval"]["status"] == "success"
    call = record["model_call"]
    assert call["prompt_sha256"] == _runtime.sha256(call["prompt"])
    assert call["context_fit"]["passage_ids_included"]


def test_records_are_never_overwritten(tmp_path):
    record = _record(ConfigurationName.BASELINE, Model(raw=DECIDE))
    persist_record(record, tmp_path)
    with pytest.raises(FileExistsError):
        persist_record(record, tmp_path)
