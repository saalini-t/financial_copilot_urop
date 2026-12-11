"""The experimental hard-constraint module -- financial domain rules
("you can't repay a loan you don't have"), as distinct from
`src.decision_engine.validity`'s universal software-validity checks.

Per the user's explicit resolution of the PERSONALIZED/FULL_COPILOT
constraint-boundary question: this module is an independent, modular
component. Its activation is config-gated by the caller, not by this
module -- `apply_hard_constraints` has no awareness of `ConfigurationName`
and must be called only when the active configuration's `ModuleToggles.
use_constraints` is `True` (FULL_COPILOT; not PERSONALIZED, per
`configs/personalized.yaml`, preserved unchanged). Every rule here is
independently designed for the copilot's own candidate set (see
`docs/catalogue_bridge_design.md` for how that set differs from the
oracle's); rule IDs are prefixed `CP_` to stay visually distinct from the
oracle's own `B_HC1`-style IDs in any report showing both.
"""

from collections.abc import Callable

from src.decision_engine.tools.cash_flow import net_cash_flow
from src.decision_engine.tools.debt_to_income import has_loans
from src.decision_engine.tools.liquidity import emergency_fund_months
from src.decision_engine.tools.retirement_projection import on_track_ratio
from src.models.artifacts import ConstraintRecord
from src.models.candidate import CandidateEvaluation
from src.models.scenario import ScenarioType
from src.models.user import User

# scenario_type -> {candidate_id: [(rule_id, description, predicate)]}.
# A predicate returns True iff the candidate SURVIVES. A candidate_id with
# no entry has no hard constraint (an always-available fallback).
_RULES: dict[ScenarioType, dict[str, list[tuple[str, str, Callable[[User], bool]]]]] = {
    ScenarioType.BUDGETING: {
        "increase_monthly_savings": [
            ("CP_B_HC1", "increase_monthly_savings requires positive net cash flow", lambda u: net_cash_flow(u) > 0)
        ],
        "maintain_current_budget": [
            ("CP_B_HC2", "maintain_current_budget requires non-negative net cash flow", lambda u: net_cash_flow(u) >= 0)
        ],
    },
    ScenarioType.DEBT_PRIORITIZATION: {
        "repay_high_interest_debt": [
            ("CP_D_HC1", "repay_high_interest_debt requires an existing loan", has_loans),
            ("CP_D_HC1B", "repay_high_interest_debt requires savings > 1000 INR", lambda u: u.savings > 1000.0),
        ],
        "repay_low_interest_debt": [
            ("CP_D_HC2", "repay_low_interest_debt requires an existing loan", has_loans),
            ("CP_D_HC2B", "repay_low_interest_debt requires savings > 1000 INR", lambda u: u.savings > 1000.0),
        ],
        "split_between_debt_and_savings": [
            ("CP_D_HC3", "split_between_debt_and_savings requires an existing loan", has_loans),
            ("CP_D_HC3B", "split_between_debt_and_savings requires savings > 1000 INR", lambda u: u.savings > 1000.0),
        ],
        "invest_surplus": [
            ("CP_D_HC4", "invest_surplus requires savings > 1000 INR", lambda u: u.savings > 1000.0),
        ],
    },
    ScenarioType.EMERGENCY_FUND: {
        "build_to_3_months": [
            ("CP_EF_HC1", "build_to_3_months requires current coverage below 3 months", lambda u: emergency_fund_months(u) < 3),
        ],
        "build_to_6_months": [
            ("CP_EF_HC2", "build_to_6_months requires current coverage below 6 months", lambda u: emergency_fund_months(u) < 6),
        ],
        "maintain_current_level": [
            ("CP_EF_HC3", "maintain_current_level requires current coverage at or above 3 months", lambda u: emergency_fund_months(u) >= 3),
        ],
    },
    ScenarioType.INVESTMENT_ALLOCATION: {
        "growth_allocation": [
            (
                "CP_I_HC1",
                "growth_allocation requires moderate/high risk tolerance and horizon >= 5 years",
                lambda u: u.risk_tolerance.value in ("moderate", "high") and u.investment_horizon_years >= 5,
            ),
        ],
        "moderate_allocation": [
            ("CP_I_HC2", "moderate_allocation requires horizon >= 3 years", lambda u: u.investment_horizon_years >= 3),
        ],
        "debt_first": [
            ("CP_I_HC3", "debt_first requires an existing loan", has_loans),
        ],
    },
    ScenarioType.RETIREMENT: {
        "maintain_contribution": [
            (
                "CP_R_HC1",
                "maintain_contribution requires the user to already be on track",
                lambda u: on_track_ratio(u) >= 1.0,
            ),
        ],
        "increase_retirement_contribution": [
            ("CP_R_HC2", "increase_retirement_contribution requires positive net cash flow", lambda u: net_cash_flow(u) > 0),
        ],
        "delay_retirement": [
            ("CP_R_HC3", "delay_retirement requires age below 65", lambda u: u.age < 65),
        ],
        "increase_current_savings": [
            ("CP_R_HC4", "increase_current_savings requires positive net cash flow", lambda u: net_cash_flow(u) > 0),
        ],
    },
}

#: Every rule ID evaluated for a scenario type, regardless of whether it
#: ends up rejecting anything for a particular user -- the full checklist a
#: ConstraintRecord list should always report, binding or not.
HARD_CONSTRAINT_RULES: dict[ScenarioType, list[str]] = {
    scenario_type: [rule_id for rules in candidates.values() for rule_id, _, _ in rules]
    for scenario_type, candidates in _RULES.items()
}


def apply_hard_constraints(
    evaluations: list[CandidateEvaluation], user: User, scenario_type: ScenarioType
) -> tuple[list[CandidateEvaluation], list[ConstraintRecord]]:
    """Returns (evaluations with feasibility updated, every rule's
    ConstraintRecord -- including rules that didn't bind). A candidate not
    covered by any rule for this scenario_type is left feasible (an
    always-available fallback by design, not an oversight)."""
    rules_by_candidate = _RULES.get(scenario_type, {})
    records: list[ConstraintRecord] = []
    violations_by_candidate: dict[str, list[str]] = {}

    for candidate_id, rules in rules_by_candidate.items():
        for rule_id, description, predicate in rules:
            survives = predicate(user)
            violated_by = [] if survives else [candidate_id]
            records.append(ConstraintRecord(rule_id=rule_id, description=description, binding=not survives, violated_by=violated_by))
            if not survives:
                violations_by_candidate.setdefault(candidate_id, []).append(rule_id)

    updated: list[CandidateEvaluation] = []
    for evaluation in evaluations:
        violations = violations_by_candidate.get(evaluation.candidate_id, [])
        if violations:
            updated.append(
                evaluation.model_copy(
                    update={
                        "feasible": False,
                        "hard_constraint_violations": violations,
                        "rejection_reasons": [f"hard constraint violated: {rule_id}" for rule_id in violations],
                    }
                )
            )
        else:
            updated.append(evaluation)

    return updated, records
