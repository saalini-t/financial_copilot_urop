"""Stage E acceptance tests for src/decision_engine/abstention.py
(docs/full_copilot_implementation_spec.md section 8.7). Software tests only --
not evidence of financial validity."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.decision_engine import abstention
from src.decision_engine.abstention import FALLBACK_CANDIDATES, decide, is_fallback_only
from src.decision_engine.contracts import DecisionStatus
from src.decision_engine.hard_constraints import apply_hard_constraints
from src.decision_engine.scoring import score_candidates
from src.models.artifacts import AuditArtifact
from src.models.candidate import CANDIDATE_CATALOGUE
from src.models.decision import Decision
from src.models.experiment import ConfigurationName, ExecutionMetadata
from src.models.scenario import ScenarioType
from src.models.user import FinancialLiteracy, Loan, LoanType, RiskTolerance, User

DEBT = ScenarioType.DEBT_PRIORITIZATION
INVEST = ScenarioType.INVESTMENT_ALLOCATION


def _user(**overrides) -> User:
    defaults = dict(
        user_id="U000001",
        age=30,
        monthly_income=50000.0,
        monthly_expenses=35000.0,
        savings=100000.0,
        assets=150000.0,
        liabilities=50000.0,
        loans=[Loan(loan_type=LoanType.PERSONAL, balance=40000.0, interest_rate=0.18)],
        risk_tolerance=RiskTolerance.MODERATE,
        investment_horizon_years=10,
        emergency_fund_target=90000.0,
        financial_goals=[],
        liquidity_requirements=30000.0,
        financial_literacy=FinancialLiteracy.MEDIUM,
    )
    defaults.update(overrides)
    return User(**defaults)


def _decide(scenario_type, user, configuration=ConfigurationName.FULL_COPILOT, **kwargs):
    """Score, constrain (FULL_COPILOT only), decide."""
    evaluations = score_candidates(user, scenario_type)
    records = []
    if configuration == ConfigurationName.FULL_COPILOT:
        evaluations, records = apply_hard_constraints(evaluations, user, scenario_type)
    kwargs.setdefault("evaluations", evaluations)
    return decide(
        scenario_id="S000001",
        scenario_type=scenario_type,
        configuration=configuration,
        execution_metadata=ExecutionMetadata(configuration=configuration),
        constraint_results=records,
        **kwargs,
    )


# A1 -- classification
def test_only_maintain_cash_is_a_fallback():
    assert FALLBACK_CANDIDATES == {"maintain_cash"}
    catalogue = {c for ids in CANDIDATE_CATALOGUE.values() for c in ids}
    assert len(catalogue) == 23
    assert len(catalogue - FALLBACK_CANDIDATES) == 22
    assert "preserve_liquidity" in catalogue - FALLBACK_CANDIDATES


# A2 -- all five categories
@pytest.mark.parametrize("scenario_type", list(ScenarioType))
def test_substantive_winner_is_a_decision(scenario_type):
    result = _decide(scenario_type, _user())
    assert result.status == DecisionStatus.DECISION
    assert result.selected_candidate_id not in FALLBACK_CANDIDATES
    assert result.provenance == {"selected_is_fallback": False}
    assert result.confidence is None


# A3 -- debt threshold boundary
@pytest.mark.parametrize("savings", [0.0, 999.99, 1000.0])
def test_debt_with_savings_at_or_below_threshold_is_fallback_only(savings):
    result = _decide(DEBT, _user(savings=savings))
    assert result.status == DecisionStatus.ABSTENTION
    assert result.abstention_reason == "NO_VALID_CANDIDATE"
    assert result.provenance == {"abstention_detail": "FALLBACK_ONLY", "fallback_candidate_id": "maintain_cash"}
    assert result.selected_candidate_id is None
    assert sorted(result.rejected_candidate_ids) == sorted(set(CANDIDATE_CATALOGUE[DEBT]) - {"maintain_cash"})


def test_debt_just_above_threshold_is_a_decision():
    result = _decide(DEBT, _user(savings=1000.01))
    assert result.status == DecisionStatus.DECISION
    assert not is_fallback_only(result.candidate_evaluations)


# A4 / A5 -- the other four categories keep a substantive candidate under
# maximum rejection, and rejection alone never causes abstention
@pytest.mark.parametrize(
    "scenario_type, overrides",
    [
        (ScenarioType.BUDGETING, dict(monthly_expenses=60000.0)),
        (ScenarioType.EMERGENCY_FUND, dict(savings=500000.0, assets=500000.0)),
        (INVEST, dict(risk_tolerance=RiskTolerance.LOW, investment_horizon_years=1, loans=[])),
        (ScenarioType.RETIREMENT, dict(age=70, monthly_expenses=60000.0, savings=0.0, investment_horizon_years=1)),
        (DEBT, dict(loans=[])),
    ],
)
def test_ordinary_rejection_does_not_abstain(scenario_type, overrides):
    result = _decide(scenario_type, _user(**overrides))
    assert result.rejected_candidate_ids
    assert result.status == DecisionStatus.DECISION


# A6 -- fallback outranking a substantive candidate
def test_fallback_outranking_substantive_candidates_is_a_flagged_decision():
    user = _user(savings=2000.0, loans=[Loan(loan_type=LoanType.PERSONAL, balance=40000.0, interest_rate=0.12)])
    result = _decide(DEBT, user)
    assert result.status == DecisionStatus.DECISION
    assert result.selected_candidate_id == "maintain_cash"
    assert result.provenance == {"selected_is_fallback": True}
    assert any(e.feasible and e.candidate_id != "maintain_cash" for e in result.candidate_evaluations)


def test_preserve_liquidity_winning_is_an_ordinary_decision():
    result = _decide(INVEST, _user(loans=[], liquidity_requirements=100000.0))
    assert result.selected_candidate_id == "preserve_liquidity"
    assert result.provenance == {"selected_is_fallback": False}


# A9 -- confidence is unavailable, safely, in artifacts and audit records
def test_confidence_cannot_trigger_abstention():
    evaluations = [e.model_copy(update={"total_score": 0.0}) for e in score_candidates(_user(), ScenarioType.BUDGETING)]
    result = _decide(ScenarioType.BUDGETING, _user(), evaluations=evaluations)
    assert result.status == DecisionStatus.DECISION
    assert result.confidence is None
    assert "min_confidence" not in Path(abstention.__file__).read_text(encoding="utf-8").split('"""', 2)[2]


def test_audit_record_round_trips_unavailable_confidence():
    decision = Decision(decision_id="D-1", scenario_id="S000001", confidence=None, abstained=True)
    audit = AuditArtifact(final_decision=decision, configuration="full_copilot")
    assert AuditArtifact.model_validate_json(audit.model_dump_json()).final_decision.confidence is None


@pytest.mark.parametrize("fields", [{}, {"confidence": 1.5}, {"confidence": -0.1}])
def test_decision_confidence_must_still_be_stated_and_in_range(fields):
    with pytest.raises(ValidationError):
        Decision(decision_id="D-1", scenario_id="S000001", abstained=True, **fields)


# A10 -- ordering, errors, determinism
def test_invalid_input_is_an_error_even_if_information_is_also_missing():
    result = _decide(DEBT, _user(savings=0.0), invalid_fields=["savings"], missing_fields=["age"], evidence_available=False)
    assert result.status == DecisionStatus.ERROR
    assert result.abstention_reason is None
    assert "savings" in result.error_detail


def test_malformed_candidate_is_an_error():
    evaluations = score_candidates(_user(), DEBT)
    evaluations[0] = evaluations[0].model_copy(update={"candidate_id": "not_a_candidate"})
    assert _decide(DEBT, _user(), evaluations=evaluations).status == DecisionStatus.ERROR


@pytest.mark.parametrize("keep", [slice(0, 0), slice(3, 4), slice(0, 4)])
def test_incomplete_evaluation_list_is_an_error_not_fallback_only(keep):
    evaluations = score_candidates(_user(), DEBT)[keep]
    assert _decide(DEBT, _user(), evaluations=evaluations).status == DecisionStatus.ERROR


def test_duplicated_evaluation_is_an_error():
    evaluations = score_candidates(_user(), DEBT)
    assert _decide(DEBT, _user(), evaluations=evaluations + evaluations[:1]).status == DecisionStatus.ERROR


@pytest.mark.parametrize("evaluations", [[], None])
def test_missing_information_abstains_with_or_without_scores(evaluations):
    kwargs = {} if evaluations is None else {"evaluations": evaluations}
    result = _decide(DEBT, _user(savings=0.0), missing_fields=["interest_rate"], evidence_available=False, **kwargs)
    assert result.status == DecisionStatus.ABSTENTION
    assert result.abstention_reason == "MISSING_REQUIRED_INFORMATION"
    assert result.provenance == {"missing_fields": ["interest_rate"]}


def test_no_feasible_candidate_precedes_evidence_check():
    evaluations = [e.model_copy(update={"feasible": False}) for e in score_candidates(_user(), DEBT)]
    result = _decide(DEBT, _user(), evaluations=evaluations, evidence_available=False)
    assert result.abstention_reason == "NO_VALID_CANDIDATE"
    assert result.provenance == {"abstention_detail": "NO_FEASIBLE_CANDIDATE"}


def test_unresolved_tie_abstains(monkeypatch):
    from src.decision_engine.ranking import RankingAbstentionReason

    monkeypatch.setattr(abstention, "rank", lambda *a: (None, [], [], RankingAbstentionReason.UNRESOLVED_TIE))
    result = _decide(DEBT, _user())
    assert result.abstention_reason == "OTHER"
    assert result.provenance == {"abstention_detail": "UNRESOLVED_TIE"}


def test_missing_evidence_precedes_fallback_only():
    result = _decide(DEBT, _user(savings=0.0), evidence_available=False)
    assert result.abstention_reason == "EVIDENCE_UNAVAILABLE"
    assert "abstention_detail" not in result.provenance


@pytest.mark.parametrize("evidence_available", [True, None])
def test_available_or_unneeded_evidence_does_not_abstain(evidence_available):
    assert _decide(DEBT, _user(), evidence_available=evidence_available).status == DecisionStatus.DECISION


def test_same_input_same_artifact():
    a, b = (_decide(DEBT, _user(savings=0.0)).model_dump(exclude={"created_at"}) for _ in range(2))
    assert a == b


# A11 -- other configurations unchanged
@pytest.mark.parametrize(
    "configuration", [c for c in ConfigurationName if c != ConfigurationName.FULL_COPILOT]
)
def test_fallback_only_rule_applies_to_full_copilot_only(configuration):
    evaluations, _ = apply_hard_constraints(score_candidates(_user(savings=0.0), DEBT), _user(savings=0.0), DEBT)
    result = _decide(DEBT, _user(savings=0.0), configuration=configuration, evaluations=evaluations)
    assert result.status == DecisionStatus.DECISION
    assert result.provenance == {"selected_is_fallback": True}


def test_personalized_without_constraints_decides():
    result = _decide(DEBT, _user(savings=1000.0), configuration=ConfigurationName.PERSONALIZED)
    assert result.status == DecisionStatus.DECISION
    assert result.rejected_candidate_ids == []


# A12 -- independence from the reference policy
def test_abstention_imports_neither_reference_policy_nor_bridge():
    tree = ast.parse(Path(abstention.__file__).read_text(encoding="utf-8"))
    imported = [n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
    assert not [m for m in imported if m.startswith(("src.decision.", "src.evaluation")) or m == "src.decision"]
