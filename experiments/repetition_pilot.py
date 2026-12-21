"""Stage I, Task 17 -- controlled repetition pilot for Qwen2.5:7B / Prompt
v2.2 across BASELINE, RAG, and PERSONALIZED_LITE: 20 scenarios x 3
configurations x 3 repetitions = 180 real inference calls, to measure
output variability before deciding the repetition policy for the main
five-configuration benchmark. Not the main benchmark itself.

Usage:
    python -m experiments.repetition_pilot select   # writes the sample manifest only
    python -m experiments.repetition_pilot run       # runs the 180 calls (real inference)
"""

from __future__ import annotations

import json
import random
import sys
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from experiments.manifest import build_manifest
from experiments.run_experiment import CONFIGS_DIR, run_scenarios
from src.models.experiment import ConfigurationName

PILOT_SEED = 20261219  # fixed before any model output was observed (today's date, Task 17 kickoff)
PER_CATEGORY = 4
CATEGORIES = ["BUDGETING", "DEBT_PRIORITIZATION", "INVESTMENT_ALLOCATION", "RETIREMENT", "EMERGENCY_FUND"]
CONFIGURATIONS = [ConfigurationName.BASELINE, ConfigurationName.RAG, ConfigurationName.PERSONALIZED_LITE]
REPETITIONS = 3

SCENARIOS_PATH = REPO_ROOT / "data" / "synthetic" / "scenarios.json"
GROUND_TRUTH_PATH = REPO_ROOT / "data" / "synthetic" / "ground_truth.json"
PILOT_DIR = REPO_ROOT / "results" / "pilots" / "task17_repetition_pilot"
RESULTS_DIR = PILOT_DIR / "records"
MANIFEST_PATH = PILOT_DIR / "pilot_sample_manifest.json"


def select_sample(seed: int = PILOT_SEED) -> dict:
    """4 scenarios per category, diversified by ground_truth_decision within
    the category where the population supports it. Deterministic given the
    seed; the seed and the full selection are recorded in the written
    manifest, not just used and discarded."""
    scenarios = json.loads(SCENARIOS_PATH.read_text(encoding="utf-8"))["scenarios"]
    ground_truth = json.loads(GROUND_TRUTH_PATH.read_text(encoding="utf-8"))["ground_truth"]
    gt_by_id = {r["scenario_id"]: r for r in ground_truth}

    by_category: dict[str, list[str]] = defaultdict(list)
    for s in scenarios:
        by_category[s["scenario_type"]].append(s["scenario_id"])

    rng = random.Random(seed)
    selected: list[dict] = []
    for category in CATEGORIES:
        ids = by_category[category]
        by_decision: dict[str, list[str]] = defaultdict(list)
        for sid in ids:
            by_decision[gt_by_id[sid]["ground_truth_decision"]].append(sid)
        decisions = sorted(by_decision)
        rng.shuffle(decisions)
        chosen: list[str] = []
        # round-robin across distinct ground_truth_decision values until PER_CATEGORY is reached
        while len(chosen) < PER_CATEGORY and any(by_decision[d] for d in decisions):
            for d in decisions:
                if len(chosen) >= PER_CATEGORY:
                    break
                pool = by_decision[d]
                if pool:
                    pick = rng.choice(pool)
                    pool.remove(pick)
                    chosen.append(pick)
        for sid in chosen:
            gt = gt_by_id[sid]
            selected.append(
                {
                    "scenario_id": sid,
                    "scenario_type": category,
                    "ground_truth_decision": gt["ground_truth_decision"],
                    "ground_truth_abstains": gt["abstention"],
                }
            )

    return {
        "seed": seed,
        "selection_method": (
            "Round-robin sampling by distinct ground_truth_decision value within each of the 5 "
            "scenario_type categories (1000 scenarios/category in the frozen 5,000-scenario "
            "population), 4 scenarios/category, using random.Random(seed).shuffle on the decision "
            "order and random.Random(seed).choice within each decision's remaining pool. "
            "Information-sufficiency stratification is NOT applied within a category: "
            "src/evaluation/information_sufficiency.py's stratification (Task 5B/7B) is "
            "scenario-TYPE-level, not per-scenario -- a category is either uniformly material "
            "(information-insufficient) or uniformly sufficient for BASELINE/RAG, and "
            "PERSONALIZED_LITE is never stratified by it at all (it always sees the full profile). "
            "There is no finer-grained per-scenario information-sufficiency label to stratify by."
        ),
        "scenario_ids": [s["scenario_id"] for s in selected],
        "scenarios": selected,
    }


def write_manifest() -> dict:
    PILOT_DIR.mkdir(parents=True, exist_ok=True)
    sample = select_sample()
    MANIFEST_PATH.write_text(json.dumps(sample, indent=2), encoding="utf-8")
    return sample


def run_pilot() -> None:
    if not MANIFEST_PATH.exists():
        sample = write_manifest()
    else:
        sample = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    scenario_ids = sample["scenario_ids"]
    manifest = build_manifest()

    log_path = PILOT_DIR / "run_log.jsonl"
    with log_path.open("a", encoding="utf-8") as log:
        for configuration in CONFIGURATIONS:
            for rep in range(1, REPETITIONS + 1):
                run_id = f"task17-pilot-rep{rep}"
                records = run_scenarios(
                    configuration,
                    scenario_ids,
                    run_id,
                    configs_dir=CONFIGS_DIR,
                    manifest=manifest,
                    results_dir=RESULTS_DIR,
                )
                for record in records:
                    log.write(
                        json.dumps(
                            {
                                "configuration": configuration.value,
                                "repetition": rep,
                                "scenario_id": record["input"]["scenario_id"],
                                "experiment_id": record["experiment_id"],
                                "status": record["status"],
                                "duration_seconds": record["duration_seconds"],
                            }
                        )
                        + "\n"
                    )
                    log.flush()
                print(f"{configuration.value} rep{rep}: {len(records)} calls done", flush=True)


def main(argv: list[str] | None = None) -> None:
    argv = argv if argv is not None else sys.argv[1:]
    if not argv or argv[0] not in ("select", "run"):
        print(__doc__)
        raise SystemExit(2)
    if argv[0] == "select":
        sample = write_manifest()
        print(f"Wrote {MANIFEST_PATH} with {len(sample['scenario_ids'])} scenario IDs")
    else:
        run_pilot()


if __name__ == "__main__":
    main()
