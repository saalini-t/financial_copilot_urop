"""Configuration 2 -- RAG: the question plus retrieved passages, answered by a
model. No profile (there is no parameter for one), tools, catalogue or rules.

Retrieval must succeed before the model is called; otherwise the result is an
EVIDENCE_UNAVAILABLE abstention. The passages are placed in the prompt; if they
do not all fit the context window, whole passages are left out, lowest rank first,
and the result records which. Whether they influence the answer, or support it,
is not measured by anything that changes the prompt or the model call -- but a
passive `src.retrieval.grounding` assessment (relevance/trust/contradiction per
item) is attached to the result as a diagnostic (Stage I, Task 3), so a later,
separate citation-correctness analysis can compare what the model saw against
what was actually topically relevant. Retrieval scores are recorded and used
for nothing else.
"""

from __future__ import annotations

from src.agents._llm_agent import build_output, call_model, default_client
from src.agents._llm_client import LLMClientError
from src.agents._prompts import prompt_template
from src.agents._runtime import fit_passages
from src.agents.result import ExecutionResult, require_configuration, version_of
from src.decision_engine.contracts import DecisionStatus
from src.models.experiment import ConfigurationName, ExecutionMetadata, ExperimentInput
from src.models.response import AbstentionReason, ExperimentOutput
from src.retrieval.adapter import RetrievalAdapter
from src.retrieval.evidence import RetrievalStatus
from src.retrieval.grounding import assess_bundle

CONFIGURATION = ConfigurationName.RAG


def execute(
    experiment_input: ExperimentInput,
    run_id: str,
    execution_metadata: ExecutionMetadata,
    llm_client=None,
    retriever=None,
) -> ExecutionResult:
    require_configuration(execution_metadata, CONFIGURATION)
    template = prompt_template(CONFIGURATION, execution_metadata.prompt_version)
    common = dict(
        configuration=CONFIGURATION,
        configuration_version=version_of(execution_metadata, template),
        scenario_type=experiment_input.scenario_type,
        evidence_role="prompt_context",
    )

    def without_model(status, reason, explanation, bundle=None, grounding=None, **failure):
        output = build_output(
            CONFIGURATION, experiment_input, run_id, execution_metadata,
            abstention_reason=reason, explanation=explanation, artifact_type="retrieval",
        )
        error = explanation if status == DecisionStatus.ERROR else None
        return ExecutionResult(
            status=status, error_detail=error, output=output, retrieval=bundle, grounding=grounding,
            **failure, **common
        )

    top_k = execution_metadata.retrieval_configuration.get("top_k", 5)
    try:
        bundle = (retriever or RetrievalAdapter()).retrieve(experiment_input.question, top_k=top_k)
    except Exception as exc:  # noqa: BLE001 -- a software fault is an ERROR, never an abstention
        return without_model(
            DecisionStatus.ERROR, AbstentionReason.TOOL_FAILURE, f"retrieval: {type(exc).__name__}: {exc}",
            failure_stage="retrieval", error_category="retrieval_exception",
        )
    grounding = assess_bundle(bundle, experiment_input.scenario_type)
    if bundle.status != RetrievalStatus.SUCCESS:
        return without_model(
            DecisionStatus.ABSTENTION, AbstentionReason.EVIDENCE_UNAVAILABLE,
            f"No answer: retrieval status was {bundle.status.value}.", bundle, grounding,
        )

    def render(evidence):
        passages = "\n\n".join(f"[{e.evidence_id}] {e.retrieved_text}" for e in evidence)
        return template.format(evidence=passages, question=experiment_input.question)

    client = llm_client or default_client(execution_metadata)
    try:
        prompt, included, context_fit = fit_passages(bundle.evidence, render, client.count_tokens)
    except LLMClientError as exc:
        return without_model(
            DecisionStatus.ERROR, AbstentionReason.TOOL_FAILURE, f"prompt construction: {exc}", bundle, grounding,
            failure_stage="prompt_construction", error_category=getattr(exc, "category", "backend_error"),
        )
    call = call_model(
        CONFIGURATION, experiment_input, run_id, execution_metadata, prompt, client,
        provenance={"evidence_ids_in_prompt": [e.evidence_id for e in included]},
    )
    call["model_call"]["context_fit"] = context_fit
    return ExecutionResult(retrieval=bundle, grounding=grounding, **call, **common)


def run(
    experiment_input: ExperimentInput,
    run_id: str,
    execution_metadata: ExecutionMetadata,
    llm_client=None,
    retriever=None,
) -> ExperimentOutput:
    return execute(experiment_input, run_id, execution_metadata, llm_client, retriever).output
