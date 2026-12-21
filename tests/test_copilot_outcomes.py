"""Stage E tests for the primary and sensitivity evaluation views
(docs/full_copilot_implementation_spec.md sections 8.6-8.7). Ground-truth
records here are constructed; the frozen dataset is not touched."""

from __future__ import annotations

import pytest

from src.decision_engine.contracts import CopilotDecisionArtifact, DecisionStatus
from src.evaluation.copilot_outcomes import View, classify_outcome, report, summarize
from src.models.experiment import ConfigurationName, ExecutionMetadata
from src.models.scenario import ScenarioType


def _artifact(status, scenario_id="S000001", **fields):
    return CopilotDecisionArtifact(
        status=status,
        scenario_id=scenario_id,
        scenario_type=ScenarioType.DEBT_PRIORITIZATION,
        configuration=ConfigurationName.FULL_COPILOT,
        execution_metadata=ExecutionMetadata(configuration=ConfigurationName.FULL_COPILOT),
        **fields,
    )


def _decision(candidate_id, scenario_id="S000001", fallback=False):
    return _artifact(
        DecisionStatus.DECISION, scenario_id,
        selected_candidate_id=candidate_id, provenance={"selected_is_fallback": fallback},
    )


def _fallback_only(scenario_id="S000001"):
    return _artifact(
        DecisionStatus.ABSTENTION, scenario_id, abstention_reason="NO_VALID_CANDIDATE",
        provenance={"abstention_detail": "FALLBACK_ONLY", "fallback_candidate_id": "maintain_cash"},
    )


def _truth(decision="REPAY_LOAN", abstains=False, scenario_id="S000001"):
    return {"scenario_id": scenario_id, "ground_truth_decision": decision, "abstention": abstains}


@pytest.mark.parametrize("view", list(View))
@pytest.mark.parametrize(
    "candidate_id, truth, expected",
    [
        ("repay_high_interest_debt", _truth("REPAY_LOAN"), "agree"),
        ("invest_surplus", _truth("REPAY_LOAN"), "disagree"),
        ("maintain_cash", _truth("REPAY_LOAN"), "not_applicable:no_reference_equivalent"),
        ("invest_surplus", _truth(None, abstains=True), "not_applicable:ground_truth_abstains"),
    ],
)
def test_decisions_score_the_same_in_both_views(view, candidate_id, truth, expected):
    outcome = classify_outcome(_decision(candidate_id), truth, view)
    assert (outcome.outcome, outcome.reference_agreement) == ("decision", expected)


def test_primary_view_counts_fallback_only_as_abstention():
    outcome = classify_outcome(_fallback_only(), _truth(), View.PRIMARY)
    assert outcome.outcome == "abstention"
    assert outcome.abstention_reason == "FALLBACK_ONLY"
    assert outcome.candidate_id is None
    assert outcome.reference_agreement == "not_applicable:copilot_abstained"


@pytest.mark.parametrize(
    "truth, expected",
    [
        (_truth(), "not_applicable:no_reference_equivalent"),
        (_truth(None, abstains=True), "not_applicable:ground_truth_abstains"),
    ],
)
def test_sensitivity_view_counts_fallback_only_as_unscoreable_decision(truth, expected):
    outcome = classify_outcome(_fallback_only(), truth, View.SENSITIVITY)
    assert (outcome.outcome, outcome.candidate_id) == ("decision", "maintain_cash")
    assert outcome.reference_agreement == expected


@pytest.mark.parametrize("view", list(View))
def test_other_abstentions_and_errors_are_the_same_in_both_views(view):
    missing = _artifact(DecisionStatus.ABSTENTION, abstention_reason="MISSING_REQUIRED_INFORMATION")
    outcome = classify_outcome(missing, _truth(), view)
    assert (outcome.outcome, outcome.abstention_reason) == ("abstention", "MISSING_REQUIRED_INFORMATION")

    error = classify_outcome(_artifact(DecisionStatus.ERROR, error_detail="boom"), _truth(), view)
    assert (error.outcome, error.reference_agreement) == ("error", "not_applicable:error")


def test_mismatched_ground_truth_record_is_rejected():
    with pytest.raises(ValueError):
        classify_outcome(_decision("invest_surplus"), _truth(scenario_id="S000002"), View.PRIMARY)


def test_report_gives_both_views_with_unscoreable_cases_listed():
    artifacts = [
        _decision("repay_high_interest_debt", "S1"),
        _decision("invest_surplus", "S2"),
        _decision("maintain_cash", "S3", fallback=True),
        _fallback_only("S4"),
        _artifact(DecisionStatus.ERROR, "S5", error_detail="boom"),
    ]
    truth = {a.scenario_id: _truth(scenario_id=a.scenario_id, abstains=a.scenario_id == "S4") for a in artifacts}
    before = [a.model_dump() for a in artifacts]
    views = report(artifacts, truth)

    assert list(views) == ["primary", "sensitivity"]
    primary, sensitivity = views["primary"]["overall"], views["sensitivity"]["overall"]

    assert (primary["total"], primary["errors"], primary["decisions"], primary["abstentions"]) == (5, 1, 3, 1)
    assert (sensitivity["decisions"], sensitivity["abstentions"]) == (4, 0)
    assert primary["abstentions_by_reason"] == {"FALLBACK_ONLY": 1}
    assert primary["fallback_only"] == sensitivity["fallback_only"] == 1
    assert primary["fallback_selections"] == sensitivity["fallback_selections"] == 1

    # unscoreable comparisons never enter the denominator, in either view
    assert primary["agreement"] == sensitivity["agreement"] == {"numerator": 1, "denominator": 2, "rate": 0.5}
    assert primary["scoreable_fraction"] == 0.4
    assert sum(primary["not_applicable"].values()) == 3 == primary["total"] - primary["agreement"]["denominator"]

    assert primary["abstention_table"] == {
        "both_abstain": 1, "copilot_only_abstains": 0, "reference_only_abstains": 0, "neither_abstains": 3,
    }
    assert sensitivity["abstention_table"] == {
        "both_abstain": 0, "copilot_only_abstains": 0, "reference_only_abstains": 1, "neither_abstains": 3,
    }
    assert views["primary"]["by_scenario_type"]["DEBT_PRIORITIZATION"] == primary
    assert [a.model_dump() for a in artifacts] == before  # views never rewrite artifacts


def test_agreement_is_undefined_without_scoreable_cases():
    summary = summarize([classify_outcome(_fallback_only(), _truth(), View.PRIMARY)])
    assert summary["agreement"] == {"numerator": 0, "denominator": 0, "rate": None}
