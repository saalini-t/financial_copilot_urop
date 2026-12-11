"""Stage D tests: derived profile features -- correct values (cross-checked
against src.decision_engine.tools directly, confirming reuse rather than a
silently-diverged reimplementation), missing-prerequisite behavior, zero-
denominator behavior (via the reused tools' own guards), and determinism.
"""

from __future__ import annotations

from src.decision_engine.tools.cash_flow import net_cash_flow, savings_rate
from src.decision_engine.tools.liquidity import emergency_fund_months
from src.models.user import FinancialLiteracy, Loan, LoanType, RiskTolerance, User
from src.personalization.features import FEATURE_PREREQUISITES, compute_features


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


# --- full-scope computation matches the reused tool functions exactly -----

def test_full_scope_computes_every_feature():
    user = _user()
    features = compute_features(user)
    assert features.unavailable == {}
    assert features.net_cash_flow == net_cash_flow(user)
    assert features.savings_rate == savings_rate(user)
    assert features.has_loans is True
    assert features.max_loan_apr == 0.15


def test_feature_values_match_the_underlying_tool_exactly():
    # Confirms reuse, not a parallel reimplementation that could silently
    # diverge from src.decision_engine.tools.
    user = _user(savings=90000.0, monthly_expenses=30000.0)
    features = compute_features(user)
    assert features.emergency_fund_months == emergency_fund_months(user)


# --- missing-prerequisite behavior -----------------------------------------

def test_excluding_a_prerequisite_field_marks_the_feature_unavailable():
    user = _user()
    scope = frozenset({"monthly_income", "monthly_expenses"})  # no savings, no loans, etc.
    features = compute_features(user, included_fields=scope)

    assert features.net_cash_flow is not None  # prerequisites satisfied
    assert features.emergency_fund_months is None
    assert "emergency_fund_months" in features.unavailable
    assert "savings" in features.unavailable["emergency_fund_months"]


def test_unavailable_feature_is_none_not_a_fabricated_default():
    user = _user()
    features = compute_features(user, included_fields=frozenset())  # nothing in scope
    for name in FEATURE_PREREQUISITES:
        assert getattr(features, name) is None
    assert set(features.unavailable.keys()) == set(FEATURE_PREREQUISITES.keys())


def test_debt_features_require_loans_field_specifically():
    user = _user()
    scope = frozenset({"monthly_income"})  # loans excluded
    features = compute_features(user, included_fields=scope)
    assert features.has_loans is None
    assert features.max_loan_apr is None
    assert features.debt_to_annual_income_ratio is None


def test_retirement_feature_requires_every_one_of_its_six_prerequisites():
    user = _user()
    almost_everything = frozenset(
        {"financial_goals", "monthly_income", "monthly_expenses", "savings", "risk_tolerance"}
    )  # missing investment_horizon_years
    features = compute_features(user, included_fields=almost_everything)
    assert features.retirement_on_track_ratio is None
    assert "investment_horizon_years" in features.unavailable["retirement_on_track_ratio"]


# --- zero-denominator behavior (delegated to, and already guarded by, tools) ---

def test_zero_expense_user_has_infinite_emergency_fund_months_not_an_error():
    user = _user(monthly_expenses=0.0, liabilities=0.0, loans=[])
    features = compute_features(user)
    assert features.emergency_fund_months == float("inf")


def test_zero_savings_user_has_zero_liquidity_headroom_not_an_error():
    user = _user(savings=0.0, assets=10000.0, liquidity_requirements=0.0)
    features = compute_features(user)
    assert features.liquidity_headroom == 0.0


# --- determinism / no fabricated inputs ------------------------------------

def test_computation_is_deterministic():
    user = _user()
    first = compute_features(user)
    second = compute_features(user)
    assert first.model_dump() == second.model_dump()


def test_every_computed_value_traces_to_a_real_profile_field_change():
    low_income = _user(monthly_income=30000.0)
    high_income = _user(monthly_income=80000.0)
    assert compute_features(low_income).savings_rate != compute_features(high_income).savings_rate
