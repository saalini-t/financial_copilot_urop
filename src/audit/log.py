"""The copilot's audit record and its persistence
(docs/end_to_end_integration_spec.md section 6).

Wraps the decision artifact unmodified, so nullable confidence and the
decision / abstention / error distinction survive serialization as they are.

`retrieval` records what was retrieved. `evidence_role` says what, if
anything, was done with it: "availability_gate_only" is the original Stage
C/D behaviour (retrieval had to succeed; the passages played no part in the
decision beyond that). "grounding_assessed" (Stage I, Task 3) means
`grounding` holds a genuine per-item relevance/trust/contradiction
assessment (src.retrieval.grounding), and `decision.evidence_references`
names the evidence that actually supported the selected candidate's
scenario topic -- still never a candidate score, hard-constraint verdict,
or ranking input (those stay deterministic, unaffected by evidence content).

`premise_assessment` (Stage I, Task 3C) additionally records whether
relevant evidence numerically supports or contradicts one hard-coded
scoring assumption, for the one scenario type that registers a premise
(src.retrieval.grounding.PREMISES). A genuine contradiction is the one
thing that can make evidence content change the decision outcome -- by
abstaining, never by altering a score or constraint.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from src.decision_engine.contracts import CopilotDecisionArtifact
from src.models.artifacts import ToolTraceEntry
from src.retrieval.evidence import EvidenceBundle
from src.retrieval.grounding import BundleGroundingAssessment, PremiseAssessment


class CopilotAuditRecord(BaseModel):
    experiment_id: str
    run_id: str
    user_id: str
    question: str
    decision: CopilotDecisionArtifact

    profile_fingerprint: str | None = None
    profile_fields: dict | None = Field(default=None, description="The validated profile used; None if it never validated")
    missing_fields: list[str] = Field(default_factory=list)
    invalid_fields: list[str] = Field(default_factory=list)
    unestablished_fields: list[str] = Field(
        default_factory=list,
        description="Collections that were absent, null or incomplete. Not 'none': excluded from the profile and features",
    )
    unknown_fields: list[str] = Field(default_factory=list)
    tool_traces: list[ToolTraceEntry] = Field(default_factory=list)
    retrieval: EvidenceBundle | None = None
    evidence_role: Literal["availability_gate_only", "grounding_assessed"] = Field(
        default="availability_gate_only",
        description="'availability_gate_only': retrieval success was required, but played no further part. "
        "'grounding_assessed': see `grounding` for the per-item relevance/trust/contradiction assessment.",
    )
    grounding: BundleGroundingAssessment | None = Field(
        default=None, description="Set iff evidence_role == 'grounding_assessed'"
    )
    premise_assessment: PremiseAssessment | None = Field(
        default=None,
        description="Stage I, Task 3C: whether relevant evidence supports or contradicts the one "
        "evidence-checkable scoring assumption registered for this scenario type, if any "
        "(src.retrieval.grounding.PREMISES). NOT_APPLICABLE for every scenario type but RETIREMENT today.",
    )
    catalogue_version: str
    code_fingerprint: str = Field(description="SHA-256 of the decision-affecting source files")
    failed_stage: str | None = Field(default=None, description="Set only when decision.status == ERROR")
    recorded_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


def persist_audit_record(record: CopilotAuditRecord, results_dir: Path) -> Path:
    """Writes <results_dir>/<configuration>/<experiment_id>.json. Never
    overwrites: raises FileExistsError, so a new run needs a new run_id."""
    path = Path(results_dir) / record.decision.configuration.value / f"{record.experiment_id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        handle.write(record.model_dump_json(indent=2))
    return path
