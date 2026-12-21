"""What the model-based configurations share: one model call and BASELINE's
response contract.

Parsing and abstention mapping are BASELINE's own functions, imported, so RAG and
PERSONALIZED_LITE read a response exactly the way BASELINE does. baseline.py is
not modified.
"""

from __future__ import annotations

from src.agents._llm_client import LLMClientError
from src.agents.baseline import _RAW_TEXT_PREVIEW_CHARS, _map_model_abstention_reason, _parse_model_json
from src.agents._response_schema import parse_response, semantic_problem
from src.agents._runtime import BoundedOllamaClient, sha256
from src.agents.result import no_confidence
from src.decision_engine.contracts import DecisionStatus
from src.models.artifacts import Artifact
from src.models.experiment import ConfigurationName, ExecutionMetadata, ExperimentInput, make_experiment_id
from src.models.response import AbstentionReason, ExperimentOutput


class RecordingClient:
    """Keeps the full raw response, or the failure, of one call."""

    def __init__(self, inner):
        self.inner = inner
        self.prompt: str | None = None
        self.raw: str | None = None
        self.failure: str | None = None
        self.category: str | None = None

    def generate(self, prompt: str, *, temperature: float = 0.0):
        self.prompt = prompt
        try:
            response = self.inner.generate(prompt, temperature=temperature)
        except LLMClientError as exc:
            self.failure = str(exc)
            self.category = getattr(exc, "category", "backend_error")
            self.raw = getattr(exc, "raw", None)
            raise
        self.raw = response.raw_text
        return response

    def model_call(self) -> dict | None:
        """The prompt as sent, plus whatever the client reported about the call."""
        if self.prompt is None:
            return None
        return {**getattr(self.inner, "last_call", {}), "prompt": self.prompt, "prompt_sha256": sha256(self.prompt)}


def _error(stage: str, category: str, detail: str) -> dict:
    return {"status": DecisionStatus.ERROR, "error_detail": detail, "failure_stage": stage, "error_category": category}


def classify(client: RecordingClient) -> dict:
    """The envelope's status fields. A failed or unreadable model call is an
    ERROR, even though BASELINE's ExperimentOutput has to report an abstention."""
    if client.failure is not None:
        stage = "prompt_construction" if client.category.startswith("context_") else "model_call"
        return _error(stage, client.category, f"model backend: {client.failure}")
    try:
        payload = parse_response(client.raw or "")
    except ValueError as exc:
        return _error("response_parsing", "malformed_response", f"model output: {exc}")
    problem = semantic_problem(payload)
    if problem:
        return _error("response_validation", problem[0], f"model output: {problem[1]}")
    return {"status": DecisionStatus.ABSTENTION if payload["abstain"] else DecisionStatus.DECISION}


def default_client(execution_metadata: ExecutionMetadata) -> BoundedOllamaClient:
    if not execution_metadata.model_identifier:
        raise ValueError(f"{execution_metadata.configuration.value} needs a model_identifier")
    return BoundedOllamaClient(model=execution_metadata.model_identifier)


def build_output(
    configuration: ConfigurationName,
    experiment_input: ExperimentInput,
    run_id: str,
    execution_metadata: ExecutionMetadata,
    *,
    decision: str = "",
    abstention_reason: AbstentionReason | None = None,
    explanation: str,
    artifact_type: str,
    raw_text: str | None = None,
    provenance: dict | None = None,
) -> ExperimentOutput:
    experiment_id = make_experiment_id(configuration, experiment_input.scenario_id, run_id)
    return ExperimentOutput(
        experiment_id=experiment_id,
        configuration=configuration,
        scenario_id=experiment_input.scenario_id,
        user_id=experiment_input.user_id,
        decision=decision,
        abstention=abstention_reason is not None,
        abstention_reason=abstention_reason,
        explanation=explanation,
        evidence=[],  # no configuration verifies that a passage supports its answer
        confidence=no_confidence("no calibrated confidence method exists for this configuration"),
        artifacts=[
            Artifact(
                artifact_type=artifact_type,
                source=f"src.agents.{configuration.value}",
                input={"question": experiment_input.question},
                output={"raw_response": raw_text[:_RAW_TEXT_PREVIEW_CHARS]} if raw_text else {},
                execution_id=experiment_id,
                provenance={
                    "scenario_id": experiment_input.scenario_id,
                    "user_id": experiment_input.user_id,
                    **(provenance or {}),
                },
            )
        ],
        execution_metadata=execution_metadata,
    )


def call_model(
    configuration: ConfigurationName,
    experiment_input: ExperimentInput,
    run_id: str,
    execution_metadata: ExecutionMetadata,
    prompt: str,
    llm_client,
    provenance: dict | None = None,
) -> dict:
    """Returns the ExecutionResult fields that describe one model call."""
    client = RecordingClient(llm_client or default_client(execution_metadata))
    try:
        client.generate(prompt, temperature=0.0)
    except LLMClientError:
        pass  # recorded on the client
    outcome = classify(client)

    if outcome["status"] == DecisionStatus.ERROR:
        reason = AbstentionReason.TOOL_FAILURE if client.failure else AbstentionReason.OTHER
        fields = {"abstention_reason": reason, "explanation": outcome["error_detail"]}
    else:
        payload = _parse_model_json(client.raw)
        if outcome["status"] == DecisionStatus.ABSTENTION:
            reason = _map_model_abstention_reason(payload.get("abstention_reason"))
            fields = {"abstention_reason": reason, "explanation": payload["explanation"]}
        else:
            fields = {"decision": payload["decision"], "explanation": payload["explanation"]}
    output = build_output(
        configuration, experiment_input, run_id, execution_metadata,
        artifact_type="llm_inference", raw_text=client.raw, provenance=provenance, **fields,
    )
    return {**outcome, "output": output, "raw_model_output": client.raw, "model_call": client.model_call()}
