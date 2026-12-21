"""Configuration PERSONALIZED_LITE: the question plus the user's profile,
answered by a model. A profile-context ablation: no retrieval, no derived
features or other tools, no candidate catalogue, no rules.

Invalid input is an ERROR. A collection that was never supplied is left out of
the prompt, not shown as empty.
"""

from __future__ import annotations

import json

from src.agents._llm_agent import build_output, call_model
from src.agents._prompts import prompt_template
from src.agents.result import ExecutionResult, require_configuration, version_of
from src.decision_engine.contracts import DecisionStatus
from src.models.experiment import ConfigurationName, ExecutionMetadata, ExperimentInput
from src.models.response import AbstentionReason, ExperimentOutput
from src.models.scenario import ScenarioType
from src.models.user import User
from src.personalization.profile import PROFILE_DATA_FIELDS
from src.pipeline.profile_input import read_profile

CONFIGURATION = ConfigurationName.PERSONALIZED_LITE


def execute(
    experiment_input: ExperimentInput,
    profile: User,
    run_id: str,
    execution_metadata: ExecutionMetadata,
    llm_client=None,
) -> ExecutionResult:
    require_configuration(execution_metadata, CONFIGURATION)
    template = prompt_template(CONFIGURATION, execution_metadata.prompt_version)
    common = dict(
        configuration=CONFIGURATION,
        configuration_version=version_of(execution_metadata, template),
        scenario_type=experiment_input.scenario_type,
        evidence_role="none",
    )
    # BUDGETING requires no collection, so read_profile blocks only on what a
    # profile cannot be built without. Which collections a question needs is a
    # decision-engine rule, which this configuration does not have.
    parsed = read_profile(profile, ScenarioType.BUDGETING)
    error = parsed.error
    if not error and parsed.user and parsed.user.user_id != experiment_input.user_id:
        error = f"profile {parsed.user.user_id} does not belong to user {experiment_input.user_id}"
    if error or parsed.missing_fields:
        explanation = f"input: {error}" if error else f"Missing information: {', '.join(parsed.missing_fields)}."
        output = build_output(
            CONFIGURATION, experiment_input, run_id, execution_metadata,
            abstention_reason=AbstentionReason.OTHER if error else AbstentionReason.MISSING_REQUIRED_INFORMATION,
            explanation=explanation, artifact_type="input_validation",
        )
        status = DecisionStatus.ERROR if error else DecisionStatus.ABSTENTION
        failure = {"failure_stage": "input_validation", "error_category": "invalid_input"} if error else {}
        return ExecutionResult(
            status=status, error_detail=explanation if error else None, output=output, **failure, **common
        )

    shown = PROFILE_DATA_FIELDS - set(parsed.unestablished_fields)
    values = parsed.user.model_dump(mode="json", include=set(shown))
    call = call_model(
        CONFIGURATION, experiment_input, run_id, execution_metadata,
        template.format(profile=json.dumps(values, indent=2, sort_keys=True), question=experiment_input.question),
        llm_client,
        provenance={"profile_user_id": parsed.user.user_id, "profile_fields_in_prompt": sorted(shown)},
    )
    return ExecutionResult(**call, **common)


def run(
    experiment_input: ExperimentInput,
    profile: User,
    run_id: str,
    execution_metadata: ExecutionMetadata,
    llm_client=None,
) -> ExperimentOutput:
    return execute(experiment_input, profile, run_id, execution_metadata, llm_client).output
