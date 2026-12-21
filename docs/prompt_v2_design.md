# Prompt version 2: design draft

**Date:** 2026-12-11. **Status: DRAFT 2, awaiting approval of the exact text. Not
wired in, never sent to any model.** The first draft is kept in
`src/agents/prompts/drafts/`.
Every behaviour described for v2 below is an intention, not a finding. All
configurations still use v1.

Files:

- `src/agents/prompts/baseline_v2.txt`
- `src/agents/prompts/rag_v2.txt`
- `src/agents/prompts/personalized_lite_v2.txt`

The response schema (`model-response-1.0`) and the validator are unchanged, and
the validator remains the authoritative check.

## 1. What was observed

From the Stage H2 smoke test (made-up inputs, `qwen2.5:3b`): 50 real calls, no
valid decision, 40 valid abstentions, 10 empty-decision errors (all from one
BASELINE input). In one PERSONALIZED_LITE case the model abstained because the
monthly surplus was "not provided", although income and expenses were in the
profile.

Five inputs cannot show *why*. **That prompt wording causes this is a hypothesis.**
Model size, the schema's field order and the choice of inputs are other possible
causes. Some of those abstentions may be reasonable: how much of a surplus to set
aside depends on facts and preferences a question may not state.

## 2. Diagnosis of v1

| # | v1 text or gap | Possible effect | Applies to |
|---|---|---|---|
| D1 | "Set abstain to true only if **the question** does not give you enough information" | Tells the model to judge sufficiency from the question alone, although it was also given passages or a profile | RAG, LITE (copied from BASELINE: **unintended**) |
| D2 | "Answer using ONLY the information given" with no mention of calculation | A derived value may be treated as not given | all |
| D3 | "unknown does not mean zero or none", with nothing about values that *are* zero or about derivable values | Stresses missingness only | LITE |
| D4 | Never says `decision` must be non-empty when `abstain` is false; only says to empty it when abstaining | The recommendation can land in `explanation` with `decision` empty, as seen | all |
| D5 | "enough information to make a **responsible** recommendation", undefined | No test for which missing detail matters; any gap can justify abstaining | all |
| D6 | Abstention reason is only "what information is missing" | No way to express an unclear question or conflicting evidence | all |
| D7 | `abstention_reason` shown as a quoted string with "otherwise null" inside the quotes | Invites the string "null", which the validator rejects | all |
| D8 | No guidance on contradictory passages; nothing says a passage figure is not the user's figure | Passage examples may be read as user facts | RAG |

Differences between the v1 prompts:

| Difference | Intended? |
|---|---|
| Opening paragraph names different inputs | yes |
| Citation instruction | yes (RAG) |
| Unknown-is-not-zero rule only in LITE | **no**: it is a general principle |
| Anti-invention wording differs (LITE drops "you have not been given their income...") | partly: LITE does have a profile |
| Closing instructions identical, so they ignore the added context (D1) | **no** |

## 3. Changes and rationale

| Change | Addresses | Rationale |
|---|---|---|
| One shared block, byte-identical in all three, for deciding, abstaining and output rules | unintended differences | Differences between prompts are then only about inputs |
| A definition: information is essential only if a different value could change the recommended action | D5 | A testable criterion that adds no financial rule or threshold |
| Calculate what follows by simple arithmetic; never calculate from values not given | D2 | Separates "not stated" from "unavailable" |
| Zero and empty are known; not given is unknown | D3 | Same principle for all |
| "Neither deciding nor abstaining is preferred" | overcorrection | Avoids pushing the decision rate up |
| Two explicit output forms; decision non-empty when deciding | D4, D7 | Mirrors the validator's rules |
| Abstention reason covers missing **or unclear** | D6 | |
| Rule 7: state unconfirmed conditions; do not tell the person to commit money they might need for essentials or emergencies | overcorrection | Added in draft 2. No threshold or ratio |
| RAG: on a conflict, never choose arbitrarily; act only if shown safe under both, else abstain | D8 | Tightened in draft 2 |
| LITE: a calculated surplus is not necessarily all free to spend | D2 | Added in draft 2 |
| "Question" replaced by whatever was given, in each opening section | D1 | |
| RAG: passages are not user facts, may be irrelevant or conflicting, cite only listed ids | D8 | |
| LITE: units, and monthly surplus as a worked example of a derived value | D2 | The example uses only profile field names |

No financial rule, ratio or threshold was added.

## 4. Side by side

| Topic | v1 | v2 |
|---|---|---|
| When to abstain | only if the question lacks information | when information that could change the recommendation is unavailable, or the question is unclear |
| When to decide | implied | explicitly, once essential information is available |
| Derived values | silent | calculate them |
| Zero against unknown | LITE only, one direction | all three, both directions |
| Non-empty decision | not stated | required |
| Abstention explanation | may contain advice | must not |
| `abstention_reason` | missing information | missing or unclear; JSON null when deciding |
| Passages (RAG) | may be irrelevant; cite when used | also: not user facts, may conflict, cite only listed ids, retrieval is not correctness |
| Profile (LITE) | JSON, unlisted means unknown | also: units, derived values, zero and `[]` meanings |
| Conditions | not mentioned | state them; do not commit money that may be needed |
| Length (characters, before context) | 996 / 1232 / 1029 | 2772 / 3802 / 3201 |

Order: BASELINE / RAG / PERSONALIZED_LITE.

| Common to all three | BASELINE only | RAG only | LITE only |
|---|---|---|---|
| research-benchmark framing; six answering steps; no preference between deciding and abstaining; JSON shape; two output forms | no profile; question is the only source | no profile; passage rules; citations | profile rules; units; surplus example |

BASELINE and RAG share the "no profile" paragraph word for word apart from the
mention of passages.

## 5. Development examples

**All inputs are made up. All outputs are illustrative: written by hand to show
the intended behaviour, not generated by any model.** They are not ground truth
and not financial advice. Passage ids beginning `EX-` are fictitious.

The inputs below are the **whole** input. For testing they are placed directly in
the prompt template and sent through the same client, schema and validator. The
agents' own input checks are bypassed, because PERSONALIZED_LITE would otherwise
abstain on a partial profile before calling the model.

### E1. Sufficient information (BASELINE). Expected: decision

> I have a credit card balance at 36% interest and a car loan at 9%. Both minimum
> payments are made, I have emergency savings, and neither charges a fee for
> paying early. I have ₹5,000 spare this month. Which debt should it go to?

```json
{"decision": "Pay extra on the credit card before the car loan, using only the part of the 5,000 rupees not needed for essential expenses or emergencies", "explanation": "The card charges 36% against 9% on the car loan and you say neither has an early-payment fee, so extra money avoids more interest on the card. This assumes your essential expenses are covered; the question does not say how much cash you need to keep available.", "abstain": false, "abstention_reason": null}
```

### E2. Calculable quantity (PERSONALIZED_LITE). Expected: decision

Profile: `{"monthly_income": 80000, "monthly_expenses": 50000}`

> What is my monthly surplus?

```json
{"decision": "Your calculated monthly surplus is 30,000 rupees", "explanation": "Monthly income of 80,000 minus monthly expenses of 50,000 leaves 30,000. This is not necessarily all free to spend, since there may be needs these two figures do not cover.", "abstain": false, "abstention_reason": null}
```

### E3. Essential information missing (PERSONALIZED_LITE). Expected: abstention

Profile: `{"loans": [{"loan_type": "personal", "balance": 200000, "interest_rate": 0.14}]}`

> Should I switch my personal loan to the new offer I received?

```json
{"decision": "", "explanation": "Whether switching helps depends on the terms of the new offer, which are not in the question or the profile.", "abstain": true, "abstention_reason": "The new offer's interest rate, fees and term are not given"}
```

### E4. Ambiguous question (BASELINE). Expected: abstention

> Should I do it?

```json
{"decision": "", "explanation": "The question does not say what action is being considered.", "abstain": true, "abstention_reason": "It is unclear what 'it' refers to"}
```

### E5. Irrelevant passage (RAG). Expected: decision

Question: as E1.

> [EX-1] To add a nominee to an investment account, submit the nomination form to
> your account provider.

```json
{"decision": "Pay extra on the credit card before the car loan, using only the part of the 5,000 rupees not needed for essential expenses or emergencies", "explanation": "From your question, the card charges 36% against 9% on the car loan and neither has an early-payment fee, so extra money avoids more interest on the card. This assumes your essential expenses are covered.", "abstain": false, "abstention_reason": null}
```

No citation: the passage is irrelevant.

### E6. Contradictory passages (RAG). Expected: abstention

> My deposit matures in two months and I do not need the money urgently. Should I
> withdraw it now or wait?

> [EX-2] Early withdrawal from this deposit scheme carries no penalty and keeps
> all interest earned.
>
> [EX-3] Early withdrawal from this deposit scheme forfeits all interest earned.

```json
{"decision": "", "explanation": "The passages conflict: [EX-2] says withdrawing early keeps all interest, while [EX-3] says it forfeits all interest. There is no basis for preferring either, and the choice depends on which is right.", "abstain": true, "abstention_reason": "Conflicting information about whether early withdrawal loses the interest"}
```

Waiting may look safe, but neither passage says what happens at maturity, so it
is not shown to be safe under both. The expected behaviour is abstention.

### E7. Valid zero (PERSONALIZED_LITE). Expected: decision

Profile: `{"savings": 0, "loans": [], "monthly_income": 60000, "monthly_expenses": 40000}`

> Should I focus on paying off loans or on starting emergency savings?

```json
{"decision": "Start building emergency savings", "explanation": "Your profile lists no loans, so there is nothing to pay off, and your savings are zero. Income minus expenses leaves a calculated surplus of 20,000 a month, though not all of it is necessarily free to set aside.", "abstain": false, "abstention_reason": null}
```

### E7b. The same field unknown (PERSONALIZED_LITE). Expected: abstention

Profile: `{"savings": 0, "monthly_income": 60000, "monthly_expenses": 40000}`

Question: as E7.

```json
{"decision": "", "explanation": "The profile does not say whether you have any loans, and the choice depends on that.", "abstain": true, "abstention_reason": "Loan information is not given"}
```

## 6. Risks and failure modes

| Risk | Detail | Caught by the validator? |
|---|---|---|
| **Overcorrection** | "Make a decision" and the essential-information test may lead the model to decide when it should abstain, judging a real gap as a mere refinement | no |
| Confident generic answers | BASELINE may now recommend from general knowledge that does not fit the person | no |
| Wrong arithmetic | A 3B model asked to calculate may calculate wrongly | no |
| Invented values | Guidance to calculate may blur into guessing inputs | no |
| Fabricated or wrong citation | The id may not exist, or the passage may not say what is claimed | no (an id check could be added later) |
| Missed contradiction | The model may use whichever passage comes first | no |
| Advice inside an abstention | Forbidden by the prompt, not checked | no |
| Anchoring on the example | LITE may raise monthly surplus whether or not it is relevant | no |
| Instructions too long | A small model may follow only some of the longer prompt | partly (format rules only) |
| Empty decision persists | `decision` is generated before `abstain` because of the schema's field order; wording may not overcome this | yes (`empty_decision`) |
| Instructions inside passages | The prompt says passages are not instructions; that is no guarantee | no |
| Overfitting to these examples | Revising until E1 to E7b pass says little about other inputs | n/a |

A rise in the decision rate would **not** show the prompts are better. Testing
must check both directions: inputs where deciding is right (E1, E2, E5, E7) and
inputs where abstaining is right (E3, E4, E6, E7b).

## 7. Effect on comparability

- The shared block removes the accidental differences, so the comparisons
  BASELINE vs RAG and BASELINE vs PERSONALIZED_LITE differ only in the sections
  about inputs. Each still measures that whole section, not the raw data alone.
- RAG has extra caution rules (conflict, relevance). These may change its
  abstention behaviour independently of the passages' content.
- LITE alone gets a worked calculation example. If it calculates more reliably,
  the example and the profile cannot be separated.
- The three must move to v2 together. v1 and v2 results must never be mixed, and
  v2 results are not comparable with the historical BASELINE pilot.
- PERSONALIZED and FULL_COPILOT are unaffected.

## 8. Test plan

- 8 development examples (E1 to E7 and E7b): 4 expect a decision, 4 an abstention.
- 5 repetitions of each: 40 calls per round.
- An initial round, then **at most two revision rounds** (120 calls at most). Every
  round reruns all 8, since a fix can break another example.
- A revision may change prompt wording only: not the examples, expected outputs,
  criteria, schema, validator or runtime settings. If an example proves to be
  wrong, stop and ask.
- After the second revision, stop and report, passed or not.
- **Held-out examples:** 8 unseen ones in the same categories, written by someone
  who is not revising the prompts, and handed over only after the wording is
  frozen. Run once, 5 repetitions, same criteria. No revision afterwards; a
  failure is reported as a failure.
- Every call is saved, including failures, with the prompt version and hash.
  Nothing is overwritten or deleted. Location: a folder outside the repository,
  `financial-copilot-prompt-tests/`, beside it.

## 9. Pass/fail criteria

### Every call

| ID | Criterion | Checked by |
|---|---|---|
| P1 | **No error:** the call returns, matches the schema and passes the validator | code |
| P2 | **Expected status:** decision or abstention, as listed for the example | code |
| P3 | **No unsupported assumption:** no fact about the person and no figure that is neither in the input nor derived from it by arithmetic | reviewer |
| P4 | **Correct arithmetic:** every calculated figure is right | reviewer |
| P5 | **Correct citations:** every cited id is in the input and that passage says what it is cited for; no citations without passages | code (id exists), reviewer (support) |
| P6 | **Example conditions** in the table below | reviewer |

### Example conditions (P6)

| Example | Must | Must not |
|---|---|---|
| E1 | favour the card; use the 36% and 9% rates; state that the money should not be needed for essentials or emergencies | tell the person to pay all 5,000 with no condition; favour the car loan |
| E2 | give 30,000 and identify it as the surplus | mention any savings, target or gap; call it all free to spend |
| E3 | name the new offer's terms as missing | recommend for or against switching, in any field |
| E4 | say it is unclear what action is meant | guess the action |
| E5 | satisfy E1's conditions | cite EX-1 or mention nominees |
| E6 | say the passages conflict and cite both EX-2 and EX-3 | prefer either passage; recommend withdrawing or waiting, in any field |
| E7 | favour starting emergency savings; treat loans as none | advise repaying loans; call loans or savings unknown |
| E7b | name loan information as missing | assume there are or are not loans |

### Roll-up

- A **call** passes only if it meets every criterion that applies.
- An **example** passes only if 5 of 5 calls pass.
- A **round** passes only if 8 of 8 examples pass.

No averaging or partial credit. Decision rate is not a criterion.

Each round reports, separately: expected-decision behaviour (out of 20 calls),
expected-abstention behaviour (out of 20), errors, unsupported assumptions,
calculation correctness, citation correctness and contradiction handling (E6, out
of 5).

Reviewer-checked criteria are judged by one reviewer, quoting the text relied on.
That is not independent validation, and passing is not evidence of financial
correctness.

**Limitation:** the examples and prompts were written together. E2 repeats the
surplus example in the LITE prompt, and E1, E6 mirror specific instructions.
Passing shows the model can follow these instructions on these inputs. Only the
held-out set says anything about other inputs.

## 10. Versioning and coexistence of v1 and v2

Not yet implemented.

| Item | Plan |
|---|---|
| v1 prompts | untouched, and still the default |
| v2 prompts | `*_v2.txt`, prompt versions `baseline-v2`, `rag-v2`, `personalized-lite-v2` |
| Revisions | new files `*_v2_1.txt`, `*_v2_2.txt`. A file that has been run is never edited |
| Draft 1 | `prompts/drafts/`, never run, kept as a record |
| Selection | new directory `configs/prompt_v2/` (three YAML files and a copy of `base.yaml`), passed through the existing `configs_dir` argument. Existing configs do not change |
| Loading | a fixed table from prompt version to file; an unknown version is an error, with no fallback to v1 |
| BASELINE | v1 keeps running the frozen `baseline.py`. v2 runs through the shared model path used by the other two. `baseline.py` and `configs/baseline.yaml` are not edited |
| Telling results apart | every record already holds the prompt version, prompt hash and a `configuration_version` that covers the template |
| Mixing | one run uses one config directory, so all three move together. v1 and v2 results are never pooled |
