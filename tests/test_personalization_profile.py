"""Stage D tests: profile validation and normalization against the real
User schema -- missing/invalid/unknown field detection, no silent
imputation, deterministic reordering-only normalization, and fingerprint
stability/sensitivity."""

from __future__ import annotations

import json
from pathlib import Path

from src.models.user import FinancialGoal, FinancialLiteracy, GoalType, Loan, LoanType, RiskTolerance, User
from src.personalization.profile import (
    PROFILE_DATA_FIELDS,
    normalize_profile,
    profile_fingerprint,
    validate_profile,
)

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


def _user_dict(**overrides) -> dict:
    return json.loads(_user(**overrides).model_dump_json())


# --- validate_profile ------------------------------------------------------

def test_valid_profile_dict_validates():
    result = validate_profile(_user_dict())
    assert result.valid is True
    assert result.profile is not None
    assert result.missing_fields == []
    assert result.invalid_fields == []


def test_real_synthetic_dataset_profiles_all_validate():
    users_path = REPO_ROOT / "data" / "synthetic" / "users.json"
    raw_users = json.loads(users_path.read_text())["users"]
    for raw in raw_users:
        result = validate_profile(raw)
        assert result.valid, (raw.get("user_id"), result.error_detail)


def test_missing_required_field_is_reported_not_imputed():
    data = _user_dict()
    del data["monthly_expenses"]
    result = validate_profile(data)
    assert result.valid is False
    assert result.profile is None
    assert "monthly_expenses" in result.missing_fields


def test_absent_loans_and_goals_are_not_reported_as_missing():
    # loans/financial_goals default to [] -- a meaningful "none", not a
    # missing-value error.
    data = _user_dict(loans=[], financial_goals=[])
    del data["loans"]
    del data["financial_goals"]
    result = validate_profile(data)
    assert result.valid is True
    assert result.missing_fields == []
    assert result.profile.loans == []


def test_invalid_type_is_reported_as_invalid_not_missing():
    data = _user_dict()
    data["age"] = "not a number"
    result = validate_profile(data)
    assert result.valid is False
    assert "age" in result.invalid_fields
    assert "age" not in result.missing_fields


def test_out_of_range_value_is_reported_as_invalid():
    data = _user_dict()
    data["age"] = 150
    result = validate_profile(data)
    assert result.valid is False
    assert "age" in result.invalid_fields


def test_cross_field_violation_is_reported_as_invalid():
    data = _user_dict(savings=100000.0, assets=150000.0)
    data["assets"] = 1000.0  # now < savings, violates the frozen cross-field validator
    result = validate_profile(data)
    assert result.valid is False
    assert result.error_detail is not None


def test_unknown_field_is_reported_but_does_not_invalidate():
    data = _user_dict()
    data["favorite_color"] = "blue"
    result = validate_profile(data)
    assert result.valid is True
    assert "favorite_color" in result.unknown_fields


def test_computed_field_in_serialized_input_is_not_flagged_unknown():
    # model_dump_json() includes the computed field loan_interest_rates --
    # it must not be reported as "unknown".
    data = _user_dict()
    assert "loan_interest_rates" in data
    result = validate_profile(data)
    assert "loan_interest_rates" not in result.unknown_fields


def test_non_dict_input_is_reported_not_raised():
    result = validate_profile("not a dict")  # type: ignore[arg-type]
    assert result.valid is False
    assert "dict" in result.error_detail


def test_zero_values_are_valid_where_the_schema_permits():
    data = _user_dict(monthly_expenses=0.0, liabilities=0.0, loans=[])
    result = validate_profile(data)
    assert result.valid is True
    assert result.profile.monthly_expenses == 0.0


# --- normalize_profile -----------------------------------------------------

def test_normalize_reorders_loans_deterministically_regardless_of_input_order():
    loan_a = Loan(loan_type=LoanType.PERSONAL, balance=10000.0, interest_rate=0.15)
    loan_b = Loan(loan_type=LoanType.VEHICLE, balance=5000.0, interest_rate=0.10)
    user_ab = _user(loans=[loan_a, loan_b], liabilities=15000.0)
    user_ba = _user(loans=[loan_b, loan_a], liabilities=15000.0)

    normalized_ab = normalize_profile(user_ab)
    normalized_ba = normalize_profile(user_ba)
    assert normalized_ab.loans == normalized_ba.loans


def test_normalize_does_not_change_any_value():
    user = _user()
    normalized = normalize_profile(user)
    assert normalized.monthly_income == user.monthly_income
    assert normalized.savings == user.savings
    assert set(l.balance for l in normalized.loans) == set(l.balance for l in user.loans)


def test_normalize_reorders_financial_goals_too():
    goal_a = FinancialGoal(goal_type=GoalType.RETIREMENT, target_amount=1_000_000.0)
    goal_b = FinancialGoal(goal_type=GoalType.EDUCATION, target_amount=200_000.0)
    user_ab = _user(financial_goals=[goal_a, goal_b])
    user_ba = _user(financial_goals=[goal_b, goal_a])
    assert normalize_profile(user_ab).financial_goals == normalize_profile(user_ba).financial_goals


# --- profile_fingerprint ----------------------------------------------------

def test_fingerprint_is_stable_for_identical_profiles():
    user = _user()
    assert profile_fingerprint(user) == profile_fingerprint(_user())


def test_fingerprint_is_order_independent():
    loan_a = Loan(loan_type=LoanType.PERSONAL, balance=10000.0, interest_rate=0.15)
    loan_b = Loan(loan_type=LoanType.VEHICLE, balance=5000.0, interest_rate=0.10)
    user_ab = _user(loans=[loan_a, loan_b], liabilities=15000.0)
    user_ba = _user(loans=[loan_b, loan_a], liabilities=15000.0)
    assert profile_fingerprint(user_ab) == profile_fingerprint(user_ba)


def test_fingerprint_changes_when_a_value_changes():
    user_a = _user(monthly_income=50000.0)
    user_b = _user(monthly_income=60000.0)
    assert profile_fingerprint(user_a) != profile_fingerprint(user_b)


def test_profile_data_fields_excludes_the_identifier_field():
    assert "user_id" not in PROFILE_DATA_FIELDS
    assert "monthly_income" in PROFILE_DATA_FIELDS
