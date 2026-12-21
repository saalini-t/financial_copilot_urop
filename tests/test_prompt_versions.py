"""Prompt v1/v2 selection. No live model."""

import hashlib
import json
from pathlib import Path

import pytest
import yaml

from experiments.run_experiment import run_scenario
from src.agents import baseline
from src.agents._llm_client import LLMResponse
from src.agents._prompts import PROMPT_DIR, PROMPT_FILES, UnknownPromptVersion, prompt_template
from src.agents.registry import CONFIGS_DIR, ConfigurationError, execute, load_definition
from src.config import load_config
from src.models.experiment import ConfigurationName as C
from src.models.experiment import ExperimentInput
from src.models.scenario import Scenario
from tests.test_pipeline_integration import FakeRetriever
from tests.test_response_schema import USER

V2 = CONFIGS_DIR / "prompt_v2"
MODEL_CONFIGS = list(PROMPT_FILES)
# The text approved for the first development round.
APPROVED = {
    "baseline_v2.txt": "840f65bb9eab",
    "rag_v2.txt": "dcfc8292a28f",
    "personalized_lite_v2.txt": "cf86f8b928d4",
}


class Model:
    def __init__(self):
        self.prompts = []

    def count_tokens(self, prompt):
        return len(prompt.split())

    def generate(self, prompt, *, temperature=0.0):
        self.prompts.append(prompt)
        return LLMResponse(
            raw_text=json.dumps({"decision": "d", "explanation": "e", "abstain": False, "abstention_reason": None}),
            model="m",
        )


def _run(configuration, configs_dir):
    model = Model()
    result = execute(
        configuration,
        ExperimentInput(user_id=USER.user_id, scenario_id="S-T", scenario_type="BUDGETING", question="Q?"),
        "r",
        profile=USER if configuration == C.PERSONALIZED_LITE else None,
        llm_client=model,
        retriever=FakeRetriever() if configuration == C.RAG else None,
        configs_dir=configs_dir,
    )
    return result, model.prompts[0]


@pytest.mark.parametrize("name,prefix", APPROVED.items())
def test_v2_files_are_the_approved_text(name, prefix):
    assert hashlib.sha256((PROMPT_DIR / name).read_bytes()).hexdigest().startswith(prefix)


#: Stage I, Task 16: execute()'s default configs_dir now resolves all three
#: LLM-based configurations' production prompt_version to the approved v2.2
#: candidate (BASELINE via src/agents/registry.py's _ACTIVE_CONFIGS_DIR
#: redirect to the separate, unfrozen configs/baseline_v2/ -- see
#: docs/paper_revision/stage_i/task16_baseline_decouple.md -- since
#: configs/baseline.yaml itself stays frozen, covered by
#: docs/paper_revision/integrity/historical_frozen.sha256, policy "Never").
#: All three also now differ in model_id (not only prompt_version) from the
#: frozen round-1 configs/prompt_v2/ directory, which stays pinned to
#: qwen2.5:3b, the model it was actually tested against.


@pytest.mark.parametrize("configuration", MODEL_CONFIGS)
def test_v1_is_the_default_and_v2_is_explicit(configuration):
    (v1, sent_v1), (v2, sent_v2) = _run(configuration, CONFIGS_DIR), _run(configuration, V2)
    assert v1.output.execution_metadata.prompt_version.endswith("-v2-2")
    assert v2.output.execution_metadata.prompt_version.endswith("-v2")
    assert sent_v1 != sent_v2
    assert v1.configuration_version != v2.configuration_version
    assert v1.status == v2.status == "decision"


#: configs/rag.yaml and configs/personalized_lite.yaml were themselves wired
#: to the approved candidate (Task 15); configs/baseline.yaml was not
#: (Task 16 redirects *resolution*, not the frozen file's own content) --
#: this test reads the raw files directly, bypassing that redirect, so
#: BASELINE's comparison here is unchanged from before Task 15/16.
_EXTRA_DIFF = {C.BASELINE: set(), C.RAG: {"model_id"}, C.PERSONALIZED_LITE: {"model_id"}}


@pytest.mark.parametrize("configuration", MODEL_CONFIGS)
def test_v2_config_differs_only_in_prompt_version(configuration):
    one, two = (
        yaml.safe_load((d / f"{configuration.value}.yaml").read_text(encoding="utf-8")) for d in (CONFIGS_DIR, V2)
    )
    assert {k for k in one | two if one.get(k) != two.get(k)} == {"prompt_version"} | _EXTRA_DIFF[configuration]
    assert (V2 / "base.yaml").read_bytes() == (CONFIGS_DIR / "base.yaml").read_bytes()


@pytest.mark.parametrize("configuration", MODEL_CONFIGS)
@pytest.mark.parametrize("version", ["baseline-v3", "v2", "", None])
def test_unknown_version_is_an_error(configuration, version):
    with pytest.raises(UnknownPromptVersion):
        prompt_template(configuration, version)


@pytest.mark.parametrize("configuration", MODEL_CONFIGS)
def test_unknown_version_in_a_config_file_is_an_error(configuration, tmp_path: Path):
    data = yaml.safe_load((V2 / f"{configuration.value}.yaml").read_text(encoding="utf-8"))
    data["prompt_version"] = "something-v9"
    (tmp_path / "base.yaml").write_bytes((V2 / "base.yaml").read_bytes())
    (tmp_path / f"{configuration.value}.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(ConfigurationError, match="prompt_version"):
        load_definition(configuration, tmp_path)


def test_historical_replay_and_active_production_resolve_to_different_baseline_configs():
    """Stage I, Task 16: experiments/baseline_pilot.py reads configs/baseline.yaml
    directly via src.config.load_config (bypassing the registry entirely), so
    historical replay keeps seeing the frozen v1/3b file untouched, while
    load_definition/execute's default configs_dir now redirects BASELINE to
    the separate, unfrozen configs/baseline_v2/ candidate -- see
    src/agents/registry.py's _ACTIVE_CONFIGS_DIR and
    docs/paper_revision/stage_i/task16_baseline_decouple.md."""
    historical = load_config(CONFIGS_DIR / "baseline.yaml", base_path=CONFIGS_DIR / "base.yaml")
    assert (historical.prompt_version, historical.model_id) == ("baseline-v1", "qwen2.5:3b")
    active = load_definition(C.BASELINE, CONFIGS_DIR)
    assert (active.prompt_version, active.model_id) == ("baseline-v2-2", "qwen2.5:7b-instruct")


def test_baseline_v1_still_runs_the_historical_agent_and_v2_does_not(monkeypatch, tmp_path):
    """Stage I, Task 16: execute()'s default configs_dir now resolves BASELINE
    to the active configs/baseline_v2/ candidate, not the frozen v1 file --
    see src/agents/registry.py's _ACTIVE_CONFIGS_DIR. This builds an explicit
    v1 configs_dir, byte-identical to the still-frozen configs/baseline.yaml,
    rather than relying on CONFIGS_DIR itself to mean v1."""
    v1_dir = tmp_path / "v1"
    v1_dir.mkdir()
    (v1_dir / "base.yaml").write_bytes((CONFIGS_DIR / "base.yaml").read_bytes())
    (v1_dir / "baseline.yaml").write_bytes((CONFIGS_DIR / "baseline.yaml").read_bytes())
    calls = []
    original = baseline.run
    monkeypatch.setattr(baseline, "run", lambda *a, **k: calls.append(1) or original(*a, **k))
    _run(C.BASELINE, V2)
    assert not calls
    _run(C.BASELINE, v1_dir)
    assert calls == [1]


def test_historical_path_refuses_baseline_v2_rather_than_running_v1():
    scenario = Scenario(
        scenario_id="S-T", scenario_type="BUDGETING", user_id=USER.user_id, question="Q?",
        expected_decision_type="BUDGETING",
    )
    with pytest.raises(ValueError, match="baseline-v1 only"):
        run_scenario(C.BASELINE, scenario, {}, "r", load_definition(C.BASELINE, V2), {})
