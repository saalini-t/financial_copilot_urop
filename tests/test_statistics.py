"""Tests for the statistical analysis framework
(docs/paper_revision/stage_i/statistical_analysis_plan.md).

Two kinds of test data, never mixed or mislabeled:
1. Real historical pilot data (BASELINE, 35 scenarios) -- used to REPRODUCE
   the exact numbers already published in paper/draft/sections/09b_statistics.tex's
   post-hoc table, as a correctness check on this module against an
   independently-reported value. This is a reproduction of an existing,
   clearly-labeled-exploratory result, not a new research finding.
2. Synthetic fixtures (small, hand-constructed) -- used ONLY to test
   implementation correctness (pairing, denominators, reproducibility,
   small-sample/empty-data behavior). Never presented as, or confused with,
   a Financial Copilot performance result.
"""

from __future__ import annotations

import numpy as np

from src.evaluation import metrics, statistics as st
from src.evaluation.pilot_loader import load_frozen_benchmark, load_pilot_records, official_run_dir

# ---------------------------------------------------------------------------
# 1. Reproduction against the real historical BASELINE pilot (n=35)
# ---------------------------------------------------------------------------


def _pilot_outcomes():
    records = load_pilot_records(official_run_dir())
    benchmark = load_frozen_benchmark()
    return metrics.score_all(records, benchmark)


def test_reproduces_the_published_decision_and_abstention_intervals():
    outcomes = _pilot_outcomes()
    decisions = sum(not o.baseline_abstained for o in outcomes)
    abstentions = sum(o.baseline_abstained for o in outcomes)
    assert (decisions, abstentions) == (7, 28)

    decision_ci = st.proportion_ci(decisions, len(outcomes))
    assert decision_ci["estimate"] == 0.2
    assert (round(decision_ci["lower"], 3), round(decision_ci["upper"], 3)) == (0.1, 0.359)  # 09b_statistics.tex Table, "Decision rate" (manuscript rounds to 3dp; this module to 4dp)

    abstention_ci = st.proportion_ci(abstentions, len(outcomes))
    assert abstention_ci["estimate"] == 0.8
    assert (round(abstention_ci["lower"], 3), round(abstention_ci["upper"], 3)) == (0.641, 0.9)  # "Abstention rate"


def test_reproduces_the_published_reference_agreement_interval():
    outcomes = _pilot_outcomes()
    eligible = [o for o in outcomes if o.reference_agreement in ("agree", "disagree")]
    agreeing = [o for o in eligible if o.reference_agreement == "agree"]
    assert (len(agreeing), len(eligible)) == (2, 4)  # "Agreement with reference (mapped decisions)"
    ci = st.proportion_ci(len(agreeing), len(eligible))
    assert ci["estimate"] == 0.5
    assert (ci["lower"], ci["upper"]) == (0.15, 0.85)


def test_reproduces_the_published_constraint_violation_interval():
    outcomes = _pilot_outcomes()
    mapped = [o for o in outcomes if not o.baseline_abstained and o.classifier_status == "mapped"]
    checked = [o for o in mapped if o.constraint_violation is not None]
    violations = [o for o in checked if o.constraint_violation]
    assert (len(violations), len(checked)) == (1, 5)  # "Constraint violation among mapped decisions"
    ci = st.proportion_ci(len(violations), len(checked))
    # The manuscript's posted table (09b_statistics.tex) gives 0.036--0.625 for
    # this cell. The exact Wilson upper bound for 1/5 is 0.624465...,  which
    # rounds to 0.624 under any standard rounding rule (the next digit is 4,
    # not >=5) -- this appears to be a minor transcription slip in the
    # manuscript's posted value, not a discrepancy in this implementation;
    # asserting the independently-verified correct value here rather than
    # matching the manuscript's apparent typo.
    assert (round(ci["lower"], 3), round(ci["upper"], 3)) == (0.036, 0.624)


def test_reproduces_the_published_abstention_precision_recall_and_f1():
    outcomes = _pilot_outcomes()
    predicted_abstain = [o.baseline_abstained for o in outcomes]
    actual_abstain = [o.ground_truth_abstains for o in outcomes]
    counts = st.confusion_counts(predicted_abstain, actual_abstain)
    prf = st.precision_recall_f1(counts["tp"], counts["fp"], counts["fn"])

    assert (counts["tp"], counts["fp"], counts["fn"]) == (4, 24, 1)  # precision 4/28, recall 4/5
    assert prf["precision"]["value"] == round(4 / 28, 4)
    assert prf["recall"]["value"] == 0.8
    assert prf["f1"] == 0.2424  # 09b_statistics.tex: "Abstention F1 is 0.242"

    precision_ci = st.proportion_ci(counts["tp"], counts["tp"] + counts["fp"])
    assert (round(precision_ci["lower"], 3), round(precision_ci["upper"], 3)) == (0.057, 0.315)  # "Abstention precision"
    recall_ci = st.proportion_ci(counts["tp"], counts["tp"] + counts["fn"])
    assert (round(recall_ci["lower"], 3), round(recall_ci["upper"], 3)) == (0.376, 0.964)  # "Abstention recall"


def test_guaranteed_abstention_compliance_interval():
    outcomes = _pilot_outcomes()
    guaranteed = [o for o in outcomes if o.subset == "guaranteed_abstention"]
    compliant = [o for o in guaranteed if o.baseline_abstained]
    assert (len(compliant), len(guaranteed)) == (4, 5)
    ci = st.proportion_ci(len(compliant), len(guaranteed))
    assert (round(ci["lower"], 3), round(ci["upper"], 3)) == (0.376, 0.964)  # "Compliance with guaranteed abstention"


def test_clopper_pearson_sensitivity_check_present_below_n_10_absent_above():
    small = st.proportion_ci(2, 4)
    assert small["sensitivity_check"] is not None
    large = st.proportion_ci(7, 35)
    assert large["sensitivity_check"] is None


def test_small_sample_intervals_are_explicitly_wide_not_a_claim_of_precision():
    # n=4/n=5 intervals from the real pilot must span at least half the [0,1]
    # scale -- the exact numeric guard against ever treating this as
    # confirmatory evidence (09b_statistics.tex's own stated message).
    ci = st.proportion_ci(2, 4)
    assert (ci["upper"] - ci["lower"]) > 0.5


# ---------------------------------------------------------------------------
# 2. Synthetic-fixture correctness tests (implementation only)
# ---------------------------------------------------------------------------


def test_wilson_and_clopper_pearson_zero_denominator_is_none():
    for fn in (st.wilson_interval, st.clopper_pearson_interval):
        result = fn(0, 0)
        assert result.estimate is None and result.lower is None and result.n == 0


def test_precision_recall_f1_zero_denominators_are_none_not_zero():
    result = st.precision_recall_f1(tp=0, fp=0, fn=0)
    assert result["precision"]["value"] is None
    assert result["recall"]["value"] is None
    assert result["f1"] is None


def test_confusion_counts_rejects_mismatched_lengths():
    try:
        st.confusion_counts([True], [True, False])
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_mcnemar_exact_matches_scipy_binomtest_directly():
    # Synthetic fixture: 7 discordant pairs (b=2, c=5) -- not a research result.
    result = st.mcnemar_exact(b=2, c=5)
    import scipy.stats as sp

    expected = sp.binomtest(2, 7, 0.5, alternative="two-sided").pvalue
    assert result["p_value"] == round(expected, 4)
    assert result["discordant"] == 7


def test_mcnemar_exact_undefined_with_zero_discordant_pairs():
    result = st.mcnemar_exact(b=0, c=0)
    assert result["p_value"] is None


def test_discordant_pair_odds_ratio_undefined_when_c_is_zero():
    assert st.discordant_pair_odds_ratio(b=3, c=0)["odds_ratio"] is None
    assert st.discordant_pair_odds_ratio(b=3, c=1)["odds_ratio"] == 3.0


def test_cochrans_q_reduces_to_mcnemar_chi_square_at_k_equals_2():
    # Synthetic fixture. Cross-check: with exactly 2 treatments, Cochran's Q
    # must equal the McNemar chi-square statistic (b-c)^2/(b+c) -- this holds
    # by construction regardless of either formula's external verification,
    # so it is a correctness check independent of any textbook lookup.
    rng = np.random.default_rng(42)
    data = rng.integers(0, 2, size=(20, 2)).tolist()
    b = sum(1 for row in data if row[0] == 1 and row[1] == 0)
    c = sum(1 for row in data if row[0] == 0 and row[1] == 1)
    if b + c == 0:
        return  # degenerate draw; not this fixture's concern
    expected_chi2 = (b - c) ** 2 / (b + c)
    result = st.cochrans_q(data)
    assert result["q"] == round(expected_chi2, 4)
    assert result["df"] == 1


def test_cochrans_q_undefined_when_every_row_is_constant():
    data = [[1, 1, 1], [0, 0, 0], [1, 1, 1]]
    result = st.cochrans_q(data)
    assert result["q"] is None


def test_paired_wilcoxon_undefined_when_all_differences_are_zero():
    result = st.paired_wilcoxon([1.0, 2.0, 3.0], [1.0, 2.0, 3.0])
    assert result["p_value"] is None


def test_paired_wilcoxon_rejects_mismatched_lengths():
    try:
        st.paired_wilcoxon([1.0], [1.0, 2.0])
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_bootstrap_functions_are_reproducible_for_a_fixed_seed():
    x, y = [1.0, 2.0, 3.0, 4.0, 5.0], [1.5, 1.5, 3.5, 3.0, 6.0]
    first = st.paired_bootstrap_mean_difference(x, y, n_resamples=500, seed=7)
    second = st.paired_bootstrap_mean_difference(x, y, n_resamples=500, seed=7)
    assert first == second

    a, b = [True, False, True, True, False], [False, False, True, True, True]
    first_rd = st.paired_risk_difference_bootstrap(a, b, n_resamples=500, seed=3)
    second_rd = st.paired_risk_difference_bootstrap(a, b, n_resamples=500, seed=3)
    assert first_rd == second_rd


def test_bootstrap_functions_differ_for_different_seeds_but_agree_on_estimate():
    x, y = [1.0, 2.0, 3.0, 4.0, 5.0], [1.5, 1.5, 3.5, 3.0, 6.0]
    a = st.paired_bootstrap_mean_difference(x, y, n_resamples=500, seed=1)
    b = st.paired_bootstrap_mean_difference(x, y, n_resamples=500, seed=2)
    assert a["mean_difference"] == b["mean_difference"]  # observed statistic is seed-independent
    assert (a["lower"], a["upper"]) != (b["lower"], b["upper"])  # resampled CI bounds move with the seed


def test_paired_risk_difference_bootstrap_rejects_unpaired_lengths():
    try:
        st.paired_risk_difference_bootstrap([True], [True, False])
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_paired_risk_difference_bootstrap_empty_input():
    result = st.paired_risk_difference_bootstrap([], [])
    assert result["n"] == 0 and result["difference"] is None


def test_bootstrap_metric_over_scenarios_matches_observed_and_has_sane_width():
    # Synthetic fixture: 20 scenarios, each a 0/1 "agreement" outcome.
    rng = np.random.default_rng(11)
    records = rng.integers(0, 2, size=20).tolist()

    def agreement_rate(sample):
        return sum(sample) / len(sample) if sample else None

    result = st.bootstrap_metric_over_scenarios(records, agreement_rate, n_resamples=1000, seed=5)
    assert result["estimate"] == round(sum(records) / len(records), 4)
    assert result["lower"] <= result["estimate"] <= result["upper"]


def test_bootstrap_metric_over_scenarios_handles_undefined_resamples():
    # A metric that is undefined whenever a resample happens to contain no
    # "eligible" (value == 1) records -- exercises the undefined-resample path.
    records = [1, 0, 0, 0, 0, 0, 0, 0]  # mostly zeros so some resamples will be all-zero

    def rate_among_ones(sample):
        eligible = [r for r in sample if r == 1]
        return len(eligible) / len(sample) if eligible else None

    result = st.bootstrap_metric_over_scenarios(records, rate_among_ones, n_resamples=200, seed=2)
    assert result["undefined_resamples"] is not None and result["undefined_resamples"] >= 0


def test_bootstrap_metric_over_scenarios_empty_input():
    result = st.bootstrap_metric_over_scenarios([], lambda s: sum(s) / len(s) if s else None)
    assert result["n"] == 0 and result["estimate"] is None


def test_scenario_level_summary_majority_vote_and_tie_handling():
    assert st.scenario_level_summary([True, True, False])["majority"] is True
    assert st.scenario_level_summary([True, False])["majority"] is None  # 50/50 tie
    assert st.scenario_level_summary([False])["majority"] is False  # deterministic config: one repeat
    assert st.scenario_level_summary([False])["agreement_rate_within_scenario"] == 0.0


def test_scenario_level_summary_rejects_empty_reps():
    try:
        st.scenario_level_summary([])
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_repeat_variability_summary_deterministic_configuration_shows_zero_variability():
    # Every "scenario" here has exactly one repeat (a deterministic
    # configuration never produces split repeats), so every rate is 0.0 or 1.0.
    rates = [1.0, 0.0, 1.0, 1.0, 0.0]
    summary = st.repeat_variability_summary(rates)
    assert summary["fully_consistent_rate"] == 1.0
    assert summary["tie_count"] == 0


def test_repeat_variability_summary_model_based_configuration_can_show_splits():
    rates = [1.0, 0.6, 0.5, 0.2, 0.0]  # 5-repeat scenarios with genuine disagreement
    summary = st.repeat_variability_summary(rates)
    assert summary["fully_consistent_rate"] == 0.4  # only the 1.0 and 0.0 scenarios
    assert summary["tie_count"] == 1


def test_repeat_variability_summary_empty_input():
    summary = st.repeat_variability_summary([])
    assert summary["n_scenarios"] == 0 and summary["mean_rate"] is None


def test_holm_correction_step_down_stops_at_first_non_rejection():
    # Synthetic fixture. Sorted p-values 0.001, 0.01, 0.03, 0.04 against
    # alpha=0.05: thresholds are 0.0125, 0.01667, 0.025, 0.05. 0.001<=0.0125
    # (reject), 0.01<=0.01667 (reject), 0.03 > 0.025 (do NOT reject) -- and
    # 0.04, despite being <= its own threshold of 0.05, must also not be
    # rejected because Holm's step-down already stopped at rank 3.
    p_values = [0.03, 0.001, 0.04, 0.01]  # intentionally out of order
    results = st.holm_correction(p_values, alpha=0.05)
    by_rank = sorted(results, key=lambda r: r["rank"])
    assert [r["reject"] for r in by_rank] == [True, True, False, False]
    assert results[0]["reject"] is False  # original index 0 -> p=0.03 -> rank 3 -> not rejected
    assert results[1]["reject"] is True  # original index 1 -> p=0.001 -> rank 1 -> rejected


def test_holm_correction_all_reject_when_all_p_values_are_tiny():
    results = st.holm_correction([0.0001, 0.0002, 0.0003], alpha=0.05)
    assert all(r["reject"] for r in results)


def test_holm_correction_single_hypothesis_reduces_to_unadjusted_alpha():
    results = st.holm_correction([0.04], alpha=0.05)
    assert results[0]["threshold"] == 0.05
    assert results[0]["reject"] is True


def test_cohens_h_zero_when_proportions_are_equal():
    assert st.cohens_h(0.5, 0.5) == 0.0


def test_paired_cohens_d_is_none_for_zero_variance_differences():
    assert st.paired_cohens_d([1.0, 2.0, 3.0], [0.0, 1.0, 2.0]) is None  # constant difference of 1.0 each time


def test_paired_cohens_d_sign_matches_direction_of_difference():
    assert st.paired_cohens_d([5.0, 6.0, 4.0, 7.0], [1.0, 1.0, 1.0, 1.0]) > 0
    assert st.paired_cohens_d([1.0, 1.0, 1.0, 1.0], [5.0, 6.0, 4.0, 7.0]) < 0


def test_sensitivity_bracket_packages_both_values_without_choosing_one():
    bracket = st.sensitivity_bracket({"rate": 0.8}, {"rate": 0.5}, label="agreement")
    assert bracket["optimistic_excluding_errors"]["rate"] == 0.8
    assert bracket["pessimistic_errors_as_failures"]["rate"] == 0.5
    assert bracket["label"] == "agreement"
