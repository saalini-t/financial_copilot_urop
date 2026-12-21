"""D4 -- Abstention (docs/evaluation_protocol.md), configuration-agnostic.

Abstention precision/recall were already specified; this module adds F1,
false-abstention rate and missed-abstention rate on the same confusion
matrix, and makes all five of them computable from either outcome shape
(`src.evaluation.metrics.ScenarioOutcome` for the three free-text
configurations, `src.evaluation.copilot_outcomes.CopilotOutcome` for the two
deterministic ones) through one normalized `AbstentionCase`, so "abstention
precision" never means two different things depending on which module
produced the record (Stage I, Task 12, Part D).

Errors are excluded from every denominator here, not folded into either
abstained or decided -- a software failure is neither a reasoned abstention
nor a substantive decision.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.evaluation.copilot_outcomes import CopilotOutcome
from src.evaluation.metrics import ScenarioOutcome


@dataclass(frozen=True)
class AbstentionCase:
    scenario_id: str
    configuration: str
    model_abstained: bool
    reference_abstains: bool
    #: The configuration's own self-reported reason (free text for the three
    #: LLM configurations, the engine's own enum for the two deterministic
    #: ones) when it abstained; verbatim, not bucketed into a fixed taxonomy
    #: -- see the module docstring of src.evaluation.abstention_analysis for
    #: why forcing free text into fixed tokens would misrepresent it.
    abstention_reason: str | None


def from_scenario_outcome(outcome: ScenarioOutcome) -> AbstentionCase:
    """`outcome.baseline_abstained=False` with no decision text and no
    classifier status is a collapsed-to-abstention model/backend error for
    the free-text configurations (src.agents._llm_agent.call_model always
    sets abstention=True on ERROR) -- so every ScenarioOutcome is already
    either a genuine abstention or a genuine decision; nothing is excluded
    here. A caller who wants errors kept out of D4 at all can filter on
    `baseline_abstention_reason in ("TOOL_FAILURE", "OTHER")` beforehand,
    but this module does not assume that choice."""
    return AbstentionCase(
        scenario_id=outcome.scenario_id,
        configuration=outcome.configuration,
        model_abstained=outcome.baseline_abstained,
        reference_abstains=outcome.ground_truth_abstains,
        abstention_reason=outcome.baseline_abstention_reason,
    )


def from_copilot_outcome(outcome: CopilotOutcome, configuration: str) -> AbstentionCase | None:
    """`configuration` is "personalized" or "full_copilot" -- `CopilotOutcome`
    itself does not say which (it is built from a bare
    `CopilotDecisionArtifact` list the caller already knows the source of),
    so the label is supplied rather than guessed. None for an
    `outcome=="error"` record -- excluded by the caller before it ever
    reaches the confusion matrix, the same way a filtered list comprehension
    would read if this were inlined."""
    if outcome.outcome == "error":
        return None
    return AbstentionCase(
        scenario_id=outcome.scenario_id,
        configuration=f"{configuration}:{outcome.view}",
        model_abstained=outcome.outcome == "abstention",
        reference_abstains=outcome.reference_abstains,
        abstention_reason=outcome.abstention_reason,
    )


def _rate(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 4) if denominator else None


def confusion(cases: list[AbstentionCase]) -> dict:
    """The full D4 confusion matrix. Precision/recall are as specified in
    docs/evaluation_protocol.md; F1, false-abstention rate and
    missed-abstention rate are this task's additions on the same four
    counts. Every rate is explicit numerator/denominator, None on a zero
    denominator -- never silently 0 or 1."""
    if cases:
        configurations = {c.configuration for c in cases}
        if len(configurations) > 1:
            raise ValueError(f"cases mix configurations {sorted(configurations)}; never pool across configurations")

    tp = sum(c.model_abstained and c.reference_abstains for c in cases)  # correct abstention
    fp = sum(c.model_abstained and not c.reference_abstains for c in cases)  # false abstention
    fn = sum(not c.model_abstained and c.reference_abstains for c in cases)  # missed abstention
    tn = sum(not c.model_abstained and not c.reference_abstains for c in cases)  # correct substantive decision

    precision = _rate(tp, tp + fp)  # abstention precision: correct abstentions / total abstentions issued
    recall = _rate(tp, tp + fn)  # abstention recall: correct abstentions / cases the oracle requires abstention
    f1 = round(2 * precision * recall / (precision + recall), 4) if precision and recall and (precision + recall) else None

    return {
        "total": len(cases),
        "confusion_matrix": {
            "true_positive_correct_abstention": tp,
            "false_positive_false_abstention": fp,
            "false_negative_missed_abstention": fn,
            "true_negative_correct_decision": tn,
        },
        "abstention_precision": {"numerator": tp, "denominator": tp + fp, "rate": precision},
        "abstention_recall": {"numerator": tp, "denominator": tp + fn, "rate": recall},
        "abstention_f1": f1,
        "false_abstention_rate": {
            "numerator": fp,
            "denominator": fp + tn,
            "rate": _rate(fp, fp + tn),
            "note": "Of cases the oracle does NOT require abstention on, the share the configuration abstained on anyway.",
        },
        "missed_abstention_rate": {
            "numerator": fn,
            "denominator": fn + tp,
            "rate": _rate(fn, fn + tp),
            "note": "Of cases the oracle DOES require abstention on, the share the configuration decided on instead "
            "(the E6/E7b failure shape: a reasoned-sounding or fabricated decision where the reference assessment "
            "requires abstention).",
        },
        "false_abstention_scenario_ids": sorted(c.scenario_id for c in cases if c.model_abstained and not c.reference_abstains),
        "missed_abstention_scenario_ids": sorted(c.scenario_id for c in cases if not c.model_abstained and c.reference_abstains),
    }


def breakdown_by_reason(cases: list[AbstentionCase]) -> dict:
    """False/missed abstentions grouped by the configuration's own
    self-reported reason (false abstentions) -- missed abstentions have no
    such reason by definition, so they are listed by scenario_id only, to
    be cross-referenced against the oracle's own reason on
    ScenarioOutcome.ground_truth_abstention_reason / the ground-truth file
    directly."""
    false_abstentions = [c for c in cases if c.model_abstained and not c.reference_abstains]
    reasons: dict[str, int] = {}
    for c in false_abstentions:
        key = c.abstention_reason or "no_reason_recorded"
        reasons[key] = reasons.get(key, 0) + 1
    return {
        "false_abstention_reason_counts": reasons,
        "missed_abstention_scenario_ids": sorted(c.scenario_id for c in cases if not c.model_abstained and c.reference_abstains),
    }
