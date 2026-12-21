"""The common execution-result envelope (docs/configuration_spec.md section 5).

`output` is the frozen `ExperimentOutput`. The envelope adds what that schema
cannot express: an ERROR status distinct from abstention, the raw model text,
the retrieval bundle, and the audit record where one really exists.
"""

from __future__ import annotations

import hashlib
import json
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from src.agents._response_schema import SCHEMA_SHA256
from src.agents._runtime import NUM_CTX, RESPONSE_RESERVE
from src.audit.log import CopilotAuditRecord
from src.decision_engine.contracts import DecisionStatus
from src.explanation.claims import Explanation
from src.models.experiment import ConfigurationName, ExecutionMetadata
from src.models.response import Confidence, ExperimentOutput
from src.models.scenario import ScenarioType
from src.retrieval.evidence import EvidenceBundle
from src.retrieval.grounding import BundleGroundingAssessment

#: none: no retrieval. prompt_context: passages were shown to a model, and
#: their effect on its answer is unmeasured (a `grounding` assessment may
#: still be attached as a passive diagnostic -- it is never fed back into
#: the prompt or the model call). availability_gate_only: retrieval had to
#: succeed, and the passages played no part in the decision.
#: grounding_assessed: `grounding` genuinely drove evidence_references on a
#: deterministic decision artifact (src.retrieval.grounding).
EvidenceRole = Literal["none", "prompt_context", "availability_gate_only", "grounding_assessed"]


class ExecutionResult(BaseModel):
    configuration: ConfigurationName
    configuration_version: str
    scenario_type: ScenarioType
    status: DecisionStatus
    error_detail: str | None = None
    failure_stage: str | None = None
    error_category: str | None = None
    output: ExperimentOutput
    evidence_role: EvidenceRole
    raw_model_output: str | None = None
    retrieval: EvidenceBundle | None = None
    grounding: BundleGroundingAssessment | None = Field(
        default=None,
        description="A passive relevance/trust/contradiction assessment of `retrieval`. For RAG (prompt_context), "
        "diagnostic only -- never read by the prompt or the model call. For PERSONALIZED/FULL_COPILOT, mirrors "
        "audit_record.grounding.",
    )
    audit_record: CopilotAuditRecord | None = None
    explanation: Explanation | None = None
    model_call: dict | None = None  # prompt, token counts and runtime settings
    duration_seconds: float | None = None

    @property
    def faithfulness_scorable(self) -> bool:
        """Only structured claims with the audit record they came from."""
        return self.explanation is not None

    @model_validator(mode="after")
    def _consistent(self) -> "ExecutionResult":
        if self.output.configuration != self.configuration:
            raise ValueError("output belongs to a different configuration")
        if self.explanation is not None and self.audit_record is None:
            raise ValueError("a structured explanation requires its audit record")
        if (self.status == DecisionStatus.ERROR) != (self.error_detail is not None):
            raise ValueError("error_detail is set exactly when status is ERROR")
        is_error = self.status == DecisionStatus.ERROR
        if (self.failure_stage is not None) != is_error or (self.error_category is not None) != is_error:
            raise ValueError("failure_stage and error_category are set exactly when status is ERROR")
        if self.output.abstention != (self.status != DecisionStatus.DECISION):
            raise ValueError("output.abstention disagrees with status")
        return self


def require_configuration(execution_metadata: ExecutionMetadata, expected: ConfigurationName) -> None:
    if execution_metadata.configuration != expected:
        raise ValueError(
            f"the {expected.value} agent was given metadata for {execution_metadata.configuration.value}"
        )


def version_of(execution_metadata: ExecutionMetadata, logic: str) -> str:
    """SHA-256 over the settings that were used and the `logic` that ran (a
    prompt template or the decision-code fingerprint)."""
    settings = execution_metadata.model_dump(
        mode="json",
        include={"configuration", "model_identifier", "prompt_version", "retrieval_configuration", "tool_configuration"},
    )
    if execution_metadata.model_identifier:
        settings["context_window"] = [NUM_CTX, RESPONSE_RESERVE]
        settings["response_schema"] = SCHEMA_SHA256
    return hashlib.sha256((json.dumps(settings, sort_keys=True) + logic).encode()).hexdigest()


def no_confidence(reason: str) -> Confidence:
    return Confidence(available=False, method="not_applicable", reason=reason)
