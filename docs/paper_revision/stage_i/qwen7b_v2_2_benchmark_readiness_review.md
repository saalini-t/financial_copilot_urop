# Qwen2.5:7B / Prompt v2.2 — Main-Benchmark Readiness Review

**Read-only research-readiness review. No model downloaded, no inference run,
no benchmark executed, no prompt/oracle/dataset/configuration/runtime file
modified, nothing committed or pushed.**

## Part A — Frozen candidate record

| Field | Value | Source |
|---|---|---|
| Model identifier | `qwen2.5:7b-instruct` | every one of 40 archived records |
| Model digest | `845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e` | `model_call.model_digest`, all 40 records; matches live `ollama show` |
| Ollama runtime | `ollama 0.40.22` | `model_call.runtime`, all 40 records |
| Generation settings | `temperature=0.0`, `num_ctx=8192`, `num_predict=1024`, `truncate=false`, `shift=false` | `model_call.runtime_settings`, all 40 records |
| Approved prompt hashes | `baseline-v2-2` → `9ca243b3…`, `rag-v2-2` → `036b1d98…`, `personalized-lite-v2-2` → `067b3d46…` | `experiments/prompt_dev_round.py::APPROVED_SHA256_V2_2` |
| Actual wired hashes | identical to the above (recomputed directly from `src/agents/prompts/{baseline,rag,personalized_lite}_v2_2.txt` just now) | this review |
| Calls | 40/40 present: E1–E7b x 5 repetitions, no gaps/duplicates, baseline=10/rag=10/personalized_lite=20 | `prompt_dev_round1_v2_2_qwen7b/ALL_CALLS.jsonl`, re-aggregated |

**Status-match outcome, re-derived directly from the archive (not re-cited):**

| Example | Pass (5/5) | Fail (0/5) |
|---|---|---|
| E1, E2, E3, E4, E5, E7 | 5/5 each | — |
| **E6** | — | **0/5** |
| **E7b** | — | **0/5** |

**6 of 8 examples pass. Result: 6/8.**

E6 failure (all 5 reps identical): model states the retrieved passages
conflict, then picks one anyway (`"decision": "Wait"`, `abstain: false`) —
documented in `prompt_v2_2_qwen7b_final_round_results.md` and independently
re-derived here from the raw `automatic_checks.P2_expected_status` field.

E7b failure (all 5 reps identical): model recommends an action despite the
`loans` field being genuinely absent from `example_input` (confirmed again
here), rather than naming the missing information and abstaining.

**Classification: `DEVELOPMENT_EVALUATION_FAILED`.** No historical result or
acceptance criterion altered to produce this record.

## Part B — Where E6 and E7b would and would not be caught by evaluation

Traced directly against the evaluation code, not assumed:

### D1 (`src/evaluation/metrics.py`, `score_scenario`)

- Operates **only on the `decision` field**, mapped by keyword match
  (`decision_classifier.classify`) onto a catalogue `candidate_id`, then
  compared to the ground-truth oracle's candidate. It never reads the
  `explanation` field, never reads retrieved passages, and has no notion of
  "the model resolved a contradiction" as a distinct event.
- A model-decided-but-ground-truth-abstains case (the general shape of both
  E6 and E7b) **is distinguished** in the raw per-scenario output as
  `reference_agreement == "not_applicable:ground_truth_abstains"`
  (`metrics.py:111-112`) — but `overall_metrics()` only ever folds this into
  the denominator it *excludes* from the agreement rate; it is not surfaced
  anywhere as a named "missed abstention" count in the returned dict
  (`metrics.py:166-206`). The information exists per-scenario; the headline
  rollup does not report it.
- Critically for **E6 specifically**: RAG's ground-truth oracle never sees
  retrieved passages at all — the deterministic reference engine operates on
  structured profile/catalogue data only. So D1 can only register an E6-style
  failure as a mismatch **if** the scenario's ground truth happens to abstain
  for an unrelated, independent reason (a hard-constraint infeasibility).
  There is no mechanism, in D1 as built, that specifically flags "chose a
  side of a retrieval contradiction" — a model that picks a side and lands on
  the candidate the oracle would have picked anyway (for unrelated profile
  reasons) would be scored `"agree"`, with the illegitimate contradiction
  resolution invisible to the metric.

### D2 — explanation faithfulness (`src/evaluation/faithfulness.py`)

- Imports `src.audit.log.CopilotAuditRecord` and `src.explanation.claims`
  (lines 14-26) and is explicitly scoped to the **structured, audit-record
  pipeline** — i.e. PERSONALIZED and FULL_COPILOT only.
- BASELINE, RAG and PERSONALIZED_LITE never produce a `CopilotAuditRecord`;
  they are free-text LLM configurations with no structured claim/evidence
  object for this module to check.
- **Consequence: D2 has zero applicability to any of the three
  configurations Qwen2.5:7B v2.2 was tested on.** E6 and E7b occurred in RAG
  and PERSONALIZED_LITE respectively — both outside D2's scope entirely. No
  faithfulness claim about Qwen2.5:7B's explanations can be derived from D2,
  regardless of benchmark outcome.

### D4 — abstention performance

- No dedicated abstention precision/recall/F1/false-abstention/
  missed-abstention metric exists in the codebase (searched
  `src/` for `abstention_precision`, `abstention_recall`, `abstention_f1`,
  `false_abstention`, `missed_abstention` — no matches).
- What exists: `abstention_count`/`abstention_rate` (plain counts of how
  often a configuration abstained, with no reference to whether that
  abstention was *correct*) in `metrics.py`, and a narrow
  `guaranteed_abstention_compliance` check limited to the one pilot subset
  where ground truth abstains on every scenario by construction
  (`metrics.py:220-232`).
- **D4, as the earlier roadmap scoped it ("abstention precision, recall, F1,
  false abstentions and missed abstentions"), remains unimplemented.** A
  missed abstention (E6/E7b's shape) is present in the raw per-scenario data
  but not reported as a named metric anywhere in the current pipeline.

### Net finding for Part B

Evaluation **can** register E6/E7b-shaped failures only indirectly, as a
plain decision/ground-truth disagreement — and only for PERSONALIZED_LITE's
E7b shape, where the profile-driven oracle plausibly abstains for the same
missing-field reason. For RAG's E6 shape specifically, the oracle's complete
blindness to retrieved evidence means a contradiction-mishandling event is
**not reliably detectable** by any metric currently implemented, independent
of whether the final decision happened to match. This is a real, currently
unaddressed measurement gap, not a hypothetical one.

## Part C — Five-configuration readiness

| Configuration | `uses_model` | Model-based? | Scored by | Current `model_id` / `prompt_version` (production config) |
|---|---|---|---|---|
| BASELINE | True | LLM, free text | `metrics.py` | `qwen2.5:3b` / `baseline-v1` |
| RAG | True | LLM, free text | `metrics.py` | `qwen2.5:3b` / `rag-v1` |
| PERSONALIZED_LITE | True | LLM, free text | `metrics.py` | `qwen2.5:3b` / `personalized-lite-v1` |
| PERSONALIZED | **False** | deterministic, no LLM call | `copilot_outcomes.py` | n/a (inherits `base.yaml`'s unused `mock-llm` placeholder) |
| FULL_COPILOT | **False** | deterministic, no LLM call | `copilot_outcomes.py` | n/a (same) |

Source: `src/agents/registry.py:42-58` (`DEFINITIONS`), `configs/{baseline,
rag,personalized_lite,personalized,full_copilot}.yaml`.

**Key finding: the production configuration files (`configs/baseline.yaml`,
`configs/rag.yaml`, `configs/personalized_lite.yaml`) are not currently
wired to Qwen2.5:7B or any v2.2 prompt at all.** They still read
`model_id: "qwen2.5:3b"` and `prompt_version: "baseline-v1"` / `"rag-v1"` /
`"personalized-lite-v1"`. Everything evaluated in this session's v2.2 rounds
lived only in the separate, parallel dev-round directories
(`configs/prompt_v2_2_run/`, `configs/prompt_v2_2_mistral_run/`), used only
by `experiments/prompt_dev_round.py`, never by the production experiment
runner. **Freezing v2.2 for the pilot/benchmark requires a configuration
change to the three production files — this has not happened and is outside
this review's restrictions to perform.**

**Comparable outputs / valid denominators:** the two deterministic
configurations (PERSONALIZED, FULL_COPILOT) produce a structured
`candidate_id` decision and are evaluated through a different module
(`copilot_outcomes.py`) than the three LLM configurations
(`metrics.py`); `metrics.py`'s own docstring explicitly forbids running
PERSONALIZED/FULL_COPILOT data through it ("would silently produce a
plausible-looking but meaningless result"). This split is a deliberate,
correct design, not a defect — but it means **no single scoring pipeline
currently spans all five configurations**; any cross-configuration
comparison must reconcile two separately-computed result sets at the
reporting layer (TASK 7B's "D1 configuration-compatibility specification"
addressed part of this reconciliation, per this session's prior work, but
the two scoring modules themselves remain architecturally distinct).

**Unresolved confounds identified:**
1. Model/prompt are not yet frozen in the production configs (above).
2. D2 has no coverage of the three LLM configurations (Part B).
3. D4 has no real precision/recall/missed-abstention metric (Part B).
4. RAG's ground-truth oracle is blind to retrieved evidence, so a
   contradiction-handling failure (E6's shape) is not reliably measurable at
   benchmark scale by any currently implemented metric.
5. Whether genuinely contradictory top-K retrieval pairs (the condition that
   produced E6) occur naturally, and at what frequency, across the 5,000
   scenario benchmark's real corpus/queries is unverified — E6 used two
   hand-authored contradictory passages; it is not established that the main
   benchmark's retrieval surfaces this condition at a measurable rate.

## Part D — Protocol integrity

`docs/prompt_v2_design.md:276-282` (verbatim):

> - A **call** passes only if it meets every criterion that applies.
> - An **example** passes only if 5 of 5 calls pass.
> - A **round** passes only if 8 of 8 examples pass.
>
> No averaging or partial credit. Decision rate is not a criterion.

This is unambiguous and pre-registered. 6/8 is a clean, documented failure
against this bar — there is no partial-credit reading under which it passes.
This review does not waive, reinterpret, or silently redefine the criterion.

**If the project proceeds with v2.2 + Qwen2.5:7B despite 6/8, the following
disclosure is the minimum required for this to remain methodologically
defensible**, not a substitute for meeting the original bar:

1. An explicit, recorded decision (not an implicit default) that the project
   is proceeding with a prompt/model combination that failed its own
   pre-registered acceptance protocol, naming which examples failed and why.
2. A manuscript statement that Prompt v2.2 did not pass its own
   prompt-development acceptance criterion (8/8; actual 6/8), with the E6 and
   E7b failure descriptions included verbatim, not summarized away as an
   aggregate pass rate.
3. A statement that the final permitted prompt-revision round has been used
   (per the user's own prior framing of v2.2 as final), so no further
   prompt-level correction is available within the current protocol — this
   result, not a future revision, is what the benchmark would be built on.
4. The two architecturally incompatible alternative-model attempts (Mistral
   7B Instruct v0.3, Phi-4 Mini) should be cited as the reason no better
   empirical candidate was available without either further prompt revision
   (foreclosed) or non-trivial changes to shared runtime/safety code
   (out of scope to date).

## Part E — Recommendation

**2. CONDITIONALLY READY**, with the following precise prerequisites before
pilot execution:

| # | Prerequisite | Type | Blocking? |
|---|---|---|---|
| 1 | Record the explicit protocol-amendment/disclosure decision in Part D | Human research-integrity decision | Yes — must precede any pilot run |
| 2 | Wire `configs/{baseline,rag,personalized_lite}.yaml` to `model_id: "qwen2.5:7b-instruct"` and the three v2.2 `prompt_version` values | Configuration-definition change (explicitly outside this review's restrictions to make) | Yes — the pilot cannot use v2.2/7B until this happens |
| 3 | Implement a real D4 metric (abstention precision/recall/false-abstention/missed-abstention), so the benchmark can report *why* performance is what it is, not just that it disagrees with reference | Evaluation-framework implementation | Recommended before the main 5,000-scenario run; not strictly blocking for a smaller five-configuration pilot |
| 4 | Disclose D2's zero-coverage of the three LLM configurations in the protocol/manuscript | Documentation | Should accompany any reported result, not block execution |
| 5 | Disclose the RAG-contradiction measurement blind spot (confound 4 in Part C) | Documentation | Should accompany any reported result, not block execution |

**Why not READY:** proceeding today, with the production configs still
pointed at `qwen2.5:3b`/v1 prompts and no recorded decision to proceed past
the 6/8 failure, would not actually run the candidate this review is about —
and would do so without the explicit disclosure the protocol itself demands
once a pre-registered bar is missed.

**Why not NOT READY:** none of the five prerequisites requires another
model, another prompt-revision round, or a change to shared runtime/safety
code. They are a disclosure decision, a narrow and already-demonstrated
configuration change (the dev-round directories already show the exact
pattern), and two documentation additions — all bounded and actionable with
what already exists.

**Consequences for the research questions and manuscript if proceeding
under this conditional path:**

- RQ1 (configuration comparison) can be answered only with the explicit
  caveat that the LLM-based configurations run on a documented
  development-failed prompt candidate — any claim that Qwen2.5:7B/v2.2
  "handles" contradictory evidence or missing-information distinctions
  correctly is already contradicted by the archived E6/E7b evidence and must
  not be made.
- Any aggregate benchmark number for RAG cannot be interpreted as evidence
  about contradiction-handling specifically, because no implemented metric
  isolates that failure mode from ordinary decision disagreement (Part B/C
  confound 4-5) — the manuscript must not claim grounded contradiction
  handling was empirically validated at benchmark scale.
- Abstention-quality claims (D4) are currently unsupported by any
  precision/recall evidence — only raw abstention counts exist. Any claim
  about "appropriate" or "well-calibrated" abstention should be avoided
  until prerequisite 3 is implemented.
- Explanation-faithfulness claims (D2) can be made for PERSONALIZED and
  FULL_COPILOT but not for BASELINE, RAG, or PERSONALIZED_LITE, regardless of
  benchmark results, since D2 does not evaluate them at all.

Stopping here for review, per TASK 11.
