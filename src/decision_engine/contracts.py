"""Stage A typed contracts for the copilot's independent decision engine.

Composes with, rather than duplicates, the existing frozen schemas:
`src.models.candidate.Candidate` / `CandidateEvaluation` (candidate identity
and scoring -- already the copilot's own module, per
`docs/experiment_design.md`), `src.models.artifacts.ConstraintRecord`
(constraint-check trace), `src.models.experiment.ExecutionMetadata` /
`ConfigurationName` (run metadata). Nothing here modifies any of those.

No candidate generation, scoring, constraint evaluation, ranking,
confidence computation, or abstention logic is implemented in this module --
it defines the shapes that logic will produce and consume in Stages B-F.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field, model_validator

from src.models.artifacts import ConstraintRecord
from src.models.candidate import CandidateEvaluation
from src.models.experiment import ConfigurationName, ExecutionMetadata
from src.models.scenario import ScenarioType


class CopilotCandidateContext(BaseModel):
    """Candidate metadata the frozen `Candidate`/`CandidateEvaluation` pair
    does not carry (Phase A2's requirements beyond identity and score):
    description, a financial amount if the candidate names one, currency,
    preconditions, which profile fields it actually depends on, and which
    evidence items (if any) support it. Composed with a `Candidate`/
    `CandidateEvaluation` by shared `candidate_id`, not a replacement for
    either. Every field here is optional/defaulted except `candidate_id`,
    since not every candidate needs every piece of context (e.g. BUDGETING
    candidates have no natural `financial_amount`)."""

    candidate_id: str = Field(description="Must match a src.models.candidate.Candidate.candidate_id")
    description: str = Field(default="", description="Short, human-readable description of the action")
    financial_amount: float | None = Field(default=None, description="INR, only if this candidate names a specific amount")
    currency: str = Field(default="INR")
    preconditions: list[str] = Field(default_factory=list, description="Plain-language preconditions this candidate assumes")
    relevant_profile_fields: list[str] = Field(
        default_factory=list, description="src.models.user.User field names this candidate's scoring actually reads"
    )
    evidence_references: list[str] = Field(
        default_factory=list, description="src.models.artifacts.Evidence.evidence_id values supporting this candidate, if any"
    )
    provenance: dict = Field(default_factory=dict)


class DecisionStatus(str, Enum):
    """The three outcomes a CopilotDecisionArtifact may report -- mutually
    exclusive by construction (see the validator below), never conflated."""

    DECISION = "decision"
    ABSTENTION = "abstention"
    ERROR = "error"


class CopilotDecisionArtifact(BaseModel):
    """The copilot's own per-scenario decision record. Distinct from, and
    never constructed from, `src.models.decision.Decision` (the oracle's own
    record shape) -- this type exists so the copilot's decision pipeline
    never needs to import anything from `src.decision`.

    Exactly one of (`selected_candidate_id` is set) / (`abstention_reason`
    is set) / (`error_detail` is set) holds, gated by `status` -- enforced
    by `_status_fields_are_not_conflated` below, the same discipline
    `src.models.response.Confidence`'s own validator already applies to
    confidence availability."""

    status: DecisionStatus
    scenario_id: str
    scenario_type: ScenarioType
    configuration: ConfigurationName

    selected_candidate_id: str | None = Field(
        default=None, description="A src.models.candidate catalogue id; required iff status == DECISION"
    )
    candidate_evaluations: list[CandidateEvaluation] = Field(
        default_factory=list, description="Every candidate considered, not only the winner -- mirrors src.models.decision.Decision's own field intent"
    )
    candidate_contexts: list[CopilotCandidateContext] = Field(default_factory=list)
    rejected_candidate_ids: list[str] = Field(default_factory=list)
    constraint_results: list[ConstraintRecord] = Field(
        default_factory=list, description="Every rule checked, including non-binding ones -- a complete trace, not only failures"
    )
    evidence_references: list[str] = Field(default_factory=list, description="Evidence.evidence_id values actually used")
    confidence: float | None = Field(default=None, ge=0, le=1, description="None iff not deterministically computable")

    abstention_reason: str | None = Field(
        default=None, description="Required iff status == ABSTENTION. Reuses src.models.response.AbstentionReason's token set -- not a new enum"
    )
    error_detail: str | None = Field(default=None, description="Required iff status == ERROR")

    provenance: dict = Field(default_factory=dict)
    execution_metadata: ExecutionMetadata
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @model_validator(mode="after")
    def _status_fields_are_not_conflated(self) -> "CopilotDecisionArtifact":
        if self.status == DecisionStatus.DECISION:
            if self.selected_candidate_id is None:
                raise ValueError("selected_candidate_id is required when status == DECISION")
            if self.abstention_reason is not None or self.error_detail is not None:
                raise ValueError("abstention_reason/error_detail must be None when status == DECISION")
        elif self.status == DecisionStatus.ABSTENTION:
            if self.selected_candidate_id is not None:
                raise ValueError("selected_candidate_id must be None when status == ABSTENTION")
            if self.abstention_reason is None:
                raise ValueError("abstention_reason is required when status == ABSTENTION")
            if self.error_detail is not None:
                raise ValueError("error_detail must be None when status == ABSTENTION")
        elif self.status == DecisionStatus.ERROR:
            if self.selected_candidate_id is not None:
                raise ValueError("selected_candidate_id must be None when status == ERROR")
            if self.abstention_reason is not None:
                raise ValueError("abstention_reason must be None when status == ERROR")
            if self.error_detail is None:
                raise ValueError("error_detail is required when status == ERROR")
        return self
