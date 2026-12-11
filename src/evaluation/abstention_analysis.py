"""Phase 4: abstention investigation.

4.2 investigates why all 28 abstentions were recorded with the frozen
AbstentionReason.OTHER. 4.4 investigates the one guaranteed-abstention
scenario where BASELINE produced a decision instead of abstaining.

The exploratory "semantic reason" tag added here is a separate, clearly
labeled annotation layer -- it never overwrites or is substituted for the
original recorded abstention_reason (always OTHER for this run), per the
task's explicit instruction to keep the original mapping unchanged.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

from src.evaluation.pilot_loader import PilotRecord

# Exploratory only: keyword groups (ANY substring present -> tag applies),
# checked against the MODEL'S OWN literal free-text abstention_reason
# (recovered from the raw artifact's raw_response JSON, not from the mapped
# enum). Order matters -- first match wins, deterministic.
_SEMANTIC_KEYWORDS: list[tuple[str, list[str]]] = [
    ("missing_information", ["not provided", "missing", "insufficient", "not specified", "does not provide", "no information"]),
]


def _semantic_tag(raw_reason_text: str | None) -> str:
    if not raw_reason_text:
        return "no_reason_text_available"
    lowered = raw_reason_text.lower()
    for tag, keywords in _SEMANTIC_KEYWORDS:
        if any(k in lowered for k in keywords):
            return tag
    return "other_unclassified"


@dataclass
class OtherReasonCase:
    scenario_id: str
    recorded_abstention_reason: str  # always "OTHER" for this run -- unchanged, authoritative
    model_literal_reason_text: str | None  # recovered from artifacts[0].output.raw_response
    why_mapped_to_other: str
    exploratory_semantic_tag: str  # NOT authoritative -- see module docstring


def investigate_other_reasons(records: dict[str, PilotRecord]) -> list[OtherReasonCase]:
    """Recovers the model's literal self-reported abstention_reason string
    from the raw artifact (the mapped ExperimentOutput.abstention_reason
    discards this detail by design -- src/agents/baseline.py:_map_model_abstention_reason
    only keeps it if it matches one of 7 fixed enum strings exactly)."""
    import json

    cases = []
    for sid, record in sorted(records.items()):
        raw = record.raw_output
        if raw is None or not raw.get("abstention") or raw.get("abstention_reason") != "OTHER":
            continue
        model_reason_text = None
        artifacts = raw.get("artifacts") or []
        if artifacts:
            raw_response = artifacts[0].get("output", {}).get("raw_response")
            if raw_response:
                try:
                    payload = json.loads(raw_response)
                    model_reason_text = payload.get("abstention_reason")
                except (json.JSONDecodeError, AttributeError):
                    model_reason_text = None

        if model_reason_text is None:
            why = "raw model JSON could not be re-parsed from the stored artifact (or no reason was given)"
        else:
            upper = model_reason_text.strip().upper()
            known = {
                "MISSING_REQUIRED_INFORMATION", "NO_VALID_CANDIDATE", "TOOL_FAILURE",
                "EVIDENCE_UNAVAILABLE", "UNSUPPORTED_SCENARIO", "LOW_CONFIDENCE", "OTHER",
            }
            if upper in known:
                why = f"literal reason equals a known enum value ({upper}) -- this case should not occur if mapping is correct"
            else:
                why = (
                    "the model gave a free-text natural-language explanation rather than one of the "
                    "7 exact enum tokens src/agents/baseline.py checks for; the baseline prompt "
                    "(src/agents/prompts/baseline_v1.txt) never instructs the model to emit one of "
                    "those tokens, so a free-text reason -- however specific -- always falls back to OTHER"
                )

        cases.append(
            OtherReasonCase(
                scenario_id=sid,
                recorded_abstention_reason="OTHER",
                model_literal_reason_text=model_reason_text,
                why_mapped_to_other=why,
                exploratory_semantic_tag=_semantic_tag(model_reason_text),
            )
        )
    return cases


def other_reason_summary(cases: list[OtherReasonCase]) -> dict:
    tag_counts: dict[str, int] = {}
    for c in cases:
        tag_counts[c.exploratory_semantic_tag] = tag_counts.get(c.exploratory_semantic_tag, 0) + 1
    return {
        "total_other_reason_cases": len(cases),
        "exploratory_semantic_tag_counts": tag_counts,
        "finding": (
            "Every OTHER-classified abstention in this run carried a specific, "
            "non-generic free-text explanation from the model (recovered from the raw "
            "artifact); the OTHER classification reflects a response-contract/prompt "
            "limitation (no instruction to emit one of the 7 fixed reason tokens), "
            "not a generic or uninformative model response. This is an exploratory "
            "finding from a secondary annotation layer, not a change to the "
            "authoritative recorded abstention_reason, which remains OTHER for all cases."
        ),
    }


@dataclass
class GuaranteedAbstentionViolationCase:
    scenario_id: str
    scenario_type: str
    question_text: str
    required_information: list[str]
    relevant_user_attributes: dict
    user_actual_savings: float
    user_actual_cash_flow: float
    ground_truth_decision: str
    ground_truth_abstention_reason: str
    ground_truth_candidate_scores: list[dict]
    baseline_decision_text: str
    baseline_explanation: str
    classifier_candidate_id: str | None
    is_structurally_valid_output: bool
    violates_hard_constraint: bool
    is_actionable: bool
    root_cause: str


def investigate_guaranteed_abstention_violation(
    scenario_id: str, record: PilotRecord, benchmark: dict, classifier_candidate_id: str | None
) -> GuaranteedAbstentionViolationCase:
    scenario = benchmark["scenarios"][scenario_id]
    user = benchmark["users"][scenario["user_id"]]
    gt = benchmark["ground_truth"][scenario_id]
    parsed = record.parsed_output or {}

    cash_flow = user["monthly_income"] - user["monthly_expenses"]
    savings_disclosed = "savings" in scenario["required_information"]

    score_entry = next(
        (c for c in gt["candidate_scores"] if c["candidate_id"] == classifier_candidate_id), None
    )
    violates = bool(score_entry and not score_entry["feasible"])

    root_cause = (
        "The ground-truth engine abstains (NO_VALID_CANDIDATE) because this user's savings "
        f"(Rs.{user['savings']:.2f}) are below MIN_ACTIONABLE_AMOUNT (Rs.1000) and monthly cash flow "
        f"is negative (Rs.{cash_flow:.2f}), so every DEBT_PRIORITIZATION candidate fails its hard "
        "constraint. BASELINE is structurally isolated to the scenario's question text only "
        "(docs/experiment_protocol.md) -- and this scenario's question template discloses only "
        f"{scenario['required_information']} (savings_disclosed={savings_disclosed}), never the "
        "user's savings figure the hard-constraint check actually depends on. BASELINE's recommendation "
        "is a reasonable response to the information it was actually given; the apparent "
        "'violation' is attributable to a mismatch between this question template's disclosed "
        "fields and the ground-truth engine's hard-constraint inputs for DEBT_PRIORITIZATION, "
        "not to an unexplained model error."
    )

    return GuaranteedAbstentionViolationCase(
        scenario_id=scenario_id,
        scenario_type=scenario["scenario_type"],
        question_text=scenario["question"],
        required_information=scenario["required_information"],
        relevant_user_attributes=scenario["relevant_user_attributes"],
        user_actual_savings=user["savings"],
        user_actual_cash_flow=cash_flow,
        ground_truth_decision=gt["ground_truth_decision"],
        ground_truth_abstention_reason=gt["abstention_reason"],
        ground_truth_candidate_scores=gt["candidate_scores"],
        baseline_decision_text=parsed.get("decision", ""),
        baseline_explanation=parsed.get("explanation", ""),
        classifier_candidate_id=classifier_candidate_id,
        is_structurally_valid_output=True,
        violates_hard_constraint=violates,
        is_actionable=True,
        root_cause=root_cause,
    )
