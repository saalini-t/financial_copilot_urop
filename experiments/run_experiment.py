"""The experiment execution/orchestration layer.

`run_record` runs one configuration on one scenario through
src.agents.registry and returns the full run record: status (decision,
abstention or error), failure stage and category, raw and parsed output,
retrieval provenance, the passive grounding assessment (Stage I, Task 13 --
previously computed but never persisted), audit record where one exists,
runtime settings, token counts and duration. Records are persisted under
<results_dir>/<configuration>/ and never overwritten.

`record_schema` is "run-record-1" both before and after Task 13: `grounding`
is an additive key with no version bump, since every consumer already reads
it with `.get("grounding")` and treats both "key absent" (any record
persisted before this change) and "key present but null" (any configuration
that never computes one) identically -- "no grounding data", never
fabricated either way. See src/evaluation/evidence_grounding_consistency.py
and src/evaluation/free_text_faithfulness.py for the D1/D2 consumers.

`run_scenario` and `persist_result` are the earlier ExperimentOutput-only path,
kept unchanged because experiments/baseline_pilot.py imports them. That path
cannot express an error; do not use it for new runs.

Running baseline, rag or personalized_lite calls the local model.

Usage (single or a few scenarios only):
    python -m experiments.run_experiment --configuration baseline --scenario-id S000001
    python -m experiments.run_experiment --configuration full_copilot --scenario-id S000001 S000002
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from experiments.manifest import build_manifest
from src.agents._response_schema import SCHEMA_SHA256, SCHEMA_VERSION
from src.agents.registry import DEFINITIONS, execute
from src.agents.result import ExecutionResult
from src.config import ExperimentConfig
from src.decision_engine.contracts import DecisionStatus
from src.models.experiment import ConfigurationName, ExecutionMetadata, ExperimentInput, build_experiment_input
from src.models.response import ExperimentOutput
from src.models.scenario import Scenario
from src.models.user import User
from src.utils import load_json, save_json

DEFAULT_USERS_PATH = REPO_ROOT / "data" / "synthetic" / "users.json"
DEFAULT_SCENARIOS_PATH = REPO_ROOT / "data" / "synthetic" / "scenarios.json"
DEFAULT_RESULTS_DIR = REPO_ROOT / "results" / "raw"
CONFIGS_DIR = REPO_ROOT / "configs"
RECORD_SCHEMA = "run-record-1"


def load_users(path: Path = DEFAULT_USERS_PATH) -> dict[str, User]:
    """Read-only: returns a fresh dict of typed User records, never a handle
    that could write back to the source file."""
    raw = load_json(path)
    return {u["user_id"]: User.model_validate(u) for u in raw["users"]}


def load_scenarios(path: Path = DEFAULT_SCENARIOS_PATH) -> dict[str, Scenario]:
    raw = load_json(path)
    return {s["scenario_id"]: Scenario.model_validate(s) for s in raw["scenarios"]}


def _execution_metadata(
    configuration: ConfigurationName, config: ExperimentConfig, manifest: dict
) -> ExecutionMetadata:
    """Every field here comes from configs/*.yaml or the manifest -- never
    hard-coded, and never a credential (ExecutionMetadata's schema has no
    field for one)."""
    return ExecutionMetadata(
        configuration=configuration,
        model_identifier=config.model_id,
        prompt_version=config.prompt_version,
        dataset_version=manifest.get("dataset_version"),
        scenario_dataset_version=manifest.get("scenario_dataset_version"),
        ground_truth_version=manifest.get("ground_truth_version"),
        experiment_seed=manifest.get("random_seed"),
        retrieval_configuration=dict(config.retrieval),
        tool_configuration=dict(config.tool_config),
    )


def run_scenario(
    configuration: ConfigurationName,
    scenario: Scenario,
    users_by_id: dict[str, User],
    run_id: str,
    config: ExperimentConfig,
    manifest: dict,
) -> ExperimentOutput:
    """Build the common input, dispatch to exactly one frozen agent interface,
    and return a schema-validated ExperimentOutput. Never mutates `scenario`
    or any User record -- `build_experiment_input` copies values out, and
    nothing here writes back to either."""
    experiment_input = build_experiment_input(scenario)
    execution_metadata = _execution_metadata(configuration, config, manifest)
    definition = DEFINITIONS[configuration]
    agent = definition.agent
    if configuration == ConfigurationName.BASELINE and execution_metadata.prompt_version != "baseline-v1":
        # baseline.run would silently use v1 whatever the metadata says.
        raise ValueError(f"this path runs baseline-v1 only, not {execution_metadata.prompt_version!r}")

    if definition.takes_profile:
        user = users_by_id.get(scenario.user_id)
        if user is None:
            raise ValueError(f"{scenario.scenario_id} references unknown user_id '{scenario.user_id}'")
        raw_output = agent.run(experiment_input, profile=user, run_id=run_id, execution_metadata=execution_metadata)
    else:
        raw_output = agent.run(experiment_input, run_id=run_id, execution_metadata=execution_metadata)

    # Explicit re-validation before persistence -- never trust an agent's
    # return value implicitly, even a stub's. A future real implementation
    # that returns something malformed must fail here, not silently persist.
    return ExperimentOutput.model_validate(raw_output.model_dump(mode="json"))


def result_path(
    configuration: ConfigurationName, experiment_id: str, results_dir: Path = DEFAULT_RESULTS_DIR
) -> Path:
    return results_dir / configuration.value / f"{experiment_id}.json"


def persist_result(output: ExperimentOutput, results_dir: Path = DEFAULT_RESULTS_DIR) -> Path:
    path = result_path(output.configuration, output.experiment_id, results_dir)
    save_json(output, path)
    return path


def build_record(result: ExecutionResult, experiment_input: ExperimentInput, run_id: str) -> dict:
    """The persisted form of one execution. An error carries no ExperimentOutput:
    that frozen schema can only call it an abstention."""
    output = result.output
    failed = result.status == DecisionStatus.ERROR
    data = result.model_dump(mode="json")
    return {
        "record_schema": RECORD_SCHEMA,
        "run_id": run_id,
        "experiment_id": output.experiment_id,
        "configuration": result.configuration.value,
        "configuration_version": result.configuration_version,
        "response_schema": {"version": SCHEMA_VERSION, "sha256": SCHEMA_SHA256}
        if DEFINITIONS[result.configuration].uses_model else None,
        "input": experiment_input.model_dump(mode="json"),
        "input_sha256": hashlib.sha256(experiment_input.model_dump_json().encode()).hexdigest(),
        "status": data["status"],
        "error": {
            "stage": result.failure_stage,
            "category": result.error_category,
            "detail": result.error_detail,
        } if failed else None,
        "raw_model_output": result.raw_model_output,
        "parsed_output": None if failed else {
            "decision": output.decision or None,
            "abstention_reason": data["output"]["abstention_reason"],
            "explanation": output.explanation,
        },
        "experiment_output": None if failed else data["output"],
        "evidence_role": result.evidence_role,
        "retrieval": data["retrieval"],
        "grounding": data["grounding"],
        "audit_record_ref": f"audit_record:{output.experiment_id}" if result.audit_record else None,
        "audit_record": data["audit_record"],
        "explanation_claims": data["explanation"],
        "execution_metadata": data["output"]["execution_metadata"],
        "model_call": result.model_call,
        "duration_seconds": result.duration_seconds,
    }


def run_record(
    configuration: ConfigurationName,
    scenario: Scenario,
    users_by_id: dict[str, User],
    run_id: str,
    *,
    manifest: dict,
    configs_dir: Path = CONFIGS_DIR,
    llm_client=None,
    retriever=None,
) -> dict:
    experiment_input = build_experiment_input(scenario)
    profile = None
    if DEFINITIONS[configuration].takes_profile:
        profile = users_by_id.get(scenario.user_id)
        if profile is None:
            raise ValueError(f"{scenario.scenario_id} references unknown user_id '{scenario.user_id}'")
    result = execute(
        configuration, experiment_input, run_id, profile=profile, llm_client=llm_client,
        retriever=retriever, configs_dir=configs_dir, manifest=manifest,
    )
    return build_record(result, experiment_input, run_id)


def persist_record(record: dict, results_dir: Path = DEFAULT_RESULTS_DIR) -> Path:
    """Never overwrites: a new run needs a new run_id."""
    path = result_path(ConfigurationName(record["configuration"]), record["experiment_id"], results_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        json.dump(record, handle, indent=2, ensure_ascii=False)
    return path


def run_scenarios(
    configuration: ConfigurationName,
    scenario_ids: list[str],
    run_id: str,
    *,
    users_path: Path = DEFAULT_USERS_PATH,
    scenarios_path: Path = DEFAULT_SCENARIOS_PATH,
    configs_dir: Path = CONFIGS_DIR,
    manifest: dict | None = None,
    results_dir: Path = DEFAULT_RESULTS_DIR,
) -> list[dict]:
    """Run and persist `configuration` over exactly the given `scenario_ids` --
    never a default-to-everything path."""
    if not scenario_ids:
        raise ValueError("scenario_ids must be non-empty -- there is no implicit 'run everything' mode")

    users_by_id = load_users(users_path)
    scenarios_by_id = load_scenarios(scenarios_path)
    manifest = manifest if manifest is not None else build_manifest()

    records = []
    for scenario_id in scenario_ids:
        scenario = scenarios_by_id.get(scenario_id)
        if scenario is None:
            raise ValueError(f"Unknown scenario_id '{scenario_id}'")
        record = run_record(
            configuration, scenario, users_by_id, run_id, manifest=manifest, configs_dir=configs_dir
        )
        persist_record(record, results_dir)
        records.append(record)
    return records


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--configuration", required=True, choices=[c.value for c in ConfigurationName])
    parser.add_argument(
        "--scenario-id",
        required=True,
        nargs="+",
        help="One or more scenario IDs. There is no flag to run all 5000 in this phase.",
    )
    parser.add_argument(
        "--run-id",
        default=None,
        help="Defaults to a deterministic ID derived from the manifest's recorded seed.",
    )
    args = parser.parse_args(argv)

    manifest = build_manifest()
    run_id = args.run_id or f"seed{manifest['random_seed']}"
    configuration = ConfigurationName(args.configuration)

    for record in run_scenarios(configuration, args.scenario_id, run_id, manifest=manifest):
        path = result_path(configuration, record["experiment_id"])
        print(f"{record['experiment_id']} [{record['status']}] -> {path}")


if __name__ == "__main__":
    main()
