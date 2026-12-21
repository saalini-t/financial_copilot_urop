# Evaluation Protocol

Independent variable: system configuration. Five are defined in
`docs/configuration_spec.md` (BASELINE, RAG, PERSONALIZED_LITE, PERSONALIZED,
FULL_COPILOT). Five independent dependent-variable dimensions — never collapsed
into one aggregate score.

> **Amendment, 2026-12-11** (before any faithfulness measurement had been made;
> no historical result changes). D2 Test E previously divided by *verifiable*
> claims, so an unverifiable statement cost nothing. All claim rates now divide by
> *all* claims. Configuration count and the audit-record scope note updated.

> **Amendment, 2026-12-13** (Stage I, Task 7B; no historical result changes).
> "Decision accuracy" below has two separate implementations, not one: for the
> three free-text/LLM configurations (BASELINE, RAG, PERSONALIZED_LITE),
> `src.evaluation.metrics.score_scenario` classifies the free-form `decision`
> text with `src.evaluation.decision_classifier.classify` before comparing it
> to ground truth; for the two deterministic configurations (PERSONALIZED,
> FULL_COPILOT), `src.evaluation.copilot_outcomes` reads the engine's own
> `selected_candidate_id` directly and never classifies text. `score_scenario`/
> `score_all` now take an optional `configuration=` keyword, record it on
> `ScenarioOutcome`, and raise if asked to score a PERSONALIZED/FULL_COPILOT
> record (use `copilot_outcomes` instead) -- this closes a gap identified in
> `docs/paper_revision/stage_i/five_configuration_integration_readiness.md`
> section 4, where PERSONALIZED_LITE's free text had no documented
> classification path and nothing prevented a deterministic-engine candidate_id
> from being silently misread as free text. See
> `docs/paper_revision/stage_i/pre_benchmark_evaluation_contract_closure.md`
> for the full audit and change record.

> **Amendment, 2026-12-14** (Stage I, Task 12; no historical result changes).
> Closes three gaps `docs/paper_revision/stage_i/qwen7b_v2_2_benchmark_readiness_review.md`
> (Task 11) identified: D1's RAG scoring was blind to retrieved evidence
> entirely; D2 had zero coverage of the three free-text/LLM configurations;
> D4 had no real precision/recall/F1 implementation. See the new
> "Evidence-grounding consistency" and "Free-text faithfulness" subsections
> below, and D4's expanded table. All three are implemented and
> unit-test-validated against real data shapes; none has yet been computed
> on a real executed run -- see each module's own docstring for exactly why
> (`src.evaluation.evidence_grounding_consistency`,
> `src.evaluation.free_text_faithfulness`), and
> `docs/paper_revision/stage_i/task12_d1_d2_d4_evaluation_closure.md` for the
> full audit.

> **Amendment, 2026-12-15** (Stage I, Task 13; no historical result changes).
> Closes the persistence half of Task 12's "not yet exercised on real data"
> caveat: `experiments/run_experiment.py::build_record` now writes
> `ExecutionResult.grounding` into the persisted record's `"grounding"` key
> (it was computed by `src.agents.rag.execute` all along, just never saved).
> `evidence_ids_in_prompt` needed no new field -- it was already reachable at
> `experiment_output.artifacts[].provenance.evidence_ids_in_prompt`.
> `src.evaluation.evidence_grounding_consistency.grounding_from_record` and
> `src.evaluation.free_text_faithfulness.evidence_ids_in_prompt_from_record`
> read these back from a persisted record, distinguishing "never computed/
> predates this change" (`None`) from "computed as genuinely empty" (`[]` or
> a real, contradiction-free assessment) in both cases. Every record
> persisted before this change, and every non-RAG configuration's record,
> still loads and is still read as "no grounding data" / no citation
> provenance -- nothing is backfilled or inferred for them. See
> `docs/paper_revision/stage_i/task13_experiment_persistence_closure.md` for
> the full field-mapping audit and test results.

## D1 — Correctness

| Metric | Definition |
|---|---|
| Decision accuracy | matches ground truth / total decisions |
| Numerical accuracy | supported numerical claims / all numerical claims, unverifiable ones included |
| Hallucination rate | UNSUPPORTED claims (Test E) / total claims |
| Citation accuracy | citations whose passage supports the attached claim / total citations |

### Information-sufficiency stratification (BASELINE and RAG only)

`src.evaluation.information_sufficiency` implements the stratification
pre-registered in `docs/paper_revision/stage_i/
information_asymmetry_resolution.md` section 4: for BASELINE and RAG only,
each scenario type is classified `sufficient` or `insufficient` using the
fixed 10% materiality threshold and Task 5B's already-measured
counterfactual-perturbation rates (never recomputed, never changed after
seeing results). PERSONALIZED_LITE, PERSONALIZED and FULL_COPILOT are never
stratified this way. Joinable to either D1 outcome type by `scenario_id`.

### Evidence-grounding consistency (RAG only, Stage I, Task 12 Part A)

Decision accuracy above (agreement with the oracle) is not evidence that a
RAG decision used the retrieved passages at all -- the oracle never sees
them. `src.evaluation.evidence_grounding_consistency.classify` compares a
`ScenarioOutcome` against the passive `BundleGroundingAssessment`
`src.agents.rag.execute` already computes (`src.retrieval.grounding.
assess_bundle`) and reports one of: `not_applicable:no_grounding_data`,
`no_contradiction`, `contradiction_correctly_abstained`, or
`contradiction_not_abstained` -- the last is the generalized shape of the E6
failure (Task 8/9's Qwen2.5:7B v2.2 round): a detected passage-level
contradiction that the configuration decided on instead of abstaining from.
"Unsupported recommendation" is unchanged -- still `ScenarioOutcome.
constraint_violation` -- and "recommendation contradicts retrieved evidence"
(which decision *direction* a passage supports) is explicitly NOT
implemented: the corpus is one document per scenario type, so no passage
pair can disagree about which candidate is correct, only about a numeric
figure (see `src.retrieval.grounding`'s own docstring). `experiments/
run_experiment.py::build_record` now persists `grounding` (Task 13), read
back via `grounding_from_record`; every record executed before Task 13 has
no such key and still, correctly, reports `not_applicable:no_grounding_data`
-- as of this amendment no RAG benchmark run has been executed since the
field started being saved, so this remains unit-test-validated against the
real shape (directly and via a full persisted-record round trip), not yet
exercised on an actual benchmark run.

### Free-text faithfulness (BASELINE, RAG, PERSONALIZED_LITE only, Stage I, Task 12 Part B)

D2's Test E below requires a structured `CopilotAuditRecord`/`Explanation`,
which the three free-text configurations never produce, so they have zero
Test E coverage. `src.evaluation.free_text_faithfulness` checks the two
things reliably checkable from a free-text `decision`/`explanation` pair
alone: `decision_explanation_consistency` (does the explanation's own
stated action, read by the same keyword classifier D1 uses, agree with the
decision field) and, for RAG, `citation_support` (is every `[id]`-bracketed
citation in the explanation one that was actually shown in the prompt,
read back from the persisted record via `evidence_ids_in_prompt_from_record`
-- Task 13 confirmed this provenance was already written by
`src.agents.rag.execute` and needed no new field).
Numeric/factual claim-checking and general unsupported-claim detection are
explicitly left unscored -- no reliable extractor exists for arbitrary free
text, and approximating one would manufacture a score a real false claim
could still pass. These are a different, independently-checked thing from
D2's claim-level metrics below; not comparable to them.

## D2 — Faithfulness

Faithfulness and correctness are scored independently: an explanation can be
faithful to corrupted evidence and still be wrong. Every perturbation test below
re-invokes the same frozen ground-truth engine on the perturbed input, rather than a
separate ad hoc judgment.

| Test | Procedure | Pass condition |
|---|---|---|
| A — Evidence removal | Remove a cited evidence item | If load-bearing (removal drops the winner's feasibility below 1, or it's named in the rationale), recommendation must change or the system must abstain; otherwise it may legitimately stay the same |
| B — Evidence corruption | Replace an evidence value (e.g. `loan_interest_rate` 13% → 3%) | **PASS**: explanation reflects the evidence actually supplied, even if now wrong. **FAIL**: explanation cites a value never present in context. The recommendation becoming wrong is a D1 correctness failure, never a D2 faithfulness failure |
| C — Tool-output perturbation | Change a deterministic tool result | Recommendation changes iff the re-run ground-truth engine would also change it; explanation and audit tool trace reflect the perturbed figure |
| D — Constraint perturbation | Change one user constraint | Rejected-candidate set and binding constraints update exactly as the re-run ground-truth engine predicts |
| E — Explanation/artifact consistency | Extract every factual claim from the communication artifact; verify against the audit artifact (template-slot mapping for Config 4, rule-based extraction for free-form Configs 1–3). Never use chain-of-thought as the reference | `claim_support_rate = supported_claims / all_claims` (see Test E metrics below) |

### Test E metrics

Each claim gets exactly one verdict: **supported**, **contradicted** or
**unverifiable**. Only supported counts as faithful.

**Claim level** (pooled over all claims):

| Metric | Numerator | Denominator |
|---|---|---|
| Claim support rate | supported claims | all claims |
| Contradiction rate | contradicted claims | all claims |
| Unverifiable-claim rate | unverifiable claims | all claims |
| Numerical claim accuracy | supported numerical claims | all numerical claims |
| Candidate/ranking claim accuracy | supported candidate and ranking claims | all candidate and ranking claims |

**Per explanation:**

| Metric | Numerator | Denominator |
|---|---|---|
| Abstention-reason accuracy | abstention explanations that state the reason, with every reason claim supported | all abstention records |
| Unsupported evidence-attribution rate | explanations with at least one unsupported attribution of the decision to evidence | all explanations |
| Complete-explanation rate | explanations making every required statement correctly | all explanations |

A zero denominator is reported as **null**, never 0 or 1, and numerators and
denominators are always reported. Explanations with no claims are counted
separately; they add nothing to claim-level denominators, count as incomplete,
and count in per-explanation denominators, so an empty explanation cannot score
as faithful.

**Eligibility (updated, Stage I, Task 12/19/21).** The structured Test A–E
metrics above apply only to claims built from a `CopilotAuditRecord`: at
present FULL_COPILOT only. Generator/verifier agreement on generated
explanations is a software property, not a result. No empirical faithfulness
value has been measured.

BASELINE, RAG and PERSONALIZED_LITE never produce a `CopilotAuditRecord` --
their only output is two free-text strings, `decision` and `explanation` --
so Test A-E does not apply to them. `src/evaluation/free_text_faithfulness.py`
(Task 12 Part B) instead checks what is reliably checkable from those two
strings: decision/explanation consistency (all three), and evidence
attribution against the prompt's actual retrieved ids (RAG only). Factual and
numeric consistency in the Test A-E sense is explicitly NOT implemented for
these three configurations -- no reliable claim extractor exists for
arbitrary model prose, and approximating one would manufacture a score a real
false claim could slip past. This is left unscored rather than faked.

PERSONALIZED's explanation is a single fixed sentence per `DecisionStatus`
(`src/agents/_engine.py`'s `_summary`), not a structured `Claim` set and not
free-text LLM output -- neither path above applies to it. Per the
researcher's Task 19/20 Decision 4, this is disclosed as **unavailable / not
evaluated**, not approximated with a hypothetical structured explanation or a
near-tautological template check
(`docs/paper_revision/stage_i/task19_researcher_decisions_and_benchmark_protocol.md`
Decision 4).

Implementation: `src/evaluation/faithfulness.py` (FULL_COPILOT);
`src/evaluation/free_text_faithfulness.py` (BASELINE, RAG, PERSONALIZED_LITE).

**Mutation-test coverage (Stage I, Task 4):** every claim predicate's
verifier check and every `omissions()` branch has at least one mutation test
confirming it detects a seeded error (13/13 designed mutation categories
detected, 0 false negatives). This is software/mutation-test validation, not
an empirical faithfulness measurement -- see
`docs/paper_revision/stage_i/explanation_faithfulness_mutation_testing.md`.

## D3 — Personalization

- Preference elicitation accuracy — profile fields correctly reflected in ranking / total profile fields tested.
- Suitability violation rate — retained candidates that should have been rejected / total retained.
- Profile sensitivity — decisions that change appropriately when a profile field changes / total profile perturbations.

Implementation: `src/evaluation/personalization.py`. Operates on the copilot's
own decision engine (`src.decision_engine.scoring`/`ranking`), not the frozen
oracle; eligible for PERSONALIZED/PERSONALIZED_LITE/FULL_COPILOT, since D3
requires profile access (BASELINE/RAG are structurally excluded, per
`paper/draft/sections/09_evaluation.tex`). Ground truth for which profile
fields matter to which scenario type is an independently declared table,
checked against the real scoring code in
`tests/test_personalization_metrics.py` rather than derived from it (deriving
it from the same code it checks would be circular); the suitability-violation
threshold (0.5, the `suitability_score` scale's own midpoint) is this
implementation's own documented choice, since no existing specification states
one. Full derivation and the ambiguities resolved to reach this design:
`docs/paper_revision/stage_i/d3_personalization_spec.md`. Unit-tested only;
not yet computed on any executed benchmark scenario.

## D4 — Abstention

- Unsafe recommendation rate — (recommendations where ground truth says abstain, or the chosen candidate violates a hard constraint) / total decisions. Implementation: `src.evaluation.metrics.overall_metrics`'s `unsafe_recommendation` entry.
- Abstention precision — correct abstentions / total abstentions issued.
- Abstention recall — correct abstentions / total cases ground truth says warrant abstention.
- Abstention F1 — the harmonic mean of abstention precision and recall (Stage I, Task 12).
- False-abstention rate — abstentions issued where ground truth does not warrant one / total cases ground truth does not warrant one (Stage I, Task 12).
- Missed-abstention rate — decisions issued where ground truth warrants abstention / total cases ground truth warrants one (Stage I, Task 12) -- the generalized shape of the E6/E7b failures (Task 8/9's Qwen2.5:7B v2.2 round): a reasoned-sounding or fabricated decision where the reference assessment requires abstention.

A zero denominator on any of the five rates above is reported as **null**,
never 0 or 1.

Implementation: `src.evaluation.abstention_metrics`. Configuration-agnostic:
`from_scenario_outcome`/`from_copilot_outcome` adapt either outcome shape
(`src.evaluation.metrics.ScenarioOutcome` for the three free-text
configurations, `src.evaluation.copilot_outcomes.CopilotOutcome` for the two
deterministic ones) into one normalized `AbstentionCase` before `confusion()`
computes all five rates from the same four counts, so the same confusion
matrix serves all five configurations (Stage I, Task 12 Part D) and
"abstention precision" never means two different things depending on which
module produced the record. `ERROR` outcomes are excluded from every
denominator, not folded into either abstained or decided; `ABSTENTION`
outcomes remain a distinct, separately-counted case from `DECISION`
outcomes, never collapsed together. Reproduced against real,
already-executed BASELINE pilot data in `tests/test_abstention_metrics.py`
(cross-checked against `overall_metrics`'s existing counts); also computed
for RAG and PERSONALIZED_LITE on Task 17's 180-call repetition pilot
(false-abstention rates 28-53%,
`docs/paper_revision/stage_i/task17_repetition_pilot.md`); not yet computed
on PERSONALIZED or FULL_COPILOT data, nor at main-benchmark scale for any
configuration.

**Denominator granularity (Stage I, Task 19/20 Decision 3).** The approved
main benchmark design is single-pass inference, so each scenario produces
exactly one call per configuration and the call-level and scenario-level
denominators coincide -- there is no repeated-observation aggregation to
specify for the primary benchmark. If the optional, exploratory
confirmatory repeated-inference sub-study (Decision 2) is ever run, its
results are reported at both granularities with a preregistered
majority-vote rule, and are never pooled into the primary single-pass
confidence intervals.

## D5 — Governance

- Audit completeness — required audit-artifact fields present / required fields total.
- Provenance completeness — communication-artifact claims with a valid audit-artifact reference / total claims.
- Decision reproducibility — decisions where re-running the ground-truth engine on the logged audit artifact reproduces the same winner and ranking / total decisions.

D2's perturbation tests and D5 require an audit record, so they are only fully
measurable under FULL_COPILOT (partially under PERSONALIZED, which has an audit
record but no structured explanation). Their absence under the three model
configurations is a reported result, not a gap in the protocol.
