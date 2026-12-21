"""D5 -- decision reproducibility (Stage I, Task 18).

`docs/evaluation_protocol.md`'s D5 names three sub-metrics: audit
completeness, provenance completeness, and decision reproducibility. Only
the third is implemented here. The other two are not implemented -- both
require a researcher decision this module does not make (which audit
fields count as "required"; whether a metric that is 1.0 by construction,
given `src.explanation.generate`'s "reads only the record" guarantee, is
worth reporting at all). See
`docs/paper_revision/stage_i/task18_prebenchmark_readiness_audit.md`,
section 4.

Decision reproducibility needs no invented definition: `rank()` is a pure
function of fields `CopilotDecisionArtifact` already logs in full
(`candidate_evaluations`, `scenario_type`). Replaying it and comparing the
replayed winner against the artifact's own recorded `selected_candidate_id`
is a zero-invention correctness check on the copilot's own ranking step --
it says nothing about whether that ranking is itself financially correct.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.decision_engine.contracts import CopilotDecisionArtifact, DecisionStatus
from src.decision_engine.ranking import rank


@dataclass(frozen=True)
class ReproducibilityCase:
    scenario_id: str
    reproduced: bool
    recorded_winner: str | None
    replayed_winner: str | None


def check(artifact: CopilotDecisionArtifact) -> ReproducibilityCase | None:
    """None iff `artifact.status` is not DECISION -- nothing to reproduce
    for an abstention or an error."""
    if artifact.status != DecisionStatus.DECISION:
        return None
    replayed_winner, _, _, _ = rank(artifact.candidate_evaluations, artifact.scenario_type)
    return ReproducibilityCase(
        scenario_id=artifact.scenario_id,
        reproduced=replayed_winner == artifact.selected_candidate_id,
        recorded_winner=artifact.selected_candidate_id,
        replayed_winner=replayed_winner,
    )


def summarize(cases: list[ReproducibilityCase]) -> dict:
    total = len(cases)
    if total == 0:
        return {
            "total": 0,
            "reproducibility_rate": None,
            "note": "no decided cases to check -- undefined, not zero",
        }
    reproduced = sum(c.reproduced for c in cases)
    return {
        "total": total,
        "reproducibility_rate": {
            "numerator": reproduced,
            "denominator": total,
            "rate": reproduced / total,
        },
        "non_reproducing_scenario_ids": [c.scenario_id for c in cases if not c.reproduced],
    }
