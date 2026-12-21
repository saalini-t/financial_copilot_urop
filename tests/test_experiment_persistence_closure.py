"""Stage I, Task 13 -- the experiment-output persistence closure identified
during Task 12: `grounding` was computed by `src.agents.rag.execute` but
never written into a persisted record, so `evidence_grounding_consistency`
and `free_text_faithfulness` could never see it on a real run. These tests
exercise the actual `run_record` -> `build_record` -> JSON round-trip path
(no mocked record dicts standing in for the real schema), plus the
record-reading adapters added alongside the fix, against both newly
produced and simulated pre-Task-13 ("legacy") records. No model inference,
no real retrieval, no change to any frozen artifact.
"""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from experiments.run_experiment import build_record, run_record
from src.evaluation.evidence_grounding_consistency import classify, grounding_from_record
from src.evaluation.free_text_faithfulness import evidence_ids_in_prompt_from_record
from src.models.experiment import ConfigurationName, ExecutionMetadata
from src.models.user import User
from tests.test_pipeline_integration import FakeRetriever, _input, _profile
from tests.test_runtime_and_records import DECIDE, SCENARIO, Model


def _rag_record(raw=DECIDE):
    record = run_record(
        ConfigurationName.RAG, SCENARIO, {}, "r", manifest={}, llm_client=Model(raw=raw), retriever=FakeRetriever(),
    )
    return json.loads(json.dumps(record))  # the actual round trip persist_record/json.load would do


def _baseline_record(raw=DECIDE):
    record = run_record(ConfigurationName.BASELINE, SCENARIO, {}, "r", manifest={}, llm_client=Model(raw=raw))
    return json.loads(json.dumps(record))


def test_new_rag_record_persists_and_round_trips_grounding():
    record = _rag_record()
    assert record["grounding"] is not None
    recovered = grounding_from_record(record)
    assert recovered is not None
    assert recovered.scenario_type.value == record["grounding"]["scenario_type"]
    assert recovered.has_contradiction == record["grounding"]["has_contradiction"]


def test_new_rag_record_evidence_ids_in_prompt_round_trips():
    record = _rag_record()
    assert evidence_ids_in_prompt_from_record(record) == ["doc__p001"]  # FakeRetriever's one passage


def test_grounding_and_classify_work_together_after_reload():
    """The point of Task 13: D1's `classify()` can now run on a genuinely
    reloaded record, not just a hand-built fixture."""
    from src.evaluation.metrics import ScenarioOutcome

    record = _rag_record()
    outcome = ScenarioOutcome(
        scenario_id=SCENARIO.scenario_id, scenario_type=SCENARIO.scenario_type, subset="ordinary",
        configuration="rag", baseline_abstained=False, baseline_decision_text="Save more",
        baseline_abstention_reason=None, classifier_status="mapped", classifier_candidate_id="X",
        ground_truth_decision="X", ground_truth_abstains=False, ground_truth_abstention_reason=None,
        reference_agreement="agree", constraint_violation=False, constraint_violation_detail=None,
    )
    result = classify(outcome, grounding_from_record(record))
    # FakeRetriever's single passage is from document "doc", topically
    # irrelevant to every real scenario type, and not contradictory.
    assert result.classification in {"no_contradiction", "contradiction_correctly_abstained"}
    assert result.classification != "not_applicable:no_grounding_data"


def test_legacy_record_without_grounding_key_is_not_applicable():
    """Simulates every record persisted before this change: no `grounding`
    key at all, not merely a null value."""
    record = _rag_record()
    del record["grounding"]
    assert grounding_from_record(record) is None


def test_baseline_record_has_grounding_key_present_but_null():
    """BASELINE never computes a grounding assessment -- the key exists
    (Task 13 added it unconditionally to `build_record`) but is null, which
    must be indistinguishable in effect from the legacy absent-key case."""
    record = _baseline_record()
    assert "grounding" in record
    assert record["grounding"] is None
    assert grounding_from_record(record) is None


def test_personalized_record_has_grounding_key_present_but_null():
    """Regression check for Part D: the deterministic configurations build
    records through a different code path (src/agents/_engine.py) that
    never sets ExecutionResult.grounding at the top level (it lives inside
    audit_record.grounding instead, consumed by the older, structured
    src.evaluation.faithfulness module -- unaffected by this task). Confirms
    the new key does not break record-building for them."""
    from src.agents.personalized import execute as personalized_execute

    experiment_input = _input()
    profile = User.model_validate(_profile())
    metadata = ExecutionMetadata(configuration=ConfigurationName.PERSONALIZED)
    result = personalized_execute(experiment_input, profile, "r", metadata, retriever=FakeRetriever())
    record = json.loads(json.dumps(build_record(result, experiment_input, "r")))
    assert record["grounding"] is None


def test_error_record_still_carries_grounding_computed_before_the_failure():
    """RAG computes `grounding` right after retrieval succeeds, before the
    model is ever called -- a later model-call failure must not discard it,
    even though `experiment_output` itself is None for an error record."""
    record = _rag_record(raw="not json")
    assert record["status"] == "error"
    assert record["experiment_output"] is None
    assert grounding_from_record(record) is not None
    assert evidence_ids_in_prompt_from_record(record) is None  # no experiment_output to read provenance from


def test_malformed_grounding_payload_raises_rather_than_silently_passing():
    """Explicit, safe handling of corrupt persisted metadata (requirement
    #10): a shape that cannot possibly be a BundleGroundingAssessment must
    raise, not be coerced into a false "no contradiction" result."""
    record = _rag_record()
    record["grounding"] = {"this": "is not a grounding assessment"}
    with pytest.raises(ValidationError):
        grounding_from_record(record)


def test_missing_evidence_ids_in_prompt_provenance_differs_from_explicitly_empty():
    record = _rag_record()
    assert evidence_ids_in_prompt_from_record(record) == ["doc__p001"]
    record["experiment_output"]["artifacts"][0]["provenance"].pop("evidence_ids_in_prompt")
    assert evidence_ids_in_prompt_from_record(record) is None  # missing: unknown, not "zero"

    record2 = _rag_record()
    record2["experiment_output"]["artifacts"][0]["provenance"]["evidence_ids_in_prompt"] = []
    assert evidence_ids_in_prompt_from_record(record2) == []  # explicitly empty: a real, scorable fact


def test_baseline_record_has_no_in_prompt_evidence_provenance():
    record = _baseline_record()
    assert evidence_ids_in_prompt_from_record(record) is None


def test_two_runs_of_the_same_deterministic_fixture_persist_identically():
    """Reproducibility: FakeRetriever and the stub model are deterministic,
    so grounding and retrieval content must match byte-for-byte across
    independent executions of the same inputs."""
    first, second = _rag_record(), _rag_record()
    assert first["grounding"] == second["grounding"]
    retrieval_a, retrieval_b = dict(first["retrieval"]), dict(second["retrieval"])
    retrieval_a.pop("retrieved_at"), retrieval_b.pop("retrieved_at")  # the one genuinely time-varying field
    assert retrieval_a == retrieval_b
    assert first["experiment_id"] == second["experiment_id"]
    assert first["input"]["scenario_id"] == second["input"]["scenario_id"] == SCENARIO.scenario_id
