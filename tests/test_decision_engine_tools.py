"""Stage B tests: the deterministic financial-tool primitives scoring.py
depends on. Each test exercises real arithmetic against a constructed
User, not just that the function runs."""

from __future__ import annotations

from src.decision_engine.tools.cash_flow import expense_ratio, net_cash_flow, savings_rate
from src.decision_engine.tools.debt_to_income import (
    debt_to_annual_income_ratio,
    has_loans,
    max_loan_apr,
    total_loan_balance,
)
from src.decision_engine.tools.liquidity import (
    emergency_fund_months,
    emergency_fund_target_months,
    liquidity_headroom,
)
from src.decision_engine.tools.retirement_projection import (
    on_track_ratio,
    projected_retirement_value,
    retirement_goal_target,
)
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


def test_net_cash_flow_and_savings_rate():
    user = _user(monthly_income=50000.0, monthly_expenses=35000.0)
    assert net_cash_flow(user) == 15000.0
    assert savings_rate(user) == 0.3
    assert expense_ratio(user) == 0.7


def test_emergency_fund_months_with_zero_expenses_returns_infinity():
    user = _user(monthly_expenses=0.0)
    assert emergency_fund_months(user) == float("inf")


def test_emergency_fund_months_ordinary_case():
    user = _user(savings=90000.0, monthly_expenses=30000.0)
    assert emergency_fund_months(user) == 3.0


def test_emergency_fund_target_months_zero_expenses_fallback():
    user = _user(monthly_expenses=0.0)
    assert emergency_fund_target_months(user) == 3.0


def test_liquidity_headroom_bounds():
    full_headroom = _user(savings=100000.0, liquidity_requirements=0.0)
    assert liquidity_headroom(full_headroom) == 1.0
    no_headroom = _user(savings=10000.0, liquidity_requirements=20000.0)
    assert liquidity_headroom(no_headroom) == 0.0
    zero_savings = _user(savings=0.0, liquidity_requirements=0.0)
    assert liquidity_headroom(zero_savings) == 0.0


def test_debt_metrics_with_loans():
    user = _user(loans=[
        Loan(loan_type=LoanType.PERSONAL, balance=10000.0, interest_rate=0.18),
        Loan(loan_type=LoanType.VEHICLE, balance=5000.0, interest_rate=0.10),
    ])
    assert has_loans(user) is True
    assert total_loan_balance(user) == 15000.0
    assert max_loan_apr(user) == 0.18
    assert debt_to_annual_income_ratio(user) == 15000.0 / (user.monthly_income * 12)


def test_debt_metrics_with_no_loans():
    user = _user(loans=[], liabilities=0.0)
    assert has_loans(user) is False
    assert total_loan_balance(user) == 0.0
    assert max_loan_apr(user) == 0.0


def test_retirement_goal_target_uses_explicit_goal_when_present():
    user = _user(financial_goals=[FinancialGoal(goal_type=GoalType.RETIREMENT, target_amount=5_000_000.0)])
    assert retirement_goal_target(user) == 5_000_000.0


def test_retirement_goal_target_fallback_is_ten_times_annual_income():
    user = _user(monthly_income=40000.0, financial_goals=[])
    assert retirement_goal_target(user) == 40000.0 * 12 * 10


def test_projected_retirement_value_grows_with_positive_cash_flow():
    low_savings = _user(savings=10000.0, monthly_income=50000.0, monthly_expenses=35000.0, investment_horizon_years=5)
    higher_contribution = _user(savings=10000.0, monthly_income=50000.0, monthly_expenses=20000.0, investment_horizon_years=5)
    assert projected_retirement_value(higher_contribution) > projected_retirement_value(low_savings)


def test_on_track_ratio_is_one_when_target_is_zero():
    # retirement_goal_target can't actually be 0 given the schema (gt=0 income,
    # ge=0 target_amount with a >0 fallback), but the guard is tested directly
    # via a goal with target_amount=0.
    user = _user(financial_goals=[FinancialGoal(goal_type=GoalType.RETIREMENT, target_amount=0.0)])
    assert on_track_ratio(user) == 1.0
