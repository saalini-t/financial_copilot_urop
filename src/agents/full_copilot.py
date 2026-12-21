"""Configuration 4 -- Full copilot: everything in PERSONALIZED, plus hard
constraints, fallback-only abstention, and a structured explanation built from
the audit record. No model call.

It does not use src.decision, which stays the independent evaluator this
configuration is later scored against.
"""

from __future__ import annotations

from src.agents._engine import execute_engine
from src.agents.result import ExecutionResult
from src.models.experiment import ConfigurationName, ExecutionMetadata, ExperimentInput
from src.models.response import ExperimentOutput
from src.models.user import User

CONFIGURATION = ConfigurationName.FULL_COPILOT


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
