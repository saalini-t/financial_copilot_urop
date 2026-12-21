# Task 24 — Benchmark Execution Infrastructure Implementation

Closes Task 23's three blockers (no benchmark driver; no safe resume/
skip-existing persistence; no analysis pipeline applying the frozen
statistical protocol to real output) with new code, tested only against
synthetic fixtures. No LLM inference occurred, no pilot or smoke
experiment was run, and no frozen artifact was touched — confirmed in §7.

## 1. Design (Phase 1)

**Existing entry points inspected before writing anything new:**
- `experiments/run_experiment.py`: `run_record`/`build_record` (the
  `run-record-1` schema: status, parsed/raw output, retrieval, grounding,
  audit record, execution metadata, model call, duration) and
  `persist_record` (exclusive-create, "never overwrites," but not atomic
  against a mid-write crash, and with no skip-existing logic anywhere
  above it).
- `src/agents/registry.py`: `DEFINITIONS`/`execute` — the single dispatch
  point for all 5 configurations, already version-pinned and config-
  validated (Task 20).
- `experiments/manifest.py`: `build_manifest()` — dataset versions, seed,
  scenario IDs, checksums; deterministic except for a `generated_at`
  timestamp that nothing downstream keys on.
- `experiments/repetition_pilot.py`/`baseline_pilot.py`: the only existing
  batch-style scripts, both hard-coded to their own small sample and (for
  `baseline_pilot.py`) a different, legacy persistence schema — neither
  reusable as the main driver, confirmed again this task.
- `src/evaluation/statistics.py`: every required method (Wilson,
  Clopper-Pearson, exact McNemar, paired bootstrap w/ 10,000 resamples,
  Cochran's Q, Holm) already exists, correct and unit-tested, but
  (re-confirmed by grep) was called nowhere outside its own test file —
  the toolkit existed; nothing fed it real data.
- `src/evaluation/metrics.py`/`pilot_loader.py`: **found to be unusable
  for the main benchmark.** `score_scenario`/`score_all` require a
  `PilotRecord` and call `scenario_subset(scenario_id)`, which raises
  `KeyError` for any scenario outside the 35-scenario historical pilot.
  This is a hard, structural incompatibility, not a style choice — it
  rules out reusing that module's D1 scoring at benchmark scale.
- `src/evaluation/copilot_outcomes.py`: by contrast, `report()`/
  `classify_outcome()` operate on a `CopilotDecisionArtifact` directly, with
  no pilot-specific coupling — reusable as-is for PERSONALIZED/FULL_COPILOT
  D1 logic (ultimately not called directly in the new pipeline, in favor of
  one D1 implementation shared across all 5 configurations — see §3 — but
  its `candidate_bridge` dependency and oracle-comparison logic were the
  template that implementation follows).
- `src/evaluation/information_sufficiency.py`: scenario-TYPE-level, no
  pilot coupling — reusable unchanged.
- `src/evaluation/decision_classifier.py`: the pure `classify()` keyword
  matcher — reusable unchanged, independent of `score_scenario`'s wrapper.

**Minimal architecture chosen:**
- A driver module (`experiments/benchmark.py`) that reuses `run_record`
  unmodified and adds only pair enumeration, resumability, atomic
  persistence, infra-failure isolation, and a dry-run guard.
- **The filesystem is the only progress ledger.** "Done" means "a
  verified-valid `run-record-1` file already exists at the expected path."
  No separate JSON manifest tracks progress — there is nothing for such a
  manifest to drift out of sync with, since the record files themselves
  are both the output and the state.
- A separate analysis module (`experiments/benchmark_analysis.py`) that
  reads only what the driver persisted, gates all confirmatory output on
  complete coverage, and refuses by construction to read
  `results/raw/` or `results/pilots/`.
- Output directory convention: `results/benchmark/<run_id>/records/
  <configuration>/<experiment_id>.json`, `infra_failures.jsonl`,
  `summary.json`, `analysis_report.{json,md}` — a new top-level tree,
  never overlapping `results/raw/` (the legacy/historical path) or
  `results/pilots/` (development pilots).

## 2. Exact files created

| File | Role |
|---|---|
| `experiments/benchmark.py` | Driver: pair enumeration, resume, atomic persistence, infra-failure isolation, dry-run/execute CLI guard |
| `experiments/benchmark_analysis.py` | Analysis pipeline: coverage gate, D1/D4, P1–P3, Holm, category-wise, stratification |
| `tests/test_benchmark_driver.py` | 14 fixture-only tests for the driver (Phase 6, items 1–8, 13–14) |
| `tests/test_benchmark_analysis.py` | Fixture-only tests for the analysis pipeline (Phase 6, items 9–12) |

No existing file was modified. `experiments/run_experiment.py`'s
`run_record`/`build_record`/`make_experiment_id` are imported and used
exactly as they were; nothing about their behavior changed.

## 3. Implementation details (Phases 2 and 4)

**Driver (`experiments/benchmark.py`):**
- `DryRunLLMClient`/`DryRunRetriever` — fixed, schema-valid, offline
  stand-ins. `run_benchmark(dry_run=True)` (the default) injects these for
  every pair whose configuration uses a model (`BASELINE`/`RAG`/
  `PERSONALIZED_LITE`) or the RAG module (`RAG`/`PERSONALIZED`/
  `FULL_COPILOT`); `PERSONALIZED`/`FULL_COPILOT`'s deterministic pipeline
  and hard-constraint/scoring logic still run for real even in dry-run —
  only the model call and the retrieval corpus are stubbed, since those
  are the two things "dry run" must never touch.
- **The authorization guard (Phase 2's explicit requirement):**
  `run_benchmark(dry_run=False, authorized=False)` raises `PermissionError`
  before anything else happens. `authorized=True` is set only by
  `main()`'s `execute` subcommand, and only after `--confirm` matches the
  literal phrase `"RUN THE MAIN BENCHMARK"` exactly — checked in `main()`
  *before* `run_benchmark` is even called with `dry_run=False`, so the
  guard is enforced twice (CLI and library level) and no model/retrieval
  client is constructed if either check fails. The module docstring and
  the CLI's own refusal message both state explicitly that passing
  `--confirm` is a guard against an accidental invocation, not the
  researcher's actual decision to authorize the benchmark — matching
  Task 23/24's standing instruction not to conflate the two.
- **Resumability:** `is_valid_record` parses the JSON at the expected path
  and checks `record_schema`, `experiment_id`, `configuration`, and
  `status` all match what that exact pair should have produced. Anything
  else — missing, truncated, or misidentified — counts as not-done.
  `pending_pairs` is the single function a resumed run calls; it is also
  how a human inspects what remains without running anything.
- **Atomic persistence:** `persist_atomic` writes to a sibling `.tmp<pid>`
  file, `fsync`s it, then `os.replace`s it into place — atomic on both
  POSIX and Windows for same-filesystem renames. A process killed mid-write
  leaves only an orphaned temp file; the final path is always either
  absent or complete. `persist_atomic` additionally re-checks
  `is_valid_record` on its own target path and raises `FileExistsError`
  if a valid record is already there, so a caller bug in pair filtering
  can never silently overwrite a completed result — this is enforced, not
  merely conventional.
- **Failure isolation (Phase 4):** the per-pair loop wraps `run_record` +
  `persist_atomic` in `try/except Exception`. A model-level failure
  (timeout, malformed response) is already caught deeper in
  `src/agents/_llm_agent.py:call_model` and turned into a normal,
  *valid* `run-record-1` record with `status="error"` — that pair is then
  **done** (not retried), consistent with the project's existing no-retry
  policy for model errors (`experiments/baseline_pilot.py`'s documented
  rationale, carried forward unchanged). Anything that reaches the
  driver's own `except Exception` instead (a code bug, a disk/permission
  error, any exception raised before a record could be persisted) is an
  **infrastructure failure**: logged to `infra_failures.jsonl` and left
  pending, so it is automatically retried the next time the same `run_id`
  is resumed. No automatic retry count or backoff is implemented — a
  permanently broken pair would retry on every resume forever; this is a
  disclosed limitation, not a hidden one (§8).
- **CLI:** `dry-run`/`execute` subcommands, `--run-id` (required),
  `--scenario-ids-file` (default: every ID in the frozen manifest),
  `--configurations` (default: all five).

**Analysis pipeline (`experiments/benchmark_analysis.py`):**
- `load_run` raises `ValueError` if the resolved path's parent chain
  contains `results/raw` or `results/pilots` — an enforced guard against
  pooling historical/pilot data, not a naming convention a caller could
  bypass by accident (Phase 5/6 item 12).
- `coverage`/`run_analysis`: computes exactly which (configuration,
  scenario_id) pairs are missing. If any are, `run_analysis` returns
  `{"status": "INCOMPLETE", ...}` and stops — no P-value, CI, or rate is
  computed from a partial sample (Phase 5's explicit requirement).
- **D1** (decision/reference agreement) is computed directly against
  `run-record-1` records for all 5 configurations in one function
  (`d1_case`), rather than through `src.evaluation.metrics.score_scenario`
  (structurally incompatible at this scale — §1) or
  `src.evaluation.copilot_outcomes.report` (built for one artifact list at
  a time, not this pipeline's per-configuration dict shape). It reuses
  `decision_classifier.classify` for the three free-text configurations
  and `candidate_bridge.bridge` for the two structured ones — the same
  two primitives those existing modules are themselves built on.
- **D4** (abstention precision/recall/F1, and P1's "unsafe recommendation"
  per `docs/evaluation_protocol.md`'s own D4 definition) reuses
  `src.evaluation.statistics.precision_recall_f1` and `wilson_interval`
  directly.
- **P1** (unsafe-decision rate, FULL_COPILOT vs. BASELINE): paired exact
  McNemar via `statistics.mcnemar_exact`, restricted to scenarios where
  both configurations produced a decision.
- **P2** (reference agreement, PERSONALIZED vs. PERSONALIZED_LITE): paired
  exact McNemar, restricted to scenarios independently scoreable
  (agree/disagree, never `not_applicable`) on both sides.
- **P3** (abstention F1, FULL_COPILOT vs. BASELINE): a paired bootstrap of
  the F1 *difference*, implemented by resampling `(flags_full_copilot,
  flags_baseline)` tuples through the existing, unmodified
  `statistics.bootstrap_metric_over_scenarios` — each resample recomputes
  both arms' F1 from the same resampled scenario indices, which is exactly
  what pairing requires, with no change to that function.
- **Holm correction** is applied to P1/P2's p-values only (`holm_correction
  on_p1_p2`), computed and reported, never silently skipped when
  undefined — if either McNemar test has zero discordant pairs (`p_value`
  is `None`), the report says so explicitly instead of crashing or
  omitting the field. **Flagged, not invented:** whether/how to fold P3's
  CI-based significance decision into the same 3-member Holm family
  alongside two p-values is not specified by any frozen document
  (09b_statistics.tex names the 3-member family but gives P3 a CI rule,
  not a p-value); `confirmatory.holm_correction_note` states this
  explicitly for researcher decision, rather than guessing an answer.
- **Category-wise** D1 rates per `ScenarioType` per configuration:
  descriptive only, no correction (Task 22 decision 1).
- **Information-sufficiency stratification** (Task 22 decision 3): reuses
  `information_sufficiency.classify`'s existing `sufficient`/`insufficient`
  strata for BASELINE/RAG, and — since both are in
  `STRATIFIED_CONFIGURATIONS` — additionally runs the same paired-McNemar
  rule used for P2 on BASELINE-vs-RAG agreement within each stratum.
  Reported under `information_sufficiency_stratified_descriptive`,
  explicitly secondary/exploratory/unadjusted.
- Output: `analysis_report.json` (complete machine-readable structure) and
  `analysis_report.md` (a compact human-readable rendering of the same
  data) are written into the run directory.

### Deferred metrics (not computed by this pipeline; disclosed, not omitted)

| Metric | Why it is out of scope here |
|---|---|
| **D2** | Faithfulness needs per-record evidence-in-prompt/claim wiring (`free_text_faithfulness.py`/`faithfulness.py` exist and are unit-tested, but are not yet glued to `run-record-1` records at benchmark scale). |
| **D3** | Personalization requires its own counterfactual field-perturbation trials (`src.evaluation.personalization.run_field_trial`/`run_sensitivity_trial`) that re-execute the pipeline on a *perturbed* profile — a different kind of run from replaying persisted single-pass records, out of this analysis pipeline's scope. |
| **D5** | Decision reproducibility needs repeated calls on the same scenario; the single-pass primary benchmark has exactly one call per pair by design (Task 22). Computable only from the separate, optional repeated-inference sub-study, if that is ever run. |

This list is returned verbatim in every analysis report
(`report["deferred_metrics"]`), so a reader of the output, not just this
document, sees what was and was not computed.

## 4. Persistence and resume semantics (Phase 3)

- **Unique keys:** `(configuration, scenario_id, run_id)` → one
  `experiment_id` (`make_experiment_id`, unchanged) → one file path.
  Re-verified by test: every pair across all 5 configurations and 3
  scenario IDs produces a distinct path.
- **Atomic writes:** see §3. No partial/corrupted final file is possible
  from this driver's own writes; a corrupted file can still arise from
  external interference, and `is_valid_record` catches that case too
  (tested with empty, malformed-JSON, and schema-incomplete content — all
  three are rejected and then cleanly overwritten on retry).
- **Duplicate prevention:** `persist_atomic` raises `FileExistsError` on a
  second attempt against an already-valid path (tested).
- **Retryable vs. requiring manual intervention:**
  - *Retryable automatically*, just by resuming the same `run_id`: any
    infra failure (nothing was persisted, so the pair stays pending).
  - *Not retried by this driver, by design*: a model-level `status="error"`
    record. That is a valid, complete record under the project's
    pre-existing no-retry policy for model-backend failures. A human who
    wants those re-attempted must delete the specific record file(s) first
    — there is no flag that does this automatically, so that it can never
    happen accidentally.
  - *Requires manual intervention regardless*: a pair that fails on every
    resume (e.g. a scenario that reliably crashes the deterministic
    pipeline) — nothing caps retry attempts, so `infra_failures.jsonl`'s
    growth across repeated resumes is the signal a human needs to notice
    and investigate, documented here as a known, accepted limitation.
- **Manifest reconstruction after interruption:** `write_summary` recomputes
  completeness from disk alone (never from in-memory state of a crashed
  process) — `summary.json`'s `complete`/`total_missing_pairs` fields are
  always a fresh, independent read of what is actually persisted.

## 5. Test results (Phase 6)

All 14 required behaviors are covered (see file-level mapping in each
test file's own numbering) using synthetic fixtures only — 2 users × 5
scenarios via the existing `simulations.generate_users`/
`generate_scenarios` generators, the same pattern `tests/
test_experiment_runner.py` already uses. No test calls `ollama`, builds
the real BM25 corpus, or touches `results/raw/`, `results/pilots/`, or
`results/benchmark/` outside `tmp_path`.

```
tests/test_benchmark_driver.py + tests/test_benchmark_analysis.py:  20 passed
```

Full regression suite, run immediately after:

```
1152 passed, 1 skipped   (was 1132 passed, 1 skipped before this task --
                           exactly +20, the new tests; zero regressions)
```

**Test limitations, stated plainly:**
- The three model-based configurations' dry-run output is a fixed
  placeholder string ("dry-run placeholder"), which the decision
  classifier correctly fails to map to any candidate — so D1 agreement for
  those three configurations in a dry-run fixture run is mostly
  `not_applicable:unmapped_or_unclassified`, not a meaningful rate. This is
  expected and intentional: the tests exist to prove the *pipeline
  mechanics* (coverage gating, resume, atomicity, P1–P3 math, deferred-
  metric disclosure), not to produce a real result — item 11 (P1–P3/Holm
  correctness) is instead tested with hand-constructed dicts where the
  correct McNemar/bootstrap answer is known in advance, independent of any
  dry-run placeholder text.
- PERSONALIZED/FULL_COPILOT's dry-run output, by contrast, is genuine: their
  deterministic pipeline (scoring, hard constraints, candidate selection)
  runs unmodified even in dry-run, since only the model call and retrieval
  corpus are stubbed for them — a fixture run therefore does exercise real
  decision-engine logic for those two configurations, just on a tiny,
  non-representative scenario set.
- No test exercises a real multi-hour run or an actual OS-level process
  kill; the atomicity/resume guarantees are verified by direct unit tests
  of `persist_atomic`/`is_valid_record`/`pending_pairs`, not by literally
  killing a running process mid-write. The Task 23 report's own closing
  recommendation — a small resumability drill (kill it mid-run, restart,
  confirm no duplicate or lost record) on the real driver before the real
  25,000-call run — remains worth doing and is not a substitute this task
  claims to provide.

## 6. Integrity verification (Phase 7)

Re-verified fresh after all implementation and tests, in this order:

```
historical_frozen.sha256:        168/168 OK
stage_ad_and_support.sha256:      65/65 OK
```

Approved prompt hashes (unchanged): `baseline_v2_2.txt` → `9ca243b324e3…`,
`rag_v2_2.txt` → `036b1d985eb6…`, `personalized_lite_v2_2.txt` →
`067b3d464004…`. Frozen dataset sizes unchanged: 5,000 scenarios, 1,000
users. `results/benchmark/` does not exist (no real or test run ever wrote
there outside `tmp_path`); `results/raw/{rag,personalized,full_copilot}`
remain empty, `results/raw/baseline` remains the frozen 35-file legacy
pilot — none touched.

```
git status --short | wc -l  →  133   (was 129 before this task)
```

The increase of exactly 4 is the four new files this task created
(`experiments/benchmark.py`, `experiments/benchmark_analysis.py`,
`tests/test_benchmark_driver.py`, `tests/test_benchmark_analysis.py`), all
still untracked (`??`) — no `git add`, commit, push, reset, or checkout was
run. The pre-existing modified tracked files visible in `git status` from
earlier tasks (`configs/rag.yaml`, `docs/evaluation_protocol.md`, etc.)
were not touched by this task and are unchanged from before it started.

## 7. Confirmation: no LLM inference or main benchmark was executed

No `ollama run`/`generate` call occurred. `DryRunLLMClient`/
`DryRunRetriever` were the only "model"/"retriever" objects constructed by
any test or by this task's own verification commands. `run_benchmark` was
never invoked with `dry_run=False` outside of a test that asserts it
*raises* `PermissionError` before doing so. `main(["execute", ...])` was
exercised only with a missing or wrong `--confirm` value, each asserted to
raise `SystemExit(2)` before constructing anything. No real 5,000-scenario
or 25,000-pair run was attempted at any point.

## 8. Remaining blockers / limitations

1. **No automated resumability drill against a real, multi-hour run has
   been performed** — only unit-level atomicity/resume tests. Task 23's
   recommendation to kill-and-resume once on the real driver before the
   actual main run still stands.
2. **No retry cap on infrastructure failures.** A permanently broken pair
   would retry forever on every resume; a human must notice
   `infra_failures.jsonl` growing and intervene. Disclosed, not fixed, in
   this task.
3. **D2/D3/D5 are not computed by this pipeline** (§3's table) — their
   absence is now explicit in every analysis report's own output, not
   silently missing.
4. **The P3-vs-Holm interaction is unresolved**, flagged in
   `confirmatory.holm_correction_note` for researcher decision rather than
   guessed.
5. **No output-storage or runtime measurement changed.** Task 23's
   estimates (≈450 MB, the non-authoritative ~30+ hour figure) are
   unaffected by this task, since no real inference occurred.

## 9. Benchmark authorization remains separate

This task closes an implementation gap; it is not, and does not request
to be treated as, authorization to run the main benchmark. Per Task 23's
own closing recommendation, a narrow readiness check of just this new
code (confirming the guard, resume, and analysis behavior hold up against
the real frozen dataset size, still without inference) would be the
appropriate next step before that separate, explicit authorization.

**The main 5,000-scenario benchmark remains NOT AUTHORIZED.**
