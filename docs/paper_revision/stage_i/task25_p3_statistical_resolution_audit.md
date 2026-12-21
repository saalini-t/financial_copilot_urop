# Task 25 — P3 Statistical Protocol Resolution Audit

Read-only. No benchmark execution, no inference, no change to any frozen
artifact, no implementation of a workaround, no `git add`/commit/push.
Every file this task touches is listed in §8; the only new file is this
report.

## 1. Frozen protocol requirements (Phase 1)

Read directly, not from a prior summary: `paper/draft/sections/
09b_statistics.tex`, `docs/paper_revision/stage_i/
statistical_analysis_plan.md`, `docs/paper_revision/stage_i/
task14_evaluation_protocol_finalization.md`, `docs/paper_revision/stage_i/
task22_final_statistical_protocol_freeze.md`, `docs/evaluation_protocol.md`.

**P1/P2/P3 (09b_statistics.tex line 9, unchanged since Task 14/22):**
- P1 — unsafe-decision rate, FULL_COPILOT vs. BASELINE.
- P2 — reference agreement, PERSONALIZED vs. PERSONALIZED_LITE.
- P3 — abstention F1 against the reference policy, FULL_COPILOT vs. BASELINE.

**Method specified per outcome type (09b_statistics.tex lines 11–13,
restated with the exact function names in `statistical_analysis_plan.md`
lines 82–84):**
- Line 11, "paired binary outcomes": exact McNemar + the paired risk
  difference (Newcombe interval, disclosed as a bootstrap substitution,
  `paired_risk_difference_bootstrap`) + the discordant-pair odds ratio.
  The plan's own P1/P2 lines name the combination explicitly: *"P1 ...
  → `mcnemar_exact` + `proportion_ci` on each arm + `paired_risk_difference_
  bootstrap`"*; *"P2 ... → same combination."*
- Line 13, "composite metrics with scenario-dependent denominators"
  (precision, recall, F1, agreement over eligible scenarios): a paired
  bootstrap over scenarios, recomputing the metric per resample. The
  plan's P3 line: *"P3 ... → `bootstrap_metric_over_scenarios` with a
  metric function computing F1 ... on each resample."* No per-arm CI or
  risk-difference component is named for P3 — the plan specifies a
  narrower method set for P3 than for P1/P2, as written.

**Multiplicity (09b_statistics.tex line 14, verbatim):** *"Holm correction
within the confirmatory family."* Task 14/22 both restate this as "this
3-member confirmatory family" and confirm (by direct grep, re-confirmed
this task) that no document narrows it to 2 members or otherwise amends
it. **No document — manuscript, plan, or any Task 14/20/21/22 report —
specifies how to obtain a p-value, or otherwise fold a bootstrap-CI
result, into the same Holm step-down procedure as P1/P2's McNemar
p-values.** The frozen text declares a 3-member Holm family while naming,
for one of its three members, a method that structurally does not produce
what Holm's step-down procedure takes as input. This is a gap in the
original approved protocol itself, not an implementation error introduced
afterward — confirmed by reading the primary sources directly, not by
inference from a summary.

**Failed inference (09b_statistics.tex line 15, verbatim):** *"ERROR
records stay in the denominator of coverage. For agreement they are
excluded from the eligible set, with a worst-case sensitivity analysis
that counts them as failures."* This worst-case sensitivity variant is a
second, explicit requirement independent of the P3/Holm issue — see §6.

## 2. What Task 24 actually computes (re-read fresh from
`experiments/benchmark_analysis.py`, not from the Task 24 report's prose)

- `p1_unsafe_rate`/`p2_reference_agreement` (lines 237–261): **only**
  `mcnemar_exact(b, c)` plus `n_paired`. Confirmed empirically this task
  (fixture call, see §3): their returned keys are exactly `{"n_paired",
  "b", "c", "discordant", "p_value"}`. Neither `proportion_ci` on each arm
  nor `paired_risk_difference_bootstrap` is called anywhere in either
  function.
- `p3_abstention_f1` (lines 264–288): `bootstrap_metric_over_scenarios`
  with a metric function computing the F1 *difference* via
  `precision_recall_f1` on each resample — this matches the plan's P3
  line exactly, component for component.
- `run_analysis` (lines 352–377): computes Holm correction over
  `[p1["p_value"], p2["p_value"]]` only, explicitly skipping P3, with an
  inline comment and a `holm_correction_note` string stating the
  omission and the reason, and marking it "flagged here for researcher
  decision rather than invented" (lines 355–376). This is an honest
  disclosure of a deviation, not a silent one — but it is still a
  deviation from the frozen text's literal "3-member... Holm correction,"
  made unilaterally by the Task 24 implementation rather than by
  researcher decision, which is exactly what this task was opened to
  review.

## 3. Exact nature of the P3/Holm inconsistency (Phase 2)

Verified this task by calling the actual functions on a small synthetic
fixture (not inferred from reading code alone):

```
P1 keys: ['b', 'c', 'discordant', 'n_paired', 'p_value']
P2 keys: ['b', 'c', 'discordant', 'n_paired', 'p_value']
P3 keys: ['confidence', 'estimate', 'lower', 'method', 'n', 'n_resamples',
          'seed', 'undefined_resamples', 'upper']
P3 has p_value key: False
P3 has raw distribution key: False
```

Answering Phase 2's specific questions directly:
- **Does P3 produce a confidence interval only?** Yes — `estimate`
  (observed F1 difference), `lower`/`upper` (percentile bootstrap bounds).
- **Does it produce a bootstrap distribution?** No.
  `bootstrap_metric_over_scenarios` (`src/evaluation/statistics.py:301–344`)
  computes `values` (the per-resample metric differences) internally to
  take a quantile, then discards it — the function's return dict never
  exposes the raw resampled values to a caller.
- **Does it produce a valid two-sided p-value?** No. Nothing in
  `bootstrap_metric_over_scenarios` or `p3_abstention_f1` computes one. A
  bootstrap p-value *could* be derived from the resampled differences
  (e.g. `2 * min(P(diff <= 0), P(diff >= 0))`, capped at 1), but this
  would require either exposing the raw `values` array from
  `bootstrap_metric_over_scenarios` or reimplementing the resampling loop
  elsewhere — a code change to shared statistics code, out of this
  audit's scope and not performed here.
- **Any other inferential quantity?** `undefined_resamples` (a count of
  resamples where the metric was undefined) and the fixed `seed` are
  reported for reproducibility, but neither is an inferential
  significance quantity.

**A bootstrap CI and a p-value are not interchangeable here, and this
audit does not treat them as such.** "The CI excludes zero" is a valid,
commonly-used significance decision rule at a fixed confidence level, but
it is binary (reject/do not reject at that one level) and carries no
continuous p-value that Holm's step-down procedure (which ranks
hypotheses by p-value and tests each against a shrinking threshold,
`src/evaluation/statistics.py:412–434`) can consume. Folding a CI-based
decision into the same step-down ranking as two actual p-values is not
mathematically defined by anything in `holm_correction`'s own
implementation or in any frozen document — it would need a new, separately
specified and justified procedure (e.g., treating "CI excludes zero" as
equivalent to "p ≤ 0.05" for ranking purposes, which is not how Holm's
actual rank-dependent thresholds work, since they depend on each
hypothesis's exact p-value, not just a reject/accept flag).

**Conclusion of Phase 2:** the implemented P1/P2 methods can support the
frozen Holm procedure; the implemented P3 method, exactly as specified in
the approved plan, cannot — not because of an implementation bug, but
because the plan itself names a CI-producing method for P3 while also
declaring a p-value-consuming correction across all three. Task 24's
response (compute Holm over P1/P2 only, disclose P3's exclusion in a
note) is a reasonable stopgap but is, strictly, an undocumented narrowing
of the frozen 3-member family that no researcher decision has yet
approved.

## 4. Statistically defensible alternatives (Phase 3)

Presented for researcher decision; none is selected or implemented here.

### Option A — Retain the original 3-member Holm family; add the missing P3 p-value method

Define a two-sided bootstrap p-value for P3 (e.g., the proportion-based
formula above), computed from the same resampling already specified for
P3 in the plan, and feed all three p-values (McNemar ×2, bootstrap ×1)
into `holm_correction` as originally written.
- **Requires:** a small, disclosed addition to the statistical plan (a
  bootstrap p-value formula is not currently named anywhere) and a code
  change to `bootstrap_metric_over_scenarios` or a new sibling function
  that also returns it — both out of this audit's scope, pending approval.
- **Consequence for confirmatory inference:** preserves the literal
  "3-member Holm family" as written; all three P1–P3 tests remain jointly
  family-wise-error-controlled. The new method needs the same kind of
  explicit disclosure the Newcombe-to-bootstrap substitution already
  received (`statistical_analysis_plan.md` §5), since it is a new
  inferential method not named in `09b_statistics.tex`.
- **Consequence for the protocol:** a genuine (small) protocol amendment,
  since it adds a method the manuscript does not currently specify.

### Option B — Formal amendment: narrow Holm's scope to {P1, P2}; P3 decided by its own CI rule, reported alongside but outside the step-down family

Explicitly redefine "Holm correction within the confirmatory family" to
mean Holm applied to P1 and P2 only; P3 is reported with its bootstrap CI
and its own, separately-stated significance rule (CI excludes zero), with
no joint correction linking it to P1/P2. This formalizes what Task 24's
implementation already does ad hoc, as an approved decision rather than
an unreviewed implementation choice.
- **Requires:** an explicit protocol amendment recorded in the researcher
  decision register and the manuscript/plan text, stating the 3-member
  "confirmatory family" claim is revised to "2 jointly-corrected tests
  (P1, P2) plus one independently-evaluated composite-metric comparison
  (P3)."
- **Consequence for confirmatory inference:** P1/P2 remain
  family-wise-error-controlled against each other; P3's significance
  claim (if its CI excludes zero) carries **no** family-wise protection
  against P1/P2 — the nominal 3-way joint claim the manuscript currently
  makes is weakened to a 2-way one plus an uncorrected third test. This
  must be stated plainly in the manuscript if adopted, not left implicit.
- **Consequence for the protocol:** the smallest-diff amendment — no new
  statistical method, only a re-statement of what Holm's scope actually
  covers.

### Option C — Descriptive-only treatment of P3

Demote P3 from a pre-declared primary/confirmatory outcome to a
secondary/exploratory one, reported with its bootstrap CI and no
significance claim at all (not even an unadjusted one). Holm correction
then applies to the remaining 2-member family {P1, P2}.
- **Requires:** a protocol amendment reclassifying P3, and — per the RQ
  mapping already established in Task 21 (P3 maps to RQ2, abstention) — a
  disclosure that RQ2 no longer has a confirmatory statistical test behind
  it, only a descriptive one.
- **Consequence for confirmatory inference:** the research questions
  answerable with confirmatory-level statistical backing shrink from
  {RQ1 (via P1/P2), RQ2 (via P3)} to {RQ1 only}. This is the most
  consequential option for the paper's own claims structure, since it
  changes which research question can claim a pre-registered confirmatory
  test at all, not merely how multiplicity is handled.
- **Consequence for the protocol:** also a small textual amendment, but
  with the largest downstream effect on what the manuscript can claim
  about RQ2.

### (Noted, not recommended as a primary option) Option D — Redefine P3's statistical method to a paired-binary form

E.g., compare a per-scenario binary "abstention-correctness" indicator
between FULL_COPILOT and BASELINE via McNemar, instead of comparing
aggregate F1 via bootstrap. This would make all three confirmatory tests
homogeneous (all exact McNemar, all p-value-producing, Holm applies
cleanly to all three with no gap). **This is flagged only for
completeness and is explicitly not endorsed as a lightweight fix**: it
changes what P3 *measures* (a per-scenario correctness indicator is not
the same quantity as "abstention F1," the pre-declared outcome name), not
just how it is tested, and the task's own restriction against modifying
P1/P2/P3's definitions applies most directly to this option. It is listed
because Phase 3 asks for "possible approaches," not because it is judged
comparable in cost to A/B/C.

## 5. Recommendation (a recommendation, not an approved decision)

Of the three in-scope options (A/B/C), **Option B** is the smallest,
cleanest fix: it requires no new statistical method (avoiding Option A's
need to introduce and separately verify a bootstrap p-value formula that
no frozen document currently names), and it keeps P3 as a confirmatory-
labeled primary outcome rather than demoting RQ2's evidentiary status
(avoiding Option C's larger claims-structure consequence). Its cost is
explicit, not hidden: the paper must say plainly that P3's significance
claim is not jointly corrected with P1/P2's. This recommendation is
offered for the researcher's review and is not acted on in this task.

## 6. Remaining D1–D5 implementation gaps (Phase 4)

Audited by reading the current `experiments/benchmark_analysis.py` fresh
against `docs/evaluation_protocol.md`'s current text (re-read this task,
not recalled), plus a live fixture check (§3's method, reused for D4).

**D2 — configuration-specific eligibility is collapsed into one uniform
"deferred" reason, which blurs two different statuses.**
`docs/evaluation_protocol.md`'s current text (Task 21) distinguishes:
(a) FULL_COPILOT → structured Test A–E (`faithfulness.py`); BASELINE/RAG/
PERSONALIZED_LITE → `free_text_faithfulness.py` (decision/explanation
consistency for all three, evidence attribution RAG-only, factual/numeric
consistency explicitly not implemented for any of the three) — all of
these are *implemented elsewhere but not yet wired* into the benchmark
pipeline, a closable gap; versus (b) PERSONALIZED → explicitly disclosed
**unavailable / not evaluated** by researcher decision (Task 19/20
Decision 4) — not a wiring gap at all; wiring something for it would be
wrong, not merely incomplete. `benchmark_analysis.py`'s
`DEFERRED_METRICS["D2"]` entry (lines 61–63) gives one reason for all five
configurations and does not distinguish (a) from (b). This should be
corrected to name PERSONALIZED's status separately as "unavailable by
design," not "deferred."

**D3 — Personalization.** Confirmed: eligible for PERSONALIZED/
PERSONALIZED_LITE/FULL_COPILOT only (BASELINE/RAG structurally excluded,
no profile access). `benchmark_analysis.py`'s deferral reason is accurate
(needs `src.evaluation.personalization`'s counterfactual field-
perturbation trials, a different kind of run than replaying persisted
records) — no correction needed here beyond what Task 24 already states.

**D5 — Governance / decision reproducibility.** Confirmed accurate: needs
repeated calls on the same scenario; the single-pass primary benchmark
provides none. `docs/evaluation_protocol.md` additionally notes D5 (and
D2's perturbation tests) are "only fully measurable under FULL_COPILOT
(partially under PERSONALIZED ... )" — `benchmark_analysis.py`'s D5
deferral reason does not mention this configuration-scoping nuance; it is
a minor omission relative to D2's more significant one above, since D5 is
already fully deferred for every configuration regardless.

**P1–P3 output completeness — a real, concrete gap, distinct from the
P3/Holm issue above:**
- P1 and P2 are each missing two of the three components the frozen plan
  explicitly names for them: `proportion_ci` on each arm (the configuration's
  own unsafe-rate or agreement-rate, with its own Wilson CI) and
  `paired_risk_difference_bootstrap` (the paired risk-difference CI). Only
  the McNemar p-value is computed. This is independent of the Holm/P3
  question — P1/P2's p-values are valid and Holm-compatible as computed,
  but the *reported output* for P1/P2 is narrower than what
  `statistical_analysis_plan.md` lines 82–83 specify.
- P3, by contrast, matches the plan's own (narrower) specification for it
  exactly — no additional component is named for P3 beyond the bootstrap,
  so P3 has no equivalent completeness gap; its only problem is the
  Holm-compatibility issue in §3.

**Error exclusion and denominators — the worst-case sensitivity analysis
is not implemented.** `09b_statistics.tex` line 15 requires a worst-case
sensitivity variant of the agreement analysis that counts every `ERROR`
record as a failure (i.e., as a disagreement/unsafe outcome), reported
alongside the primary analysis that excludes `ERROR` from the eligible
set. `d1_case`/`d1_summary`/`p1_unsafe_rate`/`p2_reference_agreement` all
implement the primary (exclude-ERROR) treatment correctly, but no
sensitivity variant exists anywhere in `benchmark_analysis.py`. This is a
genuine gap against the frozen plan, not previously flagged in the Task
24 report.

**D4 reuses a parallel, not literally shared, implementation — and is
missing two of its five named rates.** `docs/evaluation_protocol.md`'s D4
section names the canonical implementation as
`src.evaluation.abstention_metrics.confusion()` (built from
`AbstentionCase` objects via `from_scenario_outcome`/`from_copilot_outcome`),
which computes all five documented rates: abstention precision, recall,
F1, **false-abstention rate**, and **missed-abstention rate** — each with
its own explicit numerator/denominator and a `None` (never 0 or 1) on a
zero denominator. `benchmark_analysis.py:d4_summary` (lines 201–213)
independently recomputes only precision/recall/F1 from a hand-built
confusion count; it never calls `abstention_metrics.confusion()` (which,
like `score_scenario`, is itself blocked from direct reuse at benchmark
scale because its two adapter functions require `ScenarioOutcome`/
`CopilotOutcome`, the same pilot-coupling problem documented for D1 in
the Task 24 report). The result is mathematically consistent with
`confusion()`'s precision/recall/F1 (verified: both compute the same
TP/FP/FN from the same definitions), but it silently drops false-
abstention rate and missed-abstention rate — two of the five metrics
`docs/evaluation_protocol.md` documents under D4, and specifically the
two rates Task 17's own pilot report highlighted (28–53% false-abstention
range). This was not disclosed in the Task 24 report and should be.

**Five scenario-category descriptive results.** Implemented for D1 only
(`category_wise_descriptive`), across all 5 `ScenarioType` values for
every configuration, as `09b_statistics.tex` line 16 requires
("descriptive, minimum n shown"). The "minimum n" itself is not reported
as a distinct, highlighted field — it is recoverable from each category's
`d1_summary`, but not called out — a minor presentational gap. D4 and
other metrics are not broken out by category at all; the plan does not
explicitly require this for every metric, so this is noted as a scope
choice, not a confirmed gap.

**Information-sufficiency stratification.** Implemented per Task 22
decision 3 for D1 (BASELINE/RAG's own sufficient/insufficient strata, plus
a BASELINE-vs-RAG paired McNemar within each stratum). Task 22's decision
text also names the composite-metric rule ("paired bootstrap, 10,000
resamples") for this stratification, which is not exercised anywhere in
the current stratified-analysis code — no composite metric (e.g.
abstention F1) is compared within strata. Flagged as a scope question
rather than a confirmed gap, since neither Task 22's decision nor any
other document states that *every* metric must be stratified, only that
*whichever* comparison is stratified should reuse the matching rule.

**Nothing audited here was found to be silently reported as zero or "not
applicable" in place of "not computed."** Every gap above is an absence of
output (a key the report simply never contains), not a fabricated zero or
an incorrect "not applicable" label — consistent with the restriction this
task was given.

## 7. Tests and limitations (Phase 5)

Fixture-only verification performed this task:
- A live, direct call to `p1_unsafe_rate`/`p2_reference_agreement`/
  `p3_abstention_f1` on hand-constructed dicts (§3), confirming exactly
  which keys each function returns — this is how §3's conclusion was
  reached, not by reading the code alone.
- Re-ran the existing fixture-only test suites
  `tests/test_benchmark_analysis.py` and `tests/test_statistics.py`
  (unchanged since Task 24) to confirm they still pass, since this task
  made no code changes that could affect them.

**Limitations of this verification:**
- No new test was written. This task's own restrictions forbid
  implementing a statistical workaround, and writing a new regression
  test for behavior that is explicitly *not yet decided* (the P3/Holm
  resolution) would either test a behavior not yet approved or merely
  re-assert the current ad hoc exclusion as if it were settled, which
  this report argues it is not. A test is appropriate once Option A, B,
  or C is chosen.
- The D1/D4 completeness gaps identified in §6 are not covered by any
  existing test, because the current implementation does not claim to
  compute the missing pieces — there is nothing to regress-test yet.

## 8. Exact files inspected (none modified)

Inspected only: `paper/draft/sections/09b_statistics.tex`,
`paper/draft/sections/01_introduction.tex` (RQ mapping context),
`docs/paper_revision/stage_i/statistical_analysis_plan.md`,
`docs/paper_revision/stage_i/task14_evaluation_protocol_finalization.md`,
`docs/paper_revision/stage_i/task21_final_protocol_consistency_and_regression_closure.md`,
`docs/paper_revision/stage_i/task22_final_statistical_protocol_freeze.md`,
`docs/paper_revision/stage_i/task24_benchmark_execution_infrastructure.md`,
`docs/evaluation_protocol.md`, `experiments/benchmark_analysis.py`,
`src/evaluation/statistics.py`, `src/evaluation/abstention_metrics.py`.
No file was edited. The only new file created by this task is this
report.

## 9. Integrity verification

```
historical_frozen.sha256:        168/168 OK
stage_ad_and_support.sha256:      65/65 OK
git status --short | wc -l  →     133   (unchanged from the end of Task 24)
```

No `git add`, commit, push, reset, or checkout was run. No prompt,
configuration, oracle, or dataset file was touched.

## 10. Confirmation: no inference or benchmark execution occurred

No `ollama` call, no invocation of `experiments/benchmark.py` in
`execute` mode, and no run against the real 5,000-scenario dataset
occurred. The only code executed this task was: (a) the pre-existing,
unmodified fixture test suites, and (b) a handful of direct, in-process
Python calls to `p1_unsafe_rate`/`p2_reference_agreement`/
`p3_abstention_f1`/`holm_correction` on hand-written synthetic
dictionaries with 2–4 scenarios, solely to confirm their return-value
shape for §3. No model, retriever, or benchmark driver function was
invoked.

**The main 5,000-scenario benchmark remains NOT AUTHORIZED.** No
statistical protocol amendment has been made — §4's three options are
presented for researcher decision, not selected, and §6's gaps remain
open pending a separate implementation task once the P3/Holm question is
resolved.
