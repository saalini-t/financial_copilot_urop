"""Configuration 3 -- Personalized: profile, retrieval availability check,
deterministic tools, candidate catalogue, scoring and ranking. No hard
constraints and therefore no fallback-only abstention. No model call.

Retrieval is on, as frozen in configs/personalized.yaml, and is an availability
gate only (docs/configuration_spec.md section 3).
"""

from __future__ import annotations

from src.agents._engine import execute_engine
from src.agents.result import ExecutionResult
from src.models.experiment import ConfigurationName, ExecutionMetadata, ExperimentInput
from src.models.response import ExperimentOutput
from src.models.user import User

CONFIGURATION = ConfigurationName.PERSONALIZED


def execute(
    experiment_input: ExperimentInput,
    profile: User,
    run_id: str,
    execution_metadata: ExecutionMetadata,
    retriever=None,
) -> ExecutionResult:
    return execute_engine(CONFIGURATION, experiment_input, profile, run_id, execution_metadata, retriever)


def run(
    experiment_input: ExperimentInput,
    profile: User,
    run_id: str,
    execution_metadata: ExecutionMetadata,
    retriever=None,
) -> ExperimentOutput:
    return execute(experiment_input, profile, run_id, execution_metadata, retriever).output
