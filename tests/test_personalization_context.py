"""Stage D tests: personalization context assembly -- full and partial
profiles, field-level availability partitioning, serialization stability,
reproducibility, and isolation from retrieval evidence."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.models.user import FinancialLiteracy, Loan, LoanType, RiskTolerance, User
from src.personalization.context import PersonalizationContext, ProfileFieldScope, assemble_profile_context
from src.personalization.profile import PROFILE_DATA_FIELDS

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


def _strip_timestamp(dump: dict) -> dict:
    dump = dict(dump)
    dump.pop("assembled_at", None)
    return dump


# --- ProfileFieldScope ------------------------------------------------------

def test_full_scope_includes_every_profile_data_field():
    scope = ProfileFieldScope.full()
    assert scope.included_fields == PROFILE_DATA_FIELDS


def test_scope_rejects_an_unknown_field_name():
    with pytest.raises(ValidationError, match="unknown profile field"):
        ProfileFieldScope(included_fields=frozenset({"not_a_real_field"}))


def test_scope_rejects_the_identifier_field_itself():
    with pytest.raises(ValidationError, match="unknown profile field"):
        ProfileFieldScope(included_fields=frozenset({"user_id"}))


# --- assembly from a valid, full profile -----------------------------------

def test_assembly_from_a_full_profile_includes_every_field():
    ctx = assemble_profile_context(_user())
    assert set(ctx.included_profile_fields.keys()) == PROFILE_DATA_FIELDS
    assert ctx.excluded_profile_fields == []
    assert ctx.derived_features.unavailable == {}


def test_profile_id_is_the_users_own_identifier():
    ctx = assemble_profile_context(_user(user_id="U000042"))
    assert ctx.profile_id == "U000042"


def test_profile_id_is_not_itself_in_included_or_excluded_fields():
    ctx = assemble_profile_context(_user())
    assert "user_id" not in ctx.included_profile_fields
    assert "user_id" not in ctx.excluded_profile_fields


# --- assembly with a partial/narrow scope -----------------------------------

def test_assembly_with_a_narrow_scope_excludes_the_rest():
    scope = ProfileFieldScope(included_fields=frozenset({"monthly_income", "monthly_expenses"}))
    ctx = assemble_profile_context(_user(), scope=scope)
    assert set(ctx.included_profile_fields.keys()) == {"monthly_income", "monthly_expenses"}
    assert set(ctx.excluded_profile_fields) == PROFILE_DATA_FIELDS - {"monthly_income", "monthly_expenses"}


def test_narrow_scope_omits_dependent_features_explicitly():
    scope = ProfileFieldScope(included_fields=frozenset({"monthly_income", "monthly_expenses"}))
    ctx = assemble_profile_context(_user(), scope=scope)
    assert ctx.derived_features.savings_rate is not None  # satisfied
    assert ctx.derived_features.liquidity_headroom is None  # needs savings/liquidity_requirements
    assert "liquidity_headroom" in ctx.derived_features.unavailable


def test_empty_scope_still_partitions_completely():
    scope = ProfileFieldScope(included_fields=frozenset())
    ctx = assemble_profile_context(_user(), scope=scope)
    assert ctx.included_profile_fields == {}
    assert set(ctx.excluded_profile_fields) == PROFILE_DATA_FIELDS


# --- PersonalizationContext's own partition invariant -----------------------

def test_context_rejects_a_field_in_both_included_and_excluded():
    with pytest.raises(ValidationError, match="both included and excluded"):
        PersonalizationContext(
            profile_id="U000001",
            included_profile_fields={"monthly_income": 1},
            excluded_profile_fields=list(PROFILE_DATA_FIELDS),  # includes monthly_income too
            derived_features={},
            profile_fingerprint="abc",
        )


def test_context_rejects_a_field_missing_from_both():
    incomplete_excluded = sorted(PROFILE_DATA_FIELDS - {"monthly_income"})  # drop one, include nothing
    with pytest.raises(ValidationError, match="neither included nor excluded"):
        PersonalizationContext(
            profile_id="U000001",
            included_profile_fields={},
            excluded_profile_fields=incomplete_excluded,
            derived_features={},
            profile_fingerprint="abc",
        )


# --- serialization / reproducibility ----------------------------------------

def test_assembly_is_deterministic_for_identical_input():
    user = _user()
    a = assemble_profile_context(user)
    b = assemble_profile_context(user)
    assert _strip_timestamp(a.model_dump()) == _strip_timestamp(b.model_dump())
    assert a.profile_fingerprint == b.profile_fingerprint


def test_context_serializes_to_json_without_error():
    ctx = assemble_profile_context(_user())
    serialized = ctx.model_dump_json()
    assert json.loads(serialized)["profile_id"] == "U000001"


def test_real_synthetic_population_assembles_without_error():
    users_path = REPO_ROOT / "data" / "synthetic" / "users.json"
    raw_users = json.loads(users_path.read_text())["users"][:50]  # a representative slice
    for raw in raw_users:
        user = User(**raw)
        ctx = assemble_profile_context(user)
        assert ctx.profile_id == user.user_id


# --- isolation from retrieval evidence and the oracle -----------------------

def test_context_has_no_retrieval_evidence_field():
    ctx = assemble_profile_context(_user())
    assert set(type(ctx).model_fields.keys()).isdisjoint({"evidence", "retrieved_evidence", "evidence_bundle"})


def test_dataset_provenance_is_caller_supplied_not_read_from_disk():
    ctx = assemble_profile_context(_user(), dataset_provenance={"dataset_version": "v1.0"})
    assert ctx.dataset_provenance == {"dataset_version": "v1.0"}
    ctx_default = assemble_profile_context(_user())
    assert ctx_default.dataset_provenance == {}
