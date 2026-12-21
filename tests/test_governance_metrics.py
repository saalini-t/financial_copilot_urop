"""D5 decision-reproducibility tests (Stage I, Task 18). Entirely offline,
synthetic fixtures only -- no model call, no frozen-dataset or oracle change.
"""

from __future__ import annotations

from src.decision_engine.contracts import CopilotDecisionArtifact, DecisionStatus
from src.evaluation.governance_metrics import check, summarize
from src.models.candidate import CandidateEvaluation
from src.models.experiment import ConfigurationName, ExecutionMetadata
from src.models.scenario import ScenarioType

EXECUTION_METADATA = ExecutionMetadata(configuration=ConfigurationName.FULL_COPILOT)


def _evaluation(candidate_id, *, feasible=True, goal_alignment=0.5, suitability=0.5, financial=0.5, liquidity=0.5):
    return CandidateEvaluation(
        candidate_id=candidate_id,
        feasible=feasible,
        goal_alignment_score=goal_alignment,
        suitability_score=suitability,
        financial_objective_score=financial,
        liquidity_score=liquidity,
        total_score=0.5,
    )


def _budgeting_evaluations():
    # "increase_monthly_savings" is the clear winner on every axis.
    return [
        _evaluation("maintain_current_budget", goal_alignment=0.2),
        _evaluation("reduce_discretionary_spending", goal_alignment=0.3),
        _evaluation("increase_monthly_savings", goal_alignment=0.9),
        _evaluation("reduce_savings_target", goal_alignment=0.1),
    ]


def _artifact(status, evaluations, **overrides):
    kwargs = dict(
        status=status,
        scenario_id="S000001",
        scenario_type=ScenarioType.BUDGETING,
        configuration=ConfigurationName.FULL_COPILOT,
        execution_metadata=EXECUTION_METADATA,
        candidate_evaluations=evaluations,
    )
    kwargs.update(overrides)
    return CopilotDecisionArtifact(**kwargs)


def test_decided_case_reproduces_when_recorded_winner_matches_replay():
    artifact = _artifact(
        DecisionStatus.DECISION, _budgeting_evaluations(), selected_candidate_id="increase_monthly_savings"
    )
    case = check(artifact)
    assert case.reproduced is True
    assert case.recorded_winner == case.replayed_winner == "increase_monthly_savings"


def test_decided_case_fails_to_reproduce_when_recorded_winner_is_tampered():
    # Same evaluations, but the artifact claims a different winner was
    # selected than what rank() actually produces from them.
    artifact = _artifact(
        DecisionStatus.DECISION, _budgeting_evaluations(), selected_candidate_id="maintain_current_budget"
    )
    case = check(artifact)
    assert case.reproduced is False
    assert case.recorded_winner == "maintain_current_budget"
    assert case.replayed_winner == "increase_monthly_savings"


def test_abstention_has_nothing_to_reproduce():
    artifact = _artifact(DecisionStatus.ABSTENTION, [], abstention_reason="MISSING_REQUIRED_INFORMATION")
    assert check(artifact) is None


def test_error_has_nothing_to_reproduce():
    artifact = _artifact(DecisionStatus.ERROR, [], error_detail="bad input")
    assert check(artifact) is None


def test_summarize_zero_denominator_is_none_not_zero():
    result = summarize([])
    assert result["total"] == 0
    assert result["reproducibility_rate"] is None


def test_summarize_reports_rate_and_non_reproducing_ids():
    reproduced = check(
        _artifact(DecisionStatus.DECISION, _budgeting_evaluations(), selected_candidate_id="increase_monthly_savings")
    )
    tampered = check(
        _artifact(
            DecisionStatus.DECISION,
            _budgeting_evaluations(),
            scenario_id="S000002",
            selected_candidate_id="maintain_current_budget",
        )
    )
    result = summarize([reproduced, tampered])
    assert result["total"] == 2
    assert result["reproducibility_rate"] == {"numerator": 1, "denominator": 2, "rate": 0.5}
    assert result["non_reproducing_scenario_ids"] == ["S000002"]
