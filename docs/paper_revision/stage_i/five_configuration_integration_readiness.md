# Stage I, Task 7 — Five-Configuration Integration Pilot and Experimental Readiness

Read-only audit plus a read of the existing (already extensive) deterministic
test suite. No new LLM inference, no prompt changes, no oracle/dataset
changes, no commit/push. One pre-existing finding is corrected below only
as a documentation note, not a code change.

## 1. Five-configuration capability matrix (Deliverable 1)

| Capability | BASELINE | RAG | PERSONALIZED_LITE | PERSONALIZED | FULL_COPILOT |
|---|---|---|---|---|---|
| Uses a model (`uses_model`) | **Yes** | Yes | Yes | **No** (deterministic) | **No** (deterministic) |
| Model identifier | `qwen2.5:3b` (configs/baseline.yaml) | `qwen2.5:3b` | `qwen2.5:3b` | n/a -- carries the placeholder `mock-llm` from `configs/base.yaml`, unused since `uses_model=False` | same as PERSONALIZED |
| Prompt version | `baseline-v1` | `rag-v1` | `personalized-lite-v1` | n/a (carried, unused) | n/a (carried, unused) |
| Profile access (`takes_profile`) | **No** -- no parameter exists in `baseline.run()`'s signature at all | No | **Yes** -- full established profile JSON dumped into the prompt | Yes | Yes |
| Retrieval access | No | **Yes**, as prompt context | No | Yes, but availability-gate only | Yes, but availability-gate only |
| Evidence grounding (`src.retrieval.grounding`) | n/a | Attached as a passive diagnostic only -- never fed back into the prompt or model call | n/a | Drives `evidence_references` on the deterministic decision artifact | Drives `evidence_references`; additionally the sole configuration where a premise contradiction (Task 3C) can trigger abstention |
| Deterministic tools (`src.decision_engine.tools`) | No | No | No | **Yes** | Yes |
| Candidate catalogue / scoring | No | No | No | **Yes** (`src.decision_engine.scoring.score_candidates`) | Yes |
| Hard constraints | No | No | No | **No** -- `USES_CONSTRAINTS[PERSONALIZED] = False` (`src/pipeline/copilot.py:63`) | **Yes** (`apply_hard_constraints`) |
| Ranking | n/a (model free text) | n/a | n/a | Lexicographic, same mechanism as FULL_COPILOT, over candidates never eliminated by a hard constraint | Lexicographic, over hard-constraint-eliminated candidates |
| Abstention mechanism | Model self-reported (honored only if it names one of the 7 frozen reasons exactly; otherwise `OTHER`) | `EVIDENCE_UNAVAILABLE` if retrieval did not succeed; otherwise model self-reported | Structural (missing required collection) or model self-reported | Structural, or `NO_VALID_CANDIDATE`, or a premise contradiction (Task 3C); **never fallback-only**, since no hard constraints exist to produce a fallback | All of PERSONALIZED's abstention paths, plus fallback-only abstention (a hard constraint eliminates every substantive candidate) |
| Structured explanation (`src.explanation.generate.explain`) | No (free text from the model) | No | No | No -- `_summary()` is one fixed sentence, not claim-structured (`src/agents/_engine.py:21-28`) | **Yes, the only configuration** -- `explain(record) if configuration == FULL_COPILOT else None` (`_engine.py:45`) |
| Explanation verification (`src.evaluation.faithfulness`) | n/a | n/a | n/a | n/a (no structured claims to check) | **Yes** -- `ExecutionResult.faithfulness_scorable` is true iff `explanation is not None`, which is true only for FULL_COPILOT |
| Audit logging (`CopilotAuditRecord`) | None -- `audit_record=None` in the envelope | None | None | **Yes** | Yes |

**LLM-based vs. deterministic, stated explicitly (per the task's own
caution):** BASELINE, RAG, and PERSONALIZED_LITE are genuinely LLM-based --
their decision text comes from a model call with no deterministic scoring
underneath it at all (BASELINE's and RAG's `confidence.available` is always
`False` for exactly this reason). **PERSONALIZED and FULL_COPILOT are not
LLM-based decision systems** -- `uses_model=False` in the registry
(`src/agents/registry.py:51,57`), and `execute()` raises `ConfigurationError`
if a caller even attempts to pass an `llm_client` to either
(`registry.py:186-187`). Their entire decision is produced by
`src.decision_engine` + `src.pipeline.copilot.run_pipeline`, which is why
`docs/paper_revision/stage_i/reference_policy_validation_and_circularity_audit.md`
compares them against the oracle as a second deterministic rule system, not
as a model.

## 2. Configuration isolation (Deliverable 2 / Step 2)

Verified by direct code inspection, cross-checked against the existing test
suite (not re-derived from scratch where a test already proves the point):

| Check | Evidence |
|---|---|
| BASELINE receives question-only | `baseline.run()`'s signature has no `profile` parameter at all (`src/agents/baseline.py:138-143`); `registry.execute()` raises `ConfigurationError` if a profile is passed for a `takes_profile=False` configuration (`registry.py:184-185`), tested by `test_no_profile_configurations_refuse_a_profile` |
| RAG receives retrieval context, not profile | `rag.execute()`'s signature likewise has no `profile` parameter (`src/agents/rag.py:33-39`); same registry guard applies |
| PERSONALIZED_LITE receives profile, not retrieval | `personalized_lite.execute()`'s signature has no `retriever` parameter (`src/agents/personalized_lite.py:27-33`); registry raises if a retriever is passed to a `use_rag=False` configuration (`registry.py:188-189`), tested by `test_configurations_without_retrieval_refuse_a_retriever` |
| PERSONALIZED uses the deterministic pipeline, no hard constraints | `USES_CONSTRAINTS[PERSONALIZED] = False` (`pipeline/copilot.py:63`); `test_personalized_and_full_copilot_differ_only_through_constraints` directly asserts the two configurations diverge *only* through this one toggle, holding every other input fixed |
| FULL_COPILOT uses the full pipeline including constraints and explanation | `USES_CONSTRAINTS[FULL_COPILOT] = True`; `explain()` called only for this configuration (`_engine.py:45`) |

**Unintended capability leakage: none found.** The registry's own
`execute()` guards (profile/model-client/retriever presence checks) are
enforced in code, not merely documented, and are exercised by
`test_no_profile_configurations_refuse_a_profile`,
`test_profile_configurations_require_a_profile`,
`test_engine_configurations_refuse_a_model_client`, and
`test_configurations_without_retrieval_refuse_a_retriever`
(`tests/test_configurations.py:202-225`). Independently, `src/decision_engine`
and `src/pipeline` import neither `src.decision` (the oracle) nor
`src.evaluation` (confirmed by `test_no_copilot_code_imports_the_reference_policy`,
`test_loading_the_configurations_never_loads_the_reference_policy`, and
`src/pipeline/copilot.py`'s own module docstring, "Imports neither the
reference policy ... nor evaluation code").

## 3. Integration test results (Deliverable 2 continued / Step 3)

**This audit did not write a new integration test suite.** Reading
`tests/test_configurations.py` (445 lines), `tests/test_pipeline_integration.py`
(330 lines), `tests/test_grounding_integration.py` (90 lines),
`tests/test_profile_input.py`, `tests/test_experiment_runner.py` (384 lines)
and `tests/test_config.py` found that Step 3's 12 required checks are
**already implemented**, mostly from prior stages (Tasks 1-4 and earlier
project stages), not newly written here:

| # | Required check | Where it is already tested |
|---|---|---|
| 1 | All five configurations can be invoked | `test_each_configuration_runs_and_returns_the_envelope` (parametrized over all 5); `test_all_four_configurations_receive_the_same_scenario` in `tests/test_experiment_runner.py` -- see note below on this test's name |
| 2 | Input/output contracts are consistent | Enforced structurally by `ExecutionResult`'s own `model_validator` (`src/agents/result.py:65-78`): output's configuration must match, `error_detail` set iff status is ERROR, `abstention` must agree with status, explanation requires an audit record |
| 3 | Configuration identity preserved in outputs | Same validator (`output.configuration != self.configuration` raises); `test_agent_refuses_another_configurations_metadata` |
| 4 | Missing information handled correctly | `test_engine_abstains_when_a_needed_collection_was_never_supplied`, `test_lite_leaves_an_unsupplied_collection_out_of_the_prompt`, `tests/test_pipeline_integration.py::test_missing_field_abstains_without_retrieval_or_scoring` |
| 5 | Confirmed zero distinguished from missing | `tests/test_profile_input.py::test_confirmed_empty_loans_are_used_as_none`, `test_valid_zero_is_a_value_not_missing`, `test_unestablished_loans_are_never_reported_as_zero` -- this is `read_profile`'s own logic, shared by PERSONALIZED_LITE, PERSONALIZED and FULL_COPILOT (all three call it) |
| 6 | Model errors represented consistently | `test_model_backend_failure_is_an_error`, `test_unreadable_model_output_is_an_error_and_is_preserved` |
| 7 | Retrieval failures distinguished from empty results | `tests/test_pipeline_integration.py::test_reported_evidence_failure_abstains_and_keeps_the_bundle` (parametrized over `RetrievalStatus` values); `test_retriever_exception_is_an_error_not_missing_evidence` |
| 8 | Contradictory required evidence produces the intended behavior | `tests/test_premise_grounding.py::test_contradictory_evidence_on_the_required_premise_is_flagged`, `test_pipeline_abstains_when_retirement_evidence_contradicts_the_assumed_return` (Task 3C) |
| 9 | Hard constraints remain authoritative | `test_personalized_and_full_copilot_differ_only_through_constraints`, `test_passage_text_and_score_do_not_change_an_engine_decision`, `test_grounding_integration.py::test_hard_constraints_are_unaffected_by_evidence_relevance` |
| 10 | Audit records preserve configuration and version metadata | `CopilotAuditRecord.decision` carries `configuration` and `execution_metadata` (via `**identity` in `pipeline/copilot.py`'s `record()`); `catalogue_version` and `code_fingerprint` are top-level required fields (`src/audit/log.py:71-72`) |
| 11 | Explanation verification invoked only where supported | `test_only_full_copilot_is_faithfulness_scorable` |
| 12 | No configuration silently falls back | `test_unsupported_configuration_is_an_explicit_error`, `test_missing_file_is_rejected_without_falling_back`, `test_incomplete_or_inconsistent_definition_is_rejected` |

**One naming/documentation nit found, not a functional gap:** the test
`test_all_four_configurations_receive_the_same_scenario`
(`tests/test_experiment_runner.py:198`) and its preceding comment
(`# 3. all four configurations use the same scenario`) both say "four," but
the loop variable `ALL_CONFIGS = list(ConfigurationName)` (line 41)
genuinely has 5 members, confirmed directly: `[BASELINE, RAG,
PERSONALIZED_LITE, PERSONALIZED, FULL_COPILOT]`. The test correctly
exercises all five configurations today -- the name is a leftover from
before PERSONALIZED_LITE existed as a fifth configuration. No behavior is
affected; flagged here rather than silently corrected, per this task's
read-only/no-unrelated-changes restriction.

**Test execution confirms all of the above currently pass:** `python -m
pytest -q` → **1049 passed, 1 skipped**, no regressions, run at the start of
this audit before any investigation (reproduced exactly in Deliverable 2
below).

## 4. Evaluation-framework compatibility report (Deliverable 4 / Step 4)

Traced how D1-D5, abstention precision/recall/F1, constraint violations,
retrieval metrics, personalization metrics, explanation faithfulness, and
the statistical utilities actually consume configuration output, rather than
assuming compatibility from the modules' names.

### D1 (decision/reference agreement) — two separate, correctly-scoped code paths

- `src/evaluation/metrics.py::score_scenario` is the path for **free-text,
  LLM-based configurations** (BASELINE today; architecturally also usable
  for RAG and PERSONALIZED_LITE, whose `ExperimentOutput.decision` is the
  same free-text shape). It classifies text via
  `src.evaluation.decision_classifier.classify(scenario_type, decision_text)`
  -- a pure function of those two arguments with **no configuration-specific
  logic inside it**, confirmed by reading the function body
  (`decision_classifier.py:82-97`).
- `src/evaluation/copilot_outcomes.py` is the parallel path for the **two
  deterministic engine configurations** (PERSONALIZED, FULL_COPILOT): it
  reads `CopilotDecisionArtifact.selected_candidate_id` directly -- no text
  classification needed, since the engine already names a catalogue
  candidate.
- **Finding, not previously documented:** `ScenarioOutcome`
  (`metrics.py:30-43`) has fields literally named `baseline_abstained` and
  `baseline_decision_text`, and the module's own docstring says "Phase 3-6
  scoring for the baseline pilot." The *code* would run correctly against a
  RAG or PERSONALIZED_LITE run directory (nothing in `score_scenario` reads
  anything BASELINE-specific), but the **field names and docstring are
  BASELINE-specific wording left over from when only BASELINE had executed
  data**. This must be renamed or re-documented before it is used for RAG or
  PERSONALIZED_LITE results, or a reader will reasonably assume the values
  only apply to BASELINE. Not a functional blocker; a clarity debt.
  `decision_classifier.py`'s own docstring already anticipated RAG
  ("Configurations 1-2"), but **not PERSONALIZED_LITE** -- there is no
  documented decision yet on whether PERSONALIZED_LITE's free text goes
  through this same classifier or needs its own. This is a genuine open
  design question this audit surfaces, not a bug.
- `pilot_loader.py`'s `PILOT_RUNS_ROOT` defaults to
  `results/experiments/baseline_pilot/` by name, but every function that
  uses it (`discover_run_dirs`, `official_run_dir`, `load_pilot_records`)
  accepts `runs_root`/`run_dir` as a parameter -- so the *loading* code is
  configuration-agnostic, only its *default path* is BASELINE-named. Running
  it against a different configuration's pilot output requires the caller
  to pass an explicit path; this has never been exercised, since no other
  configuration has produced pilot output yet.

### D2 (explanation faithfulness)

Already scoped correctly: `ExecutionResult.faithfulness_scorable` is `True`
only when `explanation is not None`, which is only ever true for
FULL_COPILOT (confirmed in §1). `src.evaluation.faithfulness` operates on
the `Explanation`/claims structure directly, with no configuration-name
branching inside it (confirmed in Task 4's audit, re-used here rather than
re-read line by line).

### D3 (personalization)

**Correctly, narrowly scoped by construction, not merely by convention:**
`src/evaluation/personalization.py` operates directly on
`src.decision_engine.scoring`/`ranking` output (per its own docstring,
"Operates on the copilot's own, independent decision engine ... not the
frozen oracle"). Since only PERSONALIZED and FULL_COPILOT ever call
`src.decision_engine`, D3 is **architecturally inapplicable** to
BASELINE/RAG/PERSONALIZED_LITE -- exactly the restriction Task 2 stated
("BASELINE does not have profile-based personalization, so D3 is not
applicable"). This is not a reporting convention risk (there is no
"BASELINE's D3" value that could be silently zeroed) because the function
simply has no code path that would accept BASELINE's output shape at all.

### D4 (abstention precision/recall/F1)

Implemented in `src/evaluation/statistics.py` (Task 2), which is
configuration-agnostic by construction: every function "takes already-
computed outcomes ... or plain booleans/floats" (module docstring) -- it
never branches on `ConfigurationName`. Confirmed by grep: zero references to
`ConfigurationName` anywhere in `src/evaluation/*.py`. `
src/evaluation/abstention_analysis.py` is a separate, narrower module
explicitly scoped to BASELINE's specific abstention investigation (its own
docstring: "4.2 investigates why all 28 abstentions ... BASELINE produced a
decision") -- this is a one-off exploratory analysis of the executed
35-scenario pilot, not a general D4 metric, and should not be confused with
the general-purpose precision/recall/F1 utilities in `statistics.py`.

### D5 (governance/constraint compliance)

Constraint-violation checking in `metrics.py::ScenarioOutcome` is reported
with `constraint_violation: bool | None` (`None` when not applicable --
abstained, unmapped, or ambiguous), following the project's established
"never silently zero an inapplicable metric" convention. For the engine
configurations, `apply_hard_constraints` (`src/decision_engine/
hard_constraints.py`) returns `ConstraintRecord`s directly on the audit
record, independent of `metrics.py`'s classifier-based path.

### Statistical comparison utilities (Task 2)

Confirmed configuration-agnostic by the module's own docstring and by grep
(no `ConfigurationName` reference). All paired-comparison functions remain
validated **only against synthetic fixtures** (`tests/test_statistics.py`)
-- as `statistics.py`'s own docstring already states, "Nothing here has been
run against a real cross-configuration comparison: only BASELINE has
executed benchmark scenarios." This audit did not change that status; it is
unchanged since Task 2.

### Information-sufficiency stratification (TASK 5B) — DOCUMENTED_ONLY, confirmed

Searched `src/` directly for `materiality`, `information_sufficient`, and
`stratif*`: **zero matches**. The ≥10% materiality threshold and the
information-sufficient/insufficient stratification Task 5B recommended
exist only in
`docs/paper_revision/stage_i/information_asymmetry_resolution.md` and other
design documents -- **no corresponding code exists anywhere in `src/` or
`src/evaluation/`**. This is confirmed here, not merely re-asserted: before
the main benchmark, whoever analyzes the results will need to implement this
stratification as a reporting-layer filter over already-computed per-
scenario outcomes (it requires no new experiment data, only the existing
`required_information`/`relevant_user_attributes` fields already on every
scenario).

### Paired-comparison scenario-identifier matching

`copilot_outcomes.py` and `metrics.py` both key their outcomes by
`scenario_id`, matching the frozen benchmark's own identifiers
(`data/synthetic/scenarios.json`). `pilot_loader.load_pilot_records`
explicitly preserves a scenario present in one directory but absent from
another as `None` in that field (module docstring: "A scenario present in
one directory but not another is preserved as None ... not silently
dropped") -- this directly satisfies Step 4's "never silently discard
failed or missing outputs" requirement, confirmed by reading the function,
not merely trusting its docstring.

## 5. Reference-policy integration results (Deliverable 5 / Step 5)

| Check | Result |
|---|---|
| Oracle outputs read correctly | `data/synthetic/ground_truth.json` is read by `score_scenario`/`copilot_outcomes.py` keyed by `scenario_id`; no oracle file is ever written to by evaluation code (confirmed: `pilot_loader.py`'s own docstring, "Part 2 (evaluation) only reads what Part 1 (execution) already produced") |
| Scenario identifiers match | Both the free-text path (`metrics.py`) and the engine path (`copilot_outcomes.py`) index by the same `scenario_id` namespace as the frozen benchmark; `ALL_PILOT_SCENARIO_IDS` (35 scenarios) is cross-checked against `experiments/baseline_pilot.py`'s own flat list by `tests/test_pilot_validation.py` "so the two can never silently diverge" (module comment) |
| Missing outputs handled explicitly | Confirmed above (`load_pilot_records` preserves `None`, never drops) |
| Shared oracle-engine assumptions documented | Fully covered by Task 6's `reference_policy_validation_and_circularity_audit.md` (9 of 11 compared constants identical) -- not re-derived here, only referenced, since nothing has changed since that audit |
| Reference agreement not presented as independent correctness | `metrics.py`'s own module docstring states this explicitly: "Agreement with the reference policy is reported as 'reference agreement' / 'benchmark consistency,' never as 'correctness'"; `copilot_outcomes.py`'s docstring: "Agreement here is agreement with the frozen reference policy, not correctness." Both disclaimers predate this audit and are confirmed still present and unmodified. |

## 6. Experimental confound register (Deliverable 6)

| # | Confound | Source | Severity |
|---|---|---|---|
| 1 | Oracle-engine constant sharing (9/11 compared constants identical) means PERSONALIZED/FULL_COPILOT agreement with the reference policy partly reflects implementation consistency, not independent financial correctness | Task 6 | High -- affects interpretation of every D1 result for the two engine configurations |
| 2 | Only BASELINE has executed benchmark data; RAG, PERSONALIZED_LITE, PERSONALIZED, FULL_COPILOT have none | Comprehensive audit (prior), reconfirmed here by reading `pilot_loader.py`'s single `official_run_dir` | Critical -- RQ1's cross-configuration comparison is currently unanswerable |
| 3 | BASELINE and RAG structurally lack access to most scoring-relevant profile fields disclosed in the question text (confirmed per-scenario-type percentages in Task 5B) | Task 5B | High -- a raw agreement-rate comparison between BASELINE/RAG and the profile-aware configurations conflates reasoning ability with information access |
| 4 | D1's free-text classification path (`metrics.py`) is undocumented for PERSONALIZED_LITE specifically -- only BASELINE and RAG are named in `decision_classifier.py`'s own rationale | This audit, §4 | Medium -- a design decision is needed before PERSONALIZED_LITE's free text can be D1-scored with documented justification |
| 5 | The information-sufficiency stratification recommended in Task 5B (≥10% materiality threshold) has no implementation | This audit, §4 | Medium -- without it, a configuration's D1 score cannot be cleanly separated into "failed due to information gap" vs. "failed due to reasoning," reproducing confound #3 at analysis time |
| 6 | `pilot_loader.py`'s default path and `ScenarioOutcome`'s field names (`baseline_*`) are BASELINE-specific wording on code that is otherwise configuration-agnostic | This audit, §4 | Low -- a clarity/naming risk if left unaddressed when a second configuration's data is first loaded, not a correctness risk |
| 7 | Multi-parameter oracle sensitivity interactions (as opposed to one-at-a-time) remain untested | Task 6 | Medium -- does not block RQ1, since it concerns the reference policy's own parameter space, not configuration comparison |
| 8 | No external financial-expert review of the reference policy has occurred | Task 6 | High for any claim of absolute financial correctness; does not block the five-way relative comparison for RQ1 |

## 7. Readiness matrix (Deliverable 7 / Step 6)

| Outstanding decision | Status |
|---|---|
| Prompt Revision 2 (v2.2) approval | **Conditional** -- drafted and statically reviewed (`docs/paper_revision/stage_i/prompt_revision_2_review.md`), hashes recorded, not yet approved for wiring; still unwired in `src/agents/_prompts.py` (confirmed: `PROMPT_FILES` only maps `baseline-v1`/`rag-v1`/`personalized-lite-v1`/revision-1c names) |
| Stronger-model selection | **Conditional** -- `qwen2.5:7b-instruct` tested (30/40, 2 remaining failure modes); `phi4-mini` placed on HOLD pending the prompt fix just drafted, per the prior Go/No-Go audit |
| Model digest and runtime settings | **Complete** for `qwen2.5:3b` and `qwen2.5:7b-instruct` (both recorded with digests in their respective archives); **blocked** for any further model until the above two decisions are made |
| Reference-policy conditions | **Conditional** -- CONDITIONALLY READY per Task 6: internally consistent and self-disclosed, but the circularity caveat is not yet attached to any evaluation-reporting code path, and 5 constants remain unsourced |
| Corpus trust and licensing limitations | **Conditional** -- `UNCONFIRMED_PUBLISHER` trust-tagging exists and is enforced (Task 3), but the retirement document replacement and licence verification proposed in Task 3's corpus-improvement proposal have not been executed |
| Statistical analysis plan | **Conditional** -- the framework (Task 2) is implemented and unit-tested, and has reproduced the real BASELINE-pilot numbers exactly, but every paired-comparison function remains validated only on synthetic fixtures, since no second configuration has real data to pair against yet |
| Scenario and dataset versions | **Complete** -- 1,000 users / 5,000 scenarios, frozen, hash-verified, unchanged across every task in this stage (168/168, 65/65 both manifests clean throughout) |
| Information-sufficiency stratification (Task 5B) | **Blocked** -- recommended, not implemented; needed before cross-configuration D1 results can be reported without the information-access confound |
| Configuration contracts and integration | **Complete** -- this task's own audit found every one of Step 3's 12 required checks already implemented and passing (1049 passed, 1 skipped), with only a cosmetic test-name/docstring nit, no functional gap |
| D1-D5 evaluation framework | **Conditional** -- all five dimensions have a genuine implementation reachable from configuration output, but D1's BASELINE-specific naming (§4) and the untested stratification (above) need resolving before results are reported across configurations without ambiguity |

## 8. Main-benchmark recommendation (Deliverable 8)

**Do not run the 5,000-scenario benchmark yet.** The configuration
*infrastructure* is genuinely ready -- every integration check this task was
asked to verify already passes, with no functional gap found anywhere in
the five-way contract, isolation, or envelope-consistency layer. What is not
yet ready is **upstream of execution, not the execution pipeline itself**:

1. Prompt Revision 2 needs an explicit approval decision (wire or hold) --
   it is drafted, reviewed, and hashed, waiting only on your decision.
2. The stronger-model question needs a final decision (accept
   `qwen2.5:7b-instruct` as-is, test `phi4-mini`, or hold for a further
   prompt iteration) before any model-based configuration (BASELINE, RAG,
   PERSONALIZED_LITE) runs at scale.
3. The D1 naming/documentation gap (§4) and the information-sufficiency
   stratification (§4, §6) should be resolved first -- both are cheap,
   code-only, non-benchmark changes, and resolving them *before* the main
   run avoids re-deriving or re-labeling 5,000 scenarios' worth of results
   afterward.
4. A small integration pilot across all five configurations on a shared
   handful of real scenarios (Phase 6 of the earlier roadmap) has not yet
   been executed with real model calls -- only with deterministic fixtures,
   per this task's own restriction. This remains the correct next concrete
   step once decisions 1-2 are made, and is a separate, smaller, and lower-
   risk action than the full 5,000-scenario run.

---

**Confirmation:** no source file, prompt, configuration, oracle, frozen
dataset, or manifest-covered file was modified. No model inference was
performed. No benchmark was executed. `python -m pytest -q` was run
read-only to confirm the existing suite's state (**1049 passed, 1 skipped**,
both before and after this audit -- nothing in `src/` or `tests/` changed).
Both frozen integrity manifests were re-verified clean (168/168;
65/65). No commit or push occurred. All pre-existing uncommitted
working-tree modifications from earlier, unrelated work were left exactly
as found.
