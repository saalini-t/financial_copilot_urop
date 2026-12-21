# Task 21 — Final Protocol Consistency and Regression Closure

Preparatory work only. No model inference, no benchmark execution, no
dataset/oracle/prompt/config modification, no `git add`/commit/push/reset/checkout.

## 1. Work completed

1. Added one focused regression test (two assertions) pinning the
   provenance invariant Task 20's deferred item named. No production code
   was changed — the invariant already held; this closes the gap between
   "the invariant is true" and "a test would catch it breaking."
2. Corrected the stale D2/D4 eligibility language in
   `docs/evaluation_protocol.md` identified in Task 20 §9. No metric
   definition or methodology changed — only the description of what is
   currently implemented and what Decisions 3/4 (Task 19/20) settled.
3. Built the statistical-analysis mapping requested in §3 below, sourced
   entirely from the already-approved Task 14 plan and
   `paper/draft/sections/09b_statistics.tex`. Three genuine ambiguities the
   approved plan does not resolve are flagged, not resolved here.
4. Re-verified both integrity manifests, the frozen dataset size, the
   oracle's manifest-covered output, the three wired v2.2 prompt hashes, and
   the five-configuration wiring — all unchanged from Task 20.
5. Ran the full regression suite.

## 2. Exact files changed

| File | Change | Tracked by git before this task |
|---|---|---|
| `tests/test_explanation.py` | Added 2 test functions (`test_explain_takes_only_the_record`, `test_missing_premise_assessment_is_omitted_not_invented`) | Untracked (`??`), consistent with this whole session never running `git add` |
| `docs/evaluation_protocol.md` | Rewrote the D2 "Eligibility" paragraph and the D4 closing paragraph; added one new D4 subsection ("Denominator granularity") | Tracked, now shows `M` |
| `docs/paper_revision/stage_i/task21_final_protocol_consistency_and_regression_closure.md` | New (this file) | n/a |

No other file was modified. `git status --short -- tests/test_explanation.py docs/evaluation_protocol.md docs/paper_revision/stage_i/` confirms exactly these three paths changed, nothing else.

## 3. Provenance invariant regression test

**Inspected**: `src/explanation/generate.py` in full, and its existing test
coverage in `tests/test_explanation.py` (73 tests before this task). The
module's own docstring already states the invariant ("Reads only the record.
Anything the record does not hold is omitted... Never reads retrieved text or
retrieval scores directly"), and an existing static test
(`test_generator_reads_neither_the_oracle_nor_raw_users_or_evaluation`)
already asserts `generate.py` imports neither `src.retrieval`, `src.decision.`,
`src.evaluation`, nor `src.models.user` anywhere in its AST (via `ast.walk`,
which covers nested/local imports too, not just module-level ones).

**Gap found**: that static check guards *imports*, not the function's own
*contract*. Nothing previously stopped `explain()`'s signature from widening
to accept a second argument (a live retriever, the oracle, anything) while
still passing every existing test, since no existing test calls `explain`
with anything but one positional `record`. Separately, `_premise_claims`
(Task 3C's newest code path, lines 123–132) had no direct test confirming it
omits rather than invents a claim when `premise_assessment` is `None` or
`NOT_APPLICABLE` — only `retrieval: None`, `profile_fields: None`, and
`tool_traces: []` were covered by the existing parametrized omission test.

**Test added** (`tests/test_explanation.py`, after the existing import tests):

```python
def test_explain_takes_only_the_record():
    """Stage I, Task 21: pins `explain`'s signature to a single `record`
    parameter, so nothing can later thread in a live retriever, the oracle,
    or any other out-of-record data source without this test catching it."""
    import inspect
    assert list(inspect.signature(explain).parameters) == ["record"]


def test_missing_premise_assessment_is_omitted_not_invented():
    """`_premise_claims` must stay silent, never inventing a supported or
    contradicted claim, both when no premise was assessed (status
    NOT_APPLICABLE, the debt scenario's actual case) and when the field is
    genuinely absent (src/explanation/generate.py:123-132)."""
    record = _decision_record()
    assert record.premise_assessment.status.value == "not_applicable"
    for variant in (record, record.model_copy(update={"premise_assessment": None})):
        explanation = explain(variant)
        assert not _claims(explanation, "premise_supported")
        assert not _claims(explanation, "premise_contradicted")
```

**Result**: both pass on the first run, confirming the invariant currently
holds. No production code was changed. `_decision_record()`'s actual
`premise_assessment.status` was `NOT_APPLICABLE` (debt scenarios' premise,
`debt_high_apr_ceiling`, has `requires_evidence=False`, so it is never
assessed against evidence) — not literally `None` as Task 18's summary had
suggested; the test covers both that real status *and* a genuinely-`None`
field to close both honest-omission paths.

```
tests/test_explanation.py: 75 passed (was 73)
```

## 4. Documentation corrections — `docs/evaluation_protocol.md`

No metric definition, denominator, or methodology changed. Both edits
describe current implementation and record the two already-approved
researcher decisions (Task 19/20 §2 Decisions 3 and 4) that the document had
not yet reflected.

**D2 "Eligibility" paragraph** (previously: "apply only to structured claims
with the audit record they came from: at present FULL_COPILOT. Free-text
explanations are not automatically scorable; they need a claim-extraction
method validated against human annotation, which does not exist yet" — stale
since Task 12 implemented `src/evaluation/free_text_faithfulness.py` for
exactly that case):

- FULL_COPILOT: unchanged — full structured Test A–E (`src/evaluation/faithfulness.py`).
- BASELINE, RAG, PERSONALIZED_LITE: now correctly described as covered by
  `src/evaluation/free_text_faithfulness.py` (Task 12 Part B) — decision/
  explanation consistency for all three, evidence attribution for RAG only;
  factual/numeric consistency explicitly stated as NOT implemented (disclosed
  limitation, not silently dropped).
- PERSONALIZED: now explicitly stated as **unavailable / not evaluated**
  (Decision 4), with the reason (`_summary`'s fixed-sentence output is
  neither a `Claim` set nor free-text LLM output) and a pointer to Task 19's
  Decision 4 so a reader does not mistake the absence for an oversight.

**D4 closing paragraph** (previously: "not yet computed on RAG,
PERSONALIZED_LITE, PERSONALIZED or FULL_COPILOT data, none of which has an
executed benchmark run yet" — stale since Task 17's 180-call pilot *did*
compute it for RAG and PERSONALIZED_LITE):

- Now states D4 has also been computed for RAG and PERSONALIZED_LITE via
  Task 17's pilot (false-abstention rates 28–53%), and narrows the
  "not yet computed" claim to what is actually still true: PERSONALIZED,
  FULL_COPILOT, and any configuration at main-benchmark scale.
- Added a short "Denominator granularity" subsection recording Decision 3
  verbatim: single-pass means call-level and scenario-level denominators
  coincide for the primary benchmark; the optional exploratory sub-study, if
  ever run, reports both with a preregistered majority-vote rule and is
  never pooled into primary confidence intervals.

**Out of scope, left untouched**: the D5 section (lines ~271–280) still
lists all three originally-named sub-metrics (audit completeness, provenance
completeness, decision reproducibility) without noting that only the third
is implemented (Decision 5). Task 21 §2 scopes this task to D2/D4 only; this
staleness was already flagged in Task 19 §6 as a known, deferred item, and is
restated here, not fixed, to stay within the task's explicit boundary.

## 5. Statistical analysis mapping

Sourced entirely from the approved Task 14 plan and
`paper/draft/sections/09b_statistics.tex` (the manuscript text that plan
restates, not a new source). No test, threshold, hypothesis or comparison
below was invented.

### Confirmatory family (pre-declared, Holm-corrected together)

| # | Metric | Research question | Comparison | Test / CI | Design |
|---|---|---|---|---|---|
| P1 | Unsafe-decision rate (D4) | RQ1 (layer effects) | FULL_COPILOT vs. BASELINE | Exact McNemar (discordant pairs) + Wilson 95% CI per arm (Clopper–Pearson sensitivity if n<10) + paired risk difference (bootstrap substitute for Newcombe, disclosed Task 14 §5) + discordant-pair odds ratio (point estimate only, no CI — disclosed limitation) | Paired (same scenario, both configs) |
| P2 | Reference agreement (D1) | RQ1 (layer effects) | PERSONALIZED vs. PERSONALIZED_LITE | Same toolkit as P1 (binary paired outcome) | Paired |
| P3 | Abstention F1 vs. reference policy (D4) | RQ2 (abstention) | FULL_COPILOT vs. BASELINE | Paired bootstrap over scenarios (10,000 resamples, fixed seed) — F1 is a composite metric with a scenario-dependent denominator, the manuscript's own category for this case, not a simple paired-binary outcome | Paired |

Holm correction is scoped to exactly this 3-member family (Task 14 §5,
confirmed to match the manuscript's own wording, no scope mismatch). 95%
confidence level throughout, unchanged from the manuscript.

### Secondary / exploratory (unadjusted intervals, explicitly labelled)

| Metric | Research question | Comparison(s) | Test / CI | Design |
|---|---|---|---|---|
| D1 reference agreement, other configuration pairs | RQ1 | BASELINE/RAG/PERSONALIZED_LITE/FULL_COPILOT pairwise | Cochran's Q (≥2 configs) then pairwise exact McNemar; Wilson CI per arm | Paired |
| D2 free-text faithfulness (decision/explanation consistency, RAG evidence attribution) | RQ3 (explanation) | Within BASELINE/RAG/PERSONALIZED_LITE; not a cross-config comparison | Wilson CI (single-arm rate) | Unpaired/descriptive |
| D2 structured Test A–E (claim support rate etc.) | RQ3 | FULL_COPILOT only; not a cross-config comparison in the primary family | Wilson CI (single-arm rate) | Unpaired/descriptive |
| D3 personalization metrics | RQ1 (profile sensitivity) | PERSONALIZED/PERSONALIZED_LITE/FULL_COPILOT | Wilson CI; paired McNemar where the comparison is binary per-scenario | Paired where applicable |
| D4 other rates (precision, recall, false-/missed-abstention) | RQ2 | Any configuration pair beyond P3 | Paired bootstrap over scenarios (composite-metric rule, same as P3) | Paired |
| Latency, tokens, compute | — (not tied to an RQ) | Any configuration pair | Paired Wilcoxon signed-rank, or paired bootstrap of mean difference (10,000 resamples) | Paired |
| Information-sufficiency stratified analysis (Task 5B) | RQ1 | BASELINE/RAG, stratified by scenario-category sufficiency | Same toolkit as the unstratified comparison it re-runs, applied within each stratum | Paired |
| Optional confirmatory repeated-inference sub-study (Decision 2) | — | Fresh sample, same three LLM configs | Repetition-consistency rate with Wilson CI; D4 confusion matrix as in Task 17 | Descriptive, never pooled into primary CIs |

### Ambiguities the approved plan does not resolve (flagged, not resolved)

1. **Category-wise (5 scenario-category) breakdown**: Task 14/the manuscript
   establish *that* results are reported by category (D1–D5's existing
   `metrics_by_category`), but no document specifies whether category-wise
   comparisons get their own corrected test or are purely descriptive
   alongside the three corrected primary comparisons. Not resolved here;
   recommend treating them as descriptive/exploratory unless and until the
   researcher pre-registers otherwise, consistent with "all other outcomes
   are secondary or exploratory" (manuscript, confirmatory-family sentence).
2. **D5 decision reproducibility's statistical treatment**: Task 18
   implemented it as a bare numerator/denominator rate with no CI method
   attached, and no document assigns it one. It is not part of the
   confirmatory family and not a between-configuration comparison, so no
   paired test applies regardless — but whether it should still carry a
   single-arm Wilson CI like other rates, or stay a bare rate as Task 18
   left it, is not decided anywhere. Flagged for researcher confirmation,
   not decided in this task.
3. **Information-sufficiency stratified analysis's exact test assignment**:
   Task 14 §6 establishes this analysis is secondary/unadjusted, but no
   document explicitly states it reuses the same test-selection rules
   (binary → McNemar, composite → bootstrap) applied within each stratum
   rather than some other method. The mapping table above states this as the
   most consistent reading, not as something explicitly pre-registered.

## 6. Integrity verification

```
historical_frozen.sha256:        168/168 OK
stage_ad_and_support.sha256:      65/65 OK
```

- Frozen dataset: `data/synthetic/scenarios.json` — 5,000 scenarios;
  `data/synthetic/users.json` — 1,000 users. Both hash-verified via the
  manifest above, unchanged.
- Oracle/reference-policy output (`data/synthetic/ground_truth.json`,
  `data/synthetic/experiment_manifest.json`): hash-verified via the manifest
  above, unchanged.
- Three approved v2.2 prompt hashes, recomputed directly from the files
  `src/agents/registry.py` actually loads: BASELINE `9ca243b3...fb236`, RAG
  `036b1d98...cccf`, PERSONALIZED_LITE `067b3d46...9d9f46` — all unchanged
  from Task 15/20's record.
- Five-configuration wiring and version pins: unchanged from Task 20 §3 (not
  re-inspected line-by-line in this task since nothing touched
  `src/agents/registry.py` or any `configs/*.yaml` file; `git status` below
  confirms no change to those paths).

## 7. Regression suite

```
1132 passed, 1 skipped
```

Exactly 1,130 + 2 = 1,132, matching the two new tests added in §3 with no
other change. No test was modified or removed; no production code changed.

## 8. Git status

`git status --short | wc -l` → **129** — unchanged from Task 20 (the new
report file lands inside the already wholly-untracked
`docs/paper_revision/stage_i/` directory, same collapsing effect noted in
Task 19/20). The three changed/added paths are exactly:

```
 M docs/evaluation_protocol.md
?? docs/paper_revision/stage_i/
?? tests/test_explanation.py
```

No `git add`, commit, push, reset, or checkout was run.

## 9. Final GO / NO-GO recommendation

**READY for benchmark execution, pending only your explicit command.**

Reasons:
- The provenance invariant Task 20 deferred is now test-guarded, not merely
  asserted in a docstring; it was found to hold, and no production behavior
  was changed to make it hold.
- `docs/evaluation_protocol.md` now accurately reflects what Tasks 12, 17 and
  19/20's Decisions 3–4 already established — no methodology changed, only
  stale prose corrected.
- The statistical plan is mapped end to end for every D1–D5 metric that
  feeds the three confirmatory comparisons, with three genuine ambiguities
  named explicitly rather than silently resolved.
- All frozen artifacts, the dataset, the oracle, the three prompt hashes, and
  the five-configuration wiring re-verify clean.
- The full regression suite passes with exactly the expected count.

Nothing found in this task introduces a new blocker. The three flagged
ambiguities in §5 do not block the primary confirmatory comparisons (P1–P3),
since those have a fully specified method each — they only affect secondary/
exploratory reporting detail, which can be resolved after the benchmark runs
if needed, without touching the pre-registered primary analysis.

**The main 5,000-scenario benchmark remains NOT AUTHORIZED.** Stop. Wait for
explicit researcher authorization before any execution.
