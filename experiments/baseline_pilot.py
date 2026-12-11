"""Execution infrastructure for the approved 35-scenario BASELINE pilot.

This module is additive: it never modifies experiments/manifest.py,
experiments/run_experiment.py, any src/agents/*.py, or any frozen dataset. It
reuses experiments.run_experiment's existing load/dispatch/validate/persist
functions and wraps them with what that layer does not yet record --
per-scenario timestamps, duration, the Ollama model digest, retry count
(fixed at 0 -- see "Retries" below), and per-scenario failure isolation so one
bad scenario cannot abort the batch -- without changing the frozen
ExperimentInput/ExperimentOutput/ExecutionMetadata contract. The additional
fields live in a separate, collector-level JSON record, not in the frozen
schema.

Scenario selection: PILOT_SCENARIO_IDS below is the exact, frozen 35-ID
sample approved in docs/pilot_protocol.md. It is a literal constant, not
re-sampled at run time -- `verify_pilot_selection()` re-derives the same 35
IDs from the documented deterministic procedure and raises if they ever
diverge, so this constant cannot silently drift from the dataset it was
sampled against.

Retries: deliberately fixed at 0 for every scenario. src/agents/_llm_client.py
already documents, by design, "No retry logic ... retrying here would only
add complexity without changing what happens next" for a single local Ollama
call. Adding retries at the collector level would contradict that documented
design rather than follow it, so none are added; every execution record
still reports retry_count=0 explicitly rather than omitting the field.

Usage:
    python -m experiments.baseline_pilot                  # all 35 scenarios
    python -m experiments.baseline_pilot --scenario-id S000126 S000155  # subset, for smoke-testing
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
import traceback
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from experiments.manifest import build_manifest
from experiments.run_experiment import (
    CONFIGS_DIR,
    DEFAULT_RESULTS_DIR,
    DEFAULT_SCENARIOS_PATH,
    DEFAULT_USERS_PATH,
    load_scenarios,
    load_users,
    persist_result,
    result_path,
    run_scenario,
)
from src.config import load_config
from src.models.experiment import ConfigurationName
from src.utils import load_json, new_experiment_id, save_json

# The 35 scenario_ids approved in docs/pilot_protocol.md ("Full scenario_id
# list"). Literal, not re-sampled here -- see verify_pilot_selection().
PILOT_SCENARIO_IDS: list[str] = [
    "S000126", "S000155", "S000165", "S000449", "S000480", "S000523", "S000571",
    "S000732", "S001162", "S001272", "S001432", "S001867", "S002165", "S002794",
    "S002872", "S003024", "S003062", "S003271", "S003463", "S003682", "S003687",
    "S003773", "S003793", "S003796", "S004569", "S004758", "S004814", "S004816",
    "S004821", "S004912", "S004928", "S004942", "S004960", "S004975", "S004979",
]

PILOT_CONFIGURATION = ConfigurationName.BASELINE
PILOT_ROOT = REPO_ROOT / "results" / "experiments" / "baseline_pilot"
OLLAMA_BASE_URL = "http://localhost:11434"

# Prefixes baseline.py itself uses when it abstains (src/agents/baseline.py:
# _abstain_output callers) -- read-only pattern matching for execution
# reporting, never used to change behavior.
_PARSE_FAILURE_PREFIX = "The model responded, but its output could not be parsed"
_BACKEND_FAILURE_PREFIX = "The language model backend could not be reached or failed"


def verify_pilot_selection(scenarios_path: Path = DEFAULT_SCENARIOS_PATH) -> None:
    """Re-derive the 35-scenario sample from the documented procedure
    (docs/pilot_protocol.md, "Selection procedure") and raise if it does not
    exactly match PILOT_SCENARIO_IDS -- an integrity gate against the dataset
    or the constant having silently drifted since the sample was approved."""
    import random

    from experiments.manifest import DEFAULT_GROUND_TRUTH_PATH

    scenarios = load_json(scenarios_path)["scenarios"]
    ground_truth = {r["scenario_id"]: r for r in load_json(DEFAULT_GROUND_TRUTH_PATH)["ground_truth"]}
    scenario_types = ["BUDGETING", "DEBT_PRIORITIZATION", "EMERGENCY_FUND", "INVESTMENT_ALLOCATION", "RETIREMENT"]
    edge_user_ids = {f"U{i:06d}" for i in range(951, 1001)}
    abstained_ids = {sid for sid, r in ground_truth.items() if r["abstention"]}

    ordinary_pool: dict[str, list[str]] = {t: [] for t in scenario_types}
    edge_pool: dict[str, list[str]] = {t: [] for t in scenario_types}
    abstention_pool: list[str] = []
    for s in scenarios:
        sid, uid, stype = s["scenario_id"], s["user_id"], s["scenario_type"]
        if uid in edge_user_ids:
            edge_pool[stype].append(sid)
        elif sid in abstained_ids:
            abstention_pool.append(sid)
        else:
            ordinary_pool[stype].append(sid)
    for t in scenario_types:
        ordinary_pool[t].sort()
        edge_pool[t].sort()
    abstention_pool.sort()

    rng = random.Random(42)
    derived: list[str] = []
    for t in scenario_types:
        derived.extend(rng.sample(ordinary_pool[t], 4))
    for t in scenario_types:
        derived.extend(rng.sample(edge_pool[t], 2))
    derived.extend(rng.sample(abstention_pool, 5))

    if sorted(derived) != sorted(PILOT_SCENARIO_IDS):
        raise RuntimeError(
            "Pilot selection integrity check failed: re-deriving the sample from "
            "docs/pilot_protocol.md's documented procedure does not match "
            "PILOT_SCENARIO_IDS. Refusing to run against a possibly-stale sample."
        )


def get_model_digest(model_name: str, base_url: str = OLLAMA_BASE_URL) -> str | None:
    """Best-effort: returns the running Ollama server's reported digest for
    `model_name`, or None (never a fabricated value) if the server is
    unreachable or the model isn't listed."""
    try:
        response = requests.get(f"{base_url}/api/tags", timeout=5.0)
        response.raise_for_status()
        for model in response.json().get("models", []):
            if model.get("name") == model_name or model.get("model") == model_name:
                return model.get("digest")
    except requests.exceptions.RequestException:
        return None
    return None


def _classify_outcome(output) -> str:
    """Read-only classification of one ExperimentOutput for the execution
    summary. Never changes behavior -- only labels an outcome that already
    happened, by inspecting fields baseline.py itself already sets."""
    if not output.abstention:
        return "decision"
    if output.abstention_reason is not None and output.abstention_reason.value == "TOOL_FAILURE":
        return "abstained_backend_failure"
    if output.explanation.startswith(_PARSE_FAILURE_PREFIX):
        return "abstained_unparseable"
    if output.abstention_reason is not None and output.abstention_reason.value == "OTHER":
        return "abstained_other"
    return "abstained_model_reported"


@dataclass
class ScenarioExecutionRecord:
    scenario_id: str
    experiment_id: str | None
    configuration: str
    model_identifier: str | None
    model_digest: str | None
    prompt_version: str | None
    started_at: str
    finished_at: str
    duration_seconds: float
    status: str  # "success" | "failed"
    outcome: str | None  # one of _classify_outcome's labels, only when status == "success"
    retry_count: int
    error_type: str | None
    error_message: str | None


def _display_path(path: Path) -> str:
    """Repo-relative for readability when possible; falls back to the
    absolute path (e.g. under a test's tmp_path, which isn't under REPO_ROOT)."""
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _setup_logger(log_path: Path) -> logging.Logger:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(f"financial_copilot.baseline_pilot.{log_path.stem}")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(formatter)
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    logger.addHandler(stream_handler)
    return logger


def run_pilot(
    scenario_ids: list[str] | None = None,
    *,
    output_root: Path = PILOT_ROOT,
    results_dir: Path = DEFAULT_RESULTS_DIR,
    users_path: Path = DEFAULT_USERS_PATH,
    scenarios_path: Path = DEFAULT_SCENARIOS_PATH,
    configs_dir: Path = CONFIGS_DIR,
    skip_selection_check: bool = False,
) -> dict:
    """Execute `scenario_ids` (default: the full approved 35) through the
    BASELINE configuration, recording full execution metadata. Never raises
    on a per-scenario failure -- records it and continues. Returns the
    run_summary dict (also written to disk)."""
    scenario_ids = list(PILOT_SCENARIO_IDS) if scenario_ids is None else list(scenario_ids)
    if not skip_selection_check and scenario_ids == PILOT_SCENARIO_IDS:
        verify_pilot_selection(scenarios_path)

    run_id = new_experiment_id("baseline_pilot")
    run_dir = output_root / run_id
    raw_dir = run_dir / "raw_outputs"
    parsed_dir = run_dir / "parsed_outputs"
    meta_dir = run_dir / "execution_metadata"
    logs_dir = run_dir / "logs"
    for d in (raw_dir, parsed_dir, meta_dir, logs_dir):
        d.mkdir(parents=True, exist_ok=True)

    logger = _setup_logger(logs_dir / f"{run_id}.log")
    logger.info("Starting baseline pilot run_id=%s, %d scenario(s)", run_id, len(scenario_ids))

    users_by_id = load_users(users_path)
    scenarios_by_id = load_scenarios(scenarios_path)
    config = load_config(configs_dir / f"{PILOT_CONFIGURATION.value}.yaml")
    manifest = build_manifest()
    model_identifier = config.model_id
    model_digest = get_model_digest(model_identifier)
    if model_digest is None:
        logger.warning("Could not obtain a model digest for %s (Ollama unreachable or model not listed).", model_identifier)
    else:
        logger.info("Model %s digest: %s", model_identifier, model_digest)

    missing = [sid for sid in scenario_ids if sid not in scenarios_by_id]
    if missing:
        raise ValueError(f"Unknown scenario_id(s) in pilot sample: {missing}")

    records: list[ScenarioExecutionRecord] = []
    run_started_at = datetime.now(timezone.utc)

    for scenario_id in scenario_ids:
        scenario = scenarios_by_id[scenario_id]
        started_at = datetime.now(timezone.utc)
        t0 = time.monotonic()
        experiment_id = None
        status = "failed"
        outcome = None
        error_type = None
        error_message = None

        try:
            output = run_scenario(PILOT_CONFIGURATION, scenario, users_by_id, run_id, config, manifest)
            experiment_id = output.experiment_id
            outcome = _classify_outcome(output)
            status = "success"

            persist_result(output, results_dir)  # existing results/raw/baseline/ convention, unchanged
            save_json(output, raw_dir / f"{experiment_id}.json")
            save_json(
                {
                    "experiment_id": experiment_id,
                    "scenario_id": scenario_id,
                    "decision": output.decision,
                    "explanation": output.explanation,
                    "abstention": output.abstention,
                    "abstention_reason": output.abstention_reason.value if output.abstention_reason else None,
                    "outcome": outcome,
                },
                parsed_dir / f"{experiment_id}.json",
            )
            logger.info("scenario=%s experiment_id=%s outcome=%s", scenario_id, experiment_id, outcome)
        except Exception as exc:  # noqa: BLE001 -- deliberately broad: isolate this scenario, never abort the batch
            error_type = type(exc).__name__
            error_message = str(exc)
            logger.error("scenario=%s FAILED: %s: %s", scenario_id, error_type, error_message)
            logger.debug("traceback for %s:\n%s", scenario_id, traceback.format_exc())

        finished_at = datetime.now(timezone.utc)
        duration = time.monotonic() - t0
        record = ScenarioExecutionRecord(
            scenario_id=scenario_id,
            experiment_id=experiment_id,
            configuration=PILOT_CONFIGURATION.value,
            model_identifier=model_identifier,
            model_digest=model_digest,
            prompt_version=config.prompt_version,
            started_at=started_at.isoformat(),
            finished_at=finished_at.isoformat(),
            duration_seconds=round(duration, 4),
            status=status,
            outcome=outcome,
            retry_count=0,
            error_type=error_type,
            error_message=error_message,
        )
        records.append(record)
        save_json(asdict(record), meta_dir / f"{scenario_id}.json")

    run_finished_at = datetime.now(timezone.utc)

    attempted = len(records)
    completed = sum(1 for r in records if r.status == "success")
    failed = sum(1 for r in records if r.status == "failed")
    outcome_counts: dict[str, int] = {}
    for r in records:
        if r.outcome:
            outcome_counts[r.outcome] = outcome_counts.get(r.outcome, 0) + 1

    summary = {
        "run_id": run_id,
        "configuration": PILOT_CONFIGURATION.value,
        "approved_scenario_count": len(PILOT_SCENARIO_IDS),
        "scenario_ids_attempted": scenario_ids,
        "attempted": attempted,
        "completed": completed,
        "failed": failed,
        "outcome_counts": outcome_counts,
        "retries_performed": 0,
        "retry_policy": "fixed at 0 by design -- see module docstring (src/agents/_llm_client.py's documented no-retry rationale)",
        "model_identifier": model_identifier,
        "model_digest": model_digest,
        "prompt_version": config.prompt_version,
        "dataset_version": manifest.get("dataset_version"),
        "scenario_dataset_version": manifest.get("scenario_dataset_version"),
        "started_at": run_started_at.isoformat(),
        "finished_at": run_finished_at.isoformat(),
        "total_duration_seconds": round((run_finished_at - run_started_at).total_seconds(), 4),
        "output_locations": {
            "raw_outputs": _display_path(raw_dir),
            "parsed_outputs": _display_path(parsed_dir),
            "execution_metadata": _display_path(meta_dir),
            "logs": _display_path(logs_dir),
            "results_raw_baseline": _display_path(results_dir / PILOT_CONFIGURATION.value),
        },
    }
    save_json(summary, run_dir / "run_summary.json")
    logger.info(
        "Pilot run complete: attempted=%d completed=%d failed=%d outcome_counts=%s",
        attempted, completed, failed, outcome_counts,
    )
    for handler in list(logger.handlers):
        handler.close()
        logger.removeHandler(handler)
    return summary


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--scenario-id",
        nargs="+",
        default=None,
        help="Override the approved 35-scenario sample with an explicit subset, for smoke-testing only.",
    )
    args = parser.parse_args(argv)
    summary = run_pilot(scenario_ids=args.scenario_id)
    print(f"run_id={summary['run_id']} attempted={summary['attempted']} "
          f"completed={summary['completed']} failed={summary['failed']}")
    print(f"outcome_counts={summary['outcome_counts']}")


if __name__ == "__main__":
    main()
