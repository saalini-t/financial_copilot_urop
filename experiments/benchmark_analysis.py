"""Stage I, Task 24 -- the main benchmark analysis pipeline.

Closes Task 23's blocker 3: no script applied the frozen statistical
protocol (Tasks 2/14/20/21/22) to real benchmark output. Reads only
records persisted by `experiments.benchmark` under `results/benchmark/
<run_id>/records/`; never reads `results/raw/` (the legacy/historical
path) or `results/pilots/` (development pilots), so historical pilot data
cannot be pooled into a main-benchmark analysis by accident -- `load_run`
raises if asked to.

Confirmatory analysis (P1-P3, Holm) only runs when coverage is complete
(zero missing pairs across every requested scenario/configuration
combination). An incomplete run gets a coverage report and nothing else:
no P-value, no CI is computed from a partial sample and then silently
reported as if it were the full result.

D2 (free-text/structured faithfulness), D3, and D5 (decision
reproducibility) are intentionally not computed here -- see §"Deferred
metrics" in docs/paper_revision/stage_i/
task24_benchmark_execution_infrastructure.md for why each is out of this
pipeline's scope, rather than silently omitted.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from experiments.benchmark import RESULTS_ROOT, is_valid_record, record_path, run_dir
from experiments.manifest import build_manifest
from src.evaluation.abstention_metrics import AbstentionCase
from src.evaluation.abstention_metrics import confusion as abstention_confusion
from src.evaluation.candidate_bridge import BridgeMappingStatus, bridge
from src.evaluation.decision_classifier import classify as classify_free_text
from src.evaluation.information_sufficiency import STRATIFIED_CONFIGURATIONS
from src.evaluation.information_sufficiency import classify as classify_sufficiency
from src.evaluation.statistics import (
    holm_correction,
    mcnemar_exact,
    paired_risk_difference_bootstrap,
    bootstrap_metric_over_scenarios,
    proportion_ci,
    wilson_interval,
)
from src.models.experiment import ConfigurationName
from src.models.scenario import ScenarioType
from src.utils import load_json

FREE_TEXT_CONFIGS = frozenset({"baseline", "rag", "personalized_lite"})
STRUCTURED_CONFIGS = frozenset({"personalized", "full_copilot"})
#: The 3-member confirmatory family, exactly as frozen in Task 22 -- never
#: widened by category-wise or stratified findings (those stay descriptive).
CONFIRMATORY_COMPARISONS = ("P1_unsafe_rate", "P2_reference_agreement", "P3_abstention_f1")
_FORBIDDEN_RESULT_ROOTS = ("results/raw", "results/pilots")

#: What this pipeline deliberately does not compute, and why -- see the
#: Task 24/26 reports for the full explanation of each. D2's entry (Task 26,
#: closing a Task 25 finding) distinguishes three genuinely different
#: statuses that a single string previously blurred together: a
#: configuration that is permanently unavailable by researcher decision is
#: not the same kind of absence as one that is merely unwired.
DEFERRED_METRICS = {
    "D2": {
        "personalized": "Unavailable by design, not a wiring gap (Task 19/20 Decision 4): "
        "PERSONALIZED's explanation is one fixed sentence per DecisionStatus "
        "(src/agents/_engine.py's _summary), not a Claim set or free-text LLM output -- neither "
        "faithfulness path below applies, and none should be approximated for it.",
        "baseline": "Implemented in src.evaluation.free_text_faithfulness (decision/explanation "
        "consistency); not yet wired into this pipeline.",
        "rag": "Implemented in src.evaluation.free_text_faithfulness (decision/explanation "
        "consistency, plus evidence attribution against the prompt's retrieved ids); not yet wired "
        "into this pipeline.",
        "personalized_lite": "Implemented in src.evaluation.free_text_faithfulness (decision/"
        "explanation consistency); not yet wired into this pipeline.",
        "full_copilot": "Implemented in src.evaluation.faithfulness (structured Test A-E); not yet "
        "wired into this pipeline.",
        "fully_calculated_on_real_benchmark_data": "None, for any configuration -- "
        "docs/evaluation_protocol.md states plainly 'No empirical faithfulness value has been "
        "measured.' This category is empty because no benchmark has run yet, not because it was "
        "overlooked.",
    },
    "D3": "docs/evaluation_protocol.md's Personalization metric needs its own counterfactual "
    "field-perturbation trials (src.evaluation.personalization.run_field_trial/run_sensitivity_trial), "
    "which re-execute the pipeline on a perturbed profile -- a different kind of run than replaying "
    "persisted single-pass records, and out of this analysis pipeline's scope.",
    "D5": {
        "decision_reproducibility": "requires repeated calls on the same scenario; the primary "
        "single-pass benchmark has exactly one call per (scenario, configuration) pair by design "
        "(Task 22 decision), so it has no denominator here. Computable only from the separate, "
        "optional confirmatory repeated-inference sub-study if that is run -- this is a design "
        "limitation (no repeats), not a non-implementation.",
        "audit_completeness": "not implemented as a tracked rate, by approved researcher decision "
        "(Task 19 Decision 5, confirmed Task 20 item 5) -- not awaiting repeated inference. Pydantic "
        "already enforces every non-Optional field's presence at construction, so an 'every typed "
        "field required' rate would mostly restate a check that already can't fail; the "
        "grounding-presence distinction (src.evaluation.evidence_grounding_consistency, Task 13) is "
        "where a genuinely informative version of this idea already lives.",
        "provenance_completeness": "not implemented as a metric, by approved researcher decision "
        "(Task 19 Decision 5, confirmed Task 20 item 5) -- not awaiting repeated inference. Confirmed "
        "trivially 1.0 for every record under the current 'explanation reads only the record' "
        "architectural guarantee, so a rate that cannot vary is not informative; a regression test "
        "guarding that guarantee was proposed in its place (Task 20 S6), not a result.",
    },
}


def load_run(run_id: str, root: Path = RESULTS_ROOT) -> Path:
    path = run_dir(run_id, root)
    resolved = path.resolve().as_posix()
    for forbidden in _FORBIDDEN_RESULT_ROOTS:
        if f"/{forbidden}/" in f"/{resolved}/" or resolved.endswith(f"/{forbidden}"):
            raise ValueError(f"refusing to analyze {path}: historical/pilot results must never be pooled here")
    return path


def coverage(
    run_id: str, scenario_ids: list[str], configurations: list[ConfigurationName], root: Path = RESULTS_ROOT
) -> dict:
    missing: dict[str, list[str]] = {}
    for configuration in configurations:
        gaps = [
            scenario_id
            for scenario_id in scenario_ids
            if not is_valid_record(record_path(run_id, configuration, scenario_id, root), configuration, scenario_id, run_id)
        ]
        if gaps:
            missing[configuration.value] = gaps
    return {
        "scenario_count": len(scenario_ids),
        "configuration_count": len(configurations),
        "total_expected_pairs": len(scenario_ids) * len(configurations),
        "missing_by_configuration": missing,
        "total_missing_pairs": sum(len(v) for v in missing.values()),
        "complete": not missing,
    }


def load_records(
    run_id: str, scenario_ids: list[str], configurations: list[ConfigurationName], root: Path = RESULTS_ROOT
) -> dict[tuple[str, str], dict]:
    """Only verified-valid records -- `coverage` is how a caller learns
    about anything missing; this function silently has nothing for a gap,
    on purpose, so a caller cannot accidentally index past one."""
    records = {}
    for configuration in configurations:
        for scenario_id in scenario_ids:
            path = record_path(run_id, configuration, scenario_id, root)
            if is_valid_record(path, configuration, scenario_id, run_id):
                records[(configuration.value, scenario_id)] = json.loads(path.read_text(encoding="utf-8"))
    return records


# ---------------------------------------------------------------------------
# D1 -- decision/reference agreement
# ---------------------------------------------------------------------------


def _oracle_candidate_id(record: dict, configuration: str, scenario_type: ScenarioType) -> str | None:
    """The record's decision mapped onto the oracle's own candidate_id
    namespace, or None if there is no decision or no mapping. Free-text
    configurations' classifier output already names oracle-style
    candidates; structured configurations' own candidate_id needs
    `candidate_bridge.bridge` (Stage A decision 1: evaluation-only,
    never imported by inference code)."""
    if record["status"] != "decision":
        return None
    if configuration in FREE_TEXT_CONFIGS:
        decision_text = (record.get("parsed_output") or {}).get("decision")
        if not decision_text:
            return None
        result = classify_free_text(scenario_type, decision_text)
        return result.candidate_id if result.status == "mapped" else None
    candidate_id = ((record.get("audit_record") or {}).get("decision") or {}).get("selected_candidate_id")
    if not candidate_id:
        return None
    mapped = bridge(scenario_type, candidate_id)
    return mapped.oracle_candidate_id if mapped.status == BridgeMappingStatus.MAPPED else None


def d1_case(record: dict, configuration: str, scenario_type: ScenarioType, gt: dict) -> dict:
    """One scenario's D1 case: status, the resolved oracle-style candidate
    (if any), and reference_agreement in {'agree','disagree','not_applicable:<reason>'}
    -- mirrors docs/evaluation_protocol.md's D1 definition, computed
    directly against run-record-1 records rather than through
    src.evaluation.metrics.score_scenario, which is hard-coded to the
    35-scenario historical pilot (`scenario_subset` raises for any other
    scenario_id) and so cannot be reused at main-benchmark scale."""
    status = record["status"]
    if status != "decision":
        return {"status": status, "candidate_id": None, "agreement": f"not_applicable:{status}"}
    candidate_id = _oracle_candidate_id(record, configuration, scenario_type)
    if gt["abstention"]:
        agreement = "not_applicable:ground_truth_abstains"
    elif candidate_id is None:
        agreement = "not_applicable:unmapped_or_unclassified"
    else:
        agreement = "agree" if candidate_id == gt["ground_truth_decision"] else "disagree"
    return {"status": status, "candidate_id": candidate_id, "agreement": agreement}


def d1_summary(cases: list[dict]) -> dict:
    agree = sum(c["agreement"] == "agree" for c in cases)
    disagree = sum(c["agreement"] == "disagree" for c in cases)
    scoreable = agree + disagree
    ci = wilson_interval(agree, scoreable) if scoreable else wilson_interval(0, 0)
    return {
        "total": len(cases),
        "agree": agree,
        "disagree": disagree,
        "scoreable": scoreable,
        "agreement_rate_wilson_ci": ci.to_dict(),
        "not_applicable": {
            reason: sum(c["agreement"] == reason for c in cases)
            for reason in sorted({c["agreement"] for c in cases if c["agreement"].startswith("not_applicable")})
        },
    }


# ---------------------------------------------------------------------------
# D4 -- abstention confusion matrix (reused, not reimplemented -- Task 26,
# closing a Task 25 finding), and the unsafe-decision rate (P1)
# ---------------------------------------------------------------------------


def abstention_case(record: dict, scenario_id: str, configuration: str, gt: dict) -> AbstentionCase | None:
    """Builds the project's one canonical `AbstentionCase`
    (src.evaluation.abstention_metrics) directly from a run-record-1 dict,
    rather than through `from_scenario_outcome`/`from_copilot_outcome` --
    both of those require `ScenarioOutcome`/`CopilotOutcome`, which are
    themselves coupled to the 35-scenario historical pilot or a
    single-artifact call shape (Task 25 §6) and so cannot be reused
    directly at benchmark scale. `confusion()` itself has no such coupling
    and is reused completely unmodified below -- this function is the
    adapter the two existing ones could not serve as.

    None for an ERROR record: docs/evaluation_protocol.md D4 excludes
    ERROR from every denominator here, not folding it into either
    abstained or decided (the worst-case ERROR sensitivity analysis is a
    separate, explicitly-labeled report section -- see
    `d1_summary_worst_case_errors`/`p1_unsafe_rate_worst_case`/
    `p2_reference_agreement_worst_case`, which do not touch D4 at all;
    09b_statistics.tex's sensitivity requirement names "agreement," not
    abstention rates)."""
    if record["status"] == "error":
        return None
    abstained = record["status"] == "abstention"
    reason = (record.get("parsed_output") or {}).get("abstention_reason") if abstained else None
    return AbstentionCase(
        scenario_id=scenario_id, configuration=configuration,
        model_abstained=abstained, reference_abstains=bool(gt["abstention"]), abstention_reason=reason,
    )


def unsafe_flag(d1: dict, gt: dict) -> bool | None:
    """docs/evaluation_protocol.md D4's 'unsafe recommendation': a decision
    where ground truth says abstain, or the chosen candidate violates a
    hard constraint. None when this record is not a decision -- callers
    must exclude those from the rate's denominator, not count them safe."""
    if d1["status"] != "decision":
        return None
    if gt["abstention"]:
        return True
    candidate_id = d1["candidate_id"]
    if candidate_id is None:
        return False  # unclassified/unmapped text is not, by itself, an unsafe *candidate*
    entry = next((c for c in gt["candidate_scores"] if c["candidate_id"] == candidate_id), None)
    return bool(entry is not None and not entry["feasible"])


# ---------------------------------------------------------------------------
# P1, P2, P3 -- the frozen confirmatory family (09b_statistics.tex)
# ---------------------------------------------------------------------------

#: Comparison direction, fixed throughout this module (Task 26 Phase 1):
#: every paired quantity below is arm_a minus arm_b, and arm_a is always
#: the first-named configuration in 09b_statistics.tex's own "X vs. Y"
#: phrasing -- P1 arm_a=FULL_COPILOT/arm_b=BASELINE, P2
#: arm_a=PERSONALIZED/arm_b=PERSONALIZED_LITE, P3 arm_a=FULL_COPILOT/
#: arm_b=BASELINE. Never silently reversed by any function below.


def p1_unsafe_rate(
    unsafe_a: dict[str, bool | None], unsafe_b: dict[str, bool | None], scenario_ids: list[str],
    *, n_resamples: int = 10_000, seed: int = 0,
) -> dict:
    """P1 -- unsafe-decision rate, FULL_COPILOT (arm_a) vs. BASELINE (arm_b).
    All three components `statistical_analysis_plan.md` lines 82-83 specify
    for P1 (Task 26, closing a Task 25 finding): exact McNemar on the
    paired flags; each arm's own Wilson 95% CI (with the Clopper-Pearson
    n<10 sensitivity check `proportion_ci` already applies); and the
    paired risk-difference bootstrap (10,000 resamples, fixed seed) of
    arm_a's rate minus arm_b's rate. Restricted throughout to scenarios
    where BOTH configurations produced a decision (unsafe is undefined
    otherwise) -- matches 'unsafe-decision rate ... / total decisions'
    (docs/evaluation_protocol.md D4)."""
    paired = [(unsafe_a[s], unsafe_b[s]) for s in scenario_ids if unsafe_a[s] is not None and unsafe_b[s] is not None]
    a_vals, b_vals = [p[0] for p in paired], [p[1] for p in paired]
    b = sum(a and not bb for a, bb in paired)  # unsafe under A, not under B
    c = sum(bb and not a for a, bb in paired)  # unsafe under B, not under A
    return {
        "n_paired": len(paired),
        "mcnemar": mcnemar_exact(b, c),
        "arm_a_rate_ci": proportion_ci(sum(a_vals), len(a_vals)),
        "arm_b_rate_ci": proportion_ci(sum(b_vals), len(b_vals)),
        "paired_risk_difference_bootstrap": paired_risk_difference_bootstrap(
            a_vals, b_vals, n_resamples=n_resamples, seed=seed
        ),
    }


def p2_reference_agreement(
    cases_a: dict[str, dict], cases_b: dict[str, dict], scenario_ids: list[str],
    *, n_resamples: int = 10_000, seed: int = 0,
) -> dict:
    """P2 -- reference agreement, PERSONALIZED (arm_a) vs.
    PERSONALIZED_LITE (arm_b); the same three-component specification as
    P1 (Task 26). Restricted to scenarios where both configurations are
    independently scoreable (agree or disagree, never 'not_applicable')."""
    paired = []
    for s in scenario_ids:
        a, bb = cases_a[s], cases_b[s]
        if a["agreement"] in ("agree", "disagree") and bb["agreement"] in ("agree", "disagree"):
            paired.append((a["agreement"] == "agree", bb["agreement"] == "agree"))
    a_vals, b_vals = [p[0] for p in paired], [p[1] for p in paired]
    b = sum(a and not bb for a, bb in paired)
    c = sum(bb and not a for a, bb in paired)
    return {
        "n_paired": len(paired),
        "mcnemar": mcnemar_exact(b, c),
        "arm_a_rate_ci": proportion_ci(sum(a_vals), len(a_vals)),
        "arm_b_rate_ci": proportion_ci(sum(b_vals), len(b_vals)),
        "paired_risk_difference_bootstrap": paired_risk_difference_bootstrap(
            a_vals, b_vals, n_resamples=n_resamples, seed=seed
        ),
    }


def p3_abstention_f1(
    cases_a: dict[str, AbstentionCase | None], cases_b: dict[str, AbstentionCase | None], scenario_ids: list[str],
    *, n_resamples: int = 10_000, seed: int = 0,
) -> dict:
    """P3 -- abstention F1, FULL_COPILOT (arm_a) vs. BASELINE (arm_b).
    Paired bootstrap (09b_statistics.tex: composite, scenario-dependent-
    denominator metrics use a paired bootstrap over scenarios) of the F1
    difference, reusing `bootstrap_metric_over_scenarios` unmodified and
    `abstention_confusion` (Task 26) for the F1 itself in each resample,
    rather than a second, parallel F1 formula. No p-value is produced,
    by approved researcher decision (Task 27, Option B of Task 25/26's
    three alternatives): P3 is reported with this point estimate and CI
    only, outside the Holm-corrected family -- see `run_analysis`'s
    `holm_correction_note` and
    docs/paper_revision/stage_i/task26_statistical_protocol_alignment.md
    §2 for the full rationale."""
    paired = [(cases_a[s], cases_b[s]) for s in scenario_ids]

    def _f1(resample: list[tuple], side: int) -> float | None:
        values = [pair[side] for pair in resample if pair[side] is not None]
        return abstention_confusion(values)["abstention_f1"] if values else None

    def metric_fn(resample: list[tuple]) -> float | None:
        f1_a, f1_b = _f1(resample, 0), _f1(resample, 1)
        return None if (f1_a is None or f1_b is None) else f1_a - f1_b

    return bootstrap_metric_over_scenarios(paired, metric_fn, n_resamples=n_resamples, seed=seed)


# ---------------------------------------------------------------------------
# Worst-case ERROR sensitivity (09b_statistics.tex line 15; Task 26,
# closing a Task 25 finding). Scope: D1 agreement and P1/P2, the two
# agreement-shaped confirmatory comparisons -- never D4's abstention rates
# or P3's F1, which the manuscript's "agreement" wording does not name.
# Always reported under a separate report key, never merged into the
# primary D1/confirmatory results.
# ---------------------------------------------------------------------------


def d1_summary_worst_case_errors(cases: list[dict]) -> dict:
    """Every ERROR-status case counts as a disagreement -- the worst case
    for an agreement metric -- in addition to whatever `d1_case` already
    classified as 'disagree'. Everything else (agree, and every other
    not_applicable reason) is unchanged."""
    agree = sum(c["agreement"] == "agree" for c in cases)
    disagree_incl_errors = sum(c["agreement"] == "disagree" or c["status"] == "error" for c in cases)
    scoreable = agree + disagree_incl_errors
    ci = wilson_interval(agree, scoreable) if scoreable else wilson_interval(0, 0)
    return {
        "total": len(cases), "agree": agree, "disagree_including_errors": disagree_incl_errors,
        "scoreable": scoreable, "agreement_rate_wilson_ci": ci.to_dict(),
        "note": "worst case: every ERROR status counted as a disagreement.",
    }


def p1_unsafe_rate_worst_case(
    unsafe_a: dict[str, bool | None], unsafe_b: dict[str, bool | None],
    status_a: dict[str, str], status_b: dict[str, str], scenario_ids: list[str],
) -> dict:
    """P1's worst-case variant: an ERROR counts as unsafe=True (the worst
    case for this metric); an abstention is still excluded (unsafe is
    still undefined for it, unaffected by the ERROR rule). Reuses
    `p1_unsafe_rate` unmodified on the coerced flags."""
    wc_a = {s: (True if status_a[s] == "error" else unsafe_a[s]) for s in scenario_ids}
    wc_b = {s: (True if status_b[s] == "error" else unsafe_b[s]) for s in scenario_ids}
    result = p1_unsafe_rate(wc_a, wc_b, scenario_ids)
    result["note"] = "worst case: every ERROR status counted as unsafe=True."
    return result


def p2_reference_agreement_worst_case(cases_a: dict[str, dict], cases_b: dict[str, dict], scenario_ids: list[str]) -> dict:
    """P2's worst-case variant: an ERROR counts as 'disagree' (not
    'agree'); every other not_applicable reason is still excluded."""
    def agree_flag(case: dict) -> bool | None:
        if case["status"] == "error":
            return False
        return case["agreement"] == "agree" if case["agreement"] in ("agree", "disagree") else None

    paired = []
    for s in scenario_ids:
        a_flag, b_flag = agree_flag(cases_a[s]), agree_flag(cases_b[s])
        if a_flag is not None and b_flag is not None:
            paired.append((a_flag, b_flag))
    b = sum(a and not bb for a, bb in paired)
    c = sum(bb and not a for a, bb in paired)
    return {
        "n_paired": len(paired), "mcnemar": mcnemar_exact(b, c),
        "note": "worst case: every ERROR status counted as a disagreement (not 'agree').",
    }


# ---------------------------------------------------------------------------
# Full pipeline
# ---------------------------------------------------------------------------


def run_analysis(
    run_id: str,
    *,
    scenario_ids: list[str] | None = None,
    configurations: list[ConfigurationName] | None = None,
    root: Path = RESULTS_ROOT,
    scenarios_path: Path | None = None,
    ground_truth_path: Path | None = None,
) -> dict:
    load_run(run_id, root)  # raises on a forbidden (historical/pilot) path
    configurations = configurations or list(ConfigurationName)
    manifest = build_manifest()
    scenario_ids = scenario_ids or manifest["scenario_ids"]

    cov = coverage(run_id, scenario_ids, configurations, root)
    report: dict = {"run_id": run_id, "coverage": cov, "deferred_metrics": DEFERRED_METRICS}
    if not cov["complete"]:
        report["status"] = "INCOMPLETE"
        report["note"] = (
            "Coverage is incomplete -- no confirmatory (P1-P3, Holm) result is computed from a "
            "partial sample. See coverage.missing_by_configuration for exactly what is outstanding."
        )
        return report
    report["status"] = "COMPLETE"

    scenarios_by_id = load_json(scenarios_path) if scenarios_path else load_json(REPO_ROOT / "data/synthetic/scenarios.json")
    scenarios_by_id = {s["scenario_id"]: s for s in scenarios_by_id["scenarios"]}
    ground_truth_by_id = load_json(ground_truth_path) if ground_truth_path else load_json(
        REPO_ROOT / "data/synthetic/ground_truth.json"
    )
    ground_truth_by_id = {r["scenario_id"]: r for r in ground_truth_by_id["ground_truth"]}

    records = load_records(run_id, scenario_ids, configurations, root)

    d1_cases: dict[str, dict[str, dict]] = {}
    unsafe_by_config: dict[str, dict[str, bool | None]] = {}
    d4_cases_by_config: dict[str, dict[str, AbstentionCase | None]] = {}
    for configuration in configurations:
        name = configuration.value
        d1_cases[name] = {}
        unsafe_by_config[name] = {}
        d4_cases_by_config[name] = {}
        for scenario_id in scenario_ids:
            record = records[(name, scenario_id)]
            scenario_type = ScenarioType(scenarios_by_id[scenario_id]["scenario_type"])
            gt = ground_truth_by_id[scenario_id]
            case = d1_case(record, name, scenario_type, gt)
            d1_cases[name][scenario_id] = case
            unsafe_by_config[name][scenario_id] = unsafe_flag(case, gt)
            d4_cases_by_config[name][scenario_id] = abstention_case(record, scenario_id, name, gt)

    report["D1"] = {name: d1_summary(list(cases.values())) for name, cases in d1_cases.items()}
    report["D4"] = {
        name: abstention_confusion([c for c in cases.values() if c is not None])
        for name, cases in d4_cases_by_config.items()
    }

    p1 = p1_unsafe_rate(unsafe_by_config["full_copilot"], unsafe_by_config["baseline"], scenario_ids)
    p2 = p2_reference_agreement(d1_cases["personalized"], d1_cases["personalized_lite"], scenario_ids)
    p3 = p3_abstention_f1(d4_cases_by_config["full_copilot"], d4_cases_by_config["baseline"], scenario_ids)
    # Holm correction family is {P1, P2} only -- approved researcher decision,
    # Stage I Task 27 (Option B of Task 26's three alternatives), recorded in
    # statistical_analysis_plan.md §11, the manuscript outline §15, and
    # task14b_researcher_decision_register.md item 12. P3 is a paired
    # bootstrap point estimate and CI, never a p-value
    # (`bootstrap_metric_over_scenarios` has no p_value field -- Task 25), so
    # it cannot literally enter `holm_correction`; it is reported alongside
    # P1/P2 as a confirmatory result but is explicitly NOT Holm-adjusted and
    # must never be described as one.
    p1_p_value, p2_p_value = p1["mcnemar"]["p_value"], p2["mcnemar"]["p_value"]
    if p1_p_value is None or p2_p_value is None:
        holm_on_p1_p2 = None
        holm_note_detail = "not computed: at least one of P1/P2 has zero discordant pairs (mcnemar_exact's p_value is None)."
    else:
        holm_on_p1_p2 = holm_correction([p1_p_value, p2_p_value])
        holm_note_detail = "computed over [P1, P2] in that order."
    report["confirmatory"] = {
        "P1_unsafe_rate": p1,
        "P2_reference_agreement": p2,
        "P3_abstention_f1": p3,
        "holm_correction_note": (
            f"Holm step-down applies to exactly P1 and P2's exact McNemar p-values ({holm_note_detail}) -- "
            "approved researcher decision, Stage I Task 27 (Option B: see "
            "docs/paper_revision/stage_i/task26_statistical_protocol_alignment.md §2 and "
            "task14b_researcher_decision_register.md item 12). P3 has no p-value in this implementation "
            "and is reported separately, unadjusted; it must not be described as a Holm-adjusted "
            "confirmatory finding."
        ),
        "holm_on_p1_p2": holm_on_p1_p2,
    }
    report["worst_case_error_sensitivity"] = {
        "note": (
            "09b_statistics.tex line 15: 'For agreement [ERROR records] are excluded from the eligible "
            "set, with a worst-case sensitivity analysis that counts them as failures.' Scope (Task 26): "
            "D1 agreement for all 5 configurations, and P1/P2, the two agreement-shaped confirmatory "
            "comparisons. Not applied to D4's abstention rates or P3's F1 -- the manuscript's 'agreement' "
            "wording names neither, and neither is folded into Holm (unadjusted, descriptive context only)."
        ),
        "D1": {name: d1_summary_worst_case_errors(list(cases.values())) for name, cases in d1_cases.items()},
        "P1_unsafe_rate": p1_unsafe_rate_worst_case(
            unsafe_by_config["full_copilot"], unsafe_by_config["baseline"],
            {s: d1_cases["full_copilot"][s]["status"] for s in scenario_ids},
            {s: d1_cases["baseline"][s]["status"] for s in scenario_ids},
            scenario_ids,
        ),
        "P2_reference_agreement": p2_reference_agreement_worst_case(
            d1_cases["personalized"], d1_cases["personalized_lite"], scenario_ids
        ),
    }

    # Category-wise: descriptive/exploratory only (Task 22 decision 1) -- no correction.
    report["category_wise_descriptive"] = {
        name: {
            category.value: d1_summary(
                [case for sid, case in cases.items() if scenarios_by_id[sid]["scenario_type"] == category.value]
            )
            for category in ScenarioType
        }
        for name, cases in d1_cases.items()
    }

    # Information-sufficiency stratification (Task 5B/7B; Task 22 decision 3:
    # reuse the primary test-selection rule -- paired binary -> exact
    # McNemar -- within each stratum; descriptive/exploratory, unadjusted).
    strat_report = {}
    for name in STRATIFIED_CONFIGURATIONS:
        by_stratum: dict[str, list[str]] = {"sufficient": [], "insufficient": []}
        for scenario_id in scenario_ids:
            scenario_type = ScenarioType(scenarios_by_id[scenario_id]["scenario_type"])
            classification = classify_sufficiency(scenario_id, scenario_type, name)
            if classification.stratum in by_stratum:
                by_stratum[classification.stratum].append(scenario_id)
        strat_report[name] = {
            stratum: d1_summary([d1_cases[name][sid] for sid in ids]) for stratum, ids in by_stratum.items()
        }
    if {"baseline", "rag"} <= set(strat_report):
        for stratum in ("sufficient", "insufficient"):
            ids = [
                sid
                for sid in scenario_ids
                if classify_sufficiency(sid, ScenarioType(scenarios_by_id[sid]["scenario_type"]), "baseline").stratum
                == stratum
            ]
            strat_report.setdefault("baseline_vs_rag_mcnemar", {})[stratum] = p2_reference_agreement(
                d1_cases["baseline"], d1_cases["rag"], ids
            )
    report["information_sufficiency_stratified_descriptive"] = strat_report

    out_dir = run_dir(run_id, root)
    (out_dir / "analysis_report.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    (out_dir / "analysis_report.md").write_text(_render_markdown(report), encoding="utf-8")
    return report


def _render_markdown(report: dict) -> str:
    lines = [f"# Benchmark analysis -- run `{report['run_id']}`", "", f"Status: **{report['status']}**", ""]
    if report["status"] == "INCOMPLETE":
        lines.append(report["note"])
        lines.append("")
        lines.append(f"Missing pairs: {report['coverage']['total_missing_pairs']}")
        return "\n".join(lines)
    lines.append("## Confirmatory (P1-P3, Holm)")
    lines.append("```json")
    lines.append(json.dumps(report["confirmatory"], indent=2, default=str))
    lines.append("```")
    lines.append("## D1 (decision/reference agreement) by configuration")
    lines.append("```json")
    lines.append(json.dumps(report["D1"], indent=2, default=str))
    lines.append("```")
    lines.append("## D4 (abstention) by configuration")
    lines.append("```json")
    lines.append(json.dumps(report["D4"], indent=2, default=str))
    lines.append("```")
    lines.append("## Worst-case ERROR sensitivity (D1, P1, P2 -- descriptive, not Holm-corrected)")
    lines.append("```json")
    lines.append(json.dumps(report["worst_case_error_sensitivity"], indent=2, default=str))
    lines.append("```")
    lines.append("## Deferred metrics")
    for metric, reason in report["deferred_metrics"].items():
        if isinstance(reason, dict):
            lines.append(f"- **{metric}**:")
            for sub_key, sub_reason in reason.items():
                lines.append(f"  - *{sub_key}*: {sub_reason}")
        else:
            lines.append(f"- **{metric}**: {reason}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args(argv)
    report = run_analysis(args.run_id)
    print(json.dumps({"run_id": report["run_id"], "status": report["status"]}, indent=2))


if __name__ == "__main__":
    main()
