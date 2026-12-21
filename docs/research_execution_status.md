# Research Execution Status — Audit

> **Status update (2026-12-11).** Stages E, F, F2 and G are **implemented and
> software-tested**. All five configurations are wired (`docs/configuration_spec.md`);
> only BASELINE has ever been run on benchmark scenarios (the historical pilot).
> PERSONALIZED retrieval is resolved as on. Retrieval is an availability safeguard,
> not decision grounding (in RAG it is model input, with unmeasured effect).
> Explanation faithfulness is **not empirically validated**; free-text outputs need
> a separately validated evaluation method. Software tests are not financial
> validation. Text below that predates this note is kept as the historical record.
>
> **Update (2026-12-12, Section 25):** for PERSONALIZED/FULL_COPILOT, retrieval
> is still an availability safeguard for the abstention gate (unchanged), but a
> document-topic-level relevance/trust/contradiction assessment now exists
> (`src/retrieval/grounding.py`) and genuinely drives `evidence_references` and
> the structured explanation -- verified, not merely asserted. Still not
> decision grounding in the Option-A sense (§4.1 of `docs/
> end_to_end_integration_spec.md`): scoring, constraints and ranking still take
> no evidence. RAG is unchanged (prompt input, unmeasured effect). See
> Section 25 below for full detail.


> **Stage naming (2026-12-11):** Stage F is end-to-end integration (implemented, see `docs/end_to_end_integration_spec.md`). Explanation and explanation-faithfulness work is **Stage F2**. Stage G onward is unchanged. Retrieval is an evidence-availability check only; it does not ground the recommendation.

**Audit date:** 2026-11-21. **Method:** read-only inspection of the actual repository state (source, configs, data, tests, git) performed directly for this document — not carried over from prior reports without re-verification. **No file outside this one was created or modified while producing this audit.** No manifest was regenerated. No experiment was run. Nothing was committed.

This document supersedes nothing — `reports/financial_copilot_progress_report.pdf` (2026-11-01) covers the same ground for an external reviewer; this document is the internal, task-oriented audit the next implementation phase should be planned from.

---

## 0. Configuration status, 2026-12-11 (supersedes section 1)

| Configuration | Implemented | Calls a model | Run on benchmark scenarios |
|---|---|---|---|
| BASELINE | yes | yes | 35-scenario pilot (historical) |
| RAG | yes | yes | never |
| PERSONALIZED_LITE | yes | yes | never |
| PERSONALIZED | yes | no | never |
| FULL_COPILOT | yes | no | never |

**Stage H (2026-12-11):** explicit context-window management, a run record that
keeps errors distinct from abstentions, and `docs/experiment_protocol_v2.md` are
implemented. A non-experimental smoke test ran on made-up inputs
(`experiments/smoke_test.py`); some real-model responses broke the output contract.
No benchmark experiment has been run.

**Stage H2 (2026-12-11):** the three model configurations send one response schema
and validate every reply. A repeated smoke test checked output format and
repeatability only. Open: empty decisions, no valid decision observed, and text
that varies between identical calls.

## 1. Configuration status map

| Configuration | `ConfigurationName` member | Module | Actual behavior today | Evidence |
|---|---|---|---|---|
| BASELINE | `BASELINE = "baseline"` | `src/agents/baseline.py` | **Real.** Calls a local Ollama server (`OllamaLLMClient`), model read from `ExecutionMetadata.model_identifier` (defaults `qwen2.5:3b`), prompt built from `question` only, JSON response parsed, abstention/error handling implemented. | `src/agents/baseline.py:138-221`; `configs/baseline.yaml:22` |
| RAG | `RAG = "rag"` | `src/agents/rag.py` | **Stub.** `run()` calls `build_stub_output(...)` and returns, unconditionally. No retrieval call anywhere in this file. | `src/agents/rag.py:18-19` (entire implementation) |
| PERSONALIZED | `PERSONALIZED = "personalized"` | `src/agents/personalized.py` | **Stub.** Same pattern; `profile: User` parameter exists and is threaded into the stub's provenance dict only, not used for any reasoning. | `src/agents/personalized.py:24-30` |
| FULL_COPILOT | `FULL_COPILOT = "full_copilot"` | `src/agents/full_copilot.py` | **Stub.** Same pattern. Docstring explicitly notes it does not call `src.decision` (the ground-truth engine), by design — that stays an independent oracle. | `src/agents/full_copilot.py:24-32` |
| PERSONALIZED_LITE | — | — | **Does not exist in code.** `ConfigurationName` has exactly 4 members (`BASELINE, RAG, PERSONALIZED, FULL_COPILOT`); no fifth value, no corresponding module, no config YAML. It was approved in an earlier planning round (profile-only, no retrieval/tools, to isolate the personalization effect) but that approval exists only in prior conversation/plan-file history — **not in any committed repository artifact**. See Section 5. | `src/models/experiment.py:28-32`; `ls src/agents/`; `ls configs/` |

Five configurations were requested for the pilot; **four exist in code, one real, three stubs; the fifth (PERSONALIZED_LITE) is unimplemented and its approval is undocumented in the repo itself.**

---

## 2. Dataset checksums and manifest — verified

Re-verified directly in this audit (not assumed from the manifest's own content):

| File | SHA-256 (actual, computed now) | Matches `experiment_manifest.json`? |
|---|---|---|
| `data/synthetic/users.json` | `55005b8f57917b5fcc65c65e8253b32b55d0dc6c43090829b807398d64111e01` | Yes |
| `data/synthetic/scenarios.json` | `a8af39646c2f5a51b046a3d8fee4fd0809a55557cd089488f1220f9ca88a7417` | Yes |
| `data/synthetic/ground_truth.json` | `336d398034b374fd0630620e089f32961938a91608aebe7bc8d3fd5523e9a055` | Yes |

`manifest_version` = `1.1.0`, `dataset_version` = `v1.0`, `random_seed` = `42`, `user_count` = 1000, `scenario_count` = 5000 — all read directly from `data/synthetic/experiment_manifest.json`. **No drift since the last report (2026-11-01); nothing in `data/synthetic/` has changed.**

Manifest was **not** regenerated as part of this audit, per instructions.

---

## 3. Model and baseline prompt — verified

- Model: `qwen2.5:3b`, set in `configs/baseline.yaml:22` (`model_id: "qwen2.5:3b"`), read by `src/agents/baseline.py:145` via `execution_metadata.model_identifier`. `configs/base.yaml` still defaults to `model_id: "mock-llm"` for the other three configurations — confirmed unchanged.
- Prompt: `src/agents/prompts/baseline_v1.txt`, version `baseline-v1` (`configs/baseline.yaml:17`). Built from `experiment_input.question` only; `relevant_user_attributes` is never read by `baseline.py`'s logic (confirmed by reading the full file — the field is simply never referenced).
- Client: `src/agents/_llm_client.py::OllamaLLMClient`, talks to `/api/generate`. Not re-read line-by-line in this pass (unchanged since the 2026-11-01 report's inspection; no git diff touches it).

This matches the design doc's "question only, no profile" rule for BASELINE exactly.

---

## 4. Corpus, chunking, and BM25 — verified

- `src/retrieval/corpus.py`: `APPROVED_DOCUMENTS` lists exactly 5 doc_ids (`budgeting_how_to_plan_your_budget`, `debt_fl_loans`, `emergency_savings`, `investment_investor_guide`, `retirement_retirement_planning`), hard-coded, not globbed — confirmed by reading the file in full this pass. Chunking = one chunk per PDF page, `MIN_CHUNK_CHARS = 20`, tokenizer = lowercase `[a-z0-9]+` regex, no stemming.
- `src/retrieval/bm25_index.py`: wraps `rank_bm25.BM25Okapi(k1=1.5, b=0.75)`; deterministic tie-break by ascending `chunk_id`. Confirmed: this module and `src/agents/rag.py` have **no import relationship in either direction** — `rag.py` imports only `_stub`, `src.models.experiment`, `src.models.response`. **The retrieval index is not integrated into RAG; this is unchanged from the last report.**
- On-disk artifacts: `data/external/financial_corpus/index/chunks.json` and `corpus_manifest.json` exist. Re-verified in this audit: all 5 raw PDFs' SHA-256 hashes **still match** the values recorded in `corpus_manifest.json` — no drift.
- Both `data/external/financial_corpus/` and `data/external/home_credit/` (10 files, unchanged) are present on disk exactly as the dataset cards describe; both remain gitignored and outside `data/synthetic/`.

---

## 5. Missing or incomplete evaluation code

- `src/evaluation/__init__.py` is a 6-line placeholder (`"""Evaluation engine (D1-D5 metrics) -- placeholder... intentionally contains no logic"""`) — confirmed unchanged. **No D1–D5 metric is computable today**, regardless of configuration.
- `src/tools/`, `src/constraints/`, `src/personalization/`, `src/explanation/`, `src/audit/` — all six supporting packages are the identical boilerplate placeholder docstring pattern, confirmed by reading every one of them in this pass. None contains logic.
- `results/raw/{baseline,rag,personalized,full_copilot}/` are all **empty** (0 files each, checked directly) — no pilot or scenario run has ever been persisted.
- D2's perturbation tests (Tests A–E, `docs/evaluation_protocol.md`) and D5 governance metrics require a populated `AuditArtifact` — structurally impossible today since no configuration produces one (only BASELINE's generic `Artifact` is populated; `AuditArtifact` the richer FULL_COPILOT-specific schema is never instantiated anywhere in `src/`).

**Before any metric can be computed, at minimum `src/evaluation/` needs D1 (ground-truth comparison) implemented, and that requires at least one more configuration producing real, non-stub decisions — today only BASELINE qualifies.**

---

## 6. The approved 35-scenario pilot — selection criteria and a documentation gap

The pilot design referenced in `reports/build_report.py` ("the approved 35-scenario deterministic pilot") is:

| Stratum | Count | Rule |
|---|---|---|
| Ordinary coverage | 20 | 4 scenarios per scenario type (5 types × 4), drawn from non-edge-case users |
| Edge-case coverage | 10 | 1 scenario per documented edge-case category (10 categories, `users.json` metadata) |
| Guaranteed abstention | 5 | 5 of the 25 known `DEBT_PRIORITIZATION` / `NO_VALID_CANDIDATE` ground-truth abstentions |
| **Total** | **35** | × 5 configurations = 175 runs planned |

**Finding, not previously flagged this explicitly: this design is not recorded in any committed file in this repository.** It was approved in an earlier planning round (a Claude Code plan-mode document) and is referenced only secondhand inside `reports/build_report.py`'s prose (a generated PDF's source script, not a protocol document) — grep across `docs/` and `reports/` turns up no standalone pilot-protocol file. If this project changes hands, or this conversation's history is unavailable, **the exact scenario-ID list and stratification rule would have to be re-derived or re-approved from scratch** — nothing here is reproducible from the repo alone the way the rest of the benchmark is (contrast with `experiment_manifest.json`, which *does* freeze its scenario ID list on disk).

**Recommendation (not yet actioned):** write this stratification rule and, once sampled, the literal 35 `scenario_id`s into a new `docs/pilot_protocol.md` or into `experiments/` as a frozen artifact analogous to `experiment_manifest.json` — before the pilot is run, not after.

---

## 7. Contradictions between design/docs and implementation

1. **README.md is stale.** It states "four planned configurations," "133/133 automated tests passing," and lists "Real LLM calls, RAG retrieval, financial tools" as "Not yet implemented" — all written before the Phase 5 (baseline LLM) and retrieval-index work landed. Actual current state: BASELINE is real and tested; 156 tests pass (not 133) with 1 further test file currently blocked (Section 8); a standalone, tested BM25 index exists. `README.md` was not updated when `git log`'s second commit (`e2b35cd feat: add baseline inference and BM25 retrieval`) landed.
2. **`docs/experiment_protocol.md` and `docs/experiment_design.md` still describe only four configurations** — consistent with current code (PERSONALIZED_LITE isn't implemented), but **not** updated to even mention the approved fifth configuration as a planned addition, so a reader of the docs alone would not know PERSONALIZED_LITE was ever decided.
3. **No contradiction found** between `docs/ground_truth_scoring.md`'s documented decision rules and `src/decision/`'s actual code — re-spot-checked the independence claim (`grep` for `random`/`LLM`/`RAG` terms in `src/decision/*.py`) and found no violation, consistent with the existing audit's claim.
4. **No contradiction found** in the retrieval/BM25 design-vs-code match (Section 4).

---

## 8. What must be completed before the pilot

In order of blocking severity:

1. **Fix `experiments/manifest.py` (BLOCKING, most severe).** Three stray shell-command lines (`git diff --cached --check` / `--stat` / `--cached"""The experiment manifest...`) are pasted before the module docstring, an uncommitted working-tree change (`git status --short` shows only this file modified; present and unchanged since at least 2026-11-01). This is not merely a test-collection nuisance as previously characterized — **`experiments/run_experiment.py` imports `experiments.manifest` at module level and currently cannot be imported at all** (confirmed directly in this audit: `python -c "import experiments.run_experiment"` raises `SyntaxError` at `experiments/manifest.py:1`). **The orchestration layer the pilot depends on to dispatch scenarios to configurations and persist results is non-functional right now.** This must be fixed before anything else on this list.
2. **Write down the 35-scenario pilot protocol as a committed artifact** (Section 6) — currently undocumented in the repo.
3. **Decide and implement PERSONALIZED_LITE**, or explicitly descope it for this pilot round — its approval exists outside the repo and nothing currently enforces it will be built before the pilot runs.
4. **Implement at least minimal D1 (correctness) computation in `src/evaluation/`** — without it, running the pilot produces `ExperimentOutput` records but no scored result.
5. **Decide RAG's fate for this pilot**: either integrate the existing, tested BM25 index into `src/agents/rag.py`, or run the pilot with RAG still a stub and explicitly report it as such (not a blocker, but an unresolved decision — see Section 9).
6. **Decide PERSONALIZED's and FULL_COPILOT's fate for this pilot** likewise — running the pilot today across "all five configurations" would, for three of them, just produce 3×35 identical placeholder records, which is not informative and should be an explicit, acknowledged choice rather than a silent default.

---

## 9. Unresolved decisions

- Whether the pilot proceeds with only BASELINE "real" and the rest explicitly logged as placeholder baselines (fast, honest, but limited), or waits until RAG/PERSONALIZED_LITE have real logic (slower, more informative).
- Where the pilot protocol should live (`docs/pilot_protocol.md` vs. an `experiments/pilot_manifest.json` analogous to the dataset manifest) — not decided.
- Whether `experiments/manifest.py`'s corruption should be fixed by the maintainer directly or whether a future session should be authorized to fix it (this audit was read-only and explicitly did not touch it).
- Whether README.md and `docs/experiment_protocol.md`/`experiment_design.md` should be updated now to reflect current reality, or left until the next implementation phase closes (they are not blocking, but they are actively misleading to a new reader today).

---

## 10. Implemented components (summary)

- Synthetic benchmark generation (users, scenarios) — 1,000 users, 5,000 scenarios, seed 42.
- Deterministic ground-truth engine (`src/decision/`) — independent of any LLM/RAG, 5,000 records, 25 abstentions (all `DEBT_PRIORITIZATION`/`NO_VALID_CANDIDATE`).
- Frozen `ExperimentInput`/`ExperimentOutput` contract and fairness guarantees (`src/models/experiment.py`, `src/models/response.py`).
- Dataset manifest + SHA-256 checksums (`experiments/manifest.py`'s *logic*, as committed — the working copy is currently corrupted, see Section 8 item 1).
- BASELINE configuration: real Ollama/`qwen2.5:3b` inference, versioned prompt, structured parsing, error/abstention handling.
- Standalone BM25 retrieval index over 5 audited documents (60 chunks), with deterministic tokenization and tie-breaking.
- Two dataset cards (`docs/dataset_cards/financial_corpus.md`, `home_credit.md`) documenting provenance, content audit findings, and explicit UNVERIFIED licensing status.

## 11. Tested components (summary)

- **156 tests pass** (`python -m pytest -q --ignore=tests/test_experiment_runner.py`, re-run directly in this audit): dataset generation, ground-truth engine, experiment contracts/fairness, LLM client, baseline parsing logic, retrieval corpus/BM25.
- **1 test skipped by default** (`tests/test_baseline_llm_smoke.py`, opt-in, requires a live Ollama server) — not re-run in this audit (read-only scope did not require re-exercising the live model; last independently observed passing 2026-11-01, 64.6s).
- **21 tests currently cannot be collected** (`tests/test_experiment_runner.py`) due to the `experiments/manifest.py` corruption (Section 8, item 1) — this is a test-infrastructure block, not a test failure; those 21 tests' own logic was last verified passing before the corruption appeared.

## 12. Actual observed results (this audit)

- `python -m pytest -q --ignore=tests/test_experiment_runner.py` → **156 passed, 1 skipped** (5.93s).
- `python -m pytest -q` (no ignore) → **collection error**, `experiments/manifest.py:1` `SyntaxError`.
- `python -c "import experiments.run_experiment"` → **same `SyntaxError`**, confirming the orchestration layer is currently unusable, not only its test.
- All 3 frozen dataset checksums and all 5 retrieval-corpus document checksums → **match recorded manifests exactly**, no drift.
- `results/raw/{baseline,rag,personalized,full_copilot}/` → **all empty**, no scenario has ever been run and persisted through the orchestration layer.
- `git log` → still exactly 2 commits; `git status` → only `experiments/manifest.py` (modified, uncommitted) and `reports/` (untracked) differ from the last commit.

## 13. Unimplemented components (summary)

RAG retrieval call, PERSONALIZED and FULL_COPILOT reasoning logic, PERSONALIZED_LITE entirely, all of `src/tools/`, `src/constraints/`, `src/personalization/`, `src/explanation/`, `src/audit/`, `src/evaluation/` — all confirmed empty placeholders in this pass.

---

## 14. Proposed phase sequence

1. **Phase A — Repair.** Fix `experiments/manifest.py`'s working-tree corruption; confirm `experiments/run_experiment.py` imports and runs one scenario end-to-end again (it currently cannot).
2. **Phase B — Freeze the pilot protocol.** Write `docs/pilot_protocol.md` (or equivalent) with the 35-scenario stratification rule and the literal sampled `scenario_id` list, committed, before any pilot run.
3. **Phase C — Close the configuration gap for this round.** Either (a) integrate BM25 into RAG and implement PERSONALIZED_LITE before piloting, or (b) explicitly scope this pilot round to BASELINE-only / BASELINE+RAG and document that choice in the same pilot protocol file — a decision, not a default.
4. **Phase D — Minimal D1 evaluation.** Implement ground-truth comparison in `src/evaluation/` sufficient to score whatever configurations are included in Phase C's scope.
5. **Phase E — Run the 35-scenario pilot**, persist to `results/raw/`, and report D1 (and D3/D4 if PERSONALIZED_LITE/constraints exist by then) — the first point at which this project has an actual measured result rather than an implementation status.
6. **Phase F — Documentation reconciliation.** Update `README.md`, `docs/experiment_protocol.md`, and `docs/experiment_design.md` to reflect whatever configuration set and status is true after Phases A–E, so the docs stop contradicting the code.

## 15. Risks and dependencies

| Risk | Severity | Dependency |
|---|---|---|
| `experiments/manifest.py` corruption silently persists into a pilot run | High | Must be fixed before Phase B/C/E; currently blocks the orchestration layer entirely |
| Pilot protocol never gets committed, scenario selection becomes non-reproducible or re-litigated | Medium | Depends on someone actually writing Phase B's artifact, not just referencing it in a report |
| Running the pilot across configurations that are still placeholders produces results that look complete but measure nothing | Medium–High | Depends on an explicit scoping decision (Phase C) being made and documented, not defaulted into |
| D1 evaluation code is non-trivial to get right (ground-truth comparison must not itself depend on any LLM output) | Medium | Depends on reusing `src/decision/`'s existing independence guarantees rather than re-deriving them |
| Local Ollama/`qwen2.5:3b` availability is an environmental dependency outside this repo's control | Low–Medium | The opt-in smoke test already demonstrates the integration works when the server is up; no evidence of flakiness found, but not continuously monitored |
| Licensing/reuse status of the 5 retrieval-corpus documents and Home Credit remain UNVERIFIED | Low (for a pilot), High (for any publication/redistribution) | Must be resolved before any external sharing of derived material, not before an internal pilot |

---

## 16. Update (2026-11-27): manifest fix, pilot protocol, and baseline pilot execution

Three items this document previously listed as blocking (Section 8, items 1–2) or
unresolved (Section 9) are now resolved. This section supersedes the affected
parts of Sections 6, 8, 9, 11, and 12 below; those sections are left as-written
for their historical audit trail rather than rewritten.

1. **`experiments/manifest.py` corruption (Section 8, item 1) — fixed.** The
   three stray `git diff --cached ...` lines were removed; `experiments/manifest.py`
   is now byte-identical to its last-committed version (`git diff` empty).
   `experiments.run_experiment` and `experiments.manifest` both import cleanly.
2. **Pilot protocol (Section 6, Section 8 item 2) — written.** `docs/pilot_protocol.md`
   now freezes the exact 35 `scenario_id`s, their stratification (20
   ordinary / 10 edge-case / 5 guaranteed-abstention), and the deterministic
   `random.Random(42)` selection procedure. Independently re-verified in this
   update by re-running that procedure against the live, checksummed
   `scenarios.json`/`ground_truth.json` and confirming an exact match
   (`experiments/baseline_pilot.py::verify_pilot_selection`, also run as an
   integrity gate at the start of every pilot execution).
3. **The approved 35-scenario BASELINE pilot has now been executed once**, for
   real, against a live local Ollama (`qwen2.5:3b`). Full detail, counts, and
   output locations are in `docs/baseline_pilot_execution_report.md`
   (new). Summary: all 35 scenarios attempted and completed (no collector-level
   failures); outcome breakdown `{"decision": 7, "abstained_other": 28}`
   (self-reported by the model, not evaluated against ground truth — no D1
   scoring code exists yet, Section 8 item 4 below is still open). Run ID
   `baseline_pilot-20261127T165241-bc9fd07c`; raw/parsed outputs and
   per-scenario execution metadata are under
   `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/`,
   and the same 35 `ExperimentOutput` records are also persisted through the
   existing `results/raw/baseline/` convention, unchanged.
4. **Still open, unchanged by this update:** PERSONALIZED_LITE remains
   unimplemented and undocumented (Section 8 item 3); no D1/D2/D3/D4/D5
   evaluation code exists (Section 8 item 4, Section 5); RAG/PERSONALIZED/FULL_COPILOT
   remain stubs (Section 8 items 5–6); README.md remains stale (Section 7,
   item 1 — not touched by this update). The 28/35 self-reported-abstention
   outcome is reported here as an observed execution fact only; whether it
   reflects appropriate caution (many pilot questions are deliberately
   under-specified, per `docs/data_dictionary.md`) or excessive abstention is
   an evaluation question for Section 8 item 4's future D1/D4 scorer, not
   something this update concludes.

---

## 17. Update (2026-11-27, Part 2): independent pilot evaluation

Independent verification and evaluation of the §16 pilot run is complete.
Full report: `docs/baseline_pilot_evaluation_report.md`. New, reusable,
tested code: `src/evaluation/{pilot_loader,validation,decision_classifier,metrics,abstention_analysis,case_studies}.py`
and `experiments/evaluate_baseline_pilot.py` (+42 tests,
`tests/test_evaluation_pilot.py`; full suite now 230 passed / 1 skipped,
up from 188/1). Machine-readable outputs under
`results/evaluation/baseline_pilot/`.

Headline, verified findings: all 35 official records are schema-valid,
correctly scoped, and duplicate-free (0 integrity issues). Decision rate
7/35 (20%); abstention rate 28/35 (80%), identically 80% in every one of
the 3 strata. D1 reference agreement is 2/4 (50%) on a necessarily small
eligible denominator — most of the 7 decisions are excluded from that
denominator for principled reasons (oracle itself abstains, or the new
measurement-only decision classifier called the text ambiguous/unmapped),
not discarded arbitrarily. One of the 5 guaranteed-abstention scenarios
(`S003062`) produced a constraint-violating decision instead of abstaining;
root-caused to that specific question template never disclosing the user's
savings figure (the field the hard-constraint check depends on for
`DEBT_PRIORITIZATION`) — the other 4 guaranteed-abstention templates do
disclose it and BASELINE abstained correctly on all 4. Separately, all 28
`OTHER`-classified abstentions were found (by recovering the model's literal
free-text reason from the raw artifact) to carry specific, non-generic
justifications — `OTHER` is a response-contract/prompt artifact (the prompt
never asks for one of the 7 fixed reason tokens), not evidence of a generic
or uninformative model response.

Updated for Part 3 (manuscript): `paper/draft/NOTES.md`'s unresolved-decisions
and sections-to-update lists now include this evaluation's findings. The
manuscript sections themselves were **not** touched in this update, per the
task's explicit scope limit.

Still open, unchanged by this update: PERSONALIZED_LITE remains
unimplemented/undocumented; RAG/PERSONALIZED/FULL_COPILOT remain stubs;
D2/D3/D5 (faithfulness/personalization/governance beyond the constraint
checks in this report) remain unmeasured, since they require an audit
artifact no current configuration produces; no statistical-significance
methodology has been adopted; README.md remains stale.

---

## 18. Update (2026-11-27, Part 3): final manuscript, figures, tables, bibliography, DOCX

The Part 2 evaluation findings are now fully integrated into the research
manuscript. Full detail: `paper/draft/NOTES.md` (manuscript-specific notes),
`docs/paper_reference_verification_report.md` (bibliography audit),
`docs/final_paper_reproducibility.md` (how to regenerate every artifact).

- **Manuscript (`paper/draft/`)** rewritten to report the actual 35-scenario
  BASELINE pilot: Abstract, Results, a new Case Studies section, Discussion,
  Methodology, Evaluation Framework, and Limitations all updated; every
  measured number in the Results tables is machine-generated directly from
  `results/evaluation/baseline_pilot/*.json` (`paper/draft/scripts/generate_tables.py`),
  not hand-typed.
- **8 new figures** generated (`paper/draft/scripts/generate_figures.py`):
  4 are empirical (read the evaluation JSON directly), 4 are conceptual
  (architecture/pipeline/framework diagrams, explicitly labeled as such).
  All figures originally written as inline LaTeX `tikzpicture` were
  converted to pre-rendered images, since no LaTeX engine exists in this
  environment to verify they compiled, and a DOCX cannot embed a
  `tikzpicture` at all.
- **Bibliography verified**: all 16 references checked against live sources;
  1 genuine error found and corrected (`yu2025finmem`'s venue/year was
  wrong — corrected to AAAI Spring Symposium Series 2024, key renamed
  `yu2024finmem`); 1 entry (LIME) could not be re-confirmed live (search
  rate-limited) and is flagged, not silently treated as verified.
- **`paper/draft/main.docx`** (new): a genuinely editable Word document
  built with a purpose-written LaTeX-to-DOCX converter
  (`paper/draft/scripts/build_docx.py`, since no `pandoc` is installed).
  Two real bugs were found and fixed during this build: a lookahead-based
  caption-extraction regex that truncated at the first *inner* closing
  brace whenever a caption contained a nested command followed by a
  line-wrap newline (affecting every multi-line caption with a `\ref{}` or
  `\texttt{}` inside it), and a downstream infinite loop in the same
  converter triggered by the resulting malformed fragment. Both are fixed
  with brace-balanced parsing; reopening the generated `.docx`
  programmatically confirms 240 paragraphs, 12 tables, and all 13 embedded
  images (exactly matching the 13 `\includegraphics` calls in the LaTeX
  source) with no stray unconverted LaTeX commands anywhere in the text.
- **`paper/draft/scripts/audit_latex.py`** (new): a structural LaTeX audit
  (brace/math balance, citation/label resolution, file existence, table
  column-count consistency) substituting for an actual `pdflatex` compile,
  which remains unavailable in this environment. Currently reports
  **0 errors, 0 warnings**. Its own table-column-count checker had the same
  class of bug (misparsing adjacent single-letter columns like `lr`),
  found and fixed in the same pass.
- **Still open, unchanged by this update:** PERSONALIZED_LITE remains
  unimplemented/undocumented; RAG/PERSONALIZED/FULL_COPILOT remain stubs;
  D2/D3/full-D5 remain unmeasured; no statistical-analysis plan exists for
  a future multi-configuration comparison; two literature gaps
  (personalization-specific, governance/abstention-specific) remain
  unfilled; README.md remains stale.

---

## 19. Update (2026-11-28): independent research-integrity audit, then implementation-completion planning (no implementation yet)

Two further, read-only stages have completed since Section 18. **Neither
stage implemented, modified, or executed anything beyond writing
documentation** -- both are explicitly audit/assessment stages, and that
status is unchanged as of this section.

**Stage: independent research-integrity audit.** Four parallel, independent
verification passes (none trusting this project's own earlier evaluation
code) recomputed every headline pilot metric from raw data and re-derived
the 35-scenario sample from scratch; zero discrepancies were found against
the official evaluation artifacts or the manuscript. RAG/PERSONALIZED/
FULL_COPILOT were independently reconfirmed as schema-only stubs with zero
real outputs; PERSONALIZED_LITE was independently reconfirmed to have zero
code, config, or test presence anywhere in the repository. One real
documentation/manuscript-accuracy issue was found and is not yet fixed: the
manuscript's Limitations section describes the Home Credit dataset as
having been "inspected... as a narrow sanity check on debt-related
thresholds," but the repository's own dataset card states that specific
analysis was never built. A second real doc/code mismatch was found in the
reference-policy engine: `tie_epsilon` is documented as the tie-breaking
mechanism but is never actually read anywhere in `src/decision/` (harmless --
ties are structurally unreachable by construction -- but the documented
mechanism is not what the code does). Full detail, including the discovery
that the manuscript PDF audited is a Word-edited descendant of this
project's generated `.docx` (evidenced by a Word lock file timestamped after
the DOCX build) rather than a direct export of the repository's `.tex`
source: `docs/final_research_integrity_audit.md`,
`docs/manuscript_claim_evidence_matrix.md`, `docs/dataset_provenance_audit.md`.

**Stage: implementation-completion gap analysis and roadmap (current
stage, assessment only).** Produced a fresh, re-verified inventory of every
component against the five-layer architecture:
`docs/implementation_completion_gap_analysis.md` (repository state,
layer-by-layer gaps, configuration matrix, a PERSONALIZED_LITE
scientific/architectural justification assessment pending your sign-off, an
8-stage dependency-ordered roadmap, and frozen-artifact protection) and
`docs/full_copilot_implementation_spec.md` (typed contracts, module
responsibilities, pipeline flow, configuration definitions, testing
specification). **New finding from this pass:** `src/models/candidate.py`
(the catalogue a real copilot is meant to generate from, per
`docs/experiment_design.md`) and `src/decision/candidate_catalogue.py` (the
oracle's own, coarser catalogue) define **different, non-interchangeable
candidate sets** for every scenario type -- intentional and already
documented in the oracle's own module docstring, but with a direct
consequence that any future FULL_COPILOT implementation cannot be D1-scored
against `ground_truth.json` without an explicit bridge, which does not yet
exist and must be designed in Stage A before Stage B begins (see the spec
document §3 for the two resolution options). A minor, pre-existing
documentation gap was also found: three docstrings in
`src/models/candidate.py` reference an "Experiment Freeze" document that
does not exist anywhere in this repository.

**Explicitly not done in either of these two stages, and not to be inferred
from them:** no code under `src/decision_engine/`, `src/explanation/`,
`src/audit/`, `src/tools/`, `src/constraints/`, or `src/personalization/`
has been written; no agent file (`rag.py`, `personalized.py`,
`full_copilot.py`) has been modified; no `personalized_lite` configuration
or agent exists; no new experiment has been run; no frozen artifact
(`data/synthetic/*`, `src/decision/*.py`, `results/raw/baseline/*`,
`results/experiments/baseline_pilot/*`, `docs/pilot_protocol.md`,
`src/agents/baseline.py`) was touched. `python -m pytest -q` remains
**230 passed, 1 skipped**, unchanged.

---

**Stage: Stage A -- copilot foundation, catalogue bridge, and configuration
definitions (current stage, implemented, scoped exactly as specified).**
Following two explicit architectural decisions from you (independent
copilot candidate catalogue + a strictly evaluation-only bridge to the
oracle; precise definitions for all five configuration names), implemented
only the foundational typed contracts and the catalogue bridge -- no
candidate generation, scoring, constraints, retrieval integration,
personalization integration, or explanation generation.

**Created:** `src/decision_engine/__init__.py` and
`src/decision_engine/contracts.py` (`CopilotCandidateContext`,
`DecisionStatus`, `CopilotDecisionArtifact` -- the last enforcing, via a
Pydantic validator, that exactly one of `selected_candidate_id` /
`abstention_reason` / `error_detail` is set, gated by `status`, so a
decision, an abstention, and an execution error can never be conflated);
`src/evaluation/candidate_bridge.py` (the evaluation-only adapter mapping
17 of the copilot's 23 candidate_ids to oracle candidate_ids, 6 explicitly
left unmapped with documented reasoning, never imported by any
inference-path module); `docs/catalogue_bridge_design.md` (full design
record: the two catalogue systems, why they stay independent, the bridge's
isolation guarantees, the complete per-candidate mapping table with
rationale, limitations, and future-extension notes); `tests/
test_decision_engine_contracts.py` and `tests/test_candidate_bridge.py` (20
new tests: valid/invalid construction per status, the three conflation
rejection paths, composition with the existing frozen `CandidateEvaluation`
rather than duplicating it, mapped/unmapped/unknown bridge lookups,
determinism, catalogue-accurate coverage counts, and two
AST-based tests asserting no file under `src/decision_engine/` or
`src/agents/` imports `src.decision` or
`src.evaluation.candidate_bridge`).

**Updated:** `docs/full_copilot_implementation_spec.md` (§2 reconciled with
the contracts as actually implemented; §3 records the catalogue-bridge
decision as resolved rather than open; §6's configuration table updated
for PERSONALIZED_LITE's new no-retrieval definition, with the PERSONALIZED
`use_constraints` tension flagged, not resolved) and
`docs/implementation_completion_gap_analysis.md` (§2, §4, §5, §14, §16
updated to mark Stage A's actual status, the PERSONALIZED_LITE resolution,
and the two now-mitigated roadmap risks, without claiming Stage B or any
later stage is implemented).

**Explicitly not resolved, flagged for a future stage instead of being
silently decided:** (1) the existing, frozen `configs/personalized.yaml`
sets `use_rag: true` and `use_constraints: false`; your new configuration
definitions describe PERSONALIZED as including "constraints" and leave
retrieval conditional on "the existing configuration design." Both
documents above now state this tension explicitly rather than picking a
side -- no config file or `docs/experiment_protocol.md` was modified. (2)
PERSONALIZED_LITE's definition in this stage (no retrieval) differs from
the tentative `use_rag=true` recommendation in the prior gap-analysis
phase; your newest, explicit definition now governs, and the earlier
recommendation is marked superseded in both updated documents.

**Not done, and not to be inferred from this stage:** no candidate
generation, hard-constraint logic, financial scoring, retrieval
integration, personalization integration, or explanation generation exists
anywhere; `src/agents/rag.py`, `personalized.py`, and `full_copilot.py`
remain unmodified 1-line `build_stub_output(...)` calls; no new
configuration or agent file was run against any scenario; no frozen
artifact was touched. `python -m pytest -q`: **250 passed, 1 skipped** (up
from 230 passed — the 20 new Stage A tests, zero regressions).

---

**Stage: Stage B -- constraint and candidate pipeline (current stage,
implemented, scoped exactly as specified).** You resolved the
PERSONALIZED/FULL_COPILOT constraint-boundary question Stage A had flagged
rather than silently decided: the existing, frozen `configs/
personalized.yaml` and `docs/experiment_protocol.md` stay unchanged
(`use_constraints: false` for PERSONALIZED); PERSONALIZED gets structured
profile context, candidate generation, deterministic financial tools, and
candidate scoring/ranking; the experimental hard-constraint module is
FULL_COPILOT-only; both configurations retain universal software-validity
checks (schema validation, invalid numerical values, malformed candidates,
invalid units, calculation-error handling), which are explicitly not the
experimental hard-constraint module.

**Created:** `src/decision_engine/candidates.py` (thin catalogue wrapper);
`src/decision_engine/scoring.py` (original per-candidate scoring for all
23 copilot candidates across the 5 scenario types -- independently
formulated, not copied from the oracle; never itself judges feasibility);
`src/decision_engine/validity.py` (the universal checks -- candidate_id
catalogue membership, and `CopilotCandidateContext`'s unconstrained
monetary fields; `CandidateEvaluation`'s own schema already rejects
out-of-range/non-finite scores at construction, so that part of
"calculation-error handling" is enforced by the frozen schema itself, not
duplicated here); `src/decision_engine/hard_constraints.py` (the
experimental module -- 15 rules across 5 scenario types, prefixed `CP_` to
stay visually distinct from the oracle's `D_HC1`-style IDs; has no
built-in awareness of `ConfigurationName` at all, so activation is
entirely the caller's choice, never this module's own); `src/
decision_engine/ranking.py` (lexicographic ranking + abstention, mirroring
`src/decision/ranking.py`'s documented pattern, not its code); `src/
decision_engine/tools/` (`cash_flow.py`, `liquidity.py`,
`debt_to_income.py`, `retirement_projection.py` -- deterministic
arithmetic primitives scoring.py depends on). 55 new tests across 4 files
(`test_decision_engine_tools.py`, `test_decision_engine_scoring.py`,
`test_decision_engine_constraints.py`, `test_decision_engine_ranking.py`),
each exercising real sensitivity to profile fields or real rejection
behavior, not bare instantiation.

**Updated:** `docs/full_copilot_implementation_spec.md` (new §4.0 recording
the constraint-boundary resolution; §4.1-§4.4 reconciled with the
as-implemented modules and signatures; §6's footnote marking the
PERSONALIZED `use_constraints` tension resolved) and `docs/
implementation_completion_gap_analysis.md` (§4's configuration-matrix row
for PERSONALIZED updated; §14's Stage B entry marked implemented, with a
Stage D note clarifying that Stage B's scoring already reads `User`
fields directly -- Stage D formalizes and tests which fields matter, it
does not introduce profile data to scoring for the first time; §16's
constraints-tension risk marked resolved).

**Verification:** `python -m pytest -q`: **291 passed, 1 skipped** (up
from 250 — the 41 new Stage B tests, zero regressions). Directly exercised against the
real 1000-user synthetic population across all 5 scenario types (5,000
cases): every case either decides or reaches an explicit abstention reason
-- never neither; with the experimental hard-constraint module enabled
(the FULL_COPILOT path), 0 of 5,000 cases abstained, while that module
demonstrably rejected 190-1,232 candidates per scenario type across the
population (not a no-op).

**Not done, and not to be inferred from this stage:** `src/agents/
rag.py`, `personalized.py`, and `full_copilot.py` are still unmodified
1-line `build_stub_output(...)` calls -- nothing in Stage B is wired into
any agent yet (that is Stage G). No retrieval (Stage C) or formal
profile-field-extraction/sensitivity-testing layer (Stage D) exists. No
confidence/abstention-composition logic (Stage E) or explanation/audit
generation (Stage F) exists. No new configuration or agent file was run
against any scenario; no frozen artifact (`data/synthetic/*`,
`src/decision/*.py`, `results/raw/baseline/*`,
`results/experiments/baseline_pilot/*`, `docs/pilot_protocol.md`,
`src/agents/baseline.py`, `configs/personalized.yaml`,
`docs/experiment_protocol.md`) was touched.

---

**Stage: Stage C -- financial evidence grounding and retrieval
integration (current stage, implemented, scoped exactly as specified).**
An implementation and technical-verification stage, not a new
experimental evaluation stage: the RAG and FULL_COPILOT agents were not
wired in this stage (that is explicitly Stage G's job), and no new
retrieval-relevance evaluation was performed beyond the existing,
already-passing 5-query manually-reviewed set in
`tests/test_retrieval_bm25.py`.

**Created:** `src/retrieval/evidence.py` (`RetrievedEvidence`,
`EvidenceBundle`, `RetrievalStatus` -- four mutually-exclusive statuses,
SUCCESS/NO_RESULTS/UNAVAILABLE/FAILURE, enforced by a model validator
mirroring Stage A's `DecisionStatus` pattern); `src/retrieval/
provenance.py` (hand-verified per-document metadata transcribed from
`docs/dataset_cards/financial_corpus.md`'s existing content audit --
every document's `licence_status` stays `"unverified"`, carried forward
unchanged, never upgraded to "licensed"; deterministic corpus
fingerprinting via SHA-256 over sorted `(doc_id, source_sha256)` pairs);
`src/retrieval/validation.py` (cross-field/cross-record integrity checks:
document/chunk consistency, duplicate evidence IDs, rank sequencing,
score ordering, fingerprint presence); `src/retrieval/adapter.py`
(`RetrievalAdapter` -- the one stable entry point for a future agent,
wraps the existing, **unmodified** `BM25Index`/`corpus.py`, caches the
index per instance, never raises for an expected failure mode: empty
query / invalid top_k -> `FAILURE`, missing or empty corpus ->
`UNAVAILABLE`, cached so it isn't retried every call). 39 new tests
across 3 files (`test_retrieval_evidence_contract.py`,
`test_retrieval_adapter.py`, `test_retrieval_independence.py`), the
latter two against the real BM25 index and the real 5-document corpus on
disk, not mocks. Full specification: `docs/retrieval_integration_spec.md`.

**Updated:** `docs/full_copilot_implementation_spec.md` (§1's package
layout corrected -- a duplicate `tools/` listing removed, `src/retrieval/`
added; §4.5's `GroundingIndex` sketch marked superseded by the actual
`RetrievalAdapter`, relocated out of `src/decision_engine/` to keep
retrieval decoupled, per the user's explicit Stage C requirement; the
pipeline-flow sketch's grounding call-site updated) and `docs/
implementation_completion_gap_analysis.md` (§2's retrieval inventory row
updated; §14's Stage C entry marked implemented, with its originally-
sketched objective -- "wire into an agent execution path" -- corrected to
match what the user's actual Stage C instructions asked for: a standalone
subsystem, agent wiring explicitly deferred to Stage G).

**Verification:** `python -m pytest -q`: **330 passed, 1 skipped** (up
from 291 -- the 39 new Stage C tests, zero regressions). Confirmed by AST
(`tests/test_retrieval_independence.py`) that `src/retrieval/` imports
nothing from `src.decision`, `src.decision_engine`, or `src.agents`.
Confirmed the retrieval/evidence contract exposes no decision,
recommendation, or ranking-of-candidates field anywhere
(`test_retrieval_subsystem_exposes_no_decision_or_recommendation_fields`).
`data/external/financial_corpus/` (raw PDFs, the existing `chunks.json`/
`corpus_manifest.json`) was not modified, re-extracted, or regenerated;
`src/retrieval/corpus.py` and `bm25_index.py` are byte-for-byte unchanged.

**Not done, and not to be inferred from this stage:** `src/agents/
rag.py` and `full_copilot.py` remain unmodified 1-line
`build_stub_output(...)` calls -- nothing in Stage C is wired into any
agent. No new retrieval algorithm, embedding, vector database, or
cross-encoder was added. No personalization-field extraction (Stage D),
confidence/abstention composition (Stage E), or explanation/audit
generation (Stage F) exists. No new model experiment was run; no frozen
artifact was touched.

---

**Stage: Stage D -- structured personalization and profile context
subsystem (current stage, implemented, scoped exactly as specified).**
An implementation-only stage: no agent was wired (that remains later),
and PERSONALIZED_LITE's configuration/protocol was neither created nor
modified.

**Pre-implementation audit finding:** the synthetic `User` schema
(`docs/data_dictionary.md`) has **no optional scalar fields and no
missing-value sentinel** -- every field in every record of the real
1000-user dataset is fully populated and already passes every validation
rule by construction (`simulations/generate_users.py`). "Missing value"
handling in this stage therefore applies to (a) a raw, less-trusted input
dict a caller might pass to the new validator, and (b) a field
*deliberately excluded* from an assembled context's scope -- never to a
defect in the existing frozen dataset. `src/personalization/__init__.py`
was the designated empty placeholder for exactly this work (not a frozen
artifact); it was updated, not "casually refactored."

**Created:** `src/personalization/profile.py` (`validate_profile` --
structured missing/invalid/unknown-field reporting against the frozen
`User` schema, never imputing a value, never raising for malformed input;
`normalize_profile` -- the one normalization performed, a lossless
deterministic reordering of `loans`/`financial_goals` so two profiles
with the same data in a different list order serialize/hash identically;
`profile_fingerprint`); `src/personalization/features.py`
(`compute_features` -- reuses `src.decision_engine.tools.*` directly for
every derived feature, net cash flow/savings rate/expense ratio/emergency
fund coverage/liquidity headroom/debt metrics/retirement on-track ratio,
rather than reimplementing any formula a second time; a feature excluded
from scope is reported `None` with a named reason in `.unavailable`, never
fabricated); `src/personalization/context.py` (`ProfileFieldScope` --
a validated subset of the profile's own fields; `PersonalizationContext`
-- `included_profile_fields`/`excluded_profile_fields` always exactly
partition the full field set, enforced by a validator;
`assemble_profile_context` -- deterministic, never reads a file itself).
48 new tests across 4 files, exercised against real `User` fixtures and
the real 1000-user synthetic population, not only hand-built cases.

**Updated:** `docs/full_copilot_implementation_spec.md` (§1's package
layout corrected to add `src/personalization/`; §4.6's original
scenario-keyed `ProfileInputs` sketch marked superseded by the broader
subsystem actually requested and relocated out of `src/decision_engine/`;
the pipeline-flow sketch's personalization call-site updated) and `docs/
implementation_completion_gap_analysis.md` (§2's placeholder-packages row
split to show `src/personalization/` as implemented; §14's Stage D entry
rewritten to match the actually-broader scope, explicitly noting what the
original, narrower sketch assumed that the user's real instructions did
not ask for).

**Verification:** `python -m pytest -q`: **378 passed, 1 skipped** (up
from 330 -- the 48 new Stage D tests, zero regressions). Confirmed by AST
(`tests/test_personalization_independence.py`) that `src/personalization/`
imports nothing from `src.decision`, `src.retrieval`, or `src.agents`, and
that its one permitted cross-package import reaches only
`src.decision_engine.tools` (never `scoring.py`/`ranking.py`/
`hard_constraints.py`). Confirmed that assembling a context for a user
does not affect that same user's independent `src.decision_engine.
scoring` output. Confirmed every one of the 1000 real synthetic profiles
validates and assembles deterministically, with zero `unavailable`
features under full scope.

**Not done, and not to be inferred from this stage:** `src/agents/
personalized.py` and `full_copilot.py` remain unmodified 1-line
`build_stub_output(...)` calls. `configs/personalized_lite.yaml` was not
created; `ConfigurationName` was not extended; `configs/personalized.yaml`
and `docs/experiment_protocol.md` were not touched. No scenario-keyed
field-selection layer exists (flagged as a limitation, not added
speculatively). No confidence/abstention composition (Stage E) or
explanation/audit generation (Stage F) exists. No new model experiment
was run; no frozen artifact was touched.

---

*All findings in Sections 1-16 above were produced by direct inspection on 2026-11-21: `git log`/`git status`/`git diff`; `README.md`; `docs/*.md`; `docs/dataset_cards/*.md`; `src/models/experiment.py`; `src/agents/*.py`; `src/retrieval/*.py`; `src/decision/*.py`; `configs/*.yaml`; `data/synthetic/*.json`; `data/external/financial_corpus/`; `data/external/home_credit/`; `experiments/*.py`; `results/raw/`; and `python -m pytest` run directly. Section 16 was added 2026-11-27 after a separate, explicitly-scoped manifest repair, pilot-protocol write-up, and the first real baseline pilot execution. Section 17 was added 2026-11-27 after the independent Part 2 evaluation described above; see `docs/baseline_pilot_evaluation_report.md` for full detail. Section 18 was added 2026-11-27 after the Part 3 manuscript/figures/tables/bibliography/DOCX production described above. Section 19 was added 2026-11-28 after the research-integrity audit and the implementation-completion gap analysis/roadmap described above -- both read-only/planning stages. Sections 20-21 (Stage A/B), 22 (Stage C), and 23 (Stage D) were added 2026-11-28 after the corresponding implementation stages described above. No file other than this one was modified by writing Sections 16-23 themselves.*

---

## 24. Update (2026-12-11): paper-revision audit and planning (no implementation, no experiments)

**Stage type:** read-only audit + planning documents in response to reviewer feedback (`Urop paper_Comments_Saalini.docx`; the `.txt` file named in the task was not found on disk). **Historical results are unchanged.** Nothing in Sections 1-23 is altered by this entry.

**Created:** `docs/paper_revision/reviewer_comment_evidence_matrix.md`, `implementation_and_experiment_roadmap.md`, `novelty_and_literature_plan.md`, `revised_manuscript_outline.md`, `figure_table_plan.md`, `research_integrity_and_claims_checklist.md`.

**Verified state:** Stages A-D present and tested (`python -m pytest -q`: **378 passed, 1 skipped**, unchanged). **Stage E (confidence/abstention) is not implemented.** Stages F-G not implemented; RAG/PERSONALIZED/FULL_COPILOT remain stubs; PERSONALIZED_LITE has no enum member/config/module.

**New audit findings (detail in the evidence matrix):** F-1 manuscript Table 2 attributes a 0.4/0.3/0.2/0.1 weighted-sum confidence to the oracle, which computes none (ranking is lexicographic); F-2 retained retirement document is a competition-style template, contradicting the manuscript's exclusion statement; F-3 copilot `CP_` constraints reproduce oracle thresholds (circularity risk for D1); F-4 FULL_COPILOT has always-feasible fallbacks, 0/5,000 constraint abstentions, and `maintain_cash` is unmapped in the bridge; F-5 `suitability_score` documented as "1 = suitable" but minimized as risk; F-6 further near-unreachable oracle candidates; F-7 ~766/1,000 DEBT questions omit the savings figure (heuristic); F-8 all Stage A-D files and historical pilot outputs are untracked in git. Literacy adjustment: 68/70 MODERATE/GROWTH oracle decisions go to non-medium-literacy users; setting it to 0 changes 69/1,000 investment decisions (in-memory check; frozen files not modified).

**Not done:** no code, config, prompt, dataset, corpus, or manuscript change; no LLM call; no new run ID; no commit or push. A SHA-256 snapshot of 168 frozen files taken before the audit was re-verified after it: **all unchanged**; `git diff` identical to the pre-audit state.

---

## 25. Update (2026-12-12): Stage I, Task 3 -- genuine RAG/evidence grounding

**Stage type:** implementation + tests + docs, addressing the H1 critical
gap (`docs/paper_revision/audits/critical_research_gaps.md`): "Retrieval
is an availability gate only... the explanation/faithfulness layer is
architecturally guaranteed to reject any claim that evidence influenced a
decision." Both halves of that gap are now addressed, within an explicit
boundary: scoring, constraints and ranking still take no evidence by
design (unchanged, and not the goal of this stage).

**Created:** `src/retrieval/grounding.py` (new, additive module --
`EvidenceStatus`, `GroundingOutcome`, `assess_bundle`, `detect_contradiction`;
never imports or modifies the frozen `src/retrieval/{evidence,adapter,
corpus,bm25_index,provenance,validation}.py`); `src/evaluation/
retrieval_metrics.py` (precision@K, recall@K, MRR, nDCG, generic);
`experiments/retrieval_relevance_evaluation.py` (the one real, n=5,
hand-verified retrieval evaluation this project has); 6 new test files
(`test_retrieval_grounding.py`, `test_grounding_integration.py`,
`test_retrieval_metrics.py`, `test_retrieval_evaluation.py`, plus 2 new
docs -- see below); `docs/paper_revision/stage_i/
{evidence_grounding_architecture_spec, corpus_quality_report,
retrieval_evaluation_framework}.md` and
`retrieval_relevance_annotation_template.csv`.

**Modified (none frozen -- all independently verified against both
integrity manifests before and after):** `src/pipeline/copilot.py`
(computes a grounding assessment per run; `decide()`'s call site now
passes `evidence_references`); `src/audit/log.py` and `src/agents/
result.py` (widened `evidence_role` literal: `"availability_gate_only"`
-> also `"grounding_assessed"`; new `grounding` field); `src/explanation/
{claims,generate}.py` (4 new claim predicates; `evidence_supports` is now
genuinely generated, not permanently dead code); `src/evaluation/
faithfulness.py` (4 new verification checks; `_evidence_supports` now
does real verification instead of a hard-coded `CONTRADICTED`;
`omissions()` extended); `src/agents/rag.py` (a passive `grounding`
diagnostic attached to the result -- the prompt and model call are
byte-for-byte unchanged); `docs/{configuration_spec,
end_to_end_integration_spec, experiment_protocol_v2,
explanation_faithfulness_spec}.md` (stale "always availability-gate-only"
language corrected; historical decision records in those files were
appended to, not rewritten).

**The one real design correction made mid-stage** (documented in full in
`evidence_grounding_architecture_spec.md` section 2): an initial version
made the `EVIDENCE_UNAVAILABLE` abstention gate depend on topical
relevance, not just retrieval success. That broke ~90 existing tests and,
more importantly, violated the task's own "irrelevant evidence must not
influence decisions" requirement -- an off-topic retrieval would have
newly caused abstentions it didn't before. Reverted: the gate is governed
only by `RetrievalStatus` (unchanged); grounding governs only
`evidence_references` and the explanation.

**Verification:** `python -m pytest -q`: **1008 passed, 1 skipped** (up
from 992 before this stage; 16 new tests, zero regressions, zero
pre-existing tests weakened -- each updated assertion reflects a real,
intentional behavior change, detailed in the architecture spec). Both
frozen manifests re-verified clean throughout
(`historical_frozen.sha256`: 168/168; `stage_ad_and_support.sha256`:
65/65).

**Not done, and not to be inferred from this stage:** no change to which
candidate any configuration selects, ever, based on evidence content; no
new corpus version, stemming fix, or licence verification (proposed, not
executed, in `corpus_quality_report.md`); no large-scale human
relevance-annotation study (template prepared, not run); no change to
`src/agents/rag.py`'s prompt or model call; no new LLM call; no benchmark
execution; no commit or push.

---

## 26. Update (2026-12-12): Stage I, Task 3C -- rule/premise-level evidence
grounding and contradiction-aware abstention

**Stage type:** implementation + tests + docs, closing the one gap
`docs/paper_revision/stage_i/evidence_grounding_closure_audit.md` flagged
as open: contradictory evidence about a required financial premise did
not itself trigger abstention. Scoring, constraints and ranking still take
no evidence (unchanged; not the goal). Abstention is the only new lever.

**Created:** a new "rule/premise-level" section appended to `src/
retrieval/grounding.py` (`PremiseStatus`, `EvidencePremise`, `PREMISES`,
`PremiseAssessment`, `assess_premise` -- never imports
`src.decision_engine`, per `tests/test_retrieval_independence.py`, which
this stage's first draft briefly violated and then fixed); `tests/
test_premise_grounding.py` (22 tests); `docs/paper_revision/stage_i/
evidence_premise_grounding.md` (the empirical, real-corpus-text survey
behind which one scenario type is enabled, and why the other four are
not).

**Modified (none frozen):** `src/decision_engine/abstention.py` (new
`decide()` params `premise_contradicted`/`premise_detail`/
`candidate_contexts`; a new step 4b; reuses the existing
`AbstentionReason.OTHER` + `abstention_detail` pattern -- no enum change,
`src/models/response.py` untouched); `src/pipeline/copilot.py` (computes
the premise assessment and the caller-side `assumed_value_pct` lookup --
kept out of `grounding.py` specifically to preserve the retrieval/
decision_engine independence boundary; populates
`CopilotCandidateContext.evidence_references` for the one scenario type
with a registered premise); `src/audit/log.py` (new `premise_assessment`
field); `src/explanation/{claims,generate}.py` (2 new claim predicates,
string-literal-only per the existing no-`src.retrieval`-import rule);
`src/evaluation/faithfulness.py` (2 new verification checks; `omissions()`
extended).

**One self-caught overclaim, corrected before this was reported as done:**
the real `retirement_retirement_planning` document states exactly "7%",
matching the enabled premise's assumed value by direct text inspection --
but that same document is already flagged `UNCONFIRMED_PUBLISHER` (Task
3's own trust check, which takes priority over topical relevance), so a
real `assess_bundle` call never classifies it as relevant evidence. The
premise is therefore **not yet reachable through genuine retrieval**,
only through synthetic fixtures / a monkeypatch -- the same category Task
3 already documented for item-vs-item contradiction. A test
(`test_premise_is_unreachable_through_the_real_retirement_document`) pins
this rather than hiding it, and `PREMISES[RETIREMENT].description` /
`evidence_premise_grounding.md` state it explicitly.

**Verification:** `python -m pytest -q`: **1041 passed, 1 skipped** (up
from 1019 before this stage; 22 new tests, zero regressions). Both frozen
manifests re-verified clean (`historical_frozen.sha256`: 168/168;
`stage_ad_and_support.sha256`: 65/65).

**Not done:** no change to BUDGETING/DEBT_PRIORITIZATION/
INVESTMENT_ALLOCATION/EMERGENCY_FUND behavior (all four surveyed and
explicitly excluded, Section 2 of `evidence_premise_grounding.md`); no
corpus replacement (would be required to make RETIREMENT's premise
reachable on real data); no new LLM call; no benchmark execution; no
commit or push.

## 27. Update (2026-12-12): Stage I, Task 4 -- explanation faithfulness
and mutation testing

**Stage type:** audit + mutation-test suite, no new verifier code. Traced
every `_CHECKS` function in `src/evaluation/faithfulness.py` by hand
against each of the task's 14 claim-coverage categories and 13 required
mutation categories before writing any test. **Finding: no missing
verifier capability.** Every claim predicate already had a corresponding
check; the gap was in test coverage, not implementation -- specifically,
three claim types introduced by Tasks 3/3C (`evidence_untrusted_source`
as a false-positive target, `evidence_contradictory`, and the
`premise_supported`/`premise_contradicted` omission branches of
`omissions()`) had zero mutation-test coverage despite their checks
existing since those tasks.

**Created:** `tests/test_explanation_mutations.py` (8 new tests covering
the 4 previously-untested mutation categories: incorrect interest rate
inside a nested `profile_value` claim, claims of relevance/support from a
real `UNTRUSTED_SOURCE` item, a fabricated `evidence_contradictory` pair,
and omission of an evidence-status/`evidence_supports`/`premise_supported`/
`premise_contradicted` claim); `docs/paper_revision/stage_i/
explanation_faithfulness_mutation_testing.md` (full 14-item claim-coverage
matrix, 13-row mutation catalog citing the exact pre-existing or new test
for each row, and the required separation of software verification from
explanation faithfulness, decision correctness, and empirical benchmark
validation).

**Modified:** `docs/evaluation_protocol.md` (D2 section: mutation-test
coverage note); `docs/explanation_faithfulness_spec.md` (Section 7:
updated test-coverage claim). No change to `src/explanation/*.py` or
`src/evaluation/faithfulness.py` -- all 8 new tests passed on the first
run against the unmodified code.

**Verification:** `python -m pytest -q`: **1049 passed, 1 skipped** (up
from 1041; 8 new tests, zero regressions). Both frozen manifests
re-verified clean (168/168; 65/65).

**Not done:** no empirical D2 measurement (only BASELINE has executed
benchmark data, and BASELINE's free text is not claim-scorable per the
evaluation protocol's own Eligibility note); no LLM judge; no new claim
predicate; no benchmark execution; no commit or push.

## 28. Update (2026-12-12): Stage I, Task 6 -- independent
reference-policy validation and oracle circularity audit

**Stage type:** read-only audit + protocol design, no implementation, no
oracle or benchmark changes. Compared the frozen oracle
(`src/decision/{candidate_evaluator,ranking,candidate_catalogue,
ground_truth}.py`) against the copilot's own decision engine
(`src/decision_engine/{scoring,hard_constraints}.py`) constant-by-constant.

**Key finding (circularity):** of 11 directly comparable scoring
constants/predicates, 9 are byte-identical between the oracle and the
copilot engine (`HEALTHY_SAVINGS_RATE`, `MAX_PLAUSIBLE_SAVINGS_RATE`,
`EXPENSE_RATIO_CONCERN_THRESHOLD`/`_SPAN`, `HIGH_APR_CEILING`,
`GROWTH_REALIZATION_HORIZON_YEARS`, `RETIREMENT_AGE_RISK_FLOOR`/`_SPAN`,
`RETIREMENT_HORIZON_EXTENSION_YEARS`, `ASSUMED_ANNUAL_RETURN`, and the
`MIN_ACTIONABLE_AMOUNT=1000.0` floor inlined in `hard_constraints.py`).
Confirmed the oracle's ranking is lexicographic (`ranking.py::_sort_key`,
a strict 5-tuple priority order), not a weighted-confidence system --
the copilot engine's `_total_score` composite is reporting-only and never
used for ranking either.

**Key finding (literacy adjustment):** independently re-executed the
pre-existing zero-adjustment counterfactual for `LITERACY_EQUITY_ADJUSTMENT
= {LOW:-0.07, MEDIUM:0.0, HIGH:0.07}` directly against the live oracle
code (not trusted from the existing JSON alone) and reproduced the
pre-existing result exactly: 69/1000 INVESTMENT_ALLOCATION scenarios
change (28 high-literacy, 41 low-literacy). Confirmed this adjustment
exists only in the oracle -- `financial_literacy` is never read anywhere
in `src/decision_engine/`.

**Created:** `docs/paper_revision/stage_i/
reference_policy_validation_and_circularity_audit.md` -- all 9 required
deliverables: reference-policy specification with exact file:line
citations, oracle-engine overlap matrix, circularity analysis, literacy
adjustment audit, financial-policy source/assumption assessment (5
specific unsourced claims identified), an independent expert-validation
protocol with annotation template (design only -- no expert contacted),
a sensitivity-analysis design distinguishing the already-executed
one-at-a-time constants from untested ones (risk-tolerance base values,
remaining hard-constraint thresholds, multi-parameter interactions), and
a readiness classification.

**Readiness classification: CONDITIONALLY READY** -- internally
consistent, deterministic, and already self-disclosed as not
empirically derived (manuscript `06b_reference_policy.tex:98`), but not
READY outright pending (a) an explicit circularity caveat attached to any
D1 "decision agreement" reporting, and (b) a recorded decision on whether
the 5 unsourced constants need citation research before the results
section. Not NOT READY, since the circularity concern affects claims of
*absolute* financial correctness, not the *internal validity* of the
five-way relative comparison needed for RQ1.

**Verification:** both frozen manifests re-verified clean (168/168;
65/65). No oracle, historical ground-truth, or frozen file modified. No
model inference. No benchmark execution. No commit or push.

## 29. Update (2026-12-13): Stage I, Task 7B -- pre-benchmark evaluation
contract closure (D1 for all five configurations; information-sufficiency
stratification implemented)

**Stage type:** targeted implementation closing two gaps Task 7's audit
identified (`docs/paper_revision/stage_i/
five_configuration_integration_readiness.md` section 4/6): PERSONALIZED_LITE
had no documented D1 classification path, and Task 5B's pre-registered
information-sufficiency stratification had zero code implementation.

**Part A -- D1 for all five configurations.** `src/evaluation/metrics.py`:
added `FREE_TEXT_CONFIGURATIONS = {"baseline", "rag", "personalized_lite"}`,
a `configuration` field on `ScenarioOutcome`, an explicit guard in
`score_scenario`/`score_all` that raises if asked to score a
PERSONALIZED/FULL_COPILOT record (directing the caller to
`src.evaluation.copilot_outcomes` instead -- this closes a real silent-
misuse risk: a deterministic engine's `candidate_id` string, e.g.
`REDUCE_EXPENSES_FIRST`, would otherwise spuriously keyword-match
`decision_classifier`'s own BUDGETING groups), and a cross-configuration
pooling guard in `overall_metrics`. Backward compatibility preserved
exactly: no new required argument, `configuration` defaults to the
record's own `execution_metadata` or `"baseline"` when neither is given, and
the 35-scenario official BASELINE pilot run reproduces identical outcomes.
`src/evaluation/decision_classifier.py` -- docstring only, no behavior
change, clarifying it already applies to all three free-text
configurations.

**Part B -- information-sufficiency stratification.** New module
`src/evaluation/information_sufficiency.py`, implementing Task 5B section
4's pre-registered rule verbatim: scenario-TYPE-level classification
(`sufficient`/`insufficient`) for BASELINE and RAG only, using the fixed
10% materiality threshold against Task 5B section 2's already-measured
counterfactual-perturbation rates (not recomputed here). PERSONALIZED_LITE/
PERSONALIZED/FULL_COPILOT are never stratified (`not_applicable:
<configuration>_not_stratified`). `classify_all()` takes
`benchmark["scenarios"]` and returns a dict keyed by `scenario_id`,
directly joinable to either D1 outcome type.

**Tests:** 13 new tests in `tests/test_evaluation_pilot.py` (all 5
configurations, abstentions, errors, unclassifiable text, the pooling
guard, and historical-compatibility reproduction); 23 new tests in new
`tests/test_information_sufficiency.py` (boundary behavior at exactly the
10% threshold, every scenario type, reproducibility, no scenario/model/
reference leakage into the classification, and a cross-module join test
spanning all five configurations). Full suite: **1085 passed, 1 skipped**
(up from 1049; zero regressions).

**Integrity finding, corrected within this task:** `src/evaluation/
metrics.py`, `src/evaluation/decision_classifier.py` and `tests/
test_evaluation_pilot.py` are covered by the `stage_ad_and_support.sha256`
manifest, whose own rule permits changes "through an authorized stage
(record the change)." This IS such a stage -- the user's task explicitly
directed these changes. Updated both `stage_ad_and_support.sha256` (3
hashes) and `docs/paper_revision/integrity/MANIFEST.md` (byte counts,
hashes, and a new "Recorded changes" section naming the old and new values
for each file) accordingly. Re-verified clean: 65/65 (this manifest),
168/168 (`historical_frozen.sha256`, untouched).

**Documentation:** `docs/evaluation_protocol.md` -- two amendments added
(D1's two parallel scoring paths now documented; the new stratification
module referenced). Full audit, design rationale, and historical-
compatibility report: `docs/paper_revision/stage_i/
pre_benchmark_evaluation_contract_closure.md`.

**Not done / remaining:** no main benchmark execution; no new model
inference; no prompt changes; PERSONALIZED_LITE's D1 classification path
is now available but has never been exercised against real executed data,
since PERSONALIZED_LITE has none yet; the stratification's own materiality
rates remain Task 5B's one-at-a-time counterfactual measurement, not
re-validated here. No commit or push.
