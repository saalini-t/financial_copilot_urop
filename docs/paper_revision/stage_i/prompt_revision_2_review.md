# Prompt Revision 2 (v2.2) — Static Review

**Status: DRAFT AND REVIEW ONLY.** No model call, download, or pull was made during this stage. The drafts are not wired into `src/agents/_prompts.py` and the active prompt version remains `*-v2-1c` throughout. No commit or push occurred.

## 1. Files created

- `configs/prompt_v2_2/baseline_v2.txt` (draft, not wired)
- `configs/prompt_v2_2/rag_v2.txt` (draft, not wired)
- `configs/prompt_v2_2/personalized_lite_v2.txt` (draft, not wired)
- `docs/paper_revision/stage_i/prompt_revision_2_change_log.md`
- `docs/paper_revision/stage_i/prompt_revision_2_review.md` (this file)

## 2. Files left unchanged

- `src/agents/prompts/baseline_v2_1c.txt`, `rag_v2_1c.txt`, `personalized_lite_v2_1c.txt` — re-verified byte-identical to their recorded SHA-256 hashes (§3 below).
- `src/agents/_prompts.py` — `git diff --stat` reports no change; `PROMPT_FILES` still maps only to the existing `v1`/`v2`/`v2-1c` versions. The new drafts are not referenced anywhere in this file.
- `configs/prompt_v2_1c/*.yaml`, `configs/prompt_v2/*.yaml` — untouched.
- `experiments/prompt_dev_round.py` — `git diff --stat` reports no change; the eight benchmark examples and `APPROVED_SHA256`/`APPROVED_SHA256_V2_1C` dictionaries are untouched.
- The two Qwen archives (`prompt_dev_round1_v2_1c/`, `prompt_dev_round1_v2_1c_qwen7b/`), both integrity manifests, and every other frozen/historical artifact listed in prior Stage I reports — untouched.

## 3. Three prompt hashes

See `prompt_revision_2_change_log.md` §6 for the full table (file-as-created and banner-stripped body hashes for each draft). Reproduced here for convenience:

| File | SHA-256 (as created) |
|---|---|
| `baseline_v2.txt` | `eb0cdd1d83cbecab8b413a440618926f384c73e3463003ecea08941a748d812d` |
| `rag_v2.txt` | `24b0180fcb51dcc71139a1c38ae70ebea6b2453022da99890ec3a8076b271cfa` |
| `personalized_lite_v2.txt` | `f406ed3a014fbd83ae35051b67cead16d1d70a68f3ab3d9d55266d6a8a69b8ec` |

## 4. Exact E6 correction

Added, identically, to all three drafts' "Consistency" block:

> Never write a tentative, cautious, or fallback action (such as "Wait", "Hold off", or "Check first") into "decision" while "abstain" is true. A reasoned leaning, or a condition under which you would otherwise act, belongs in "explanation", never in "decision". If you abstain, "decision" is exactly "", with no exceptions.

Plus, in `rag_v2.txt` only, a negative (wrong-answer) variant of the existing `[DOC-8]`/`[DOC-9]` worked example, explicitly labeled invalid, showing the literal failure pattern observed (`"decision": "Wait to find out which passage is correct"` alongside `"abstain": true`).

## 5. Exact E7b correction

Added to `personalized_lite_v2.txt`'s "About the profile" block:

> This applies to list fields too, including loans: a profile that does not list loans at all means loan information is unknown, not that there are no loans. Only a profile that lists loans as [] confirms there are no loans. Never assume the existence of, or recommend repaying, a loan you were not shown.

Plus a new worked example pair contrasting `"loans": []` (confirmed none — decide) against `loans` entirely absent (unknown — abstain, since the question is specifically about loan prioritization), using numbers and phrasing distinct from the real E7/E7b to avoid contaminating the held-out benchmark examples.

## 6. How E4/E5 are guarded against regression

- **E4:** `baseline_v2.txt`'s only change is the new Consistency bullet, which constrains content while `abstain:true`; the separate rule governing `abstain:false` + non-empty `decision` (the actual mechanism of the original E4 failure) is untouched, and both BASELINE worked examples are byte-identical to v2.1c.
- **E5:** `rag_v2.txt`'s "About the passages" bullets (relevance filtering, citation rules, the DOC-7 single-relevant-passage example) are untouched, byte-identical to v2.1c. Only the Consistency block and a new example *after* the existing DOC-8/9 pair were added.
- **E1/E2/E3:** no wording relevant to any of these was touched in any file; all pre-existing worked examples are unchanged.

This was verified mechanically, not just asserted: a line-level diff of each new draft's body against its v2.1c source shows the only changes are (a) one added bullet in the Consistency block, identical across all three files, and (b) file-specific additions strictly after the existing content (RAG's negative example, PERSONALIZED_LITE's new bullet + example pair). No existing line was deleted or reworded in any of the three files.

## 7. Static validation results

| Check | Result |
|---|---|
| All three prompts use the same output schema (`decision`/`explanation`/`abstain`/`abstention_reason`) | **Pass** — identical four-key JSON contract in all three drafts, unchanged from v2.1c. |
| Abstention/decision consistency explicit | **Pass** — new bullet present, identically worded, in all three drafts. |
| Unknown vs. zero explicit in PERSONALIZED_LITE | **Pass** — existing general rule retained; new `loans`-specific bullet and example pair added. |
| RAG still distinguishes irrelevant from contradictory evidence | **Pass** — "use only relevant ones" / "if relevant passages conflict... do not pick one" bullets unchanged, byte-identical. |
| No instruction contradicts another | **Pass** (reviewed manually) — the new "never write a tentative action while abstaining" rule only scopes the `abstain:true` branch and does not conflict with "state any condition your advice depends on" (which applies to the `abstain:false` branch); the new `loans` bullet is a specific instance of the existing general missing-field rule, not a competing one. |
| Examples are syntactically valid JSON | **Pass** — every `{{...}}`-bounded span in all three files (4 in `baseline_v2.txt`, 5 in `rag_v2.txt`, 10 in `personalized_lite_v2.txt`) was extracted, unescaped, and parsed with `json.loads`; 0 failures. |
| `.format()` compatibility (the actual runtime call) | **Pass** — each draft's body (banner stripped) was called with `.format(question=..., evidence=..., profile=...)` exactly as `src/agents/_prompts.py`'s callers do; no `KeyError`/`IndexError` from unescaped braces. |
| No test-example wording changed | **Pass** — `git diff --stat experiments/prompt_dev_round.py` is empty; the eight `EXAMPLES` and their exact question/profile/passage text are untouched. New illustrative examples checked against that file's literal text; no overlap. |
| Earlier 1c prompts remain byte-identical | **Pass** — `sha256sum` of all three `*_v2_1c.txt` files matches their previously recorded hashes exactly. |
| Frozen manifests remain unchanged | **Pass** — `historical_frozen.sha256`: 168/168 OK. `stage_ad_and_support.sha256`: 65/65 OK. Re-verified after creating all five new files in this stage. |

## 8. Unresolved risks

- Whether the new Consistency bullet and RAG negative example actually stop `qwen2.5:7b-instruct` from producing `"decision": "Wait"` on E6 is **not known** — this is a hypothesis, not a measured result, and can only be checked by running the (not yet approved) comparison.
- Whether the new `loans` bullet and example pair fix E7b without over-triggering abstention on unrelated questions that happen to mention loans is **not known** for the same reason.
- The added length (see change log §4-5) could change model behavior in ways unrelated to the two targeted fixes; this is a plausible but unverified risk specific to in-context-example-heavy prompts.
- This review is static only: no semantic/behavioral testing of the drafts has occurred, by design, per the stage's explicit DRAFT AND REVIEW ONLY authorization.

## 9. Confirmation

- No model inference was run in this stage.
- No benchmark execution occurred.
- No model was downloaded or pulled.
- No existing prompt, configuration, or protocol file was modified.
- No frozen historical artifact was modified (both integrity manifests re-verified clean: 168/168, 65/65).
- No commit or push occurred.

Waiting for explicit review and approval of the exact prompt text in `configs/prompt_v2_2/` before any wiring or execution.

## 10. Round 2 addendum (pre-wiring corrections)

Requested: correct the E7 example, resolve the abstention-taxonomy/REVIEW contract, re-run static checks, re-verify v2.1c/archives, return final hashes. Full detail in `prompt_revision_2_change_log.md` §7-§8; summarized here.

- **E7 correction:** a new "How to answer" bullet, identical in all three drafts, requires `decision` to name a specific action rather than a suggestion to go evaluate/determine/check something the facts already answer — directly closing the gap found in `qwen7b_results_and_phi4_go_no_go.md` (E7's vague, non-actionable 3B response). `personalized_lite_v2.txt`'s own `loans: []` example was also tightened to name the concrete surplus amount (20,000) instead of a generic "prioritize savings" phrase.
- **Abstention taxonomy / REVIEW — resolved as: no schema change this round.** `RESPONSE_SCHEMA` and the "one of these two forms" instruction are unchanged in all three prompts. The 7-category taxonomy's one existing design (`docs/paper_revision/reviewer_comment_evidence_matrix.md:346`) targets the deterministic `decision_engine.abstention` path's `abstention_detail`, not the free-text LLM agents this revision touches — the LLM agents' existing free-text `abstention_reason` can already express any of those categories without a schema change. The REVIEW-equivalent phenomenon is real (`src/evaluation/case_studies.py` Case D, one observed scenario) but is already handled as a downstream measurement classification, not a model-emitted status; mitigating it at the source is exactly what the E7 fix above does. Recommend treating a model-emitted REVIEW status, if still wanted, as its own future, separately-approved stage. This is a recommendation for approval, not an already-enacted decision.
- **Static checks re-run on the corrected files:** all pass — JSON-span validity (4/5/10, 0 invalid), `.format()` compatibility, schema unchanged, no instruction contradictions, no benchmark-example leakage. See change log §8 for the full table.
- **v2.1c and historical archives:** re-verified unchanged — all three `*_v2_1c.txt` hashes match; `historical_frozen.sha256` 168/168; `stage_ad_and_support.sha256` 65/65.
- **Final hashes (supersede §3 above):**

| File | SHA-256 (full file, with banner) |
|---|---|
| `baseline_v2.txt` | `0cebcd149d3674b427329634dc51502f77480ef825b6d646e8d03a8e057c1464` |
| `rag_v2.txt` | `95515dacd4c22a3909eafc3b8b457515ba49255d5a80524a31efe88f3dde4bb9` |
| `personalized_lite_v2.txt` | `c915539996cbd58e0b3d5b95611304ca9f828381f81b2296b1f71aac9705cb4c` |

No model inference, download, wiring, or commit occurred in this round either.
