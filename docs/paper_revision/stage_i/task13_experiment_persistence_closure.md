# Task 13 — Experiment-Output Persistence Closure (D1/D2)

Stage I. Read-only except for the files listed in §7. No model inference, no
benchmark execution, no prompt/oracle/dataset/configuration change, no
commit.

## 1. Original persistence gap

Task 12 (`docs/paper_revision/stage_i/task12_d1_d2_d4_evaluation_closure.md`)
built two new D1/D2 evaluators —
`src.evaluation.evidence_grounding_consistency` (RAG evidence-contradiction
vs. abstention) and `src.evaluation.free_text_faithfulness` (decision/
explanation consistency and citation support for BASELINE/RAG/
PERSONALIZED_LITE) — and reported that neither could run on real data,
because the fields they need were never written to a persisted record.

Re-tracing the actual flow for this task found the gap was narrower than
Task 12's report stated, because there are **two different persistence
paths** in this repository, not one:

1. `run_scenario` / `persist_result` (`experiments/run_experiment.py`) —
   writes only `ExperimentOutput`. Used exclusively by
   `experiments/baseline_pilot.py`, which produced the frozen, historical
   35-scenario BASELINE pilot. This path genuinely has no slot for
   `retrieval`, `grounding`, or `model_call` and is explicitly documented in
   the module as legacy ("kept unchanged because experiments/
   baseline_pilot.py imports them... do not use it for new runs").
2. `run_record` / `build_record` / `persist_record` (same file) — the
   `"run-record-1"` schema. Already used by `experiments/prompt_dev_round.py`
   (the Qwen2.5:7B / Mistral 40-call dev rounds) and `experiments/
   smoke_test.py`, and tested in `tests/test_runtime_and_records.py`. This
   path **already persists** `retrieval` (the full `EvidenceBundle`,
   including every retrieved passage's text, score and id) and `model_call`
   (prompt, prompt hash, token counts, runtime settings) — confirmed by
   reading a real record from `prompt_dev_round1_v2_2_qwen7b/ALL_CALLS.jsonl`
   (§2). The one field genuinely missing from it was `grounding`
   (`BundleGroundingAssessment`): `src.agents.rag.execute` has always
   computed it into `ExecutionResult.grounding`, but `build_record` never
   copied it into the persisted dict.

So the real, closeable gap was one missing key in one function, not a
missing field across the whole persistence layer. The frozen, legacy
BASELINE-pilot path (path 1) is out of scope for a fix — it is historical
and explicitly not meant for new runs — and is not touched here.

## 2. Data-flow trace

```
src.agents.rag.execute()
  bundle = retriever.retrieve(...)                      -> EvidenceBundle
  grounding = assess_bundle(bundle, scenario_type)       -> BundleGroundingAssessment
  call_model(..., provenance={"evidence_ids_in_prompt": [...]})
    -> build_output(..., provenance=provenance)
         -> ExperimentOutput.artifacts[0] = Artifact(
                artifact_type="llm_inference",
                provenance={"evidence_ids_in_prompt": [...], "scenario_id": ..., "user_id": ...},
            )
  ExecutionResult(retrieval=bundle, grounding=grounding, output=..., model_call=...)

experiments.run_experiment.build_record(result, experiment_input, run_id)
  data = result.model_dump(mode="json")
  record = {
      ...,
      "retrieval": data["retrieval"],          # already persisted
      "grounding": data["grounding"],          # <-- added by Task 13
      "model_call": result.model_call,         # already persisted
      "experiment_output": data["output"],     # already persisted (carries artifacts[].provenance)
      ...
  }

persist_record(record, results_dir)  ->  <results_dir>/<configuration>/<experiment_id>.json
```

Confirmed empirically against a real `prompt_dev_round1_v2_2_qwen7b` RAG
record (before this task's fix): its keys already included `retrieval`
(with full `evidence[]`, each item carrying `evidence_id`, `retrieved_text`,
`retrieval_score`, etc.) and `model_call`; `evidence_ids_in_prompt` was
already present at `experiment_output.artifacts[0].provenance.
evidence_ids_in_prompt`; `grounding` was absent from the dict entirely
(`has grounding key: False`).

## 3. Field-mapping table

| Required information | Original source | Persisted destination | Status before Task 13 | D1/D2 consumer |
|---|---|---|---|---|
| Retrieval status/passages | `ExecutionResult.retrieval` (`EvidenceBundle`) | `record["retrieval"]` | Already persisted | D1 (indirectly, via grounding), D2 citation |
| Grounding assessment | `ExecutionResult.grounding` (`BundleGroundingAssessment`) | `record["grounding"]` | **Missing — added this task** | D1 (`evidence_grounding_consistency.classify`) |
| Evidence references shown to the model | `Artifact.provenance["evidence_ids_in_prompt"]` (set in `src.agents.rag.execute`) | `record["experiment_output"]["artifacts"][].provenance["evidence_ids_in_prompt"]` | Already persisted | D2 (`free_text_faithfulness.citation_support`) |
| Model-call metadata | `ExecutionResult.model_call` (dict) | `record["model_call"]` | Already persisted | D2 (context, not scored directly) |
| Citation-support information | Derived from `record["experiment_output"]["explanation"]` + the evidence-ids field above | computed on read, not persisted separately | N/A — no redundant field created | D2 |

No redundant field was created: `evidence_ids_in_prompt` already existed in
exactly one place, and this task added a reader for it rather than copying
it somewhere else.

## 4. Schema change and versioning

One line added to `build_record`:

```python
"grounding": data["grounding"],
```

`record_schema` stays `"run-record-1"` — no version bump. Rationale: every
consumer of this key (`grounding_from_record`, below) already has to treat
"key absent" (any record from before this change) and "key present but
null" (any configuration, old or new, that never computes a grounding
assessment — BASELINE, PERSONALIZED_LITE, and PERSONALIZED/FULL_COPILOT at
the top level, confirmed in §6) identically: both mean "no grounding data,"
and neither may be scored. A schema version bump would not let any
consumer draw a distinction it doesn't already need to draw, so none was
added (ponytail: no unrequested flexibility).

## 5. Backward-compatibility strategy

- **New records** (persisted after this change): `record["grounding"]` is
  either a serialized `BundleGroundingAssessment` or `null`.
- **Legacy records** (persisted before this change, or by the frozen
  `run_scenario`/`persist_result` path): no `"grounding"` key at all.
- Both readers — `grounding_from_record` and
  `evidence_ids_in_prompt_from_record` — use `dict.get(...)`, never
  `dict[...]`, so a legacy record loads without a `KeyError` and is read as
  "unavailable," never as a fabricated pass or fail.
- **Absent vs. genuinely empty**, preserved, not collapsed:
  - `grounding_from_record` returns `None` for "never computed" (key
    missing, or key present but `null`) and a real `BundleGroundingAssessment`
    object — including one with `has_contradiction=False` and `items=[]` —
    for "computed, and genuinely found nothing of concern." These are
    different facts and are kept different.
  - `evidence_ids_in_prompt_from_record` returns `None` when no RAG
    in-prompt-evidence provenance exists at all (wrong configuration, an
    error record with no `experiment_output`, or a record that predates
    this provenance), and `[]` when the provenance key is present with an
    empty list (the prompt genuinely carried no evidence, e.g. every passage
    was dropped for exceeding the context budget). Verified by
    `test_missing_evidence_ids_in_prompt_provenance_differs_from_explicitly_empty`.
- **Malformed data**: `grounding_from_record` calls
  `BundleGroundingAssessment.model_validate(raw)`, which raises
  `pydantic.ValidationError` on a shape that cannot possibly be a grounding
  assessment, rather than coercing it into a false "no contradiction"
  result. Verified by
  `test_malformed_grounding_payload_raises_rather_than_silently_passing`.
- **Sensitive data**: `BundleGroundingAssessment` and its `EvidenceAssessment`
  items (`src/retrieval/grounding.py`) carry only `evidence_id`,
  `document_id`, status enums, and corpus-document-derived booleans — no
  user-profile data, and nothing beyond what `record["retrieval"]` already
  persists about the same passages. No new raw prompt or profile data was
  added by this change; `model_call["prompt"]`/`raw_model_output`'s presence
  in the schema predates this task (it was put there deliberately by the
  Stage I dev-round tasks, which explicitly required full-prompt
  preservation for those small, synthetic, controlled examples) and was not
  touched here.

## 6. Evaluator integration

- `src.evaluation.evidence_grounding_consistency.grounding_from_record(record: dict) -> BundleGroundingAssessment | None`
  feeds directly into the existing `classify(outcome, grounding)` from Task
  12 — no change to `classify`'s own logic.
- `src.evaluation.free_text_faithfulness.evidence_ids_in_prompt_from_record(record: dict) -> list[str] | None`
  feeds directly into the existing `citation_support(explanation_text,
  evidence_ids_in_prompt)` from Task 12 — no change to its logic either.
- **D4 regression**: `src.evaluation.abstention_metrics` reads from
  `ScenarioOutcome`/`CopilotOutcome`, not from the raw record dict at all,
  so it is structurally unaffected by this change. Confirmed by the full
  regression run (§8) — all pre-existing D4 tests still pass unchanged.
- **Five-configuration regression**: `test_personalized_record_has_grounding_key_present_but_null`
  runs a real `src.agents.personalized.execute` call through `build_record`
  and confirms the new key doesn't break it. One pre-existing asymmetry was
  found and is reported, not fixed (out of this task's scope): for
  PERSONALIZED/FULL_COPILOT, `src.agents._engine.execute_engine` never sets
  `ExecutionResult.grounding` at the top level — the deterministic engine's
  own grounding assessment lives only inside `audit_record.grounding`
  (`src.pipeline.copilot.run_pipeline`'s `audit["grounding"]`), which the
  older, already-existing `src.evaluation.faithfulness` module reads via the
  audit record directly. `result.py`'s docstring ("For PERSONALIZED/
  FULL_COPILOT, mirrors audit_record.grounding") describes an intent the
  code does not currently implement; `record["grounding"]` is `null` for
  both of these configurations today. This does not affect Task 12's or
  this task's scope (RAG/free-text D1/D2), since `evidence_grounding_
  consistency`/`free_text_faithfulness` are not used for PERSONALIZED/
  FULL_COPILOT at all — but it is flagged here so it is not mistaken for
  something this task closed.
- **Direction-level contradiction detection remains out of scope**,
  unchanged from Task 12: this task closes a persistence gap, not a
  modeling gap.

## 7. Files modified / added

| File | Change |
|---|---|
| `experiments/run_experiment.py` | Added `"grounding": data["grounding"]` to `build_record`'s returned dict; updated the module and `build_record`'s docstrings |
| `src/evaluation/evidence_grounding_consistency.py` | Added `grounding_from_record`; updated docstring to describe the closed gap |
| `src/evaluation/free_text_faithfulness.py` | Added `evidence_ids_in_prompt_from_record`; updated docstring |
| `docs/evaluation_protocol.md` | New dated amendment (2026-12-15); small updates to the two Task 12 subsections to reflect the closed persistence path |
| `tests/test_experiment_persistence_closure.py` | New — 11 tests (§8) |

No change to `src/evaluation/metrics.py`, `src/evaluation/abstention_metrics.py`,
`src/agents/rag.py`, any prompt, the oracle, the frozen dataset, or either
integrity manifest (neither `experiments/run_experiment.py` nor any file
touched above is covered by `stage_ad_and_support.sha256` or
`historical_frozen.sha256` — confirmed before and after by direct `grep`
against both manifests).

## 8. Test results

New file `tests/test_experiment_persistence_closure.py`, 11 tests, all
against the real `run_record` → `build_record` → `json.dumps`/`json.loads`
round trip (no hand-built record dicts standing in for the schema):

1. `test_new_rag_record_persists_and_round_trips_grounding` — a real RAG
   execution's grounding survives JSON round-trip and re-parses correctly.
2. `test_new_rag_record_evidence_ids_in_prompt_round_trips` — same, for
   in-prompt evidence ids.
3. `test_grounding_and_classify_work_together_after_reload` — the actual
   Task 12 `classify()` function run on a genuinely reloaded record, not a
   fixture — the requirement this task exists to satisfy.
4. `test_legacy_record_without_grounding_key_is_not_applicable` — simulated
   pre-Task-13 record, key deleted entirely.
5. `test_baseline_record_has_grounding_key_present_but_null` — key present,
   value null, for a configuration that never computes one.
6. `test_personalized_record_has_grounding_key_present_but_null` — same,
   through the deterministic engine's real code path; documents the §6
   asymmetry.
7. `test_error_record_still_carries_grounding_computed_before_the_failure` —
   a RAG model-call failure after successful retrieval; `grounding` survives
   even though `experiment_output` is `None`.
8. `test_malformed_grounding_payload_raises_rather_than_silently_passing` —
   corrupt persisted data raises `ValidationError`, never a false pass.
9. `test_missing_evidence_ids_in_prompt_provenance_differs_from_explicitly_empty` —
   absent key → `None`; present-and-empty → `[]`.
10. `test_baseline_record_has_no_in_prompt_evidence_provenance` — BASELINE
    never has this provenance at all.
11. `test_two_runs_of_the_same_deterministic_fixture_persist_identically` —
    reproducibility, with the one genuinely time-varying field
    (`retrieved_at`) explicitly excluded from the comparison.

**Full regression suite**: `1123 passed, 1 skipped` (was `1112 passed, 1
skipped` before this task — +11, the new file; 0 regressions, 0 changes to
any pre-existing test).

**Integrity manifests**, verified before and after this task's changes:
`historical_frozen.sha256` 168/168, `stage_ad_and_support.sha256` 65/65 —
unchanged, because nothing this task touched is covered by either manifest.

These are unit/integration-test results only. They validate that the code
reads back exactly what was written, including through a real `run_record`
execution with deterministic fakes — they are not an empirical benchmark
result and are not presented as one. No RAG benchmark or pilot run has been
executed since this field started being persisted; the first one that is
will be the first real exercise of `grounding_from_record`/`classify`
together outside of a test.

## 9. Remaining limitations

1. **Still nothing computed on a real benchmark run.** This task closes the
   *capability* gap; it does not and cannot retroactively add `grounding` to
   any already-executed run, nor does it execute a new one (prohibited by
   this task's own scope). The first genuine empirical exercise of this path
   happens whenever the main benchmark (or a future RAG pilot) is actually
   run and persisted through `run_record`.
2. **The legacy `run_scenario`/`persist_result` path is untouched and still
   has no slot for `grounding`/`retrieval`/`model_call`.** If the eventual
   main-benchmark runner is built on that path instead of `run_record`, this
   task's fix would not apply to it. This task does not decide which path
   the main benchmark should use — that is a design choice for whoever
   builds the benchmark runner, flagged here so it isn't silently assumed.
3. **The PERSONALIZED/FULL_COPILOT top-level-grounding asymmetry (§6)** is
   reported, not fixed — it predates this task, does not block RAG/
   free-text D1/D2 (the only consumers of the new fields), and fixing it
   would mean changing `src/agents/_engine.py`, outside this task's stated
   scope ("do not modify the decision-scoring or ranking logic").
4. **Direction-level evidence contradiction** ("does the recommendation
   itself contradict the evidence," as opposed to "did the configuration
   fail to abstain on detected evidence contradiction") remains explicitly
   unimplemented, exactly as Task 12 left it. This task did not attempt it
   — it was never a persistence problem.
5. **Numeric/factual free-text claim-checking** remains explicitly unscored,
   exactly as Task 12 left it, for the same reason (no reliable extractor;
   approximating one risks a silent false pass).

## 10. Acceptance criteria — status

| # | Criterion | Status |
|---|---|---|
| 1 | Actual execution-to-persistence data flow documented | Done (§2) |
| 2 | New experiment records retain the required D1/D2 fields | Done (§3, §4) |
| 3 | D1/D2 can consume newly persisted records after reload | Done (§8, test 3) |
| 4 | Historical records remain loadable without fabricated information | Done (§8, tests 4, 10) |
| 5 | Missing and explicitly empty fields are distinguishable | Done (§8, test 9) |
| 6 | D4 remains functional across all five configurations | Done (§6; unaffected, confirmed by regression) |
| 7 | All tests pass, no new regressions | Done (§8: 1123 passed, 1 skipped, was 1112) |
| 8 | Both integrity manifests verified | Done (§7, §8: 168/168, 65/65, unchanged) |
| 9 | Complete report written | This document |

No model inference, benchmark execution, or prompt/oracle/configuration
change was performed. Stopping here for review, per Task 13.
