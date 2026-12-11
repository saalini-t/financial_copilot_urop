"""Tests for experiments/baseline_pilot.py -- entirely offline. The LLM
construction point is patched exactly as tests/test_experiment_runner.py
patches it (`src.agents.baseline.OllamaLLMClient`), so these never touch a
real network socket or a running Ollama server.
"""

from __future__ import annotations

import json

import pytest
import requests

from experiments import baseline_pilot
from src.agents._llm_client import LLMResponse


class _FakeOllamaLLMClient:
    def __init__(self, *args, **kwargs):
        pass

    def generate(self, prompt, temperature=0.0):
        return LLMResponse(
            raw_text='{"decision": "Increase savings", "explanation": "Mocked for offline pilot tests.", '
            '"abstain": false, "abstention_reason": null}',
            model="qwen2.5:3b",
        )


class _FailingOllamaLLMClient:
    def __init__(self, *args, **kwargs):
        pass

    def generate(self, prompt, temperature=0.0):
        raise RuntimeError("simulated collector-level failure, not an LLMClientError")


@pytest.fixture(autouse=True)
def _mock_baseline_llm(monkeypatch):
    monkeypatch.setattr("src.agents.baseline.OllamaLLMClient", _FakeOllamaLLMClient)


# ---------------------------------------------------------------------------
# Pilot-selection integrity
# ---------------------------------------------------------------------------

def test_pilot_scenario_ids_has_the_approved_composition():
    assert len(baseline_pilot.PILOT_SCENARIO_IDS) == 35
    assert len(set(baseline_pilot.PILOT_SCENARIO_IDS)) == 35


def test_verify_pilot_selection_passes_against_the_real_frozen_dataset():
    baseline_pilot.verify_pilot_selection()


def test_verify_pilot_selection_raises_if_constant_diverges(monkeypatch):
    monkeypatch.setattr(baseline_pilot, "PILOT_SCENARIO_IDS", ["S999999"])
    with pytest.raises(RuntimeError, match="integrity check failed"):
        baseline_pilot.verify_pilot_selection()


# ---------------------------------------------------------------------------
# Model digest (offline, mocked HTTP)
# ---------------------------------------------------------------------------

def test_get_model_digest_returns_digest_when_model_present(monkeypatch):
    class _Resp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"models": [{"name": "qwen2.5:3b", "digest": "abc123"}]}

    monkeypatch.setattr(baseline_pilot.requests, "get", lambda *a, **k: _Resp())
    assert baseline_pilot.get_model_digest("qwen2.5:3b") == "abc123"


def test_get_model_digest_returns_none_when_unreachable(monkeypatch):
    def fake_get(*a, **k):
        raise requests.exceptions.ConnectionError("refused")

    monkeypatch.setattr(baseline_pilot.requests, "get", fake_get)
    assert baseline_pilot.get_model_digest("qwen2.5:3b") is None


def test_get_model_digest_returns_none_when_model_not_listed(monkeypatch):
    class _Resp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"models": [{"name": "llava:latest", "digest": "zzz"}]}

    monkeypatch.setattr(baseline_pilot.requests, "get", lambda *a, **k: _Resp())
    assert baseline_pilot.get_model_digest("qwen2.5:3b") is None


# ---------------------------------------------------------------------------
# run_pilot, end to end, offline, on a small subset
# ---------------------------------------------------------------------------

@pytest.fixture
def _no_digest(monkeypatch):
    monkeypatch.setattr(baseline_pilot, "get_model_digest", lambda *a, **k: "fake-digest")


def test_run_pilot_on_a_subset_writes_all_expected_artifacts(tmp_path, _no_digest):
    subset = ["S000126", "S000155"]
    summary = baseline_pilot.run_pilot(
        scenario_ids=subset,
        output_root=tmp_path / "pilot",
        results_dir=tmp_path / "raw",
    )

    assert summary["attempted"] == 2
    assert summary["completed"] == 2
    assert summary["failed"] == 0
    assert summary["model_digest"] == "fake-digest"
    assert summary["retries_performed"] == 0

    run_dir = tmp_path / "pilot" / summary["run_id"]
    assert (run_dir / "run_summary.json").exists()
    raw_files = list((run_dir / "raw_outputs").glob("*.json"))
    parsed_files = list((run_dir / "parsed_outputs").glob("*.json"))
    meta_files = list((run_dir / "execution_metadata").glob("*.json"))
    log_files = list((run_dir / "logs").glob("*.log"))
    assert len(raw_files) == 2
    assert len(parsed_files) == 2
    assert len(meta_files) == 2
    assert len(log_files) == 1

    parsed = json.loads(parsed_files[0].read_text())
    assert parsed["decision"] == "Increase savings"
    assert parsed["abstention"] is False
    assert parsed["outcome"] == "decision"

    meta = json.loads(meta_files[0].read_text())
    for field in ("scenario_id", "experiment_id", "model_identifier", "model_digest",
                  "started_at", "finished_at", "duration_seconds", "status", "retry_count"):
        assert field in meta
    assert meta["retry_count"] == 0
    assert meta["status"] == "success"

    # existing results/raw/baseline/ convention is still populated, unchanged
    existing_convention_files = list((tmp_path / "raw" / "baseline").glob("*.json"))
    assert len(existing_convention_files) == 2


def test_run_pilot_isolates_a_per_scenario_failure_and_continues(tmp_path, monkeypatch, _no_digest):
    monkeypatch.setattr("src.agents.baseline.OllamaLLMClient", _FailingOllamaLLMClient)
    subset = ["S000126", "S000155"]
    summary = baseline_pilot.run_pilot(
        scenario_ids=subset,
        output_root=tmp_path / "pilot",
        results_dir=tmp_path / "raw",
    )

    # src/agents/baseline.py only catches LLMClientError; a raw RuntimeError
    # from the client is NOT caught there, so it must surface as a
    # collector-level failure here, isolated per scenario, never aborting the batch.
    assert summary["attempted"] == 2
    assert summary["completed"] == 0
    assert summary["failed"] == 2

    run_dir = tmp_path / "pilot" / summary["run_id"]
    meta_files = sorted((run_dir / "execution_metadata").glob("*.json"))
    assert len(meta_files) == 2
    for f in meta_files:
        meta = json.loads(f.read_text())
        assert meta["status"] == "failed"
        assert meta["error_type"] == "RuntimeError"
        assert "simulated collector-level failure" in meta["error_message"]
    # no raw/parsed output files are fabricated for a failed scenario
    assert list((run_dir / "raw_outputs").glob("*.json")) == []
    assert list((run_dir / "parsed_outputs").glob("*.json")) == []


def test_run_pilot_rejects_an_unknown_scenario_id(tmp_path, _no_digest):
    with pytest.raises(ValueError, match="Unknown scenario_id"):
        baseline_pilot.run_pilot(
            scenario_ids=["S999999"],
            output_root=tmp_path / "pilot",
            results_dir=tmp_path / "raw",
        )


def test_run_pilot_never_touches_the_frozen_datasets(tmp_path, _no_digest):
    import hashlib

    frozen_files = [
        baseline_pilot.DEFAULT_USERS_PATH,
        baseline_pilot.DEFAULT_SCENARIOS_PATH,
    ]
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in frozen_files}
    baseline_pilot.run_pilot(
        scenario_ids=["S000126"],
        output_root=tmp_path / "pilot",
        results_dir=tmp_path / "raw",
    )
    after = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in frozen_files}
    assert before == after


def test_classify_outcome_labels():
    from src.models.experiment import ConfigurationName, ExecutionMetadata
    from src.models.response import AbstentionReason, Confidence, ExperimentOutput

    def make(abstention, reason=None, explanation="x"):
        return ExperimentOutput(
            experiment_id="e",
            configuration=ConfigurationName.BASELINE,
            scenario_id="S1",
            user_id="U1",
            decision="" if abstention else "d",
            abstention=abstention,
            abstention_reason=reason,
            explanation=explanation,
            confidence=Confidence(available=False, method="not_applicable"),
            execution_metadata=ExecutionMetadata(configuration=ConfigurationName.BASELINE),
        )

    assert baseline_pilot._classify_outcome(make(False)) == "decision"
    assert baseline_pilot._classify_outcome(make(True, AbstentionReason.TOOL_FAILURE)) == "abstained_backend_failure"
    assert baseline_pilot._classify_outcome(
        make(True, AbstentionReason.OTHER, explanation="The model responded, but its output could not be parsed as x")
    ) == "abstained_unparseable"
    assert baseline_pilot._classify_outcome(make(True, AbstentionReason.OTHER)) == "abstained_other"
    assert baseline_pilot._classify_outcome(
        make(True, AbstentionReason.MISSING_REQUIRED_INFORMATION)
    ) == "abstained_model_reported"
