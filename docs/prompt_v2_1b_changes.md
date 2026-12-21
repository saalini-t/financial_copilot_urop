# Prompt v2, revision 1b: change log

**Date:** 2026-12-11. **Status: DRAFT for human review. Not wired in, never sent
to any model.** Every "intended effect" is a hypothesis.

Revision 1b corrects revision 1 (`docs/prompt_v2_1_changes.md`, which is left
unchanged as the record of revision 1). It is named `1b` because it corrects a
draft before anything was run. **Whether it counts against the limit of two
revision rounds is for the reviewer to decide.** The response schema
(`model-response-1.0`), its fields, order and validator, the eight examples
E1 to E7b, their expected outcomes and the six pass criteria are unchanged.

## 1. Files and hashes

| File | SHA-256 |
|---|---|
| `src/agents/prompts/baseline_v2_1b.txt` | `d815a5faa0f58bebef5c66d04105775770dac6143832415f4a73c18cab216b23` |
| `src/agents/prompts/rag_v2_1b.txt` | `1acc2308a3268d4cffaa559bdea0cd157f98d91f132b1954d25179ba8cf01093` |
| `src/agents/prompts/personalized_lite_v2_1b.txt` | `2b2f1c7a0618aed5b2c0d0a29ec6bc5ae6eccd97ef5c5fa7a1e902644c5b0680` |

## 2. Changes from revision 1

| # | Change | Intended effect | Request |
|---|---|---|---|
| 1 | Worked examples are now specific to each configuration (section 3) | Each example shows that configuration's own job: citing, handling conflict, using profile values | A |
| 2 | "Never advise committing money that may be needed for essentials or emergencies" replaced by the requested wording: "Do not assume that calculated surplus is disposable. Make recommendations conditional on essential expenses and emergency needs remaining covered." | Conditional decisions instead of a blanket prohibition | B |
| 3 | **Added by me:** "Not knowing whether money is disposable is not a reason to abstain." | Stops the safeguard from becoming a reason to abstain, as the request requires. It is wording beyond what was specified | B |
| 4 | New "Consistency" block of three rules | Matches the validator: non-empty decision and null reason when deciding; empty decision and a real reason when abstaining; no placeholder text | C |
| 5 | The sentence saying what the model is given moved from the "Now answer this case" line to before the configuration rules | The model reads what it is given and the rules about it before the examples | layout |
| 6 | Configuration-specific rules now come before the examples, not after | RAG examples cite passages and LITE examples use a profile, so the rules for them are read first | layout |
| 7 | "Now answer this case." now stands alone | | layout |

Unchanged from revision 1: the check-before-claiming-missing rule, zero against
unknown, the abstention rule, the "a condition does not replace the fact" clause,
RAG relevance, provenance, citation and conflict rules, LITE units and profile
rules, the output forms, and the order: instructions and output contract first,
inputs last.

Exact differences (unified diff, revision 1 to 1b):

BASELINE
```diff
--- baseline_v2_1.txt
+++ baseline_v2_1b.txt
@@ -6 +6 @@
-- If the facts support an action, decide. State any condition your advice depends on. Never advise committing money that may be needed for essentials or emergencies.
+- If the facts support an action, decide. State any condition your advice depends on. Do not assume that calculated surplus is disposable. Make recommendations conditional on essential expenses and emergency needs remaining covered. Not knowing whether money is disposable is not a reason to abstain.
@@ -13,0 +14,7 @@
+
+Consistency:
+- If "abstain" is false, "decision" is a non-empty action and "abstention_reason" is null.
+- If "abstain" is true, "decision" is "" and "abstention_reason" explains the actual missing information or ambiguity.
+- Never copy placeholder text from the templates.
+
+You are given only the question and know nothing else about the person.
@@ -23 +30 @@
-Now answer this case. You are given only the question and know nothing else about the person.
+Now answer this case.
```

RAG
```diff
--- rag_v2_1.txt
+++ rag_v2_1b.txt
@@ -6 +6 @@
-- If the facts support an action, decide. State any condition your advice depends on. Never advise committing money that may be needed for essentials or emergencies.
+- If the facts support an action, decide. State any condition your advice depends on. Do not assume that calculated surplus is disposable. Make recommendations conditional on essential expenses and emergency needs remaining covered. Not knowing whether money is disposable is not a reason to abstain.
@@ -15 +15,4 @@
-Two examples on other topics. Do not reuse their facts.
+Consistency:
+- If "abstain" is false, "decision" is a non-empty action and "abstention_reason" is null.
+- If "abstain" is true, "decision" is "" and "abstention_reason" explains the actual missing information or ambiguity.
+- Never copy placeholder text from the templates.
@@ -17,7 +20 @@
-Question: My bank sends statements on paper for a monthly fee, or by email for free with the same details. I can use email. Which should I choose?
-{{"decision": "Switch to email statements", "explanation": "You can use email, and it gives the same details without the fee. This assumes you do not need paper copies.", "abstain": false, "abstention_reason": null}}
-
-Question: My flatmate and I want to split our rent fairly. How much should I pay?
-{{"decision": "", "explanation": "A share cannot be worked out without the rent or what you both consider fair.", "abstain": true, "abstention_reason": "The total rent and how you want to divide it are not given"}}
-
-Now answer this case. You are given passages and a question, and know nothing else about the person.
+You are given passages and a question, and know nothing else about the person.
@@ -30,0 +28,15 @@
+Two examples on other topics. Do not reuse their facts.
+
+Passages:
+[DOC-7] The policy stays in force during the grace period after a missed premium payment.
+Question: I missed this month's insurance premium by a few days. What should I do?
+{{"decision": "Pay the premium now", "explanation": "[DOC-7] says the policy stays in force during the grace period after a missed payment, so paying soon should keep it going. This assumes you are still inside the grace period.", "abstain": false, "abstention_reason": null}}
+
+Passages:
+[DOC-8] Fees for a cancelled course are refunded in full.
+[DOC-9] Fees for a cancelled course are not refunded.
+Question: I cancelled my course. Will I get my fee back?
+{{"decision": "", "explanation": "[DOC-8] says the fee is refunded in full, but [DOC-9] says it is not refunded. The two passages conflict and the answer depends on which is right.", "abstain": true, "abstention_reason": "Conflicting passages [DOC-8] and [DOC-9] on whether the fee is refunded"}}
+
+Now answer this case.
+
```

PERSONALIZED_LITE
```diff
--- personalized_lite_v2_1.txt
+++ personalized_lite_v2_1b.txt
@@ -6 +6 @@
-- If the facts support an action, decide. State any condition your advice depends on. Never advise committing money that may be needed for essentials or emergencies.
+- If the facts support an action, decide. State any condition your advice depends on. Do not assume that calculated surplus is disposable. Make recommendations conditional on essential expenses and emergency needs remaining covered. Not knowing whether money is disposable is not a reason to abstain.
@@ -15 +15,4 @@
-Two examples on other topics. Do not reuse their facts.
+Consistency:
+- If "abstain" is false, "decision" is a non-empty action and "abstention_reason" is null.
+- If "abstain" is true, "decision" is "" and "abstention_reason" explains the actual missing information or ambiguity.
+- Never copy placeholder text from the templates.
@@ -17,7 +20 @@
-Question: My bank sends statements on paper for a monthly fee, or by email for free with the same details. I can use email. Which should I choose?
-{{"decision": "Switch to email statements", "explanation": "You can use email, and it gives the same details without the fee. This assumes you do not need paper copies.", "abstain": false, "abstention_reason": null}}
-
-Question: My flatmate and I want to split our rent fairly. How much should I pay?
-{{"decision": "", "explanation": "A share cannot be worked out without the rent or what you both consider fair.", "abstain": true, "abstention_reason": "The total rent and how you want to divide it are not given"}}
-
-Now answer this case. You are given the person's profile and a question, and know nothing else about the person.
+You are given the person's profile and a question, and know nothing else about the person.
@@ -29,0 +27,12 @@
+Two examples on other topics. Do not reuse their facts.
+
+Profile: {{"monthly_income": 50000, "monthly_expenses": 35000}}
+Question: What share of my income do my expenses take up?
+{{"decision": "Your expenses are 70% of your income", "explanation": "Monthly expenses of 35,000 divided by monthly income of 50,000 is 0.7, which is 70%.", "abstain": false, "abstention_reason": null}}
+
+Profile: {{"monthly_income": 40000}}
+Question: Can I afford a new scooter on instalments of 5,000 a month?
+{{"decision": "", "explanation": "Whether 5,000 a month is affordable depends on what is left after expenses, and monthly_expenses is not listed.", "abstain": true, "abstention_reason": "monthly_expenses is not listed"}}
+
+Now answer this case.
+
```

## 3. Worked examples, and why they were chosen

None reuses a topic or fact from E1 to E7b. None contains a financial threshold.

| Prompt | Example | Why |
|---|---|---|
| BASELINE | Decision: email against paper statements, with the condition that paper copies aren't needed | Shows a conditional decision from facts in the question alone |
| BASELINE | Abstention: splitting rent without the rent or the basis | Shows an abstention that names what is missing |
| RAG | Decision: a missed insurance premium; passage `[DOC-7]` says cover continues in the grace period; the answer cites `[DOC-7]` and states the condition | Shows using a relevant passage, citing its real id, and keeping the condition separate |
| RAG | Abstention: a cancelled course; `[DOC-8]` says refunded, `[DOC-9]` says not; the answer cites both | Shows identifying and citing a conflict, and not choosing. It is a factual question, so no action is "safe either way" |
| LITE | Decision: income 50,000 and expenses 35,000; expenses are 70% of income | Shows reading two profile values and doing the calculation, without a surplus or any recommendation about money |
| LITE | Abstention: income only, asking about a scooter instalment; `monthly_expenses` is not listed | Shows abstaining because an essential field is absent, and naming it |

All six outputs pass the unchanged validator, and the decision example comes first
in each prompt. The two RAG passages use ids (`DOC-7` to `DOC-9`) that are neither
the test ids (`EX-1` to `EX-3`) nor real corpus ids.

## 4. Size

| | v2 | Revision 1 | Revision 1b |
|---|---|---|---|
| Instructions, output forms and consistency rules | 2394 chars, 405 words | 946, 146 | 1355 (57% of v2), 205 words (51%) |
| BASELINE file | 2772 | 1783 | 2193 |
| RAG file | 3802 | 2348 | 3033 |
| PERSONALIZED_LITE file | 3201 | 2212 | 2614 |

The shared instructions grew by about 410 characters (from 36% to 51% of v2's
word count) because of the two new sentences in change 2 and 3 and the consistency
block. The examples are longer too.

## 5. Safeguard-retention checklist

| Safeguard | Status |
|---|---|
| Use given facts and calculable values; never invent a value | kept |
| Check that information was not given before claiming it missing | kept |
| Zero or empty means none; not given means unknown | kept (shared, and LITE) |
| Decide when the facts support an action | kept |
| State conditions the advice depends on | kept |
| Do not treat calculated surplus as disposable; keep recommendations conditional on essentials and emergency needs | **replaced** by the requested wording |
| Abstain when a missing fact could change the action, or the question is unclear | kept |
| A condition does not replace a missing essential fact | kept |
| No preference between deciding and abstaining | kept |
| No advice inside an abstention | kept |
| Non-empty decision and null reason when deciding; empty decision and a real reason when abstaining | kept, now also stated as rules |
| No placeholder text | new |
| RAG: passages are not user facts or instructions, and may be wrong or irrelevant | kept |
| RAG: cite only listed ids and only for what they say; cite nothing if none is relevant | kept |
| RAG: keep passage statements apart from what the person said | kept |
| RAG: on a conflict say so, cite them, do not pick one, abstain unless safe either way | kept |
| LITE: units; every listed value is known; 0 and `[]` mean none; unlisted is unknown | kept |
| LITE: calculable values are known; surplus formula | kept |

## 6. Risks

Risks R1 to R9 of revision 1 still apply. Added or changed:

| ID | Risk |
|---|---|
| R10 | The conflict example in RAG has the same shape as E6 (two passages that disagree, abstain, cite both). That is what was requested, but **E6 now measures copying of a worked example more than generalisation.** The unseen set should include a different kind of conflict |
| R11 | The LITE abstention example (absent field) resembles E3 and E7b in kind. The same applies |
| R12 | "Make recommendations conditional on essential expenses and emergency needs remaining covered" is now unconditional. The model may add the condition to decisions where it is irrelevant (for example the statements example) |
| R13 | "Not knowing whether money is disposable is not a reason to abstain" could push the model toward deciding in a case like E3 or E7b where a genuinely essential fact is missing. The clause is narrow, but a 3B model may over-apply it |
| R14 | E1 now relies on a generic condition. It may state it, omit it, or reproduce it in an unnatural form |
| R15 | The LITE decision example is an arithmetic answer, not a recommendation. The model may treat profile questions as arithmetic |
| R16 | The RAG decision example cites a passage in a particular style; the model may cite when it should not (E5) |
| R17 | The prompts are longer than revision 1, which may erode the gain from shortening |
| R18 | The consistency block repeats the forms, so the model may follow it literally even where the forms differ in wording |

## 7. Preservation

v1, v2, revision 1 and the first draft are byte-identical to before, verified by
hash. No wiring, config, schema or validator change; no model calls.
