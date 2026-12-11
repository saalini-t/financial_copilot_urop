"""Derived profile features.

Every feature below reuses an existing, already-tested, pure function from
`src.decision_engine.tools` -- nothing here reimplements a formula Stage B
already wrote. This also means every zero-denominator and division guard
is already handled at the source (see `src/decision_engine/tools/*.py`'s
own docstrings for each guard's documented fallback); this module adds no
new arithmetic of its own, only the feature-availability bookkeeping
Stage D's own scope (prerequisite tracking, missing-field behavior) asks
for.

A feature is "unavailable" exactly when one or more of its prerequisite
`User` fields were excluded from the scope passed to `compute_features`
(see `src.personalization.context.ProfileFieldScope`) -- never because the
underlying synthetic data is actually missing something (`User` has no
optional scalar fields; see `profile.py`'s module docstring). This
mechanism exists to support a deliberately reduced profile view (e.g. a
future PERSONALIZED_LITE context), not to model data quality problems that
do not occur in this dataset.

No feature here is a prediction, a recommendation, or a ranking input --
these are the same descriptive quantities `src.decision_engine.scoring`
already uses internally; nothing new is invented, and nothing here selects
a candidate or makes a decision.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from src.decision_engine.tools.cash_flow import expense_ratio, net_cash_flow, savings_rate
from src.decision_engine.tools.debt_to_income import debt_to_annual_income_ratio, has_loans, max_loan_apr
from src.decision_engine.tools.liquidity import emergency_fund_months, emergency_fund_target_months, liquidity_headroom
from src.decision_engine.tools.retirement_projection import on_track_ratio
from src.models.user import User

#: feature_name -> the User field names it reads. Documented once here so
#: "missing prerequisite" behavior is table-driven, not re-derived per call.
FEATURE_PREREQUISITES: dict[str, frozenset[str]] = {
    "net_cash_flow": frozenset({"monthly_income", "monthly_expenses"}),
    "savings_rate": frozenset({"monthly_income", "monthly_expenses"}),
    "expense_ratio": frozenset({"monthly_income", "monthly_expenses"}),
    "emergency_fund_months": frozenset({"savings", "monthly_expenses"}),
    "emergency_fund_target_months": frozenset({"emergency_fund_target", "monthly_expenses"}),
    "liquidity_headroom": frozenset({"savings", "liquidity_requirements"}),
    "has_loans": frozenset({"loans"}),
    "max_loan_apr": frozenset({"loans"}),
    "debt_to_annual_income_ratio": frozenset({"loans", "monthly_income"}),
    "retirement_on_track_ratio": frozenset(
        {"financial_goals", "monthly_income", "monthly_expenses", "savings", "risk_tolerance", "investment_horizon_years"}
    ),
}

_COMPUTE = {
    "net_cash_flow": net_cash_flow,
    "savings_rate": savings_rate,
    "expense_ratio": expense_ratio,
    "emergency_fund_months": emergency_fund_months,
    "emergency_fund_target_months": emergency_fund_target_months,
    "liquidity_headroom": liquidity_headroom,
    "has_loans": has_loans,
    "max_loan_apr": max_loan_apr,
    "debt_to_annual_income_ratio": debt_to_annual_income_ratio,
    "retirement_on_track_ratio": on_track_ratio,
}


class DerivedProfileFeatures(BaseModel):
    """Every field is `None` iff its prerequisites were out of scope --
    distinguish that explicitly from a genuine computed `0.0`/`False` by
    checking `unavailable`, never by checking for `None` alone (a feature
    can legitimately compute to a falsy value)."""

    net_cash_flow: float | None = None
    savings_rate: float | None = None
    expense_ratio: float | None = None
    emergency_fund_months: float | None = None
    emergency_fund_target_months: float | None = None
    liquidity_headroom: float | None = None
    has_loans: bool | None = None
    max_loan_apr: float | None = None
    debt_to_annual_income_ratio: float | None = None
    retirement_on_track_ratio: float | None = None
    unavailable: dict[str, str] = Field(default_factory=dict, description="feature_name -> why it was not computed")


def compute_features(user: User, included_fields: frozenset[str] | None = None) -> DerivedProfileFeatures:
    """`included_fields=None` means full access (every feature computed).
    Otherwise, a feature is computed only if every field in its
    `FEATURE_PREREQUISITES` entry is present in `included_fields`."""
    scope = included_fields if included_fields is not None else frozenset(User.model_fields.keys())

    values: dict[str, float | bool] = {}
    unavailable: dict[str, str] = {}
    for feature_name, prerequisites in FEATURE_PREREQUISITES.items():
        missing = sorted(prerequisites - scope)
        if missing:
            unavailable[feature_name] = f"missing prerequisite field(s): {missing}"
            continue
        values[feature_name] = _COMPUTE[feature_name](user)

    return DerivedProfileFeatures(**values, unavailable=unavailable)
