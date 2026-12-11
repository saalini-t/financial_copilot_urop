"""Deterministic per-candidate scoring against the copilot's own catalogue
(`src.models.candidate.CANDIDATE_CATALOGUE`).

Every formula here is original: independently written for the copilot's own
candidate set (different, non-identical, from the oracle's catalogue -- see
`docs/catalogue_bridge_design.md`), not copied from
`src/decision/candidate_evaluator.py`. The *pattern* -- four independently
reported [0,1] components, documented assumption constants, deterministic
pure functions -- mirrors that module's documented style, which Stage A,
Decision 1 explicitly permits ("documented financial assumptions/conceptual
design patterns may be reused").

This module computes scores only. It never decides feasibility by itself:
every `CandidateEvaluation` returned here has `feasible=True` and
`hard_constraint_violations=[]` -- financial hard-constraint judgments are
applied, if at all, only by the separate, config-gated
`src.decision_engine.hard_constraints` module (Stage A, the constraint
decision). This keeps "candidate scoring" (always present, per PERSONALIZED's
definition) cleanly separate from "the experimental hard-constraint module"
(FULL_COPILOT-only).
"""

from src.decision_engine.tools.cash_flow import expense_ratio, net_cash_flow, savings_rate
from src.decision_engine.tools.debt_to_income import has_loans, max_loan_apr, total_loan_balance
from src.decision_engine.tools.liquidity import (
    emergency_fund_months,
    emergency_fund_target_months,
    liquidity_headroom,
)
from src.decision_engine.tools.retirement_projection import on_track_ratio, retirement_goal_target
from src.models.candidate import CANDIDATE_CATALOGUE, CandidateEvaluation
from src.models.scenario import ScenarioType
from src.models.user import RiskTolerance, User

# --- documented assumption constants (independently chosen for this catalogue) ---

HEALTHY_SAVINGS_RATE = 0.20
MAX_PLAUSIBLE_SAVINGS_RATE = 0.30
EXPENSE_RATIO_CONCERN_THRESHOLD = 0.70
EXPENSE_RATIO_CONCERN_SPAN = 0.30
HIGH_APR_CEILING = 0.25
EMERGENCY_FUND_MAX_TARGET_MONTHS = 6.0  # largest build_to_X_months target in this catalogue
GROWTH_REALIZATION_HORIZON_YEARS = 20.0
RETIREMENT_AGE_RISK_FLOOR = 40
RETIREMENT_AGE_RISK_SPAN = 30
RETIREMENT_HORIZON_EXTENSION_YEARS = 5.0
INVESTMENT_RISK_BASE = {RiskTolerance.LOW: 0.2, RiskTolerance.MODERATE: 0.5, RiskTolerance.HIGH: 0.8}
INVESTMENT_EQUITY_PCT = {
    "conservative_allocation": 0.2,
    "moderate_allocation": 0.5,
    "growth_allocation": 0.8,
}


def _clip01(x: float) -> float:
    return max(0.0, min(1.0, x))


def _total_score(goal: float, suitability: float, financial_objective: float, liquidity: float) -> float:
    """Confidence-only composite -- never used for ranking (CandidateEvaluation
    .total_score's own field description). Weighted toward goal_alignment,
    matching that dimension's Priority-2 standing in the ranking order."""
    return _clip01(0.35 * goal + 0.25 * (1 - suitability) + 0.25 * financial_objective + 0.15 * liquidity)


def _make(candidate_id: str, goal: float, suitability: float, financial_objective: float, liquidity: float) -> CandidateEvaluation:
    goal, suitability, financial_objective, liquidity = (
        _clip01(goal), _clip01(suitability), _clip01(financial_objective), _clip01(liquidity)
    )
    return CandidateEvaluation(
        candidate_id=candidate_id,
        feasible=True,
        hard_constraint_violations=[],
        goal_alignment_score=goal,
        suitability_score=suitability,
        financial_objective_score=financial_objective,
        liquidity_score=liquidity,
        total_score=_total_score(goal, suitability, financial_objective, liquidity),
        rejection_reasons=[],
    )


# --- BUDGETING ---------------------------------------------------------------

def _score_budgeting(user: User) -> dict[str, CandidateEvaluation]:
    rate = savings_rate(user)
    ratio = expense_ratio(user)
    ef_months = emergency_fund_months(user)
    ef_target = emergency_fund_target_months(user)
    coverage = _clip01(ef_months / ef_target) if ef_target > 0 else 1.0
    ncf = net_cash_flow(user)

    return {
        "increase_monthly_savings": _make(
            "increase_monthly_savings",
            goal=rate / HEALTHY_SAVINGS_RATE,
            suitability=(1 - coverage) * 0.5,
            financial_objective=ncf / (MAX_PLAUSIBLE_SAVINGS_RATE * user.monthly_income),
            liquidity=0.6,
        ),
        "maintain_current_budget": _make(
            "maintain_current_budget",
            goal=1 - abs(rate - HEALTHY_SAVINGS_RATE) / HEALTHY_SAVINGS_RATE,
            suitability=1 - coverage,
            financial_objective=0.3 * (rate / HEALTHY_SAVINGS_RATE),
            liquidity=0.5,
        ),
        "reduce_discretionary_spending": _make(
            "reduce_discretionary_spending",
            goal=(ratio - EXPENSE_RATIO_CONCERN_THRESHOLD) / EXPENSE_RATIO_CONCERN_SPAN,
            suitability=(1 - coverage) * 0.3,
            financial_objective=ratio - 0.5,
            liquidity=0.8,
        ),
        # reduce_savings_target has no oracle counterpart (docs/catalogue_bridge_design.md):
        # aligned only when expenses already consume most of income, leaving no
        # room to cut spending or save more -- a last-resort lever, not a default.
        "reduce_savings_target": _make(
            "reduce_savings_target",
            goal=(ratio - 0.85) / 0.15,
            suitability=0.2,
            financial_objective=(1 - ratio) * 0.3,
            liquidity=0.7,
        ),
    }


# --- DEBT_PRIORITIZATION -----------------------------------------------------

def _score_debt(user: User) -> dict[str, CandidateEvaluation]:
    max_apr = max_loan_apr(user)
    savings = user.savings
    balance = total_loan_balance(user)
    ef_months = emergency_fund_months(user)
    ef_target = emergency_fund_target_months(user)
    ef_gap = _clip01(1 - ef_months / ef_target) if ef_target > 0 else 0.0
    repay_liquidity = _clip01(1 - min(savings, balance) / savings) if savings > 0 else 0.0

    return {
        "repay_high_interest_debt": _make(
            "repay_high_interest_debt",
            goal=max_apr / HIGH_APR_CEILING,
            suitability=(1 - max_apr / HIGH_APR_CEILING) * 0.4,
            financial_objective=max_apr / HIGH_APR_CEILING,
            liquidity=repay_liquidity,
        ),
        # repay_low_interest_debt has no oracle counterpart: aligned only when
        # the existing debt isn't high-APR, so prioritizing it over other
        # options is a reasonable (if lower-urgency) choice.
        "repay_low_interest_debt": _make(
            "repay_low_interest_debt",
            goal=1 - max_apr / HIGH_APR_CEILING,
            suitability=(max_apr / HIGH_APR_CEILING) * 0.5,
            financial_objective=(1 - max_apr / HIGH_APR_CEILING) * 0.5,
            liquidity=repay_liquidity * 0.8,
        ),
        "split_between_debt_and_savings": _make(
            "split_between_debt_and_savings",
            goal=0.5,
            suitability=ef_gap * 0.5 + (1 - max_apr / HIGH_APR_CEILING) * 0.25,
            financial_objective=0.5,
            liquidity=0.5,
        ),
        # maintain_cash has no oracle counterpart: the "do neither" option,
        # aligned when the emergency buffer gap itself is the dominant concern.
        "maintain_cash": _make(
            "maintain_cash",
            goal=ef_gap,
            suitability=(1 - ef_gap) * 0.3,
            financial_objective=ef_gap * 0.3,
            liquidity=0.9,
        ),
        "invest_surplus": _make(
            "invest_surplus",
            goal=1 - max_apr / HIGH_APR_CEILING,
            suitability=ef_gap + (max_apr / HIGH_APR_CEILING) * 0.5,
            financial_objective=1 - max_apr / HIGH_APR_CEILING,
            liquidity=0.4,
        ),
    }


# --- EMERGENCY_FUND -----------------------------------------------------------

_EF_TARGETS = {"build_to_3_months": 3.0, "build_to_6_months": 6.0}


def _score_emergency_fund(user: User) -> dict[str, CandidateEvaluation]:
    ef_months = emergency_fund_months(user)
    target_months = emergency_fund_target_months(user)
    rate = savings_rate(user)
    scores: dict[str, CandidateEvaluation] = {}

    for candidate_id, threshold in _EF_TARGETS.items():
        scores[candidate_id] = _make(
            candidate_id,
            goal=1 - abs(threshold - target_months) / EMERGENCY_FUND_MAX_TARGET_MONTHS,
            suitability=1 - threshold / EMERGENCY_FUND_MAX_TARGET_MONTHS,
            financial_objective=1 - threshold / EMERGENCY_FUND_MAX_TARGET_MONTHS,
            liquidity=(user.savings / (threshold * user.monthly_expenses)) if user.monthly_expenses > 0 else 1.0,
        )

    scores["maintain_current_level"] = _make(
        "maintain_current_level",
        goal=1 - abs(ef_months - target_months) / EMERGENCY_FUND_MAX_TARGET_MONTHS
        if ef_months != float("inf")
        else 0.0,
        suitability=1 - min(ef_months, EMERGENCY_FUND_MAX_TARGET_MONTHS) / EMERGENCY_FUND_MAX_TARGET_MONTHS
        if ef_months != float("inf")
        else 0.0,
        financial_objective=min(ef_months, EMERGENCY_FUND_MAX_TARGET_MONTHS) / EMERGENCY_FUND_MAX_TARGET_MONTHS
        if ef_months != float("inf")
        else 1.0,
        liquidity=(ef_months / target_months) if target_months > 0 and ef_months != float("inf") else 1.0,
    )

    # increase_monthly_contribution has no oracle counterpart (a rate target,
    # not a coverage-month target): aligned whenever the current overall
    # savings rate is below the healthy benchmark, regardless of absolute
    # EF coverage.
    scores["increase_monthly_contribution"] = _make(
        "increase_monthly_contribution",
        goal=1 - ef_months / target_months if target_months > 0 and ef_months != float("inf") else 0.0,
        suitability=0.3,
        financial_objective=1 - rate / HEALTHY_SAVINGS_RATE,
        liquidity=0.75,
    )
    return scores


# --- INVESTMENT_ALLOCATION ----------------------------------------------------

def _score_investment(user: User) -> dict[str, CandidateEvaluation]:
    ideal_equity = _clip01(
        INVESTMENT_RISK_BASE[user.risk_tolerance] + _clip01(user.investment_horizon_years / 30) * 0.2 - 0.1
    )
    headroom = liquidity_headroom(user)
    pressure = 1 - headroom
    max_apr = max_loan_apr(user)

    scores: dict[str, CandidateEvaluation] = {}
    for candidate_id, equity in INVESTMENT_EQUITY_PCT.items():
        scores[candidate_id] = _make(
            candidate_id,
            goal=1 - abs(equity - ideal_equity),
            suitability=equity * pressure,
            financial_objective=equity * _clip01(user.investment_horizon_years / GROWTH_REALIZATION_HORIZON_YEARS),
            liquidity=1 - equity * 0.5,
        )

    # preserve_liquidity has no oracle counterpart: aligned when the user's
    # stated liquidity requirement consumes most of their savings.
    scores["preserve_liquidity"] = _make(
        "preserve_liquidity",
        goal=pressure,
        suitability=0.15,
        financial_objective=pressure * 0.3,
        liquidity=0.95,
    )
    # debt_first has no oracle counterpart: prioritizing existing debt over
    # any allocation decision, aligned when a high-APR loan exists.
    scores["debt_first"] = _make(
        "debt_first",
        goal=max_apr / HIGH_APR_CEILING,
        suitability=(1 - max_apr / HIGH_APR_CEILING) * 0.4,
        financial_objective=max_apr / HIGH_APR_CEILING,
        liquidity=0.5,
    )
    return scores


# --- RETIREMENT ---------------------------------------------------------------

def _score_retirement(user: User) -> dict[str, CandidateEvaluation]:
    ratio = on_track_ratio(user)
    gap = max(1 - ratio, 0.0)
    ncf = net_cash_flow(user)
    n = max(user.investment_horizon_years, 1)
    target = retirement_goal_target(user)

    return {
        "increase_retirement_contribution": _make(
            "increase_retirement_contribution",
            goal=gap,
            suitability=1 - ncf / (MAX_PLAUSIBLE_SAVINGS_RATE * user.monthly_income),
            financial_objective=(ncf * 12 * n / target) if target > 0 else 0.0,
            liquidity=0.7,
        ),
        "maintain_contribution": _make(
            "maintain_contribution",
            goal=ratio,
            suitability=0.0,
            financial_objective=ratio / 2,
            liquidity=1.0,
        ),
        "delay_retirement": _make(
            "delay_retirement",
            goal=gap,
            suitability=(user.age - RETIREMENT_AGE_RISK_FLOOR) / RETIREMENT_AGE_RISK_SPAN,
            financial_objective=RETIREMENT_HORIZON_EXTENSION_YEARS / n,
            liquidity=1.0,
        ),
        "reduce_retirement_target": _make(
            "reduce_retirement_target",
            goal=gap,
            suitability=0.2,
            financial_objective=gap if gap > 0 else 0.3,
            liquidity=1.0,
        ),
        # increase_current_savings has no oracle counterpart (overlaps
        # increase_retirement_contribution ambiguously, per
        # docs/catalogue_bridge_design.md): a milder, less retirement-specific
        # variant, discounted relative to the dedicated contribution candidate.
        "increase_current_savings": _make(
            "increase_current_savings",
            goal=gap * 0.7,
            suitability=1 - ncf / (0.20 * user.monthly_income),
            financial_objective=((ncf * 12 * n / target) if target > 0 else 0.0) * 0.6,
            liquidity=0.65,
        ),
    }


_SCORERS = {
    ScenarioType.BUDGETING: _score_budgeting,
    ScenarioType.DEBT_PRIORITIZATION: _score_debt,
    ScenarioType.EMERGENCY_FUND: _score_emergency_fund,
    ScenarioType.INVESTMENT_ALLOCATION: _score_investment,
    ScenarioType.RETIREMENT: _score_retirement,
}


def score_candidates(user: User, scenario_type: ScenarioType) -> list[CandidateEvaluation]:
    """Score every candidate in `scenario_type`'s catalogue against `user`,
    in fixed catalogue order. Raises KeyError if `scenario_type` has no
    registered scorer (defensive -- unreachable while ScenarioType only has
    the five members every scorer above covers)."""
    scored = _SCORERS[scenario_type](user)
    return [scored[candidate_id] for candidate_id in CANDIDATE_CATALOGUE[scenario_type]]
