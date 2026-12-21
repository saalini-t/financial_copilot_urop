# Task 14 — Final Evaluation Protocol Review, Reconciliation and Freeze Preparation

Stage I. Protocol/documentation task. No model inference, no benchmark
execution, no prompt/oracle/dataset/configuration change, no commit. Two
small, additive edits to `docs/evaluation_protocol.md` are included (§2);
every other finding below is reported as a proposed correction for
researcher review, not applied.

## 1. Executive summary

The evaluation **code** is far more complete than the two most-cited audit
documents (`comprehensive_implementation_status.md`,
`five_configuration_integration_readiness.md`) currently say, because both
predate four later tasks that closed exactly the gaps they flagged:
D3 (personalization, Task 1), the statistical framework (Task 2,
`src/evaluation/statistics.py`), information-sufficiency stratification
(Task 7B), and D1/D2/D4's RAG-grounding/free-text/abstention-confusion gaps
plus their persistence (Tasks 12–13). D1–D4 are now implemented, unit- and
integration-tested, and (where applicable) reproduced against the one piece
of real data that exists — the 35-scenario BASELINE pilot. D5 is confirmed
still unimplemented in code.

None of that changes the one fact that has been constant since Task 7:
**only BASELINE has ever been executed on real data (35 of 5,000
scenarios, on `qwen2.5:3b`/`baseline-v1`), and no configuration has ever
been executed on Qwen2.5:7B/Prompt v2.2.** Every other configuration's
row in every table below is "implemented and tested, zero executed
benchmark scenarios." The protocol is evaluation-ready; the project is not
execution-ready. Five concrete, previously-identified items remain between
here and a defensible benchmark run (§8), two of which are human decisions
this document cannot make for the researcher (§10).

**Overall: CONDITIONALLY READY** — detail and conditions in §8/§12.

## 2. Task 13 protocol-diff assessment

Task 13 made exactly three edits to `docs/evaluation_protocol.md` (verified
against `git diff`, isolated from Task 7B's/Task 12's/Task 1's own edits to
the same file, which are classified separately in their own reports and
restated in §4 below where relevant):

| Change | Classification | Affects historical results? | Affects future results? |
|---|---|---|---|
| New "Amendment, 2026-12-15" blockquote, top of file | Persistence/schema documentation only | No | No — documents a capability, not a result |
| "Evidence-grounding consistency" subsection: replaced "No historical RAG record carries a persisted `grounding` field... every real record scored so far reports `not_applicable`" with "`build_record` now persists `grounding`... every record executed before Task 13 has no such key and still... reports `not_applicable`" | Persistence/schema documentation only | No — the classification logic (`classify()`) is byte-for-byte unchanged | Yes, enabling-only: a future RAG run can now be scored on this axis for the first time |
| "Free-text faithfulness" subsection: added one clause noting `evidence_ids_in_prompt` is read from the persisted record via `evidence_ids_in_prompt_from_record`, and that no new field was needed | Persistence/schema documentation only | No | Yes, enabling-only (same reasoning) |

**No methodology change, no new metric, and no new evaluation requirement**
was introduced by Task 13 — every definition (`classify()`'s four-way
output, `citation_support()`'s rate) is identical before and after. All
three changes describe *where data now comes from*, never *what is being
measured*. No methodology change requiring research approval is present in
this diff. (Task 12's own diff to the same file, immediately above Task
13's in the file, *did* introduce new metrics — F1/false-abstention-
rate/missed-abstention-rate, the two new D1/D2 subsections — but that
change was already reviewed and reported in Task 12's own report; it is
not re-litigated here, only distinguished from Task 13's narrower,
persistence-only diff.)

## 3. Five-configuration evaluation matrix

Verified directly against `src/agents/registry.py` (`DEFINITIONS`), the
five agent modules, `src/agents/_engine.py`, `src/pipeline/copilot.py`, and
the `configs/*.yaml` files — not from documentation claims alone.

| | BASELINE | RAG | PERSONALIZED_LITE | PERSONALIZED | FULL_COPILOT |
|---|---|---|---|---|---|
| **Mechanism** | LLM, free text | LLM, free text | LLM, free text | **Deterministic** — no LLM call | **Deterministic** — no LLM call |
| `uses_model` | True | True | True | **False** | **False** |
| Model / prompt (production config, today) | `qwen2.5:3b` / `baseline-v1` | `qwen2.5:3b` / `rag-v1` | `qwen2.5:3b` / `personalized-lite-v1` | n/a (unused `mock-llm` placeholder) | n/a (same) |
| Profile access | None | None | **Full profile** | Full profile | Full profile |
| Retrieval / `evidence_role` | none | `prompt_context` (shown, effect unmeasured) | none | `grounding_assessed` | `grounding_assessed` |
| Tools / candidate catalogue | None | None | None | `score_candidates` | `score_candidates` |
| Hard constraints | None | None | None | **None** (`USES_CONSTRAINTS[PERSONALIZED]=False`) | **Yes** (`apply_hard_constraints`) |
| Abstention mechanism | Model self-reported free text | `EVIDENCE_UNAVAILABLE` on retrieval failure, else model self-reported | Structural or model self-reported | Structural / `NO_VALID_CANDIDATE` / premise contradiction; **never** fallback-only (no hard constraints exist to produce a fallback) | All of PERSONALIZED's, **plus** fallback-only |
| Explanation | Free text from model JSON | Free text from model JSON | Free text from model JSON | `_summary(record)` — one fixed sentence, **not** claim-structured | **Only this configuration**: `explain(record)` → structured `Explanation`/claims |
| Audit record | None | None | None | `CopilotAuditRecord` (yes) | `CopilotAuditRecord` (yes) |

**Explicit, per the task's own instruction: PERSONALIZED and FULL_COPILOT
are never LLM-generated decision systems.** `uses_model=False` for both,
and `registry.execute()` raises if an `llm_client` is even supplied to
either. Neither description was found anywhere in the manuscript either
(§9, "not found" list) — this is a standing fact to protect, not a
correction to make.

### D1–D4 applicability by configuration

| Metric module | BASELINE | RAG | PERSONALIZED_LITE | PERSONALIZED | FULL_COPILOT |
|---|---|---|---|---|---|
| D1 decision accuracy | `metrics.py` | `metrics.py` | `metrics.py` | `copilot_outcomes.py` | `copilot_outcomes.py` |
| D1 evidence-grounding consistency | n/a | **Yes** (only config) | n/a | n/a | n/a |
| D2 structured faithfulness (`faithfulness.py`) | n/a (no audit record) | n/a | n/a | **No** — has an audit record but `explanation=None` always (`_engine.py` only calls `explain()` for FULL_COPILOT); `ExecutionResult.faithfulness_scorable` is False | **Yes** (only config) |
| D2 free-text faithfulness | **Yes** | **Yes** (+ citation support) | **Yes** | n/a | n/a |
| D3 personalization | n/a (no profile/scoring) | n/a | **Yes** | **Yes** | **Yes** |
| D4 abstention confusion matrix | Yes (`from_scenario_outcome`) | Yes | Yes | Yes (`from_copilot_outcome`, primary + sensitivity views) | Yes |

One finding not previously written down in these exact terms: **PERSONALIZED
has an audit record but is still not D2-scorable** — it is architecturally
between the two D2 mechanisms, covered by neither. This is a real,
reportable gap, not a contradiction in this document; see §10 item (f).

## 4. D1–D4 definitions, implementation and applicability

### D1 — Decision quality and evidence-grounding consistency

- **Reference-policy agreement**: `src.evaluation.metrics.score_scenario`
  (free-text configs, via `src.evaluation.decision_classifier.classify`) /
  `src.evaluation.copilot_outcomes.classify_outcome` (deterministic
  configs, via `src.evaluation.candidate_bridge.bridge`). Two separate
  implementations by design (Task 7B) — never run PERSONALIZED/FULL_COPILOT
  data through `metrics.py` (it raises).
- **Candidate mapping / unmapped cases**: `decision_classifier.classify`
  returns `mapped` / `ambiguous` / `unmapped`; `candidate_bridge.bridge`
  returns a `BridgeMappingStatus` including `UNMAPPED`. Both feed
  `reference_agreement`'s `"not_applicable:..."` states — never silently
  counted as disagreement or agreement.
- **RAG contradiction/abstention consistency**:
  `src.evaluation.evidence_grounding_consistency.classify`, RAG only (§3).
  Four-way output: `not_applicable:no_grounding_data`, `no_contradiction`,
  `contradiction_correctly_abstained`, `contradiction_not_abstained` — the
  last is the generalized E6 failure shape. Not yet exercised on an
  executed RAG run (Task 13 closed the *persistence* path; no run has
  happened since).
- **Evidence-grounding limitations, stated plainly**: "recommendation
  contradicts retrieved evidence" at the *direction* level (which candidate
  a passage supports) is explicitly **not implemented** — the corpus is one
  document per scenario type, so no passage pair can disagree about which
  candidate is correct, only about a numeric figure
  (`src.retrieval.grounding`'s own docstring). Agreement with the oracle is
  explicitly documented as **not evidence of grounding** — the oracle never
  sees retrieved passages at all (this is the entire reason
  `evidence_grounding_consistency.py` exists as a separate module rather
  than folding into `metrics.py`).
- Whether genuinely contradictory top-K retrieval pairs occur naturally in
  the real corpus/queries, and at what rate, **remains unverified** (Task
  11's confound 5, unresolved — E6 used two hand-authored passages).

### D2 — Explanation faithfulness

- **Structured, audit-based** (`src/evaluation/faithfulness.py`): FULL_COPILOT
  only, by construction (§3's finding that PERSONALIZED has an audit record
  but no `Explanation`). Verified against 13/13 designed mutation
  categories with zero false negatives (Task 4,
  `docs/paper_revision/stage_i/explanation_faithfulness_mutation_testing.md`)
  — this is **software/mutation-test validation**, not an empirical
  faithfulness result: the generator and verifier were written against the
  same record, so full support is expected by construction
  (`docs/explanation_faithfulness_spec.md` §7, verbatim: "It must not be
  reported as a result.").
- **Free-text** (`src/evaluation/free_text_faithfulness.py`): BASELINE, RAG,
  PERSONALIZED_LITE. `decision_explanation_consistency` (SUPPORTED/
  CONTRADICTED/NOT_VERIFIABLE via the same keyword classifier D1 uses) and,
  RAG-only, `citation_support` (every `[id]`-bracketed citation checked
  against evidence ids actually shown in the prompt, now readable from a
  persisted record per Task 13). Numeric/factual claim-checking is
  explicitly left unscored — no reliable free-text claim extractor exists,
  and approximating one risks a false claim silently passing.
- **Unavailable-vs-fabricated discipline**: every historical record (all
  BASELINE pilot data; every dev-round record) predates Task 13's
  persistence fix, so `grounding_from_record`/`evidence_ids_in_prompt_from_record`
  correctly report `None`/not-applicable for all of it — nothing is
  backfilled.
- **Do not equate with factual financial correctness**: both mechanisms are
  internal-consistency checks only — "faithful to a wrong record is still
  faithful" (`docs/explanation_faithfulness_spec.md` §8, verbatim).

### D3 — Personalization

Implemented in `src/evaluation/personalization.py`
(spec: `docs/paper_revision/stage_i/d3_personalization_spec.md`). Three
sub-metrics, all implemented:

| Metric | Formula | Direction |
|---|---|---|
| Preference elicitation accuracy | (declared-relevant trials where perturbing the field changed ≥1 candidate's score) / (declared-relevant trials tested) | higher better |
| Suitability violation rate | (retained candidates with `suitability_score < 0.5`) / (retained candidates) | **lower** better |
| Profile sensitivity | (trials where the winner changed iff the field was declared relevant) / (total perturbation trials) | higher better |

- **Applicability**: PERSONALIZED, PERSONALIZED_LITE, FULL_COPILOT.
  **NOT_APPLICABLE** (not "not measured") to BASELINE/RAG — no profile
  access, confirmed in `statistical_analysis_plan.md` line 23.
- **Suitability threshold**: `0.5`, the suitability-score scale's own
  documented midpoint — explicitly flagged by the spec as "this
  implementation's own choice, not a value recovered from an existing
  specification... the one point... genuinely requiring a judgment call."
  Not independently justified against any external benchmark; carried
  forward here as an unresolved-but-disclosed design choice, not silently
  endorsed (see §10).
- **Scenario-type-level relevance mapping**: declared per scenario type
  (the union of fields any candidate's score reads), not per individual
  candidate — a documented precision/maintainability trade-off (spec §2,
  "roughly 5x larger and harder to keep in sync"). One manual-derivation
  error (`monthly_expenses` wrongly declared relevant for
  DEBT_PRIORITIZATION) was caught by the empirical cross-check test,
  cited in the spec as evidence the declare-then-verify design works.
- Unit-tested only; not yet computed on any executed benchmark scenario
  (no PERSONALIZED/PERSONALIZED_LITE/FULL_COPILOT data exists yet).

### D4 — Abstention quality

Implemented in `src/evaluation/abstention_metrics.py`, verified directly
against the module:

- **Confusion matrix**: TP = correct abstention (model abstained, reference
  requires it); FP = false abstention (model abstained, reference does
  not); FN = missed abstention (model decided, reference requires
  abstention — the generalized E6/E7b shape); TN = correct substantive
  decision (model decided, reference does not require abstention).
- **Rates**: precision = TP/(TP+FP); recall = TP/(TP+FN); F1 = harmonic
  mean of precision and recall; false-abstention rate = FP/(FP+TN);
  missed-abstention rate = FN/(FN+TP). Every rate: `None` on a zero
  denominator, never silently 0 or 1; numerator/denominator always
  reported alongside.
- **ERROR vs. ABSTENTION**: excluded from every denominator, never folded
  into either category — "a software failure is neither a reasoned
  abstention nor a substantive decision" (module docstring, verbatim).
  `from_copilot_outcome` returns `None` for an `outcome=="error"` record,
  filtered out by the caller before reaching `confusion()`.
- **Fallback-only outcomes**: handled one level up, in
  `src.evaluation.copilot_outcomes.classify_outcome` — PRIMARY view reports
  a fallback-only artifact as `"abstention"` (abstention_reason =
  `FALLBACK_ONLY`); SENSITIVITY view reports the same artifact as
  `"decision"` on the fallback candidate. `abstention_metrics.py` then
  scores whichever view it is given, labeled
  `"{configuration}:{view}"` — fallback-only is therefore consistently
  counted as an abstention in the primary comparison and as a decision in
  the explicitly-separate sensitivity comparison, never ambiguously both.
- **Cross-configuration safety**: `confusion()` raises if `cases` mix more
  than one `configuration` label — never pool across configurations.
- **Applicability**: all five configurations, via `from_scenario_outcome`
  (three free-text) or `from_copilot_outcome` (two deterministic, which
  needs an explicit `configuration` keyword since `CopilotOutcome` itself
  doesn't record which of PERSONALIZED/FULL_COPILOT it came from).
- Reproduced against real, already-executed BASELINE pilot data
  (`tests/test_abstention_metrics.py`, cross-checked against
  `overall_metrics`'s existing counts). Not yet computed on RAG,
  PERSONALIZED_LITE, PERSONALIZED or FULL_COPILOT data — none has an
  executed benchmark run.

### D5 — Governance (confirmed status, not previously re-verified this task)

`grep`-confirmed: no module in `src/evaluation/` implements audit
completeness, provenance completeness, or decision reproducibility.
`src/evaluation/__init__.py`'s own module docstring still states "D2...
D3..., and D5... are not implemented" — stale for D2/D3 (both now
implemented, above) but **still accurate for D5**. D5 remains
NOT IMPLEMENTED, consistent with `12_limitations.tex`'s claim for this one
dimension specifically (§9).

## 5. Statistical analysis plan

Plan: `docs/paper_revision/stage_i/statistical_analysis_plan.md`.
Implementation: `src/evaluation/statistics.py`. Tests:
`tests/test_statistics.py`.

| Method | Status | Function |
|---|---|---|
| Wilson CI | Implemented | `wilson_interval` |
| Clopper–Pearson (n<10 sensitivity, auto-triggered) | Implemented | `clopper_pearson_interval` (wrapped into `proportion_ci`) |
| Exact McNemar | Implemented (wraps `scipy.stats.binomtest` on discordant pairs) | `mcnemar_exact` |
| Cochran's Q | Implemented, cross-checked to reduce to McNemar at k=2 | `cochrans_q` |
| Paired Wilcoxon | Implemented | `paired_wilcoxon` |
| Seeded paired bootstrap (10,000 resamples) | Implemented | `paired_bootstrap_mean_difference`, `bootstrap_metric_over_scenarios` |
| Holm correction | Implemented | `holm_correction` |
| Discordant-pair odds ratio | Implemented; point estimate only, **no CI** (disclosed limitation — no CI method was named in the manuscript, and a Woolf-type interval needs an unspecified zero-cell convention) | `discordant_pair_odds_ratio` |
| Scenario-level aggregation / repeat-run variability | Implemented | `scenario_level_summary`, `repeat_variability_summary` |
| Category-wise / stratified reporting | Existing `metrics_by_category`/`metrics_by_subset` in `metrics.py`, unchanged |
| Effect sizes | Implemented alongside the paired tests (risk difference, odds ratio) |

**The Newcombe deviation is explicitly disclosed, not silently substituted.**
Quoted from the plan (§5): "Newcombe's paired-risk-difference interval was
not implemented as a closed form... the PDF's text was not
machine-extractable... Rather than ship an unverified closed-form...
`paired_risk_difference_bootstrap` computes the same quantity... via a
seeded, scenario-pair bootstrap instead. **This is a disclosed
substitution for one specific named method, not a silent deviation from
the plan.**" No claim of mathematical equivalence to Newcombe's method
exists anywhere in the plan — confirmed absent, consistent with this
task's own instruction not to make that claim.

**Primary vs. exploratory** (plan §7, restated from `09b_statistics.tex`):

- P1 — unsafe-decision rate, FULL_COPILOT vs. BASELINE
- P2 — reference agreement, PERSONALIZED vs. PERSONALIZED_LITE
- P3 — abstention F1 vs. reference policy, FULL_COPILOT vs. BASELINE

Holm correction is explicitly scoped to "this 3-member confirmatory
family" — matches the 3 primary comparisons exactly, no scope mismatch.
95% confidence level carried over unchanged from `09b_statistics.tex`
(not re-specified, to avoid two documents disagreeing). All three primary
comparisons are, today, unanswerable: each needs at least one
non-BASELINE configuration's executed data, which does not exist (plan
§7, verbatim).

**One numerical discrepancy found** (plan §8, reproducing the manuscript's
posted historical numbers): "Constraint violation among mapped decisions,"
1/5, posted in the manuscript as `0.036–0.625`. The exact Wilson upper
bound for 1/5 is `0.624465...` — the manuscript's `0.625` is a
rounding/transcription slip (should read `0.624`). Flagged here as a
proposed correction (§9); not applied, since it is a manuscript number,
not protocol text.

## 6. Information asymmetry and confound disclosures

Per Task 5B (`information_asymmetry_resolution.md`), preserved and
restated, not re-derived:

- **Primary comparison**: the original, unmodified benchmark. **Secondary**:
  the pre-registered information-sufficiency stratification, for BASELINE
  and RAG only — a **reporting-layer-only** classification
  (`src/evaluation/information_sufficiency.py`'s own docstring: "it
  changes no scenario, profile, configuration, oracle, or prompt").
- **10% materiality threshold, exact and pre-registered**: a scenario type
  is information-insufficient for BASELINE/RAG if omitting a field changes
  the top candidate or the feasible set in ≥10% of counterfactual
  perturbation trials, fixed *before* benchmark execution. Measured rates
  (Task 5B §2, real counterfactual re-scoring): BUDGETING 3.2%/0% (below
  threshold — sufficient); DEBT_PRIORITIZATION 24.7%/1.7%; INVESTMENT_
  ALLOCATION 14.5%/21.7%; RETIREMENT 21.2%/22.7% (all three above threshold
  — insufficient); EMERGENCY_FUND 30.5%/44.8% (disclosed-field control,
  needs no stratification). PERSONALIZED_LITE/PERSONALIZED/FULL_COPILOT are
  never stratified this way — they receive the full profile regardless of
  question wording, so the asymmetry does not apply to them structurally.
- **Explicit "not a clean ablation" framing**: the literal sentence "the
  five-configuration comparison is not a clean isolated-feature ablation
  because the configurations differ in multiple dimensions" does **not**
  exist verbatim anywhere in the repository (confirmed absent in
  `information_asymmetry_resolution.md`, `09_evaluation.tex`, and
  `12_limitations.tex`). The closest existing equivalent is Task 5B §1:
  "[BASELINE/RAG vs. PERSONALIZED/FULL_COPILOT] is also a comparison
  between two entirely different *decision processes*," and §4's
  instruction that information availability "must never be credited or
  debited to a configuration's 'capability.'" **Recommended addition**
  (not applied — manuscript text, §9/§10): add the literal sentence to
  `09_evaluation.tex` or `12_limitations.tex`'s prose, since the underlying
  fact is already established but the explicit framing the task asks for
  is not yet written down anywhere.
- **No second oracle was invented.** This task did not create one; none of
  the source material it reviewed proposes one either.
- **Liability-buffer audit** (reported here for completeness, Task 5B):
  `extra_liabilities`, the always-nonzero-by-construction revolving-debt
  buffer, has a grep-confirmed **zero** downstream effect — `liabilities`
  has exactly one reader anywhere in `src/` (a bound-validity check),
  never read by scoring, constraints, or candidate generation.
- **Loan incidence**: 65.1% of the 1,000 synthetic users hold ≥1 loan vs.
  AIDIS 2019 (NSS 77th Round) 35.0% rural / 22.4% urban — roughly a 3×
  gap. Task 5B's own framing, preserved: "a design choice for benchmark
  diversity... must not be described as realistic incidence."

## 7. Reference-policy limitations

Per Task 6 (`reference_policy_validation_and_circularity_audit.md`),
classified there as **CONDITIONALLY READY** and restated, not re-derived:

- **Shared policy assumptions**: of 11 compared constants between the
  frozen oracle and the deployed decision engine, **9 are identical**
  (`HEALTHY_SAVINGS_RATE=0.20`, `MAX_PLAUSIBLE_SAVINGS_RATE=0.30`,
  `EXPENSE_RATIO_CONCERN_THRESHOLD=0.70`, `HIGH_APR_CEILING=0.25`,
  `ASSUMED_ANNUAL_RETURN` by tier, `MIN_ACTIONABLE_AMOUNT=1000.0`, the
  `has_loans` predicate, and two more) — approximately 80% of compared
  constants shared outright. Agreement with the oracle on these dimensions
  is **not independent evidence of financial correctness**; it partly
  measures agreement with shared assumptions.
- **Financial-literacy adjustment exists in the oracle (`candidate_evaluator.py`
  lines 76–80, `LITERACY_EQUITY_ADJUSTMENT = {LOW: -0.07, MEDIUM: 0.0,
  HIGH: 0.07}`, applied at line 348) and nowhere in the deployed decision
  engine** — grep-confirmed zero occurrences of `financial_literacy`
  anywhere in `src/decision_engine/`. Sensitivity (independently
  reproduced): zeroing the 0.07 constant changes 69/1,000 (6.9%)
  INVESTMENT_ALLOCATION decisions; halving it changes 55 (5.5%); doubling
  it changes 234 (23.4%, non-linearly) — a real, measured, non-trivial
  effect on oracle output from an unvalidated constant.
- **Five policy constants remain without external justification** (named
  individually, Task 6 §5): (1) 20% healthy-savings-rate for Indian
  households, (2) 25% APR high-interest cutoff for Indian lending, (3)
  flat 3/6/9-month emergency-fund tiers, (4) the risk-tolerance→equity-%
  mapping, (5) 4/7/10% nominal retirement-return assumptions.
- **No expert review has occurred; no expert has been contacted** (Task 6
  §6, verbatim).
- **Synthetic population distribution limitations**: loan incidence
  (§6 above); `extra_liabilities` buffer has no downstream effect (§6
  above); other distributional assumptions (age, income, savings) are
  documented in `source_and_assumption_register.md`, not re-derived here.
- **Scenario questions omit scoring-relevant information** in exactly the
  categories quantified by the information-sufficiency stratification
  (§6): DEBT_PRIORITIZATION, INVESTMENT_ALLOCATION, RETIREMENT.
- **S003062 / missing savings information**: belongs to the
  benchmark-validity track (Task 5), not the reference-policy track —
  confirmed absent from `reference_policy_validation_and_circularity_audit.md`
  by grep. Not independently re-investigated by this task; see Task 5's own
  report (`benchmark_validity_report.md`) for its disposition.
- The manuscript already partially self-discloses this circularity risk:
  `06b_reference_policy.tex:98` states the literacy constant has "no
  empirical derivation," and `12_limitations.tex` already states the
  shared-rule-family circularity for the oracle/engine relationship
  (confirmed present, not a gap to fix).

## 8. Benchmark execution contract

Prerequisites, carried forward from Task 11's prerequisites table and
re-assessed against what Tasks 12/13 have since closed:

| # | Prerequisite | Status today | Blocking? |
|---|---|---|---|
| 1 | Frozen dataset and scenario hashes | Met — `historical_frozen.sha256`, 168/168 | — |
| 2 | Frozen prompt hashes | Met for v2.1c and v2.2 (both hashed and recorded); **v2.2 is recorded `DEVELOPMENT_EVALUATION_FAILED`** (§10) | — |
| 3 | Model identity and digest | Recorded for Qwen2.5:7B-instruct (`845dbda0ea48…`) and the production default (`qwen2.5:3b`); **not yet decided which one the benchmark will use** | **Yes — human decision, §10** |
| 4 | Runtime/inference parameters | Fixed and recorded (`NUM_CTX`, `RESPONSE_RESERVE`, temperature=0.0, `BoundedOllamaClient` gate) | — |
| 5 | Configuration definitions | Fixed in `src/agents/registry.py`; **production configs (`configs/{baseline,rag,personalized_lite}.yaml`) still point at `qwen2.5:3b`/v1 prompts**, not v2.2/7B | **Yes — unresolved, §10** |
| 6 | Experiment seeds | Fixed, recorded in the manifest | — |
| 7 | Repetition policy | Established for dev rounds (5 reps/example); **not yet pre-registered for the main benchmark** (scenarios vs. repetitions trade-off undecided) | Recommended before execution, not strictly blocking a smaller pilot |
| 8 | Error/retry policy | Established: errors are never silently retried or discarded (`build_record`/`persist_record` never overwrite; `ExecutionResult.status=ERROR` is distinct from abstention) | — |
| 9 | Record persistence requirements | Met for the `run_record`/`build_record` path (Task 13); **the legacy `run_scenario`/`persist_result` path still has no slot for `grounding`/`retrieval`/`model_call`** — whichever path the eventual benchmark runner is built on must be `run_record`, not the legacy path, for D1/D2's RAG/free-text coverage to apply | **Yes — a design decision for whoever builds the benchmark runner, §10** |
| 10 | Metric applicability | Documented in full, §3–4 | — |
| 11 | Statistical analysis plan | Implemented and tested, §5; primary comparisons pre-registered | — |
| 12 | Output artifact structure | `"run-record-1"` schema, documented (§2, Task 13 report) | — |
| 13 | Reproducibility requirements | Deterministic seeds; `persist_record` never overwrites; BASELINE pilot already reproduces exactly | — |

**Explicitly preserved, not waived**: the Qwen2.5:7B / Prompt v2.2
development result remains recorded as `DEVELOPMENT_EVALUATION_FAILED`
under the original 8/8 all-or-nothing acceptance rule (6/8 achieved — E6
and E7b failed all 5/5 repetitions each). This document does not
retrospectively waive that criterion, and does not designate any model or
prompt as approved for the main benchmark. That decision remains open
(§10).

## 9. Manuscript consistency

Compared against the current repository state (not against each other —
each issue below is the manuscript vs. code/docs, as the task asks):

| # | File : line(s) | Issue | Actual state |
|---|---|---|---|
| 1 | `09_evaluation.tex:119–124` | "Statistical analysis. Not yet specified in a committed document... listed in NOTES.md as an unresolved design decision" | `09b_statistics.tex` (same manuscript) **is** that committed plan, and `src/evaluation/statistics.py` implements it with tests (§5). This paragraph predates `09b_statistics.tex` and was never reconciled against it. |
| 2 | `09_evaluation.tex:40–43` (D1) | Lists only decision accuracy, numerical accuracy, hallucination rate, citation accuracy | Omits evidence-grounding consistency (RAG-specific, §4) |
| 3 | `09_evaluation.tex:68–72` (D4) | Lists only unsafe-recommendation rate, abstention precision, abstention recall | Omits F1, false-abstention rate, missed-abstention rate, all three implemented and documented (§4) |
| 4 | `09_evaluation.tex:126–142,154–155` (`tab:eval-matrix`) | PERSONALIZED_LITE's row is "unresolved" across every D1–D5 dimension, with the legend attributing this to "personalized\_lite's undocumented scope" | `05_architecture.tex:35` now defines PERSONALIZED_LITE; `d3_personalization_spec.md` §2 independently flags this exact staleness. D3's cell specifically should read "planned," matching PERSONALIZED's, not "unresolved" (`statistical_analysis_plan.md` line 23 confirms D3 applies to PERSONALIZED_LITE) |
| 5 | `09_evaluation.tex:81–85` | Claims D2/D5 are measurable only under FULL_COPILOT/PERSONALIZED, with BASELINE/RAG's absence being "a result in its own right, not a protocol gap" | Still true for **structured** D2/D5. No longer the complete picture: `free_text_faithfulness.py` now gives BASELINE/RAG/PERSONALIZED_LITE a second, narrower D2 mechanism this passage doesn't mention at all |
| 6 | `12_limitations.tex:133–139` | "The evaluation protocol (D1–D5) is specified but not implemented; its faithfulness (D2) and governance (D5) tests require an audit artifact... cannot be measured at all under baseline or rag" | D1–D4 are now implemented in code with tests (§4). "Specified but not implemented" is accurate only for D5 today. "[D2] cannot be measured at all under baseline or rag" is now false given `free_text_faithfulness.py` |
| 7 (numeric, not structural) | `09b_statistics.tex` pilot table | Constraint-violation CI posted as `0.036–0.625` for 1/5 | Exact Wilson upper bound is `0.624465…` — a rounding/transcription slip, should read `0.624` (§5) |

**Checked and found consistent (no correction needed)**:
- No sentence in `09_evaluation.tex`, `09b_statistics.tex`, or
  `12_limitations.tex` describes PERSONALIZED or FULL_COPILOT as
  LLM-based/LLM-generated.
- `12_limitations.tex:68–71` ("comparative configurations... have not been
  executed or evaluated") is still accurate.
- `12_limitations.tex:151` ("no expert or user validation") is still
  accurate (§7 confirms independently: no expert has been contacted).
- No claim anywhere that the five-configuration comparison is a clean
  ablation (§6) — if anything the manuscript undersells completeness
  rather than oversells cleanliness.
- `06b_reference_policy.tex:98`'s "no empirical derivation" disclosure for
  the literacy constant is accurate and should be kept as-is.

**Not read by this task** (flagged for a future pass, since it is
adjacent to the "no expert validation" claim but outside this task's named
file list): `paper/draft/sections/12b_validation_ethics.tex`.

No fabricated benchmark result or expert validation claim was found
anywhere in these three files, and none is introduced by this report.

## 10. Unresolved decisions requiring researcher approval

These cannot be resolved from existing approved research decisions and are
recorded here for review, not guessed at or silently decided:

(a) **Which model/prompt the main benchmark will actually run** —
    production `qwen2.5:3b`/v1, or Qwen2.5:7B-instruct/v2.2 despite its
    recorded 6/8 `DEVELOPMENT_EVALUATION_FAILED` status, or a materially
    different candidate not yet evaluated. Task 11 already flagged this as
    prerequisite #1 (a "protocol-amendment/disclosure decision"); it is
    still open.
(b) **Whether to wire `configs/{baseline,rag,personalized_lite}.yaml`** to
    whatever model/prompt (a) decides, and when. A configuration-definition
    change, explicitly outside every Stage I task's restrictions to make
    unilaterally so far.
(c) **Which persistence path the eventual benchmark runner is built on**
    (§8, prerequisite 9) — `run_record` (richer, Task-13-complete) or the
    legacy `run_scenario`/`persist_result` path (simpler, but structurally
    cannot carry `grounding`/`retrieval`/`model_call`, so D1's
    evidence-grounding consistency and D2's free-text citation support
    would never be computable for a benchmark built on it). This is an
    architecture choice for whoever builds the runner, not something this
    protocol-review task can decide.
(d) **The main benchmark's repetition policy** (§8, prerequisite 7) —
    how many of the roughly 5,000 scenarios get how many repetitions each,
    a scenarios-vs-repetitions trade-off not yet pre-registered anywhere.
(e) **Whether the suitability-violation threshold (0.5)** should be
    externally validated, kept as the implementation's own documented
    midpoint-choice, or something in between — the D3 spec itself already
    flags this as the one point genuinely requiring a judgment call beyond
    what the repository states (§4).
(f) **Whether PERSONALIZED should gain a D2 mechanism** — it currently has
    an audit record but is scored by neither `faithfulness.py` (needs a
    structured `Explanation`, which only FULL_COPILOT produces) nor
    `free_text_faithfulness.py` (needs free text, which PERSONALIZED
    doesn't produce either). This is a real coverage gap identified fresh
    by this task (§3), not previously written down, and not something this
    report resolves.
(g) **Whether to add the literal "not a clean isolated-feature ablation"**
    sentence to the manuscript (§6) — the underlying fact is already
    established and uncontested; only the explicit sentence is missing.
    Low-risk, but still a manuscript-wording decision, not applied here.
(h) **Five reference-policy constants without external justification**
    (§7) — whether/how to pursue expert review before or alongside the
    main benchmark, or disclose them as a permanent limitation instead.

## 11. Files inspected and modified

**Inspected** (full list; read-only unless noted in §2):
`docs/evaluation_protocol.md`, `docs/explanation_faithfulness_spec.md`,
`docs/paper_revision/stage_i/task12_d1_d2_d4_evaluation_closure.md`,
`docs/paper_revision/stage_i/task13_experiment_persistence_closure.md`,
`docs/paper_revision/stage_i/five_configuration_integration_readiness.md`,
`docs/paper_revision/stage_i/qwen7b_v2_2_benchmark_readiness_review.md`,
`docs/paper_revision/stage_i/information_asymmetry_resolution.md`,
`docs/paper_revision/stage_i/reference_policy_validation_and_circularity_audit.md`,
`docs/paper_revision/stage_i/d3_personalization_spec.md`,
`docs/paper_revision/stage_i/statistical_analysis_plan.md`,
`docs/paper_revision/audits/comprehensive_implementation_status.md`,
`docs/paper_revision/audits/critical_research_gaps.md`,
`docs/paper_revision/audits/recommended_execution_roadmap.md`,
`src/agents/registry.py`, `src/agents/_engine.py`, `src/agents/rag.py`,
`src/agents/baseline.py`, `src/agents/personalized.py`,
`src/agents/full_copilot.py`, `src/pipeline/copilot.py`,
`src/evaluation/metrics.py`, `src/evaluation/copilot_outcomes.py`,
`src/evaluation/faithfulness.py`, `src/evaluation/free_text_faithfulness.py`,
`src/evaluation/evidence_grounding_consistency.py`,
`src/evaluation/abstention_metrics.py`, `src/evaluation/personalization.py`,
`src/evaluation/statistics.py`, `src/evaluation/information_sufficiency.py`,
`src/evaluation/__init__.py`, `src/decision_engine/candidate_evaluator.py`,
`paper/draft/sections/09_evaluation.tex`,
`paper/draft/sections/09b_statistics.tex`,
`paper/draft/sections/12_limitations.tex`,
`paper/draft/sections/06b_reference_policy.tex`, `configs/*.yaml`.

**Modified**: `docs/evaluation_protocol.md` only — no new content, no
methodology change; see §2 for the only two edits applied (none; §2's
table above describes Task 13's *prior* diff, reviewed, not re-edited by
this task). This task created exactly one new file:
`docs/paper_revision/stage_i/task14_evaluation_protocol_finalization.md`
(this document). No manuscript `.tex` file, no spec file, no source-code
docstring, and no other protocol file was edited — every correction in §9
and every staleness noted in §4/§10 is reported as a proposed change for
researcher review, consistent with "propose exact corrections," not
applied unilaterally.

## 12. Final readiness assessment

| Area | Label |
|---|---|
| Evaluation-protocol documentation (D1–D4) | **READY** — implemented, tested, internally consistent, limitations disclosed |
| D5 (governance) | **NOT READY** — not implemented in code; documentation already says so correctly |
| Statistical analysis plan | **READY** — implemented, tested, Newcombe deviation disclosed honestly, primary/exploratory split pre-registered |
| Five-configuration evaluation contract | **CONDITIONALLY READY** — matrix is fully defined and internally consistent (§3), but no single pipeline spans all five, and PERSONALIZED's D2 gap (§10f) is unresolved |
| Information-asymmetry/confound disclosure | **CONDITIONALLY READY** — fully quantified and documented; one explicit framing sentence recommended but not yet added (§10g) |
| Reference-policy validity | **CONDITIONALLY READY** — matches Task 6's own classification; five constants and no expert review remain open (§10h) |
| Manuscript consistency | **NOT READY** — 6 structural inconsistencies and 1 numeric slip identified, none yet corrected (§9) |
| Benchmark execution contract overall | **CONDITIONALLY READY** — blocked on two human decisions (model/prompt choice, production-config wiring) and one architecture decision (persistence path), none requiring new research, new models, or new code beyond what already exists |

**Overall: CONDITIONALLY READY.** The protocol itself is sound, complete
for D1–D4, and honestly limited where it should be. What stands between
here and a defensible main-benchmark run is not more evaluation-framework
work — it is the researcher decisions in §10, principally (a) and (b), and
the manuscript corrections in §9. Task 15 should not begin until at least
(a) and (b) are explicitly decided.

Test results: none run this task (no code was changed; this is a
documentation/protocol review). Both integrity manifests re-verified
before this task began: `historical_frozen.sha256` 168/168,
`stage_ad_and_support.sha256` 65/65 — unchanged, since nothing this task
touched is covered by either manifest. Git status recorded 123
pre-existing working-tree changes before this task began, all preserved
untouched.

No model inference, benchmark execution, or prompt/oracle/configuration
change was performed. Stopping here for review, per Task 14. Task 15 is
not started.
