"""Example report: runs the statistics framework (src.evaluation.statistics)
against the existing, already-executed 35-scenario BASELINE historical pilot
and writes machine-readable JSON + CSV.

This is a REPRODUCTION of an already-published, already-labeled-exploratory
result (paper/draft/sections/09b_statistics.tex's post-hoc table), using
real historical data -- not a new experiment, not a new model call, and not
a cross-configuration comparison (only BASELINE has executed scenarios).
Every number below is explicitly labeled "exploratory, n=35, descriptive
only" in its own JSON record; nothing here should be read as a confirmatory
research finding. See docs/paper_revision/stage_i/statistical_analysis_plan.md
section 6.

Usage: python -m experiments.historical_pilot_statistical_report
Writes: docs/paper_revision/stage_i/historical_pilot_statistical_report.{json,csv}
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from src.evaluation import metrics, statistics as st
from src.evaluation.pilot_loader import load_frozen_benchmark, load_pilot_records, official_run_dir

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "docs" / "paper_revision" / "stage_i"

LABEL = "EXPLORATORY -- historical BASELINE pilot, n=35, descriptive only, not a confirmatory result"


def build_report() -> list[dict]:
    records = load_pilot_records(official_run_dir())
    benchmark = load_frozen_benchmark()
    outcomes = metrics.score_all(records, benchmark)
    n = len(outcomes)

    decisions = sum(not o.baseline_abstained for o in outcomes)
    abstentions = n - decisions
    eligible = [o for o in outcomes if o.reference_agreement in ("agree", "disagree")]
    agreeing = [o for o in eligible if o.reference_agreement == "agree"]
    mapped_decisions = [o for o in outcomes if not o.baseline_abstained and o.classifier_status == "mapped"]
    constraint_checked = [o for o in mapped_decisions if o.constraint_violation is not None]
    constraint_violations = [o for o in constraint_checked if o.constraint_violation]
    guaranteed = [o for o in outcomes if o.subset == "guaranteed_abstention"]
    guaranteed_compliant = [o for o in guaranteed if o.baseline_abstained]

    confusion = st.confusion_counts(
        predicted_positive=[o.baseline_abstained for o in outcomes],
        actual_positive=[o.ground_truth_abstains for o in outcomes],
    )
    prf = st.precision_recall_f1(confusion["tp"], confusion["fp"], confusion["fn"])

    rows = [
        ("decision_rate", decisions, n),
        ("abstention_rate", abstentions, n),
        ("reference_agreement_mapped_decisions", len(agreeing), len(eligible)),
        ("constraint_violation_among_mapped_decisions", len(constraint_violations), len(constraint_checked)),
        ("guaranteed_abstention_compliance", len(guaranteed_compliant), len(guaranteed)),
        ("abstention_precision", confusion["tp"], confusion["tp"] + confusion["fp"]),
        ("abstention_recall", confusion["tp"], confusion["tp"] + confusion["fn"]),
    ]

    report = [
        {"outcome": name, "k": k, "n": denom, "label": LABEL, **st.proportion_ci(k, denom)}
        for name, k, denom in rows
    ]
    report.append({"outcome": "abstention_f1", "k": None, "n": None, "label": LABEL, "value": prf["f1"]})
    return report


def write_report(report: list[dict], output_dir: Path = OUTPUT_DIR) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "historical_pilot_statistical_report.json"
    csv_path = output_dir / "historical_pilot_statistical_report.csv"
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    fieldnames = sorted({key for row in report for key in row})
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(report)
    return json_path, csv_path


if __name__ == "__main__":
    json_path, csv_path = write_report(build_report())
    print(f"Wrote {json_path}")
    print(f"Wrote {csv_path}")
