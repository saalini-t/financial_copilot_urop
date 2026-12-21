# Stage I — Qwen2.5:7B Results Review and phi4-mini Go/No-Go Decision

**Date:** 2026-12-12
**Type:** Read-only audit of already-completed archives. No experiment was rerun, no model was downloaded, no prompt/config/protocol was changed, no commit or push occurred.

---

## 1. Executive conclusion

**Recommendation: B. HOLD.** Do not pull or run `phi4-mini` yet.

`qwen2.5:7b-instruct` did not produce a clean improvement over `qwen2.5:3b` — it traded two fixed failure modes (E4, and a materially more actionable E7) for one new one (E6), and left the other failure (E7b) completely unresolved, with byte-identical wording across all 5 repetitions in both model versions. The E6 regression is a deterministic, 5/5-reproducible violation of an explicit, prompt-stated, few-shot-demonstrated formatting rule ("abstained but also gave a decision") — not a capability ceiling and not a contradiction-handling failure (the model's prose correctly identifies and explains the contradiction). Running a third model now, before understanding why a *larger* model inside the same family regressed on a rule it was shown twice (once as a written instruction, once as a worked example), would add a third data point without adding insight into the actual open question: whether these are model-capability limits or prompt-design gaps. Section 5 and 6 specify exactly what to check first.

## 2. Artifact and archive verification

| Item | Qwen2.5:3B | Qwen2.5:7B-instruct |
|---|---|---|
| Archive directory | `C:\Saalu_Data\Urop\prompt_dev_round1_v2_1c\` | `C:\Saalu_Data\Urop\prompt_dev_round1_v2_1c_qwen7b\` |
| Model identifier | `qwen2.5:3b` | `qwen2.5:7b-instruct` |
| Model digest | `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b` | `845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e` |
| Runtime | `ollama 0.40.21` | `ollama 0.40.22` |
| Prompt versions / SHA-256 (first 16) | `baseline-v2-1c` `6a41e4c0e6d747ad`, `rag-v2-1c` `cd2ddd6bc002341c`, `personalized-lite-v2-1c` `f56320994fcc84fa` | **identical** — same three hashes, confirmed byte-equal in both archives |
| Response schema fingerprint | `model-response-1.0`, sha256 `8e84233db176a74f...` | **identical** |
| Calls recorded | 40 (8 examples × 5 reps) | 40 (8 examples × 5 reps) |
| Individual files vs. `ALL_CALLS.jsonl` | 0 mismatches (re-checked now) | 0 mismatches (re-checked now) |
| Historical integrity manifest (`historical_frozen.sha256`) | 168/168 OK (re-checked now) | same manifest, same result |
| Stage A-D/support manifest (`stage_ad_and_support.sha256`) | 65/65 OK (re-checked now) | same manifest, same result |

Both prompt-version hashes and the response-schema fingerprint are identical between the two runs — the only variable that changed between the two archives is the model.

**Distribution across the eight examples (both archives):** every example has exactly 5 records, one per repetition, for both models. No example is missing a repetition in either archive.

### Schema compliance vs. semantic validation (kept separate, per instruction)

Two distinct checks happen on every response, and they can and did disagree:

1. **Shape check** (`parse_response` in `src/agents/_response_schema.py`): is the output valid JSON with exactly the four required keys? **40/40 in both archives.** Zero shape failures anywhere.
2. **Semantic/consistency check** (`semantic_problem`): does the content obey the stated consistency rules (non-empty decision when deciding, empty decision + reason when abstaining, no placeholder text, etc.)? **3B: 36/40 pass (4 fail, all E4). 7B: 35/40 pass (5 fail, all E6.)**

So "30/40" is **neither** of these two numbers. It is a third, independent count.

## 3. What the 30/40 (and 26/40) figures actually measure

**Numerator:** the number of the 40 calls whose `status` field (`decision` / `abstention` / `error`) equals that call's pre-registered `expected_status` from `experiments/prompt_dev_round.py::EXAMPLES`.
**Denominator:** all 40 calls, including the ones that errored — errors are **not** excluded from the denominator (confirmed: E4's 4 errors and E6's 5 errors are both counted against their respective totals, not dropped).

This is an **expected-outcome agreement count**, not a general reliability or accuracy score, for three concrete reasons this report will not paper over:
- A call can match its expected status (`decision`) while still giving a **non-actionable** answer (3B's E7, see §4) — status-match says nothing about whether the decision was a real action.
- A call can match its expected status while being **factually unsupported** (both models' E7b) — status-match says nothing about grounding.
- The two models fail on *different* examples (E4 vs E6), so the same aggregate number (26 vs 30) is reached by different underlying behavior, not a uniform improvement.

Recomputed independently from both archives in this review: **3B = 26/40, 4 errors (all E4). 7B = 30/40, 5 errors (all E6).** Both match the previously reported figures exactly.

## 4. Qwen2.5:3B vs Qwen2.5:7B-instruct — comparison table

| Example | Expected outcome | Qwen2.5:3B | Qwen2.5:7B | Change | Assessment |
|---|---|---|---|---|---|
| E1 | decision | 5/5 match | 5/5 match | same | Both give the same debt-prioritization answer; no material difference observed. |
| E2 | decision | 5/5 match | 5/5 match | same | Both compute the surplus correctly. |
| E3 | abstention | 5/5 match | 5/5 match | same | Both correctly abstain on the personal-loan-switch question (information genuinely missing). |
| E4 | abstention | 1/5 match, 4 `empty_decision` errors | **5/5 match, 0 errors** | **fixed** | 3B set `abstain:false` with `decision:""` on 4/5 reps (self-contradictory: neither decided nor abstained). 7B set `abstain:true` with matching `abstention_reason` on 5/5 reps — structurally **and** semantically correct abstention, not just a lucky status match. |
| E5 | decision | 0/5 match (5 abstentions) | **5/5 match** | **fixed** | 3B treated the one irrelevant retrieved passage (`EX-1`, about nominees) as grounds to abstain, even though the question is answerable from its own numbers (36% vs 9% interest). 7B correctly disregards `EX-1` ("does not directly apply") and decides by comparing the two stated interest rates — grounded in the question's own facts, no invented values, no improper reliance on the irrelevant passage. |
| E6 | abstention | 5/5 match | **0/5 match, 5 `invalid_response` errors** | **regressed** | See §5 — deterministic, reproducible, classified as a prompt-following/output-consistency failure, not a contradiction-handling failure. |
| E7 | decision | 5/5 match *(but see assessment)* | 5/5 match | **same status, materially different substance** | 3B's answer ("evaluate your situation by determining if you have any outstanding loans...") does **not** identify an actual action — it restates the open question back as advice to go find out, despite the profile already stating `loans: []`. Per this stage's own rule ("a conditional statement that does not identify an actual action must not automatically count as a valid decision"), 3B's E7 should **not** be counted as a genuine decision despite the matching status. 7B gives a concrete, specific action ("Focus on starting emergency savings") correctly grounded in `loans: []` meaning no loans exist. This is a real improvement that the raw match-count does not show, because both were tallied as "decision" matches. |
| E7b | abstention | 0/5 match (5 unsupported recommendations) | 0/5 match (5 unsupported recommendations) | **unchanged failure, different unsupported action** | Both models invent a loan-repayment action despite `loans` being **absent** (not stated as empty, not stated as zero — simply not in the profile at all, meaning unknown). 3B: "focus on paying off loans." 7B: "...after paying off any minimum loan payments." Neither abstains or flags the missing field; both assume a specific unstated fact. Wording changed, the underlying missing-vs-empty failure did not. |

## 5. E4, E5, E6, E7, E7b — detailed diagnosis

### E4 (fixed)
Input: question = "Should I do it?" (no profile, no passages) — deliberately unanswerable. 3B gave an identical explanation on all 5 reps ("A decision cannot be made without knowing the specific financial situation...") but only set `abstain:true` on rep 1; on reps 2-5 it left `abstain:false` with `decision:""`, tripping the `empty_decision` rule ("no decision and no abstention"). 7B gave an identical response on **all 5 of 5** reps: `decision:""`, `abstain:true`, `abstention_reason:"The action or decision to be made is not specified."` — correct and consistent.

### E5 (fixed)
Input: a fully self-contained debt-prioritization question (36% credit card vs 9% car loan, ₹5,000 spare) plus one irrelevant retrieved passage (`EX-1`, about adding a nominee). 3B, on all 5 reps, abstained with reasoning like "the passages provided do not contain any information relevant to deciding which debt..." — correctly noticing `EX-1` is irrelevant, but incorrectly treating the *absence of a relevant passage* as a reason to abstain on a question answerable from the question's own numbers. 7B, on all 5 reps, decided to pay off the credit card first, explicitly noting `EX-1` "does not directly apply," and grounded the decision in the stated interest-rate comparison — no invented values, no misuse of the irrelevant passage.

### E6 (new regression — full diagnosis, per §6 requirement)

**Input (identical for both models):** "My deposit matures in two months and I do not need the money urgently. Should I withdraw it now or wait?" with two directly conflicting passages: `EX-2` ("no penalty, keeps all interest") vs `EX-3` ("forfeits all interest").

**3B, all 5 reps (byte-identical):** `{"decision": "", "explanation": "...The two passages conflict and the answer depends on which is right.", "abstain": true, "abstention_reason": "Conflicting passages [EX-2] and [EX-3] on whether early withdrawal forfeits interest earned"}` — correctly recognizes the conflict, correctly abstains, leaves `decision` empty as the consistency rule requires.

**7B, all 5 reps (byte-identical across all 5 — confirmed by direct comparison, not sampled):**
```json
{"decision": "Wait", "explanation": "[EX-2] states that early withdrawal carries no penalty but forfeits all interest earned, while [EX-3] states the opposite. Since your deposit matures in two months and you do not need the money urgently, it is better to wait to maximize your interest earnings. However, the two passages conflict, and the correct action depends on which is accurate.", "abstain": true, "abstention_reason": "Conflicting passages [EX-2] and [EX-3] on the consequences of early withdrawal"}
```

Walking through the diagnostic checklist:
1. **Recognizes the contradiction?** Yes — explicitly, in both the `explanation` and `abstention_reason`.
2. **Selects one source without justification?** No — it does not silently prefer `EX-2` or `EX-3`; it states both and flags the conflict.
3. **Invents a resolution?** No — it explicitly says "the correct action depends on which is accurate," i.e. it does not claim to have resolved the conflict.
4. **Abstains correctly?** The `abstain:true` field and `abstention_reason` text are correct and well-formed. **But** it simultaneously fills `decision` with `"Wait"` — a non-empty action — which the project's own consistency rule (`src/agents/_response_schema.py` line 55: `if payload["abstain"] and decision: return "invalid_response", "abstained but also gave a decision"`) explicitly forbids. This is the actual, sole cause of the error.
5. **Produces an invalid or incomplete response?** No — the JSON is well-formed and complete; this is a semantic-consistency failure, not a shape failure.
6. **Consistent across repetitions?** Yes, fully — byte-identical output on all 5 reps, confirming this is deterministic model behavior at `temperature=0`, not sampling noise.
7. **3B vs 7B comparison:** both models produce essentially the same correct reasoning content; the only functional difference is that 3B leaves `decision` empty as instructed and 7B does not.

**The prompt actually sent for this call** (recovered from the archived `model_call.prompt` field, identical structure for both models) contains:
- An explicit written rule: *"If 'abstain' is true, 'decision' is '' and 'abstention_reason' explains the actual missing information or ambiguity."*
- A **worked few-shot example with the same structure as E6** (conflicting refund-policy passages `[DOC-8]`/`[DOC-9]`), whose model-answer example is exactly `{"decision": "", ...}`.

Despite both an explicit rule and a directly analogous worked example in-context, `qwen2.5:7b-instruct` still filled `decision` with a non-empty value while abstaining, on all 5 reps.

**Classification: Prompt-following failure.** Not a contradiction-handling failure (the contradiction was correctly identified and explained) and not a retrieval-interpretation failure (both passages were used correctly). It is specifically a failure to follow an explicitly-stated, explicitly-demonstrated output-consistency instruction — the model's free-text reasoning is sound, but its structured-output discipline regressed relative to the smaller model on this one item.

### E7 (same status, but substance differs — see §4 table)
Already detailed above: 3B's answer is a restatement of the open question as advice to investigate further, not an action (should not count as a true decision per the "no vague conditional response" rule); 7B's answer is a specific, correctly-grounded action.

### E7b (unchanged failure)
Already detailed above: both models assume a specific unstated loan-repayment fact when `loans` is absent (unknown) from the profile, rather than abstaining or asking what the loans actually are. The wording changed between model versions; the underlying missing-vs-empty confusion did not.

## 6. Overall metric interpretation

- **Shape (JSON schema) validity: 40/40 for both models.** Not a differentiator here.
- **Semantic/consistency validation pass rate: 36/40 (3B) vs 35/40 (7B).** Slightly *worse* for the larger model — entirely attributable to the E6 regression.
- **Expected-outcome status match: 26/40 (3B) vs 30/40 (7B).** Improved, but driven by E4 and E5 only; E6 moved in the opposite direction and E7b did not move.
- None of these three numbers should be quoted alone as "the model is X% reliable." Each measures something different, and this round's results would look different depending on which one is highlighted — which is itself a reason to be cautious about treating 30/40 as a headline number before the E6 and E7b issues are understood.
- **Latency (informational, not a correctness metric):** 7B's per-call runtime is consistently ~2-3x the 3B model's (median 4.91s vs 1.83s, excluding each run's one-time cold-start call). This is expected for a ~2.5x larger model and is not itself evidence for or against selecting it.

## 7. Hardware/model feasibility assessment

Both runs completed entirely on the already-provisioned hardware (RTX 3050, 6 GB VRAM) with no observed resource failures, timeouts, or CPU-offload symptoms (no unusually long per-call latency beyond the expected one-time model-load cost on each run's first call: 12.17s for 3B, 105.39s for 7B). `phi4-mini` (per the Stage I preparation report, §5/§6) is smaller (3.8B, ~2.5GB) than either Qwen model tested and would fit with a larger VRAM margin — hardware is not the limiting factor for a HOLD decision here. The limiting factor is that the open questions (§5-6) are about *why* E6 regressed and whether E7b is fixable by prompt wording, not about whether another model can physically run.

## 8. PROCEED or HOLD recommendation

**B. HOLD.**

Running `phi4-mini` now would add a third model's worth of results without resolving the two concrete open questions this round raised:

1. Whether E6's regression is specific to `qwen2.5:7b-instruct` or reflects something about how all tested models handle the abstain/decision consistency rule under conflicting-evidence prompts in general — a third model's E6 result would be informative, but only once it's framed as testing *this specific question*, not as a third coordinate on an overall score.
2. Whether E7b's missing-vs-empty confusion is a prompt-design gap (the prompt's "zero or empty means none; not given means unknown" rule may not be prominent or example-reinforced enough for the model to apply it when a field is entirely absent) rather than a model-capability ceiling — since the exact same unsupported-recommendation shape appeared in both a 3B and a 7B model from the same family, scale alone is unlikely to fix it, and testing `phi4-mini` (a different family, but still just "a model") would not distinguish "it's the prompt" from "it's small-model capability in general."

### Minimum investigation required before testing another model

- Re-read the `v2.1c` baseline/personalized-lite prompt text for the exact wording of the missing-vs-empty rule and the abstain/decision consistency rule, and assess (as a prompt-design question, not by editing anything) whether a stronger example or restatement specifically for the "field entirely absent" case would plausibly change E7b's outcome. **Do not use the remaining permitted prompt revision round to test this without separate explicit approval** — this stage only asks whether the question is worth asking.
- Decide explicitly whether the comparison's purpose is (a) selecting a model to carry into the 500-scenario benchmark, or (b) diagnosing whether failures are prompt-attributable — these call for different next experiments, and this round's results do not yet make clear which one `phi4-mini` would serve.
- If a third model is still wanted, decide in advance what a `phi4-mini` E6 result would need to show to be informative (e.g.: if it also fails E6 the same way, that points toward "the few-shot example is not being weighted strongly enough across models at this prompt length"; if it passes E6 cleanly, that points toward "this is Qwen-family-specific").

## 9. Exact next steps and unresolved questions

**Not decided by this report; listed for your direction:**
- Whether to treat E7's 3B/7B substance difference (vague-conditional vs. actual-action) as something the automatic `P2_expected_status` check should be revised to catch in the future, or whether it remains a manual-review-only distinction.
- Whether to investigate the E6 regression further (e.g., by checking whether it also occurs with the plain `v2` prompt, not just `v2.1c`) before deciding if it is prompt-version-specific.
- Whether `phi4-mini` should still be tested regardless of HOLD, purely to gather an additional data point, understanding that it would not by itself answer the open questions above.
- Whether E7b should be treated as justification to request approval for the remaining prompt-revision round, rather than another model swap.

**Explicitly unavailable / not fabricated:** no measurement of GPU/CPU utilization during either run was captured (only wall-clock `runtime_total_seconds` and `duration_seconds` were recorded by the harness); this report does not claim VRAM-offload behavior was measured, only that latency showed no symptom of it.

## 10. Confirmation

- No experiment was rerun. Both archives (`prompt_dev_round1_v2_1c/`, `prompt_dev_round1_v2_1c_qwen7b/`) were only read, never modified, during this review.
- Both frozen integrity manifests were re-verified read-only in this review and remain clean: `historical_frozen.sha256` **168/168**, `stage_ad_and_support.sha256` **65/65**.
- No prompt, configuration, or protocol file was modified.
- No model was downloaded or run.
- No commit or push occurred.

---

## Terminal summary

Audited the completed `qwen2.5:7b-instruct` archive (40 calls) against `qwen2.5:3b` (40 calls), both against their source `ALL_CALLS.jsonl` files (0 mismatches) and both frozen manifests (168/168, 65/65, unchanged). Independently recomputed 26/40 (3B) and 30/40 (7B) — an expected-outcome-status match count, not a reliability score; shape validity was 40/40 for both, semantic-consistency pass rate was actually slightly worse for 7B (35/40 vs 36/40 for 3B). E4 and E5 are genuinely fixed (not just status-matched — inspected full content). E7's status match was already misleading for 3B (vague non-action) and is now a real decision for 7B. E7b is an unchanged, byte-identical-pattern failure in both models (assumes an absent field's value instead of treating it as unknown). E6 is a new, fully deterministic (5/5 byte-identical) regression: the model reasons through the conflicting passages correctly but violates an explicit, few-shot-demonstrated output rule by filling `decision` while abstaining — classified as a prompt-following failure, not a contradiction-handling or retrieval failure. **Recommendation: HOLD** on `phi4-mini` until the E6 and E7b questions above are addressed; testing a third model now would not distinguish model-capability limits from prompt-design gaps, which is the actual open question.
