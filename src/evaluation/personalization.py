"""D3 -- Personalization metrics (docs/evaluation_protocol.md D3; spec:
docs/paper_revision/stage_i/d3_personalization_spec.md).

Operates on the copilot's own, independent decision engine
(src.decision_engine.scoring + src.decision_engine.ranking), not the frozen
oracle. Every rate here follows the project's established convention
(src.evaluation.metrics._rate / src.evaluation.faithfulness._rate): a zero
denominator is reported as `rate: None`, never 0 or 1, and numerator/
denominator are always reported alongside it.

Ground truth for "which profile fields should matter" is the declared,
independent table below, not derived from decision_engine.scoring's own
runtime behavior -- deriving it from that behavior and then checking that
same behavior against it would be circular. The table is reconstructed by
reading every scoring formula in src/decision_engine/scoring.py and the
tool functions it calls (full per-candidate derivation: the spec doc,
section 4); the test suite then verifies this declaration empirically
against the real score_candidates() output.
src.decision_engine.contracts.CopilotCandidateContext.relevant_profile_fields
was designed to hold exactly this information but is never populated
anywhere in the codebase (grep-confirmed) -- this module does not populate
it, to avoid widening this change into decision_engine's own contracts;
see the spec doc's limitations.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from src.decision_engine.ranking import rank
from src.decision_engine.scoring import score_candidates
from src.models.candidate import CandidateEvaluation
from src.models.scenario import ScenarioType
from src.models.user import User

#: Declared at scenario-type granularity (the union of fields any candidate
#: of that scenario type's score reads) -- a per-candidate table would be
#: more precise but roughly 5x larger and harder to keep in sync with
#: scoring.py; see the spec doc section 2 for this trade-off.
SCENARIO_RELEVANT_FIELDS: dict[ScenarioType, frozenset[str]] = {
    ScenarioType.BUDGETING: frozenset(
        {"monthly_income", "monthly_expenses", "savings", "emergency_fund_target"}
    ),
    # monthly_expenses is NOT included: ef_gap = 1 - ef_months/ef_target, where
    # ef_months = savings/expenses and ef_target = emergency_fund_target/expenses
    # -- expenses cancels out of that ratio algebraically, confirmed by
    # tests/test_personalization_metrics.py (an earlier draft of this table
    # wrongly included it; the empirical check below caught it).
    ScenarioType.DEBT_PRIORITIZATION: frozenset(
        {"loans", "savings", "emergency_fund_target"}
    ),
    ScenarioType.EMERGENCY_FUND: frozenset(
        {"savings", "monthly_expenses", "emergency_fund_target", "monthly_income"}
    ),
    ScenarioType.INVESTMENT_ALLOCATION: frozenset(
        {"risk_tolerance", "investment_horizon_years", "savings", "liquidity_requirements", "loans"}
    ),
    ScenarioType.RETIREMENT: frozenset(
        {
            "financial_goals", "monthly_income", "savings", "risk_tolerance",
            "investment_horizon_years", "monthly_expenses", "age",
        }
    ),
}

#: Fields read by no `_score_*` formula or tool function for any scenario
#: type (grep-confirmed against src/decision_engine/scoring.py and
#: src/decision_engine/tools/*.py). The negative control for
#: profile_sensitivity: perturbing one of these must never change a
#: decision_engine decision.
GLOBALLY_IRRELEVANT_FIELDS: frozenset[str] = frozenset(
    {"assets", "liabilities", "financial_literacy", "user_id"}
)


def is_relevant_field(scenario_type: ScenarioType, field: str) -> bool:
    return field in SCENARIO_RELEVANT_FIELDS[scenario_type]


def _rate(numerator: int, denominator: int) -> dict:
    """`rate` is None, never 0 or 1, when there is nothing to measure --
    matches src.evaluation.metrics._rate / src.evaluation.faithfulness._rate."""
    return {
        "numerator": numerator,
        "denominator": denominator,
        "rate": round(numerator / denominator, 4) if denominator else None,
    }


# ---------------------------------------------------------------------------
# Sub-metric 1: Preference elicitation accuracy
# ---------------------------------------------------------------------------

@dataclass
class FieldTrial:
    """One (scenario_type, field) elicitation trial: did perturbing `field`
    change at least one candidate's score for `scenario_type`?"""

    scenario_type: ScenarioType
    field: str
    declared_relevant: bool
    changed: bool


def run_field_trial(base_user: User, field: str, new_value: Any, scenario_type: ScenarioType) -> FieldTrial:
    """Perturbs exactly one field and checks whether score_candidates's
    output changes for any candidate. Calls the real decision_engine scorer
    twice -- no LLM call, no benchmark execution, the same deterministic
    function tests/test_decision_engine_scoring.py already calls."""
    before = score_candidates(base_user, scenario_type)
    perturbed = base_user.model_copy(update={field: new_value})
    after = score_candidates(perturbed, scenario_type)
    changed = any(b != a for b, a in zip(before, after))
    return FieldTrial(
        scenario_type=scenario_type,
        field=field,
        declared_relevant=is_relevant_field(scenario_type, field),
        changed=changed,
    )


def preference_elicitation_accuracy(trials: list[FieldTrial]) -> dict:
    """docs/evaluation_protocol.md D3: 'profile fields correctly reflected in
    ranking / total profile fields tested.' Only trials for a field this
    module declares relevant to that scenario type count toward the
    denominator -- a field never expected to matter was not 'tested' as an
    elicitation case. Numerator: scoring actually changed when such a field
    changed (the declared relevance was reflected in the outcome)."""
    tested = [t for t in trials if t.declared_relevant]
    reflected = [t for t in tested if t.changed]
    result = _rate(len(reflected), len(tested))
    result["unreflected_fields"] = sorted(
        {f"{t.scenario_type.value}:{t.field}" for t in tested if not t.changed}
    )
    return result


# ---------------------------------------------------------------------------
# Sub-metric 2: Suitability violation rate
# ---------------------------------------------------------------------------

#: A retained (feasible) candidate with suitability_score below this is
#: counted as a suitability violation. suitability_score's own documented
#: scale (1 = fully suitable / lowest risk, src/models/candidate.py) has no
#: fixed pass/fail cutoff anywhere in the project's protocol or manuscript --
#: this threshold is this implementation's own explicit, documented choice
#: (the scale's midpoint), not a value recovered from an existing
#: specification. See the spec doc, "Ambiguity 2," for the alternatives
#: considered and why hard_constraints.py's own predicates cannot be reused
#: here without being circular.
SUITABILITY_VIOLATION_THRESHOLD = 0.5


def suitability_violation_rate(
    evaluations: list[CandidateEvaluation], threshold: float = SUITABILITY_VIOLATION_THRESHOLD
) -> dict:
    """docs/evaluation_protocol.md D3: 'retained candidates that should have
    been rejected / total retained.' Independent of (never derived from) the
    `feasible` flag src.decision_engine.hard_constraints.apply_hard_constraints
    itself sets -- suitability_score is a continuous component scoring.py
    computes separately from the binary hard-constraint predicates, so a
    candidate can pass every hard constraint and still score as high-risk
    here. Checking a retained candidate against the same predicate that
    retained it would always report zero violations by construction; this
    does not."""
    retained = [e for e in evaluations if e.feasible]
    violations = [e for e in retained if e.suitability_score < threshold]
    result = _rate(len(violations), len(retained))
    result["violating_candidate_ids"] = [e.candidate_id for e in violations]
    result["threshold"] = threshold
    return result


# ---------------------------------------------------------------------------
# Sub-metric 3: Profile sensitivity
# ---------------------------------------------------------------------------

@dataclass
class SensitivityTrial:
    scenario_type: ScenarioType
    field: str
    declared_relevant: bool
    winner_before: str | None
    winner_after: str | None

    @property
    def changed(self) -> bool:
        return self.winner_before != self.winner_after

    @property
    def appropriate(self) -> bool:
        return self.changed if self.declared_relevant else not self.changed


def run_sensitivity_trial(base_user: User, field: str, new_value: Any, scenario_type: ScenarioType) -> SensitivityTrial:
    """Perturbs one field and compares the decision_engine's own winner
    (score_candidates + rank, no hard-constraint gating -- the scoring/
    ranking core PERSONALIZED and FULL_COPILOT share, independent of
    FULL_COPILOT's extra, config-gated hard-constraint module) before and
    after."""
    before_winner, *_ = rank(score_candidates(base_user, scenario_type), scenario_type)
    perturbed = base_user.model_copy(update={field: new_value})
    after_winner, *_ = rank(score_candidates(perturbed, scenario_type), scenario_type)
    return SensitivityTrial(
        scenario_type=scenario_type,
        field=field,
        declared_relevant=is_relevant_field(scenario_type, field),
        winner_before=before_winner,
        winner_after=after_winner,
    )


def profile_sensitivity(trials: list[SensitivityTrial]) -> dict:
    """docs/evaluation_protocol.md D3: 'decisions that change appropriately
    when a profile field changes / total profile perturbations.'
    'Appropriately': a declared-relevant field changing the winner is
    appropriate; a declared-irrelevant field *not* changing the winner is
    also appropriate; anything else is not (SensitivityTrial.appropriate)."""
    appropriate = [t for t in trials if t.appropriate]
    result = _rate(len(appropriate), len(trials))
    result["inappropriate_trials"] = [
        {
            "scenario_type": t.scenario_type.value,
            "field": t.field,
            "declared_relevant": t.declared_relevant,
            "winner_before": t.winner_before,
            "winner_after": t.winner_after,
        }
        for t in trials
        if not t.appropriate
    ]
    return result
