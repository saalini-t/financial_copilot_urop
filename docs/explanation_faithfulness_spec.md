# Stage F2: Explanations and Explanation-Faithfulness Verification

**Date:** 2026-12-11. **Status:** implemented; software-tested only. No
empirical evaluation has been run and no result here describes explanation
quality.

"Faithful" below means **agrees with the audit record**. It does not mean the
record is financially correct, that the explanation is useful to a reader, or
that the recommendation is safe.

## 1. What the audit record offers

| Used for explanations | Record field |
|---|---|
| Outcome, selected option, abstention reason and detail, fallback flag | `decision.status`, `.selected_candidate_id`, `.abstention_reason`, `.provenance` |
| Four scores and feasibility per option | `decision.candidate_evaluations` |
| Rules checked and what each ruled out | `decision.constraint_results` |
| Profile used; fields never established | `profile_fields`, `unestablished_fields` |
| Derived features | `tool_traces` |
| Missing or invalid input; failing stage | `missing_fields`, `invalid_fields`, `failed_stage` |
| Retrieval status and provenance | `retrieval`, `evidence_role` |

**Not in the record, so never claimed:** why a score has its value (formulas),
which option a rule that rejected nothing applies to, and any influence of a
retrieved passage. The ranking order is not stored either, but follows from the
scores and the sort rule.

## 2. Data flow

```
CopilotAuditRecord --> explain()  --> Explanation (list of claims)
        |                                  |
        +------------> verify() <----------+  --> one verdict per claim
                          |
                          +--> omissions(), metrics()
```

| Module | Role |
|---|---|
| `src/explanation/claims.py` | `Claim`, `Explanation`, one sentence template per predicate |
| `src/explanation/generate.py` | `explain(record)`. Reads only the record. No LLM |
| `src/evaluation/faithfulness.py` | `verify`, `omissions`, `metrics`. Does not import the generator |

Explanations are attached to FULL_COPILOT results (Stage G,
`docs/configuration_spec.md`).

## 3. What each outcome explains

| Outcome | Content |
|---|---|
| Decision | Selected option; how many options passed; its four scores; the first ranking criterion separating it from up to two runners-up; rules that ruled options out; relevant profile values and features; evidence role |
| Decision selecting a fallback | The same, plus a statement that it is a default holding action |
| Abstention: fallback only / nothing feasible | Reason; the fallback left (not offered as advice); rules; inputs; evidence role |
| Abstention: missing information | Reason and the missing fields. Nothing was computed, so nothing else |
| Abstention: evidence unavailable | Reason, retrieval status, evidence role. Scores exist but are withheld: they would read as a recommendation |
| Abstention: any other category | Recorded reason and detail |
| Error | Failing stage and invalid field names. `error_detail` is developer text and is not shown |

Unestablished fields are stated as unestablished, never as "none". Every text
ends with a fixed disclaimer, which is not a claim and is not scored.

## 4. Evidence restriction

Retrieval is an availability gate (`docs/end_to_end_integration_spec.md`
section 4.1) -- unchanged by Stage I, Task 3. The generator never reads
retrieved text, titles or scores directly; it reads the per-item status a
`src.retrieval.grounding` assessment already assigned
(`docs/paper_revision/stage_i/evidence_grounding_architecture_spec.md`).

**Legacy role (`evidence_role == "availability_gate_only"`)**, still used
by records built outside `src.pipeline.copilot` (e.g. test fixtures): the
generator lists passage IDs labelled "not used to decide"
(`evidence_retrieved`); the predicate `evidence_supports` can be expressed
but is always **contradicted**.

**Current role (`evidence_role == "grounding_assessed"`)**, used by
PERSONALIZED and FULL_COPILOT: the generator states each item's genuine
status (`evidence_relevant`, `evidence_irrelevant`, `evidence_untrusted_source`,
`evidence_contradictory`), and `evidence_supports` is generated, and can be
**supported**, only when the cited evidence id is genuinely in
`decision.evidence_references` for the selected candidate -- verified by
`src/evaluation/faithfulness.py::_evidence_supports`, not merely asserted.
Scoring, constraints and ranking still take no evidence either way: tests
confirm that changing *which document* a passage is attributed to can
change its cited status, while changing only its text/score/title (without
changing document_id) never changes the decision artifact.

**Stage I, Task 3C addition:** when `record.premise_assessment` is set and
its status is `supported` or `contradicted` (RETIREMENT only today, after
a survey of all five scenario types -- `docs/paper_revision/stage_i/
evidence_premise_grounding.md`), the generator states `premise_supported`
or `premise_contradicted`, verified against the record by
`src/evaluation/faithfulness.py::_premise_supported`/`_premise_contradicted`.
This is the one evidence-related claim whose truth can change the decision
*outcome* (abstention), not only its explanation -- everything else in this
section still only describes what was cited, never what was decided.

## 5. Claim verification

A claim is a predicate, its arguments, and the sentence rendered from them.

| Category | Predicates | Checked against |
|---|---|---|
| profile | `profile_value`, `profile_unestablished` | `profile_fields`, `unestablished_fields` |
| derived_feature | `feature_value` | `tool_traces` |
| calculation | `candidate_counts` | recount of `candidate_evaluations` |
| candidate | `selected`, `selected_is_fallback`, `candidate_score` | decision, evaluations |
| ranking | `outranks` | recomputed from the two options' scores; both must be feasible |
| constraint | `rejected` | rule ID, description, binding, rejected option |
| abstention | `abstained`, `fallback_only`, `missing_field` | decision, `missing_fields` |
| error | `failed`, `invalid_field` | `failed_stage`, `invalid_fields` |
| evidence | `retrieval_status`, `evidence_not_used`, `evidence_retrieved`, `evidence_supports`, `evidence_relevant`, `evidence_irrelevant`, `evidence_untrusted_source`, `evidence_contradictory`, `premise_supported`, `premise_contradicted` | `retrieval`, `evidence_role`, `grounding`, `premise_assessment` |

Verdicts:

- **supported:** the record shows it.
- **contradicted:** the record holds the relevant data and disagrees.
- **not verifiable:** the data is absent from the record; or the predicate is
  unknown or its arguments malformed; or the sentence differs from the template
  for its arguments (it may say something that was not checked).

Numbers are compared with tolerance 1e-9. Only *supported* counts as faithful.

**Completeness** is checked separately, because an empty explanation contains no
false claim. `omissions` lists required statements that were not correctly made:
the outcome; the fallback disclosure; the evidence role on decisions; each
missing field; each rejection on decisions and no-valid-option abstentions.

## 6. Metrics

Pooled over all claims (micro-average) unless marked per explanation. A zero
denominator gives `null`, never 0 or 1, and counts are always reported.

| Metric | Numerator | Denominator |
|---|---|---|
| Claim support rate | supported claims | all claims |
| Contradiction rate | contradicted claims | all claims |
| Unverifiable-claim rate | not-verifiable claims | all claims |
| Numerical claim accuracy | supported claims with a numeric argument | all claims with a numeric argument |
| Candidate/ranking claim accuracy | supported candidate and ranking claims | all candidate and ranking claims |
| Abstention-reason accuracy (per explanation) | abstention records whose explanation states the reason, with every reason claim supported | all abstention records. Stating no reason counts as wrong |
| Unsupported evidence-attribution rate (per explanation) | explanations with at least one `evidence_supports` claim | all explanations |
| Complete-explanation rate (per explanation) | explanations with no omissions | all explanations |

Support is also reported per category; a category with no claims is `null`.
Explanations with no claims are counted (`explanations_without_claims`), add
nothing to claim-level denominators, and still count in per-explanation ones.

The first three rates sum to 1. `docs/evaluation_protocol.md` was amended on
2026-12-11 to use the same definitions.

## 7. Software tests versus empirical evaluation

`tests/test_explanation.py` and `tests/test_explanation_mutations.py` (Stage
I, Task 4) show that the code does what this document says, including that
13/13 designed mutation categories -- incorrect amounts, interest rates,
profile facts, candidate names, reversed rankings, fabricated/incorrect
rejections, abstention reasons, fabricated evidence identifiers, claims of
support from untrusted evidence, fabricated evidence contradictions, and
omitted hard-constraint/evidence/premise claims -- are detected with zero
false negatives. See
`docs/paper_revision/stage_i/explanation_faithfulness_mutation_testing.md`
for the full catalog and claim-coverage matrix.

It is **not** evidence about explanation faithfulness in any research sense. The
deterministic generator and the verifier were written together against the same
record, so full support for generated explanations is expected by construction.
It must not be reported as a result.

An empirical evaluation would need, none of which exists yet:

1. Explanations from a source that can actually be wrong (an LLM rewording, or
   other configurations' free text).
2. A way to turn free text into claims, validated against human annotation.
3. A pre-registered scenario set and run.
4. Human raters for clarity and usefulness.
5. D2 perturbation Tests A-D for causal faithfulness.

## 8. Limitations and open decisions

- Free text cannot be verified. A paraphrased sentence is "not verifiable" even
  if true, and an attribution written only in prose is not counted in the
  attribution rate. So configurations without audit records cannot be scored.
- Faithfulness to a wrong record is still "faithful".
- Ranking claims say which score separated two options, not why the scores differ.
- Which profile fields are relevant per scenario type is a hand-written table; a
  test checks on two profiles that unlisted fields do not change the outcome.
- Wording is stiff and uses internal names; readability is unmeasured.
- **Decided:** no LLM rewording step. Today any rewording is unverifiable.
- **Open:** how to score the free text of the other configurations.
