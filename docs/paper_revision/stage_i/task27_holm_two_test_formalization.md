# Task 27 — Formalize the Two-Test Holm Correction and Align the Research Protocol

Status: **complete.** Implements the researcher's approved Option B from Task 26: the Holm-corrected confirmatory family is exactly {P1, P2}; P3 retains its paired bootstrap estimate and 95% CI, reported but not Holm-adjusted. No LLM inference and no benchmark execution occurred. The main 5,000-scenario benchmark remains **NOT AUTHORIZED**.

## 1. What changed, and what didn't

The *computation* in `experiments/benchmark_analysis.py::run_analysis` already submitted only `[p1_p_value, p2_p_value]` to `holm_correction` since Task 24 — Task 26's audit confirmed this was ad hoc, not an approved protocol decision. This task does three things:

1. Makes the already-correct 2-member Holm scope an **approved, disclosed** decision rather than an undocumented implementation detail — updating code comments/docstrings/the runtime note to say so, not changing the arithmetic.
2. Updates the protocol documents (`statistical_analysis_plan.md`, `revised_manuscript_outline.md`, `task14b_researcher_decision_register.md`) so they no longer say "exactly P1, P2, P3" for Holm's scope.
3. Adds tests that pin the 2-member scope and P3's exclusion down as explicit, checked behavior, not an emergent side-effect of how the code happens to call `holm_correction`.

**No new bootstrap hypothesis test was introduced for P3** (Option A, explicitly not adopted, per the approved decision). `src/evaluation/statistics.py::holm_correction` itself was not touched — it remains generic over however many p-values a caller submits; the 2-member scope lives entirely in what `run_analysis` passes it.

## 2. Files changed

- `experiments/benchmark_analysis.py`: updated the `run_analysis` confirmatory block's inline comment and `holm_correction_note` string, and `p3_abstention_f1`'s docstring, from "pending researcher approval" to "approved, Task 27, Option B" language. No change to any numerator, denominator, resampling scheme, seed, or McNemar/bootstrap call — confirmed below in §5.
- `tests/test_benchmark_analysis.py`: renamed one pre-existing test for clarity (no behavior change — `test_holm_correction_scope_stays_at_three_members_when_applicable` → `test_holm_correction_function_itself_is_unchanged_and_generic`, since its old name described the *pipeline's* scope, not this generic function's own behavior, and that description is now wrong for the pipeline). Added 2 new tests (§4).
- `docs/paper_revision/stage_i/statistical_analysis_plan.md`: §2's Multiplicity row now notes the approved 2-member departure; §7's P3 bullet notes it carries no p-value and is not Holm-adjusted; §10's closing sentence is corrected to flag that its "exactly P1, P2, P3" statement is superseded; new §11 added with the full decision record.
- `docs/paper_revision/revised_manuscript_outline.md`: §15's Multiplicity bullet rewritten to state the 2-member Holm family and P3's separate, unadjusted status.
- `docs/paper_revision/stage_i/task14b_researcher_decision_register.md`: new "Addendum (Stage I, Task 27)" section recording decision 12 (Option B approved), following the existing Task 22 addendum's format.
- `docs/paper_revision/stage_i/task27_holm_two_test_formalization.md` (this file): new.

Nothing in `src/`, `configs/`, `data/`, the oracle, or any frozen/manifest-covered path was touched.

## 3. Why P1/P2 only, and why P3 is reported separately (as required to be explicit)

- **Why the Holm family is {P1, P2}:** both are paired binary comparisons evaluated by `mcnemar_exact`, which produces an actual p-value — the only quantity `holm_correction` operates on. `09b_statistics.tex` names a 3-member family but does not specify what P3 contributes to it; P3's specified method (`bootstrap_metric_over_scenarios`, a paired bootstrap over scenarios) returns a point estimate and a percentile CI, never a p-value (confirmed directly in Task 25 and re-confirmed via live fixture calls in Task 26/27). A function that returns no p-value cannot be fed into a p-value-based correction procedure without inventing a new p-value construction — which Option A would have required and which this decision explicitly declines.
- **Why P3 is reported separately:** P3 answers a pre-declared primary outcome (RQ2, abstention F1) and is not demoted to a merely descriptive/exploratory result (Option C was not adopted) — it is still part of `report["confirmatory"]`, alongside P1 and P2. But because it carries no p-value, it cannot share Holm's family-wise error-rate guarantee with P1/P2, and must not be presented as if it did.
- **The distinction between adjusted and unadjusted results, stated plainly:** P1 and P2's significance claims, if any, are protected against the multiple-comparisons problem across those two tests (Holm step-down, controlling family-wise error at α=0.05 across exactly these two hypotheses). P3's significance claim, if any, rests solely on whether its 95% CI excludes the null value (zero F1 difference) — an unadjusted, single-test guarantee, weaker than P1/P2's. The runtime `holm_correction_note` field and every updated document now state this explicitly rather than leaving a reader to infer it from P3's absence in `holm_on_p1_p2`.

## 4. Tests added/updated

- `test_holm_correction_function_itself_is_unchanged_and_generic` (renamed, same body): confirms `holm_correction` itself is untouched and still works correctly on a generic 3-p-value input — demonstrates the 2-member scope is the caller's choice, not a change to this function.
- `test_run_analysis_submits_exactly_p1_and_p2_to_holm_never_p3` (new): runs the full pipeline on a complete dry-run fixture and asserts (a) `P3_abstention_f1` has no `p_value` key, (b) `holm_on_p1_p2`, when not `None`, has exactly 2 entries, and (c) the runtime note mentions both "Holm" and "P3" and states P3 is not Holm-adjusted/is unadjusted.
- `test_holm_on_p1_p2_is_none_when_either_mcnemar_p_value_is_missing` (new): constructs a fully-concordant P1 input (`mcnemar_exact`'s `p_value` is `None` when there are zero discordant pairs) and confirms `holm_correction` raises `TypeError` if a caller passed that `None` through directly — demonstrating why `run_analysis`'s existing `if p1_p_value is None or p2_p_value is None` guard (unchanged this task) is necessary, not decorative.

No test asserts anything about P1/P2/P3's actual numeric outputs changing, because nothing about their computation changed — the pre-existing fixture tests (`test_p1_unsafe_rate_matches_hand_computed_mcnemar`, `test_p1_and_p2_report_all_three_specified_components`, `test_p3_abstention_f1_bootstrap_is_zero_when_both_sides_identical`, `test_complete_fixture_run_passes_through_the_full_analysis_pipeline`) continue to pass unmodified and serve as the "no accidental change to P1/P2/P3 calculations" regression check.

- `tests/test_benchmark_analysis.py`: **19 of 19 passed** (17 before this task's 2 additions).
- Full regression suite: **1162 passed, 1 skipped** (was 1160 before this task — exactly +2, zero regressions).

## 5. Consistency between implementation and documentation

Checked directly, not assumed:
- `run_analysis`'s `holm_correction_note` string, `statistical_analysis_plan.md` §11, `revised_manuscript_outline.md` §15, and `task14b_researcher_decision_register.md`'s new addendum all state the same thing in the same terms: Holm family = {P1, P2}; P3 reported with its own unadjusted CI; Option B approved, A/C not adopted. No document contradicts another on this point as of this task.
- `holm_correction([p1_p_value, p2_p_value])`'s call site (`experiments/benchmark_analysis.py`, inside `run_analysis`) is unchanged byte-for-byte from Task 26 except for the comment text immediately above and the `holm_correction_note` string's wording — confirmed via the diff produced by this task's edits, not by re-deriving the arithmetic from scratch.
- `p1_unsafe_rate`, `p2_reference_agreement`, `p3_abstention_f1`, `d1_summary`, `abstention_case`, and the three worst-case-sensitivity functions were not touched at all this task (only `p3_abstention_f1`'s docstring changed, not its body).

## 6. Verification

- `tests/test_benchmark_analysis.py`: 19/19 passed.
- Full regression suite: **1162 passed, 1 skipped** (+2 from Task 26's 1160, zero regressions).
- `historical_frozen.sha256`: **168/168** clean (`sha256sum -c`).
- `stage_ad_and_support.sha256`: **65/65** clean (`sha256sum -c`).
- Prompt v2.2 hashes (BASELINE/RAG/PERSONALIZED_LITE): recomputed, byte-identical to every prior record — no prompt file was read or touched by this task.
- Git working-tree status: **133 lines, unchanged** from before this task. The files this task modified (`experiments/benchmark_analysis.py`, `tests/test_benchmark_analysis.py`, and the three doc files) were already untracked or already inside an already-untracked directory; nothing new was staged, and no `git add`, `git commit`, `git push`, `git reset`, or `git checkout` was run.

## 7. Confirmation

No LLM inference was performed. No benchmark (main or pilot) was executed or authorized. The frozen dataset, oracle, prompts, and model configurations were not modified. P1, P2, and P3's calculations are unchanged and consistent with the approved protocol: P1 and P2 continue to produce the three components `statistical_analysis_plan.md` specifies (McNemar, each arm's Wilson/Clopper-Pearson CI, paired risk-difference bootstrap) and are the only two members Holm-corrected; P3 continues to produce its paired bootstrap point estimate and 95% CI, reported as a confirmatory result but explicitly and consistently (across code and all four updated documents) excluded from the Holm-adjusted claim. **The main 5,000-scenario benchmark remains NOT AUTHORIZED.**
