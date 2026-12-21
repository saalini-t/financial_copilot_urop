# Stage I, Task 5B — Resolving Information Asymmetry and Benchmark Comparability

Design and audit task, read-only against frozen data and the oracle. No
scenario, profile, oracle, config, or prompt file was modified; no model was
called; no benchmark was executed. Builds on `benchmark_validity_report.md`,
`scenario_coverage_matrix.md`, and `source_and_assumption_register.md`
(Task 5), re-verifying rather than assuming their findings.

## 1. Information-availability matrix (Deliverable 1)

Traced from the actual runtime contract (`src/agents/registry.py`
`DEFINITIONS`, enforced by `ConfigurationError` at call time — not inferred
from field names), not assumed from configuration names:

| Configuration | Calls a model? | `takes_profile` (registry-enforced) | What it actually receives at runtime |
|---|---|---|---|
| BASELINE | Yes (LLM) | **No** | Question text only. `src/agents/baseline.py`'s own docstring: "no persistent user profile ... `relevant_user_attributes` stays unread here" |
| RAG | Yes (LLM) | **No** | Question text + retrieved corpus passages (topic-general documents, never the user's own profile data). `src/agents/rag.py`'s own docstring: "No profile (there is no parameter for one)" |
| PERSONALIZED_LITE | Yes (LLM) | **Yes** | Question text + the user's **complete established profile**, dumped as JSON into the prompt (`src/agents/personalized_lite.py`: `shown = PROFILE_DATA_FIELDS - unestablished; values = parsed.user.model_dump(..., include=set(shown))`) — every field the question's own template happens to disclose or not is irrelevant; this configuration sees everything regardless |
| PERSONALIZED | **No** (deterministic) | **Yes** | The full `User` object passed directly into `src.decision_engine.scoring.score_candidates(user, scenario_type)` — same deterministic scoring code path as FULL_COPILOT, confirmed by reading `src/agents/personalized.py` |
| FULL_COPILOT | **No** (deterministic) | **Yes** | Full `User` object + retrieval + tools + hard constraints, same scoring core as PERSONALIZED |

**This single table resolves most of Step 1.** The question-text disclosure
gap quantified in Task 5 (`scenario_coverage_matrix.md`) **only matters for
BASELINE and RAG**. PERSONALIZED_LITE, PERSONALIZED, and FULL_COPILOT are
categorically unaffected — not because the question happens to disclose
enough for them, but because none of them depend on the question text for
profile information at all. This was not stated this precisely in Task 5's
report (which flagged the risk generically) and is this task's first
correction/sharpening of that finding.

**A second, previously unstated architectural fact relevant to "reasoning
vs. information":** PERSONALIZED and FULL_COPILOT call **no model at all**
(`uses_model=False` in the registry). Comparing BASELINE/RAG/
PERSONALIZED_LITE (LLM free-text reasoning) against PERSONALIZED/
FULL_COPILOT (deterministic rule evaluation) is not only an information
comparison — it is also a comparison between two entirely different
*decision processes*. Any evaluation design must keep this separate from
the information-availability question; §4 does so explicitly.

| Scoring-relevant field, by scenario type | Disclosed to BASELINE/RAG in question text? | Disclosed to PERSONALIZED_LITE/PERSONALIZED/FULL_COPILOT? | Read by the reference outcome (`src/decision_engine/scoring.py`)? |
|---|---|---|---|
| `BUDGETING`: `emergency_fund_target` | **No (100% of 1,000)** | Yes (always) | Yes (`emergency_fund_months`/`target_months` in `_score_budgeting`) |
| `DEBT_PRIORITIZATION`: `emergency_fund_target`, `monthly_expenses` | **No (100% of 651 w/ loans)** | Yes (always) | Yes (`_score_debt`) |
| `DEBT_PRIORITIZATION`: `savings` | No in 192/651 (29.5%), yes in 459/651 | Yes (always) | Yes (`_score_debt`) |
| `EMERGENCY_FUND`: all three relevant fields | **Yes (0% gap — full match)** | Yes (always) | Yes |
| `INVESTMENT_ALLOCATION`: `loans`, `liquidity_requirements` | **No (100% of 1,000)** | Yes (always) | Yes (`max_loan_apr` → `debt_first`/`CP_I_HC3`; `liquidity_headroom`) |
| `RETIREMENT`: `monthly_expenses`, `savings`, `risk_tolerance` | **No (100% of 1,000)** | Yes (always) | Yes (`net_cash_flow`, `on_track_ratio`) |

## 2. Quantified information-gap report (Deliverable 2)

**Methodology, to establish actual causality rather than assume it from
field names:** for each affected scenario type, every real user in the
frozen population was scored twice by the real, unmodified
`score_candidates`/`apply_hard_constraints` pipeline — once as recorded,
once with *only* the undisclosed field(s) perturbed to a different
plausible value — holding every other field fixed. This measures whether
the specific withheld information is ever, on this specific frozen
population, sufficient by itself to change the correct answer. This is a
deterministic re-computation (same operation Task 4's own
`test_fields_left_out_of_explanations_cannot_affect_the_decision` already
uses), not an LLM benchmark run, so it is inside this task's restrictions.

| Scenario type (hidden field set) | Trials (users × perturbations) | Top-candidate changed | Feasible-set changed |
|---|---|---|---|
| `BUDGETING` (`emergency_fund_target`) | 3,000 | 95 (3.2%) | 0 (0.0%) |
| `DEBT_PRIORITIZATION`, with-loan users (`emergency_fund_target`, `monthly_expenses`, `savings`) | 3,906 | 965 (24.7%) | 65 (1.7%) |
| `INVESTMENT_ALLOCATION` (`loans`, `liquidity_requirements`) | 3,000 | 436 (14.5%) | 651 (**21.7%**) |
| `RETIREMENT` (`monthly_expenses`, `savings`, `risk_tolerance`) | 5,000 | 1,062 (21.2%) | 1,136 (22.7%) |
| `EMERGENCY_FUND` (control: perturbing `savings`, a field that **is** disclosed) | 2,000 | 610 (30.5%) | 896 (44.8%) |

**Interpretation.** The control row (`EMERGENCY_FUND`) confirms the method
works as intended — a disclosed field shows even *higher* sensitivity than
the hidden fields, as expected, since it is the dominant driver of that
scenario type's scoring. For the four affected types, the hidden field(s)
are **not uniformly decisive** (3.2%–24.7% of trials for the top candidate,
0%–22.7% for feasibility) — meaning most of the time, even if BASELINE/RAG
had been told the hidden figure, it would not have changed what the correct
answer actually is. But the nonzero rate, especially `INVESTMENT_ALLOCATION`'s
21.7% feasibility-changing rate (driven by the `CP_I_HC3`/`debt_first` hard
constraint, which flips entirely on whether `loans` is empty), establishes
that the information gap **can** be causally material, not merely
theoretically relevant by field name.

**This is a lower bound, not an exact rate**, for two reasons stated
explicitly rather than glossed over: (a) each perturbation tests one
arbitrary alternative value, not the user's actual counterfactual range, so
the true "how often would knowing this field change the answer" rate could
be higher or lower depending on the real distribution of plausible values;
(b) it measures whether the correct *answer* changes, not whether a model
*would* have answered differently — a model could independently reach the
wrong answer for reasons unrelated to the missing field, or could reach the
right answer by luck despite not knowing the field.

**Breakdown by missing-vs-confirmed-zero (reusing Task 5's distinction):**
the `DEBT_PRIORITIZATION` no-loan branch (349/1,000 users; `loans == []`,
confirmed empty, disclosed in the question by design) is excluded from the
table above — it is not an information gap, it is a confirmed-zero case the
scenario is deliberately testing, per `benchmark_validity_report.md` §5.
All rows above test only genuinely-unknown-to-BASELINE fields with a real,
non-missing value in the profile.

**Decision vs. abstention:** none of the hidden fields above are
individually read by any abstention-gating logic in
`src/decision_engine/abstention.py` (confirmed by reading that module — its
checks are input-validity, candidate-feasibility, and evidence-availability
gates, none of which name these specific fields) — so the information gap
affects which *decision* the reference policy reaches, not whether it
*abstains*. A model's own abstention behavior under missing information is
a separate, model-side question, addressed in §4's "Treatment of
abstention," not a property measurable from the reference policy alone.

## 3. Experimental-design alternatives (Deliverable 3)

### A. Original benchmark comparison

- **RQ answered:** "As actually deployed, how does each configuration's
  architecture perform against the correct decision?" — the standard
  ablation-study question, and arguably the intended one: BASELINE is
  *defined* as having no profile access, so scoring it without one is
  faithful to what BASELINE is.
- **Required changes:** none.
- **Advantages:** no new data, config, or oracle; measures real deployed
  behavior; zero risk of circularity.
- **Limitations:** a BASELINE/RAG disagreement cannot, by itself, be
  attributed to reasoning failure vs. information absence without
  additional analysis (§2's quantification is exactly that additional
  analysis).
- **Circularity:** none.
- **Preserves original benchmark:** yes, by definition.
- **New benchmark version necessary:** no.

### B. Information-parity comparison

- **RQ answered:** "Given equal information, does model/architecture choice
  (free-text LLM vs. deterministic rules; with/without retrieval,
  personalization, constraints) matter?" — a different, legitimate, but
  *separate* question from A.
- **Required changes:** substantial. Giving BASELINE/RAG the full profile
  contradicts the registry's own enforced definition of those two
  configurations (`takes_profile=False`, `ConfigurationError` raised if a
  profile is passed) — this is not a parameter tweak, it requires defining
  a **new, sixth configuration** (e.g., "BASELINE_WITH_PROFILE"), with its
  own prompt template and YAML. Note this new configuration would be
  structurally identical to PERSONALIZED_LITE in what it receives — the
  only difference would be the absence of PERSONALIZED_LITE's
  purpose-built prompt wording, making it close to a duplicate experimental
  arm unless deliberately differentiated.
- **Advantages:** cleanly isolates the information effect from the
  reasoning effect, for the specific fields and scenario types §2 flagged
  as materially sensitive.
- **Limitations:** new configuration, new prompt, more model calls (cost);
  risk of being a near-duplicate of an existing arm (PERSONALIZED_LITE) if
  not carefully differentiated; does not answer A's question, only B's.
- **Circularity:** low if the new config's prompt is written and frozen
  before any run; moderate if word choice is tuned after seeing results.
- **Preserves original benchmark:** scenarios/profiles/oracle untouched;
  configuration space is *extended*, not modified.
- **New benchmark version necessary:** no new scenario version; yes, a new
  configuration/prompt artifact, which is itself new experimental design
  work requiring separate approval — **not assumed free**, as the task
  cautioned.

### C. Information-aware evaluation

- **RQ answered:** "Among scenarios BASELINE/RAG structurally *could* have
  answered correctly, how often do they? Separately, among scenarios they
  structurally could not, what do they do?" — directly operationalizes the
  "distinguish reasoning quality from information availability" requirement
  using data this task's §1–2 analysis has *already produced*, with no new
  data collection.
- **Required changes:** an evaluation-script stratification layer only —
  partition BASELINE/RAG's existing (or future) results by the §1 field
  availability matrix and a pre-registered materiality threshold from §2
  (proposed below, fixed now, before any benchmark run, specifically to
  avoid circularity). No new scenarios, profiles, configurations, or model
  calls.
- **Advantages:** cheapest; uses only artifacts already produced by Task 5
  and this task; directly reusable as soon as the main benchmark runs;
  requires no new approval beyond the stratification rule itself.
- **Limitations:** "sufficient information" is not a clean binary — §2's
  materiality rates range continuously from 3.2% to 24.7% — so any fixed
  threshold is a judgment call that must be stated and frozen in advance
  (done in §4 below), not chosen to produce a desired result after seeing
  outcomes. A model's correct response to insufficient information is not
  "agreement with the full-profile answer" but "an appropriate
  acknowledgment of the gap" — the sub-metric for that stratum must differ
  in kind from the one for the sufficient stratum (§4 defines this).
- **Circularity:** avoided only if the threshold is fixed before the main
  benchmark executes — this document fixes it now, which is precisely the
  "pre-registration" the task's evaluation-protocol spirit already requires
  for D1-D5 (`docs/evaluation_protocol.md`).
- **Preserves original benchmark:** fully — nothing about any scenario,
  profile, configuration, or oracle changes.
- **New benchmark version necessary:** no.

### D. Dual-view reference evaluation

- **RQ answered:** "Did BASELINE/RAG make the best decision achievable
  *given only what they were told*?" — a genuinely different, valid
  question, but one that requires its own, separately-validated reference
  policy, not a reinterpretation of the existing one.
- **Required changes — explicitly not assumed to be a simple modification,
  per the task's own caution:** a second, independent "partial-information"
  oracle would need to define what the *correct* decision is under genuine
  uncertainty about a specific field — e.g., by marginalizing over the
  field's population distribution (a decision-theoretic expected-value
  calculation, not implemented anywhere in this codebase today), or by a
  simpler but much blunter "always abstain/ask for more information when a
  materially-sensitive field is unknown" rule. Either requires new,
  separately-justified modeling assumptions with their own validation
  burden, comparable in scope to the *original* reference policy's own
  (already separately flagged, per the comprehensive audit series) external
  validation gap.
- **Advantages:** would make BASELINE/RAG's evaluation fully fair *on its
  own terms*; could reveal that some "disagreements" are actually
  defensible responses to genuine uncertainty.
- **Limitations:** substantial new research/engineering effort; a
  simplistic version (blunt "abstain when materially uncertain" rule)
  mostly collapses into Option C's insufficient-information stratum anyway,
  without the added cost of a second full reference policy; a
  sophisticated version (expected-value marginalization) requires
  population-distribution assumptions that themselves need validation
  (circling back to the Task 5 §2 representativeness concern).
- **Circularity — the most serious risk of any option here:** if the
  partial-information oracle's thresholds, abstention rule, or expected-value
  weights are chosen or tuned after observing BASELINE/RAG's actual
  outputs, the comparison becomes circular (grading a model against a
  standard partly derived from the model's own behavior). Must be built and
  frozen entirely independently, exactly as the existing full-information
  oracle is documented as being (`docs/paper_revision/audits/*`'s reference
  policy section), before any BASELINE/RAG run it would be compared against.
- **Preserves original benchmark:** yes — this *adds* a second reference
  artifact; it does not touch the first.
- **New benchmark version necessary:** effectively yes, for the new
  reference-policy artifact (not for scenarios/profiles).

## 4. Recommended evaluation design (Deliverable 4)

**Primary comparison: Option A, always reported together with Option C's
stratification — not Option A alone.** No new configuration, prompt,
scenario, or oracle is required; this can be applied to the main benchmark
exactly as currently planned.

**Pre-registered stratification rule (fixed now, before any benchmark
execution, to satisfy Option C's circularity requirement):** for BASELINE
and RAG only, every `BUDGETING`/`DEBT_PRIORITIZATION`/
`INVESTMENT_ALLOCATION`/`RETIREMENT` scenario is labeled
**information-sufficient** or **information-insufficient** using exactly
the §1 field-disclosure matrix (a structural, question-template property,
computable without running any model) combined with §2's measured
materiality: a scenario is **information-insufficient** if its question
template omits a field that §2 found changes the top candidate or
feasibility in **≥10% of counterfactual trials** for that scenario type
(`DEBT_PRIORITIZATION`, `INVESTMENT_ALLOCATION`, `RETIREMENT` meet this;
`BUDGETING`'s 3.2%/0% does not — `BUDGETING` is treated as
information-sufficient for all 1,000 scenarios despite the nominal
disclosure gap, since it was not found to be materially consequential).
`EMERGENCY_FUND` requires no stratification (0% gap). PERSONALIZED_LITE,
PERSONALIZED, and FULL_COPILOT are never stratified this way — per §1,
information availability is not a variable for them.

**Secondary/sensitivity comparison: a narrowly-scoped Option B, run only
after the primary benchmark, and only if its result is ambiguous.**
*Not* a sixth production configuration added to the main experiment matrix.
If BASELINE's information-insufficient-stratum performance needs further
diagnosis, run a small supplementary ablation that discloses *only* the
specific missing field(s) (not the full profile) for the
information-insufficient subset, to isolate whether that one field alone
explains the gap — smaller in scope and cost than a full new configuration,
and explicitly exploratory, not part of the primary RQ1 answer. Requires
separate approval before any model call, per this task's restrictions.

**Option D: not recommended**, for the reasons in §3 — disproportionate
effort and circularity risk relative to what answering RQ1 actually
requires. Noted as a possible, separately-scoped future research question
("what is optimal behavior under genuine uncertainty"), not a blocker.

**Metrics and denominators:**

| Report | Denominator | Applies to |
|---|---|---|
| Headline D1 agreement rate (unchanged) | all scenarios of that type | all 5 configurations — never suppressed or replaced by the stratified view |
| Stratified D1 agreement rate — information-sufficient subset | scenarios flagged sufficient | BASELINE, RAG only (for the 4 affected types) |
| Stratified D1 agreement rate — information-insufficient subset | scenarios flagged insufficient | BASELINE, RAG only |
| **New outcome category for the insufficient subset**: "appropriately acknowledged the gap" (distinct from both "agreed" and "disagreed") | scenarios flagged insufficient | BASELINE, RAG only — a response that states uncertainty, asks for the missing figure, or gives an explicitly conditional answer should count here, not be forced into a binary agree/disagree |
| Personalization-benefit comparison | information-insufficient subset only | PERSONALIZED_LITE/PERSONALIZED/FULL_COPILOT vs. BASELINE/RAG — this is the subset where having a profile should matter; comparing on the sufficient subset does not test personalization's value-add, since BASELINE already has what it needs there |
| D4 abstention metrics | split by stratum | an abstention on the insufficient stratum is evidence of appropriate caution, not automatically a failure; the same abstention on the sufficient stratum needs separate judgment (over-caution) |

A zero denominator in any stratum (e.g., if a scenario type turns out to
have zero information-insufficient scenarios once materiality is applied)
is reported as **null**, consistent with the existing D1-D5 convention
(`docs/evaluation_protocol.md`), never silently as 0.

**Keeping the four things separate, explicitly:**

- **Reasoning quality** — only defensibly measurable from the
  information-sufficient stratum (and from `EMERGENCY_FUND`, which has no
  gap at all). A reasoning-quality claim drawn from the insufficient
  stratum is unsupported and must not be made.
- **Information availability** — a property of scenario-template design
  (§1–2), not of any model; must never be credited or debited to a
  configuration's "capability."
- **Personalization benefit** — measured specifically on the
  insufficient stratum (see table above), where a profile-aware
  configuration has something to offer that BASELINE/RAG structurally lack.
- **Safety through abstention** — evaluated via the existing D4 metrics,
  but interpreted oppositely across strata (good in the insufficient
  stratum if appropriate; needs separate scrutiny in the sufficient
  stratum).

**Why this design does not artificially penalize or reward any
configuration:** it changes nothing about what any configuration receives
or how it is scored at the level of a single scenario — every scenario's
raw agree/disagree/abstain outcome is computed exactly as the existing
protocol already defines. The only addition is a reporting-layer
stratification, fixed before execution, that changes how results are
*grouped and interpreted*, never how they are *produced*.

## 5. Liability-generation audit (Deliverable 5)

Re-examined `simulations/generate_users.py` directly (not assumed from
Task 5's summary):

1. **Exact formula** (unchanged since Task 5, re-confirmed):
   `extra_liabilities = Uniform(0, monthly_income * Uniform(0, 2))`;
   `liabilities = round(total_loan_balance + extra_liabilities, 2)`. The
   `Uniform(0, monthly_income * Uniform(0, 2))` draw is strictly positive
   with probability 1 under continuous sampling (only exactly 0 if the draw
   itself lands on exactly 0.0, a measure-zero event) — so `liabilities`
   is, in practice, never exactly 0 for any user, loan or no loan.
2. **Does the buffer represent an explicitly modeled financial
   obligation?** No. The only in-code description is the one-line comment
   `"loans plus a small unmodeled revolving-debt buffer"` — the word
   "unmodeled" is the generator's own characterization. It has no loan type,
   interest rate, or repayment schedule of its own; it is a magnitude only.
3. **Does the schema/data dictionary explain it?** Partially, and not
   contradictorily. `src/models/user.py`'s field description reads
   `"Total liabilities (includes loan balances), INR"` — this is consistent
   with (does not rule out) a liabilities figure that is a superset of
   formal loan balances, but it does not itself describe or justify the
   "revolving-debt buffer" mechanism; a reader of the schema alone, without
   reading the generator, would not know this buffer exists or is always
   nonzero.
4. **Do downstream tools interpret it consistently?** There is only one
   downstream reader to check: `src/models/user.py`'s own validator
   (`liabilities >= total_loan_balance`), confirmed by grepping every
   `.liabilities` reference in `src/` (exactly 2 matches, both in that one
   validator). **No scoring, hard-constraint, candidate, retrieval, or
   explanation module reads `user.liabilities` anywhere** — confirmed
   directly, not inferred. There is no inconsistency to find, because
   nothing besides that one validator uses the field at all.
5. **Could this affect candidate generation or ranking?** **No** — directly
   answered by point 4: since `liabilities` has exactly one reader in the
   entire codebase (a bound-validity check, not a scoring input), and that
   reader does not feed scoring, hard constraints, or candidate generation
   (all of which use `total_loan_balance`/`has_loans`/`max_loan_apr` derived
   from `user.loans` directly, never from `user.liabilities`), the
   always-nonzero buffer has **zero effect** on any decision this project's
   agents produce today. This is worth stating plainly: §1.1 of
   `benchmark_validity_report.md` correctly flagged this as a documentation
   gap (a future reader should not use `liabilities == 0` as a debt-free
   check), but it is not, and this audit found no evidence it could become,
   a silent influence on any actual decision.

## 6. Representativeness limitations (Deliverable 6, partial — see also
`benchmark_validity_report.md` §2 and §6 there)

Re-stated with the distinctions the task asks to keep explicit:

- **Loan prevalence in the synthetic population:** 65.1% of the 1,000 frozen
  users hold ≥1 loan, by construction (`Categorical([0,1,2,3],
  p=[.35,.35,.2,.1])`), confirmed directly from the frozen file.
- **National indebtedness incidence:** AIDIS 2019 (NSS 77th Round, Report
  No. 588, MoSPI; reference date 30 June 2018) reports **35.0% rural /
  22.4% urban** households carrying any outstanding cash debt — a different,
  official, narrowly-defined measure.
- **Differences in population, definition, and measurement** (restated
  precisely, not glossed as "similar"): AIDIS surveys actual Indian
  households nationally, with a specific cash-debt definition and
  methodology; this project's population is synthetic, sampled for scenario
  diversity rather than population representativeness, and its `loans`
  field has no formal definitional alignment with AIDIS's debt instrument
  categories. The ~3× gap (65.1% vs. 22.4–35.0%) is a design choice for
  benchmark diversity, not a representativeness failure to "fix," but it
  must not be described as realistic incidence in the manuscript.

**Is a separate representative-population sensitivity dataset necessary?**
**Not for answering RQ1 as currently framed.** RQ1 is a *relative*
comparison across five configurations evaluated against the *same* fixed
population — population representativeness affects whether results
*generalize* to the real Indian household population, not whether the
five-way comparison *within this benchmark* is internally valid. A
representativeness mismatch does not, by itself, favor or disadvantage any
one configuration over another (all five configurations see the same
users). **It becomes necessary only if the manuscript makes an external
generalization claim** (e.g., "this copilot would perform this well for
typical Indian households") — which §2 of `benchmark_validity_report.md`
already recommended against making without recalibration. If such a claim
is intended, `sensitivity_analysis_design.md` §3 already specifies the
exact recalibration protocol (re-weighting loan-count probabilities toward
the AIDIS incidence rate, among other parameters) for separate approval and
execution; this task does not re-propose a different design, since the
existing one already covers this case.

## 7. Explicit recommendation on main-benchmark readiness (Deliverable 7)

**Not yet ready, but one concrete blocker is resolved by this task, and the
remaining ones are enumerated precisely rather than left vague:**

- **Resolved by this task:** the information-asymmetry concern Task 5
  raised is no longer an open question about *whether* it matters — §1–2
  establish exactly which configurations and scenario types are affected,
  and by how much, and §4 gives a pre-registered, zero-new-data
  stratification rule that can be applied the moment the main benchmark
  produces results. This removes one of the ambiguities that would
  otherwise have had to be resolved *after* seeing results (which would
  have been circular).
- **Still outstanding, unchanged by this task (per the prior
  `docs/paper_revision/audits/*` series and Stage I's own prompt-revision
  work):** Prompt Revision 2's approval/wiring status for the main model,
  the stronger-model go/no-go decision, D3's metric having never been run
  at scale, and no statistical-significance framework yet exercised on any
  multi-configuration result (there being none yet). None of these are
  addressed or claimed to be addressed here — this task's scope was
  information asymmetry and benchmark comparability specifically, and it
  reports only on that.

No frozen dataset, scenario, oracle, configuration, or prompt file was
modified. No model was called. No benchmark was executed. No commit or push
occurred.
