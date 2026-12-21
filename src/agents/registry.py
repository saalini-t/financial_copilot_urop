"""The single definition of the five configurations, and the one entry point
that runs any of them (docs/configuration_spec.md).

A YAML file must state every module toggle and match the definition here.
Nothing is defaulted, and nothing falls back to another configuration.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

import yaml

from src.agents import baseline, full_copilot, personalized, personalized_lite, rag
from src.agents._llm_agent import RecordingClient, call_model, classify, default_client
from src.agents._prompts import PROMPT_FILES, prompt_template
from src.agents.result import ExecutionResult, version_of
from src.config import ExperimentConfig, ModuleToggles, load_config
from src.decision_engine.contracts import DecisionStatus
from src.models.experiment import ConfigurationName, ExecutionMetadata, ExperimentInput
from src.models.response import AbstentionReason
from src.models.user import User

CONFIGS_DIR = Path(__file__).resolve().parent.parent.parent / "configs"

#: configs/baseline.yaml is one of the 168 files in
#: docs/paper_revision/integrity/historical_frozen.sha256, whose policy is
#: "Never" -- it cannot be edited in place for a new experimental candidate.
#: New active experiments (via load_definition/execute's default configs_dir)
#: resolve BASELINE here instead; historical replay bypasses this module
#: entirely (experiments/baseline_pilot.py reads configs/baseline.yaml
#: directly), so it is unaffected (Stage I, Task 15/16).
_ACTIVE_CONFIGS_DIR: dict[ConfigurationName, Path] = {
    ConfigurationName.BASELINE: CONFIGS_DIR / "baseline_v2",
}


class ConfigurationError(ValueError):
    """Unsupported, incomplete or inconsistent configuration, or a call that
    hands a configuration something it must not receive."""


@dataclass(frozen=True)
class Definition:
    agent: object
    modules: ModuleToggles
    uses_model: bool
    takes_profile: bool


DEFINITIONS: dict[ConfigurationName, Definition] = {
    ConfigurationName.BASELINE: Definition(baseline, ModuleToggles(), True, False),
    ConfigurationName.RAG: Definition(rag, ModuleToggles(use_rag=True), True, False),
    ConfigurationName.PERSONALIZED_LITE: Definition(
        personalized_lite, ModuleToggles(use_personalization=True), True, True
    ),
    ConfigurationName.PERSONALIZED: Definition(
        personalized,
        ModuleToggles(use_rag=True, use_tools=True, use_personalization=True, use_candidate_catalogue=True),
        False, True,
    ),
    ConfigurationName.FULL_COPILOT: Definition(
        full_copilot,
        ModuleToggles(use_rag=True, use_tools=True, use_personalization=True, use_constraints=True,
                      use_candidate_catalogue=True),
        False, True,
    ),
}


def _definition(configuration) -> tuple[ConfigurationName, Definition]:
    try:
        name = ConfigurationName(configuration)
        return name, DEFINITIONS[name]
    except (ValueError, KeyError):
        supported = ", ".join(c.value for c in DEFINITIONS)
        raise ConfigurationError(f"unsupported configuration {configuration!r}; supported: {supported}") from None


def load_definition(configuration, configs_dir: Path = CONFIGS_DIR) -> ExperimentConfig:
    """Loads configs/<name>.yaml and refuses it unless it matches the definition."""
    name, definition = _definition(configuration)
    if Path(configs_dir) == CONFIGS_DIR:
        configs_dir = _ACTIVE_CONFIGS_DIR.get(name, configs_dir)
    path = Path(configs_dir) / f"{name.value}.yaml"
    if not path.is_file():
        raise ConfigurationError(f"{name.value}: missing configuration file {path}")
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    stated = raw.get("modules")
    if not isinstance(stated, dict) or set(stated) != set(ModuleToggles.model_fields):
        raise ConfigurationError(f"{name.value}: 'modules' must state exactly {sorted(ModuleToggles.model_fields)}")

    config = load_config(path, base_path=Path(configs_dir) / "base.yaml")
    problems = []
    if config.config_name != name.value:
        problems.append(f"config_name is {config.config_name!r}")
    problems += [
        f"{toggle} must be {expected}"
        for toggle, expected in definition.modules.model_dump().items()
        if getattr(config.modules, toggle) is not expected
    ]
    if config.retrieval.get("enabled") is not definition.modules.use_rag:
        problems.append(f"retrieval.enabled must be {definition.modules.use_rag}")
    if config.tool_config.get("enabled") is not definition.modules.use_tools:
        problems.append(f"tool_config.enabled must be {definition.modules.use_tools}")
    if definition.modules.use_rag:
        top_k = config.retrieval.get("top_k")
        if type(top_k) is not int or top_k < 1:
            problems.append("retrieval.top_k must be a positive integer")
    if definition.uses_model:
        if config.prompt_version not in PROMPT_FILES[name]:
            problems.append(f"unknown prompt_version {config.prompt_version!r}")
        if not config.model_id or config.model_id == "mock-llm":
            problems.append("model_id must name a real model")
        if config.temperature != 0.0:
            problems.append("temperature must be 0.0, which is what the agents send")
    if problems:
        raise ConfigurationError(f"{name.value}: " + "; ".join(problems))
    return config


def _metadata(
    name: ConfigurationName, definition: Definition, config: ExperimentConfig, manifest: dict
) -> ExecutionMetadata:
    # The deterministic configurations call no model and have no prompt, so the
    # placeholders their YAML carries are not recorded as if they had run.
    return ExecutionMetadata(
        configuration=name,
        model_identifier=config.model_id if definition.uses_model else None,
        prompt_version=config.prompt_version if definition.uses_model else None,
        experiment_seed=manifest.get("random_seed", config.random_seed),
        dataset_version=manifest.get("dataset_version"),
        scenario_dataset_version=manifest.get("scenario_dataset_version"),
        ground_truth_version=manifest.get("ground_truth_version"),
        retrieval_configuration=dict(config.retrieval),
        tool_configuration=dict(config.tool_config),
    )


def _execute_baseline(experiment_input, run_id, execution_metadata, llm_client) -> ExecutionResult:
    """Runs the historical agent unchanged and describes what it did."""
    client = RecordingClient(llm_client or default_client(execution_metadata))
    output = baseline.run(experiment_input, run_id, execution_metadata, llm_client=client)
    outcome = classify(client)
    if outcome["status"] == DecisionStatus.ERROR and not output.abstention:
        # The historical agent accepts an empty decision; the envelope does not.
        output = output.model_copy(
            update={"decision": "", "abstention": True, "abstention_reason": AbstentionReason.OTHER}
        )
    return ExecutionResult(
        configuration=ConfigurationName.BASELINE,
        configuration_version=version_of(execution_metadata, baseline.PROMPT_TEMPLATE),
        scenario_type=experiment_input.scenario_type,
        **outcome,
        output=output,
        model_call=client.model_call(),
        evidence_role="none",
        raw_model_output=client.raw,
    )


def _execute_baseline_revised(experiment_input, run_id, execution_metadata, llm_client) -> ExecutionResult:
    """BASELINE with a later prompt. baseline.py is frozen to v1, so later
    versions use the model path RAG and PERSONALIZED_LITE share."""
    template = prompt_template(ConfigurationName.BASELINE, execution_metadata.prompt_version)
    call = call_model(
        ConfigurationName.BASELINE, experiment_input, run_id, execution_metadata,
        template.format(question=experiment_input.question), llm_client,
    )
    return ExecutionResult(
        configuration=ConfigurationName.BASELINE,
        configuration_version=version_of(execution_metadata, template),
        scenario_type=experiment_input.scenario_type,
        evidence_role="none",
        **call,
    )


def execute(
    configuration,
    experiment_input: ExperimentInput,
    run_id: str,
    *,
    profile: User | None = None,
    llm_client=None,
    retriever=None,
    configs_dir: Path = CONFIGS_DIR,
    manifest: dict | None = None,
) -> ExecutionResult:
    name, definition = _definition(configuration)
    config = load_definition(name, configs_dir)

    if definition.takes_profile and profile is None:
        raise ConfigurationError(f"{name.value} requires a profile")
    if not definition.takes_profile and profile is not None:
        raise ConfigurationError(f"{name.value} must not receive a profile")
    if llm_client is not None and not definition.uses_model:
        raise ConfigurationError(f"{name.value} calls no model")
    if retriever is not None and not definition.modules.use_rag:
        raise ConfigurationError(f"{name.value} does not use retrieval")

    metadata = _metadata(name, definition, config, manifest or {})
    started = time.perf_counter()

    def timed(result: ExecutionResult) -> ExecutionResult:
        return result.model_copy(update={"duration_seconds": time.perf_counter() - started})

    if name == ConfigurationName.BASELINE:
        run_baseline = _execute_baseline if metadata.prompt_version == "baseline-v1" else _execute_baseline_revised
        return timed(run_baseline(experiment_input, run_id, metadata, llm_client))

    arguments = dict(experiment_input=experiment_input, run_id=run_id, execution_metadata=metadata)
    if definition.takes_profile:
        arguments["profile"] = profile
    if definition.uses_model:
        arguments["llm_client"] = llm_client
    if definition.modules.use_rag:
        arguments["retriever"] = retriever
    return timed(definition.agent.execute(**arguments))
