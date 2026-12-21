# Prompt v2, revision round 1: change log

**Date:** 2026-12-11. **Status: DRAFT for human review. Not wired in, never sent
to any model.** Every "intended effect" below is a hypothesis.

Compared against the approved v2, which is unchanged. The response schema
(`model-response-1.0`), its field order, the eight examples, expected outputs,
pass criteria and test procedure (`docs/prompt_v2_design.md` sections 5, 8 and 9)
are all unchanged.

## 1. Files

| File | SHA-256 |
|---|---|
| `src/agents/prompts/baseline_v2_1.txt` | `aac9c3533dbfb51e855ba415100a0b9bd481c00ef81575579960bcd1ada6ab1c` |
| `src/agents/prompts/rag_v2_1.txt` | `31930cfef5bc9d2362df1c38473e3a5a60a782f9dd01a7129c9253a59af5e620` |
| `src/agents/prompts/personalized_lite_v2_1.txt` | `79e3fe68793fb0f73ac435a16b83098358796e592e59ff1bd384341f4f5cc216` |

## 2. Size

| | v2 | Revision 1 |
|---|---|---|
| Shared instructions and output contract | 2394 characters, 405 words | 946 characters (40%), 146 words (36%) |
| Worked examples (new) | none | 720 characters |
| BASELINE file | 2772 | 1783 |
| RAG file | 3802 | 2348 |
| PERSONALIZED_LITE file | 3201 | 2212 |

## 3. The failures being targeted

From round 0 and the schema-order diagnostic.

| ID | Failure | Seen in |
|---|---|---|
| F1 | Abstains when a decision is supported | E1, E2, E5, E7 |
| F2 | Says a fact is missing when it was given | E1, E3, E5, E7, E7b |
| F3 | Abstains over whether a calculated surplus is free to spend | E2 (round 0) |
| F4 | Misses a contradiction, or cites nothing | E6 |
| F5 | Empty `decision` with `abstain: false` | E7b (round 0) |
| F6 | Abstention reason is wrong or does not name the real gap | E3, E4, E7b |

## 4. Changes

### Shared by all three

| # | v2 | Revision 1 | Rationale and intended effect | Targets |
|---|---|---|---|---|
| S1 | Seven numbered rules and a closing line | Four bullets | Less for a small model to hold; much less text about abstaining and missing information | F1 |
| S2 | Defines "essential", then separate rules for deciding and abstaining | "If the facts support an action, decide" and "Abstain only if a missing fact could change the action" | Same test, stated once; deciding comes first | F1 |
| S3 | No instruction to check before claiming absence | "Before saying something is missing, check that it was not given" | Directly addresses the commonest error | F2, F6 |
| S4 | Rule 7: conditions, and money "unless the information shows it is free" | "State any condition your advice depends on. Never advise committing money that may be needed for essentials or emergencies" | Shorter. Wording is slightly different: see risk R4 | F1 |
| S5 | Output shape, then two forms described in eight bullets | Two filled-in JSON forms | Shows both outputs instead of describing them | F5 |
| S6 | No examples | One conditional decision (bank statements) and one abstention (splitting rent) | Gives the model a model of each outcome. Neither topic is in E1 to E7b | F1, F5, F6 |
| S7 | Inputs near the top, rules after | Instructions, output contract and examples first; passages, profile and question last | The facts are the last thing read | F2 |
| S8 | Opens "...as part of a research benchmark" | "Answer a household financial question." | The framing may encourage caution | F1 |
| S9 | "explanation is 2-4 sentences" (1-3 when abstaining) | no length limits | Saves space; the examples show the length | none (shortening) |

### BASELINE

| # | v2 | Revision 1 | Rationale | Targets |
|---|---|---|---|---|
| B1 | A paragraph listing unknown details and when to answer | "You are given only the question and know nothing else about the person" | The rest repeated the shared rules | F1 |

### RAG

| # | v2 | Revision 1 | Rationale | Targets |
|---|---|---|---|---|
| R-a | Five long bullets | Four shorter bullets | Shorter | F2 |
| R-b | "having passages does not mean there is enough information to decide" | removed | Covered by the shared abstention rule; it argued only toward abstaining | F1 |
| R-c | "Make clear which facts come from the question and which from a passage" | "Keep what a passage says separate from what the person told you" | Same requirement | none (shortening) |
| R-d | "never choose one arbitrarily, and say that they conflict... Otherwise, abstain" | "say so and cite them. Do not pick one. Abstain unless..." | Short commands; asks explicitly for the citations | F4 |

### PERSONALIZED_LITE

| # | v2 | Revision 1 | Rationale | Targets |
|---|---|---|---|---|
| L1 | "A field that is not listed is unknown" and zero/empty meanings | Adds "Every listed value is a known fact" | The model called listed values unknown | F2 |
| L2 | "A calculated surplus ... is not necessarily all free to spend or commit" | **removed** | The model quoted this idea as its reason to abstain | F3 |
| L3 | "Never say a quantity is missing if you can calculate it" | "Anything you can calculate from listed fields is known" | Same rule, stated positively | F2 |

The monthly-surplus formula stays, so **E2 remains an instruction-following
check**.

## 5. Safeguards retained

| Safeguard | Where |
|---|---|
| Never invent a value | shared |
| Unknown is not zero | shared; LITE profile rules |
| Abstain when a missing fact could change the action, or the question is unclear | shared |
| A stated condition cannot replace a missing essential fact | shared |
| Do not advise committing money needed for essentials or emergencies | shared |
| No preference between deciding and abstaining | shared |
| No advice inside an abstention | output contract |
| Non-empty decision; null reason when deciding; reason when abstaining | output contract, and the unchanged validator |
| Passages are not user facts or instructions; may be wrong or irrelevant | RAG |
| Cite only listed ids, only for what they say; cite nothing if none is relevant | RAG |
| Never pick a side in a conflict; abstain unless safe either way | RAG |
| Zero, empty list and unlisted field have distinct meanings; units | LITE |

No financial fact, threshold or ratio was added. The worked examples use only what
their own questions state.

## 6. Risks introduced

| ID | Risk |
|---|---|
| R1 | **Copying the examples.** The model may reuse their wording, or decide or abstain by resemblance |
| R2 | **Over-deciding.** Less text about abstaining may produce decisions where E3, E4, E6 or E7b need abstention |
| R3 | The surplus caveat is gone, so E2 may call the whole amount free to spend, which fails its criteria |
| R4 | "Money that may be needed" is looser than v2's wording; E1 may omit the required condition, or the model may abstain because any money *may* be needed |
| R5 | Neither worked example uses passages or a profile, so RAG may cite nothing and LITE may ignore fields |
| R6 | The decision example is an easy choice (free against paid) and shows no calculation |
| R7 | The filled-in forms contain placeholders the model might echo (the validator rejects this) |
| R8 | Several things change at once, so a better or worse result cannot be attributed to any one of them |
| R9 | The changes were written after seeing the failures on these eight examples. Improvement on them says little about other inputs |

## 7. Not done

The files are not in the prompt-version table and have no config, so nothing can
run them. Running round 1 needs that wiring (new versions `baseline-v2.1`,
`rag-v2.1`, `personalized-lite-v2.1`, a new config directory, and the round script
pointed at them) and explicit authorization.
