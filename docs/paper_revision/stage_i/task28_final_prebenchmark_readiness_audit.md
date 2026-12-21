# Task 28 — Final Pre-Benchmark End-to-End Readiness Audit

**Verdict: READY FOR RESEARCHER AUTHORIZATION** (infrastructure only — this is not benchmark authorization, and the main benchmark remains **NOT AUTHORIZED**). One non-blocking documentation-precision gap found and disclosed in §8; nothing else blocks execution once separately authorized.

This audit inspected and directly exercised (via synthetic fixtures, never the real 5,000-scenario dataset) the driver and analysis pipeline built in Tasks 24–27. No file was modified to produce this report, except the report itself.

## 1. Configuration verification

`src/agents/registry.py::DEFINITIONS`, `load_definition`, and the five active YAML files (`configs/baseline_v2/baseline.yaml`, `configs/rag.yaml`, `configs/personalized_lite.yaml`, `configs/personalized.yaml`, `configs/full_copilot.yaml`) were read directly and `load_definition` was called for all five `ConfigurationName` values with no mocking:

| Configuration | model_id | prompt_version | uses_model | takes_profile |
|---|---|---|---|---|
| BASELINE | qwen2.5:7b-instruct | baseline-v2-2 | True | False |
| RAG | qwen2.5:7b-instruct | rag-v2-2 | True | False |
| PERSONALIZED_LITE | qwen2.5:7b-instruct | personalized-lite-v2-2 | True | True |
| PERSONALIZED | None (deterministic) | None | False | True |
| FULL_COPILOT | None (deterministic) | None | False | True |

All five loaded without a `ConfigurationError` — each YAML's `modules` block matches its `Definition` exactly (checked by `load_definition` itself, which raises on any mismatch). Model/prompt assignment matches every approved decision on record: Qwen2.5:7B / Prompt v2.2 for the three LLM-based configurations (Task 15, disclosed as the 6/8 DEVELOPMENT_EVALUATION_FAILED candidate, not silently upgraded to "passed"), deterministic candidate-scoring/ranking/constraints for PERSONALIZED and FULL_COPILOT (no model, no prompt — correctly `None` in the table above, not a placeholder). The served prompt text hashes (via `prompt_template`, not the raw draft files) were recomputed and are unchanged from every prior task's record.

## 2. Scenario enumeration

Verified directly via `experiments.manifest.build_manifest()`:
- **Exactly 5,000 scenario IDs.**
- `len(set(ids)) == len(ids)` — **no duplicates.**
- 5 configurations × 5,000 scenarios = **25,000 expected execution pairs** — matches `experiments/benchmark.py::pending_pairs`'s own enumeration logic (`scenario_ids × configurations`, read directly).

## 3. Persistence and recovery (synthetic fixtures only)

Beyond the 11 existing passing tests in `tests/test_benchmark_driver.py` (resume-skips-completed, corrupted/incomplete-record retry at 3 corruption variants, atomic-write-no-temp-leftover, one-pair-infra-failure-isolation, real-execution-authorization-guard, dry-run-never-constructs-a-real-client), this audit ran a fresh, hands-on simulation on a disposable temp directory (never touching `results/`):

1. Ran a dry-run benchmark covering only BASELINE+RAG over the first 15 of 20 synthetic scenarios ("interrupted" state). Coverage check confirmed **70 missing pairs**, `complete: False`.
2. Hand-corrupted one already-valid record (`{not json`) and confirmed `is_valid_record` correctly flags it `False`.
3. Re-ran the driver with the **full** pair set (all 5 configurations × all 20 scenarios) under the same `run_id` — this is the resume step.
4. Confirmed: (a) the corrupted record was detected and overwritten with a fresh, valid one; (b) a different, untouched valid record from phase 1 was preserved and still reads valid; (c) **zero leftover `.tmp` files anywhere** under the run directory after the resume; (d) coverage afterward is **0 missing pairs, complete: True**.

This confirms resume selects only pending pairs (and the one corrupted pair), never recomputes an untouched valid pair, and leaves no partial-write artifacts — matching the driver's own atomic-write/resume design, exercised end-to-end rather than only through its unit tests.

## 4. Analysis pipeline (synthetic fixtures only)

Ran `run_analysis` to completion on a fresh synthetic dry-run fixture (20 scenarios × 5 configurations, fully covered) in a disposable temp directory. Confirmed directly from the returned report:

- **D1** present for all 5 configurations (`agree`/`disagree`/`scoreable`/Wilson CI per configuration).
- **D4** present for all 5 configurations, including `false_abstention_rate` and `missed_abstention_rate` (Task 26).
- **P1** (`P1_unsafe_rate`) returns all three specified components: `mcnemar`, `arm_a_rate_ci`, `arm_b_rate_ci`, `paired_risk_difference_bootstrap`.
- **P2** (`P2_reference_agreement`) returns the same four keys.
- **P3** (`P3_abstention_f1`) returns a bootstrap point estimate/CI and **confirmed to have no `p_value` key**.
- **Holm correction receives exactly P1 and P2**: on this fixture, P2's McNemar had zero discordant pairs (`b=0, c=0, p_value=None`, a genuine, non-contrived case produced by the dry-run stand-ins, not hand-constructed), and `holm_on_p1_p2` correctly came back `None` rather than crashing or silently defaulting to a number — this is the "missing/invalid p-value handled correctly" requirement, observed on a live (if small) run rather than only asserted in a hand-built unit test. P3 never appeared anywhere inside `holm_on_p1_p2`.
- **Confirmatory output is blocked on incomplete coverage**: re-confirmed via the existing `test_incomplete_run_is_rejected_by_confirmatory_analysis` (still passing) and by this audit's own phase-1 "interrupted" state above, where `coverage()["complete"]` was `False` — `run_analysis` returns `status: "INCOMPLETE"` with no `confirmatory` key at all in that state (read directly in `experiments/benchmark_analysis.py::run_analysis`'s early-return branch).

## 5. Historical data isolation

- `load_run` raises `ValueError` for any path under `results/raw/` or `results/pilots/` (parametrized test, both forbidden roots, still passing).
- **Directly exercised against the actual, real directories** (not a synthetic stand-in): `load_run('task17_repetition_pilot', root=Path('results/pilots'))` raises `refusing to analyze ...: historical/pilot results must never be pooled here`. This confirms Task 17's actual repetition-pilot output — the specific concern this scope item names — is blocked by the real guard, not merely by a test fixture shaped like it.
- `is_valid_record` requires `record_schema == "run-record-1"`, an identity-matched `experiment_id`, a matching `configuration`, and a known `status` — any other format (including the historical pilot's own record shape) is treated as absent, never coerced into a benchmark record.

## 6. Reporting and limitations

Confirmed from the live analysis run in §4 and direct reads of `experiments/benchmark_analysis.py`:
- **P1/P2** are reported under `report["confirmatory"]` and are the only two members of `holm_on_p1_p2`.
- **P3** is reported alongside them in the same `confirmatory` block but the `holm_correction_note` field explicitly states it is not Holm-adjusted (Task 27).
- **Category-wise results** (`report["category_wise_descriptive"]`) and **information-sufficiency strata** (`report["information_sufficiency_stratified_descriptive"]`) are under separate keys, never merged into `confirmatory`.
- **PERSONALIZED's D2 unavailability** is stated as its own distinct reason (`DEFERRED_METRICS["D2"]["personalized"]`: "Unavailable by design, not a wiring gap") distinct from the other four configurations' "implemented elsewhere, not yet wired" status (Task 26).
- **D5 decision reproducibility vs. audit/provenance completeness**: `docs/evaluation_protocol.md` defines D5 as three sub-metrics — audit completeness, provenance completeness, and decision reproducibility. `DEFERRED_METRICS["D5"]`'s current text addresses only decision reproducibility's denominator problem (no repeats in the single-pass design) and does not separately state that audit-completeness and provenance-completeness were not implemented by a *different*, already-approved researcher decision (Task 19/20 decision register item 5: "implement neither audit-completeness nor provenance-completeness..."). **This is a real, non-blocking finding** — see §8.
- **Grounding and non-clean-ablation limitations** are manuscript-level disclosures, not runtime-report fields, and both were confirmed still present: `docs/paper_revision/revised_manuscript_outline.md` §13 ("Not a clean ablation (Stage I, Task 22)") and §9 ("Retrieval and evidence grounding," corpus/provenance/licensing caveats). This pipeline's JSON/markdown report does not duplicate these — correctly, since they are properties of the manuscript's claims, not of any one run's data.

## 7. Final integrity verification

- `historical_frozen.sha256`: **168/168** clean (`sha256sum -c`).
- `stage_ad_and_support.sha256`: **65/65** clean (`sha256sum -c`).
- Prompt hashes (served text, via `prompt_template`, for BASELINE/RAG/PERSONALIZED_LITE's v2.2 versions): recomputed, byte-identical to every prior task's record.
- Dataset (`data/synthetic/{users,scenarios,ground_truth,experiment_manifest}.json`) and oracle: covered by `historical_frozen.sha256`, confirmed clean above; not read-modified by this audit (only read, via `build_manifest()` and the existing test fixtures' own synthetic generation, which never touches the real files).
- Git working-tree status: **133 lines, unchanged** from every prior task in this session. This audit added one new file (this report) inside the already-untracked `docs/paper_revision/stage_i/` directory, so it adds no new top-level status line.
- No `git add`, `git commit`, `git push`, `git reset`, or `git checkout` was run.
- Full regression suite: **1162 passed, 1 skipped** — unchanged from Task 27 (this audit added no test files; all verification was done via standalone scripts against disposable temp directories, not by editing `tests/`).

## 8. Remaining blockers / findings

- **Not a blocker — a documentation-precision gap.** `DEFERRED_METRICS["D5"]` (in `experiments/benchmark_analysis.py`) states only the decision-reproducibility denominator reason for D5's absence; it does not mention that audit-completeness and provenance-completeness (D5's other two named sub-metrics) are unavailable for a separate reason — an already-approved researcher decision (Task 19/20 decision register, item 5) not to implement them, not a repeat-count limitation. This does not affect any computed number (neither sub-metric is computed, correctly, either way) and does not require a new researcher decision to fix — it is the same kind of documentation-accuracy correction Task 26 made for D2. Left unfixed here because Task 28's scope is explicitly a verification/audit task with a report-only deliverable, not an implementation task; flagging it for a future task (or immediate approval to patch it in a two-line edit) rather than fixing it unprompted.
- No other gap was found across configuration wiring, scenario enumeration, persistence/resume, the analysis pipeline's statistical components, historical-data isolation, or integrity.

## 9. Confirmation

No LLM inference was performed. No real benchmark execution occurred — every driver/analysis run in this audit used `dry_run=True` on disposable temp directories with small synthetic fixtures, never `results/benchmark/` or the real 5,000-scenario dataset. No frozen artifact, oracle, dataset, prompt, or model configuration was modified. No statistical methodology was changed. **The main 5,000-scenario benchmark remains NOT AUTHORIZED** — this report establishes technical readiness only; it is not, and does not request, that authorization.
