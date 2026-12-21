"""The information-sufficiency stratification pre-registered in Stage I,
Task 5B (`docs/paper_revision/stage_i/information_asymmetry_resolution.md`
section 4) and closed as a code gap in Task 7B.

A reporting-layer classification only -- it changes no scenario, profile,
configuration, oracle, or prompt. It is scenario-TYPE-level, not
per-scenario, exactly as Task 5B section 4 states its own worked
conclusion ("DEBT_PRIORITIZATION, INVESTMENT_ALLOCATION, RETIREMENT meet
this"; "BUDGETING is treated as information-sufficient for all 1,000
scenarios"): a scenario type is information-insufficient if Task 5B
section 2's measured counterfactual-perturbation rate (top-candidate
changed, or feasible-set changed) is >= the pre-registered 10% materiality
threshold, fixed in that document before any benchmark execution to avoid
circularity. The rates below are those already-measured, already-reported
numbers, copied verbatim -- this module does not recompute them, and must
not be used to justify choosing a different threshold after the fact.

Applies only to BASELINE and RAG -- Task 5B section 1 established that
PERSONALIZED_LITE, PERSONALIZED and FULL_COPILOT are never stratified this
way, since none of them depend on the question text for profile
information at all (they see the full profile, or nothing from the
question text matters to them, regardless of what the question discloses).
"""

from __future__ import annotations

from dataclasses import dataclass

from src.models.scenario import ScenarioType

#: Fixed before any benchmark execution (Task 5B section 4). Do not change
#: after seeing results -- that would be exactly the circularity Task 5B's
#: own design discussion warned against.
MATERIALITY_THRESHOLD = 0.10

#: Only BASELINE and RAG structurally lack profile access; PERSONALIZED_LITE/
#: PERSONALIZED/FULL_COPILOT all receive the full profile regardless of the
#: question's own wording (Task 5B section 1).
STRATIFIED_CONFIGURATIONS = frozenset({"baseline", "rag"})


@dataclass(frozen=True)
class MaterialityRates:
    """Task 5B section 2's measured rates, verbatim (1,000 or 651 real
    counterfactual-perturbation trials per scenario type against the frozen
    population) -- not recomputed here."""

    scenario_type: ScenarioType
    top_candidate_changed_rate: float
    feasible_set_changed_rate: float

    @property
    def is_material(self) -> bool:
        return (
            self.top_candidate_changed_rate >= MATERIALITY_THRESHOLD
            or self.feasible_set_changed_rate >= MATERIALITY_THRESHOLD
        )


#: Task 5B section 2's table, verbatim. EMERGENCY_FUND is deliberately absent:
#: its own question template discloses every scoring-relevant field (the 0%
#: gap), so it is never a candidate for stratification at all -- see
#: `classify()`'s NOT_APPLICABLE:no_disclosure_gap case.
_MATERIALITY: dict[ScenarioType, MaterialityRates] = {
    ScenarioType.BUDGETING: MaterialityRates(ScenarioType.BUDGETING, 0.032, 0.0),
    ScenarioType.DEBT_PRIORITIZATION: MaterialityRates(ScenarioType.DEBT_PRIORITIZATION, 0.247, 0.017),
    ScenarioType.INVESTMENT_ALLOCATION: MaterialityRates(ScenarioType.INVESTMENT_ALLOCATION, 0.145, 0.217),
    ScenarioType.RETIREMENT: MaterialityRates(ScenarioType.RETIREMENT, 0.212, 0.227),
}


@dataclass(frozen=True)
class SufficiencyClassification:
    scenario_id: str
    scenario_type: str
    configuration: str
    stratum: str  # "sufficient" | "insufficient" | "not_applicable:<reason>"
    reason: str


def classify(scenario_id: str, scenario_type: ScenarioType, configuration: str) -> SufficiencyClassification:
    """Deterministic and reproducible: a pure function of
    (scenario_type, configuration) using only this module's own fixed,
    pre-registered table -- never model outputs, oracle agreement, or
    observed benchmark performance. `scenario_id` is carried through
    unused, purely so callers can join the result back onto other
    per-scenario records by id without a second lookup."""
    if configuration not in STRATIFIED_CONFIGURATIONS:
        return SufficiencyClassification(
            scenario_id, scenario_type.value, configuration,
            stratum=f"not_applicable:{configuration}_not_stratified",
            reason=(
                f"{configuration} receives the full user profile regardless of question wording "
                "(Task 5B section 1); information availability is not a variable for it."
            ),
        )
    rates = _MATERIALITY.get(scenario_type)
    if rates is None:
        return SufficiencyClassification(
            scenario_id, scenario_type.value, configuration,
            stratum="sufficient",
            reason=f"{scenario_type.value} discloses every scoring-relevant field (0% gap); never stratified.",
        )
    if rates.is_material:
        stratum, verdict = "insufficient", "material"
    else:
        stratum, verdict = "sufficient", "not material"
    reason = (
        f"{scenario_type.value} type-level materiality: top_candidate_changed="
        f"{rates.top_candidate_changed_rate:.1%}, feasible_set_changed="
        f"{rates.feasible_set_changed_rate:.1%}, threshold={MATERIALITY_THRESHOLD:.0%} -> {verdict}"
    )
    return SufficiencyClassification(scenario_id, scenario_type.value, configuration, stratum, reason)


def classify_all(scenarios: dict[str, dict], configuration: str) -> dict[str, SufficiencyClassification]:
    """`scenarios` is `benchmark["scenarios"]` (scenario_id -> scenario dict
    with a `scenario_type` key), exactly as `src.evaluation.pilot_loader.
    load_frozen_benchmark` returns it. Reads only `scenario_type`; nothing
    about the frozen benchmark is modified."""
    return {
        sid: classify(sid, ScenarioType(scenario["scenario_type"]), configuration)
        for sid, scenario in scenarios.items()
    }


def summarize(classifications: list[SufficiencyClassification]) -> dict:
    """Counts by stratum. A zero denominator anywhere is never silently 0 --
    see docs/evaluation_protocol.md's convention, applied here via `None`."""
    sufficient = sum(1 for c in classifications if c.stratum == "sufficient")
    insufficient = sum(1 for c in classifications if c.stratum == "insufficient")
    not_applicable = sum(1 for c in classifications if c.stratum.startswith("not_applicable"))
    scored = sufficient + insufficient
    return {
        "total": len(classifications),
        "sufficient": sufficient,
        "insufficient": insufficient,
        "not_applicable": not_applicable,
        "insufficient_fraction": round(insufficient / scored, 4) if scored else None,
    }
