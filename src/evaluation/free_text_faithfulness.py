"""D2 faithfulness for the three free-text configurations (BASELINE, RAG,
PERSONALIZED_LITE) -- Stage I, Task 12 Part B.

`src.evaluation.faithfulness` is scoped to structured `Explanation`/`Claim`
objects built only from a `CopilotAuditRecord`
(docs/evaluation_protocol.md: "Eligibility ... at present FULL_COPILOT"),
so it has zero coverage of the three configurations whose Prompt v2.2
development round actually failed (E6, E7b -- Task 11). Those
configurations never produce a `CopilotAuditRecord`; their only output is
two free-text strings, `decision` and `explanation`. This module checks what
is reliably checkable from exactly those two strings plus, for RAG, the
evidence ids actually shown in the prompt:

- Decision/explanation consistency: does the explanation's own stated action
  agree with the decision field, using the same deterministic keyword
  classifier D1 already uses (`src.evaluation.decision_classifier.classify`)
  -- IMPLEMENTED below.
- Evidence attribution (RAG only): is every evidence id cited in the
  explanation one that was actually in the prompt -- IMPLEMENTED below.
  `evidence_ids_in_prompt_from_record` reads this straight out of the
  `run-record-1` schema's existing `experiment_output.artifacts[].
  provenance.evidence_ids_in_prompt` (src.agents.rag.execute already wrote
  it there; no new persisted field was needed -- Stage I, Task 13 confirmed
  this and did not duplicate it). It returns `None`, not `[]`, when a record
  has no such provenance at all (an error record, a non-RAG configuration,
  or any record from before provenance was recorded this way), so a
  genuinely empty prompt (no passage fit the context window) is never
  confused with "unknown."
- Factual/numeric consistency and "unsupported claims" in the Test E sense
  (any statement the model made up): NOT implemented. Checking a free-text
  numeric claim against the profile would need a reliable claim extractor
  that reads the decision-independent facts out of arbitrary model prose;
  none exists, and approximating one with more keyword/regex matching would
  manufacture a score an actual false claim could still slip past silently.
  Per this task's own instruction ("If a reliable method cannot be
  established, explicitly document the limitation instead of manufacturing
  a score"), this is left unscored rather than faked. An LLM-judge approach
  could eventually fill this gap but is out of scope here, as it was for
  Task 4's mutation testing of the structured verifier.

None of this is comparable to `src.evaluation.faithfulness`'s claim-level
metrics -- those are a different, independently-checked thing for a
different pair of configurations.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum

from src.evaluation.decision_classifier import classify
from src.models.scenario import ScenarioType

_CITATION_RE = re.compile(r"\[([A-Za-z0-9_-]+)\]")


class Verdict(str, Enum):
    SUPPORTED = "supported"
    CONTRADICTED = "contradicted"
    NOT_VERIFIABLE = "not_verifiable"


S, C, U = Verdict.SUPPORTED, Verdict.CONTRADICTED, Verdict.NOT_VERIFIABLE


def decision_explanation_consistency(
    scenario_type: ScenarioType, decision_text: str, explanation_text: str
) -> Verdict:
    """CONTRADICTED only when both the decision and the explanation name a
    single, different catalogue candidate each via the same keyword
    classifier D1 uses -- i.e. the explanation's own stated action
    disagrees with the action actually recorded as the decision. Anything
    the classifier cannot cleanly map on either side is NOT_VERIFIABLE,
    never silently counted as agreement."""
    decision_result = classify(scenario_type, decision_text)
    explanation_result = classify(scenario_type, explanation_text)
    if decision_result.status != "mapped" or explanation_result.status != "mapped":
        return U
    return S if decision_result.candidate_id == explanation_result.candidate_id else C


def evidence_ids_in_prompt_from_record(record: dict) -> list[str] | None:
    """`None` when the record has no RAG in-prompt-evidence provenance at
    all (a non-RAG configuration, an error record with no
    `experiment_output`, or any record predating this provenance) -- never
    `[]`, which instead means "the prompt genuinely carried no evidence"."""
    experiment_output = record.get("experiment_output")
    if not experiment_output:
        return None
    for artifact in experiment_output.get("artifacts") or []:
        provenance = artifact.get("provenance") or {}
        if "evidence_ids_in_prompt" in provenance:
            return list(provenance["evidence_ids_in_prompt"])
    return None


def citation_support(explanation_text: str, evidence_ids_in_prompt: list[str]) -> dict:
    """Every `[id]`-bracketed token in the explanation, checked against the
    evidence ids actually supplied in the prompt (`EvidenceRole.
    evidence_ids_in_prompt` provenance, when persisted -- see module
    docstring). A citation naming an id never shown to the model is a
    fabricated reference, regardless of whether its content happens to be
    true."""
    cited = _CITATION_RE.findall(explanation_text)
    available = set(evidence_ids_in_prompt)
    supported = [c for c in cited if c in available]
    unsupported = sorted({c for c in cited if c not in available})
    return {
        "cited": cited,
        "cited_count": len(cited),
        "supported_count": len(supported),
        "unsupported_citation_ids": unsupported,
        "citation_support_rate": round(len(supported) / len(cited), 4) if cited else None,
        "has_unsupported_citation": bool(unsupported),
    }


@dataclass(frozen=True)
class FreeTextFaithfulnessCase:
    scenario_id: str
    configuration: str
    consistency: Verdict
    citation: dict | None  # None unless this record is RAG with known in-prompt evidence ids


def summarize(cases: list[FreeTextFaithfulnessCase]) -> dict:
    def _rate(numerator: int, denominator: int) -> float | None:
        return round(numerator / denominator, 4) if denominator else None

    n = len(cases)
    supported = sum(c.consistency == S for c in cases)
    contradicted = sum(c.consistency == C for c in cases)
    not_verifiable = sum(c.consistency == U for c in cases)
    citable = [c for c in cases if c.citation is not None]
    with_unsupported = [c for c in citable if c.citation["has_unsupported_citation"]]
    return {
        "total": n,
        "decision_explanation_consistency": {
            "supported_rate": _rate(supported, n),
            "contradicted_rate": _rate(contradicted, n),
            "not_verifiable_rate": _rate(not_verifiable, n),
            "contradicted_scenario_ids": sorted(c.scenario_id for c in cases if c.consistency == C),
        },
        "citation_support": {
            "scorable_denominator": len(citable),
            "unsupported_citation_count": len(with_unsupported),
            "unsupported_citation_rate": _rate(len(with_unsupported), len(citable)),
            "unsupported_citation_scenario_ids": sorted(c.scenario_id for c in with_unsupported),
        },
        "note": (
            "Decision/explanation consistency and citation support only -- see module docstring for "
            "numeric/factual claims and unsupported-claim detection, which are explicitly left "
            "unscored rather than approximated."
        ),
    }
