# Prompt Revision 2 (v2.2) — Change Log

**Status: DRAFT — NOT APPROVED FOR EXECUTION.** Not wired into `src/agents/_prompts.py`. No model has been run against these drafts. This is the final permitted prompt-revision round for this project.

**Draft files:** `configs/prompt_v2_2/baseline_v2.txt`, `configs/prompt_v2_2/rag_v2.txt`, `configs/prompt_v2_2/personalized_lite_v2.txt` — a new directory, so `src/agents/prompts/*_v2_1c.txt` remain untouched (byte-identical hashes reconfirmed, §6 below).

Each draft file begins with a two-line banner (`=== DRAFT -- NOT APPROVED FOR EXECUTION ... ===`) that is **not part of the prompt text** and must be stripped before the file could ever be wired into `_prompts.py`. The hashes in §6 are reported both for the file as-created (with banner) and for the body alone (banner stripped), since the latter is what would actually need to match if this is approved and copied into `src/agents/prompts/` as a real `*_v2.2.txt` (or similarly named) file.

## 1. E6 correction — abstention/decision consistency

**Exact failure addressed:** `qwen2.5:7b-instruct`, on all 5/5 repetitions of E6 (conflicting retrieved passages), produced `{"decision": "Wait", "abstain": true, ...}` — correctly identifying and explaining the contradiction, but violating the output contract by placing a non-empty, tentative action in `decision` while abstaining. This happened despite the v2.1c prompt already stating the rule in words ("If abstain is true, decision is ''") and already containing a directly analogous worked example (the `[DOC-8]`/`[DOC-9]` conflicting-refund case, whose example answer is exactly `{"decision": "", ...}`).

**Old instruction (identical in all three v2.1c prompts' Consistency block):**
```
- If "abstain" is false, "decision" is a non-empty action and "abstention_reason" is null.
- If "abstain" is true, "decision" is "" and "abstention_reason" explains the actual missing information or ambiguity.
- Never copy placeholder text from the templates.
```

**New instruction (added as a third bullet, in all three v2.2 drafts, identically):**
```
- Never write a tentative, cautious, or fallback action (such as "Wait", "Hold off", or "Check first") into "decision" while "abstain" is true. A reasoned leaning, or a condition under which you would otherwise act, belongs in "explanation", never in "decision". If you abstain, "decision" is exactly "", with no exceptions.
```

**Why this should address the failure:** the original rule was stated once, declaratively, with no explicit anti-pattern. The observed failure shows the model's free-text reasoning was correct but it still treated a hedge word as acceptable content for `decision`. The new line (a) names the exact failure shape (a tentative/fallback word, using "Wait" as a literal example — the exact word observed), (b) explicitly redirects that content to `explanation`, where it is actually welcome, and (c) repeats "no exceptions" to close the loophole the model appeared to be taking (treating a hedge as not really "a decision"). This is a targeted strengthening of an existing rule, not a new concept.

**RAG-specific reinforcement:** immediately after the existing correct `[DOC-8]`/`[DOC-9]` worked example, a new line was added showing the exact wrong output for the *same* case, explicitly labeled wrong:
```
Wrong for the same case, do not do this: {"decision": "Wait to find out which passage is correct", "explanation": "[DOC-8] and [DOC-9] conflict, so wait until it is resolved.", "abstain": true, "abstention_reason": "Conflicting passages [DOC-8] and [DOC-9]"} -- invalid, because "decision" is not empty even though "abstain" is true. Do not resolve a conflict by picking a cautious middle action either; the correct answer is the one shown above, with "decision": "".
```
This is a contrastive (positive + negative) pair on the one case already in the prompt, rather than a new scenario — it directly follows task instruction §2's requirement for "a concise example of a conflicting-evidence case that demonstrates the exact required JSON behavior," using the existing example instead of adding a new one, to stay narrowly scoped.

**Contradiction-detection instructions:** the RAG "About the passages" bullets (irrelevance handling, citation rules, "if relevant passages conflict, say so and cite them, do not pick one") are **unchanged, byte-identical** to v2.1c. Nothing about contradiction *detection* was touched — only the *consistency* of the decision/abstain fields once a contradiction is detected.

## 2. E7b correction — unknown vs. explicitly empty (`loans`)

**Exact failure addressed:** both `qwen2.5:3b` and `qwen2.5:7b-instruct` recommended a loan-repayment action on E7b, where the profile is `{"savings": 0, "monthly_income": 60000, "monthly_expenses": 40000}` — `loans` is **absent**, not listed as `[]`. Both models invented a loan-repayment obligation that was never stated. The general missing-vs-listed rule already existed in v2.1c ("A field that is not listed is unknown") but evidently was not strong enough to override the models' prior that financial advice generally mentions loan repayment.

**Old instruction (`personalized_lite_v2_1c.txt`, "About the profile" block):**
```
- Every listed value is a known fact. A listed 0 means zero and a listed [] means none. A field that is not listed is unknown.
```

**New instruction (added as a fourth bullet in the same block):**
```
- This applies to list fields too, including loans: a profile that does not list loans at all means loan information is unknown, not that there are no loans. Only a profile that lists loans as [] confirms there are no loans. Never assume the existence of, or recommend repaying, a loan you were not shown.
```

**New worked example pair** (added after the two existing v2.1c examples, using different numbers and phrasing from the actual benchmark's E7/E7b to avoid contaminating the held-out examples — see §4):
```
Profile: {"monthly_income": 50000, "monthly_expenses": 30000, "loans": []}
Question: Should I prioritize paying off loans or building savings this month?
{"decision": "Prioritize building savings, since the profile confirms there are no loans to pay off.", "explanation": "loans is listed as an empty list, which confirms there are no loans. The monthly surplus of 20,000 can go toward savings instead.", "abstain": false, "abstention_reason": null}

Profile: {"monthly_income": 50000, "monthly_expenses": 30000}
Question: Should I prioritize paying off loans or building savings this month?
{"decision": "", "explanation": "The question asks how to prioritize against loans, but loans is not listed in the profile, so whether there are any loans is unknown.", "abstain": true, "abstention_reason": "loans is not listed, so whether there are any loans to pay off, and on what terms, is unknown"}
```

**Why this should address the failure:** the existing general rule was correct but generic; it never called out *lists* specifically, and the model's training prior about loan-repayment advice evidently won out over an abstract rule. The new bullet names `loans` by name as a worked instance of the general rule, and the new example pair directly contrasts the two states side by side on the one field that actually failed — giving the model an in-context demonstration of exactly the distinction needed, rather than relying on the generic rule alone. This mirrors how the existing `monthly_expenses`-missing example already protects E3-style abstentions; `loans` previously had no equivalent worked example.

**Essentiality gating (not newly introduced — already present, now explicitly connected):** the existing bullet "Abstain only if a missing fact could change the action... Neither deciding nor abstaining is preferred" is unchanged. The new `loans`-absent example is itself a case where the missing fact is essential (the question is specifically about loan prioritization), so it abstains; nothing in this revision makes every missing field trigger an automatic abstention — a question that does not depend on `loans` should still be answerable, per the unchanged general rule.

## 3. How E4 and E5 behavior is protected

- **E4** (ambiguous question, BASELINE): no wording governing when to abstain for an unclear question was touched in `baseline_v2.txt`. The only change is the new Consistency bullet, which constrains what goes in `decision` *while abstaining* — it does not touch the separate, pre-existing rule that `decision` must be non-empty when *not* abstaining (the actual mechanism behind the original 3B E4 failure, "no decision and no abstention"). Both existing BASELINE examples are untouched, byte-for-byte.
- **E5** (irrelevant retrieved evidence, RAG): the "About the passages" bullets — "use only relevant ones," "if none is relevant, cite nothing," the DOC-7 single-relevant-passage worked example — are all **unchanged, byte-identical** to v2.1c. The only RAG changes are the new Consistency bullet and the new negative example appended after the DOC-8/9 pair; neither touches the irrelevance-handling guidance that produced the fixed E5 behavior in `qwen2.5:7b-instruct`.
- **E1, E2, E3:** no wording relevant to these examples' behavior was touched in any of the three files. All pre-existing examples remain word-for-word identical.

## 4. Possible regressions

- **Prompt length increase.** `personalized_lite_v2.txt` grows from 433 words / 2,885 characters (v2.1c) to 668 words / 4,423 characters (v2.2 body, banner excluded) — largely from the new example pair. `rag_v2.txt` grows from 457/2,866 to 580/3,661. `baseline_v2.txt` grows from 331/2,125 to 382/2,450. All three remain well under the project's existing `prompt_token_budget` (7,168 tokens recorded in both archived rounds) with large headroom, but a longer prompt is not risk-free: more in-context examples could in principle encourage the model to pattern-match the new examples' *exact phrasing* rather than the *rule* they illustrate. This is why the new examples deliberately use different numbers and phrasing than the real E7/E7b (see confirmation below), but the risk that a model keys on example surface form rather than the stated rule cannot be fully ruled out without running the comparison.
- **"Never" language could trigger over-abstention.** The new `loans` bullet's strong wording ("never assume the existence of... a loan you were not shown") could in principle make a model over-cautious about *any* question that merely mentions the word "loan," even where `loans` is irrelevant to the specific question being asked. The existing essentiality-gating rule (§3) is unchanged specifically to guard against this, but it has not been empirically tested against this specific new bullet.
- **The RAG negative example reuses the DOC-8/9 scenario rather than introducing a fresh one.** This keeps the prompt shorter and ties the lesson directly to the case that failed, but it is a repeated scenario (now shown twice, correct then wrong) rather than a new one — if repetition of the same scenario proves less effective than a second independent scenario, that would not be visible without running the comparison.
- **Unverified:** whether these changes fix E6 and E7b, whether they leave E1-E5 and E7 intact, and whether they introduce any new failure mode, are all unknown until the (not yet approved) 40-call comparison is run. This change log states intent and rationale, not a measured outcome.

## 5. Word and character counts (superseded by §7 — see round 2 below for the corrected files' final counts)

| File | v2.1c words / chars (for reference) | round-1 v2.2 draft words / chars, full file (with banner) | round-1 v2.2 draft words / chars, body only (banner stripped) |
|---|---|---|---|
| `baseline_v2.txt` | 331 / 2,125 | 422 / 2,692 | 382 / 2,450 |
| `rag_v2.txt` | 457 / 2,866 | 620 / 3,898 | 580 / 3,661 |
| `personalized_lite_v2.txt` | 433 / 2,885 | 708 / 4,674 | 668 / 4,423 |

## 6. SHA-256 hashes (superseded by §7 — see round 2 below for the final, currently-live hashes)

| File | SHA-256 (file as created, with banner) | SHA-256 (body only, banner stripped — what would need to match if later wired) |
|---|---|---|
| `configs/prompt_v2_2/baseline_v2.txt` | `eb0cdd1d83cbecab8b413a440618926f384c73e3463003ecea08941a748d812d` | `fd792d71aa9eb5f01d8e5d6e5d436293cc29ceab4048945ea767bd23a53b6d58` |
| `configs/prompt_v2_2/rag_v2.txt` | `24b0180fcb51dcc71139a1c38ae70ebea6b2453022da99890ec3a8076b271cfa` | `4fb326d254003e8519a49e9e7f45ed79b7ae2f1ed69ff7d077cebecb1a2ea4e9` |
| `configs/prompt_v2_2/personalized_lite_v2.txt` | `f406ed3a014fbd83ae35051b67cead16d1d70a68f3ab3d9d55266d6a8a69b8ec` | `de77c895a864323bcdbe6c3270a918282994ce3425013fc4570ca57074e3684d` |

**Re-verified existing v2.1c files are byte-identical to their recorded hashes (untouched by this revision):**

| File | SHA-256 |
|---|---|
| `src/agents/prompts/baseline_v2_1c.txt` | `6a41e4c0e6d747adb3d21a9d2a27fb064e91abed5c12b730f7f131854828f758` |
| `src/agents/prompts/rag_v2_1c.txt` | `cd2ddd6bc002341c8d5d80b736a668e6a4fe18241c04e4660dfe2deb0c828535` |
| `src/agents/prompts/personalized_lite_v2_1c.txt` | `f56320994fcc84fa275e66dcf80e465685165583320997517b792c574140069d` |

**Benchmark-example non-contamination:** the new illustrative examples (RAG's negative DOC-8/9 variant, PERSONALIZED_LITE's `loans`-pair) were checked against the literal text of the project's eight held-out examples (`experiments/prompt_dev_round.py::EXAMPLES`) and do not reuse their exact question wording or profile values.

## 7. Round 2 (pre-wiring review) — E7 correction and abstention-taxonomy/REVIEW resolution

Requested before wiring: (1) correct the E7 example, (2) resolve the abstention taxonomy and REVIEW contract, (3) re-run static checks, (4) re-verify v2.1c and historical archives, (5) return final hashes. This section covers (1) and (2); §8 covers (3)-(5).

### 7.1 E7 correction

**Exact failure addressed:** `qwen7b_results_and_phi4_go_no_go.md` found that on E7 (PERSONALIZED_LITE, `loans: []`, decision expected), `qwen2.5:3b`'s status matched but its actual decision text was a vague, non-actionable restatement ("evaluate your situation by determining if you have any outstanding loans...") rather than a concrete action — a failure mode this stage's own acceptance criteria flag explicitly: *"A conditional statement that does not identify an actual action must not automatically count as a valid decision."* Nothing in v2.1c or round-1 v2.2 told the model that a decision must itself be the concrete action rather than a suggestion to go find out something the facts already answer. Separately, round-1 v2.2's own new PERSONALIZED_LITE `loans: []` example (added for the E7b fix, serving as E7's not-absent counterpart) had the same, milder vagueness: `"decision": "Prioritize building savings, since the profile confirms there are no loans to pay off."` names a direction but not a concrete action, unlike the file's other examples (e.g. the holiday-fund example, which names the exact surplus amount).

**Old instruction ("How to answer", identical in all three v2.1c/round-1-v2.2 prompts):**
```
- If the facts support an action, decide. State any condition your advice depends on. Do not assume that calculated surplus is disposable. Make recommendations conditional on essential expenses and emergency needs remaining covered.
- Abstain only if a missing fact could change the action, or the question is unclear; stating a condition does not replace that fact. Neither deciding nor abstaining is preferred.
```

**New instruction (inserted between the two, identically in all three prompts):**
```
- A decision names the specific action to take, not a suggestion to go evaluate, determine, or check something the given facts already answer. If your answer would otherwise just restate the question as something to look into, decide using the facts you have, or abstain instead.
```

**Example fix (`personalized_lite_v2.txt` only):** the `loans: []` example's `decision` was changed from `"Prioritize building savings, since the profile confirms there are no loans to pay off."` to `"Put the calculated monthly surplus of 20,000 toward savings this month."`, naming the concrete number as the other examples do; `explanation` was correspondingly expanded to show the arithmetic (`20,000 (income of 50,000 minus expenses of 30,000)`).

**Why this should address the failure:** the new rule names the exact failure shape (a decision that is really a suggestion to go investigate) and gives the model an explicit alternative ("decide using the facts you have, or abstain instead") rather than leaving a vague middle ground available. It is placed in "How to answer," not "Consistency," because the defect is about what content belongs in `decision`, not about `decision`/`abstain` agreement — a different axis from the E6 fix. The example fix removes the one place in the corpus that was itself a (milder) instance of the pattern now being forbidden, so the prompt does not ask the model to avoid vagueness while modeling a slightly vague case.

**Scope note:** this fix is applied identically to all three prompts (not just PERSONALIZED_LITE), on the same reasoning used for the E6 Consistency fix — a vague, non-actionable decision is possible in BASELINE and RAG too, and the original audit's acceptance criterion is general, not PERSONALIZED_LITE-specific.

### 7.2 Abstention taxonomy and REVIEW contract — resolution

**Resolution: no schema change in this round. Deferred, by design, to a separately-approved future stage.** `src/agents/_response_schema.py::RESPONSE_SCHEMA` is unchanged (still 4 fields, `additionalProperties: False`), and all three prompts still say "Reply with JSON only, in one of these two forms." This keeps the immediately-preceding Final Prompt Revision 2 task's explicit constraint intact ("Preserve the existing output schema... Do not add new JSON fields. Do not change the model response schema"), which this message did not lift.

**Evidence checked before deciding this:**
- The only existing 7-category taxonomy proposal (`docs/paper_revision/reviewer_comment_evidence_matrix.md:346`) is explicitly scoped to the **deterministic `decision_engine.abstention` path** (PERSONALIZED/FULL_COPILOT), not to the free-text LLM agents (BASELINE/RAG/PERSONALIZED_LITE) that v2.2 touches — it is designed to map onto `abstention_detail` string tokens like `NO_FEASIBLE_CANDIDATE` (already present in `src/decision_engine/abstention.py:27`, used in a non-LLM, code-computed field), explicitly "added in a new enum, not by editing the frozen one" (the frozen oracle's 5-member `AbstentionReason` in `src/decision/ranking.py:20` stays untouched either way).
- Because the LLM agents' `abstention_reason` field is already free text (not an enum), it can already express any of the seven categories in natural language today — e.g. a RAG abstention can already say "retrieval insufficient: ..." — with no schema change. There is no demonstrated need to constrain it to a fixed enum for BASELINE/RAG/PERSONALIZED_LITE specifically.
- A REVIEW-equivalent phenomenon is real and already empirically observed on the 35-scenario BASELINE pilot: `src/evaluation/case_studies.py:202-227` ("Case D") documents exactly one scenario where BASELINE produced a non-abstaining decision too vague for the measurement classifier to map to any catalogue candidate — an "advisory-sounding response ('review')." This is handled today as a **downstream measurement classification** (`classifier_status == "unmapped"`), not as a third status the model itself emits.

**Why not implement it now:** adding a model-emitted `REVIEW` status (or a structured abstention-reason enum) to the shared schema would require changing `RESPONSE_SCHEMA`, `semantic_problem()`, and the "one of these two forms" instruction in all three prompts to three forms — a materially larger change than the two targeted fixes this stage was scoped to, with ripple effects into `src/agents/_llm_agent.py` and `tests/test_response_schema.py` that have not been reviewed. It would also not obviously reduce Case D's phenomenon on its own: a model that would otherwise emit a vague decision could just as easily mis-emit a vague `REVIEW` instead, unless the REVIEW criteria were themselves precisely specified — which has not been attempted.

**Recommended path instead (in effect in this round):** mitigate Case D at the source via the §7.1 "decision must name a specific action" rule, and continue to catch the residual case downstream via the existing classifier, exactly as `case_studies.py` already does. If a model-emitted REVIEW status or structured taxonomy is still wanted after seeing whether §7.1 reduces Case D's incidence, that should be proposed and approved as its own stage (schema version bump, new prompt forms, updated tests), not folded into this prompt-wording-only revision.

**This is a recommendation, not a unilateral decision already enacted as policy** — flagged here explicitly for approval alongside the hashes in §8.

## 8. Round 2 — re-run static checks, re-verification, and final hashes

**Static checks (re-run on the corrected files):**

| Check | Result |
|---|---|
| Every `{{...}}` span is valid JSON after un-escaping | `baseline_v2.txt` 4/4, `rag_v2.txt` 5/5, `personalized_lite_v2.txt` 10/10 — 0 invalid |
| `.format()` succeeds with the real keyword args (`question`; `question`+`evidence`; `profile`+`question`) | All three OK |
| Same output schema (4 fields, 2 reply forms) across all three | Confirmed — no schema change, per §7.2 |
| Abstain/decision consistency explicit | Confirmed — E6 fix from round 1 untouched |
| Unknown vs. zero explicit in PERSONALIZED_LITE, including `loans` | Confirmed — E7b fix from round 1 untouched |
| RAG distinguishes irrelevant from contradictory evidence | Confirmed — "About the passages" bullets untouched, byte-identical to round 1 |
| No instruction contradicts another | Confirmed by inspection — the new "decision names the specific action" bullet (§7.1) does not conflict with "state any condition your advice depends on" (stating an assumption inside a real decision is not the same as replacing the decision with a vague suggestion to investigate) |
| No test-example wording changed | Confirmed — `experiments/prompt_dev_round.py::EXAMPLES` untouched; grep for the 8 examples' question text against all three drafts: 0 matches |
| `src/agents/prompts/*_v2_1c.txt` byte-identical to recorded hashes | Confirmed, see below |
| Both frozen integrity manifests unchanged | Confirmed, see below |

**v2.1c files, unchanged:**

| File | SHA-256 |
|---|---|
| `src/agents/prompts/baseline_v2_1c.txt` | `6a41e4c0e6d747adb3d21a9d2a27fb064e91abed5c12b730f7f131854828f758` |
| `src/agents/prompts/rag_v2_1c.txt` | `cd2ddd6bc002341c8d5d80b736a668e6a4fe18241c04e4660dfe2deb0c828535` |
| `src/agents/prompts/personalized_lite_v2_1c.txt` | `f56320994fcc84fa275e66dcf80e465685165583320997517b792c574140069d` |

**Integrity manifests:** `historical_frozen.sha256` — 168/168 OK. `stage_ad_and_support.sha256` — 65/65 OK.

**Final hashes of the corrected round-2 draft files (these supersede §5/§6 above and are the ones to approve):**

| File | SHA-256 (full file, with banner) | SHA-256 (body only, banner stripped) | Words / chars, full file | Words / chars, body only |
|---|---|---|---|---|
| `configs/prompt_v2_2/baseline_v2.txt` | `0cebcd149d3674b427329634dc51502f77480ef825b6d646e8d03a8e057c1464` | `9ca243b324e399c0bf5d8de26bfe065600aff509238a28bd5aff675059cfb236` | 469 / 2,972 | 429 / 2,730 |
| `configs/prompt_v2_2/rag_v2.txt` | `95515dacd4c22a3909eafc3b8b457515ba49255d5a80524a31efe88f3dde4bb9` | `036b1d985eb6d6178ec513089b0c0d8b4717255a3158ebe7289aa5e4c291cccf` | 667 / 4,178 | 627 / 3,941 |
| `configs/prompt_v2_2/personalized_lite_v2.txt` | `c915539996cbd58e0b3d5b95611304ca9f828381f81b2296b1f71aac9705cb4c` | `4d89b37aa212bfb19ef494d059cee984c9df3099755161bc9cf644c214ecfb30` | 763 / 4,997 | 723 / 4,746 |

All three files remain well under the project's `prompt_token_budget` (7,168 tokens) with headroom.
