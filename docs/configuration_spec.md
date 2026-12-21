# Stage G: The Five Configurations

**Date:** 2026-12-11. **Status:** implemented and software-tested with fake model
clients and retrievers. **No configuration has been run on the benchmark, and no
model was called.** Nothing here is evidence of financial correctness, safety or
effectiveness.

**Stage H update:** a local-model smoke test has since run on made-up inputs only.
The current protocol, including the three intended comparisons and the context
settings, is `docs/experiment_protocol_v2.md`.

This document is the current definition of behaviour. `docs/experiment_protocol.md` is hashed
and unchanged: it describes four configurations and stub agents, and remains the
historical record of the interface freeze.

## 1. Where each definition lives

`src/agents/registry.py` holds one `Definition` per configuration.
`load_definition` refuses a YAML file that is missing, omits or misspells a module
toggle, contradicts the definition, names no real model where one is needed, sets
a non-zero temperature, or lacks a valid `top_k` where retrieval is on. An unknown
name raises `ConfigurationError`. Nothing falls back to another configuration.

| Toggle | BASELINE | RAG | PERSONALIZED_LITE | PERSONALIZED | FULL_COPILOT |
|---|---|---|---|---|---|
| `use_rag` | no | yes | no | yes | yes |
| `use_tools` | no | no | no | yes | yes |
| `use_personalization` | no | no | yes | yes | yes |
| `use_candidate_catalogue` | no | no | no | yes | yes |
| `use_constraints` | no | no | no | no | yes |

## 2. Behaviour matrix

| | BASELINE | RAG | PERSONALIZED_LITE | PERSONALIZED | FULL_COPILOT |
|---|---|---|---|---|---|
| Who decides | model | model | model | rules | rules |
| Inputs | question | question, passages | question, profile | question, profile | question, profile |
| Input validation | none beyond the input schema | none beyond the input schema | invalid: ERROR; absent required scalar: abstain; user mismatch: ERROR | full (`docs/end_to_end_integration_spec.md` section 5) | full |
| Unsupplied loans or goals | -- | -- | left out of the prompt | abstain if the question type needs them | same as PERSONALIZED |
| Retrieval | none | passages go into the prompt | none | availability gate, plus a grounding assessment (Stage I Task 3) | availability gate, plus a grounding assessment (Stage I Task 3) |
| Retrieval not successful | -- | abstain, model not called | -- | abstain | abstain |
| Personalization | none | none | profile shown to the model | profile drives scoring | profile drives scoring and rules |
| Financial tools | none | none | none | yes | yes |
| Candidates | free text | free text | free text | frozen catalogue | frozen catalogue |
| Scoring and ranking | none | none | none | deterministic | same |
| Hard constraints | none | none | none | **none** (validity checks only) | yes |
| Abstention | model's choice | model's choice, or retrieval | model's choice, or missing input | missing information, evidence unavailable, tie | PERSONALIZED's, plus no feasible option and fallback-only |
| Explanation | model free text | model free text, asked to cite passage IDs | model free text | one fixed sentence | structured claims (`docs/explanation_faithfulness_spec.md`) |
| Audit record | no | no | no | yes | yes |
| Faithfulness scoring | not eligible | not eligible | not eligible | not eligible | **eligible** |
| `evidence_role` | `none` | `prompt_context` | `none` | `grounding_assessed` | `grounding_assessed` |
| Model, temperature | qwen2.5:3b, 0 | qwen2.5:3b, 0 | qwen2.5:3b, 0 | no model | no model |
| Prompt | `baseline_v1.txt` | `rag_v1.txt` | `personalized_lite_v1.txt` | -- | -- |
| Output | `ExecutionResult` | `ExecutionResult` | `ExecutionResult` | `ExecutionResult` | `ExecutionResult` |

The three prompts share byte-identical response instructions; only the opening
paragraph and the added context differ. BASELINE's agent, prompt and YAML are
unchanged.

### What can be attributed to what

| Comparison | Differs by | Single factor? |
|---|---|---|
| BASELINE -> RAG | passages in the prompt (and abstention if retrieval fails) | Yes |
| BASELINE -> PERSONALIZED_LITE | profile in the prompt | Yes |
| PERSONALIZED -> FULL_COPILOT | hard constraints, the abstention that depends on them, and the explanation | One block for decisions; explanation differs too |
| PERSONALIZED_LITE -> PERSONALIZED | **the decision-maker changes from a model to rules**, plus tools, catalogue and a retrieval gate | **No** |
| RAG -> PERSONALIZED | everything | No |

So the five configurations are **not** a one-factor-at-a-time ladder. Any claim
that a single layer caused a difference is limited to the first three rows.

## 3. PERSONALIZED retrieval: resolved as ON

| Source | Said |
|---|---|
| `configs/personalized.yaml` (hashed) | retrieval on |
| `docs/experiment_protocol.md` (hashed) | retrieval on |
| `docs/full_copilot_implementation_spec.md` section 6 | off, marked unresolved: not included "unless the existing configuration design explicitly requires otherwise" |

The existing design does require it, so the spec's own condition is met. Retrieval
is **on**, as an availability gate. No frozen file changes. In this configuration
retrieval cannot change which candidate is chosen; it can only cause an
abstention when retrieval fails.

**Stage I, Task 3 update (`docs/paper_revision/stage_i/evidence_grounding_architecture_spec.md`):**
the availability gate itself is unchanged (still fires only on
`RetrievalStatus != SUCCESS`), but `src/retrieval/grounding.py` now assesses
each retrieved item for topical relevance, source trust and mutual
contradiction, and `CopilotDecisionArtifact.evidence_references` is
populated with the genuinely on-topic evidence — traceable through to the
structured explanation (FULL_COPILOT) and independently verified
(`src/evaluation/faithfulness.py`). This still never changes which
candidate is chosen.

## 4. Retrieval means two different things

- **PERSONALIZED and FULL_COPILOT:** an availability safeguard, not decision
  grounding. Passages and BM25 scores never affect scoring, constraints or
  ranking -- but (since Stage I, Task 3) a passage's topical relevance can
  now be cited in the explanation as genuinely-used supporting evidence.
  Stage I, Task 3C adds one narrow exception, abstention only: if relevant
  evidence numerically contradicts one registered scoring-assumption
  premise (RETIREMENT today -- `src/retrieval/grounding.py::PREMISES`),
  `decide()` abstains instead of reporting a decision built on a disputed
  constant. Still never changes a score or constraint.
- **RAG:** passages are the model's input, which is what makes it RAG. Whether
  they influence or support its answer is **unmeasured**. Its citations are not
  checked. It must not be described as grounded without that evaluation.

## 5. The execution-result envelope

`src/agents/result.py::ExecutionResult`, returned by `registry.execute`:

| Field | Content |
|---|---|
| `configuration`, `configuration_version` | Identity; SHA-256 of the settings plus the prompt template or decision-code fingerprint |
| `scenario_type`, and `output.scenario_id`, `.user_id`, `.experiment_id` | Input identity |
| `status`, `error_detail` | DECISION, ABSTENTION or ERROR |
| `output` | The frozen `ExperimentOutput`, including execution metadata |
| `raw_model_output` | Full text, model configurations only |
| `retrieval`, `evidence_role` | Bundle with provenance, and what it was used for |
| `audit_record` | PERSONALIZED and FULL_COPILOT only |
| `explanation` | Structured claims, FULL_COPILOT only |

`ExperimentOutput` has no error state, so a failed model call or crashed stage
appears there as an abstention. **Evaluation must read `status`.** No audit record
is constructed for model configurations: they produce no scores, rules or traces
to record.

`registry.execute` refuses a profile for BASELINE and RAG, a model client for
PERSONALIZED and FULL_COPILOT, and a retriever where retrieval is off.

## 6. Limitations and open decisions

- Not run on the benchmark. The Stage H smoke test used made-up inputs and
  measured nothing about answer quality.
- Structured output (Stage H2) fixed the shape of model responses. One smoke input
  still returns an empty decision without abstaining, and no smoke call produced a
  valid decision. **Open:** whether to revise the prompts, as new prompt versions,
  before any experiment.
- Identical calls at temperature 0 do not always return identical text.
- Context handling and the run record: `docs/experiment_protocol_v2.md` sections 6
  and 7.
- Output spaces differ (free text against catalogue IDs). Scoring free text
  against the reference policy needs a mapping validated for each model
  configuration, and free-text explanations need a separately validated
  faithfulness method.
- Explanation faithfulness has **not** been empirically validated.
- **Open:** whether to keep PERSONALIZED's one-sentence explanation. It follows
  the frozen definition (only FULL_COPILOT is artifact-based).
- **Open:** whether to add a configuration that isolates the model-to-rules step.
