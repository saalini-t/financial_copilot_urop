# Stage I, Task 4 — Explanation Faithfulness and Mutation Testing

Audit, mutation-test catalog, and validation report for
`src/explanation/{claims,generate}.py` and `src/evaluation/faithfulness.py`.
Software/mutation testing only. **This does not measure whether financial
decisions are correct** — only whether a generated explanation agrees with
the audit record it was generated from (`docs/explanation_faithfulness_spec.md`).

## 1. Claim-coverage matrix (Step 2)

Every claim type the verifier currently checks, and the 14 categories the
task asked to confirm. "Implemented" means a dedicated `_CHECKS` function
exists in `src/evaluation/faithfulness.py`; "Tested" cites the mutation test
that empirically exercises it (new tests are in
`tests/test_explanation_mutations.py`, added by this task).

| # | Category | Predicate(s) | Implemented | Tested (existing or new) |
|---|---|---|---|---|
| 1 | Numeric claims | `candidate_score`, `feature_value`, `profile_value` | Yes (`_same`, tolerance `1e-9`) | `test_explanation.py::test_altered_claim_is_contradicted` |
| 2 | User-profile facts | `profile_value`, `profile_unestablished` | Yes | `test_explanation.py::test_altered_claim_is_contradicted`, `::test_unestablished_loans_are_stated_not_reported_as_none` |
| 3 | Candidate identities | `selected`, `candidate_score`, `outranks` | Yes | `test_explanation.py::test_altered_claim_is_contradicted` (`invented_option`) |
| 4 | Candidate ranking | `outranks` | Yes | `test_explanation.py::test_reversed_ranking_is_contradicted`, `::test_ranking_a_ruled_out_option_is_contradicted` |
| 5 | Selected decision | `selected` | Yes | `test_explanation.py::test_claims_that_conflict_with_the_outcome_are_contradicted` |
| 6 | Rejected alternatives | `rejected` | Yes | `test_explanation.py::test_altered_claim_is_contradicted` (3 cases) |
| 7 | Hard constraints | `rejected`, `candidate_counts` | Yes (via rule trace) | `test_grounding_integration.py::test_hard_constraints_are_unaffected_by_evidence_relevance` |
| 8 | Abstention status | `abstained` | Yes | `test_explanation.py::test_claims_that_conflict_with_the_outcome_are_contradicted` |
| 9 | Abstention reason | `abstained` (reason, detail) | Yes | `test_explanation.py::test_wrong_abstention_reason_is_contradicted` |
| 10 | Missing-information claims | `missing_field` | Yes | `test_explanation.py::test_claims_that_conflict_with_the_outcome_are_contradicted` |
| 11 | Evidence references | `evidence_supports`, `evidence_retrieved`, `evidence_relevant` | Yes | `test_grounding_integration.py::test_relevant_evidence_is_traceable_to_the_winning_candidate` |
| 12 | Supported/contradicted premises | `premise_supported`, `premise_contradicted` | Yes (Task 3C) | `test_premise_grounding.py::test_explanation_reports_premise_{support,contradiction}_and_verifies_true` |
| 13 | Unsupported evidence attribution | `evidence_supports` (wrong candidate/id) | Yes | `test_grounding_integration.py::test_explanation_cannot_claim_support_from_unused_evidence` |
| 14 | Omitted material conditions | `omissions()` | Yes | `test_explanation.py::test_leaving_out_a_binding_rule_or_the_outcome_is_reported` — **but see §3: two sub-paths of `omissions()` had zero test coverage before this task** |

No claim type in this list exists as a data field without a corresponding
`_CHECKS` function — the audit found no case of "the field exists, but
nothing verifies it."

## 2. Mutation-test catalog (Step 3)

For every mutation category the task specified, in the required format. Most
already had a passing test before this task (cited as "pre-existing"); the
remainder are new, added by this task in `tests/test_explanation_mutations.py`.

| # | Mutation | Original | Mutated | Expected verdict | Why | Status |
|---|---|---|---|---|---|---|
| 1 | Incorrect amount | real `candidate_score` value | `0.123` | CONTRADICTED | `_same` numeric comparison fails outside tolerance | Pre-existing: `test_altered_claim_is_contradicted` |
| 2 | Incorrect interest rate | a real loan's `interest_rate` inside the `profile_value("loans")` claim | `+0.5` to the rate | CONTRADICTED | exercises the untested list-of-dict branch of `_same`, not just scalar floats | **New**: `test_incorrect_interest_rate_inside_a_profile_value_claim_is_contradicted` |
| 3 | Incorrect profile fact | real `profile_value` | wrong value | CONTRADICTED | same as #1, non-numeric field | Pre-existing: `test_altered_claim_is_contradicted` |
| 4 | Wrong candidate name | real `candidate_score`/`selected` | `invented_option` / wrong real id | CONTRADICTED | candidate not found, or found with different recorded score | Pre-existing |
| 5 | Reversed ranking | real `outranks` | winner/other and their values swapped | CONTRADICTED | re-derived from the real evaluations, not the claim's own labels | Pre-existing: `test_reversed_ranking_is_contradicted` |
| 6 | Incorrect selected alternative | real `selected` | different real candidate id | CONTRADICTED | doesn't match `decision.selected_candidate_id` | Pre-existing |
| 7 | Fabricated rejected alternative | real `rejected` | invented `rule_id`/`description`, or correct rule misattributed to a candidate it didn't reject | CONTRADICTED | rule trace has no matching entry | Pre-existing: `test_altered_claim_is_contradicted` (3 cases) |
| 8 | Removed hard-constraint information | full explanation | one `rejected` claim dropped | reported by `omissions()` | a binding rule's violation must be disclosed | Pre-existing: `test_leaving_out_a_binding_rule_or_the_outcome_is_reported` |
| 9 | Incorrect abstention reason | real `abstained` | wrong `reason`/`detail` | CONTRADICTED | doesn't match `decision.abstention_reason`/`provenance["abstention_detail"]` | Pre-existing: `test_wrong_abstention_reason_is_contradicted` |
| 10 | Fabricated evidence identifier | — | `evidence_supports` naming an id never retrieved | CONTRADICTED | not in `decision.evidence_references` | Pre-existing: `test_explanation_cannot_claim_support_from_unused_evidence` |
| 11 | Claim of support from untrusted evidence | one real `UNTRUSTED_SOURCE` item (the real `retirement_retirement_planning` document, permanently flagged per `UNCONFIRMED_PUBLISHER_DOCUMENTS`) | claim it as `evidence_relevant`, and separately as `evidence_supports` | CONTRADICTED (both) | trust/relevance status mismatches the real grounding item | **New**: `test_claim_of_relevance_for_untrusted_evidence_is_contradicted`, `test_claim_of_support_from_untrusted_evidence_is_contradicted` |
| 12 | Claim that contradicts recorded evidence | one real `RELEVANT_SUPPORTING` item with an empty `contradicts` list | `evidence_contradictory` naming a fabricated conflicting id | CONTRADICTED | fabricated id not in the item's real `contradicts` list | **New**: `test_fabricated_contradiction_between_real_evidence_is_contradicted` |
| 13 | Omitted material condition (evidence/premise) | full explanation with a real grounding or premise claim | that one claim dropped | reported by `omissions()` | the only test coverage of `faithfulness.py`'s grounding-status, `evidence_supports`, and premise omission branches (lines ~360–384) before this task was **zero** | **New**: `test_omitting_an_evidence_status_claim_is_reported`, `test_omitting_the_evidence_supports_claim_is_reported`, `test_omitting_the_premise_{contradicted,supported}_claim_is_reported` |

## 3. Gaps found, and what was and was not implemented (Step 4)

The audit (§1–2) traced every `_CHECKS` function by hand against each
required mutation category before writing a single new test, specifically to
avoid the trap the task warned against: "a module existing does not mean the
corresponding research objective has been achieved."

**Result: no missing verifier code was found.** Seven new mutation tests
(#2, #11×2, #12, #13×4 above) were designed to fill test-coverage gaps —
three claim types introduced by Task 3/3C (`evidence_untrusted_source`'s use
as a false-positive target, `evidence_contradictory`, `premise_supported`/
`premise_contradicted`'s omission path) had never been exercised by any
mutation test, despite their `_CHECKS` functions existing since those tasks.
**All seven passed on the first run, with no code change required.** This is
reported as a finding, not assumed: the task explicitly distinguishes "a
passing unit test" from "an empirical result," and the correct conclusion
from a newly-written test passing immediately is "the existing code was
already correct for this input," not "the capability is now empirically
validated against real-world explanations" (see §5).

No new JSON fields, predicates, or `_CHECKS` functions were added. No
existing check was changed. `tests/test_explanation_mutations.py` is
additive only.

## 4. Mutation detection report (Step 5)

| Category | Mutation tests designed | Passed (mutation correctly detected) | False negatives |
|---|---|---|---|
| All 13 categories in §2 | 13 (6 pre-existing test functions covering 9 of the rows via parametrization, 7 new test functions covering the remaining 4 rows) | 13 / 13 | 0 |

**False-positive check:** every one of the ~30 pre-existing `test_explanation.py`
tests and ~6 `test_grounding_integration.py` tests that assert a *correct*
(unmutated) claim is `SUPPORTED` still pass after this task's changes (no
`_CHECKS` function was touched) — so the mutation tests are not passing by
having made the verifier indiscriminately strict.

**Claim types not yet verifiable by any mutation test:** none identified.
Every predicate in `PREDICATES` (`src/explanation/claims.py`) has a
corresponding `_CHECKS` entry and at least one mutation test, old or new.

## 5. Separating four distinct properties (Step 6)

Per the task's explicit requirement, these are not the same thing, and
nothing in this task's output should be read as establishing more than the
first:

1. **Software verification** — `verify_claim`/`omissions`/`metrics` are
   implemented, unit-tested, and now mutation-tested (13/13 designed
   mutations correctly detected). This is what this task establishes.
2. **Explanation faithfulness** — whether explanations *in production use*
   agree with their audit records. Not measured here: all test fixtures are
   synthetic or drawn from the 35-scenario BASELINE pilot's architecture
   (reused helpers), not an executed benchmark run.
3. **Decision correctness** — whether the underlying financial decision is
   right. Explicitly out of scope; a faithful explanation of a wrong decision
   is still faithful (`docs/evaluation_protocol.md` D2 note, restated here).
4. **Empirical benchmark validation** — whether D2 metrics (`metrics()` in
   `src/evaluation/faithfulness.py`) have been computed over real executed
   benchmark output. They have not: per
   `docs/paper_revision/audits/comprehensive_implementation_status.md`, only
   BASELINE has executed benchmark data, and BASELINE does not use the
   structured-claim explanation path (`docs/evaluation_protocol.md` D2
   "Eligibility" note). No empirical D2 number is claimed by this task.

## 6. Limitations and remaining work

- The grounding-status and premise omission branches of `omissions()` are now
  tested, but only against synthetic single-item fixtures (the same
  `_FixedRetriever`/`_FixedTextRetriever` pattern established by Tasks 3/3C) —
  not against a real multi-item, mixed-status bundle, because the real
  corpus never returns more than one document per scenario type (Task 3's
  own documented limitation, unchanged here).
- `test_fabricated_contradiction_between_real_evidence_is_contradicted` uses a
  real `RELEVANT_SUPPORTING` item with an empty `contradicts` list; it does
  not exercise a real item that already has a non-empty `contradicts` list,
  because (per `test_retrieval_grounding.py::test_contradiction_is_synthetic_
  and_unreachable_on_the_real_corpus`) no real bundle can produce one without
  monkeypatching `assess_item` — an existing, already-documented limitation,
  not newly introduced here.
- The embellished-sentence behavior (`claim.text != render(...)` → `NOT_VERIFIABLE`,
  not `CONTRADICTED`, even when the claim's arguments are individually true)
  was re-confirmed as intentional during this audit
  (`test_explanation.py::test_sentence_that_says_more_than_its_arguments_is_not_verifiable`)
  but is worth flagging explicitly: a deceptively-worded sentence over
  correct arguments is excluded from the faithful numerator (correct) but
  not counted as a contradiction either. This is a design choice already in
  place, not something this task changed.
- No LLM judge was introduced or considered necessary; every check in §1-2
  is a deterministic comparison against the audit record.
