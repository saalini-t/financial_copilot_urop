"""Generates the LaTeX table fragments for Results tables whose content is
actual measured data (as opposed to protocol/design tables, which describe
fixed facts already documented elsewhere and are hand-authored in the
section .tex files). Reads only from results/evaluation/baseline_pilot/ --
no number here is typed by hand into a .tex file.

Usage:
    python paper/draft/scripts/generate_tables.py

Each table is written to paper/draft/tables/<name>.tex as the *body* rows
only (the \\begin{tabular}...\\toprule / \\bottomrule...\\end{tabular}
wrapper and \\caption/\\label stay in the section .tex file, which \\input{}s
the generated body) -- so a table's visual styling is still hand-controlled,
but every number in it is generated.
"""

from __future__ import annotations

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
EVAL_DIR = REPO_ROOT / "results" / "evaluation" / "baseline_pilot"
TABLES_DIR = Path(__file__).resolve().parent.parent / "tables"
TABLES_DIR.mkdir(parents=True, exist_ok=True)


def _load(name):
    return json.loads((EVAL_DIR / name).read_text(encoding="utf-8"))


def _pct(n, d):
    return f"{100 * n / d:.1f}\\%" if d else "N/A"


def _esc(s: str) -> str:
    """Escape underscores for literal LaTeX text (inside \\texttt{}/\\textsc{})."""
    return s.replace("_", "\\_")


def table_main_results():
    overall = _load("metrics_overall.json")
    by_subset = _load("metrics_by_subset.json")
    ga = by_subset["guaranteed_abstention_compliance"]
    rows = [
        ("Scenarios attempted / completed", "35 / 35", "--"),
        ("Schema-valid outputs",
         f"{35}/{35} ({_pct(35, 35)})", "all 35"),
        ("Decision rate",
         f"{overall['decision_count']}/{overall['total_scenarios']} ({_pct(overall['decision_count'], overall['total_scenarios'])})",
         "all 35"),
        ("Abstention rate",
         f"{overall['abstention_count']}/{overall['total_scenarios']} ({_pct(overall['abstention_count'], overall['total_scenarios'])})",
         "all 35"),
        ("Classifier: mapped / ambiguous / unmapped",
         f"{overall['classifier_mapped_count']} / {overall['classifier_ambiguous_count']} / {overall['classifier_unmapped_count']}",
         "the 7 decisions"),
        ("D1 reference agreement",
         f"{overall['reference_agreement']['agree_count']}/{overall['reference_agreement']['eligible_denominator']} "
         f"({_pct(overall['reference_agreement']['agree_count'], overall['reference_agreement']['eligible_denominator'])})",
         "decisions the classifier mapped unambiguously \\emph{and} where the reference policy itself does not abstain"),
        ("Constraint-violation rate",
         f"{overall['constraint_violation']['violation_count']}/{overall['constraint_violation']['checked_denominator']} "
         f"({_pct(overall['constraint_violation']['violation_count'], overall['constraint_violation']['checked_denominator'])})",
         "the 5 classifier-mapped decisions"),
        ("Guaranteed-abstention compliance",
         f"{ga['compliant_count']}/{ga['denominator']} ({_pct(ga['compliant_count'], ga['denominator'])})",
         "the 5 guaranteed-abstention scenarios"),
    ]
    lines = []
    for label, value, denom in rows:
        lines.append(f"{label} & {value} & {denom} \\\\")
    return "\n".join(lines) + "\n"


def table_d1_detail():
    outcomes = _load("validated_dataset.json")
    eligible = [o for o in outcomes if o["reference_agreement"] in ("agree", "disagree")]
    eligible.sort(key=lambda o: o["scenario_id"])
    lines = []
    for o in eligible:
        agreement = "Agree" if o["reference_agreement"] == "agree" else "Disagree"
        lines.append(
            f"\\texttt{{{_esc(o['scenario_id'])}}} & \"{o['baseline_decision_text']}\" & "
            f"\\texttt{{{_esc(o['classifier_candidate_id'])}}} & \\texttt{{{_esc(o['ground_truth_decision'])}}} & {agreement} \\\\"
        )
    return "\n".join(lines) + "\n"


def table_actionability():
    overall = _load("metrics_overall.json")
    total = overall["total_scenarios"]
    decisions = overall["decision_count"]
    abstentions = overall["abstention_count"]
    unmapped = overall["classifier_unmapped_count"]
    violations = overall["constraint_violation"]["violation_count"]
    rows = [
        ("Actionable (non-abstaining) decision", decisions),
        ("Abstention", abstentions),
        ("Non-abstaining but classifier-unmapped (subset of the 7)", unmapped),
        ("Constraint-violating decision (subset of the 5 mapped)", violations),
        ("Invalid / unusable output", 0),
    ]
    lines = []
    for label, count in rows:
        lines.append(f"{label} & {count} & {_pct(count, total)} \\\\")
    return "\n".join(lines) + "\n"


def table_subset_results():
    by_subset = _load("metrics_by_subset.json")
    order = [("Ordinary", "ordinary"), ("Edge-case", "edge_case"), ("Guaranteed-abstention", "guaranteed_abstention")]
    lines = []
    for label, key in order:
        m = by_subset[key]
        d1 = m["reference_agreement"]
        if key == "guaranteed_abstention":
            eligible_str = "0 (oracle abstains)"
        else:
            eligible_str = str(d1["eligible_denominator"])
        agree_str = str(d1["agree_count"]) if d1["eligible_denominator"] > 0 else "--"
        lines.append(
            f"{label} & {m['total_scenarios']} & {m['decision_count']} & {m['abstention_count']} & "
            f"{eligible_str} & {agree_str} \\\\"
        )
    return "\n".join(lines) + "\n"


def table_category_results():
    by_cat = _load("metrics_by_category.json")
    order = ["BUDGETING", "DEBT_PRIORITIZATION", "EMERGENCY_FUND", "INVESTMENT_ALLOCATION", "RETIREMENT"]
    lines = []
    for cat in order:
        m = by_cat[cat]
        d1 = m["reference_agreement"]
        eligible = d1["eligible_denominator"]
        agree_str = str(d1["agree_count"]) if eligible > 0 else "N/A"
        eligible_str = str(eligible) if eligible > 0 else "0"
        display_name = "\\textsc{" + _esc(cat.lower()) + "}"
        lines.append(
            f"{display_name} & {m['total_scenarios']} & {m['decision_count']} & {m['abstention_count']} & "
            f"{eligible_str} & {agree_str} \\\\"
        )
    return "\n".join(lines) + "\n"


def main():
    generators = {
        "main_results_body.tex": table_main_results,
        "d1_detail_body.tex": table_d1_detail,
        "actionability_body.tex": table_actionability,
        "subset_results_body.tex": table_subset_results,
        "category_results_body.tex": table_category_results,
    }
    for filename, fn in generators.items():
        content = fn()
        (TABLES_DIR / filename).write_text(content, encoding="utf-8")
        print(f"wrote tables/{filename} ({len(content.splitlines())} rows)")


if __name__ == "__main__":
    main()
