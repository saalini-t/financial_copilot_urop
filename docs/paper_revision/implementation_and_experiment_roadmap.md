# Implementation and Experiment Roadmap (Paper Revision)

> **Status update (2026-12-11).** Stages E, F, F2 and G are **implemented and
> software-tested**. All five configurations are wired (`docs/configuration_spec.md`);
> only BASELINE has ever been run on benchmark scenarios (the historical pilot).
> PERSONALIZED retrieval is resolved as on. Retrieval is an availability safeguard,
> not decision grounding (in RAG it is model input, with unmeasured effect).
> Explanation faithfulness is **not empirically validated**; free-text outputs need
> a separately validated evaluation method. Software tests are not financial
> validation. Text below that predates this note is kept as the historical record.


**Prepared:** 2026-12-11. **Status:** plan only. Nothing in this document has been implemented or run as part of this task.
**Baseline state:** `main` @ `e2b35cd` plus untracked Stage A–D work. Test suite 378 passed / 1 skipped (2026-12-11).
**Companion documents:** `reviewer_comment_evidence_matrix.md` (findings F-1 to F-9 are referenced here), `research_integrity_and_claims_checklist.md`.

---

## 1. Verified starting point

| Stage | Reported | Verified 2026-12-11 |
|---|---|---|
| A: contracts, bridge | Implemented | Yes. `src/decision_engine/contracts.py`, `src/evaluation/candidate_bridge.py` (17/23 mapped, 6 unmapped), AST isolation tests pass |
| B: tools, scoring, constraints, ranking | Implemented | Yes. 15 `CP_` rules; stress test on 5,000 cases reproduces "0 abstentions with constraints on" (F-4) |
| C: retrieval contracts, provenance, adapter | Implemented | Yes. Corpus unchanged (5 docs / 60 chunks; manifest SHA-256s unchanged), licences `unverified` |
| D: personalization | Implemented | Yes. `profile.py`, `features.py`, `context.py`; 1,000/1,000 profiles validate |
| **E: abstention** | Prompt prepared only | **Implemented 2026-12-11** (confidence disabled: no calibrated method) |
| F2 (was F): explanation/governance | — | **Complete 2026-12-11** (software-tested; not empirically evaluated) |
| G: agent integration | — | **Implemented 2026-12-11** (five configurations; none run on the benchmark) |

## 2. Decisions required before Stage G/J (author decisions, not defaults)

| ID | Decision | Options | Recommendation |
|---|---|---|---|
| D-1 | PERSONALIZED retrieval | Frozen `configs/personalized.yaml` says `use_rag: true`. Spec §6 table said `false**` | **RESOLVED 2026-12-11:** on, per the frozen YAML, as an availability gate only. `docs/configuration_spec.md` section 3. The ladder is therefore not one-block-at-a-time (section 2 there). |
| D-2 | Always-feasible fallbacks (F-4) | (i) leave as decisions, unmapped; (ii) treat `maintain_cash`-type fallbacks as non-action ≈ abstention in evaluation; (iii) remove fallbacks in a versioned copilot catalogue v1.1 | **APPROVED 2026-12-11:** (ii) as the primary evaluation rule, plus Stage E constraint-based abstention when every *substantive* candidate is infeasible; (i) as a sensitivity view. Definitions: `docs/full_copilot_implementation_spec.md` section 8. |
| D-3 | LLM role in PERSONALIZED / FULL_COPILOT | Spec §5: LLM for intent (call 1), framing (call 2), explanation rendering (call 3) | Keep intent classification **logged, never authoritative** (scenario_type is given). Make rendering optional, so a deterministic-only explanation can be compared with an LLM-rendered one. |
| D-4 | Circularity (F-3) | Accept and disclose, or diversify copilot rules | Accept and disclose. Make expert review and perturbation tests the quality evidence, not D1 agreement. |
| D-5 | Token-enforced BASELINE prompt | New `baseline-v2` as an additional arm | Yes, as an extra arm under a new run ID. `baseline-v1` remains the official BASELINE. |
| D-6 | Primary model and repeat policy | qwen2.5:3b only, or add one larger local model | qwen2.5:3b as primary for continuity, plus one larger open model as a secondary arm if hardware allows (pre-declared). |

---

## Stage E: Confidence and abstention

> **Update 2026-12-11:** `docs/full_copilot_implementation_spec.md` section 8 is now the authoritative Stage E specification. Where the table below differs (check order, edits to `src/decision_engine/__init__.py`, a separate `docs/confidence_abstention_spec.md`), section 8 applies. `__init__.py` is covered by the integrity manifest and is not edited.

| Field | Content |
|---|---|
| Objective | Compose deterministic confidence and a typed abstention decision from ranking, profile validation, retrieval status and input validity. |
| Existing | `DecisionStatus` + validator; `RankingAbstentionReason`; `RetrievalStatus`; `validate_profile` reports; frozen `AbstentionReason` (7 tokens); `Confidence` model (available/value/method/reason). |
| Missing | `src/decision_engine/confidence.py` (e.g. a margin between the top two feasible candidates on the lexicographic leading component, normalised; plus `total_score` margin as a secondary; `available=False` with a reason when < 2 feasible candidates). `src/decision_engine/abstention.py` (a precedence-ordered decision: INVALID_INPUT > MISSING_INFORMATION > NO_FEASIBLE_CANDIDATE / CONSTRAINT_BASED > RETRIEVAL_INSUFFICIENT (if the configuration requires evidence) > LOW_CONFIDENCE (pre-registered threshold) > DECISION). D-2 implementation. Config keys for thresholds in **new** config files. |
| Files likely to change | New: `src/decision_engine/confidence.py`, `abstention.py`, tests. Edit: `src/decision_engine/__init__.py` (exports). |
| New tests | One test per abstention branch; precedence tests (e.g. invalid input beats low confidence); an ERROR is never an abstention; threshold monotonicity; determinism; an AST test that no oracle import exists; population stress test (counts per reason on 5,000; software check only). |
| Acceptance | Every branch reachable in tests. Abstention reason is always a member of the taxonomy. On the 25 oracle-abstention users, the copilot outcome under D-2 is documented. The threshold is fixed in config **before** any Stage J inference. |
| Required data | Frozen users/scenarios (read-only). |
| Outputs | Code, tests, `docs/confidence_abstention_spec.md`. No experimental results. |
| Dependencies | B, C, D; decision D-2. |
| Frozen-artefact risk | Low. Must not edit `src/models/response.py::AbstentionReason`. If new tokens are needed, add a copilot-side enum and map to the frozen tokens at the `ExperimentOutput` boundary. |
| Completion evidence | Passing tests; a stress-test count table labelled "software check". |

## Stage F: End-to-end integration

> **Added 2026-12-11. Implemented.** One deterministic pipeline from raw input to audit record, FULL_COPILOT path only. Specification, boundaries, error paths and limitations: `docs/end_to_end_integration_spec.md`.

## Stage F2: Explanation and governance — COMPLETE

> Implemented as `docs/explanation_faithfulness_spec.md`, which supersedes the plan in this table.

> **Stage naming (2026-12-11):** Stage F is now end-to-end integration (`docs/end_to_end_integration_spec.md`). Explanation and governance, formerly Stage F, is **Stage F2**. Stage G onward is unchanged. The `AuditArtifact` assembly in row (1) below is superseded by `CopilotAuditRecord`.

| Field | Content |
|---|---|
| Objective | Build an audit artefact from the actual decision pipeline. Generate an explanation from that artefact. Validate every explanation claim against it. Persist an auditable record. |
| Existing | Schemas: `AuditArtifact`, `CommunicationArtifact`, `NumericalClaim(source_field)`, `ConstraintRecord`, `ToolTraceEntry`, `Evidence`; `CopilotDecisionArtifact`; spec §4.8–4.10. |
| Missing | (1) `src/audit/assemble.py`: pure assembly from pipeline outputs, round-trip tested. (2) `src/audit/log.py`: persist to `results/audit/<run_id>/<experiment_id>.json`. (3) `src/explanation/contract.py`: structured explanation with ten sections (profile fields used; evidence used; tool outputs; constraints evaluated; accepted candidates; rejected candidates + rule IDs; decision/abstention; confidence metadata; assumptions; unavailable information), each item carrying an audit field path. (4) `src/explanation/deterministic.py`: template rendering, no LLM. (5) `src/explanation/llm_render.py`: optional; prompt receives only the serialised audit; output must be JSON claims with `source_field`. (6) `src/evaluation/faithfulness.py`: claim extraction (structured claims directly; rule-based number/entity extraction for free text), plus the validator: resolve the path, compare the value (numeric tolerance declared), check polarity/decision consistency, check that rejected-alternative reasons match `ConstraintRecord`. |
| Files likely to change | New modules above; `src/explanation/__init__.py`, `src/audit/__init__.py` (placeholders → exports). |
| New tests | Round-trip; each of the seven mutation classes (unsupported claim, fabricated evidence ID, wrong figure, omitted binding constraint, misrepresented rejected alternative, contradiction with decision, abstention explanation completeness) is **detected**; a correct explanation passes; no field outside the audit is ever read by the renderer (AST/signature test); the LLM renderer is mocked in unit tests. |
| Acceptance | Deterministic explanations: 100% claim support (structural). Validator: every seeded mutation class detected in tests. Abstention explanations name the reason and the unavailable fields. |
| Required data | None beyond pipeline outputs. |
| Outputs | Code, tests, `docs/explanation_governance_spec.md`. |
| Dependencies | E. |
| Frozen-artefact risk | Low. New `results/audit/` root. |
| Completion evidence | Tests; one rendered example artefact from a unit fixture (not a benchmark result). |

## Stage G: Agent integration (five configurations) — IMPLEMENTED

> See `docs/configuration_spec.md`, which supersedes the plan in this table.

| Field | Content |
|---|---|
| Objective | Wire the five configurations exactly to their approved boundaries. |
| Existing | `ExperimentInput`/`ExperimentOutput` contract and signature-level isolation (`tests/test_experiment_contracts.py`); orchestrator; BASELINE agent; stubs. |
| Missing | `ConfigurationName.PERSONALIZED_LITE`, **or** a parallel copilot enum if extending the frozen enum is deemed a frozen change (decide; recommended: add the member, because the enum lives in `src/models/experiment.py`, which is not on the frozen list, but record it). `configs/personalized_lite.yaml`. Agent bodies for RAG (retrieval → evidence-injected prompt `rag-v1` → JSON output with citations), PERSONALIZED_LITE (profile-context prompt, free text), PERSONALIZED (D-1), FULL_COPILOT (spec §5 pipeline). Output-to-catalogue contract for catalogue configurations (constrained JSON enum). Prompt files with versions. Orchestrator dispatch for the new configuration. |
| Configuration boundaries (must hold) | BASELINE: question only (unchanged). RAG: question + evidence, **no profile parameter**. P_LITE: question + profile context; no retrieval, tools, catalogue or constraints. PERSONALIZED: profile + candidates + tools + scoring/ranking; constraints **off**; retrieval per D-1. FULL_COPILOT: all of the above + retrieval + hard constraints + Stage E + Stage F2. |
| Files likely to change | `src/agents/rag.py`, `personalized.py`, `full_copilot.py` (stub bodies replaced), new `src/agents/personalized_lite.py`, `src/agents/prompts/*_v1.txt`, `src/models/experiment.py` (enum member), `experiments/run_experiment.py` (dispatch), new configs. **Not** `baseline.py`, `configs/baseline.yaml`, `configs/personalized.yaml`. |
| New tests | Signature isolation for P_LITE; module-toggle conformance (each agent calls exactly its permitted subsystems: spy/mocks); no oracle import (AST); deterministic path reproducibility with a mocked LLM; output schema validity; retrieval-failure handling path. |
| Acceptance | Each configuration produces schema-valid, non-placeholder outputs for a smoke scenario set with a mocked LLM. A toggle-conformance table is generated from tests. |
| Dependencies | E, F, decisions D-1, D-3. |
| Frozen-artefact risk | Medium. Touches the orchestrator and enum. Mitigation: verify checksums of every frozen path before and after (checklist §3). |
| Completion evidence | Tests; conformance table. |

## Stage H: End-to-end technical verification

> **2026-12-11:** carried out in the narrower form authorized: a smoke test on
> made-up inputs, saved outside the repository. Items (2) worked trace and (4)
> repeat-run determinism check below were not part of it and remain open.

| Field | Content |
|---|---|
| Objective | Prove the integrated pipeline works with the real local model before any experiment. |
| Work | (1) Smoke run: 5 scenarios × 5 configurations with live qwen2.5:3b under run ID `smoke-<ts>`, outputs in `results/smoke/` (clearly not experimental). (2) An end-to-end worked trace for one scenario (proposal: S003062) for the paper's Comment 2 demonstration. (3) Failure-injection: Ollama down, retrieval UNAVAILABLE, malformed LLM JSON. (4) Determinism check at temperature 0 (repeat ×3). |
| Acceptance | 25/25 schema-valid or correctly typed ERROR. The trace's audit artefact validates and its explanation passes the validator. Failure paths produce typed outcomes. |
| Outputs | `docs/end_to_end_verification_report.md`; smoke outputs **excluded from all results tables**. |
| Dependencies | G. |
| Frozen-artefact risk | Low (new roots). |

## Stage I: Retrieval and evidence evaluation

| Field | Content |
|---|---|
| Objective | Measure retrieval quality and evidence support; build corpus v2. |
| Work | (1) Corpus v2 under `data/external/financial_corpus_v2/`. Candidate sources: NCFE, RBI financial-education pages, SEBI investor-education material, AMFI current investor-awareness material, PFRDA (NPS/APY) material. Each document: publisher, publication date, URL, retrieval date, SHA-256, licence evidence (quote/URL) or `unverified`. The retirement competition template is excluded or caveated (F-2). The AMFI 2008 guide is kept only for non-statistical content, or replaced. (2) Relevance set: ≥ 40 queries (matrix §8.2), pooled top-10, two annotators, κ, adjudication log, frozen before scoring. (3) Metrics: P@{1,3,5}, R@{5,10}, MRR, nDCG@{5,10} (graded); per-query bootstrap 95% CIs; per-type breakdown; v1 vs v2 paired over queries (paired bootstrap or permutation). (4) Evidence-support labels on RAG/FULL outputs (Stage K data): entails / consistent-not-entailed / unsupported-contradicts. |
| Acceptance | v1 fingerprint unchanged. All metrics reproducible by script from frozen judgments. Licence column has no "verified" without evidence. |
| Dependencies | C (code). Evidence-support labelling depends on K. |
| Frozen-artefact risk | Low if v2 is a new path. `src/retrieval/corpus.py` hard-codes `APPROVED_DOCUMENTS`; v2 needs a parameterised document list **without** changing v1 behaviour (default stays v1). |
| Resources | ~2 annotators × 6–10 hours (estimate). |

## Stage J: Protocol, metrics and statistical analysis plan (freeze before inference)

| Field | Content |
|---|---|
| Objective | Pre-register everything that could otherwise be tuned after seeing results. |
| Content | `docs/comparative_protocol_v2.md` + `experiments/comparative_manifest.json`: scenario sets (S1 = historical 35 IDs; S2 = stratified paired subset, e.g. 100 per type = 500, seeded, with an explicit stratum for oracle abstentions and disclosure-gap templates; S3 = all 5,000 if feasible); configurations and toggles; prompts with SHA-256; model name and digest; temperature and repeat policy; run-ID scheme; metric definitions and denominators (§4); D-1 to D-6 resolutions; the SAP (`revised_manuscript_outline.md` §15). |
| Acceptance | Committed (by the user) before Stage K's first non-smoke call. Any later deviation is logged as a protocol amendment. |
| Dependencies | H. |

## Stage K: Comparative experiments

| Field | Content |
|---|---|
| Objective | Run the frozen protocol. |
| Runs | K1: S1 × 5 configurations (+ `baseline-v2` arm), temperature 0, new run IDs. K2: S2 × 5 configurations. K3: repeats (e.g. 5 seeds at temperature 0.7, or the model's stochastic default) on S1 for variability. K4: S003062 three-condition paired study (matrix Comment 7 §7.5), plus the disclosure-covariate analysis across all DEBT scenarios in S2. K5 (optional): S3 and a secondary model. |
| Per-record capture | Raw response; parsed output; prompt hash; model digest; token counts (Ollama `prompt_eval_count`/`eval_count`); latency; retrieval bundle; audit artefact (where applicable); exception (isolated). |
| Evaluation | A separate process, after inference completes (as in the pilot). The oracle is joined only at evaluation. |
| Acceptance | Completion and error counts reported per configuration. Nothing re-run silently. Failures stay in the denominator under the SAP rules. |
| Dependencies | J. |
| Frozen-artefact risk | Low with new roots: `results/experiments/comparative_v2/<run_id>/`. |
| Compute estimate | Pilot: 125.5 s for 35 BASELINE calls (median 3.53 s). FULL_COPILOT makes up to 3 LLM calls. S2 × 5 configurations ≈ 2,500 records, roughly several hours on the same hardware (estimate, not measured). |

## Stage L: Sensitivity analysis and expert validation

**L.1 Reference-policy sensitivity.** Parameterised copy of the oracle (`src/sensitivity/`), never imported by agents. Factors: each constant in `candidate_evaluator.py:28-80`, the literacy adjustment {0, ±0.035, ±0.07, ±0.10}, and ordering rule {lexicographic, weighted-sum with 3 weight vectors}. Outputs: flip rate vs frozen ground truth, per-type candidate reachability, abstention reachability, and **re-scored D1 for each configuration's frozen Stage K outputs** (outputs are re-scored, never regenerated).

**L.2 Dataset sensitivity.** Versioned generator variants (matrix Comment 3 §3.5); oracle-only analyses unless the protocol is amended.

**L.3 Expert review (only if access is obtained).**
- *Experts:* ≥ 3 independent reviewers with recognised credentials (e.g. CFP certification from FPSB India, or a SEBI-registered Investment Adviser, or NISM certification relevant to advice; academic personal-finance faculty as a secondary pool). Declared conflicts of interest. Not project members.
- *Items:* (a) every oracle hard constraint and constant (Likert reasonableness + free text); (b) the literacy adjustment specifically; (c) ~40 scenario cards stratified by type and outcome (including oracle abstentions and disagreement cases from Stage K): expert picks a catalogue action or "abstain / need more info", blind to the oracle and the systems; (d) a subset of FULL_COPILOT explanations rated for correctness, completeness and clarity, with blinding of configuration where possible.
- *Analysis:* inter-expert agreement (Fleiss' κ or Krippendorff's α); expert-majority vs oracle agreement; expert vs each configuration; disagreements tabulated, not resolved by the authors. Conflicts: majority with a recorded minority view; ties recorded as "no consensus".
- *Ethics:* contact the institution's ethics committee to determine whether expert-opinion collection counts as human-subjects research. Obtain informed consent; collect no personal financial data from experts.
- *Integrity:* until sessions occur, the paper states "expert review planned, not conducted".

| Field | Content |
|---|---|
| Dependencies | L.1 needs K outputs for re-scoring; L.3 needs K for disagreement cases. |
| Frozen-artefact risk | L.1 is the highest risk: the oracle must be **copied/parameterised**, with checksums of `src/decision/*.py` and `ground_truth.json` verified after every sensitivity run. |

---

## 3. Dependency order and priority

```
E ──► F ──► G ──► H ──► J ──► K ──► L.1 / L.3
              ▲             │
C ──► I(corpus v2, relevance set) ─┘ (evidence-support labelling after K)
Decisions D-1…D-6 ──► G, J
```

**Priority for a defensible revision:** E, F, G (enable Comments 2, 6, 7) → H → J → K1/K2/K4 → I → L.1 → L.3 (external dependency).
**Minimum viable revision** if time is short: E–H + K1 (35 × 5) + I (relevance set on v1 only) + L.1. Retitle as an "architecture and preliminary comparative evaluation".

## 4. Metric-validity matrix (to be frozen in Stage J)

| Metric | Definition / denominator | BASE | RAG | P_LITE | PERS | FULL | Notes |
|---|---|---|---|---|---|---|---|
| Decision coverage | decisions / scenarios | ✓ | ✓ | ✓ | ✓ | ✓ | |
| Reference agreement (D1) | matches / (decisions mapped unambiguously ∧ oracle decides) | ✓ classifier | ✓ classifier | ✓ classifier | ✓ bridge | ✓ bridge | Report eligible-denominator size; F-3 caveat for PERS/FULL |
| Abstention P / R / F1 (oracle ref.) | standard, oracle-abstain positive | ✓* | ✓* | ✓ | ✓ | ✓ | *Information-asymmetry caveat; prevalence-dependent |
| Abstention P / R (disclosure ref.) | positive = question omits a binding field | ✓ | ✓ | n/a | n/a | n/a | Question-only configurations only |
| False abstention | abstain ∧ oracle decides ∧ information available to the configuration | ✓ disclosure ref. | ✓ | ✓ | ✓ | ✓ | |
| Unsafe decision | decision ∧ (oracle abstains ∨ chosen candidate infeasible per oracle) | ✓ | ✓ | ✓ | ✓ | ✓ | Mapped decisions only; report unmapped separately |
| Constraint-violation rate | infeasible-per-oracle / mapped decisions | ✓ | ✓ | ✓ | ✓ | ✓ | |
| Retrieval P@K, R@K, MRR, nDCG | over the relevance set | — | ✓ (Stage I) | — | per D-1 | ✓ (Stage I) | Not computed per benchmark scenario (no per-scenario relevance labels) |
| Evidence support | supported claims / cited claims | — | ✓ | — | per D-1 | ✓ | Human-labelled sample |
| Personalization sensitivity | appropriate decision changes / profile perturbations | — | — | ✓ | ✓ | ✓ | "Appropriate" = change predicted by oracle re-run on the perturbed profile (D3) |
| Explanation faithfulness | supported claims / verifiable claims vs audit | not applicable (no audit) | citations only | not applicable | partial | ✓ | Plus D2 Tests A–D |
| Audit completeness | required fields present / required | — | — | — | partial | ✓ | |
| Latency | wall-clock per record | ✓ | ✓ | ✓ | ✓ | ✓ | Median, IQR |
| Tokens / LLM calls | prompt + completion tokens, call count | ✓ | ✓ | ✓ | ✓ | ✓ | From Ollama response fields |

A dash (—) means the metric is undefined for that configuration and is **reported as "not applicable"**, never as 0.

## 5. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Untracked frozen artefacts (F-8) | Silent overwrite is undetectable | Checksum manifest of `results/raw/baseline/`, `results/experiments/baseline_pilot/`, `results/evaluation/baseline_pilot/` before Stage G. The user decides whether to commit. |
| Circularity (F-3) | D1 inflation for PERS/FULL is uninterpretable | Disclose; lean on L.3 and D2 perturbations |
| A 3B model cannot follow structured-output contracts | High ERROR rate | Constrained JSON via Ollama `format`; report ERROR rates honestly |
| Expert access fails | Comment 10 unresolved | Pre-declared fallback: protocol in an appendix + limitation |
| Licence verification fails | Corpus v2 cannot be redistributed | Distribute manifests and URLs only; local research use |
| Scope creep before submission | Nothing finishes | Minimum viable revision path above |

---

## Proposed workstream W-BV2: Benchmark v2 (PROPOSED 2026-12-11, not approved)

Full proposal: `hybrid_dataset_research_proposal.md`. This section adds a workstream only; Stages E–L and decisions D-1 to D-6 above are unchanged.

| Step | Work | Depends on |
|---|---|---|
| P0 | Author decisions on Home Credit use (its competition rules restrict use to the competition) and benchmark architecture | — |
| P1 | Systematic related-work search | P0 |
| P2 | Pre-registered behavioural relations and strata; expert recruitment | P1 |
| P3 | Generator-only pilot (10 families per category) | P2 |
| P4 | Stages E–G (already planned above; not changed by this workstream) | — |
| P5 | Generate and freeze Benchmark v2 under a new path; analysis plan | P3 |
| P6 | Expert labelling | P5 |
| P7 | Comparative runs | P4, P5 |

Benchmark v1, the reference policy, its ground truth and the historical pilot stay frozen.
