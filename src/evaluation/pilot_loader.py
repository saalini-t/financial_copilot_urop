"""Read-only loaders for the baseline pilot's experimental records and the
frozen benchmark data they are evaluated against.

Nothing in this module writes to results/experiments/baseline_pilot/,
results/raw/, or any file under data/synthetic/. Part 2 (evaluation) only
reads what Part 1 (execution) already produced.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from src.utils import load_json

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
PILOT_RUNS_ROOT = REPO_ROOT / "results" / "experiments" / "baseline_pilot"
DEFAULT_USERS_PATH = REPO_ROOT / "data" / "synthetic" / "users.json"
DEFAULT_SCENARIOS_PATH = REPO_ROOT / "data" / "synthetic" / "scenarios.json"
DEFAULT_GROUND_TRUTH_PATH = REPO_ROOT / "data" / "synthetic" / "ground_truth.json"
DEFAULT_MANIFEST_PATH = REPO_ROOT / "data" / "synthetic" / "experiment_manifest.json"

# The 3 strata exactly as documented in docs/pilot_protocol.md ("Selected
# scenarios"). Kept here, independent of experiments/baseline_pilot.py's flat
# PILOT_SCENARIO_IDS list, and cross-checked against it by
# tests/test_pilot_validation.py so the two can never silently diverge.
ORDINARY_SCENARIO_IDS: list[str] = [
    "S000126", "S000571", "S003271", "S003796",
    "S000732", "S001162", "S001272", "S001432",
    "S000523", "S003463", "S003773", "S003793",
    "S000449", "S002794", "S003024", "S004569",
    "S000155", "S000165", "S000480", "S002165",
]
EDGE_CASE_SCENARIO_IDS: list[str] = [
    "S004816", "S004821",
    "S004912", "S004942",
    "S004758", "S004928",
    "S004814", "S004979",
    "S004960", "S004975",
]
GUARANTEED_ABSTENTION_SCENARIO_IDS: list[str] = [
    "S001867", "S002872", "S003062", "S003682", "S003687",
]

ALL_PILOT_SCENARIO_IDS: list[str] = (
    ORDINARY_SCENARIO_IDS + EDGE_CASE_SCENARIO_IDS + GUARANTEED_ABSTENTION_SCENARIO_IDS
)


def scenario_subset(scenario_id: str) -> str:
    """One of 'ordinary', 'edge_case', 'guaranteed_abstention'. Raises
    KeyError for any scenario_id outside the approved 35 -- callers must not
    silently treat an unauthorized scenario as belonging to a subset."""
    if scenario_id in ORDINARY_SCENARIO_IDS:
        return "ordinary"
    if scenario_id in EDGE_CASE_SCENARIO_IDS:
        return "edge_case"
    if scenario_id in GUARANTEED_ABSTENTION_SCENARIO_IDS:
        return "guaranteed_abstention"
    raise KeyError(f"{scenario_id} is not one of the approved 35 pilot scenarios")


def discover_run_dirs(runs_root: Path = PILOT_RUNS_ROOT) -> list[Path]:
    if not runs_root.exists():
        return []
    return sorted(p for p in runs_root.iterdir() if p.is_dir())


def official_run_dir(runs_root: Path = PILOT_RUNS_ROOT) -> Path:
    """The single official pilot run, per docs/baseline_pilot_execution_report.md.
    Raises if zero or more than one run directory exists -- Part 2 must never
    guess which run is official, nor silently merge multiple runs."""
    run_dirs = discover_run_dirs(runs_root)
    if len(run_dirs) == 0:
        raise FileNotFoundError(f"No pilot run directories found under {runs_root}")
    if len(run_dirs) > 1:
        raise RuntimeError(
            f"Expected exactly one official pilot run under {runs_root}, found "
            f"{len(run_dirs)}: {[d.name for d in run_dirs]}. Refusing to guess or merge."
        )
    return run_dirs[0]


@dataclass
class PilotRecord:
    """One scenario's full, cross-referenced record from the official run."""

    scenario_id: str
    experiment_id: str | None
    raw_output: dict | None
    parsed_output: dict | None
    execution_metadata: dict | None


def load_run_summary(run_dir: Path) -> dict:
    return load_json(run_dir / "run_summary.json")


def load_pilot_records(run_dir: Path) -> dict[str, PilotRecord]:
    """Cross-reference raw_outputs/, parsed_outputs/, and execution_metadata/
    by scenario_id. A scenario present in one directory but not another is
    preserved as None in that field, not silently dropped -- Phase 2's
    correspondence check depends on seeing exactly that."""
    raw_by_scenario: dict[str, dict] = {}
    for f in (run_dir / "raw_outputs").glob("*.json"):
        d = load_json(f)
        raw_by_scenario[d["scenario_id"]] = d

    parsed_by_scenario: dict[str, dict] = {}
    for f in (run_dir / "parsed_outputs").glob("*.json"):
        d = load_json(f)
        parsed_by_scenario[d["scenario_id"]] = d

    meta_by_scenario: dict[str, dict] = {}
    for f in (run_dir / "execution_metadata").glob("*.json"):
        d = load_json(f)
        meta_by_scenario[d["scenario_id"]] = d

    all_ids = set(raw_by_scenario) | set(parsed_by_scenario) | set(meta_by_scenario)
    records: dict[str, PilotRecord] = {}
    for sid in all_ids:
        raw = raw_by_scenario.get(sid)
        parsed = parsed_by_scenario.get(sid)
        meta = meta_by_scenario.get(sid)
        experiment_id = (raw or {}).get("experiment_id") or (meta or {}).get("experiment_id")
        records[sid] = PilotRecord(
            scenario_id=sid,
            experiment_id=experiment_id,
            raw_output=raw,
            parsed_output=parsed,
            execution_metadata=meta,
        )
    return records


def load_frozen_benchmark(
    users_path: Path = DEFAULT_USERS_PATH,
    scenarios_path: Path = DEFAULT_SCENARIOS_PATH,
    ground_truth_path: Path = DEFAULT_GROUND_TRUTH_PATH,
) -> dict:
    """Read-only. Returns {"users": {...}, "scenarios": {...}, "ground_truth": {...}},
    each a dict keyed by id."""
    users = {u["user_id"]: u for u in load_json(users_path)["users"]}
    scenarios = {s["scenario_id"]: s for s in load_json(scenarios_path)["scenarios"]}
    ground_truth = {r["scenario_id"]: r for r in load_json(ground_truth_path)["ground_truth"]}
    return {"users": users, "scenarios": scenarios, "ground_truth": ground_truth}
