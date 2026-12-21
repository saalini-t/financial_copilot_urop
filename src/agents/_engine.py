"""What PERSONALIZED and FULL_COPILOT share: the deterministic pipeline
(src/pipeline/copilot.py). No model call. They differ only in the hard-constraint
module, the fallback-only abstention that depends on it, and the structured
explanation built from the audit record.
"""

from __future__ import annotations

from src.agents._llm_agent import build_output
from src.agents.result import ExecutionResult, require_configuration, version_of
from src.audit.log import CopilotAuditRecord
from src.decision_engine.contracts import DecisionStatus
from src.explanation.generate import explain
from src.models.experiment import ConfigurationName, ExecutionMetadata, ExperimentInput
from src.models.response import AbstentionReason
from src.models.user import User
from src.pipeline.copilot import run_pipeline
from src.retrieval.adapter import RetrievalAdapter


def _summary(record: CopilotAuditRecord) -> str:
    """PERSONALIZED's explanation: one fixed sentence, not claim-structured."""
    decision = record.decision
    if decision.status == DecisionStatus.DECISION:
        return f"Selected {decision.selected_candidate_id} by deterministic scoring. No suitability rules were applied."
    if decision.status == DecisionStatus.ABSTENTION:
        return f"No recommendation: {decision.abstention_reason}."
    return f"No recommendation: processing failed at the {record.failed_stage} stage."


def execute_engine(
    configuration: ConfigurationName,
    experiment_input: ExperimentInput,
    profile: User,
    run_id: str,
    execution_metadata: ExecutionMetadata,
    retriever=None,
) -> ExecutionResult:
    require_configuration(execution_metadata, configuration)
    record = run_pipeline(
        experiment_input, profile, run_id, execution_metadata, retriever or RetrievalAdapter(),
        top_k=execution_metadata.retrieval_configuration.get("top_k", 5),
    )
    decision = record.decision
    explanation = explain(record) if configuration == ConfigurationName.FULL_COPILOT else None

    reason = None
    if decision.status == DecisionStatus.ABSTENTION:
        reason = AbstentionReason(decision.abstention_reason)
    elif decision.status == DecisionStatus.ERROR:
        reason = AbstentionReason.OTHER  # ExperimentOutput has no error state; the envelope's status does
    output = build_output(
        configuration, experiment_input, run_id, execution_metadata,
        decision=decision.selected_candidate_id or "",
        abstention_reason=reason,
        explanation=explanation.text if explanation else _summary(record),
        artifact_type="deterministic_pipeline",
        provenance={"profile_user_id": profile.user_id} if isinstance(profile, User) else None,
    )
    return ExecutionResult(
        configuration=configuration,
        configuration_version=version_of(execution_metadata, record.code_fingerprint),
        scenario_type=experiment_input.scenario_type,
        status=decision.status,
        error_detail=decision.error_detail,
        failure_stage=record.failed_stage,
        error_category="pipeline_error" if decision.status == DecisionStatus.ERROR else None,
        output=output,
        evidence_role=record.evidence_role,
        retrieval=record.retrieval,
        audit_record=record,
        explanation=explanation,
    )
