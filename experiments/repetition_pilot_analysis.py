"""Stage I, Task 17 -- analysis of the repetition-pilot records produced by
experiments.repetition_pilot. Read-only over the pilot's own output
directory and the frozen datasets; writes exactly one new file, the
analysis summary, inside the pilot's own directory.

Usage:
    python -m experiments.repetition_pilot_analysis
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from experiments.repetition_pilot import CATEGORIES, MANIFEST_PATH, PILOT_DIR, RESULTS_DIR
from src.evaluation import abstention_metrics, evidence_grounding_consistency, free_text_faithfulness
from src.evaluation.decision_classifier import classify as classify_decision
from src.models.scenario import ScenarioType

GROUND_TRUTH_PATH = REPO_ROOT / "data" / "synthetic" / "ground_truth.json"
SUMMARY_PATH = PILOT_DIR / "analysis_summary.json"
CONFIGS = ["baseline", "rag", "personalized_lite"]
REPS = ["task17-pilot-rep1", "task17-pilot-rep2", "task17-pilot-rep3"]


def load_records() -> dict[str, dict[str, list[dict]]]:
    """{configuration: {scenario_id: [record_rep1, record_rep2, record_rep3]}},
    reps ordered by REPS, missing reps simply absent from the list (an
    infrastructure failure never fabricates a placeholder record)."""
    out: dict[str, dict[str, list[dict]]] = {c: defaultdict(list) for c in CONFIGS}
    for config in CONFIGS:
        config_dir = RESULTS_DIR / config
        if not config_dir.exists():
            continue
        by_scenario_rep: dict[str, dict[str, dict]] = defaultdict(dict)
        for f in config_dir.glob("*.json"):
            record = json.loads(f.read_text(encoding="utf-8"))
            sid = record["input"]["scenario_id"]
            by_scenario_rep[sid][record["run_id"]] = record
        for sid, by_rep in by_scenario_rep.items():
            out[config][sid] = [by_rep[r] for r in REPS if r in by_rep]
    return out


def execution_and_validity(records_by_scenario: dict[str, list[dict]], planned: int) -> dict:
    all_records = [r for recs in records_by_scenario.values() for r in recs]
    completed = len(all_records)
    status_counts: dict[str, int] = defaultdict(int)
    for r in all_records:
        status_counts[r["status"]] += 1
    empty_output = sum(1 for r in all_records if not r.get("raw_model_output"))
    schema_valid = sum(1 for r in all_records if r["status"] != "error")
    return {
        "planned_calls": planned,
        "completed_calls": completed,
        "infrastructure_missing_calls": planned - completed,
        "status_counts": dict(status_counts),
        "empty_raw_output_count": empty_output,
        "schema_valid_count": schema_valid,
        "schema_valid_rate": round(schema_valid / completed, 4) if completed else None,
        "error_records": [
            {"scenario_id": r["input"]["scenario_id"], "run_id": r["run_id"],
             "category": r["error"]["category"] if r.get("error") else None,
             "detail": r["error"]["detail"] if r.get("error") else None}
            for r in all_records if r["status"] == "error"
        ],
    }


def repetition_consistency(
    config: str, records_by_scenario: dict[str, list[dict]], scenario_type_by_id: dict[str, str]
) -> dict:
    per_scenario = []
    for sid, recs in records_by_scenario.items():
        if len(recs) < 2:
            per_scenario.append({"scenario_id": sid, "n_reps": len(recs), "note": "fewer than 2 reps available"})
            continue
        statuses = [r["status"] for r in recs]
        status_consistent = len(set(statuses)) == 1

        decision_candidates = []
        for r in recs:
            if r["status"] != "decision":
                continue
            text = (r.get("parsed_output") or {}).get("decision") or ""
            result = classify_decision(ScenarioType(scenario_type_by_id[sid]), text)
            decision_candidates.append(result.candidate_id if result.status == "mapped" else f"unmapped:{result.status}")
        decision_consistent = len(set(decision_candidates)) <= 1 if decision_candidates else None

        abstention_reasons = [
            (r.get("parsed_output") or {}).get("abstention_reason") for r in recs if r["status"] == "abstention"
        ]
        reason_consistent = len(set(abstention_reasons)) <= 1 if abstention_reasons else None

        explanations = [(r.get("parsed_output") or {}).get("explanation") for r in recs]
        explanation_identical = len(set(explanations)) <= 1

        per_scenario.append(
            {
                "scenario_id": sid,
                "n_reps": len(recs),
                "statuses": statuses,
                "status_consistent": status_consistent,
                "decision_classifier_candidates": decision_candidates or None,
                "decision_consistent": decision_consistent,
                "abstention_reasons": abstention_reasons or None,
                "abstention_reason_consistent": reason_consistent,
                "explanation_identical_across_reps": explanation_identical,
            }
        )

    n = len(per_scenario)
    status_inconsistent = sum(1 for s in per_scenario if s.get("status_consistent") is False)
    decision_inconsistent = sum(1 for s in per_scenario if s.get("decision_consistent") is False)
    reason_inconsistent = sum(1 for s in per_scenario if s.get("abstention_reason_consistent") is False)

    return {
        "per_scenario": per_scenario,
        "scenarios_evaluated": n,
        "status_consistent_count": n - status_inconsistent,
        "status_inconsistent_count": status_inconsistent,
        "status_inconsistent_rate": round(status_inconsistent / n, 4) if n else None,
        "decision_inconsistent_count": decision_inconsistent,
        "decision_inconsistent_rate": round(decision_inconsistent / n, 4) if n else None,
        "abstention_reason_inconsistent_count": reason_inconsistent,
        "inconsistent_scenario_ids": sorted(
            s["scenario_id"] for s in per_scenario
            if s.get("status_consistent") is False or s.get("decision_consistent") is False
        ),
    }


def d1_d2_d4(config: str, records_by_scenario: dict[str, list[dict]], gt_by_id: dict[str, dict]) -> dict:
    all_records = [(sid, r) for sid, recs in records_by_scenario.items() for r in recs]

    # D4 -- abstention confusion matrix, one case per call (pools all reps).
    abstention_cases = [
        abstention_metrics.AbstentionCase(
            scenario_id=sid,
            configuration=config,
            model_abstained=r["status"] == "abstention",
            reference_abstains=gt_by_id[sid]["abstention"],
            abstention_reason=(r.get("parsed_output") or {}).get("abstention_reason"),
        )
        for sid, r in all_records
        if r["status"] != "error"
    ]
    d4 = abstention_metrics.confusion(abstention_cases) if abstention_cases else None

    # D2 -- free-text faithfulness, one case per call.
    d2_cases = []
    for sid, r in all_records:
        if r["status"] == "error":
            continue
        decision_text = (r.get("parsed_output") or {}).get("decision") or ""
        explanation_text = (r.get("parsed_output") or {}).get("explanation") or ""
        consistency = free_text_faithfulness.decision_explanation_consistency(
            ScenarioType(gt_by_id[sid]["scenario_type"]), decision_text, explanation_text
        )
        evidence_ids = free_text_faithfulness.evidence_ids_in_prompt_from_record(r)
        citation = free_text_faithfulness.citation_support(explanation_text, evidence_ids) if evidence_ids is not None else None
        d2_cases.append(
            free_text_faithfulness.FreeTextFaithfulnessCase(
                scenario_id=sid, configuration=config, consistency=consistency, citation=citation
            )
        )
    d2 = free_text_faithfulness.summarize(d2_cases) if d2_cases else None

    # D1 -- RAG-only evidence-grounding consistency.
    d1 = None
    if config == "rag":
        d1_cases = []
        for sid, r in all_records:
            if r["status"] == "error":
                continue
            grounding = evidence_grounding_consistency.grounding_from_record(r)
            outcome_stub = SimpleNamespace(scenario_id=sid, baseline_abstained=r["status"] == "abstention")
            d1_cases.append(evidence_grounding_consistency.classify(outcome_stub, grounding))
        d1 = evidence_grounding_consistency.summarize(d1_cases) if d1_cases else None

    return {"D1_evidence_grounding_consistency": d1, "D2_free_text_faithfulness": d2, "D4_abstention_confusion": d4}


def main() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    ground_truth = json.loads(GROUND_TRUTH_PATH.read_text(encoding="utf-8"))["ground_truth"]
    gt_by_id = {r["scenario_id"]: r for r in ground_truth}
    scenario_type_by_id = {s["scenario_id"]: s["scenario_type"] for s in manifest["scenarios"]}

    records = load_records()
    planned_per_config = len(manifest["scenario_ids"]) * len(REPS)

    summary: dict = {"pilot_manifest_seed": manifest["seed"], "scenario_ids": manifest["scenario_ids"], "configurations": {}}
    for config in CONFIGS:
        by_scenario = records[config]
        exec_validity = execution_and_validity(by_scenario, planned_per_config)
        consistency = repetition_consistency(config, by_scenario, scenario_type_by_id)
        metrics = d1_d2_d4(config, by_scenario, gt_by_id)

        by_category = defaultdict(lambda: {"scenarios": 0, "status_inconsistent": 0, "decision_inconsistent": 0})
        for row in consistency["per_scenario"]:
            cat = scenario_type_by_id[row["scenario_id"]]
            by_category[cat]["scenarios"] += 1
            if row.get("status_consistent") is False:
                by_category[cat]["status_inconsistent"] += 1
            if row.get("decision_consistent") is False:
                by_category[cat]["decision_inconsistent"] += 1

        summary["configurations"][config] = {
            "execution_and_validity": exec_validity,
            "repetition_consistency": consistency,
            "category_breakdown": {cat: dict(by_category[cat]) for cat in CATEGORIES},
            "metrics": metrics,
        }

    SUMMARY_PATH.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    print(f"Wrote {SUMMARY_PATH}")


if __name__ == "__main__":
    main()
