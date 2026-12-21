"""Stage I, Task 24 -- tests for experiments/benchmark.py (the main
benchmark driver). Synthetic fixtures only; dry-run only. Never executes
the real 5,000-scenario benchmark and never calls a real model."""

from __future__ import annotations

import json

import pytest

from experiments.benchmark import (
    ALL_CONFIGURATIONS,
    CONFIRM_PHRASE,
    is_valid_record,
    log_infra_failure,
    main,
    pending_pairs,
    persist_atomic,
    record_path,
    run_benchmark,
    write_summary,
)
from experiments import run_experiment as run_experiment_module
from simulations.generate_scenarios import build_dataset as build_scenarios_dataset
from simulations.generate_scenarios import generate_scenarios
from simulations.generate_users import build_dataset as build_users_dataset
from simulations.generate_users import generate_users
from src.models.experiment import ConfigurationName
from src.utils import load_json, save_json

TEST_SEED = 20261220
TEST_NUM_USERS = 2
TEST_SCENARIOS_PER_USER = 5  # one of each ScenarioType, matching generate_scenarios' own cycle


@pytest.fixture
def fixture_paths(tmp_path):
    users = generate_users(num_users=TEST_NUM_USERS, seed=TEST_SEED)
    scenarios = generate_scenarios(users, num_scenarios_per_user=TEST_SCENARIOS_PER_USER, seed=TEST_SEED)
    users_path = tmp_path / "users.json"
    scenarios_path = tmp_path / "scenarios.json"
    save_json(build_users_dataset(users, num_users=TEST_NUM_USERS, seed=TEST_SEED), users_path)
    save_json(
        build_scenarios_dataset(
            scenarios, num_users=TEST_NUM_USERS, num_scenarios_per_user=TEST_SCENARIOS_PER_USER,
            seed=TEST_SEED, source_users_path=users_path,
        ),
        scenarios_path,
    )
    return users_path, scenarios_path


@pytest.fixture
def fixture_manifest(fixture_paths):
    users_path, scenarios_path = fixture_paths
    users_raw, scenarios_raw = load_json(users_path), load_json(scenarios_path)
    scenario_ids = [s["scenario_id"] for s in scenarios_raw["scenarios"]]
    return {
        "manifest_version": "1.0.0",
        "dataset_version": users_raw["metadata"]["dataset_version"],
        "scenario_dataset_version": scenarios_raw["metadata"]["dataset_version"],
        "ground_truth_version": "1.0.0",
        "random_seed": users_raw["metadata"]["random_seed"],
        "scenario_ids": scenario_ids,
    }


def _run(tmp_path, fixture_paths, fixture_manifest, *, run_id="t24-run", configurations=None, **kwargs):
    users_path, scenarios_path = fixture_paths
    return run_benchmark(
        run_id=run_id,
        scenario_ids=fixture_manifest["scenario_ids"],
        configurations=configurations,
        dry_run=True,
        root=tmp_path / "bench",
        users_path=users_path,
        scenarios_path=scenarios_path,
        manifest=fixture_manifest,
        **kwargs,
    )


# 1. All five configurations enumerated -------------------------------------------------

def test_all_five_configurations_are_enumerated():
    assert ALL_CONFIGURATIONS == list(ConfigurationName)
    assert len(ALL_CONFIGURATIONS) == 5


# 2. Every scenario/configuration pair has a unique identity ----------------------------

def test_every_pair_has_a_unique_record_path(tmp_path, fixture_manifest):
    paths = {
        record_path("run-x", configuration, scenario_id, tmp_path)
        for configuration in ALL_CONFIGURATIONS
        for scenario_id in fixture_manifest["scenario_ids"][:3]
    }
    assert len(paths) == len(ALL_CONFIGURATIONS) * 3


# 3. Completed records are skipped on resume ---------------------------------------------

def test_resume_skips_already_completed_pairs(tmp_path, fixture_paths, fixture_manifest):
    first = _run(tmp_path, fixture_paths, fixture_manifest)
    assert first["complete"] is True
    assert first["completed_this_call"] == first["total_expected_pairs"]

    second = _run(tmp_path, fixture_paths, fixture_manifest)
    assert second["completed_this_call"] == 0  # nothing re-run
    assert second["pairs_attempted_this_call"] == 0
    assert second["complete"] is True


# 4 & 5. Incomplete/corrupted records are handled safely and retried --------------------

@pytest.mark.parametrize("bad_content", ["", "{not valid json", json.dumps({"record_schema": "run-record-1"})])
def test_corrupted_or_incomplete_records_are_detected_and_retried(tmp_path, fixture_paths, fixture_manifest, bad_content):
    run_id = "t24-corrupt"
    configuration = ConfigurationName.BASELINE
    scenario_id = fixture_manifest["scenario_ids"][0]
    root = tmp_path / "bench"
    path = record_path(run_id, configuration, scenario_id, root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(bad_content, encoding="utf-8")

    assert is_valid_record(path, configuration, scenario_id, run_id) is False
    assert (configuration, scenario_id) in pending_pairs(run_id, [scenario_id], [configuration], root)

    summary = _run(tmp_path, fixture_paths, fixture_manifest, run_id=run_id, configurations=[configuration])
    assert is_valid_record(path, configuration, scenario_id, run_id) is True
    assert summary["complete"] is True


# 6. Atomic persistence works -------------------------------------------------------------

def test_persist_atomic_leaves_no_temp_file_and_refuses_to_overwrite_a_valid_record(tmp_path):
    run_id, configuration, scenario_id = "t24-atomic", ConfigurationName.BASELINE, "S000001"
    path = record_path(run_id, configuration, scenario_id, tmp_path)
    record = {
        "record_schema": "run-record-1", "experiment_id": f"baseline__{scenario_id}__{run_id}",
        "configuration": "baseline", "status": "decision",
    }
    from src.models.experiment import make_experiment_id
    record["experiment_id"] = make_experiment_id(configuration, scenario_id, run_id)

    persist_atomic(record, path, configuration=configuration, scenario_id=scenario_id, run_id=run_id)
    assert path.is_file()
    assert list(path.parent.glob("*.tmp*")) == []

    # 7. Duplicate records are prevented -------------------------------------------------
    with pytest.raises(FileExistsError):
        persist_atomic(record, path, configuration=configuration, scenario_id=scenario_id, run_id=run_id)


# 8. A single scenario failure does not terminate the run --------------------------------

def test_one_pairs_infra_failure_does_not_abort_the_rest(tmp_path, fixture_paths, fixture_manifest, monkeypatch):
    run_id = "t24-partial-failure"
    scenario_ids = fixture_manifest["scenario_ids"][:3]
    boom_id = scenario_ids[0]
    real_run_record = run_experiment_module.run_record

    def flaky_run_record(configuration, scenario, *args, **kwargs):
        if configuration == ConfigurationName.BASELINE and scenario.scenario_id == boom_id:
            raise RuntimeError("simulated infra failure")
        return real_run_record(configuration, scenario, *args, **kwargs)

    monkeypatch.setattr("experiments.benchmark.run_record", flaky_run_record)
    summary = run_benchmark(
        run_id=run_id, scenario_ids=scenario_ids, configurations=[ConfigurationName.BASELINE],
        dry_run=True, root=tmp_path / "bench",
        users_path=fixture_paths[0], scenarios_path=fixture_paths[1], manifest=fixture_manifest,
    )
    assert summary["infra_failures_this_call"] == 1
    assert summary["completed_this_call"] == 2
    assert summary["total_missing_pairs"] == 1  # the failed pair stays pending, not silently dropped

    infra_log = (tmp_path / "bench" / run_id / "infra_failures.jsonl")
    assert infra_log.is_file()
    entries = [json.loads(line) for line in infra_log.read_text(encoding="utf-8").splitlines()]
    assert entries[0]["scenario_id"] == boom_id


# 13. The production execution guard blocks inference without explicit authorization -----

def test_run_benchmark_refuses_real_execution_without_authorization(tmp_path, fixture_paths, fixture_manifest):
    with pytest.raises(PermissionError):
        run_benchmark(
            run_id="t24-guard", scenario_ids=fixture_manifest["scenario_ids"][:1],
            dry_run=False, authorized=False, root=tmp_path / "bench",
            users_path=fixture_paths[0], scenarios_path=fixture_paths[1], manifest=fixture_manifest,
        )


def test_cli_execute_without_matching_confirm_stops_before_any_record_is_written(tmp_path, capsys):
    root = tmp_path / "bench"
    with pytest.raises(SystemExit) as exc_info:
        main(["execute", "--run-id", "t24-cli-guard"])
    assert exc_info.value.code == 2
    assert not root.exists()  # nothing was attempted, let alone persisted

    with pytest.raises(SystemExit):
        main(["execute", "--run-id", "t24-cli-guard", "--confirm", "not the phrase"])
    assert CONFIRM_PHRASE != "not the phrase"


# 14. Dry-run mode never initializes or calls the LLM --------------------------------------

def test_dry_run_never_constructs_a_real_model_client(tmp_path, fixture_paths, fixture_manifest, monkeypatch):
    def boom(*_args, **_kwargs):
        raise AssertionError("dry-run must never construct a real Ollama client")

    monkeypatch.setattr("src.agents._llm_agent.BoundedOllamaClient", boom)
    monkeypatch.setattr("src.agents.baseline.OllamaLLMClient", boom)

    summary = _run(tmp_path, fixture_paths, fixture_manifest, run_id="t24-offline")
    assert summary["complete"] is True
    assert summary["dry_run"] is True
