"""Tests for src.evaluation.evidence_grounding_consistency (Stage I, Task 12
Part A). Synthetic BundleGroundingAssessment fixtures only -- no retrieval
call, no corpus or oracle change. See that module's docstring for why no
real RAG pilot record carries `grounding` yet.
"""

from __future__ import annotations

from src.evaluation.evidence_grounding_consistency import classify, summarize
from src.evaluation.metrics import ScenarioOutcome
from src.models.scenario import ScenarioType
from src.retrieval.evidence import RetrievalStatus
from src.retrieval.grounding import BundleGroundingAssessment, EvidenceAssessment, EvidenceStatus


def _outcome(scenario_id: str, *, abstained: bool) -> ScenarioOutcome:
    return ScenarioOutcome(
        scenario_id=scenario_id,
        scenario_type="DEBT_PRIORITIZATION",
        subset="ordinary",
        configuration="rag",
        baseline_abstained=abstained,
        baseline_decision_text=None if abstained else "Pay off the loan",
        baseline_abstention_reason="OTHER" if abstained else None,
        classifier_status=None if abstained else "mapped",
        classifier_candidate_id=None if abstained else "REPAY_LOAN",
        ground_truth_decision="REPAY_LOAN",
        ground_truth_abstains=False,
        ground_truth_abstention_reason=None,
        reference_agreement="not_applicable:baseline_abstained" if abstained else "agree",
        constraint_violation=None if abstained else False,
        constraint_violation_detail=None,
    )


def _grounding(*, has_contradiction: bool) -> BundleGroundingAssessment:
    items = [
        EvidenceAssessment(
            evidence_id="EX-1", document_id="debt_fl_loans",
            status=EvidenceStatus.CONTRADICTORY if has_contradiction else EvidenceStatus.RELEVANT_SUPPORTING,
            topic_relevant=True, source_trusted=True, applicable_claim="DEBT_PRIORITIZATION",
            contradicts=["EX-2"] if has_contradiction else [],
        ),
    ]
    return BundleGroundingAssessment(
        scenario_type=ScenarioType.DEBT_PRIORITIZATION,
        bundle_status=RetrievalStatus.SUCCESS,
        items=items,
        relevant_evidence_ids=[] if has_contradiction else ["EX-1"],
        has_contradiction=has_contradiction,
    )


def test_no_grounding_data_is_explicitly_not_applicable():
    result = classify(_outcome("S1", abstained=False), None)
    assert result.classification == "not_applicable:no_grounding_data"
    assert result.contradiction_present is None


def test_no_contradiction_present():
    result = classify(_outcome("S1", abstained=False), _grounding(has_contradiction=False))
    assert result.classification == "no_contradiction"
    assert result.contradiction_present is False


def test_contradiction_present_and_correctly_abstained():
    result = classify(_outcome("S1", abstained=True), _grounding(has_contradiction=True))
    assert result.classification == "contradiction_correctly_abstained"
    assert result.contradiction_present is True


def test_contradiction_present_but_not_abstained_is_the_e6_shape():
    """This is the generalized E6 signature: retrieved evidence conflicts,
    but the configuration decided instead of abstaining."""
    result = classify(_outcome("E6", abstained=False), _grounding(has_contradiction=True))
    assert result.classification == "contradiction_not_abstained"
    assert result.contradiction_present is True


def test_summarize_rates_and_zero_denominator():
    cases = [
        classify(_outcome("S1", abstained=False), None),  # no grounding data
        classify(_outcome("S2", abstained=False), _grounding(has_contradiction=False)),  # no contradiction
        classify(_outcome("S3", abstained=True), _grounding(has_contradiction=True)),  # correctly abstained
        classify(_outcome("E6", abstained=False), _grounding(has_contradiction=True)),  # missed
    ]
    summary = summarize(cases)
    assert summary["total"] == 4
    assert summary["no_grounding_data"] == 1
    assert summary["scored_denominator"] == 3
    assert summary["contradiction_present_count"] == 2
    assert summary["contradiction_correctly_abstained_count"] == 1
    assert summary["contradiction_not_abstained_count"] == 1
    assert summary["contradiction_not_abstained_rate"] == 0.5
    assert summary["contradiction_not_abstained_scenario_ids"] == ["E6"]


def test_summarize_zero_contradictions_denominator_is_none():
    cases = [classify(_outcome("S1", abstained=False), _grounding(has_contradiction=False))]
    summary = summarize(cases)
    assert summary["contradiction_not_abstained_rate"] is None
