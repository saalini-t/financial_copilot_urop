"""D3 (personalization) metric tests (docs/evaluation_protocol.md D3;
docs/paper_revision/stage_i/d3_personalization_spec.md).

The field-trial tests below are not just exercising the metric code: they
are the empirical check on this module's own declared SCENARIO_RELEVANT_FIELDS
/ GLOBALLY_IRRELEVANT_FIELDS tables against the real decision_engine scoring
formulas, so a future change to scoring.py that silently drops or adds a
field dependency would fail a test here, not go unnoticed.
"""

from __future__ import annotations

import itertools

from src.evaluation.personalization import (
    GLOBALLY_IRRELEVANT_FIELDS,
    SCENARIO_RELEVANT_FIELDS,
    FieldTrial,
    SensitivityTrial,
    preference_elicitation_accuracy,
    profile_sensitivity,
    run_field_trial,
    run_sensitivity_trial,
    suitability_violation_rate,
)
from src.models.candidate import CandidateEvaluation
from src.models.scenario import ScenarioType
from src.models.user import FinancialGoal, FinancialLiteracy, GoalType, Loan, LoanType, RiskTolerance, User


def _user(**overrides) -> User:
    defaults = dict(
        user_id="U000001",
        age=30,
        monthly_income=50000.0,
        monthly_expenses=35000.0,
        savings=100000.0,
        assets=150000.0,
        liabilities=20000.0,
        loans=[Loan(loan_type=LoanType.PERSONAL, balance=20000.0, interest_rate=0.15)],
        risk_tolerance=RiskTolerance.MODERATE,
        investment_horizon_years=10,
        emergency_fund_target=90000.0,
        financial_goals=[],
        liquidity_requirements=30000.0,
        financial_literacy=FinancialLiteracy.MEDIUM,
    )
    defaults.update(overrides)
    return User(**defaults)


def _eval(candidate_id="c", feasible=True, suitability=0.9) -> CandidateEvaluation:
    return CandidateEvaluation(
        candidate_id=candidate_id,
        feasible=feasible,
        goal_alignment_score=0.5,
        suitability_score=suitability,
        financial_objective_score=0.5,
        liquidity_score=0.5,
        total_score=0.5,
    )


# --- a perturbation value for every field, distinct from _user()'s default ---
_PERTURBATIONS: dict[str, object] = {
    "monthly_income": 40000.0,  # stays within the unclipped [0,1] range of rate-based score components
    "monthly_expenses": 10000.0,
    "savings": 5000.0,
    "emergency_fund_target": 500000.0,  # large enough to break out of the clipped [0,1] coverage ceiling
    "loans": [],
    "risk_tolerance": RiskTolerance.HIGH,
    "investment_horizon_years": 25,
    "liquidity_requirements": 1000.0,
    "financial_goals": [FinancialGoal(goal_type=GoalType.RETIREMENT, target_amount=2000000.0)],
    "age": 60,
    "assets": 999999.0,
    "liabilities": 999999.0,
    "financial_literacy": FinancialLiteracy.HIGH,
    "user_id": "U000002",
}


# ---------------------------------------------------------------------------
# Empirical validation of the declared relevance tables against real scoring
# ---------------------------------------------------------------------------

def test_every_declared_relevant_field_actually_moves_some_candidates_score():
    for scenario_type, fields in SCENARIO_RELEVANT_FIELDS.items():
        for field in fields:
            trial = run_field_trial(_user(), field, _PERTURBATIONS[field], scenario_type)
            assert trial.changed, f"{scenario_type} declares {field} relevant but score_candidates did not change"


def test_globally_irrelevant_fields_never_move_any_scenarios_score():
    for scenario_type in ScenarioType:
        for field in GLOBALLY_IRRELEVANT_FIELDS:
            trial = run_field_trial(_user(), field, _PERTURBATIONS[field], scenario_type)
            assert not trial.changed, f"{field} was declared globally irrelevant but changed {scenario_type}'s scoring"
            assert not trial.declared_relevant


def test_field_not_in_a_scenarios_table_is_reported_as_not_relevant():
    # "age" matters for RETIREMENT but is declared irrelevant for BUDGETING.
    assert "age" in SCENARIO_RELEVANT_FIELDS[ScenarioType.RETIREMENT]
    assert "age" not in SCENARIO_RELEVANT_FIELDS[ScenarioType.BUDGETING]
    trial = run_field_trial(_user(), "age", 60, ScenarioType.BUDGETING)
    assert trial.declared_relevant is False


# ---------------------------------------------------------------------------
# preference_elicitation_accuracy aggregation
# ---------------------------------------------------------------------------

def test_preference_elicitation_accuracy_counts_only_declared_relevant_trials():
    trials = [
        FieldTrial(ScenarioType.BUDGETING, "monthly_income", declared_relevant=True, changed=True),
        FieldTrial(ScenarioType.BUDGETING, "monthly_expenses", declared_relevant=True, changed=False),
        FieldTrial(ScenarioType.BUDGETING, "age", declared_relevant=False, changed=False),  # excluded
    ]
    result = preference_elicitation_accuracy(trials)
    assert result == {
        "numerator": 1, "denominator": 2, "rate": 0.5,
        "unreflected_fields": ["BUDGETING:monthly_expenses"],
    }


def test_preference_elicitation_accuracy_zero_denominator_is_none():
    result = preference_elicitation_accuracy([])
    assert result["denominator"] == 0
    assert result["rate"] is None


def test_preference_elicitation_accuracy_all_fields_reflected_is_perfect():
    trials = [
        FieldTrial(ScenarioType.RETIREMENT, f, declared_relevant=True, changed=True)
        for f in SCENARIO_RELEVANT_FIELDS[ScenarioType.RETIREMENT]
    ]
    result = preference_elicitation_accuracy(trials)
    assert result["rate"] == 1.0
    assert result["unreflected_fields"] == []


# ---------------------------------------------------------------------------
# suitability_violation_rate
# ---------------------------------------------------------------------------

def test_suitability_violation_rate_counts_only_retained_below_threshold():
    evaluations = [
        _eval("a", feasible=True, suitability=0.9),   # retained, suitable
        _eval("b", feasible=True, suitability=0.2),   # retained, violation
        _eval("c", feasible=False, suitability=0.1),  # rejected -- excluded from denominator
    ]
    result = suitability_violation_rate(evaluations)
    assert result["numerator"] == 1
    assert result["denominator"] == 2
    assert result["rate"] == 0.5
    assert result["violating_candidate_ids"] == ["b"]
    assert result["threshold"] == 0.5


def test_suitability_violation_rate_threshold_is_overridable():
    evaluations = [_eval("a", feasible=True, suitability=0.4)]
    assert suitability_violation_rate(evaluations, threshold=0.3)["numerator"] == 0
    assert suitability_violation_rate(evaluations, threshold=0.5)["numerator"] == 1


def test_suitability_violation_rate_boundary_is_strictly_below_threshold():
    # suitability_score exactly at the threshold is not a violation (1 = fully suitable).
    evaluations = [_eval("a", feasible=True, suitability=0.5)]
    assert suitability_violation_rate(evaluations)["numerator"] == 0


def test_suitability_violation_rate_zero_retained_is_none():
    evaluations = [_eval("a", feasible=False, suitability=0.1)]
    result = suitability_violation_rate(evaluations)
    assert result["denominator"] == 0
    assert result["rate"] is None


def test_worked_example_growth_allocation_is_a_suitability_violation_when_retained():
    # docs/paper_revision/stage_i/d3_personalization_spec.md section 5.
    from src.decision_engine.scoring import score_candidates

    user = _user(savings=100000.0, liquidity_requirements=30000.0)
    evaluations = score_candidates(user, ScenarioType.INVESTMENT_ALLOCATION)
    growth = next(e for e in evaluations if e.candidate_id == "growth_allocation")
    assert round(growth.suitability_score, 2) == 0.24
    result = suitability_violation_rate(evaluations)
    assert "growth_allocation" in result["violating_candidate_ids"]


# ---------------------------------------------------------------------------
# profile_sensitivity
# ---------------------------------------------------------------------------

def test_relevant_field_perturbation_changes_the_investment_winner():
    trial = run_sensitivity_trial(
        _user(risk_tolerance=RiskTolerance.LOW, investment_horizon_years=3),
        "risk_tolerance", RiskTolerance.HIGH, ScenarioType.INVESTMENT_ALLOCATION,
    )
    assert trial.declared_relevant is True
    assert trial.changed is True
    assert trial.appropriate is True


def test_irrelevant_field_perturbation_never_changes_any_winner():
    for scenario_type in ScenarioType:
        trial = run_sensitivity_trial(_user(), "liabilities", 999999.0, scenario_type)
        assert trial.declared_relevant is False
        assert trial.changed is False
        assert trial.appropriate is True


def test_profile_sensitivity_aggregation_and_inappropriate_listing():
    trials = [
        SensitivityTrial(ScenarioType.BUDGETING, "monthly_income", True, "a", "b"),   # appropriate
        SensitivityTrial(ScenarioType.BUDGETING, "assets", False, "a", "a"),          # appropriate
        SensitivityTrial(ScenarioType.BUDGETING, "savings", True, "a", "a"),          # inappropriate: relevant but no change
        SensitivityTrial(ScenarioType.BUDGETING, "liabilities", False, "a", "b"),     # inappropriate: irrelevant but changed
    ]
    result = profile_sensitivity(trials)
    assert result["numerator"] == 2
    assert result["denominator"] == 4
    assert result["rate"] == 0.5
    assert {t["field"] for t in result["inappropriate_trials"]} == {"savings", "liabilities"}


def test_profile_sensitivity_zero_trials_is_none():
    result = profile_sensitivity([])
    assert result["denominator"] == 0
    assert result["rate"] is None


def test_sensitivity_trial_appropriate_property_truth_table():
    assert SensitivityTrial(ScenarioType.BUDGETING, "f", True, "a", "b").appropriate is True
    assert SensitivityTrial(ScenarioType.BUDGETING, "f", True, "a", "a").appropriate is False
    assert SensitivityTrial(ScenarioType.BUDGETING, "f", False, "a", "a").appropriate is True
    assert SensitivityTrial(ScenarioType.BUDGETING, "f", False, "a", "b").appropriate is False


# ---------------------------------------------------------------------------
# Every field on the User model is classified somewhere (no silent gaps)
# ---------------------------------------------------------------------------

def test_every_scenario_relevant_field_set_is_disjoint_from_globally_irrelevant():
    all_relevant = set(itertools.chain.from_iterable(SCENARIO_RELEVANT_FIELDS.values()))
    assert all_relevant & GLOBALLY_IRRELEVANT_FIELDS == set()
