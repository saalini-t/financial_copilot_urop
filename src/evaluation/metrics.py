"""Phase 3-6 scoring for the baseline pilot: reference agreement (D1),
decision/actionability counts, abstention metrics, and constraint-violation
checks against the frozen ground-truth engine's own recorded candidate
scores.

Every metric here is either a count/rate over an explicit, stated
denominator, or explicitly "not applicable." None collapses multiple
dimensions into a single composite score (docs/evaluation_protocol.md's own
rule, applied here). Agreement with the reference policy is reported as
"reference agreement" / "benchmark consistency," never as "correctness" --
see the module docstring of src/decision/ground_truth.py and
docs/ground_truth_scoring.md's benchmark-assumption disclaimer.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

from src.evaluation.decision_classifier import classify
from src.evaluation.pilot_loader import (
    EDGE_CASE_SCENARIO_IDS,
    GUARANTEED_ABSTENTION_SCENARIO_IDS,
    ORDINARY_SCENARIO_IDS,
    PilotRecord,
    scenario_subset,
)
from src.models.scenario import ScenarioType


@dataclass
class ScenarioOutcome:
    scenario_id: str
    scenario_type: str
    subset: str
    baseline_abstained: bool
    baseline_decision_text: str | None
    classifier_status: str | None  # "mapped" | "ambiguous" | "unmapped" | None (if abstained)
    classifier_candidate_id: str | None
    ground_truth_decision: str
    ground_truth_abstains: bool
    reference_agreement: str  # "agree" | "disagree" | "not_applicable:<reason>"
    constraint_violation: bool | None  # None when not applicable (abstained, unmapped, ambiguous)
    constraint_violation_detail: str | None


def score_scenario(scenario_id: str, record: PilotRecord, benchmark: dict) -> ScenarioOutcome:
    scenario = benchmark["scenarios"][scenario_id]
    gt = benchmark["ground_truth"][scenario_id]
    scenario_type = ScenarioType(scenario["scenario_type"])
    subset = scenario_subset(scenario_id)

    parsed = record.parsed_output or {}
    abstained = bool(parsed.get("abstention"))
    decision_text = parsed.get("decision") if not abstained else None

    classifier_status = None
    candidate_id = None
    if not abstained and decision_text:
        result = classify(scenario_type, decision_text)
        classifier_status = result.status
        candidate_id = result.candidate_id

    gt_decision = gt["ground_truth_decision"]
    gt_abstains = bool(gt["abstention"])

    if abstained:
        reference_agreement = "not_applicable:baseline_abstained"
    elif gt_abstains:
        reference_agreement = "not_applicable:ground_truth_abstains"
    elif classifier_status != "mapped":
        reference_agreement = f"not_applicable:classifier_{classifier_status}"
    else:
        reference_agreement = "agree" if candidate_id == gt_decision else "disagree"

    constraint_violation = None
    constraint_violation_detail = None
    if not abstained and classifier_status == "mapped":
        score_entry = next(
            (c for c in gt["candidate_scores"] if c["candidate_id"] == candidate_id),
            None,
        )
        if score_entry is None:
            constraint_violation_detail = f"candidate {candidate_id} not found in ground-truth candidate_scores"
        else:
            constraint_violation = not score_entry["feasible"]
            if constraint_violation:
                constraint_violation_detail = ", ".join(score_entry["hard_constraint_violations"])

    return ScenarioOutcome(
        scenario_id=scenario_id,
        scenario_type=scenario_type.value,
        subset=subset,
        baseline_abstained=abstained,
        baseline_decision_text=decision_text,
        classifier_status=classifier_status,
        classifier_candidate_id=candidate_id,
        ground_truth_decision=gt_decision,
        ground_truth_abstains=gt_abstains,
        reference_agreement=reference_agreement,
        constraint_violation=constraint_violation,
        constraint_violation_detail=constraint_violation_detail,
    )


def score_all(records: dict[str, PilotRecord], benchmark: dict) -> list[ScenarioOutcome]:
    all_ids = ORDINARY_SCENARIO_IDS + EDGE_CASE_SCENARIO_IDS + GUARANTEED_ABSTENTION_SCENARIO_IDS
    return [score_scenario(sid, records[sid], benchmark) for sid in all_ids if sid in records]


def _rate(numerator: int, denominator: int) -> float | None:
    if denominator == 0:
        return None
    return round(numerator / denominator, 4)


def overall_metrics(outcomes: list[ScenarioOutcome]) -> dict:
    n = len(outcomes)
    decisions = [o for o in outcomes if not o.baseline_abstained]
    abstentions = [o for o in outcomes if o.baseline_abstained]
    eligible_for_agreement = [o for o in outcomes if o.reference_agreement in ("agree", "disagree")]
    agreeing = [o for o in eligible_for_agreement if o.reference_agreement == "agree"]
    mapped = [o for o in decisions if o.classifier_status == "mapped"]
    constraint_checked = [o for o in mapped if o.constraint_violation is not None]
    violations = [o for o in constraint_checked if o.constraint_violation]

    return {
        "total_scenarios": n,
        "decision_count": len(decisions),
        "decision_rate": _rate(len(decisions), n),
        "abstention_count": len(abstentions),
        "abstention_rate": _rate(len(abstentions), n),
        "classifier_mapped_count": len(mapped),
        "classifier_ambiguous_count": sum(1 for o in decisions if o.classifier_status == "ambiguous"),
        "classifier_unmapped_count": sum(1 for o in decisions if o.classifier_status == "unmapped"),
        "reference_agreement": {
            "eligible_denominator": len(eligible_for_agreement),
            "agree_count": len(agreeing),
            "agreement_rate": _rate(len(agreeing), len(eligible_for_agreement)),
            "note": (
                "Denominator excludes: baseline abstentions, scenarios where the "
                "ground-truth oracle itself abstains, and decisions the free-text "
                "classifier could not map to exactly one catalogue candidate "
                "(ambiguous or unmapped). This is reference/benchmark agreement, "
                "not a correctness or real-world-advice-quality claim."
            ),
        },
        "constraint_violation": {
            "checked_denominator": len(constraint_checked),
            "violation_count": len(violations),
            "violation_rate": _rate(len(violations), len(constraint_checked)),
            "violating_scenario_ids": [o.scenario_id for o in violations],
        },
    }


def metrics_by_category(outcomes: list[ScenarioOutcome]) -> dict:
    by_type: dict[str, list[ScenarioOutcome]] = {}
    for o in outcomes:
        by_type.setdefault(o.scenario_type, []).append(o)
    return {stype: overall_metrics(group) for stype, group in sorted(by_type.items())}


def metrics_by_subset(outcomes: list[ScenarioOutcome]) -> dict:
    by_subset: dict[str, list[ScenarioOutcome]] = {}
    for o in outcomes:
        by_subset.setdefault(o.subset, []).append(o)
    result = {subset: overall_metrics(group) for subset, group in sorted(by_subset.items())}
    # Guaranteed-abstention compliance: ground truth abstains on every scenario in
    # this subset by construction (docs/pilot_protocol.md); compliance = how often
    # BASELINE's own self-report also abstained.
    guaranteed = by_subset.get("guaranteed_abstention", [])
    if guaranteed:
        compliant = sum(1 for o in guaranteed if o.baseline_abstained)
        result["guaranteed_abstention_compliance"] = {
            "denominator": len(guaranteed),
            "compliant_count": compliant,
            "compliance_rate": _rate(compliant, len(guaranteed)),
            "violating_scenario_ids": [o.scenario_id for o in guaranteed if not o.baseline_abstained],
        }
    return result


def outcomes_to_jsonable(outcomes: list[ScenarioOutcome]) -> list[dict]:
    return [asdict(o) for o in outcomes]
