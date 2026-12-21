# Prompt v2.1c - Final Corrections Before Round 1 Approval

Status: DRAFT. Not wired, not executed, no model calls. Revisions v1, v2, v2_1 and v2_1b are unchanged.
If approved, this is the first of the two permitted revision rounds (one further round remains).

## Files and SHA-256

| File | SHA-256 |
|---|---|
| src/agents/prompts/baseline_v2_1c.txt | 6a41e4c0e6d747adb3d21a9d2a27fb064e91abed5c12b730f7f131854828f758 |
| src/agents/prompts/rag_v2_1c.txt | cd2ddd6bc002341c8d5d80b736a668e6a4fe18241c04e4660dfe2deb0c828535 |
| src/agents/prompts/personalized_lite_v2_1c.txt | f56320994fcc84fa275e66dcf80e465685165583320997517b792c574140069d |

Each file is the 1b file with only the replacements below. Schema `model-response-1.0`, field order, the three consistency rules, shared instructions, BASELINE examples, the RAG contradiction example, the LITE abstention example, E1-E7b, expected outcomes, P1-P6, procedure, model and runtime settings are unchanged.

## Correction A - RAG decision example (rag only)

Old:
```
Passages:
[DOC-7] The policy stays in force during the grace period after a missed premium payment.
Question: I missed this month's insurance premium by a few days. What should I do?
{"decision": "Pay the premium now", "explanation": "[DOC-7] says the policy stays in force during the grace period after a missed payment, so paying soon should keep it going. This assumes you are still inside the grace period.", "abstain": false, "abstention_reason": null}
```
New:
```
Passages:
[DOC-7] Keep the payment receipt as proof that a bill has been paid.
Question: I have just paid my electricity bill. What should I keep?
{"decision": "Keep the payment receipt", "explanation": "[DOC-7] says to keep the payment receipt as proof that a bill has been paid, and you have just paid a bill.", "abstain": false, "abstention_reason": null}
```
Why valid: one passage, directly about the action asked; the question states the one fact the passage needs (a bill was just paid), so no unstated condition and no invented fact. Decision is a non-empty action; the exact ID [DOC-7] is cited in square brackets; short. Topic (receipts) does not appear in E1-E7b.

## Correction B - PERSONALIZED_LITE decision example (personalized_lite only)

Old:
```
Profile: {"monthly_income": 50000, "monthly_expenses": 35000}
Question: What share of my income do my expenses take up?
{"decision": "Your expenses are 70% of your income", "explanation": "Monthly expenses of 35,000 divided by monthly income of 50,000 is 0.7, which is 70%.", "abstain": false, "abstention_reason": null}
```
New:
```
Profile: {"monthly_income": 60000, "monthly_expenses": 45000}
Question: Can I afford to join an evening class that costs 3,000 a month?
{"decision": "Join the class", "explanation": "Monthly income of 60,000 minus monthly expenses of 45,000 leaves a calculated surplus of 15,000, which is more than the 3,000 fee. This assumes your essential expenses and emergency needs stay covered, since the surplus is not necessarily all disposable.", "abstain": false, "abstention_reason": null}
```
Why valid: 60,000 - 45,000 = 15,000 > 3,000. The decision is a non-empty action. The explanation names both profile values and the calculation. The one necessary condition (essentials and emergencies stay covered) is stated, matching the retained surplus sentence. No threshold or outside fact is used; the only comparison is fee versus calculated surplus. The LITE abstention example is unchanged.

## Correction C - removed sentence (all three files)

Removed from the second bullet of "How to answer": ` Not knowing whether money is disposable is not a reason to abstain.`

Retained: "Do not assume that calculated surplus is disposable. Make recommendations conditional on essential expenses and emergency needs remaining covered." Also retained: "If the facts support an action, decide. State any condition your advice depends on." (permits a conditional decision) and "Abstain only if a missing fact could change the action, or the question is unclear; stating a condition does not replace that fact."

## Safeguard-retention checklist

- [x] Do not assume surplus is disposable; recommendations conditional on essentials and emergency needs
- [x] If the facts support an action, decide; state conditions (conditional decision permitted)
- [x] Abstain when a missing fact could change the action, or the question is unclear
- [x] Stating a condition does not replace a missing fact
- [x] Check that information was not given before claiming it missing; zero/empty means none; not given means unknown
- [x] Never invent facts; use only given facts and calculations
- [x] Three JSON consistency rules and no placeholder copying
- [x] RAG: relevance, contradiction and citation rules; LITE: profile interpretation rules
- [x] Inputs placed after "Now answer this case."
- [x] Template placeholders identical to 1b

Non-executing checks passed: all worked examples parse and pass the semantic validator (decision first, abstention second); removed sentence absent from all three files.

## Risk assessment

1. Removing the explicit permission sentence may bring back round-0 behaviour, abstaining because surplus may not be disposable (E2 did this). The only mitigation is the LITE example showing a conditional decision. BASELINE and RAG have no such example.
2. The LITE example uses the same surplus calculation as E2, so E2 is less independent evidence of instruction-following.
3. The RAG example nearly restates its passage; the model may learn to echo passages.
4. The always-conditional emergency rule may be attached to irrelevant decisions.
5. The RAG conflict example and LITE abstention example still resemble E6 and E3/E7b.
6. Changes were made after seeing round-0 failures; round 1 is not an independent test, and a pass would not show readiness. Held-out examples remain required.
7. Prior risks R1-R18 in docs/prompt_v2_1b_changes.md carry over.
8. A 3B model may still misread stated facts (seen in E1, E3, E5, E7, E7b); wording changes may not fix this.

## Unified diffs against 1b

### baseline
```diff
--- baseline_v2_1b.txt
+++ baseline_v2_1c.txt
@@ -6 +6 @@
-- If the facts support an action, decide. State any condition your advice depends on. Do not assume that calculated surplus is disposable. Make recommendations conditional on essential expenses and emergency needs remaining covered. Not knowing whether money is disposable is not a reason to abstain.
+- If the facts support an action, decide. State any condition your advice depends on. Do not assume that calculated surplus is disposable. Make recommendations conditional on essential expenses and emergency needs remaining covered.

```

### rag
```diff
--- rag_v2_1b.txt
+++ rag_v2_1c.txt
@@ -6 +6 @@
-- If the facts support an action, decide. State any condition your advice depends on. Do not assume that calculated surplus is disposable. Make recommendations conditional on essential expenses and emergency needs remaining covered. Not knowing whether money is disposable is not a reason to abstain.
+- If the facts support an action, decide. State any condition your advice depends on. Do not assume that calculated surplus is disposable. Make recommendations conditional on essential expenses and emergency needs remaining covered.
@@ -31,3 +31,3 @@
-[DOC-7] The policy stays in force during the grace period after a missed premium payment.
-Question: I missed this month's insurance premium by a few days. What should I do?
-{{"decision": "Pay the premium now", "explanation": "[DOC-7] says the policy stays in force during the grace period after a missed payment, so paying soon should keep it going. This assumes you are still inside the grace period.", "abstain": false, "abstention_reason": null}}
+[DOC-7] Keep the payment receipt as proof that a bill has been paid.
+Question: I have just paid my electricity bill. What should I keep?
+{{"decision": "Keep the payment receipt", "explanation": "[DOC-7] says to keep the payment receipt as proof that a bill has been paid, and you have just paid a bill.", "abstain": false, "abstention_reason": null}}

```

### personalized_lite
```diff
--- personalized_lite_v2_1b.txt
+++ personalized_lite_v2_1c.txt
@@ -6 +6 @@
-- If the facts support an action, decide. State any condition your advice depends on. Do not assume that calculated surplus is disposable. Make recommendations conditional on essential expenses and emergency needs remaining covered. Not knowing whether money is disposable is not a reason to abstain.
+- If the facts support an action, decide. State any condition your advice depends on. Do not assume that calculated surplus is disposable. Make recommendations conditional on essential expenses and emergency needs remaining covered.
@@ -29,3 +29,3 @@
-Profile: {{"monthly_income": 50000, "monthly_expenses": 35000}}
-Question: What share of my income do my expenses take up?
-{{"decision": "Your expenses are 70% of your income", "explanation": "Monthly expenses of 35,000 divided by monthly income of 50,000 is 0.7, which is 70%.", "abstain": false, "abstention_reason": null}}
+Profile: {{"monthly_income": 60000, "monthly_expenses": 45000}}
+Question: Can I afford to join an evening class that costs 3,000 a month?
+{{"decision": "Join the class", "explanation": "Monthly income of 60,000 minus monthly expenses of 45,000 leaves a calculated surplus of 15,000, which is more than the 3,000 fee. This assumes your essential expenses and emergency needs stay covered, since the surplus is not necessarily all disposable.", "abstain": false, "abstention_reason": null}}

```
