"""A fixed, rule-based, measurement-only classifier mapping a free-form
`decision` text -- from any of the three free-text configurations
(BASELINE, RAG, PERSONALIZED_LITE; see src.evaluation.metrics.
FREE_TEXT_CONFIGURATIONS) -- onto the deterministic ground-truth engine's
bounded candidate catalogue (src/decision/candidate_catalogue.py).

Why this exists: BASELINE's prompt (src/agents/prompts/baseline_v1.txt) asks
for "a short phrase naming your recommended action," not a catalogue
candidate_id -- Configurations 1-2 were always going to need this, per
docs/experiment_design.md: "Configurations 1-2 need their free-form output
mapped onto a catalogue ID by one fixed, measurement-only classifier before
D1 accuracy can be scored at all -- that classifier is not part of the
system under test." This module is that classifier, built now because it
did not exist before this evaluation stage. `classify()` takes only
`(scenario_type, decision_text)`, with no configuration-specific branch, so
it applies unchanged to PERSONALIZED_LITE's free text as well (Stage I,
Task 7B) -- PERSONALIZED_LITE's prompt was not among the two configurations
docs/experiment_design.md originally anticipated, but its `decision` field
is the same free-text shape, so the same classifier is appropriate.

It is keyword/substring matching only -- deliberately simple, fully
auditable by reading this file, and NOT a model of financial reasoning. It
operates only on the `decision` field, never the `explanation`, so it
measures what BASELINE literally named as its action, not a broader reading
of its prose. A decision text matching more than one candidate's keyword set
is reported as "ambiguous" (with every matched candidate listed), and text
matching none is reported as "unmapped" -- neither is silently forced into a
single candidate.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.decision.candidate_catalogue import CANDIDATE_CATALOGUE
from src.models.scenario import ScenarioType

# Each candidate_id maps to a list of keyword groups; a group is itself a
# list of substrings that must ALL be present (AND) for the group to match.
# A candidate matches if ANY of its groups match (OR). All matching is on
# lowercased decision text with hyphens normalized to spaces.
_KEYWORDS: dict[ScenarioType, dict[str, list[list[str]]]] = {
    ScenarioType.BUDGETING: {
        "INCREASE_SAVINGS": [["increase", "saving"], ["save more"], ["boost", "saving"]],
        "MAINTAIN_CURRENT_SAVINGS": [["maintain"], ["no change"], ["keep current"]],
        "REDUCE_EXPENSES_FIRST": [["expense"], ["cut spending"], ["reduce spending"], ["lower spending"]],
    },
    ScenarioType.DEBT_PRIORITIZATION: {
        "REPAY_LOAN": [["pay", "loan"], ["repay"], ["payoff", "loan"], ["pay off debt"], ["pay down debt"]],
        "INVEST": [["invest"]],
        "SPLIT_DEBT_AND_INVESTMENT": [["split"]],
        "BUILD_EMERGENCY_FUND_FIRST": [["emergency fund"]],
    },
    ScenarioType.EMERGENCY_FUND: {
        "BUILD_TO_3_MONTHS": [["3 month"], ["three month"]],
        "BUILD_TO_6_MONTHS": [["6 month"], ["six month"]],
        "BUILD_TO_9_MONTHS": [["9 month"], ["nine month"]],
        "MAINTAIN_CURRENT": [["maintain"], ["sufficient"], ["adequate"], ["enough"], ["keep current"]],
    },
    ScenarioType.INVESTMENT_ALLOCATION: {
        "AGGRESSIVE": [["aggressive"], ["high risk"]],
        "GROWTH": [["growth"]],
        "BALANCED": [["balanced"], ["balance"]],
        "MODERATE": [["moderate"]],
        "CONSERVATIVE": [["conservative"], ["low risk"]],
    },
    ScenarioType.RETIREMENT: {
        "ON_TRACK": [["on track"]],
        "INCREASE_RETIREMENT_SAVING": [["increase", "retirement"], ["increase", "saving"], ["save more"]],
        "REDUCE_RETIREMENT_SPENDING_TARGET": [["reduce", "target"], ["lower", "target"], ["adjust", "target"]],
        "EXTEND_RETIREMENT_HORIZON": [["extend"], ["delay retirement"], ["work longer"]],
    },
}


@dataclass(frozen=True)
class ClassificationResult:
    scenario_type: str
    decision_text: str
    status: str  # "mapped" | "ambiguous" | "unmapped"
    candidate_id: str | None  # set only when status == "mapped"
    matched_candidates: list[str]


def _normalize(text: str) -> str:
    return text.lower().replace("-", " ").replace("_", " ")


def classify(scenario_type: ScenarioType, decision_text: str) -> ClassificationResult:
    normalized = _normalize(decision_text)
    keyword_map = _KEYWORDS[scenario_type]
    # Deterministic order: the catalogue's own fixed candidate order.
    matched: list[str] = []
    for candidate_id in CANDIDATE_CATALOGUE[scenario_type]:
        groups = keyword_map.get(candidate_id)
        if groups is None:  # ABSTAIN has no keyword group -- never classifier-matched
            continue
        if any(all(term in normalized for term in group) for group in groups):
            matched.append(candidate_id)

    if len(matched) == 1:
        return ClassificationResult(scenario_type.value, decision_text, "mapped", matched[0], matched)
    if len(matched) == 0:
        return ClassificationResult(scenario_type.value, decision_text, "unmapped", None, [])
    return ClassificationResult(scenario_type.value, decision_text, "ambiguous", None, matched)
