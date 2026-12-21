# Statistical Analysis and Uncertainty Framework

Implementation-facing companion to `paper/draft/sections/09b_statistics.tex`
(the manuscript's own pre-specified plan, written for reviewers). This
document does not restate that plan's rationale; it maps every planned
analysis to the exact function in `src/evaluation/statistics.py` that
computes it, records where this implementation had to make an explicit,
disclosed choice the manuscript's prose did not pin down to a formula, and
states plainly what using this framework does and does not establish.

No new model calls, benchmark runs, or prompt changes were made to produce
this document or the module it describes. No frozen artifact or manifest was
touched.

## 1. Step 1 audit — existing metrics and their applicability

| Metric | Implemented where | Applicable to |
|---|---|---|
| Decision / reference agreement (D1) | `src/evaluation/metrics.py::overall_metrics` | BASELINE (executed); RAG/PERSONALIZED/PERSONALIZED_LITE/FULL_COPILOT (code exists, never run) |
| Abstention precision/recall/F1 | **Not implemented as reusable code before this task** — only ever hard-coded into one plot title string (`paper/draft/scripts/generate_revision_figures.py:183`). This task adds `src/evaluation/statistics.py::confusion_counts` + `precision_recall_f1`, generic over any binary positive-class definition | Any configuration with a defined abstain/decide outcome |
| Constraint violations | `src/evaluation/metrics.py::overall_metrics` (`constraint_violation`) | BASELINE (via the classifier-mapped subset only); PERSONALIZED/FULL_COPILOT have their own, richer hard-constraint trace (`src/decision_engine/hard_constraints.py`) not yet wired into this metric |
| Retrieval metrics (precision@K, recall@K, MRR, nDCG) | **Not implemented anywhere** (confirmed: `docs/paper_revision/audits/comprehensive_implementation_status.md`). Formulas specified in `09b_statistics.tex` section 2, "need relevance judgements that do not yet exist" | RAG, PERSONALIZED, FULL_COPILOT in principle; **reported here as NOT_MEASURED, never as zero** (see section 3) |
| Personalization (D3) | `src/evaluation/personalization.py` (built in the prior task this session) | PERSONALIZED, PERSONALIZED_LITE, FULL_COPILOT; **NOT_APPLICABLE to BASELINE/RAG** (no profile access) |
| Explanation faithfulness (D2) | `src/evaluation/faithfulness.py` | Eligible only where a structured audit record exists (currently FULL_COPILOT only); **NOT_MEASURED for BASELINE/RAG/PERSONALIZED_LITE/PERSONALIZED**, never zero |
| Latency / computational overhead | **Not implemented anywhere** — no timing instrumentation found in `src/pipeline/copilot.py`, `src/agents/_runtime.py`, or any experiment harness | All configurations, once instrumented; currently NOT_MEASURED everywhere |
| D1–D5 | D1 (`metrics.py`), D2 (`faithfulness.py`), D3 (`personalization.py`), D4 (abstention P/R/F1, this task), D5 (governance beyond constraint checks: not implemented) | See `docs/paper_revision/audits/comprehensive_implementation_status.md` for the full matrix; nothing here changes that matrix except adding abstention P/R/F1's reusable implementation |

**"Do not treat unavailable metrics as zero" is enforced structurally, not just by convention:** every function in `statistics.py` that can be undefined (zero/empty denominator, no discordant pairs, all-zero differences, every resample undefined) returns `None` for the relevant field, never `0` or `1` — checked explicitly in `tests/test_statistics.py` for every such function.

## 2. Step 2 — the statistical plan, and where this implementation follows or departs from `09b_statistics.tex`

| Need (09b_statistics.tex) | Method specified | Function implementing it | Departure, if any |
|---|---|---|---|
| CI for a single proportion | Wilson 95%; Clopper-Pearson sensitivity check when n<10 | `wilson_interval`, `clopper_pearson_interval`, `proportion_ci` (auto-includes the sensitivity check) | None |
| Paired binary outcomes (2 configs) | Exact McNemar test | `mcnemar_exact` (wraps `scipy.stats.binomtest` on discordant pairs) | None |
| Paired risk difference CI | Newcombe (score-based) interval | `paired_risk_difference_bootstrap` | **Departure, disclosed**: see section 5 |
| Discordant-pair odds ratio | Named, no CI method specified | `discordant_pair_odds_ratio` | Point estimate only; no CI (see section 5) |
| >2 configs, paired binary | Cochran's Q before pairwise McNemar | `cochrans_q` | None |
| Continuous/ratio paired outcomes | Paired Wilcoxon signed-rank, or paired bootstrap of the mean difference (10,000 resamples, fixed seed) | `paired_wilcoxon`, `paired_bootstrap_mean_difference` | None — both implemented, as alternatives, exactly as specified |
| Composite, scenario-dependent-denominator metrics (precision/recall/F1/agreement) | Paired bootstrap over scenarios, recomputing the metric per resample | `bootstrap_metric_over_scenarios` | None |
| Multiplicity | Holm correction within the confirmatory family | `holm_correction` | **Departure, approved (Stage I, Task 27)**: the family submitted to `holm_correction` is P1 and P2 only — see section 10, item 12 |
| Failed inference / errors | Stay in coverage denominator; excluded from the eligible set for agreement, with a worst-case sensitivity analysis counting them as failures | `sensitivity_bracket` (packages an already-computed optimistic/pessimistic pair; does not itself decide which records are "errors" — that classification is config/metric-specific and supplied by the caller) | None in method; the module provides the packaging, not the error-classification logic itself, since "what counts as a failed inference" differs by configuration |
| Repeated model calls | Scenario-level summary for confirmatory tests; repeat variability reported descriptively | `scenario_level_summary`, `repeat_variability_summary` | None |

## 3. Metric applicability — explicit NOT_APPLICABLE / NOT_MEASURED / UNDEFINED

Per the task's explicit requirement (Step 5.2), every metric below is tagged with one of these three labels and a reason whenever it cannot be reported as a number, rather than a silent zero:

| Label | Meaning | Example from this project |
|---|---|---|
| `NOT_APPLICABLE` | The configuration is structurally excluded from this metric by design | D3 (personalization) for BASELINE/RAG — no profile access at all, per `paper/draft/sections/09_evaluation.tex`'s own configuration matrix |
| `NOT_MEASURED` | The metric is implemented and applicable in principle, but has not been computed on real data yet | Retrieval precision@K/recall@K/MRR/nDCG for RAG — no relevance judgements exist yet; D2 faithfulness for anything but FULL_COPILOT — no structured audit record exists for the other four configurations |
| `UNDEFINED` | The metric's own formula has a zero or otherwise ill-posed denominator for the specific data at hand | Abstention precision when a configuration never abstains (TP+FP=0); `bootstrap_metric_over_scenarios` on zero scenarios |

`statistics.py`'s functions all surface `UNDEFINED` cases via `None` fields, as described above. `NOT_APPLICABLE` and `NOT_MEASURED` are properties of *which metric was asked for*, not of any particular function's output — this module does not (and should not) silently infer "not applicable" from a missing argument; a caller reporting results for a configuration is responsible for tagging a metric `NOT_APPLICABLE`/`NOT_MEASURED` explicitly rather than calling a `statistics.py` function with fabricated zero inputs. `docs/evaluation_protocol.md`'s own per-dimension eligibility notes (D2 "Eligibility," D3 requiring profile access) are the authoritative source for which label applies to which configuration/metric pair.

## 4. Model-based vs. deterministic configurations

| Configuration | Decision mechanism | Repeats per scenario needed for a meaningful run-to-run variability measure |
|---|---|---|
| BASELINE, RAG, PERSONALIZED_LITE | LLM call (`src/agents/_llm_agent.py`), temperature-dependent | >1 (project convention: 5, per `experiments/prompt_dev_round.py`) |
| PERSONALIZED, FULL_COPILOT | Deterministic rule code (`src/decision_engine/scoring.py`+`ranking.py`, no LLM call) | Exactly 1 — a second "repeat" would be byte-identical by construction |

This module does not pool these two kinds of repeats as though they were the same source of randomness: `scenario_level_summary` collapses either kind of repeat set (length 1 or length 5) into one scenario-level outcome by majority vote, which is what makes a deterministic configuration's single run and a model-based configuration's five runs *comparable at the scenario level* in a confirmatory paired test — comparability requires reducing both to the same unit (one outcome per scenario), not requiring both to have the same repeat count. `repeat_variability_summary`, run on a deterministic configuration's repeats, will report `fully_consistent_rate: 1.0` and `tie_count: 0` for every scenario — this is the correct descriptive signal ("this configuration has no run-to-run variability"), not a bug or a placeholder. Nothing in this module computes a CI or test statistic from repeat-to-repeat variation as if it were scenario-to-scenario variation.

## 5. Disclosed departures from the manuscript's named methods

**Newcombe's paired-risk-difference interval was not implemented as a closed form.** `09b_statistics.tex` names it for the paired binary case. Newcombe's 1998 method combines Wilson intervals for the two individual proportions with a sample-correlation (phi) correction term; this task attempted to verify the exact formula and a numerical worked example against the original paper (fetched via its PDF), but the PDF's text was not machine-extractable in this environment (compressed font streams, no OCR tooling available), and no other source found in the time available gave the complete formula with a worked example to test against. Rather than ship an unverified closed-form in a module whose stated purpose is statistical integrity, `paired_risk_difference_bootstrap` computes the same quantity (the paired risk difference and its CI) via a seeded, scenario-pair bootstrap instead — mechanically simple to verify (checked for determinism and correct behavior on empty/mismatched input in `tests/test_statistics.py`), and the same resampling principle `09b_statistics.tex` already specifies for composite scenario-dependent metrics. **This is a disclosed substitution for one specific named method, not a silent deviation from the plan; if an exact Newcombe interval is later required (e.g. to match a reviewer's specific request), it should be implemented from the primary source with a verified worked example, not from memory.**

**No confidence interval for the discordant-pair odds ratio.** `09b_statistics.tex` names this quantity without specifying a CI method. `discordant_pair_odds_ratio` reports the point estimate (`b/c`) only. A Woolf-type log-odds interval would need an explicit zero-cell correction (common choices: add 0.5 to each cell, or report undefined) that was not specified anywhere in this project's existing documents; adding one would be inventing a convention rather than implementing a stated one, so it was left out and flagged here instead.

## 6. What this framework does, and does NOT, establish

- **Does**: provide correctly-implemented, deterministic, reusable statistical machinery, validated two ways — (a) exact reproduction of the manuscript's own already-published historical-pilot numbers (`tests/test_statistics.py`, section 1 of that file; see also section 7 below for one discrepancy this reproduction surfaced), and (b) synthetic-fixture tests of every function's pairing, denominator, reproducibility, and small/empty-data behavior.
- **Does NOT**: establish that any configuration performs better or worse than any other. Every paired-comparison function (`mcnemar_exact`, `cochrans_q`, `paired_wilcoxon`, `paired_bootstrap_mean_difference`, `paired_risk_difference_bootstrap`) has been exercised only on synthetic fixtures in this task, because only BASELINE has executed benchmark scenarios — there is no second configuration's real data to pair against yet. A passing unit test in `tests/test_statistics.py` is evidence this module computes its stated formula correctly; it is not evidence about Financial Copilot performance.
- **Does NOT** run or approve running the main benchmark. This document and module exist so that confirmatory analysis is **ready** once Phase 6/7 of `docs/paper_revision/audits/recommended_execution_roadmap.md` produce real cross-configuration data — they do not shortcut those phases.

## 7. Pre-specification (carried over from the manuscript, not re-decided here)

Primary outcomes (`09b_statistics.tex`), restated for traceability to this module's functions:

- **P1** — unsafe-decision rate, FULL_COPILOT vs. BASELINE → `mcnemar_exact` + `proportion_ci` on each arm + `paired_risk_difference_bootstrap`.
- **P2** — reference agreement, PERSONALIZED vs. PERSONALIZED_LITE → same combination.
- **P3** — abstention F1 against the reference policy, FULL_COPILOT vs. BASELINE → `bootstrap_metric_over_scenarios` with a metric function computing F1 (via `abstention_metrics.confusion`) on each resample. Reports a point estimate and a 95% percentile CI only — no p-value, so it is not Holm-adjusted (see section 10, item 12).

All three remain **unanswerable today**: P1-P3 each require at least one non-BASELINE configuration's executed benchmark data, which does not exist. Confidence level (95%) and the secondary/exploratory split are unchanged from `09b_statistics.tex`. The Holm correction's scope is **not** unchanged from the manuscript's literal 3-member phrasing: it is approved (Task 27) to cover P1 and P2 only — see section 10, item 12 — this document's statement here supersedes the manuscript prose's implication of a 3-member Holm family pending that section's reconciliation into the manuscript itself.

## 8. One finding from validating against the manuscript's posted numbers

Reproducing `09b_statistics.tex`'s post-hoc table exactly (via `tests/test_statistics.py`) matched every posted interval except one: "Constraint violation among mapped decisions," 1/5, posted as `0.036--0.625`. The exact Wilson upper bound for 1/5 is `0.624465...`, which rounds to `0.624` under any standard rounding rule (the fourth decimal is 4, not ≥5) — this appears to be a minor transcription slip in the manuscript's posted value. Flagged here for the manuscript-reconciliation phase; not corrected in this task (manuscript edits are out of scope).

## 9. Limitations and assumptions

- Wilcoxon's signed-rank test assumes the distribution of paired differences is symmetric about its median under the null; it does not require normality, but a strongly skewed difference distribution would still violate its assumption — `paired_wilcoxon` does not check this automatically, and a caller should inspect the distribution before trusting its p-value, per the task's instruction not to apply a test whose assumptions are not met.
- All bootstrap functions use `numpy.random.default_rng(seed)`, a fixed, documented PRNG — reproducible across machines for a given numpy version, but not guaranteed bit-identical across arbitrarily different numpy versions' internal bit generators (both this environment's `numpy>=1.26` pin and the fixed seed are recorded in every bootstrap result's `seed` field for exactly this reason).
- `holm_correction` controls the family-wise error rate for the hypotheses actually submitted to it; it says nothing about hypotheses tested informally outside this function (e.g. ad hoc post hoc subgroup comparisons), which `09b_statistics.tex` already separately forbids ("Forbidden inferences... no claim from post hoc subgroup p-values") — this module provides no enforcement against that misuse beyond documenting it.
- `cochrans_q`'s reduction-to-McNemar-at-k=2 cross-check (`tests/test_statistics.py`) confirms internal consistency between the two formulas as implemented here; it is not an external validation against a published numerical example (see section 5's parallel caveat for the Newcombe substitution).
- Every function operates on whatever list it is given; none of them re-derives pairing from raw benchmark files. A caller is responsible for ensuring two lists passed to a "paired" function actually correspond to the *same scenario IDs in the same order* — `src/evaluation/statistics.py` has no awareness of scenario identifiers at all (by design, to stay reusable across configurations and metrics), so this check belongs at the call site, which should verify matching scenario-ID sets and report the number of valid vs. excluded pairs explicitly before calling into this module, per the task's Step 5.4 requirement. No such call site exists yet, because no second configuration's data exists yet to build one against.

## 10. Stage I, Task 22 — closing three ambiguities Task 21 flagged

`docs/paper_revision/stage_i/task21_final_protocol_consistency_and_regression_closure.md`
§5 mapped every D1–D5 metric to a test/CI but flagged three items the
approved plan (this document and `09b_statistics.tex`) did not resolve.
The researcher has now decided all three; none changes P1–P3 or the
confirmatory family's membership. (The Holm correction's scope stated
here, "exactly P1, P2, P3," was true at the time of this decision and is
**superseded by section 11 below** — Task 27 narrowed it to P1, P2 only.):

1. **Category-wise (five scenario-category) results**: descriptive/
   exploratory only. Not a second confirmatory family; no
   multiple-comparison correction of its own.
2. **D5 decision reproducibility**: reported with a Wilson 95% CI, as a
   secondary/descriptive metric. Not part of the confirmatory family and
   not a between-configuration comparison, so no paired test applies to
   it regardless — the decision settles only whether the single rate
   itself carries an interval (yes).
3. **Information-sufficiency stratified analysis (Task 5B)**: within each
   stratum, reuses the exact same test-selection rules as the
   unstratified comparison it re-runs (paired binary → exact McNemar;
   composite metric → paired bootstrap, 10,000 resamples) rather than any
   different method. Remains secondary/exploratory with unadjusted
   intervals, unchanged from Task 14 §6's existing classification.

Recorded identically in `docs/paper_revision/revised_manuscript_outline.md`
§15 and in the researcher decision register's addendum
(`task14b_researcher_decision_register.md`). No new test, threshold, or
comparison was introduced -- each decision assigns an already-implemented
method (Wilson CI, exact McNemar, paired bootstrap) to a metric that
previously had none specified, or confirms "descriptive, no correction" for
a reporting cut that was already going to be produced.

## 11. Stage I, Task 27 — the Holm correction family is P1 and P2 only

`09b_statistics.tex`'s "Holm correction within the confirmatory family"
names a 3-member family (P1, P2, P3) but does not specify what quantity
of P3's each of its members contributes to that correction.
`bootstrap_metric_over_scenarios` (P3's method, section 2) returns a
point estimate and a percentile confidence interval, never a p-value --
confirmed by direct inspection and a live call in Task 25
(`docs/paper_revision/stage_i/task25_p3_statistical_resolution_audit.md`).
`holm_correction` operates on p-values; P3 therefore cannot literally
enter it as specified.

Task 26 presented three options without implementing any (full detail in
`docs/paper_revision/stage_i/task26_statistical_protocol_alignment.md`
§2): (A) add a new bootstrap-based p-value for P3 and restore the literal
3-member family; (B) formally narrow the Holm-corrected family to {P1,
P2}, leaving P3 reported with its own unadjusted CI; (C) demote P3 to a
descriptive-only result with no confirmatory claim.

**Decision (Task 27, approved): Option B.** The Holm-corrected
confirmatory family is exactly {P1, P2}. P3 retains its paired bootstrap
point estimate and 95% CI, reported as part of the confirmatory results
(it answers a pre-declared primary outcome, RQ2), but **is not
Holm-adjusted and must never be described as a Holm-adjusted confirmatory
finding** -- its significance, if claimed at all, rests on its CI
excluding zero, not on an adjusted p-value. No new bootstrap hypothesis
test was introduced for P3; Option A is not adopted. This supersedes
section 7's and section 10's "exactly P1, P2, P3" Holm-scope statements,
both of which were accurate when written and are retained above for
traceability rather than silently edited.

`src/evaluation/statistics.py::holm_correction` itself is unchanged and
remains generic over however many p-values a caller submits to it --
the 2-member scope is a property of what `experiments/benchmark_analysis.py`
submits to it (`[p1_p_value, p2_p_value]`), not a change to the function's
own signature or behavior.

Recorded identically in `docs/paper_revision/revised_manuscript_outline.md`
§15 and in the researcher decision register's addendum
(`task14b_researcher_decision_register.md`, item 12).
