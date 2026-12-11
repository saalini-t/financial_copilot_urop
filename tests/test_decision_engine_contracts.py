"""Stage A tests: typed contracts only. No candidate generation, scoring,
constraint, ranking, confidence, or abstention logic exists yet to test --
these tests verify the *contracts* themselves: validity, invalidity, and the
architectural independence guarantee (no oracle import anywhere under
src/decision_engine/).
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.decision_engine.contracts import (
    CopilotCandidateContext,
    CopilotDecisionArtifact,
    DecisionStatus,
)
from src.models.candidate import CandidateEvaluation
from src.models.experiment import ConfigurationName, ExecutionMetadata
from src.models.scenario import ScenarioType

REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def execution_metadata():
    return ExecutionMetadata(configuration=ConfigurationName.FULL_COPILOT)


def _base_kwargs(execution_metadata, **overrides):
    kwargs = dict(
        scenario_id="S000001",
        scenario_type=ScenarioType.BUDGETING,
        configuration=ConfigurationName.FULL_COPILOT,
        execution_metadata=execution_metadata,
    )
    kwargs.update(overrides)
    return kwargs


# ---------------------------------------------------------------------------
# Valid construction per status
# ---------------------------------------------------------------------------

def test_valid_decision_status(execution_metadata):
    artifact = CopilotDecisionArtifact(
        status=DecisionStatus.DECISION,
        selected_candidate_id="increase_monthly_savings",
        **_base_kwargs(execution_metadata),
    )
    assert artifact.status == DecisionStatus.DECISION
    assert artifact.selected_candidate_id == "increase_monthly_savings"


def test_valid_abstention_status(execution_metadata):
    artifact = CopilotDecisionArtifact(
        status=DecisionStatus.ABSTENTION,
        abstention_reason="MISSING_REQUIRED_INFORMATION",
        **_base_kwargs(execution_metadata),
    )
    assert artifact.status == DecisionStatus.ABSTENTION
    assert artifact.selected_candidate_id is None


def test_valid_error_status(execution_metadata):
    artifact = CopilotDecisionArtifact(
        status=DecisionStatus.ERROR,
        error_detail="tool call raised ZeroDivisionError",
        **_base_kwargs(execution_metadata),
    )
    assert artifact.status == DecisionStatus.ERROR
    assert artifact.selected_candidate_id is None


# ---------------------------------------------------------------------------
# Invalid / conflated status combinations -- each must raise
# ---------------------------------------------------------------------------

def test_decision_status_requires_selected_candidate_id(execution_metadata):
    with pytest.raises(ValidationError, match="selected_candidate_id is required"):
        CopilotDecisionArtifact(status=DecisionStatus.DECISION, **_base_kwargs(execution_metadata))


def test_decision_status_rejects_abstention_reason(execution_metadata):
    with pytest.raises(ValidationError, match="must be None when status == DECISION"):
        CopilotDecisionArtifact(
            status=DecisionStatus.DECISION,
            selected_candidate_id="increase_monthly_savings",
            abstention_reason="OTHER",
            **_base_kwargs(execution_metadata),
        )


def test_abstention_status_requires_abstention_reason(execution_metadata):
    with pytest.raises(ValidationError, match="abstention_reason is required"):
        CopilotDecisionArtifact(status=DecisionStatus.ABSTENTION, **_base_kwargs(execution_metadata))


def test_abstention_status_rejects_selected_candidate_id(execution_metadata):
    with pytest.raises(ValidationError, match="must be None when status == ABSTENTION"):
        CopilotDecisionArtifact(
            status=DecisionStatus.ABSTENTION,
            selected_candidate_id="increase_monthly_savings",
            abstention_reason="OTHER",
            **_base_kwargs(execution_metadata),
        )


def test_error_status_requires_error_detail(execution_metadata):
    with pytest.raises(ValidationError, match="error_detail is required"):
        CopilotDecisionArtifact(status=DecisionStatus.ERROR, **_base_kwargs(execution_metadata))


def test_error_status_rejects_abstention_reason(execution_metadata):
    with pytest.raises(ValidationError, match="must be None when status == ERROR"):
        CopilotDecisionArtifact(
            status=DecisionStatus.ERROR,
            error_detail="boom",
            abstention_reason="OTHER",
            **_base_kwargs(execution_metadata),
        )


# ---------------------------------------------------------------------------
# Composition with existing frozen models (not duplication)
# ---------------------------------------------------------------------------

def test_candidate_evaluations_reuses_the_frozen_model(execution_metadata):
    evaluation = CandidateEvaluation(
        candidate_id="increase_monthly_savings",
        feasible=True,
        goal_alignment_score=0.8,
        suitability_score=0.7,
        financial_objective_score=0.6,
        liquidity_score=0.5,
        total_score=0.7,
    )
    artifact = CopilotDecisionArtifact(
        status=DecisionStatus.DECISION,
        selected_candidate_id="increase_monthly_savings",
        candidate_evaluations=[evaluation],
        **_base_kwargs(execution_metadata),
    )
    assert artifact.candidate_evaluations[0].candidate_id == "increase_monthly_savings"


def test_candidate_context_is_additive_not_duplicative():
    ctx = CopilotCandidateContext(candidate_id="increase_monthly_savings", description="Save more each month")
    # Only the fields Phase A2 asked for beyond identity/score exist -- no
    # candidate_id/scenario_type/score duplication of Candidate/CandidateEvaluation.
    assert set(type(ctx).model_fields.keys()) == {
        "candidate_id", "description", "financial_amount", "currency",
        "preconditions", "relevant_profile_fields", "evidence_references", "provenance",
    }


# ---------------------------------------------------------------------------
# Architectural independence: no oracle import anywhere under decision_engine/
# ---------------------------------------------------------------------------

def test_no_oracle_import_anywhere_in_decision_engine():
    decision_engine_dir = REPO_ROOT / "src" / "decision_engine"
    py_files = list(decision_engine_dir.rglob("*.py"))
    assert py_files, "expected at least one file under src/decision_engine/"
    for path in py_files:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("src.decision"), (
                        f"{path} imports {alias.name} -- src/decision_engine/ must never import src/decision/"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith("src.decision") or node.module.startswith("src.decision_engine"), (
                    f"{path} imports from {node.module} -- src/decision_engine/ must never import src/decision/"
                )
