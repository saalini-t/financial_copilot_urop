"""Retirement-goal target and future-value projection.

`ASSUMED_ANNUAL_RETURN` mirrors the documented conceptual assumption already
used in `src/decision/candidate_evaluator.py` (a synthetic-benchmark
modeling choice, not financial advice, not sourced from market data) --
independently reimplemented here, not imported, per Stage A, Decision 1.
"""

from src.decision_engine.tools.cash_flow import net_cash_flow
from src.models.user import GoalType, RiskTolerance, User

ASSUMED_ANNUAL_RETURN = {
    RiskTolerance.LOW: 0.04,
    RiskTolerance.MODERATE: 0.07,
    RiskTolerance.HIGH: 0.10,
}
RETIREMENT_TARGET_FALLBACK_MULTIPLE = 10  # documented fallback multiple of annual income, when no explicit RETIREMENT goal exists


def retirement_goal_target(user: User) -> float:
    goal = next((g for g in user.financial_goals if g.goal_type == GoalType.RETIREMENT), None)
    if goal is not None:
        return goal.target_amount
    return user.monthly_income * 12 * RETIREMENT_TARGET_FALLBACK_MULTIPLE


def projected_retirement_value(user: User) -> float:
    """Current savings compounded, plus the future value of an annuity of
    positive net cash flow, both over `investment_horizon_years` at a return
    rate assumed from `risk_tolerance`."""
    r = ASSUMED_ANNUAL_RETURN[user.risk_tolerance]
    n = user.investment_horizon_years
    annual_contribution = max(net_cash_flow(user), 0.0) * 12
    fv_principal = user.savings * (1 + r) ** n
    fv_contributions = annual_contribution * (((1 + r) ** n - 1) / r if r > 0 else n)
    return fv_principal + fv_contributions


def on_track_ratio(user: User) -> float:
    target = retirement_goal_target(user)
    if target <= 0:
        return 1.0
    return projected_retirement_value(user) / target
