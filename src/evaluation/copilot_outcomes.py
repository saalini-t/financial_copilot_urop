"""Stage E, evaluation side: primary and sensitivity views of copilot outcomes
(`docs/full_copilot_implementation_spec.md` section 8.6).

Both views are computed from the same stored artifacts; nothing is re-run or
rewritten. They differ only in how a fallback-only abstention is counted:
primary = abstention (as the copilot reported it), sensitivity = a decision on
the fallback candidate.

Agreement here is agreement with the frozen reference policy, not correctness.
Evaluation-only: reads reference records and the candidate bridge, and must
never be imported by inference code.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from enum import Enum

from src.decision_engine.abstention import FALLBACK_ONLY
from src.decision_engine.contracts import CopilotDecisionArtifact, DecisionStatus
from src.evaluation.candidate_bridge import BridgeMappingStatus, bridge


class View(str, Enum):
    PRIMARY = "primary"
    SENSITIVITY = "sensitivity"


@dataclass(frozen=True)
class CopilotOutcome:
    scenario_id: str
    scenario_type: str
    view: str
    outcome: str  # "decision" | "abstention" | "error"
    candidate_id: str | None  # the copilot candidate counted as the decision, if any
    abstention_reason: str | None  # FALLBACK_ONLY is reported under its own name
    fallback_only: bool  # the artifact was a fallback-only abstention (either view)
    fallback_selected: bool  # a fallback outranked a feasible substantive candidate
    reference_abstains: bool
    reference_agreement: str  # "agree" | "disagree" | "not_applicable:<reason>"


def classify_outcome(
    artifact: CopilotDecisionArtifact, ground_truth_record: dict, view: View
) -> CopilotOutcome:
    """`ground_truth_record` is one entry of the ground-truth file: needs
    `scenario_id`, `ground_truth_decision` and `abstention`. Read only."""
    if ground_truth_record["scenario_id"] != artifact.scenario_id:
        raise ValueError(
            f"ground-truth record {ground_truth_record['scenario_id']} does not match artifact {artifact.scenario_id}"
        )
    view = View(view)
    reference_abstains = bool(ground_truth_record["abstention"])
    fallback_only = artifact.provenance.get("abstention_detail") == FALLBACK_ONLY

    def result(outcome: str, agreement: str, candidate_id: str | None = None, reason: str | None = None):
        return CopilotOutcome(
            scenario_id=artifact.scenario_id,
            scenario_type=artifact.scenario_type.value,
            view=view.value,
            outcome=outcome,
            candidate_id=candidate_id,
            abstention_reason=reason,
            fallback_only=fallback_only,
            fallback_selected=bool(artifact.provenance.get("selected_is_fallback")),
            reference_abstains=reference_abstains,
            reference_agreement=agreement,
        )

    if artifact.status == DecisionStatus.ERROR:
        return result("error", "not_applicable:error")

    if artifact.status == DecisionStatus.DECISION:
        candidate_id = artifact.selected_candidate_id
    elif fallback_only and view == View.SENSITIVITY:
        candidate_id = artifact.provenance["fallback_candidate_id"]
    else:
        reason = FALLBACK_ONLY if fallback_only else artifact.abstention_reason
        return result("abstention", "not_applicable:copilot_abstained", reason=reason)

    # Same order as metrics.score_scenario: reference abstention before mapping.
    if reference_abstains:
        agreement = "not_applicable:ground_truth_abstains"
    else:
        mapped = bridge(artifact.scenario_type, candidate_id)
        if mapped.status == BridgeMappingStatus.UNMAPPED:
            agreement = "not_applicable:no_reference_equivalent"
        elif mapped.oracle_candidate_id == ground_truth_record["ground_truth_decision"]:
            agreement = "agree"
        else:
            agreement = "disagree"
    return result("decision", agreement, candidate_id=candidate_id)


def summarize(outcomes: list[CopilotOutcome]) -> dict:
    """Counts for one view. `not_applicable` cases are in neither term of the
    agreement rate, and are always listed."""
    total = len(outcomes)
    decisions = [o for o in outcomes if o.outcome == "decision"]
    abstentions = [o for o in outcomes if o.outcome == "abstention"]
    agree = sum(o.reference_agreement == "agree" for o in outcomes)
    disagree = sum(o.reference_agreement == "disagree" for o in outcomes)
    scoreable = agree + disagree
    table = Counter((o.outcome == "abstention", o.reference_abstains) for o in decisions + abstentions)
    return {
        "total": total,
        "errors": sum(o.outcome == "error" for o in outcomes),
        "abstentions": len(abstentions),
        "abstentions_by_reason": dict(Counter(o.abstention_reason for o in abstentions)),
        "fallback_only": sum(o.fallback_only for o in outcomes),
        "decisions": len(decisions),
        "fallback_selections": sum(o.fallback_selected for o in decisions),
        "agree": agree,
        "disagree": disagree,
        "not_applicable": dict(
            Counter(o.reference_agreement for o in outcomes if o.reference_agreement.startswith("not_applicable"))
        ),
        "agreement": {
            "numerator": agree,
            "denominator": scoreable,
            "rate": agree / scoreable if scoreable else None,  # None = undefined
        },
        "scoreable_fraction": scoreable / total if total else None,
        "abstention_table": {  # errors excluded
            "both_abstain": table[(True, True)],
            "copilot_only_abstains": table[(True, False)],
            "reference_only_abstains": table[(False, True)],
            "neither_abstains": table[(False, False)],
        },
    }


def report(artifacts: list[CopilotDecisionArtifact], ground_truth_by_id: dict[str, dict]) -> dict:
    """Both views together, overall and per scenario type -- the only report
    entry point, so the sensitivity view is never published without the primary."""
    views = {}
    for view in View:  # PRIMARY first
        outcomes = [classify_outcome(a, ground_truth_by_id[a.scenario_id], view) for a in artifacts]
        views[view.value] = {
            "overall": summarize(outcomes),
            "by_scenario_type": {
                scenario_type: summarize([o for o in outcomes if o.scenario_type == scenario_type])
                for scenario_type in sorted({o.scenario_type for o in outcomes})
            },
        }
    return views
