# Experiment Protocol, version 2.1

**2.1 change:** structured output and stricter response validation (section 7).

**Date:** 2026-12-11. **Status:** current protocol definition. **No benchmark
experiment has been run under it.** Nothing here is evidence of financial
correctness, safety or effectiveness.

Version 1 is `docs/experiment_protocol.md`. It is hashed, unchanged, and remains
the historical record: four configurations, stub agents, no context-window
setting. The historical BASELINE pilot belongs to version 1. Where the two
differ, version 2 governs new runs.

Related: `docs/configuration_spec.md` (behaviour matrix),
`docs/evaluation_protocol.md` (metric definitions),
`docs/explanation_faithfulness_spec.md`.

## 1. The five configurations

| Configuration | Who decides | What it is given | Output |
|---|---|---|---|
| BASELINE | language model | the question | free text in a JSON shape |
| RAG | language model | question + retrieved passages | free text in a JSON shape |
| PERSONALIZED_LITE | language model | question + user profile | free text in a JSON shape |
| PERSONALIZED | deterministic rules | question + profile; tools, fixed catalogue, retrieval gate | catalogue option, audit record |
| FULL_COPILOT | deterministic rules | as PERSONALIZED, plus hard constraints | catalogue option, audit record, structured explanation |

All five receive the same `ExperimentInput` for a given scenario. The three
model-based configurations use `qwen2.5:3b` at temperature 0 with the context
settings in section 6. The two rule-based configurations call no model.

## 2. Intended comparisons

The design is **three controlled pairwise comparisons**. It is not a
one-feature-at-a-time ablation ladder, and must not be described as one.

| # | Comparison | Intended change | Everything else that also changes |
|---|---|---|---|
| C1 | BASELINE vs RAG | retrieved passages added to the prompt | the prompt's opening instructions mention the passages and ask for citations; retrieval failure causes an abstention without a model call |
| C2 | BASELINE vs PERSONALIZED_LITE | profile added to the prompt | the prompt's opening instructions mention the profile and say an unlisted field is unknown; invalid or incomplete profiles end before the model is called |
| C3 | PERSONALIZED vs FULL_COPILOT | hard suitability constraints | the abstentions that depend on them (no feasible option, fallback only) and the explanation, which becomes structured claims |

The response-format instructions are byte-identical across the three prompts.

- **C1 and C2** change one block of input, together with the instructions that
  introduce it. They measure the effect of that package, not of the raw data
  alone.
- **C3 does not isolate hard constraints.** It measures constraints plus their
  abstention and explanation behaviour. Decision and abstention differences can be
  attributed to the constraint module and the rules that depend on it;
  explanation differences cannot be separated from the change of explanation
  generator.

## 3. Comparisons that change several things

| Comparison | What changes at once | Use |
|---|---|---|
| PERSONALIZED_LITE vs PERSONALIZED | model replaced by rules; financial tools, catalogue and retrieval gate added; output form changes | none as a controlled comparison |
| RAG vs PERSONALIZED | decision-maker, profile, tools, catalogue, role of retrieval | none |
| BASELINE vs FULL_COPILOT | everything | at most a labelled whole-system description |

No difference across the model/rules boundary may be attributed to a single
feature.

## 4. Retrieval semantics

| Configuration | `evidence_role` | Meaning |
|---|---|---|
| RAG | `prompt_context` | passages are model input. Whether the model used them, and whether they support its answer, is not measured. Citations in its text are not checked. |
| PERSONALIZED, FULL_COPILOT | `grounding_assessed` (Stage I Task 3; was `availability_gate_only`) | retrieval must succeed or the system abstains (unchanged). A document-topic-level relevance/trust/contradiction assessment (`src/retrieval/grounding.py`) now names genuinely on-topic evidence in `decision.evidence_references`, verified in the explanation -- but still plays no part in scoring or ranking. |
| BASELINE, PERSONALIZED_LITE | `none` | no retrieval |

BM25 scores are recorded and never change a candidate's score or rank. Retrieval
relevance against the real corpus has had one small (n=5), hand-verified
evaluation (`docs/paper_revision/stage_i/retrieval_evaluation_framework.md`);
a larger human-annotated study is still pending. RAG's effect on decision
quality remains unmeasured.

## 5. Personalization semantics

- PERSONALIZED_LITE: the profile is text in the prompt. A collection that was
  never supplied is left out, not shown as empty. The model may use it or ignore
  it.
- PERSONALIZED and FULL_COPILOT: profile values are inputs to deterministic
  features, scoring and (FULL only) constraints.

"Personalized" therefore names two different mechanisms.

## 6. Context window (model-based configurations)

| Setting | Value |
|---|---|
| Context window (`num_ctx`) | 8192 (the model supports 32768; the runtime default on the development machine was 4096) |
| Reserved for the response (`num_predict`) | 1024 |
| Prompt budget | 7168 tokens, including the chat template |
| Runtime truncation | disabled (`truncate: false`, `shift: false`) |
| Token counting | tokenizer built from the served model's own vocabulary |

Oversized prompts are handled deterministically:

- RAG drops whole passages, lowest rank first, and records included and excluded
  IDs and both token counts. A passage is never cut.
- If the top passage alone does not fit, or a BASELINE or PERSONALIZED_LITE
  prompt is over budget, the result is an ERROR and the model is not called.
- A response that reaches the reserve is an ERROR (`response_truncated`).
- A model whose tokenizer cannot be reconstructed is an ERROR
  (`context_unverifiable`).

The settings are part of each model configuration's `configuration_version`.
`top_k` is 5. A run in which passages were excluded did not give RAG everything
retrieval returned; report how often that happened.

## 7. Outcomes and the run record

Every execution ends in exactly one of **decision**, **abstention** or **error**.
A failed or unreadable model call is an error, never an abstention.

**Structured output.** BASELINE, RAG and PERSONALIZED_LITE send one schema,
`model-response-1.0` (`src/agents/_response_schema.py`), as Ollama's `format`:
an object with exactly `decision` (string), `explanation` (string), `abstain`
(boolean) and `abstention_reason` (string or null), all required. Prompts and
other runtime settings are unchanged. The schema's fingerprint is part of each
record and of the `configuration_version`.

**Validation.** The schema constrains shape only, so every response is checked
again:

| Check | Failure category |
|---|---|
| JSON object with exactly those four fields and types | `malformed_response` |
| names a decision, or abstains | `empty_decision` |
| non-blank explanation; no template placeholder | `invalid_response` |
| an abstention has a reason and no decision; a decision has no abstention reason | `invalid_response` |

All failures are errors and keep the raw text. A response that passes is
well-formed; that says nothing about whether it is correct. There is no fixed set
of allowed decision values for free text.

The historical BASELINE path (`run_scenario`, `baseline.py`) sends no schema and
applies none of the extra checks; it and the pilot outputs are unchanged.

**Repeatability.** Temperature 0 did not give identical text across repeated calls
in the smoke test. An experiment plan must state the number of repetitions and how
disagreement is reported.

`experiments/run_experiment.py` persists one record per execution
(`record_schema: run-record-1`): configuration and version, input and its hash,
status, error stage and category, raw and parsed output, retrieval bundle, audit
record or null, execution metadata, the exact prompt with its hash, model digest,
runtime version and settings, token counts and duration. Records are never
overwritten. Retrieved passages appear in them verbatim, so records must not be
published while corpus licensing is unresolved.

The frozen `ExperimentOutput` schema has no error state. Evaluation must read the
record's `status`; `experiment_output` is null for errors.

## 8. Limits on cross-configuration comparability

1. Model configurations answer in free text; rule configurations select a
   catalogue option. **No validated mapping between them exists**, so decision
   accuracy cannot yet be compared across that boundary.
2. Only FULL_COPILOT's explanations can be scored for faithfulness. Free-text
   explanations need a separately validated method.
3. PERSONALIZED's explanation is one fixed sentence and is not comparable with any
   other.
4. Abstention arises from different mechanisms (model choice, input checks,
   retrieval, decision rules), so abstention rates are not like for like.
5. Temperature 0 does not guarantee identical output across hardware or runtime
   versions.
6. The frozen reference policy is a research construct, not financial ground
   truth.

## 9. Before any experiment

- Decide and validate the free-text mapping, or restrict comparisons to what can
  be measured without it.
- Choose scenarios, repetitions and analysis in advance, in a new versioned plan
  with new run IDs and a separate output location.
