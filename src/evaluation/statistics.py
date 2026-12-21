"""Statistical analysis and uncertainty framework (docs/paper_revision/stage_i/
statistical_analysis_plan.md; paper/draft/sections/09b_statistics.tex).

Reusable utilities only -- this module computes nothing about any specific
Financial Copilot experiment by itself. Every function takes already-computed
outcomes (e.g. `src.evaluation.metrics.ScenarioOutcome` lists, or plain
booleans/floats) and returns confidence intervals, test statistics, or
resampling results, each tagged with its own sample size and assumptions so a
caller is never shown a bare number with no way to judge whether it means
anything.

Nothing here has been run against a real cross-configuration comparison: only
BASELINE has executed benchmark scenarios (the 35-scenario historical pilot),
so every paired-comparison function in this module is validated only against
synthetic fixtures (tests/test_statistics.py), never against a real second
configuration. Do not read a passing unit test here as a reported research
result -- see docs/paper_revision/stage_i/statistical_analysis_plan.md
section 6 ("what this module does NOT establish").

Design choices, stated once here rather than repeated at every call site:

- A zero or otherwise undefined denominator always reports `None`, never 0 or
  1 (the project's established convention: src.evaluation.metrics._rate,
  src.evaluation.faithfulness._rate, src.evaluation.personalization._rate).
- All resampling (bootstrap) functions take an explicit `seed` and are
  deterministic for a fixed input + seed -- re-running produces byte-identical
  output, checked in tests/test_statistics.py.
- Repeated model calls on the same scenario are never treated as independent
  scenarios. `scenario_level_summary` collapses N repeats of one scenario into
  ONE scenario-level outcome (by majority vote) before any paired/confirmatory
  function sees it; repeat-to-repeat variability is reported separately and
  descriptively via `repeat_variability_summary`, never folded into a
  confidence interval's nominal sample size. A deterministic configuration
  (PERSONALIZED, FULL_COPILOT -- no LLM call, so exactly one "repeat" that is
  always identical) and a model-based configuration (BASELINE, RAG,
  PERSONALIZED_LITE -- repeated LLM calls, temperature 0 or not) both reduce
  to this same scenario-level representation, which is what makes them
  comparable at all: `scenario_level_summary` does not care how many repeats
  it was given, so a deterministic config's single, always-identical repeat
  and a model-based config's five, possibly-differing repeats both collapse
  to one majority-vote outcome per scenario. What must NOT be done -- and
  nothing in this module does -- is treat a deterministic configuration's one
  repeat and a model-based configuration's five repeats as five independent
  "runs" of the same kind of randomness; `repeat_variability_summary` on a
  deterministic configuration's repeats will correctly show zero variability,
  which is itself the right descriptive signal, not a special case.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import stats as sp_stats

# ---------------------------------------------------------------------------
# Shared conventions
# ---------------------------------------------------------------------------


def _rate(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 4) if denominator else None


@dataclass(frozen=True)
class Interval:
    estimate: float | None
    lower: float | None
    upper: float | None
    confidence: float
    method: str
    n: int
    note: str = ""

    def to_dict(self) -> dict:
        return {
            "estimate": self.estimate, "lower": self.lower, "upper": self.upper,
            "confidence": self.confidence, "method": self.method, "n": self.n, "note": self.note,
        }


# ---------------------------------------------------------------------------
# Step 2.1 -- confidence intervals for proportions
# ---------------------------------------------------------------------------


def wilson_interval(k: int, n: int, confidence: float = 0.95) -> Interval:
    """Wilson score interval for a single proportion k/n. Appropriate for any
    n > 0, including small n; the project's own manuscript (09b_statistics.tex)
    already uses this as the default for every reported proportion."""
    if n == 0:
        return Interval(None, None, None, confidence, "wilson", 0, "zero denominator")
    low, high = sp_stats.binomtest(k, n).proportion_ci(confidence_level=confidence, method="wilson")
    return Interval(round(k / n, 4), round(low, 4), round(high, 4), confidence, "wilson", n)


def clopper_pearson_interval(k: int, n: int, confidence: float = 0.95) -> Interval:
    """Exact (Clopper-Pearson) interval -- the manuscript's stated sensitivity
    check specifically for n < 10, where Wilson's normal-approximation basis
    is least reliable. Guaranteed coverage >= nominal, at the cost of being
    conservative (wider than necessary) for most k."""
    if n == 0:
        return Interval(None, None, None, confidence, "clopper_pearson", 0, "zero denominator")
    low, high = sp_stats.binomtest(k, n).proportion_ci(confidence_level=confidence, method="exact")
    return Interval(round(k / n, 4), round(low, 4), round(high, 4), confidence, "clopper_pearson", n)


def proportion_ci(k: int, n: int, confidence: float = 0.95) -> dict:
    """Wilson always; Clopper-Pearson added as `sensitivity_check` only when
    n < 10 (09b_statistics.tex's own stated rule) -- not computed for larger n
    to avoid implying two methods are both load-bearing when they agree
    closely at larger n."""
    result = wilson_interval(k, n, confidence).to_dict()
    result["sensitivity_check"] = clopper_pearson_interval(k, n, confidence).to_dict() if 0 < n < 10 else None
    return result


# ---------------------------------------------------------------------------
# Step 2.1/2.6 -- precision / recall / F1 from a confusion count
# ---------------------------------------------------------------------------


def precision_recall_f1(tp: int, fp: int, fn: int) -> dict:
    """Generic over any binary positive-class definition (e.g. 'the reference
    policy abstains', per 09b_statistics.tex section on abstention metrics).
    Each of precision/recall/F1 carries its OWN denominator and CI -- never
    collapsed into one score with a shared, implicit sample size."""
    precision = _rate(tp, tp + fp)
    recall = _rate(tp, tp + fn)
    # F1 = 2*TP / (2*TP + FP + FN): the algebraic simplification of
    # 2PR/(P+R) in terms of the raw counts, computed directly rather than
    # from the already-rounded `precision`/`recall` above, which would
    # otherwise compound a small rounding error into F1.
    f1 = None if (precision is None or recall is None or (2 * tp + fp + fn) == 0) else round(
        2 * tp / (2 * tp + fp + fn), 4
    )
    return {
        "tp": tp, "fp": fp, "fn": fn,
        "precision": {"value": precision, "ci": proportion_ci(tp, tp + fp)} if (tp + fp) else {"value": None, "ci": None},
        "recall": {"value": recall, "ci": proportion_ci(tp, tp + fn)} if (tp + fn) else {"value": None, "ci": None},
        "f1": f1,
    }


def confusion_counts(predicted_positive: list[bool], actual_positive: list[bool]) -> dict:
    """TP/FP/FN/TN over paired, equal-length lists (e.g. per-scenario
    'model abstained' vs. 'reference policy abstains')."""
    if len(predicted_positive) != len(actual_positive):
        raise ValueError("predicted_positive and actual_positive must be the same length")
    tp = sum(p and a for p, a in zip(predicted_positive, actual_positive))
    fp = sum(p and not a for p, a in zip(predicted_positive, actual_positive))
    fn = sum((not p) and a for p, a in zip(predicted_positive, actual_positive))
    tn = sum((not p) and not a for p, a in zip(predicted_positive, actual_positive))
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "n": len(predicted_positive)}


# ---------------------------------------------------------------------------
# Step 2.2/2.3/2.6 -- paired binary outcomes
# ---------------------------------------------------------------------------


def mcnemar_exact(b: int, c: int) -> dict:
    """Exact McNemar test on discordant pairs only (b = positive under A,
    negative under B; c = the reverse). Appropriate for paired binary
    outcomes on the SAME scenarios -- not concordant pairs, which carry no
    information about a difference. Undefined (p_value None) when b+c == 0:
    there is nothing discordant to test."""
    discordant = b + c
    if discordant == 0:
        return {"b": b, "c": c, "discordant": 0, "p_value": None, "note": "no discordant pairs; test undefined"}
    p_value = sp_stats.binomtest(min(b, c), discordant, 0.5, alternative="two-sided").pvalue
    return {"b": b, "c": c, "discordant": discordant, "p_value": round(p_value, 4)}


def discordant_pair_odds_ratio(b: int, c: int) -> dict:
    """Point estimate only (b/c) -- no confidence interval is computed here.
    A Woolf-type log-odds CI would need a zero-cell correction for b or c ==
    0 that this module does not implement; reporting a point estimate without
    an unverified CI is preferred to reporting a CI whose correctness has not
    been checked against a reference value."""
    if c == 0:
        return {"b": b, "c": c, "odds_ratio": None, "note": "c == 0; odds ratio undefined (would be infinite)"}
    return {"b": b, "c": c, "odds_ratio": round(b / c, 4)}


def paired_risk_difference_bootstrap(
    outcome_a: list[bool], outcome_b: list[bool], n_resamples: int = 10_000, seed: int = 0, confidence: float = 0.95
) -> dict:
    """Confidence interval for the paired risk difference p_a - p_b, by
    resampling SCENARIO PAIRS (never the two arms independently) with
    replacement and recomputing the difference each time.

    09b_statistics.tex names the Newcombe score interval for this quantity.
    This module uses a paired bootstrap instead: the Newcombe formula
    combines two Wilson intervals through a sample-correlation (phi) term
    whose exact form this implementation could not verify against a primary
    source or worked numerical example in this task's time budget (the
    original paper's PDF text was not machine-extractable in this
    environment), and shipping an unverified closed-form in a
    statistical-integrity-focused module is a worse failure mode than using a
    slower but mechanically verifiable method. The bootstrap is deterministic
    for a fixed seed (checked in tests/test_statistics.py), requires no
    closed-form correlation term, and is the same resampling idea
    09b_statistics.tex already specifies for composite scenario-dependent
    metrics -- so this is a disclosed substitution, not an undocumented
    deviation from the plan."""
    if len(outcome_a) != len(outcome_b):
        raise ValueError("outcome_a and outcome_b must be paired (same length)")
    n = len(outcome_a)
    if n == 0:
        return {"n": 0, "difference": None, "lower": None, "upper": None, "method": "paired_bootstrap", "note": "no pairs"}
    a = np.asarray(outcome_a, dtype=float)
    b = np.asarray(outcome_b, dtype=float)
    observed = float(np.mean(a) - np.mean(b))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(n_resamples, n))
    diffs = a[idx].mean(axis=1) - b[idx].mean(axis=1)
    alpha = 1 - confidence
    lower, upper = np.quantile(diffs, [alpha / 2, 1 - alpha / 2])
    return {
        "n": n, "difference": round(observed, 4), "lower": round(float(lower), 4), "upper": round(float(upper), 4),
        "confidence": confidence, "method": "paired_bootstrap", "n_resamples": n_resamples, "seed": seed,
    }


def cochrans_q(data: list[list[int]]) -> dict:
    """Cochran's Q test over k >= 2 paired binary treatments on the same n
    subjects (data[i][j] in {0,1}, i=subject/scenario, j=treatment/config).
    Precedes pairwise McNemar tests for more than two configurations, per
    09b_statistics.tex. Reduces exactly to the McNemar chi-square statistic
    (b-c)^2/(b+c) when k == 2 -- checked in tests/test_statistics.py as a
    correctness cross-check, since this is a simple relationship that does
    not depend on either formula being independently verified against an
    external source."""
    arr = np.asarray(data, dtype=float)
    if arr.ndim != 2 or arr.shape[1] < 2:
        raise ValueError("data must be an n_subjects x k_treatments (k >= 2) binary matrix")
    n, k = arr.shape
    col_sums = arr.sum(axis=0)
    row_sums = arr.sum(axis=1)
    grand = arr.sum()
    denominator = k * grand - (row_sums**2).sum()
    if denominator == 0:
        return {"n": n, "k": k, "q": None, "df": k - 1, "p_value": None, "note": "every subject's row is constant (all 0 or all 1); Q undefined"}
    q = k * (k - 1) * ((col_sums - grand / k) ** 2).sum() / denominator
    p_value = sp_stats.chi2.sf(q, df=k - 1)
    return {"n": n, "k": k, "q": round(float(q), 4), "df": k - 1, "p_value": round(float(p_value), 4)}


# ---------------------------------------------------------------------------
# Step 2.3/2.6 -- paired continuous outcomes
# ---------------------------------------------------------------------------


def paired_wilcoxon(x: list[float], y: list[float]) -> dict:
    """Wilcoxon signed-rank test on paired continuous/ratio outcomes
    (latency, tokens, per-query nDCG -- 09b_statistics.tex). Assumption: the
    distribution of (x - y) is symmetric about its median under the null;
    does not require normality, unlike a paired t-test. Undefined when every
    difference is exactly zero (nothing to rank)."""
    if len(x) != len(y):
        raise ValueError("x and y must be paired (same length)")
    diffs = np.asarray(x, dtype=float) - np.asarray(y, dtype=float)
    if len(diffs) == 0 or np.all(diffs == 0):
        return {"n": len(diffs), "statistic": None, "p_value": None, "note": "no pairs, or all differences are zero"}
    result = sp_stats.wilcoxon(diffs)
    return {"n": len(diffs), "statistic": round(float(result.statistic), 4), "p_value": round(float(result.pvalue), 4)}


def paired_bootstrap_mean_difference(
    x: list[float], y: list[float], n_resamples: int = 10_000, seed: int = 0, confidence: float = 0.95
) -> dict:
    """09b_statistics.tex's own named alternative to the Wilcoxon test for
    continuous/ratio outcomes: a paired bootstrap of the mean difference,
    10,000 resamples, fixed seed. Appropriate when symmetry (Wilcoxon's own
    assumption) is doubtful, or when an effect size in the metric's own units
    (not just a p-value) is wanted."""
    if len(x) != len(y):
        raise ValueError("x and y must be paired (same length)")
    n = len(x)
    if n == 0:
        return {"n": 0, "mean_difference": None, "lower": None, "upper": None, "method": "paired_bootstrap", "note": "no pairs"}
    diffs = np.asarray(x, dtype=float) - np.asarray(y, dtype=float)
    observed = float(diffs.mean())
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(n_resamples, n))
    resampled_means = diffs[idx].mean(axis=1)
    alpha = 1 - confidence
    lower, upper = np.quantile(resampled_means, [alpha / 2, 1 - alpha / 2])
    return {
        "n": n, "mean_difference": round(observed, 4), "lower": round(float(lower), 4), "upper": round(float(upper), 4),
        "confidence": confidence, "method": "paired_bootstrap", "n_resamples": n_resamples, "seed": seed,
    }


# ---------------------------------------------------------------------------
# Step 2.6 -- composite, scenario-dependent-denominator metrics
# ---------------------------------------------------------------------------


def bootstrap_metric_over_scenarios(
    records: list, metric_fn, n_resamples: int = 10_000, seed: int = 0, confidence: float = 0.95
) -> dict:
    """09b_statistics.tex: 'composite metrics with scenario-dependent
    denominators (precision, recall, F1, agreement over eligible scenarios)
    use a paired bootstrap over scenarios, recomputing the metric in each
    resample.' `records` is a list with one entry per scenario (any type);
    `metric_fn(list) -> float | None` recomputes the metric from a resampled
    list of records, returning None when that particular resample has an
    empty/undefined denominator (e.g. zero eligible scenarios) -- such
    resamples are excluded from the percentile interval, and their count is
    reported rather than silently dropped."""
    n = len(records)
    observed = metric_fn(records)
    if n == 0 or observed is None:
        return {
            "n": n, "estimate": observed, "lower": None, "upper": None,
            "method": "scenario_bootstrap", "n_resamples": n_resamples, "seed": seed,
            "undefined_resamples": None, "note": "zero scenarios, or the metric is undefined on the full sample",
        }
    rng = np.random.default_rng(seed)
    values: list[float] = []
    undefined = 0
    for _ in range(n_resamples):
        resample_idx = rng.integers(0, n, size=n)
        resample = [records[i] for i in resample_idx]
        value = metric_fn(resample)
        if value is None:
            undefined += 1
        else:
            values.append(value)
    if not values:
        return {
            "n": n, "estimate": observed, "lower": None, "upper": None,
            "method": "scenario_bootstrap", "n_resamples": n_resamples, "seed": seed,
            "undefined_resamples": undefined, "note": "every resample was undefined",
        }
    alpha = 1 - confidence
    lower, upper = np.quantile(values, [alpha / 2, 1 - alpha / 2])
    return {
        "n": n, "estimate": round(observed, 4), "lower": round(float(lower), 4), "upper": round(float(upper), 4),
        "confidence": confidence, "method": "scenario_bootstrap", "n_resamples": n_resamples, "seed": seed,
        "undefined_resamples": undefined,
    }


# ---------------------------------------------------------------------------
# Step 2.5/8 -- repeated model calls on the same scenario
# ---------------------------------------------------------------------------


def scenario_level_summary(reps: list[bool]) -> dict:
    """Collapses N repeated calls on ONE scenario (N == 1 for a deterministic
    configuration; N == the repetition count for a model-based one) into a
    single scenario-level outcome by majority vote, plus the within-scenario
    agreement rate reported separately for descriptive use
    (repeat_variability_summary). This is the only sanctioned way a repeated
    call becomes part of a confirmatory, scenario-paired comparison in this
    module -- no function here accepts a flat list of repeats as though each
    were an independent scenario. Ties (even N split exactly 50/50) resolve
    to None, flagged, rather than an arbitrary default to True or False."""
    if not reps:
        raise ValueError("reps must be non-empty")
    positive = sum(reps)
    n = len(reps)
    rate = positive / n
    if positive * 2 == n:
        majority = None
    else:
        majority = positive * 2 > n
    return {"majority": majority, "agreement_rate_within_scenario": round(rate, 4), "n_repeats": n}


def repeat_variability_summary(per_scenario_rates: list[float]) -> dict:
    """Descriptive only -- never used to narrow a confidence interval's
    nominal n. A deterministic configuration's repeats will show
    fully_consistent_rate == 1.0 and 0 ties, which is the correct signal
    ('this configuration has no run-to-run variability'), not a defect."""
    if not per_scenario_rates:
        return {"n_scenarios": 0, "mean_rate": None, "fully_consistent_rate": None, "tie_count": 0}
    rates = np.asarray(per_scenario_rates, dtype=float)
    fully_consistent = np.sum((rates == 0.0) | (rates == 1.0))
    ties = np.sum(rates == 0.5)
    return {
        "n_scenarios": len(rates),
        "mean_rate": round(float(rates.mean()), 4),
        "fully_consistent_rate": round(float(fully_consistent / len(rates)), 4),
        "tie_count": int(ties),
    }


# ---------------------------------------------------------------------------
# Step 2.5 -- missing outputs / model errors
# ---------------------------------------------------------------------------


def sensitivity_bracket(optimistic: dict, pessimistic: dict, label: str) -> dict:
    """Packages an 'exclude errors from the eligible set' result alongside a
    'treat every excluded error as a failure' result -- 09b_statistics.tex's
    worst-case sensitivity rule for agreement-style metrics. Does not compute
    either value itself: the caller supplies both, already computed with and
    without errors folded in as failures, so this module never silently
    decides which is 'the' number to report."""
    return {"label": label, "optimistic_excluding_errors": optimistic, "pessimistic_errors_as_failures": pessimistic}


# ---------------------------------------------------------------------------
# Step 2.7 -- multiple comparisons
# ---------------------------------------------------------------------------


def holm_correction(p_values: list[float], alpha: float = 0.05) -> list[dict]:
    """Holm step-down adjustment (controls the family-wise error rate, less
    conservative than Bonferroni) -- 09b_statistics.tex's stated choice for
    the confirmatory family. Sorted ascending, hypothesis i (1-indexed by
    rank) is tested against alpha/(m-i+1); the step-down rule means that as
    soon as one hypothesis fails to clear its threshold, every hypothesis
    with an equal or larger p-value is also not rejected, even if one of
    them would individually clear its own threshold. Returns one entry per
    input p-value, in INPUT order (not sorted), so results can be matched
    back to their named hypothesis without re-sorting."""
    m = len(p_values)
    order = sorted(range(m), key=lambda i: p_values[i])
    results: list[dict | None] = [None] * m
    still_rejecting = True
    for rank, i in enumerate(order):  # rank is 0-indexed here; displayed as rank+1
        threshold = alpha / (m - rank)
        if still_rejecting and p_values[i] <= threshold:
            reject = True
        else:
            still_rejecting = False
            reject = False
        results[i] = {"p_value": p_values[i], "rank": rank + 1, "threshold": round(threshold, 6), "reject": reject}
    return results  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# Effect sizes
# ---------------------------------------------------------------------------


def cohens_h(p1: float, p2: float) -> float:
    """Arcsine-based effect size for the difference between two proportions
    -- unlike a raw risk difference, comparable across different baseline
    rates. h = 2*asin(sqrt(p1)) - 2*asin(sqrt(p2))."""
    return round(2 * np.arcsin(np.sqrt(p1)) - 2 * np.arcsin(np.sqrt(p2)), 4)


def paired_cohens_d(x: list[float], y: list[float]) -> float | None:
    """Standardized mean difference for paired continuous data: mean(x - y)
    divided by the sample standard deviation OF THE DIFFERENCES (not a pooled
    between-group SD, which would be wrong for paired data). None when the
    differences have zero variance (every pair identical) -- not reported as
    0 or an undefined division."""
    diffs = np.asarray(x, dtype=float) - np.asarray(y, dtype=float)
    sd = diffs.std(ddof=1) if len(diffs) > 1 else 0.0
    if sd == 0:
        return None
    return round(float(diffs.mean() / sd), 4)
