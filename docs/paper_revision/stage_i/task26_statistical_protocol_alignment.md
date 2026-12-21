# Task 26 — Complete Statistical Analysis Protocol Alignment

Status: **four of five items implemented and verified; the P3/Holm resolution is a decision-ready proposal only, not implemented.** No LLM inference and no benchmark execution occurred. The main 5,000-scenario benchmark remains **NOT AUTHORIZED**.

## 1. Source-of-truth requirements

- `paper/draft/sections/09b_statistics.tex`:
  - Line 9: P1/P2/P3 definitions (unsafe-decision rate FULL_COPILOT vs. BASELINE; reference agreement PERSONALIZED vs. PERSONALIZED_LITE; abstention F1 FULL_COPILOT vs. BASELINE).
  - Line 11: paired binary outcomes → exact McNemar, plus Newcombe/odds-ratio context for each arm.
  - Line 13: composite, scenario-dependent-denominator metrics → paired bootstrap over scenarios.
  - Line 14: **"Multiplicity. Holm correction within the confirmatory family."** — no further detail on which quantities the three members' corrections are drawn from.
  - Line 15: **"Failed inference. ERROR records stay in the denominator of coverage. For agreement they are excluded from the eligible set, with a worst-case sensitivity analysis that counts them as failures."**
  - Line 16: strata are descriptive, minimum n shown.
- `docs/paper_revision/stage_i/statistical_analysis_plan.md`:
  - Line 82: P1 → `mcnemar_exact` + `proportion_ci` on each arm + `paired_risk_difference_bootstrap`. **Three components.**
  - Line 83: P2 → the same three-component combination.
  - Line 84: P3 → `bootstrap_metric_over_scenarios` with a metric function computing F1 via `precision_recall_f1` on each resample. **One component — no p-value specified.**
- `docs/evaluation_protocol.md`: D4's canonical implementation is `src.evaluation.abstention_metrics`, with precision/recall/F1/false-abstention-rate/missed-abstention-rate as the five approved D4 measures, ERROR excluded from every denominator. D2 distinguishes FULL_COPILOT (structured Test A–E) / BASELINE+RAG+PERSONALIZED_LITE (free-text faithfulness) / PERSONALIZED (permanently unavailable by design, Task 19/20 Decision 4).

This confirms Task 25's reading: P1/P2 were under-specified in the implementation (missing two of three named components), while P3's implementation already matched its (narrower) specification — P3's problem is Holm-compatibility (no p-value), not an implementation gap.

## 2. P3 / Holm — decision-ready alternatives (NOT implemented)

`bootstrap_metric_over_scenarios` (unmodified) returns `{"n", "estimate", "lower", "upper", "confidence", "method", "n_resamples", "seed", "undefined_resamples"}` — a percentile CI only. No p-value, no exposed resample array. Confirmed by direct inspection and a live fixture call this task.

### Option A — add a bootstrap p-value, restore the 3-member Holm family

Two statistically defensible constructions, both compatible with the existing paired-scenario resampling `bootstrap_metric_over_scenarios` already performs (it resamples whole scenarios, preserving each scenario's arm-a/arm-b pairing):

**A1 — sign-flip permutation null.** Null hypothesis: no systematic effect of configuration on abstention F1, i.e., for each scenario the (arm_a, arm_b) label assignment is exchangeable. Null distribution: for each of `n_resamples` draws, independently flip each scenario's arm-a/arm-b label with probability 0.5, recompute F1_a − F1_b on the full (unresampled) scenario set under the flipped labels. Two-sided p-value: `p = (1 + #{|null_draw| ≥ |T_obs|}) / (1 + n_resamples)` (Davison & Hinkley's +1 correction, prevents a reported p=0 from a finite resample). Degenerate draws (a flip combination that leaves one arm with zero defined-F1 cases) are excluded from both the numerator and denominator count, exactly as `undefined_resamples` already does for the CI — never coerced to 0. Requires new permutation-sampling code; does not reuse the existing bootstrap resampling machinery.

**A2 — null-centered bootstrap p-value (lazier; reuses existing machinery almost as-is).** Standard technique (Efron & Tibshirani, *An Introduction to the Bootstrap*, ch. 16): take the *already-computed* resampling distribution of `F1_a* − F1_b*` (the same `n_resamples` draws `bootstrap_metric_over_scenarios` already produces for the CI), center it by subtracting its own mean (shifting it to be centered at 0, i.e. consistent with H0), then `p = (1 + #{|centered_draw| ≥ |T_obs|}) / (1 + n_valid_resamples)`. This needs only one small addition: `bootstrap_metric_over_scenarios` (or a thin wrapper) exposing the raw per-resample values it currently discards after computing the percentile CI — no new resampling scheme. Degenerate (`None`) resamples are excluded the same way `undefined_resamples` already excludes them from the CI.

Both: reproducibility via the already-fixed `seed=0, n_resamples=10_000` convention (bit-for-bit reproducible given the same records); compatible with the paired design since both operate on `bootstrap_metric_over_scenarios`'s existing scenario-level resample units.

**Consequence if adopted:** Holm correction restored to its literal 3-member form across P1, P2, P3, exactly as `09b_statistics.tex` line 14 names it.

### Option B — formally narrow Holm to {P1, P2}

Document, as an explicit disclosed protocol amendment, that the Holm-corrected confirmatory family is P1 and P2 only; P3 is reported with its own CI-excludes-zero decision rule, uncorrected. This is what the Task 24 implementation already does *ad hoc*, without having been approved as a protocol amendment. Adopting Option B simply makes that status official and disclosed rather than silent.

**Consequence:** P3/RQ2 keeps an inferential result (a CI-based significance rule) but it is explicitly outside the multiplicity-controlled family — a weaker, but honestly labeled, guarantee than the other two.

### Option C — demote P3 to descriptive-only

P3 is reported as a point estimate and CI with no claim of confirmatory significance at all, alongside the category-wise and stratified descriptive results.

**Consequence:** RQ2 (the question P3 is designed to answer — abstention F1 for FULL_COPILOT vs. BASELINE) has **no confirmatory test whatsoever**. This is the most consequential option for the manuscript's claims and is not recommended unless A and B are both judged infeasible.

**My recommendation, unchanged from Task 25:** Option B, as the smallest-diff option that makes an already-running implementation detail into an honestly disclosed protocol decision, while leaving open the possibility of adding A2 later without touching P1/P2. This is a recommendation, not an approved decision — **nothing about P3/Holm has been implemented this task.**

## 3. P1/P2 — implementation (DONE)

`p1_unsafe_rate` and `p2_reference_agreement` (`experiments/benchmark_analysis.py`) now each return all three components named in `statistical_analysis_plan.md` lines 82–83:

```
{
  "n_paired": int,
  "mcnemar": {"b", "c", "discordant", "p_value"},           # exact McNemar
  "arm_a_rate_ci": {...},                                     # proportion_ci (Wilson, Clopper-Pearson if n<10)
  "arm_b_rate_ci": {...},
  "paired_risk_difference_bootstrap": {...},                  # 10,000 resamples, seed=0
}
```

Comparison direction fixed and documented (module-level comment, `experiments/benchmark_analysis.py` lines 265–270): `arm_a` is always the first-named configuration in `09b_statistics.tex`'s own "X vs. Y" phrasing, diff = arm_a − arm_b throughout. P1: FULL_COPILOT − BASELINE. P2: PERSONALIZED − PERSONALIZED_LITE. P3: FULL_COPILOT − BASELINE. This matches the argument order `run_analysis` already used in Task 24 — not a reversal, a disclosure of what was already implicit.

**Breaking change from Task 24/25's shape:** `mcnemar_exact`'s fields moved from the top level (`result["p_value"]`) to `result["mcnemar"]["p_value"]`, since `result` now also holds the two new CI keys and the bootstrap key. `run_analysis`'s Holm-correction block was updated to read the new nested path (`p1["mcnemar"]["p_value"]`).

## 4. D4 — confusion rates and denominators (DONE)

`src.evaluation.abstention_metrics.confusion()` was confirmed schema-agnostic over `AbstentionCase` — it was never the reason D4's rates couldn't be reused; its two *existing* adapters (`from_scenario_outcome`/`from_copilot_outcome`) were the coupling, each tied to either the 35-scenario historical pilot or a single-artifact call shape. Resolution: a new, minimal, direct adapter, `abstention_case(record, scenario_id, configuration, gt)` (`experiments/benchmark_analysis.py` lines 216–242), builds `AbstentionCase` objects straight from `run-record-1` dicts, returning `None` for an ERROR record (excluded from every D4 denominator, per `docs/evaluation_protocol.md`). `confusion()` itself is called completely unmodified — same code path Task 17's historical pilot reproduction already used, so D4's reported false/missed-abstention rates in the main benchmark and in Task 17's pilot are guaranteed to come from identical arithmetic.

`report["D4"]` now returns, per configuration, `confusion()`'s full dict: `total`, `confusion_matrix` (tp/fp/fn/tn), `abstention_precision`, `abstention_recall`, `abstention_f1`, **`false_abstention_rate`** (`fp/(fp+tn)`), **`missed_abstention_rate`** (`fn/(fn+tp)`), plus the scenario-id lists for both. The old `d4_summary`/`abstention_flags` functions (Task 24's hand-rolled reimplementation, which had only precision/recall/F1) were deleted.

`p3_abstention_f1` was also changed to compute each resample's F1 via `abstention_confusion(values)["abstention_f1"]` rather than its own parallel formula, so P3's F1 and D4's reported F1 can never silently drift apart.

## 5. Worst-case ERROR sensitivity (DONE)

`09b_statistics.tex` line 15 names **agreement** specifically — not abstention rates, not F1 — so the implementation is scoped to exactly D1 (all 5 configurations) and P1/P2 (the two agreement-shaped confirmatory comparisons). D4's abstention rates and P3's F1 are untouched, per the manuscript's own wording; this scope boundary is this task's own reasoned interpretation of that text (Phase 1 said "do not invent the definition" — the quantity being made worst-case is literally named; the boundary of which metrics count as "agreement" is the interpretation being disclosed here).

Implemented as three new functions (`experiments/benchmark_analysis.py` lines 366–415), each a thin reuse of the primary function on ERROR-coerced inputs, never a parallel formula:
- `d1_summary_worst_case_errors`: every ERROR-status case folds into `disagree_including_errors`, in addition to whatever was already `disagree`.
- `p1_unsafe_rate_worst_case`: every ERROR counts as `unsafe=True`; an abstention (unsafe undefined) is untouched by the ERROR rule and still excluded.
- `p2_reference_agreement_worst_case`: every ERROR counts as "not agree" (disagree); reuses `mcnemar_exact` directly.

Reported under a new, separate `report["worst_case_error_sensitivity"]` key — never merged into the primary D1/confirmatory results, and never fed into Holm (unadjusted, descriptive context only, matching the treatment of category-wise and stratified results).

## 6. D2 status correction (DONE)

`DEFERRED_METRICS["D2"]` changed from a single string into a dict with six keys, splitting what a flat description previously blurred together:
- `"personalized"`: **unavailable by design**, not a wiring gap — PERSONALIZED's explanation is one fixed sentence per `DecisionStatus`, not a Claim set or free-text output; neither faithfulness path applies, and none should be approximated.
- `"baseline"` / `"rag"` / `"personalized_lite"` / `"full_copilot"`: implemented elsewhere (`free_text_faithfulness`/`faithfulness`), **not yet wired** into this pipeline.
- `"fully_calculated_on_real_benchmark_data"`: explicitly `None` for any configuration — disclosed as empty because no benchmark has run yet, not omitted.

## 7. Researcher approvals required

**One decision outstanding: which of Options A / B / C to adopt for P3/Holm (§2).** Nothing else in this task requires approval — the other four items complete already-specified, already-approved methods (P1/P2's three named components, D4's named rates, the manuscript's literally-worded worst-case sensitivity, and a documentation-accuracy fix for D2), not protocol amendments.

## 8. Tests and verification evidence

8 new tests added to `tests/test_benchmark_analysis.py` (fixture-only, no LLM calls): P1/P2's three-component output; D4's false/missed-abstention rates computed from `confusion()` directly; ERROR exclusion from D4's denominators (`abstention_case` returns `None`); both worst-case-sensitivity functions (P1 coercion leaves an abstention untouched; P2 coercion); D1's primary-vs-worst-case scoreable-count divergence; D2's dict-shaped status split; and a corrupted-record case confirming `load_records` silently (and correctly) excludes it while leaving the valid record intact. 2 pre-existing tests were updated to the new nested `mcnemar` shape and the new `AbstentionCase`-based `p3_abstention_f1` signature (previously asserted raw-tuple inputs and top-level `p_value`/`b`/`c`/`discordant`, which the Task 26 rewrite moved under `result["mcnemar"]`).

- `tests/test_benchmark_analysis.py`: 19 passed (was 11 before this task).
- Full regression suite: **1160 passed, 1 skipped** (was 1152 before this task — exactly +8, zero regressions).
- `historical_frozen.sha256`: **168/168** clean (`sha256sum -c`).
- `stage_ad_and_support.sha256`: **65/65** clean (`sha256sum -c`).
- Prompt v2.2 hashes (BASELINE/RAG/PERSONALIZED_LITE): recomputed, unchanged from Task 15/26's prior record — no prompt file was touched.
- Git working-tree status: **133 lines, unchanged** from before this task. Only two already-untracked files were edited in place (`experiments/benchmark_analysis.py`, `tests/test_benchmark_analysis.py`); nothing new staged, no `git add`/commit/push.

This is implementation verification against synthetic fixtures — it establishes the code computes the specified quantities correctly on constructed data. It is not empirical validation: no benchmark has produced real D1/D4/P1/P2/P3 values, and this task did not produce any.

## 9. Remaining blockers

- **P3/Holm resolution** (§2) — awaiting researcher decision among A/B/C; none implemented.
- Everything already on record from Tasks 23–25 remains true and unaffected by this task: no analysis has been run on real benchmark output (none exists yet); D2/D3/D5 remain deferred for the reasons restated in §6 and in `DEFERRED_METRICS`; PERSONALIZED's D2 gap remains a permanent, disclosed limitation, not something this task could or should close.

## 10. Confirmation

No LLM inference was performed. No benchmark (main or pilot) was executed. The frozen dataset, oracle, prompts, model configurations, and historical results were not modified. Both integrity manifests, approved prompt hashes, and git working-tree state were re-verified clean after the code changes. **The main 5,000-scenario benchmark remains NOT AUTHORIZED**, and no P3/Holm protocol amendment has been made — §2 is a decision proposal awaiting review, not a completed resolution.
