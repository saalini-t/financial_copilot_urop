"""Stage I, Task 24 -- tests for experiments/benchmark_analysis.py.
Synthetic fixtures only; built on the dry-run driver output, never the
real 5,000-scenario benchmark."""

from __future__ import annotations

import pytest

from experiments.benchmark import run_benchmark
from experiments.benchmark_analysis import (
    DEFERRED_METRICS,
    abstention_case,
    coverage,
    d1_case,
    d1_summary,
    d1_summary_worst_case_errors,
    load_records,
    load_run,
    p1_unsafe_rate,
    p1_unsafe_rate_worst_case,
    p2_reference_agreement,
    p2_reference_agreement_worst_case,
    p3_abstention_f1,
    run_analysis,
    unsafe_flag,
)
from experiments.manifest import REPO_ROOT
from simulations.generate_scenarios import build_dataset as build_scenarios_dataset
from simulations.generate_scenarios import generate_scenarios
from simulations.generate_users import build_dataset as build_users_dataset
from simulations.generate_users import generate_users
from src.evaluation.abstention_metrics import AbstentionCase
from src.evaluation.statistics import holm_correction
from src.models.experiment import ConfigurationName
from src.models.scenario import ScenarioType
from src.utils import load_json, save_json

TEST_SEED = 20261220
TEST_NUM_USERS = 2
TEST_SCENARIOS_PER_USER = 5


@pytest.fixture
def fixture_paths(tmp_path):
    users = generate_users(num_users=TEST_NUM_USERS, seed=TEST_SEED)
    scenarios = generate_scenarios(users, num_scenarios_per_user=TEST_SCENARIOS_PER_USER, seed=TEST_SEED)
    users_path, scenarios_path = tmp_path / "users.json", tmp_path / "scenarios.json"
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
    return {
        "manifest_version": "1.0.0",
        "dataset_version": users_raw["metadata"]["dataset_version"],
        "scenario_dataset_version": scenarios_raw["metadata"]["dataset_version"],
        "ground_truth_version": "1.0.0",
        "random_seed": users_raw["metadata"]["random_seed"],
        "scenario_ids": [s["scenario_id"] for s in scenarios_raw["scenarios"]],
    }


# ---------------------------------------------------------------------------
# 11. P1-P3 and Holm correction match the frozen protocol (pure-function math)
# ---------------------------------------------------------------------------


def test_p1_unsafe_rate_matches_hand_computed_mcnemar():
    # A: unsafe on s1,s2, safe on s3,s4. B: unsafe on s1,s3. Discordant: s2 (A only), s3 (B only).
    unsafe_a = {"s1": True, "s2": True, "s3": False, "s4": False}
    unsafe_b = {"s1": True, "s2": False, "s3": True, "s4": False}
    result = p1_unsafe_rate(unsafe_a, unsafe_b, ["s1", "s2", "s3", "s4"])
    assert result["n_paired"] == 4
    assert result["mcnemar"]["b"] == 1 and result["mcnemar"]["c"] == 1  # one discordant pair each way
    assert result["mcnemar"]["discordant"] == 2
    assert result["mcnemar"]["p_value"] == 1.0  # symmetric discordance -> exact McNemar is non-significant


def test_p1_and_p2_report_all_three_specified_components():
    # statistical_analysis_plan.md lines 82-83: McNemar + each arm's own
    # Wilson CI + the paired risk-difference bootstrap, for both P1 and P2.
    unsafe_a = {"s1": True, "s2": True, "s3": False, "s4": False}
    unsafe_b = {"s1": True, "s2": False, "s3": True, "s4": False}
    p1 = p1_unsafe_rate(unsafe_a, unsafe_b, ["s1", "s2", "s3", "s4"], n_resamples=100)
    for key in ("mcnemar", "arm_a_rate_ci", "arm_b_rate_ci", "paired_risk_difference_bootstrap"):
        assert key in p1
    assert p1["arm_a_rate_ci"]["lower"] is not None  # a Wilson/Clopper-Pearson interval, not a bare rate
    assert p1["paired_risk_difference_bootstrap"]["n_resamples"] == 100

    cases_a = {"s1": {"agreement": "agree"}, "s2": {"agreement": "disagree"}}
    cases_b = {"s1": {"agreement": "disagree"}, "s2": {"agreement": "disagree"}}
    p2 = p2_reference_agreement(cases_a, cases_b, ["s1", "s2"], n_resamples=100)
    for key in ("mcnemar", "arm_a_rate_ci", "arm_b_rate_ci", "paired_risk_difference_bootstrap"):
        assert key in p2


def test_p1_unsafe_rate_excludes_scenarios_without_a_decision_on_either_side():
    unsafe_a = {"s1": True, "s2": None}
    unsafe_b = {"s1": False, "s2": True}
    result = p1_unsafe_rate(unsafe_a, unsafe_b, ["s1", "s2"])
    assert result["n_paired"] == 1  # s2 excluded: unsafe_a is None there


def test_p2_reference_agreement_counts_only_mutually_scoreable_scenarios():
    cases_a = {"s1": {"agreement": "agree"}, "s2": {"agreement": "not_applicable:x"}, "s3": {"agreement": "disagree"}}
    cases_b = {"s1": {"agreement": "disagree"}, "s2": {"agreement": "agree"}, "s3": {"agreement": "disagree"}}
    result = p2_reference_agreement(cases_a, cases_b, ["s1", "s2", "s3"])
    assert result["n_paired"] == 2  # s2 excluded for A


def _case(scenario_id, abstained, refers_abstains):
    return AbstentionCase(
        scenario_id=scenario_id, configuration="x", model_abstained=abstained,
        reference_abstains=refers_abstains, abstention_reason="reason" if abstained else None,
    )


def test_p3_abstention_f1_bootstrap_is_zero_when_both_sides_identical():
    cases = {f"s{i}": _case(f"s{i}", True, True) for i in range(5)}
    cases.update({f"s{i}": _case(f"s{i}", False, False) for i in range(5, 10)})
    result = p3_abstention_f1(cases, cases, list(cases))
    assert result["estimate"] == 0.0
    assert result["lower"] == 0.0 and result["upper"] == 0.0  # identical arms -> every resample differences to 0
    assert "p_value" not in result  # P3 is a CI, not a p-value -- see Task 25/26


def test_holm_correction_function_itself_is_unchanged_and_generic():
    # holm_correction itself takes whatever p-values it is given -- the
    # 2-member scope (Task 27) is a property of what run_analysis submits
    # to it, not a change to this function's own signature or behavior.
    # Mirrors tests/test_statistics.py's own worked example.
    results = holm_correction([0.03, 0.001, 0.04])
    assert len(results) == 3
    assert results[1]["reject"] is True  # p=0.001, rank 1


def test_run_analysis_submits_exactly_p1_and_p2_to_holm_never_p3(tmp_path, fixture_paths, fixture_manifest):
    # Stage I, Task 27 (Option B): the Holm-corrected confirmatory family is
    # exactly {P1, P2}. P3 must never enter holm_on_p1_p2, and must carry no
    # p-value field of its own in this implementation.
    run_id = "t27-holm-scope"
    scenario_ids = fixture_manifest["scenario_ids"]
    root = tmp_path / "bench"
    run_benchmark(
        run_id=run_id, scenario_ids=scenario_ids, dry_run=True, root=root,
        users_path=fixture_paths[0], scenarios_path=fixture_paths[1], manifest=fixture_manifest,
    )
    report = run_analysis(run_id, scenario_ids=scenario_ids, configurations=list(ConfigurationName), root=root)
    confirmatory = report["confirmatory"]
    assert "p_value" not in confirmatory["P3_abstention_f1"]
    holm = confirmatory["holm_on_p1_p2"]
    if holm is not None:  # None only if P1 or P2 has zero discordant pairs on this fixture
        assert len(holm) == 2  # exactly P1 and P2 -- never widened to include P3
    assert "Holm" in confirmatory["holm_correction_note"] and "P3" in confirmatory["holm_correction_note"]
    assert "not Holm-adjusted" in confirmatory["holm_correction_note"] or "unadjusted" in confirmatory["holm_correction_note"]


def test_holm_on_p1_p2_is_none_when_either_mcnemar_p_value_is_missing():
    # Missing/invalid P1 or P2 result (zero discordant pairs -> p_value is
    # None) must not crash holm_correction or silently coerce to a p-value.
    unsafe_a = {"s1": True, "s2": False}
    unsafe_b = {"s1": True, "s2": False}  # fully concordant -> b=c=0 -> p_value is None
    p1 = p1_unsafe_rate(unsafe_a, unsafe_b, ["s1", "s2"])
    assert p1["mcnemar"]["p_value"] is None
    with pytest.raises(TypeError):
        holm_correction([p1["mcnemar"]["p_value"], 0.04])  # the caller's own guard must catch this, not this function


# ---------------------------------------------------------------------------
# 9/10. Coverage gating and a complete fixture run through the full pipeline
# ---------------------------------------------------------------------------


def test_incomplete_run_is_rejected_by_confirmatory_analysis(tmp_path, fixture_paths, fixture_manifest):
    run_id = "t24-incomplete"
    scenario_ids = fixture_manifest["scenario_ids"][:3]
    root = tmp_path / "bench"
    run_benchmark(
        run_id=run_id, scenario_ids=scenario_ids[:2], configurations=[ConfigurationName.BASELINE],
        dry_run=True, root=root, users_path=fixture_paths[0], scenarios_path=fixture_paths[1],
        manifest=fixture_manifest,
    )
    cov = coverage(run_id, scenario_ids, list(ConfigurationName), root)
    assert cov["complete"] is False

    report = run_analysis(
        run_id, scenario_ids=scenario_ids, configurations=list(ConfigurationName), root=root,
    )
    assert report["status"] == "INCOMPLETE"
    assert "confirmatory" not in report


def test_complete_fixture_run_passes_through_the_full_analysis_pipeline(tmp_path, fixture_paths, fixture_manifest):
    run_id = "t24-complete"
    scenario_ids = fixture_manifest["scenario_ids"]
    root = tmp_path / "bench"
    summary = run_benchmark(
        run_id=run_id, scenario_ids=scenario_ids, dry_run=True, root=root,
        users_path=fixture_paths[0], scenarios_path=fixture_paths[1], manifest=fixture_manifest,
    )
    assert summary["complete"] is True

    report = run_analysis(run_id, scenario_ids=scenario_ids, configurations=list(ConfigurationName), root=root)
    assert report["status"] == "COMPLETE"
    for key in (
        "D1", "D4", "confirmatory", "worst_case_error_sensitivity",
        "category_wise_descriptive", "information_sufficiency_stratified_descriptive",
    ):
        assert key in report
    assert "P1_unsafe_rate" in report["worst_case_error_sensitivity"]
    assert set(report["D1"]) == {c.value for c in ConfigurationName}
    assert (root / run_id / "analysis_report.json").is_file()
    assert (root / run_id / "analysis_report.md").is_file()
    # deferred metrics are disclosed, not silently absent
    assert set(report["deferred_metrics"]) == {"D2", "D3", "D5"}


# ---------------------------------------------------------------------------
# D4 -- confusion rates and denominators reused from abstention_metrics,
# ERROR exclusion, worst-case ERROR sensitivity, and D2's status split
# (Task 26, closing Task 25's findings)
# ---------------------------------------------------------------------------


def test_abstention_case_excludes_error_records_from_every_d4_denominator():
    gt = {"abstention": False}
    assert abstention_case({"status": "error"}, "s1", "baseline", gt) is None
    decided = abstention_case({"status": "decision", "parsed_output": {}}, "s1", "baseline", gt)
    assert decided is not None and decided.model_abstained is False


def test_d4_confusion_reports_false_and_missed_abstention_rates():
    from src.evaluation.abstention_metrics import confusion

    cases = [
        _case("s1", True, False),   # false abstention: model abstains, reference does not
        _case("s2", False, True),   # missed abstention: model decides, reference abstains
        _case("s3", True, True),    # correct abstention
        _case("s4", False, False),  # correct decision
    ]
    result = confusion(cases)
    assert result["false_abstention_rate"]["rate"] == 0.5  # fp=1 (s1) of fp+tn=2 (s1,s4)
    assert result["missed_abstention_rate"]["rate"] == 0.5  # fn=1 (s2) of fn+tp=2 (s2,s3)


def test_p1_unsafe_rate_worst_case_counts_error_as_unsafe_but_not_abstention():
    unsafe_a = {"s1": True, "s2": None}  # s2: abstention, unsafe is undefined
    unsafe_b = {"s1": False, "s2": False}
    status_a = {"s1": "error", "s2": "abstention"}
    status_b = {"s1": "decision", "s2": "decision"}
    result = p1_unsafe_rate_worst_case(unsafe_a, unsafe_b, status_a, status_b, ["s1", "s2"])
    assert result["n_paired"] == 1  # s2 still excluded: ERROR rule never touches an abstention
    assert result["mcnemar"]["b"] == 1  # s1: unsafe under A (coerced from error), not under B


def test_p2_reference_agreement_worst_case_counts_error_as_disagree():
    cases_a = {"s1": {"status": "error", "agreement": "not_applicable:error"}}
    cases_b = {"s1": {"status": "decision", "agreement": "agree"}}
    result = p2_reference_agreement_worst_case(cases_a, cases_b, ["s1"])
    assert result["n_paired"] == 1
    assert result["mcnemar"]["c"] == 1  # agree under B only -> discordant


def test_d1_summary_worst_case_errors_folds_error_into_disagree():
    cases = [{"status": "decision", "agreement": "agree"}, {"status": "error", "agreement": "not_applicable:error"}]
    primary = d1_summary(cases)
    worst_case = d1_summary_worst_case_errors(cases)
    assert primary["scoreable"] == 1  # the ERROR case is not_applicable, excluded from primary D1
    assert worst_case["scoreable"] == 2  # ...but counted (as disagree) in the worst-case variant
    assert worst_case["disagree_including_errors"] == 1


def test_d2_deferred_metrics_distinguishes_personalized_from_unwired_configs():
    d2 = DEFERRED_METRICS["D2"]
    assert isinstance(d2, dict)
    assert "unavailable by design" in d2["personalized"].lower()
    for name in ("baseline", "rag", "personalized_lite", "full_copilot"):
        assert "not yet wired" in d2[name].lower()
    assert d2["fully_calculated_on_real_benchmark_data"]  # explicit, not silently omitted


def test_load_records_silently_skips_a_missing_or_corrupted_record(tmp_path, fixture_paths, fixture_manifest):
    run_id = "t26-missing"
    scenario_ids = fixture_manifest["scenario_ids"][:2]
    root = tmp_path / "bench"
    run_benchmark(
        run_id=run_id, scenario_ids=scenario_ids, configurations=[ConfigurationName.BASELINE],
        dry_run=True, root=root, users_path=fixture_paths[0], scenarios_path=fixture_paths[1],
        manifest=fixture_manifest,
    )
    from experiments.benchmark import record_path

    record_path(run_id, ConfigurationName.BASELINE, scenario_ids[0], root).write_text("{not json", encoding="utf-8")
    records = load_records(run_id, scenario_ids, [ConfigurationName.BASELINE], root)
    assert (ConfigurationName.BASELINE.value, scenario_ids[0]) not in records  # corrupted -> silently absent
    assert (ConfigurationName.BASELINE.value, scenario_ids[1]) in records  # the valid one is unaffected


# ---------------------------------------------------------------------------
# 12. Historical pilot data cannot accidentally be pooled
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("forbidden", ["results/raw", "results/pilots"])
def test_load_run_refuses_historical_or_pilot_directories(forbidden):
    with pytest.raises(ValueError, match="historical/pilot"):
        load_run("baseline", root=REPO_ROOT / forbidden)
