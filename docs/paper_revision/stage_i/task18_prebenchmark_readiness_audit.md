# Task 18 — Pre-Benchmark Research Readiness and Gap-Closure Audit

**Scope.** Investigation, evaluation-framework review, and one narrowly scoped
software gap closure. No model inference, no benchmark, no prompt/oracle/data
change. Evidence is the actual implementation and the real Task 17 records,
not prior report summaries alone.

## 1. Executive summary

- Task 17's two reproducible model-contract failures (RAG/S000298,
  PERSONALIZED_LITE/S004848) are genuine model-output contract violations,
  correctly caught by the existing, already-tested `semantic_problem()`
  validator, and correctly excluded from D4's denominators as `ERROR`. No
  misclassification risk found. (§3)
- Task 17's false-abstention pattern is now root-caused, not just counted.
  4 RETIREMENT scenarios drive false abstention in **all three**
  configurations, for two different reasons depending on configuration: a
  genuine, pre-registered information gap for BASELINE/RAG, and a confirmed
  **model hallucination** (claiming data as missing that the prompt actually
  contained) for PERSONALIZED_LITE, which has full profile access. One
  additional case (RAG/S002691) is a fresh, concrete instance of the
  already-disclosed E5 pattern — irrelevant retrieved evidence causing
  unnecessary abstention — at a broader, non-hand-picked sample. Neither
  finding reopens or reinterprets the 6/8 development-round result. (§2)
- D4's abstention-recall denominator is 3 **calls**, not 3 **scenarios** —
  it is one scenario (S002542) repeated 3 times. The current
  `abstention_metrics.py` confusion matrix counts at the call level, not the
  scenario level. In this pilot the two are numerically identical because
  repetition agreement was 100%, but this is a structural property that will
  matter the moment a future run has disagreeing repetitions. (§2)
- **D5 decision-reproducibility is now implemented**, with 6 passing unit
  tests: `src/evaluation/governance_metrics.py`. It replays `rank()` on a
  decision artifact's own already-logged `candidate_evaluations` and
  `scenario_type` and compares the replayed winner to the artifact's own
  recorded `selected_candidate_id` — zero invented definition, since both
  inputs are already fully persisted. D5's other two sub-metrics (audit
  completeness, provenance completeness) are **not** implemented; both
  require a researcher decision this audit does not make. (§4)
- The PERSONALIZED D2 gap **is** additively closable at the mechanism level
  (`explain()` is a pure function of the audit record, not gated to
  FULL_COPILOT internally — only its one caller gates it), but closing it
  would mean faithfulness-checking a structured explanation that is **never
  shown to the user** (PERSONALIZED's actual displayed explanation is one
  fixed, un-structured sentence). That changes what D2 would be measuring
  for that configuration. Not implemented; options presented. (§5)
- RAG direction-level (decision-premise) contradiction detection remains
  **not implemented** beyond the one existing RETIREMENT-only premise check.
  This reconfirms, rather than newly discovers, Task 3C/11/12/14's own prior
  finding — no additional safe passage-to-candidate mapping exists in the
  frozen corpus without inventing one, which is prohibited. (§6)
- **Main benchmark recommendation: NOT READY.** Everything from Task 14's
  CONDITIONALLY READY assessment still holds; nothing here removes a
  blocker, and one new structural gap (D4's call-vs-scenario denominator) is
  now named that should be decided before the main run, not after. (§7–§9)

## 2. Task 17 abstention investigation

### 2.1 Denominator structure (call-level, not scenario-level)

`src/evaluation/abstention_metrics.py::confusion()` takes a flat list of
`AbstentionCase`, one per model call. Task 17's pilot fed it one case per
repetition, so a single scenario repeated 3× contributes 3 cases to every
denominator. For the one abstention-required scenario (S002542, every
config), this makes `abstention_recall`'s denominator **3 calls of 1 distinct
scenario**, not 3 distinct scenarios — confirmed by inspecting
`missed_abstention_scenario_ids` in `analysis_summary.json`: `["S002542",
"S002542", "S002542"]` for every configuration. Because Task 17 separately
confirmed 100% repetition status-consistency, scenario-level and call-level
rates happen to coincide numerically here (0/3 recall = 0/1 either way; the
false-abstention rates below are likewise unaffected because every
false-abstaining scenario's 3 reps agreed unanimously). **This will not hold
in general**: the instant two repetitions of the same scenario disagree on
abstention status, call-level counting silently re-weights that scenario by
however many of its reps disagreed, instead of counting it once. This is not
a bug — `abstention_metrics.py` was built to accept whatever cases it's
given — but the Task 17 pilot never surfaced it as a live issue because the
data happened to be perfectly consistent. **Not fixed here** (no behavior
needs correcting; it's a methodology choice for the main benchmark's
repetition policy, which Task 14B's decision register already named as
unresolved pending a variance pilot).

### 2.2 False-abstention rates, cause-classified

Verified directly from `results/pilots/task17_repetition_pilot/
analysis_summary.json` (`D4_abstention_confusion.false_abstention_scenario_ids`,
deduplicated) and the raw per-scenario records under `results/pilots/
task17_repetition_pilot/records/`.

| Configuration | False-abstention rate | Distinct scenarios |
|---|---|---|
| BASELINE | 30/57 = 52.6% | S000298, S000658, S000829, S000870, S002050, S002070, S002509, S003430, S004208, S004848 (10) |
| RAG | 15/54 = 27.8% | S000870, S002050, S002070, S002691, S003430 (5) |
| PERSONALIZED_LITE | 18/54 = 33.3% | S000298, S000658, S000870, S002050, S002070, S003430 (6) |

Four scenarios — **S000870, S002050, S002070, S003430** — appear in all three
configurations' lists. All four are RETIREMENT scenarios. Direct inspection
of each configuration's reasoning on these same four scenarios shows **two
different root causes depending on which information the configuration
actually had access to**:

- **BASELINE and RAG (question-only, or question + generic retrieval; no
  user profile):** 3 of the 4 RETIREMENT questions in this sample ("Am I on
  track for my retirement goal?") embed **zero numeric profile data** in the
  question text. This is a structurally unanswerable question for a
  question-only configuration — consistent with, not contradicting, Task
  5B/7B's own pre-registered classification of RETIREMENT as
  information-insufficient for BASELINE/RAG specifically
  (`src/evaluation/information_sufficiency.py`). Classified: **missing or
  ambiguous scenario information**, not a model or prompt defect.
- **PERSONALIZED_LITE (full profile access):** inspected S002070 (user
  `U000414`) directly. The model's stated abstention reason was "the profile
  does not provide... current value of their assets and how much they are
  saving towards their retirement goal." The persisted prompt provenance
  for that exact call confirms `assets` (₹87,003.55) and `savings`
  (₹2,607.08) **were both present** in the prompt actually sent to the
  model. This is a hallucinated "missing information" claim, not a real
  information gap and not a prompt-instruction-following failure (the prompt
  does not instruct the model to claim data is missing). Classified:
  **model misunderstanding.**

A fifth case is config-specific and newly concrete: **RAG/S002691**
("Is my current spending sustainable given my income?", a BUDGETING
scenario) is the only scenario false-abstained by RAG but not by BASELINE or
PERSONALIZED_LITE. RAG's raw stored response states the reason as "The
passages do not provide information about the person's income or spending
habits" — i.e. the model fixated on its retrieved passages' lack of personal
specifics and abstained on that basis, while BASELINE (same question, no
retrieval) instead produced a generic non-answer rather than abstaining.
This is a direct, concrete instance of the already-named **E5 pattern**
(irrelevant/generic retrieved evidence triggering unnecessary abstention)
recurring at a broader, non-hand-crafted sample. Classified: **retrieval
present but irrelevant to the question, triggering unnecessary abstention**
— a confirmation of a known failure mode, not a new one, and this finding
must not and does not reopen the 6/8 development-round acceptance result.

BASELINE's 4 remaining false abstentions (beyond the 4 shared RETIREMENT
ones) are on all 4 EMERGENCY_FUND scenarios in the sample: even where the
question states a `savings` figure (3 of 4 do), the EMERGENCY_FUND
ground-truth decision also needs `monthly_expenses` (to compute months of
coverage), which the question text never states. Classified: **missing or
ambiguous scenario information**, the same structural pattern as RETIREMENT,
not a new cause.

PERSONALIZED_LITE's and BASELINE's remaining shared cases (S000298,
S000658) were not individually re-opened beyond what Task 17 already
reported (RAG's S000298 is the separately investigated contract failure in
§3; BASELINE's S000298/S000658 land in its EMERGENCY_FUND/INVESTMENT_ALLOCATION
structural-gap categories already covered above). No additional distinct
root cause was found by further inspection.

**Interpretive caveat, not a new metric**: BASELINE's "decision" on S002691
("Calculate monthly expenses and compare to income") is itself a
content-free non-answer rather than a substantive recommendation. D4's
binary decided-vs-abstained framing counts this identically to a
substantive decision. A configuration's lower false-abstention rate is
therefore not automatically "better" if part of that lower rate is achieved
through uninformative non-answers rather than genuine decisions — a
limitation to disclose, not a metric to retrofit in this task.

### 2.3 n=1 abstention-required scenario: not generalized

Every configuration's `abstention_recall` denominator is exactly 3 calls of
one distinct scenario (S002542). Per Task 17's own explicit framing and this
audit's instruction, this is **not** generalized into a claim about
abstention recall at large — it says only that this specific scenario was
missed by all three configurations on all three repetitions each.

## 3. The two reproducible model-contract failures

### 3.1 RAG / S000298 (abstain + decision conflict)

The raw `raw_model_output` string for all 3 repetitions is a single JSON
object containing **both** `"abstain": true` **and** a non-empty
`"decision"` field. This is a genuine model-output contract violation, not a
validator or persistence bug: `src/agents/_response_schema.py::
semantic_problem()` already has the exact rule for this —
`abstain and decision → ("invalid_response", "abstained but also gave a
decision")` — confirmed to fire correctly on this payload. `tests/
test_response_schema.py`'s parametrized `"abstains with decision"` case
already exercises this exact branch (different literal test name, same
behavior). D4 correctly excludes it: RAG's confusion-matrix denominator is
57, not 60 — exactly 3 calls short, matching this one scenario's 3 reps
being classified `ERROR` rather than folded into either abstained or
decided.

### 3.2 PERSONALIZED_LITE / S004848 (empty decision)

The raw output for all 3 repetitions has `"decision": ""` and
`"abstain": false`, while the `"explanation"` field reasons all the way to a
conclusion ("current savings do not meet the target, so it is not enough for
emergencies") without ever stating that conclusion in the `decision` field
itself. Also a genuine model-output violation: `semantic_problem()`'s
`not abstain and not decision → ("empty_decision", "no decision and no
abstention")` rule catches it, tested under `tests/test_response_schema.py`'s
`"empty decision"` parametrized case. Also correctly excluded from D4's
denominator (57, not 60, for the same reason).

### 3.3 Misclassification risk in the main benchmark

Both patterns are already covered by the existing validator and existing
tests; no code gap was found. The one real risk for the main benchmark is
not a classification bug but a **volume** question: if either pattern
recurs at a materially higher rate across 5,000 scenarios than the 2/180
(1.1%) seen here, it reduces the effective decided/abstained sample for D1/D4
without itself being mislabeled — worth watching in aggregate reporting, not
a defect to fix now.

## 4. D5 implementation audit and outcome

`docs/evaluation_protocol.md` (lines 236–245) names three D5 sub-metrics:

1. **Audit completeness** — "required audit-artifact fields present /
   required fields total." No file anywhere in `docs/` or
   `docs/paper_revision/**` defines *which* of `CopilotAuditRecord`'s ~20
   fields are "required" (confirmed via `grep -rln` across both trees). This
   is a genuine, unresolved methodological choice, not a gap this audit can
   close by inventing a field list. **Not implemented — requires a
   researcher decision.** Options: (A) treat every non-`Optional`-typed
   field on `CopilotAuditRecord` as required by construction (trivial,
   likely close to always 1.0 since pydantic already enforces this at
   construction time — the metric would mostly restate a type-validity
   check); (B) define a smaller, explicitly curated "load-bearing" subset
   (e.g. `decision`, `profile_fields`/`missing_fields`,
   `catalogue_version`, `code_fingerprint`) and justify the exclusion of the
   rest; (C) do not implement, and disclose audit completeness as
   structurally guaranteed by the schema rather than independently
   measured.
2. **Provenance completeness** — "communication-artifact claims with a
   valid audit-artifact reference / total claims." `src/explanation/
   generate.py`'s own docstring guarantees "reads only the record" — every
   `Claim` it emits is mechanically derived from the same `CopilotAuditRecord`
   being explained, so this metric is **trivially 1.0 by construction** for
   every record `explain()` actually processes, unless that one invariant is
   broken (which would be a code bug to fix directly, not a rate to track).
   **Not implemented — requires a researcher decision**: whether a metric
   that cannot be anything but 1.0 given the current architecture is worth
   computing and reporting at all, or whether D2's own `omissions()`/
   `metrics()` machinery (which already measures something related but
   distinct: completeness of *what was claimed* against what *should have
   been* claimed) already covers the intended research question better.
3. **Decision reproducibility** — "decisions where re-running the
   ground-truth engine on the logged audit artifact reproduces the same
   winner and ranking / total decisions." **Implemented** this task. Traced
   the full chain: `src/pipeline/copilot.py` → `src/decision_engine/
   abstention.py::decide()` (line 47) → `winner, _, _, ranking_reason =
   rank(evaluations, scenario_type)` → `CopilotDecisionArtifact(
   selected_candidate_id=winner, candidate_evaluations=evaluations, ...)`.
   `rank()` (`src/decision_engine/ranking.py`) is a pure function of exactly
   the fields `CandidateEvaluation` already carries in full
   (`feasible`, `goal_alignment_score`, `suitability_score`,
   `financial_objective_score`, `liquidity_score`, `candidate_id`) plus
   `scenario_type` — both already fully persisted on every
   `CopilotDecisionArtifact`. Replaying `rank()` on an artifact's own logged
   values and comparing the replayed winner to the artifact's own recorded
   `selected_candidate_id` needed no invented definition.

New module: `src/evaluation/governance_metrics.py`.
- `check(artifact) -> ReproducibilityCase | None` — `None` for
  ABSTENTION/ERROR (nothing to reproduce); for DECISION, replays `rank()`
  and records whether the replayed winner matches the recorded one.
- `summarize(cases) -> dict` — `reproducibility_rate` is `None`, not `0`,
  when there are zero decided cases; otherwise a
  `{numerator, denominator, rate}` triple plus the list of
  non-reproducing scenario IDs.

New tests: `tests/test_governance_metrics.py` (6 tests) — a decided case that
reproduces; a decided case engineered to *not* reproduce (same evaluations,
a tampered recorded winner — proving the check can actually fail, not just
always pass); ABSTENTION and ERROR both correctly return `None`;
zero-denominator `summarize([])` returns `None`, not `0`; and a
two-case `summarize()` verifying the exact rate and the non-reproducing-ID
list. All fixtures are synthetic and labeled as such — this is unit-test
validation of the replay logic, not an empirical benchmark result, and is
not run against any real persisted artifact (none exists yet in this
repository, since FULL_COPILOT has never been executed against real data
and saved in this form — the main benchmark has not run).

## 5. PERSONALIZED D2 gap: analysis and outcome

Traced the exact mechanism, not assumed from prior report summaries.
`src/agents/_engine.py::execute_engine()` (shared by PERSONALIZED and
FULL_COPILOT) line 45:

```python
explanation = explain(record) if configuration == ConfigurationName.FULL_COPILOT else None
```

For PERSONALIZED, `explanation` is `None`; the actual text returned to the
user instead comes from `_summary(record)` — one fixed f-string sentence
per `DecisionStatus` branch (e.g. `"Selected {id} by deterministic scoring.
No suitability rules were applied."`), explicitly documented in its own
docstring as "not claim-structured." `ExecutionResult.explanation` is `None`
for PERSONALIZED but `ExecutionResult.audit_record` is populated in full —
confirmed: PERSONALIZED and FULL_COPILOT share the identical
`run_pipeline()` call and produce an identically-shaped `CopilotAuditRecord`
(same fields; only `USES_CONSTRAINTS[PERSONALIZED] = False` differs
upstream, and `constraint_results` being empty is handled as an honest
`NOT_VERIFIABLE` by the existing faithfulness checks, not a crash).

`src/explanation/generate.py::explain()` itself has **zero internal
reference** to `configuration`, `FULL_COPILOT`, or `PERSONALIZED` (confirmed
via `grep`) — it is a pure function of `CopilotAuditRecord` alone. The gate
at line 45 of `_engine.py` is the *only* place PERSONALIZED is excluded.

**This means an additive adapter is technically possible**: call
`explain(record)` on a PERSONALIZED audit record and feed the result into
the existing, unmodified `src.evaluation.faithfulness.verify()`/`metrics()`
machinery, exactly as already done for FULL_COPILOT. No change to
`src/explanation/generate.py`, `_engine.py`, decision logic, or
PERSONALIZED's actual displayed explanation wording would be required —
confirming the task's framing that an additive closure is at least
mechanically conceivable.

**Why it was not implemented regardless.** Doing so would mean measuring
the faithfulness of a structured explanation that is **never shown to the
user** — PERSONALIZED's deployed, observable output is `_summary()`'s one
fixed sentence, not `explain()`'s claim list. A D2 score computed this way
would answer "would a structured explanation, if PERSONALIZED generated
one, be faithful to its own audit record?" — a different and strictly
hypothetical research question from "is PERSONALIZED's actual explanation
faithful?", which is what D2 is defined to measure for every other
configuration. This is exactly the kind of change to D2's research
definition the task instructs not to decide unilaterally. **Options,
presented without a default taken:**

- **Option A** — change PERSONALIZED's actual displayed explanation from
  `_summary()` to `explain(record).text`, closing the gap genuinely by
  making PERSONALIZED produce the same structured explanation FULL_COPILOT
  does. Explicitly prohibited by this task's own restriction ("Do not
  change explanation wording or decision logic") — named here only as the
  option that would close the gap at the research-definition level, not as
  something performed.
- **Option B** — run `explain(record)` as a research-only, never-displayed
  evaluation artifact for PERSONALIZED, and report its faithfulness
  explicitly labeled as an exploratory/hypothetical measure, distinct from
  (and not substitutable for) PERSONALIZED's real D2 score. Keeps
  `_summary()` as the actual deployed explanation; adds an evaluation-only
  side computation.
- **Option C** — write a small, bespoke faithfulness check against
  `_summary()`'s own three fixed templates directly (e.g. confirm the
  sentence names `decision.selected_candidate_id` correctly). This evaluates
  what is actually shown, but note it would have very low discriminating
  power: `_summary()` is pure deterministic string interpolation from the
  same fields it would be checked against, with no generation step that
  could introduce the kind of divergence D2 exists to catch elsewhere —
  it's closer to a code-correctness unit test on one function than a
  corpus-level faithfulness metric.
- **Option D** — leave the gap exactly as currently disclosed in Task 14
  (PERSONALIZED's D2 unavailable), no change.

No option was selected; this is a consequential decision requiring
researcher approval, not a software gap this audit is positioned to close
unilaterally.

## 6. RAG direction-level contradiction detection: analysis and outcome

`src/retrieval/grounding.py` confirmed read in full for this task.
`detect_contradiction()`/`assess_bundle()` operate purely at the
**passage level**: two retrieved passages are flagged `CONTRADICTORY`
against each other when they assert different numeric percent claims about
the same topic; `BundleGroundingAssessment.has_contradiction` is a
bundle-wide boolean. Nothing in this path maps a contradiction to a
*specific decision candidate's recommended direction* — it says "these two
passages disagree with each other," never "this contradiction affects
candidate X."

The one exception, from Task 3C, is narrower still: `PREMISES` (a
hard-coded dict keyed by `ScenarioType`, populated for **RETIREMENT only**)
and `assess_premise()` check retrieved evidence's own numeric claims against
one fixed scoring-assumption constant, independent of which candidate the
scoring engine is about to pick. `decide()`'s step 4b
(`premise_contradicted`) abstains on a genuine, verified numeric
disagreement with that one constant — still not a decision-premise mapping
in the general sense the task asks about (contradiction tied to *the
specific premise the selected candidate's recommendation depends on*).

**Confirmed, not newly discovered**: this reconfirms Task 3C's own
documented scope ("see `src.retrieval.grounding.PREMISES` for which
scenario types this can ever fire for (one, today)") and Task 11/12/14's
repeated disclosure that direction-level contradiction detection is not
implemented. No additional safe implementation was attempted: building a
passage-to-candidate mapping beyond the one already-reviewed RETIREMENT
premise would require inventing which evidence topics bear on which
candidates for every other scenario type — explicitly prohibited by this
task ("Do not invent unsupported mappings between evidence passages and
decision candidates. If a reliable mapping is unavailable, document the
limitation and minimum next step"). **Minimum next step, not performed
here**: the same kind of independently-authored rule-to-evidence mapping
exercise Task 3C already did for RETIREMENT's one premise would need to be
repeated, scenario type by scenario type, for any further scenario type
where it should apply — a new, separately-scoped task, not a closure
available within this audit's restrictions.

## 7. Five-configuration readiness matrix

| Requirement | BASELINE | RAG | PERSONALIZED_LITE | PERSONALIZED | FULL_COPILOT |
|---|---|---|---|---|---|
| Production wiring | Satisfied — `configs/baseline_v2/baseline.yaml`, Qwen2.5:7B/v2.2, registry-redirected (Task 15/16) | Satisfied — `configs/rag.yaml`, Qwen2.5:7B/v2.2 (Task 15) | Satisfied — `configs/personalized_lite.yaml`, Qwen2.5:7B/v2.2 (Task 15) | Satisfied — deterministic, `uses_model=False` (confirmed unchanged) | Satisfied — deterministic, `uses_model=False` (confirmed unchanged) |
| Model/prompt hash verified | Satisfied — digest `845dbda0ea48`, hash `0cebcd14...` | Satisfied — same digest, hash `95515dac...` | Satisfied — same digest, hash `de479e26...` | N/A (no LLM) | N/A (no LLM) |
| Runtime behavior confirmed | Satisfied — question-only, no retrieval, no tools (Task 17 preflight) | Satisfied — retrieval active, grounding persisted (Task 13/17) | Satisfied — profile context preserved (Task 17 preflight) | Satisfied — hard constraints disabled, deterministic pipeline (traced §5) | Satisfied — hard constraints enabled, deterministic pipeline |
| Schema/semantic validation | Satisfied — shared `_response_schema.py`, tested (§3) | Satisfied — same, plus RAG-specific abstain+decision rule exercised live (§3) | Satisfied — same, plus empty-decision rule exercised live (§3) | N/A — typed `CopilotDecisionArtifact`, not free text | N/A — typed `CopilotDecisionArtifact`, not free text |
| D1 coverage | Partially — information-sufficiency stratification applies (Task 5B); no grounding to check (no retrieval) | Partially — grounding-consistency checked (Task 12/13), 0 contradictions observed in Task 17's 54-case sample; direction-level contradiction NOT implemented (§6) | N/A — no retrieval | N/A — no retrieval in current configuration | N/A — no retrieval in current configuration |
| D2 coverage | Partially — free-text decision/explanation consistency + citation support (Task 12), high not-verifiable rate from classifier coverage limits | Partially — same, confirmed citation support 0/57 unsupported in Task 17 | Partially — same mechanism as BASELINE | **Blocked — gap analyzed, not closed (§5)** | Satisfied — structured claim-level `faithfulness.py`, never run on real executed data yet |
| D3 coverage | N/A — no profile | N/A — no profile | Applicable (Task 7B D1 closure); not yet run on real executed PERSONALIZED_LITE benchmark data | Applicable | Applicable |
| D4 coverage | Satisfied, with the call-vs-scenario denominator caveat (§2.1) | Satisfied, same caveat | Satisfied, same caveat | Implemented (Task 12), never exercised on real PERSONALIZED abstentions | Implemented (Task 12), never exercised on real FULL_COPILOT abstentions |
| D5 coverage | Decision reproducibility N/A (no candidate ranking) | Decision reproducibility N/A (no candidate ranking) | Decision reproducibility N/A (no candidate ranking) | **Implemented this task (§4)**, never run on real data (none exists) | **Implemented this task (§4)**, never run on real data (none exists) |
| Evidence/audit persistence | N/A / N/A | Satisfied (Task 13) | N/A / N/A | N/A / Satisfied (`CopilotAuditRecord`) | N/A / Satisfied (`CopilotAuditRecord`) |
| Reproducibility (repetition) | Measured — 100% status-consistency (Task 17) | Measured — 100% | Measured — 95% (1 classifier artifact, traced, not a real disagreement) | Not measured (deterministic — reproducibility is definitional, not empirical, for a pure function) | Not measured (deterministic) |
| Scenario comparability | Confounded by information access (Task 5B, disclosed) | Confounded, same | Confounded, same | Confounded — differs from PERSONALIZED_LITE by constraint enforcement, not just profile depth | Confounded — differs from PERSONALIZED by constraint enforcement |
| Non-clean-ablation disclosure | Present — `12_limitations.tex` (Task 15) | Present | Present | Present | Present |

No software test anywhere in this matrix establishes financial-recommendation
correctness; every "Satisfied"/"Implemented" cell above means the mechanism
exists and is unit-tested, not that it has been empirically validated
against the main benchmark, which has not run.

## 8. Remaining critical and high-priority blockers

Unchanged in kind from Task 14/14B, with one addition:

1. **(Critical, carried forward)** Model/prompt selection remains explicitly
   `DEVELOPMENT_EVALUATION_FAILED` (6/8) — Task 14B's decision #1 (proceed
   disclosed as such, revert, or test a further candidate) is still
   unresolved by the researcher.
2. **(Critical, carried forward)** Repetition policy (Task 14B decision #4)
   is still unresolved — Task 17 answered the stability question
   (single-pass is defensible on repetition-stability grounds) but the
   researcher has not yet made the policy decision itself.
3. **(High, new this task)** D4's call-level (not scenario-level)
   denominator should be explicitly decided before the main benchmark,
   where repetitions may disagree far more than they did in this 180-call
   pilot — not a blocker to starting, but a methodology choice that should
   be pre-registered rather than defaulted into.
4. **(High, carried forward)** PERSONALIZED's D2 coverage gap remains open;
   §5's four options require a researcher decision.
5. **(Medium, carried forward)** RAG direction-level contradiction detection
   remains unimplemented and, per §6, cannot be safely closed without a
   separately-scoped rule-to-evidence mapping task.
6. **(Medium, new this task)** D5's audit-completeness and
   provenance-completeness sub-metrics remain undefined; §4's options
   require a researcher decision.

## 9. Exact changes made

- **New file**: `src/evaluation/governance_metrics.py` — D5 decision-
  reproducibility (`check()`, `summarize()`, `ReproducibilityCase`). No
  existing file modified.
- **New file**: `tests/test_governance_metrics.py` — 6 tests.
- No other source, config, prompt, oracle, dataset, or manuscript file was
  touched. No historical frozen artifact was touched.

## 10. Test results

Full suite: **1130 passed, 1 skipped** (was 1124 at the end of Task 17; +6
new tests, 0 regressions).

## 11. Integrity verification

- `historical_frozen.sha256`: **168/168** clean.
- `stage_ad_and_support.sha256`: **65/65** clean (unaffected — the two new
  files are not manifest-covered, same as every other evaluation module
  added in Tasks 12/13).

## 12. Git status

Working-tree change count: **127 → 129**, exactly the two new files above.
All pre-existing modifications preserved untouched.

## 13. Main benchmark go/no-go recommendation

**NOT READY.** This task closed one well-defined gap (D5 decision
reproducibility) and thoroughly investigated four others, but none of the
investigation resolves a standing blocker from Task 14/14B, and it
surfaced two new items (the D4 denominator-granularity choice, and D5's two
undecided sub-metrics) that should be pre-registered, not defaulted,
before the main run. The recommendation is unchanged in substance from
Task 14's CONDITIONALLY READY / Task 17's deferred authorization: proceed
only after the researcher resolves the decisions in §14 below.

## 14. Consequential decisions requiring researcher approval

1. Model/prompt candidate disposition (carried forward from Task 14B #1).
2. Repetition policy for the main benchmark (carried forward from Task 14B
   #4), now informed by Task 17's stability result.
3. D4 confusion-matrix denominator: count at the call level (current
   behavior) or deduplicate to the scenario level before computing
   precision/recall/false-abstention/missed-abstention — a decision that
   only matters once repetitions can disagree, so it should be settled
   before, not after, the main benchmark is run with its chosen repetition
   policy.
4. PERSONALIZED's D2 gap: one of Options A–D in §5 (none defaulted).
5. D5's audit-completeness and provenance-completeness sub-metrics: one of
   the options in §4 for each (none defaulted); decision-reproducibility
   itself needs no further approval, since it has been implemented against
   an unambiguous, already-approved protocol definition.
6. RAG direction-level contradiction detection: whether to commission the
   separately-scoped rule-to-evidence mapping exercise named in §6, or
   accept the current passage-level-only scope as a disclosed, permanent
   limitation for this benchmark.

No model inference, benchmark execution, prompt/oracle/dataset change, or
commit occurred in this task. Stopping here per the task's own instruction.
