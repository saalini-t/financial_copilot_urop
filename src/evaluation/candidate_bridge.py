"""Evaluation-only adapter: maps the copilot's own candidate identifiers
(`src.models.candidate.CANDIDATE_CATALOGUE`) onto the independent oracle's
candidate identifiers (`src.decision.candidate_catalogue.CANDIDATE_CATALOGUE`),
strictly for after-the-fact evaluation comparison.

Architectural guarantees (Stage A, Decision 1):
- This module is never imported by `src/decision_engine/` or any
  `src/agents/*.py` inference path -- checked by
  `tests/test_candidate_bridge.py::test_bridge_module_has_no_inference_side_callers`.
- It never calls, and never exposes, the oracle's decision logic or scores
  -- it only reads the oracle's own frozen candidate_id strings (data, not
  behavior) to build a lookup table.
- The mapping table below is a hand-reviewed, partial, explicit judgment
  call, documented candidate-by-candidate in `docs/catalogue_bridge_design.md`.
  A copilot candidate_id with no entry is reported as UNMAPPED, never
  silently coerced to a guess.
- `bridge()` is a pure function: deterministic, no I/O, no randomness.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel

from src.models.scenario import ScenarioType

# scenario_type -> {copilot_candidate_id: oracle_candidate_id}.
# Every mapping and every deliberate omission is explained, candidate by
# candidate, in docs/catalogue_bridge_design.md -- this table is not to be
# extended without a corresponding entry there.
CANDIDATE_BRIDGE: dict[ScenarioType, dict[str, str]] = {
    ScenarioType.BUDGETING: {
        "maintain_current_budget": "MAINTAIN_CURRENT_SAVINGS",
        "reduce_discretionary_spending": "REDUCE_EXPENSES_FIRST",
        "increase_monthly_savings": "INCREASE_SAVINGS",
        # "reduce_savings_target": no oracle equivalent -- left unmapped
    },
    ScenarioType.DEBT_PRIORITIZATION: {
        "repay_high_interest_debt": "REPAY_LOAN",
        "repay_low_interest_debt": "REPAY_LOAN",
        "split_between_debt_and_savings": "SPLIT_DEBT_AND_INVESTMENT",
        "invest_surplus": "INVEST",
        # "maintain_cash": no oracle equivalent -- left unmapped
    },
    ScenarioType.EMERGENCY_FUND: {
        "build_to_3_months": "BUILD_TO_3_MONTHS",
        "build_to_6_months": "BUILD_TO_6_MONTHS",
        "maintain_current_level": "MAINTAIN_CURRENT",
        # "increase_monthly_contribution": different dimension (rate, not
        # a coverage-month target) -- no safe oracle equivalent, left unmapped
    },
    ScenarioType.INVESTMENT_ALLOCATION: {
        "conservative_allocation": "CONSERVATIVE",
        "moderate_allocation": "MODERATE",
        "growth_allocation": "GROWTH",
        # "preserve_liquidity": ambiguous against CONSERVATIVE -- left unmapped
        # "debt_first": belongs conceptually to DEBT_PRIORITIZATION, not this
        # scenario type's oracle catalogue -- left unmapped
    },
    ScenarioType.RETIREMENT: {
        "increase_retirement_contribution": "INCREASE_RETIREMENT_SAVING",
        "maintain_contribution": "ON_TRACK",
        "delay_retirement": "EXTEND_RETIREMENT_HORIZON",
        "reduce_retirement_target": "REDUCE_RETIREMENT_SPENDING_TARGET",
        # "increase_current_savings": overlaps increase_retirement_contribution
        # ambiguously -- left unmapped pending catalogue review
    },
}


class BridgeMappingStatus(str, Enum):
    MAPPED = "mapped"
    UNMAPPED = "unmapped"


class BridgeResult(BaseModel):
    """A comparison representation only -- never fed back into the copilot's
    own decision artifact, and never mutates either side's original output."""

    scenario_type: str
    copilot_candidate_id: str
    oracle_candidate_id: str | None
    status: BridgeMappingStatus


def bridge(scenario_type: ScenarioType, copilot_candidate_id: str) -> BridgeResult:
    """Deterministic, pure lookup. Returns UNMAPPED (oracle_candidate_id=None)
    for any copilot_candidate_id not explicitly present in CANDIDATE_BRIDGE --
    never raises, never guesses."""
    mapping = CANDIDATE_BRIDGE.get(scenario_type, {})
    oracle_id = mapping.get(copilot_candidate_id)
    if oracle_id is None:
        return BridgeResult(
            scenario_type=scenario_type.value,
            copilot_candidate_id=copilot_candidate_id,
            oracle_candidate_id=None,
            status=BridgeMappingStatus.UNMAPPED,
        )
    return BridgeResult(
        scenario_type=scenario_type.value,
        copilot_candidate_id=copilot_candidate_id,
        oracle_candidate_id=oracle_id,
        status=BridgeMappingStatus.MAPPED,
    )


def coverage_summary() -> dict[str, dict]:
    """Reports mapped/unmapped counts per scenario type, reading the frozen
    copilot catalogue directly (not a hardcoded count) so this summary stays
    accurate if the copilot catalogue ever changes."""
    from src.models.candidate import CANDIDATE_CATALOGUE as COPILOT_CATALOGUE

    summary = {}
    for scenario_type, candidate_ids in COPILOT_CATALOGUE.items():
        mapping = CANDIDATE_BRIDGE.get(scenario_type, {})
        mapped = [c for c in candidate_ids if c in mapping]
        unmapped = [c for c in candidate_ids if c not in mapping]
        summary[scenario_type.value] = {
            "total": len(candidate_ids),
            "mapped": len(mapped),
            "unmapped": len(unmapped),
            "unmapped_ids": unmapped,
        }
    return summary
