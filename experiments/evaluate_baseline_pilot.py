"""Part 2: independent verification and evaluation of the official
35-scenario BASELINE pilot run (results/experiments/baseline_pilot/).

Read-only over the pilot's raw/parsed/metadata records and the frozen
benchmark (users/scenarios/ground_truth); writes only under
results/evaluation/baseline_pilot/. Never modifies a frozen dataset, the
pilot protocol, the baseline prompt, or any official raw output.

Usage:
    python -m experiments.evaluate_baseline_pilot
"""

from __future__ import annotations

import hashlib
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.evaluation import abstention_analysis as aa
from src.evaluation import case_studies as cs
from src.evaluation import metrics
from src.evaluation import validation as val
from src.evaluation.pilot_loader import (
    DEFAULT_GROUND_TRUTH_PATH,
    DEFAULT_MANIFEST_PATH,
    DEFAULT_SCENARIOS_PATH,
    DEFAULT_USERS_PATH,
    load_frozen_benchmark,
    load_pilot_records,
    load_run_summary,
    official_run_dir,
)
from src.utils import load_json, save_json

EVALUATOR_VERSION = "1.0.0"
OUTPUT_ROOT = REPO_ROOT / "results" / "evaluation" / "baseline_pilot"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_evaluation(output_root: Path = OUTPUT_ROOT) -> dict:
    output_root.mkdir(parents=True, exist_ok=True)
    started_at = datetime.now(timezone.utc)

    run_dir = official_run_dir()
    run_summary = load_run_summary(run_dir)
    records = load_pilot_records(run_dir)
    benchmark = load_frozen_benchmark()

    # --- Phase 1/2: integrity + validation --------------------------------
    manifest = load_json(DEFAULT_MANIFEST_PATH)
    checksum_status = {
        name: (_sha256(path) == manifest["checksums"][key])
        for name, path, key in [
            ("users_json", DEFAULT_USERS_PATH, "users_json"),
            ("scenarios_json", DEFAULT_SCENARIOS_PATH, "scenarios_json"),
            ("ground_truth_json", DEFAULT_GROUND_TRUTH_PATH, "ground_truth_json"),
        ]
    }

    coverage = val.check_coverage(records)
    duplicates = val.find_duplicate_scenario_ids(run_dir / "raw_outputs")
    scenario_validations = val.validate_all(run_dir, records)
    val_summary = val.validation_summary(scenario_validations)

    save_json(val.to_jsonable(scenario_validations), output_root / "scenario_validation.json")

    # --- Phase 3-6: scoring -------------------------------------------------
    outcomes = metrics.score_all(records, benchmark)
    overall = metrics.overall_metrics(outcomes)
    by_category = metrics.metrics_by_category(outcomes)
    by_subset = metrics.metrics_by_subset(outcomes)

    save_json(metrics.outcomes_to_jsonable(outcomes), output_root / "validated_dataset.json")
    save_json(overall, output_root / "metrics_overall.json")
    save_json(by_category, output_root / "metrics_by_category.json")
    save_json(by_subset, output_root / "metrics_by_subset.json")

    # --- Phase 4: abstention analysis --------------------------------------
    other_cases = aa.investigate_other_reasons(records)
    other_summary = aa.other_reason_summary(other_cases)
    violation_outcomes = [o for o in outcomes if o.subset == "guaranteed_abstention" and not o.baseline_abstained]
    violation_detail = None
    if violation_outcomes:
        o = violation_outcomes[0]
        violation_detail = aa.investigate_guaranteed_abstention_violation(
            o.scenario_id, records[o.scenario_id], benchmark, o.classifier_candidate_id
        ).__dict__

    abstention_analysis_payload = {
        "other_reason_investigation": {
            "summary": other_summary,
            "cases": [c.__dict__ for c in other_cases],
        },
        "guaranteed_abstention_violation": violation_detail,
    }
    save_json(abstention_analysis_payload, output_root / "abstention_analysis.json")

    # --- Phase 6: constraint/governance analysis (derived from overall metrics) ---
    constraint_analysis = {
        "constraint_violation": overall["constraint_violation"],
        "guaranteed_abstention_compliance": by_subset.get("guaranteed_abstention_compliance"),
        "note": (
            "Constraint compliance and abstention-policy compliance are reported separately "
            "and never combined into a single governance score (docs/evaluation_protocol.md's "
            "own rule). This benchmark establishes internal policy/constraint compliance only -- "
            "not real-world regulatory compliance."
        ),
    }
    save_json(constraint_analysis, output_root / "constraint_analysis.json")

    # --- Phase 8: case studies ----------------------------------------------
    case_study_list = cs.select_case_studies(outcomes, records)
    save_json(cs.case_studies_to_jsonable(case_study_list), output_root / "case_study_candidates.json")

    # --- Audit report (human-readable) --------------------------------------
    audit_report_path = output_root / "audit_report.md"
    _write_audit_report(
        audit_report_path, run_summary, checksum_status, coverage, duplicates, val_summary,
        overall, by_category, by_subset, other_summary, violation_detail, case_study_list,
    )

    finished_at = datetime.now(timezone.utc)
    evaluation_manifest = {
        "evaluator_version": EVALUATOR_VERSION,
        "evaluation_timestamp": finished_at.isoformat(),
        "evaluation_duration_seconds": round((finished_at - started_at).total_seconds(), 4),
        "official_run_id": run_summary["run_id"],
        "official_run_dir": str(run_dir.relative_to(REPO_ROOT)),
        "pilot_scenario_count": run_summary["approved_scenario_count"],
        "dataset_checksums_verified": checksum_status,
        "dataset_checksums_source": str(DEFAULT_MANIFEST_PATH.relative_to(REPO_ROOT)),
        "dataset_manifest_sha256": _sha256(DEFAULT_MANIFEST_PATH),
        "protocol_file": "docs/pilot_protocol.md",
        "protocol_sha256": _sha256(REPO_ROOT / "docs" / "pilot_protocol.md"),
        "model_identifier": run_summary["model_identifier"],
        "model_digest": run_summary["model_digest"],
        "prompt_version": run_summary["prompt_version"],
        "prompt_file": "src/agents/prompts/baseline_v1.txt",
        "prompt_sha256": _sha256(REPO_ROOT / "src" / "agents" / "prompts" / "baseline_v1.txt"),
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "metric_definitions_file": "src/evaluation/metrics.py",
        "coverage": coverage.__dict__,
        "duplicate_scenario_ids": duplicates,
        "scenario_validation_summary": val_summary,
        "evaluation_files": {
            name: {"sha256": _sha256(output_root / name)}
            for name in [
                "validated_dataset.json", "scenario_validation.json", "metrics_overall.json",
                "metrics_by_category.json", "metrics_by_subset.json", "abstention_analysis.json",
                "constraint_analysis.json", "case_study_candidates.json", "audit_report.md",
            ]
        },
    }
    save_json(evaluation_manifest, output_root / "evaluation_manifest.json")

    return evaluation_manifest


def _write_audit_report(path, run_summary, checksum_status, coverage, duplicates, val_summary,
                         overall, by_category, by_subset, other_summary, violation_detail, case_study_list):
    lines = []
    lines.append("# Baseline Pilot -- Evaluation Audit Report (machine-generated)\n")
    lines.append(f"Official run: `{run_summary['run_id']}`\n")
    lines.append("## Integrity\n")
    for name, ok in checksum_status.items():
        lines.append(f"- {name}: {'OK' if ok else 'MISMATCH'}")
    lines.append("")
    lines.append("## Coverage\n")
    lines.append(f"- Approved: {coverage.approved_count}, present: {coverage.present_count}")
    lines.append(f"- Missing: {coverage.missing_scenario_ids}")
    lines.append(f"- Unauthorized: {coverage.unauthorized_scenario_ids}")
    lines.append(f"- Duplicate scenario_ids in raw_outputs/: {duplicates}")
    lines.append("")
    lines.append("## Schema validation\n")
    lines.append(f"- {val_summary}")
    lines.append("")
    lines.append("## Overall metrics\n")
    lines.append(f"```\n{overall}\n```")
    lines.append("")
    lines.append("## By category\n")
    lines.append(f"```\n{by_category}\n```")
    lines.append("")
    lines.append("## By subset\n")
    lines.append(f"```\n{by_subset}\n```")
    lines.append("")
    lines.append("## OTHER-reason investigation\n")
    lines.append(f"```\n{other_summary}\n```")
    lines.append("")
    lines.append("## Guaranteed-abstention violation\n")
    lines.append(f"```\n{violation_detail}\n```")
    lines.append("")
    lines.append("## Case studies\n")
    for c in case_study_list:
        lines.append(f"- {c.case_study_id} ({c.role}): scenario_id={c.scenario_id!r}")
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    manifest = run_evaluation()
    print(f"Evaluation complete. official_run_id={manifest['official_run_id']}")
    print(f"Outputs under: {OUTPUT_ROOT.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
