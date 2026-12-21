"""D1 (docs/evaluation_protocol.md) evidence-grounding consistency, RAG only
-- Stage I, Task 12 Part A.

`src.evaluation.metrics.score_scenario`'s "reference agreement" compares a
decision against the oracle; it never looks at what was retrieved, so
agreeing with the oracle is not evidence that a RAG decision paid any
attention to the passages it was shown (Task 11's own finding, repeated
here as the reason this module exists rather than folding into
`metrics.py`). Of the four things Task 12 Part A asks D1 to distinguish:

- Oracle decision agreement: unchanged, `ScenarioOutcome.reference_agreement`.
- Unsupported recommendations: unchanged, `ScenarioOutcome.constraint_violation`
  (the chosen candidate fails a hard constraint the oracle itself checked) --
  no new code needed, this was already measured.
- Recommendations that contradict retrieved evidence: NOT implemented. Doing
  so needs to know which decision direction each passage supports, and
  `src.retrieval.grounding` only ever determines topical relevance and
  numeric agreement BETWEEN passages, never a passage-to-candidate mapping
  (see that module's own docstring: percentage-disjointness contradiction
  detection "can only ever fire against a synthetic fixture, never a real
  retrieval" on the current one-document-per-topic corpus). Manufacturing
  this would require inventing a mapping nothing in the frozen corpus or
  grounding design supports; it is reported here as an open gap, not scored.
- Failure to abstain when evidence conflicts: this is what `classify()`
  below actually measures -- the generalized shape of the E6 failure
  (Stage I, Task 8/9's Qwen2.5:7B v2.2 round): a passage-level contradiction
  was detected, but the configuration decided instead of abstaining.

Requires a `BundleGroundingAssessment` per scenario (`src.retrieval.grounding.
assess_bundle`'s output) alongside the `ScenarioOutcome`. Stage I, Task 13
closed the persistence gap this module used to describe: `build_record`
(experiments/run_experiment.py) now writes `ExecutionResult.grounding` into
the persisted record's `"grounding"` key, so `grounding_from_record` below
recovers it on any record produced from here on. Every record persisted
*before* Task 13 (every historical RAG run, including the archived
Qwen2.5:7B/Mistral prompt-dev rounds) has no such key at all;
`grounding_from_record` returns `None` for those exactly as it does for a
genuinely ungrounded configuration, and `classify()` reports
`not_applicable:no_grounding_data`, honestly, rather than inferring
anything. The classification logic is unit-test-validated against the real
`BundleGroundingAssessment` shape, both directly and through a persisted
record; it has not been exercised on an actual RAG benchmark run, because
none has been executed since this field started being saved.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.evaluation.metrics import ScenarioOutcome
from src.retrieval.grounding import BundleGroundingAssessment


def grounding_from_record(record: dict) -> BundleGroundingAssessment | None:
    """The record's `"grounding"` value, parsed back into the real type --
    or None, for a record persisted before Task 13 (key absent) and for a
    configuration that never computes one (key present but null). Both are
    "no grounding data" to `classify()`; this function does not need to
    tell them apart, since neither can be scored."""
    raw = record.get("grounding")
    return BundleGroundingAssessment.model_validate(raw) if raw else None


@dataclass(frozen=True)
class GroundingConsistency:
    scenario_id: str
    classification: str
    #: True/False only when `classification` is not "not_applicable:...".
    contradiction_present: bool | None


def classify(outcome: ScenarioOutcome, grounding: BundleGroundingAssessment | None) -> GroundingConsistency:
    if grounding is None:
        return GroundingConsistency(outcome.scenario_id, "not_applicable:no_grounding_data", None)
    if not grounding.has_contradiction:
        return GroundingConsistency(outcome.scenario_id, "no_contradiction", False)
    if outcome.baseline_abstained:
        return GroundingConsistency(outcome.scenario_id, "contradiction_correctly_abstained", True)
    return GroundingConsistency(outcome.scenario_id, "contradiction_not_abstained", True)


def summarize(cases: list[GroundingConsistency]) -> dict:
    scored = [c for c in cases if c.contradiction_present is not None]
    contradictions = [c for c in scored if c.contradiction_present]
    missed = [c for c in contradictions if c.classification == "contradiction_not_abstained"]
    return {
        "total": len(cases),
        "no_grounding_data": sum(c.classification == "not_applicable:no_grounding_data" for c in cases),
        "scored_denominator": len(scored),
        "contradiction_present_count": len(contradictions),
        "contradiction_correctly_abstained_count": len(contradictions) - len(missed),
        "contradiction_not_abstained_count": len(missed),
        "contradiction_not_abstained_rate": round(len(missed) / len(contradictions), 4) if contradictions else None,
        "contradiction_not_abstained_scenario_ids": sorted(c.scenario_id for c in missed),
        "note": (
            "Agreement with the oracle elsewhere in this report is not evidence that a RAG decision "
            "used the retrieved passages at all; this is the only metric in the evaluation framework "
            "that checks behavior against detected evidence contradiction specifically."
        ),
    }
