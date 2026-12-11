"""Stage B tests: candidate generation and scoring against the copilot's
own catalogue. Tests assert real sensitivity to profile fields, not just
that scoring runs -- a scoring function that ignores its inputs would still
pass a bare instantiation test, which is exactly what these are written to
catch.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.decision_engine.candidates import generate_candidates
from src.decision_engine.scoring import score_candidates
from src.models.candidate import CANDIDATE_CATALOGUE
from src.models.scenario import ScenarioType
from src.models.user import FinancialGoal, FinancialLiteracy, GoalType, Loan, LoanType, RiskTolerance, User

REPO_ROOT = Path(__file__).resolve().parent.parent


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


def test_generate_candidates_matches_the_frozen_catalogue():
    for scenario_type in ScenarioType:
        ids = [c.candidate_id for c in generate_candidates(scenario_type)]
        assert ids == CANDIDATE_CATALOGUE[scenario_type]


def test_every_candidate_in_the_catalogue_is_scored_in_catalogue_order():
    for scenario_type in ScenarioType:
        evaluations = score_candidates(_user(), scenario_type)
        assert [e.candidate_id for e in evaluations] == CANDIDATE_CATALOGUE[scenario_type]


def test_scores_stay_within_bounds_for_every_frozen_synthetic_user():
    # Regression guard: every score field is Field(ge=0, le=1) on the
    # frozen CandidateEvaluation schema, so this would raise ValidationError
    # (not merely assert false) if a formula ever produced an out-of-range
    # value -- exercised against the real 1000-user synthetic population.
    users_path = REPO_ROOT / "data" / "synthetic" / "users.json"
    all_users = [User(**u) for u in json.loads(users_path.read_text())["users"]]
    for scenario_type in ScenarioType:
        for user in all_users:
            score_candidates(user, scenario_type)  # raises on any out-of-range score


def test_scoring_is_deterministic_for_a_fixed_user():
    user = _user()
    first = score_candidates(user, ScenarioType.BUDGETING)
    second = score_candidates(user, ScenarioType.BUDGETING)
    assert [e.model_dump() for e in first] == [e.model_dump() for e in second]


def test_budgeting_scoring_responds_to_net_cash_flow():
    healthy = _user(monthly_income=50000.0, monthly_expenses=35000.0)  # 30% savings rate
    strained = _user(monthly_income=50000.0, monthly_expenses=49000.0)  # 2% savings rate

    def _score_for(user, candidate_id):
        return next(e for e in score_candidates(user, ScenarioType.BUDGETING) if e.candidate_id == candidate_id)

    assert _score_for(healthy, "increase_monthly_savings").goal_alignment_score > _score_for(
        strained, "increase_monthly_savings"
    ).goal_alignment_score
    assert _score_for(strained, "reduce_discretionary_spending").goal_alignment_score > _score_for(
        healthy, "reduce_discretionary_spending"
    ).goal_alignment_score


def test_debt_scoring_responds_to_loan_presence_and_apr():
    no_loans = _user(loans=[], liabilities=0.0)
    high_apr_loan = _user(loans=[Loan(loan_type=LoanType.PERSONAL, balance=20000.0, interest_rate=0.24)])

    def _score_for(user, candidate_id):
        return next(e for e in score_candidates(user, ScenarioType.DEBT_PRIORITIZATION) if e.candidate_id == candidate_id)

    assert _score_for(high_apr_loan, "repay_high_interest_debt").goal_alignment_score > _score_for(
        no_loans, "repay_high_interest_debt"
    ).goal_alignment_score


def test_emergency_fund_scoring_responds_to_current_coverage():
    short_coverage = _user(savings=10000.0, monthly_expenses=20000.0)  # 0.5 months
    full_coverage = _user(savings=200000.0, assets=250000.0, monthly_expenses=20000.0)  # 10 months

    def _score_for(user, candidate_id):
        return next(e for e in score_candidates(user, ScenarioType.EMERGENCY_FUND) if e.candidate_id == candidate_id)

    # build_to_3_months' suitability/goal_alignment are fixed properties of
    # the 3-month target level itself (mirroring src/decision's own
    # BUILD_TO_X design); only liquidity_score responds to the user's
    # actual current savings relative to that target.
    assert _score_for(short_coverage, "build_to_3_months").liquidity_score < _score_for(
        full_coverage, "build_to_3_months"
    ).liquidity_score


def test_investment_scoring_responds_to_risk_tolerance():
    low_risk = _user(risk_tolerance=RiskTolerance.LOW, investment_horizon_years=5)
    high_risk = _user(risk_tolerance=RiskTolerance.HIGH, investment_horizon_years=5)

    def _score_for(user, candidate_id):
        return next(e for e in score_candidates(user, ScenarioType.INVESTMENT_ALLOCATION) if e.candidate_id == candidate_id)

    assert _score_for(high_risk, "growth_allocation").goal_alignment_score > _score_for(
        low_risk, "growth_allocation"
    ).goal_alignment_score
    assert _score_for(low_risk, "conservative_allocation").goal_alignment_score > _score_for(
        high_risk, "conservative_allocation"
    ).goal_alignment_score


def test_retirement_scoring_responds_to_on_track_status():
    behind = _user(
        monthly_income=40000.0, monthly_expenses=39000.0, savings=5000.0, investment_horizon_years=5,
        financial_goals=[FinancialGoal(goal_type=GoalType.RETIREMENT, target_amount=20_000_000.0)],
    )
    on_track = _user(
        monthly_income=40000.0, monthly_expenses=39000.0, savings=5000.0, investment_horizon_years=5,
        financial_goals=[FinancialGoal(goal_type=GoalType.RETIREMENT, target_amount=1.0)],
    )

    def _score_for(user, candidate_id):
        return next(e for e in score_candidates(user, ScenarioType.RETIREMENT) if e.candidate_id == candidate_id)

    assert _score_for(behind, "increase_retirement_contribution").goal_alignment_score > _score_for(
        on_track, "increase_retirement_contribution"
    ).goal_alignment_score
    assert _score_for(on_track, "maintain_contribution").goal_alignment_score > _score_for(
        behind, "maintain_contribution"
    ).goal_alignment_score


def test_unscored_scenario_type_raises_key_error(monkeypatch):
    import src.decision_engine.scoring as scoring_module

    monkeypatch.setattr(scoring_module, "_SCORERS", {})
    with pytest.raises(KeyError):
        score_candidates(_user(), ScenarioType.BUDGETING)
