# Stage F: End-to-End Integration

**Date:** 2026-12-11. **Status:** implemented. Software integration only: no
model was called, no experiment was run, and no result here says anything about
the quality of a recommendation.

## 1. Stage naming (reconciled)

Earlier documents used "Stage F" for explanation work and "Stage G" for agent
wiring. The author has since defined Stage F as end-to-end integration. This
table is authoritative; letters from G onward keep their earlier meaning so
existing references stay valid. The planning documents were updated to "F2" on
2026-12-11. Three hashed files could not be edited and keep the old wording:
`docs/personalization_integration_spec.md` (line 305),
`docs/retrieval_integration_spec.md` (line 306) and the stage range in
`src/decision_engine/contracts.py` (line 12). Dated log entries in
`docs/research_execution_status.md` are left as written.

| Stage | Meaning | State |
|---|---|---|
| E | Abstention and decision behaviour | Implemented |
| **F** | **End-to-end integration:** one deterministic pipeline from raw input to audit record | Implemented (this document) |
| **F2** | Explanation and governance (formerly "Stage F"): explanation generation, claim validation, faithfulness check | Implemented (`docs/explanation_faithfulness_spec.md`) |
| G | Agent integration: the five configurations | Implemented (`docs/configuration_spec.md`) |
| H onward | Unchanged | Not started |

## 2. Scope

In: input validation, personalization context, evidence retrieval, candidate
generation, scoring, hard constraints, ranking, abstention, audit record.

It is the **FULL_COPILOT path only**: every module on, no toggles. (Since Stage
G the same pipeline also runs PERSONALIZED, without the constraint module.)

Out: any LLM call, explanation text, claim validation, the configuration ladder,
changes to `src/agents/`, `ExperimentOutput` conversion.

## 3. Data flow

```
ExperimentInput (scenario_id, scenario_type, user_id, question)
raw profile (dict or User)
        |
 [1] input      question, top_k, read_profile (missing / null / invalid), user_id match
        |            invalid -> ERROR            missing fields -> ABSTENTION
 [2] profile    assemble_profile_context -> fingerprint, fields, derived features
        |            derived features -> tool traces
 [3] retrieval  RetrievalAdapter.retrieve(question), then grounding.assess_bundle
        |            SUCCESS -> pass;  otherwise -> abstain (availability gate, unchanged).
        |            Grounding (Stage I Task 3) assesses relevance/trust/contradiction;
        |            still never affects scoring, constraints or ranking.
 [4] candidates generate + score (catalogue order)       score_candidates
 [5] constraints apply_hard_constraints -> feasibility + ConstraintRecords
 [6] decision   abstention.decide (ranking + Stage E checks)
        |
 CopilotAuditRecord  --persist_audit_record-->  <dir>/full_copilot/<experiment_id>.json
```

## 4. Integration boundaries

| Boundary | From -> to | Contract | Note |
|---|---|---|---|
| B1 | caller -> pipeline | `ExperimentInput`, raw profile, `run_id`, `ExecutionMetadata` | Same shape as the agent `run()` signature, for Stage G |
| B2 | raw profile -> `User` | `read_profile` (`src/pipeline/profile_input.py`) around `validate_profile` (Stage D, unchanged) | Section 5 |
| B3 | `User` -> context | `assemble_profile_context` (Stage D) | Recorded for audit; scoring reads `User` directly |
| B4 | question -> evidence | `RetrievalAdapter.retrieve` (Stage C) | Only the question is sent, never the profile |
| B5 | `User` -> evaluations | `score_candidates`, `apply_hard_constraints` (Stage B) | Financial tools are called inside these |
| B6 | evaluations -> outcome | `decide` (Stage E) | Behaviour unchanged |
| B7 | outcome -> audit | `CopilotAuditRecord` | Wraps `CopilotDecisionArtifact` unmodified |
| B8 | audit -> evaluation | `record.decision` -> `copilot_outcomes.report` | Evaluation side only |

`src/pipeline/` and `src/audit/` import neither `src.decision` (the reference
policy) nor `src.evaluation`.

### 4.1 Evidence architecture: availability gate only

**Retrieval does not ground any recommendation.** Verified in code:

| Question | Answer |
|---|---|
| Affects a candidate score? | No. `score_candidates(user, scenario_type)` takes no evidence |
| Affects eligibility or constraints? | No. `apply_hard_constraints(evaluations, user, scenario_type)` takes none |
| Affects ranking or selection? | No. `rank(evaluations, scenario_type)` takes none |
| Only checked for availability? | Yes: `decide` receives one boolean, `status == SUCCESS` |
| Provenance kept? | Yes: the whole `EvidenceBundle` is stored in the audit record |

The gate is weak. It does not test relevance. Observed on the current corpus:
the query "Should I repay my loan?" ranked two passages from the retirement
document and one from the investment guide highest; a nonsense query returned
SUCCESS with every score 0.0; and an off-topic physics question returned SUCCESS
with a non-zero score. In practice the gate detects a corpus that failed to load
or a retrieval error, and little else. (These are spot checks, not a retrieval
evaluation, which is Stage I.)

Options considered:

| | A. Evidence changes decisions | B. Availability gate (**chosen**) |
|---|---|---|
| What it needs | A reviewed map from each rule or candidate to supporting and contradicting passages; a relevance test; rules for conflict, age and insufficiency | Nothing new |
| Feasibility now | Low: 5 documents (60 chunks), no relevance judgments, no rule-to-passage annotations, one retirement source of weak provenance, a 2008 investment guide, all licences unverified | Done |
| Reproducibility | Depends on new hand annotation, or on a model judging support | Deterministic |
| Integrity risk | Keyword overlap presented as support | Low, provided it is described as a gate |

**Decision: B.** A keyword or score threshold wired into ranking would look like
grounding without being it. Option A becomes worth revisiting after Stage I has
measured retrieval relevance and experts have reviewed a rule-to-passage map; it
would then need its own approval, because it changes decision behaviour.

**Stage I, Task 3 update (approved, implemented):** a document-topic-level
relevance/trust/contradiction assessment now exists
(`src/retrieval/grounding.py`; full design in
`docs/paper_revision/stage_i/evidence_grounding_architecture_spec.md`).
This is still **not** Option A: scoring, constraints and ranking are
unchanged (still take no evidence), and the availability gate still fires
only on `status != SUCCESS`, never on relevance. What changed is that
`decision.evidence_references` can now be genuinely non-empty (naming
on-topic evidence only) and the explanation can genuinely cite it,
verified rather than assumed false. The testable claims below are updated
accordingly; the three "Decision: B" rows above (feasibility/
reproducibility/integrity-risk analysis) still describe the current,
coarse, document-topic-level granularity accurately.

What this requires, and is tested:

- `decision.evidence_references` is non-empty only when the retrieved
  evidence's document matches the scenario's assigned topic
  (`src/retrieval/grounding.py::SCENARIO_DOCUMENT`); empty otherwise,
  including for the FakeRetriever-only canned evidence most existing
  tests use.
- The record carries `evidence_role: "grounding_assessed"` for PERSONALIZED
  and FULL_COPILOT (previously always `"availability_gate_only"`).
- Replacing the retrieved text and score so a passage merely *looks*
  different does not change the decision artifact (scoring/constraints/
  ranking still take no evidence) -- but replacing *which document* it
  came from can change whether it is genuinely cited.
- Explanations (Stage F2) must not cite retrieved passages as reasons for a
  decision **unless** grounding genuinely assessed them as on-topic
  supporting evidence, in which case the citation is independently
  verified, not merely asserted
  (`tests/test_grounding_integration.py`).

**Stage I, Task 3C update (approved, implemented):** one narrow exception
to "scoring, constraints and ranking are unchanged" above -- abstention
only. `src.retrieval.grounding.assess_premise` checks relevant evidence's
numeric claims against one hard-coded scoring assumption constant,
registered per scenario type (`PREMISES`, enabled for RETIREMENT only
after surveying all five -- `docs/paper_revision/stage_i/
evidence_premise_grounding.md`). A genuine, verified contradiction makes
`decide()` abstain (`abstention_detail: "PREMISE_CONTRADICTED"`); scoring
and constraints never change. Still not reachable through a real
retrieval call today -- the one real RETIREMENT document is itself
publisher-unconfirmed -- so this is tested via synthetic fixtures and a
monkeypatch, same as the pre-existing item-vs-item contradiction path.

## 5. Input semantics and error propagation

### 5.1 Missing, null, zero, invalid

| Input | Meaning | Outcome |
|---|---|---|
| Required scalar absent | not established | ABSTENTION `MISSING_REQUIRED_INFORMATION` |
| Required scalar `null` | same as absent | ABSTENTION |
| `loans` / `financial_goals` = `[]` | **confirmed none** | used as none |
| `loans` / `financial_goals` absent, `null`, or an item missing a sub-field | **not established**, never "none" | ABSTENTION if the scenario type needs it; otherwise decide, with it excluded from the recorded profile and features |
| `user_id` absent or `null` | the record cannot be identified | ERROR |
| Zero within the schema's range | a real value | used |
| Zero outside the range (`monthly_income`, `age`, `investment_horizon_years`) | invalid | ERROR |
| NaN, infinity (number or string), boolean, wrong type, unknown category, negative amount, `null` list item, cross-field contradiction | malformed | ERROR, even if the field is not needed |
| Numeric string such as `"5000"` | accepted and converted (schema behaviour) | used |
| Unrecognised key | ignored and listed in `unknown_fields` | -- |

Invalid beats missing. Which scenario types need which collection:

| Scenario type | `loans` | `financial_goals` |
|---|---|---|
| BUDGETING | no | no |
| DEBT_PRIORITIZATION | **yes** | no |
| EMERGENCY_FUND | no | no |
| INVESTMENT_ALLOCATION | **yes** (`debt_first`) | no |
| RETIREMENT | no | **yes** (target amount) |

A test fails if scoring or constraints start reading a collection marked "no".

### 5.2 Per field

| Field | Zero | Note |
|---|---|---|
| `age` | invalid (18-80) | |
| `monthly_income` | invalid (> 0) | A person with no income cannot be represented |
| `monthly_expenses` | valid | Emergency-fund coverage becomes infinite, stored as `"inf"` |
| `savings` | valid | In debt cases leads to fallback-only abstention |
| `assets`, `liabilities` | valid if consistent with savings and loan balances | Not read by scoring |
| `risk_tolerance`, `financial_literacy` | n/a (category) | `financial_literacy` is not read by scoring |
| `investment_horizon_years` | invalid (> 0) | No upper bound; absurd values overflow and give ERROR |
| `emergency_fund_target` | valid (target of nothing) | |
| `liquidity_requirements` | valid (no reserve needed) | |
| `loans[].balance` | valid | A zero-balance loan still counts as having a loan |
| `loans[].interest_rate` | valid | No upper bound: 18 entered for 18% is accepted |
| `financial_goals[].target_amount` | valid | A zero retirement target counts as on track |

Any absent scalar causes abstention, including the ones scoring does not read,
because the frozen schema requires them all.

### 5.3 Pipeline failures

| Condition | Outcome | Stage recorded |
|---|---|---|
| Empty question; `top_k` < 1; profile not a dict or `User` | ERROR | input |
| `user_id` differs between input and profile | ERROR | input |
| Exception while building the context or tool traces | ERROR | profile |
| Retrieval returns NO_RESULTS, UNAVAILABLE or FAILURE | ABSTENTION `EVIDENCE_UNAVAILABLE` | -- (bundle status and error kept) |
| Retriever raises an exception | ERROR | retrieval |
| Exception in scoring or a financial tool | ERROR | candidates |
| Exception in a constraint predicate | ERROR | constraints |
| Exception in ranking or `decide` | ERROR | decision |
| Only the fallback feasible | ABSTENTION `NO_VALID_CANDIDATE` / `FALLBACK_ONLY` | -- |
| Audit file already exists or cannot be written | exception to the caller | -- |
| `execution_metadata` not FULL_COPILOT; malformed `run_id` | `ValueError` to the caller | -- |

A reported retrieval status is an evidence outcome and abstains
(`docs/retrieval_integration_spec.md` section 12); a raised exception is a
software fault and is an ERROR. Caller mistakes that would mislabel a record
raise instead. A lost audit record must be loud, and existing files are never
overwritten. An invalid `scenario_type` is rejected when `ExperimentInput` is
built.

## 6. Audit record

`src/audit/log.py::CopilotAuditRecord`:

| Field | Content |
|---|---|
| `experiment_id`, `run_id`, `user_id`, `question` | Identity and input |
| `decision` | The `CopilotDecisionArtifact`: status, candidates, constraint results, `confidence` (always `null`), reason or error, execution metadata; `evidence_references` is empty |
| `profile_fingerprint`, `profile_fields` | The validated profile used; `null` if it never validated |
| `missing_fields`, `invalid_fields`, `unknown_fields` | Input problems |
| `unestablished_fields` | Collections that were not established (distinct from empty) |
| `evidence_role` | `grounding_assessed` (Stage I Task 3; was `availability_gate_only`) |
| `catalogue_version`, `code_fingerprint` | Which candidate catalogue and which decision code produced the record |
| `tool_traces` | One entry per derived feature: inputs and output. Infinite values are stored as the string `"inf"`, because JSON would otherwise turn them into `null` |
| `retrieval` | The whole `EvidenceBundle`, including status, provenance and corpus fingerprint |
| `failed_stage` | Set only for ERROR. Scores and constraint results computed before the failure are kept |
| `recorded_at` | UTC timestamp |

The older `src.models.artifacts.AuditArtifact` is not used or changed: it cannot
represent an ERROR, and its evidence `relevance_score` must lie in [0, 1], which
BM25 scores do not. Stage F2 should build explanations from
`CopilotAuditRecord`.

Tool traces are the profile-level derived features. They are computed by the
same functions the scorer calls, but are not an instrumented log of the scorer's
internal calls.

### 6.1 Can an evaluator reconstruct a decision?

| Item | From the record alone? |
|---|---|
| Input identity and profile | Yes for validated profiles. For missing or invalid input, only the field names (and the validator's message) are kept, not the raw input |
| Derived features and tool outputs | Yes, at profile level |
| Evidence, provenance, status | Yes |
| Candidates and scores | Yes, in catalogue order, four components each |
| Constraint outcomes | Yes: every rule, whether it bound, and what it rejected |
| Ranking and ties | Yes, with the rule below; a test reconstructs the winner from the JSON |
| Abstention category and reason | Yes: `abstention_reason`, `provenance.abstention_detail`, `missing_fields` |
| Final decision; errors and stage | Yes |
| Why a score has its value | **No.** Needs the code identified by `code_fingerprint`; formulas are not stored |

Ranking rule: among feasible candidates, highest goal alignment; then lowest
suitability score; then highest financial-objective score; then highest
liquidity; then catalogue order. Catalogue order makes an exact tie impossible.

`code_fingerprint` identifies the code but does not preserve it. For reported
experiments the code must be committed and the commit recorded with the run.

## 7. Limitations and open decisions

- Deterministic path only; no LLM, no explanation text.
- Not connected to `src/agents/full_copilot.py`, which is still a stub (Stage G).
- Not run on the benchmark.
- **Open:** because retrieval cannot change a decision, a configuration
  comparison will show no decision difference attributable to retrieval in this
  deterministic path. The five-configuration design is unchanged; how to report
  that step needs the author's decision.
- **Open:** should the gate also reject results whose scores are all zero? It
  would catch only the crudest irrelevance and changes abstention behaviour.
- **Open:** should absent fields that scoring never reads still cause
  abstention?
- The retirement source document has weak provenance and all corpus licences are
  unverified (Stage C).
- These are software properties, not evidence of financial correctness or safety.
