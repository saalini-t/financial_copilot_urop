# Implementation Completion — Gap Analysis

> **Status update (2026-12-11).** Stages E, F, F2 and G are **implemented and
> software-tested**. All five configurations are wired (`docs/configuration_spec.md`);
> only BASELINE has ever been run on benchmark scenarios (the historical pilot).
> PERSONALIZED retrieval is resolved as on. Retrieval is an availability safeguard,
> not decision grounding (in RAG it is model input, with unmeasured effect).
> Explanation faithfulness is **not empirically validated**; free-text outputs need
> a separately validated evaluation method. Software tests are not financial
> validation. Text below that predates this note is kept as the historical record.


Assessment-only deliverable. No code was written or modified while producing
this document; no frozen artifact was touched; no experiment was run. Every
claim below was checked against the actual current source tree during this
pass (not against earlier summaries) — see §1 for exactly what was
re-inspected.

## 1. Repository state

- `git log --oneline`: 2 commits (`4701b23`, `e2b35cd`). HEAD unchanged since
  the last audit. `git status --short`: 59 entries, all consistent with prior
  sessions' untracked work (pilot results, evaluation artifacts, manuscript,
  audit docs) plus the one pre-existing tracked modification
  (`src/evaluation/__init__.py`'s docstring). Nothing new was added by this
  assessment beyond the three documents it produces.
- Re-read fresh for this pass: `docs/final_research_integrity_audit.md`,
  `docs/manuscript_claim_evidence_matrix.md`, `docs/dataset_provenance_audit.md`,
  `docs/research_execution_status.md`, `docs/experiment_design.md`,
  `docs/architecture.md` (no separate `ARCHITECTURE.md`/`IMPLEMENTATION_PLAN.md`/
  `LIMITATIONS.md` exist — Windows' case-insensitive filesystem makes
  `ARCHITECTURE.md` resolve to the same file as `architecture.md`; confirmed
  via a case-sensitive directory listing), `README.md`, every file under
  `src/` (full tree below), every file under `tests/`, `experiments/`,
  `simulations/`, `configs/`.
- Full current `src/` tree (19 non-`__init__` modules, 5 empty placeholder
  packages):

```
src/agents/{_llm_client,_stub,baseline,rag,personalized,full_copilot}.py
src/decision/{candidate_catalogue,candidate_evaluator,ground_truth,ranking}.py
src/evaluation/{pilot_loader,validation,decision_classifier,metrics,abstention_analysis,case_studies}.py
src/models/{artifacts,candidate,decision,experiment,response,scenario,user}.py
src/retrieval/{corpus,bm25_index}.py
src/config.py, src/utils.py
src/tools/__init__.py          -- empty placeholder
src/constraints/__init__.py    -- empty placeholder
src/personalization/__init__.py -- empty placeholder
src/explanation/__init__.py    -- empty placeholder
src/audit/__init__.py          -- empty placeholder
```

`python -m pytest -q` → 230 passed, 1 skipped (unchanged).

## 2. Existing implementation inventory

| Component | Exists | Real logic | Notes |
|---|---|---|---|
| Synthetic benchmark generators | Yes | Yes | `simulations/generate_users.py`, `generate_scenarios.py` — frozen, checksummed |
| Reference-policy engine | Yes | Yes | `src/decision/*.py` — frozen, independently audited (software-correctness pass, previous phase) |
| BASELINE agent | Yes | Yes | Real Ollama call, real parsing, real abstention logic |
| RAG/PERSONALIZED/FULL_COPILOT agents | Yes (files exist) | **No** | Each is 1 real line: `return build_stub_output(...)` (`src/agents/_stub.py`) |
| PERSONALIZED_LITE | **No** | N/A | Zero code, zero config, zero test anywhere |
| Retrieval (corpus + BM25 + Stage C evidence/adapter layer) | Yes | Yes | `src/retrieval/adapter.py`, `evidence.py`, `provenance.py`, `validation.py` (Stage C, implemented) wrap the existing BM25/corpus code in a typed, validated, provenance-preserving interface; zero callers in `src/agents/` still -- not wired into any agent (Stage G) |
| Evaluation pipeline (D1 + partial D4) | Yes | Yes | `src/evaluation/*.py`, built for the BASELINE pilot specifically |
| `src/tools/`, `src/constraints/`, `src/explanation/`, `src/audit/` | Packages exist | **No logic at all** | Each is a 4-line docstring-only `__init__.py`, explicitly labeled "must not be mistaken for a working component" |
| `src/personalization/` | Implemented (Stage D) | Yes | `profile.py`, `features.py`, `context.py` -- validation, derived features (reusing `decision_engine.tools`), context assembly; no agent wiring yet |
| `src/models/artifacts.py` (`AuditArtifact`, `CommunicationArtifact`) | Yes | Schema only | Never imported by any agent; `Artifact`/`Evidence` (the leaner Phase 6A forms) are used only by the stub helper |

**Update after Stage A:** two rows above are now partially stale. `src/
decision_engine/` now exists (`contracts.py` only -- typed contracts, no
candidate generation/scoring/constraint/ranking logic, so the RAG/
PERSONALIZED/FULL_COPILOT agents row above is still accurate: they remain
1-line stub calls, untouched by Stage A). `src/evaluation/` gained
`candidate_bridge.py` (the evaluation-only catalogue bridge, §3 of this
document, resolved). See the Stage A entry in §14's roadmap for the
complete, current list of what exists.

## 3. Five-layer gap analysis

### L1 — Generative substrate

**Already functional, re-confirmed this pass:** `src/agents/_llm_client.py`'s
`OllamaLLMClient` — real HTTP call to `/api/generate`, structured
`LLMResponse`, explicit `LLMClientError` for connection/timeout/HTTP/JSON
failures (no retry, by documented design). `src/agents/baseline.py` —
real prompt construction (`prompts/baseline_v1.txt`, question-only),
`_parse_model_json` (markdown-fence stripping, required-key validation,
type checking), `_map_model_abstention_reason` (strict 7-token match),
full abstain/decision output construction. Model metadata (identifier,
digest) is captured at the collector level (`experiments/baseline_pilot.py`),
not inside the agent itself.

**Missing:** nothing required for L1 as currently scoped. The one
documented, deliberate gap (no retry) is a design choice, not an omission —
re-litigating it would require a separate, explicit decision, not silent
implementation.

**Recommendation:** reuse `OllamaLLMClient` and the parsing/abstention
pattern from `baseline.py` as-is for every future configuration's LLM call
sites (intent classification, candidate framing, explanation phrasing — see
§5). Do not replace it.

### L2 — Grounding

**Already functional, re-confirmed this pass:** `src/retrieval/corpus.py`
(extraction, normalization, chunking — 60 chunks, 5 documents, SHA-256
verified) and `src/retrieval/bm25_index.py` (`BM25Index.query()` returns
ranked, provenance-carrying `RetrievalResult` records with `doc_id`,
`chunk_id`, `score`, `text`). Both are fully tested (26 tests across the two
test files) and require zero rework.

**Missing — the exact integration steps, not a rebuild:**
1. A build/load step that constructs a `BM25Index` once per process (not
   per call) — currently only `experiments/build_retrieval_index.py` builds
   it, as a one-shot script, not as an importable, cached index object.
2. A thin retrieval call inside whichever agent needs it (RAG,
   PERSONALIZED, FULL_COPILOT): `index.query(experiment_input.question,
   top_k=K)` → convert each `RetrievalResult` into the frozen
   `src.models.artifacts.Evidence` shape (`evidence_id`, `source_type`,
   `source_reference` = `f"{doc_id}#{chunk_id}"`, `excerpt_or_fact` =
   `result.text`, `relevance` = normalized `result.score`).
3. A documented, explicit `top_k` and index-build parameter set recorded in
   each configuration's `configs/*.yaml` (`retrieval: {enabled, top_k,
   index_version}` — the `ExperimentConfig.retrieval` dict field already
   exists for exactly this, unused today).
4. Citation propagation: `ExperimentOutput.evidence` (already a
   `list[Evidence]` field) must actually be populated — today every
   configuration leaves it `[]`.

**Proposed tests** (none exist yet for integration, only for the standalone
component): retrieval correctness (a known question retrieves its expected
document in the top-k), query coverage (every scenario type's representative
question retrieves a non-empty result), relevance (manually-reviewed
query set, already exists for the standalone index — extend to the
integrated path), empty retrieval (a query with zero corpus overlap returns
an empty list, not an error, and the agent must handle this by abstaining
with `EVIDENCE_UNAVAILABLE` rather than silently proceeding), retrieval
failure (the index fails to load — agent must abstain with `TOOL_FAILURE`,
not crash), evidence provenance (every `Evidence.source_reference` resolves
to an actual chunk in `chunks.json`), citation traceability (every numeric
or factual claim in a rendered explanation that cites evidence has a
matching `Evidence` entry), unsupported claims (D2 Test E's mechanism,
`faithfulness_score` denominator check — not implementable until an audit
artifact exists, see L5).

**Explicit non-claim, preserved:** retrieval quality is not evidence of
financial correctness — this project's own stated principle, unaffected by
integration.

### L3 — Personalization

**Already functional:** the `User` schema (`src/models/user.py`, 14 top-level
fields + derived `loan_interest_rates`) and the explicit, structurally-enforced
`profile` parameter on `personalized.run()`/`full_copilot.run()`.
`src/personalization/` is a 4-line empty placeholder — confirmed fresh this
pass, zero logic.

**Missing:** everything that would make profile access *do* something.
Concretely:
1. A profile-to-constraint-input mapping: which `User` fields matter for
   which `ScenarioType` (this already exists conceptually in
   `Scenario.required_information`, generated at dataset-construction time —
   reusable, not to be re-invented).
2. A deterministic function (not an LLM prompt injection) that derives at
   least one profile-sensitive quantity feeding into candidate scoring or
   constraint evaluation (e.g. liquidity ratio, savings-rate, debt-to-income)
   — this is squarely L4's job (§ below), but L3's deliverable is *handing
   that function the right, validated subset of profile fields*, not
   re-deriving the math itself.
3. Explicit profile-sensitivity tests: given two `User` records that differ
   only in one field known to matter for a scenario type (e.g.
   `risk_tolerance`), the resulting candidate ranking or selected action
   must change in the documented direction, and must *not* change for a
   field known to be irrelevant to that scenario type. This is the direct,
   deterministic, code-level test this phase's instructions require instead
   of "profile text in the prompt" — and it is cheap to build, because
   `simulations/generate_users.py`'s own generation logic already documents
   exactly which fields are supposed to matter for which downstream
   quantity.

**The system must not simply inject the profile into an LLM prompt and call
that meaningful personalization** — this requirement is already satisfied by
construction for any configuration whose profile-sensitive quantities are
computed in Python, not asked of the LLM; it would be violated only if a
future implementation skipped L4's deterministic computation and asked the
model to "consider the user's risk tolerance" in free text. The roadmap
(§13, Stage D) is written specifically to avoid that shortcut.

### L4 — Reasoning and action

**Already functional, but as the oracle only, and explicitly must not be
reused as the agent's decision engine** (confirmed, re-read fresh:
`docs/experiment_protocol.md` — "The ground-truth engine... is not called
from any `src/agents/*.py` module and never will be"). `src/decision/*.py`'s
scoring/ranking/abstention LOGIC is a reusable *pattern* to study and adapt,
never a reusable *function* to import into an agent.

**Critical finding, new this pass — read directly from source, not assumed:**
**there are two different, non-interchangeable candidate catalogues already
in the repository**, and this is intentional and already documented in code
(`src/decision/candidate_catalogue.py`'s own docstring: *"Distinct from
`src/models/candidate.py`'s catalogue (that one belongs to the future full
LLM copilot's candidate-generation step). This one is coarser and
purpose-built for an independent, hand-auditable reference decision."*):

| | `src/decision/candidate_catalogue.py` (the oracle's) | `src/models/candidate.py` (the copilot's) |
|---|---|---|
| BUDGETING | `INCREASE_SAVINGS`, `MAINTAIN_CURRENT_SAVINGS`, `REDUCE_EXPENSES_FIRST` (3) | `maintain_current_budget`, `reduce_discretionary_spending`, `increase_monthly_savings`, `reduce_savings_target` (4) |
| DEBT_PRIORITIZATION | `REPAY_LOAN`, `INVEST`, `SPLIT_DEBT_AND_INVESTMENT`, `BUILD_EMERGENCY_FUND_FIRST` (4) | `repay_high_interest_debt`, `repay_low_interest_debt`, `split_between_debt_and_savings`, `maintain_cash`, `invest_surplus` (5) |
| (EMERGENCY_FUND, INVESTMENT_ALLOCATION, RETIREMENT follow the same pattern -- different counts, different granularity, different naming convention) | | |

This has a direct, unavoidable consequence for Stage B and for any future D1
evaluation of a real agent: **a real FULL_COPILOT implementation that
generates candidates from `src/models/candidate.py` (which is what
`docs/experiment_design.md`'s own "Candidate catalogue" table already
specifies agents should use) cannot be D1-scored against
`ground_truth.json`'s `ground_truth_decision` field without an explicit
mapping layer between the two catalogues** — the same category of
measurement gap this project already solved once for BASELINE's free text
(`src/evaluation/decision_classifier.py`), now needed again, in a different
shape, for a catalogue-constrained agent. This mapping does not exist
anywhere and must be designed (§7, §13 Stage B) before any new
configuration's D1 can be computed. This is flagged as a **financial-logic/
measurement-design concern requiring an explicit decision**, not something
to resolve silently.

**Missing, beyond the catalogue bridge:**
- Deterministic financial tools (`src/tools/`, currently empty) — e.g. a
  liquidity calculator, a savings-rate calculator, a retirement-projection
  calculator. The reference-policy engine's own formulas
  (`src/decision/candidate_evaluator.py`) are a validated *reference design*
  for these, not reusable code (they're written against the oracle's
  catalogue and scoring convention, which differs from the copilot's, per
  above) — each tool should be implemented independently, with its own
  tests, and is free to reuse the *mathematical formulas* (e.g. the FV-of-
  annuity retirement projection) while targeting the copilot's own
  catalogue and candidate shape.
- Hard-constraint evaluation (`src/constraints/`, empty) — same relationship
  to the oracle: reuse the *pattern* (a predicate per candidate, applied
  before any soft ranking, documented with a rule ID), not the oracle's code.
- Ranking/confidence logic analogous to `src/decision/ranking.py`'s
  lexicographic key, re-derived independently for the copilot's own
  candidate set and scoring components.
- Missing-information / abstention logic analogous to
  `ground_truth.py`'s structural pre-check, re-derived independently.

**This is, by volume, the largest implementation gap in the project**,
exactly as both the manuscript and the prior audit state.

### L5 — Explanation and governance

**Already functional:** the schemas only
(`src/models/artifacts.py:AuditArtifact`, `CommunicationArtifact`,
`EvidenceItem`, `ToolTraceEntry`, `ConstraintRecord`, `NumericalClaim`) --
re-read in full this pass, confirmed Pydantic models with no behavior beyond
validation. Nothing in the codebase ever instantiates `AuditArtifact` or
`CommunicationArtifact`; `src/explanation/` and `src/audit/` are empty
placeholders, confirmed this pass.

**Missing — the minimum functional path:**
1. A function that *assembles* an `AuditArtifact` from the actual objects
   the pipeline produced in a given run (retrieved `Evidence`, `ToolTraceEntry`
   records from each deterministic tool call, `ConstraintRecord` per hard
   constraint checked, every `CandidateEvaluation` -- not only the winner,
   the rejected candidate IDs, and the final `Decision`). This is pure
   data-plumbing, not a design decision, once L2-L4 produce typed
   intermediate objects.
2. A function that *renders* a `CommunicationArtifact` from that
   `AuditArtifact` -- this is the one place an LLM call is architecturally
   appropriate (phrasing only), but every `NumericalClaim` and
   `constraint_claims` entry it emits must have a `source_field` pointer
   that resolves inside the `AuditArtifact` passed to it. The explanation
   **must not invent evidence, constraints, or calculations the pipeline did
   not use** -- enforceable by construction if the render function's only
   inputs are the `AuditArtifact`'s own fields (never the raw question or
   any value the pipeline didn't already compute).
3. A consistency check (this is D2 Test E, `docs/evaluation_protocol.md`):
   extract every claim from the `CommunicationArtifact` and verify it
   against the `AuditArtifact` -- this is evaluation-side code
   (`src/evaluation/`), not agent-side, and should be built alongside the
   render function so the two are tested against each other from the start.
4. An audit log: the minimum functional version is "persist every
   `AuditArtifact` alongside its `ExperimentOutput`" -- `src/utils.save_json`
   already does this generically; `src/audit/` can start as a thin,
   dedicated persistence path rather than new infrastructure.

## 4. Configuration matrix (current vs. proposed)

| Configuration | Current | Proposed after Stage G |
|---|---|---|
| BASELINE | Real, frozen, pilot-executed | **Unchanged** -- never touched by this roadmap |
| RAG | Stub | Question + retrieval (L1+L2), citation-based explanation |
| PERSONALIZED_LITE | **Does not exist** | Approved by the user (Stage A, Decision 2) with a narrower definition than §5's proposal below: profile context only, explicitly **no** deterministic tools, candidate-ranking engine, or retrieval (`use_rag=false` -- superseding §5's `use_rag=true` recommendation) |
| PERSONALIZED | Partially implemented (Stage B: scoring/ranking/candidates real; not yet wired into `src/agents/personalized.py`) | Question + profile + deterministic decision engine + candidate generation + tools + scoring/ranking (per Stage A, Decision 2); **constraints resolved**: the experimental hard-constraint module stays disabled (`use_constraints: false`, matching the frozen `configs/personalized.yaml` and `docs/experiment_protocol.md`, unchanged) -- "universal software-validity checks" (`src/decision_engine/validity.py`) run regardless, satisfying Decision 2's intent without touching the frozen config; retrieval not included unless the existing frozen design requires it (it currently does, per `configs/personalized.yaml`'s own comment -- flagged, not changed) |
| FULL_COPILOT | Stub | Everything: L1-L5 (candidate catalogue, hard constraints, ranking, confidence, abstention, artifact-based explanation, audit log) |

## 5. PERSONALIZED_LITE -- scientific and architectural justification assessment

**Resolved (Stage A, Decision 2): the user retained PERSONALIZED_LITE**,
with a definition narrower than this section's own recommendation --
explicitly excluding the integrated deterministic decision engine,
candidate-ranking engine, *and* the full retrieval pipeline (`use_rag:
false`), where this section had recommended keeping retrieval on. The
reasoning below is retained for record; the `use_rag=true` configuration it
recommends is superseded by the user's explicit decision and must not be
used if/when `configs/personalized_lite.yaml` is created in a later stage.

**Original recommendation (superseded on `use_rag`): retain it, with a
specific, narrow definition, subject to your explicit sign-off -- it is not
created by this document.**

**Scientific justification.** The current ladder has a confound: RAG →
PERSONALIZED adds *three* things at once (profile access, deterministic
tools, and -- per `configs/personalized.yaml`'s own comment -- retrieval
stays on). If PERSONALIZED alone shows a behavior change relative to RAG,
the experiment cannot say whether that change came from the model merely
*seeing* the profile, or from the deterministic tools *computing something
with it*. This is exactly research gap G2 in the manuscript ("personalization
should be evaluated through whether a decision appropriately responds to
profile fields, not by whether those fields were merely present"). A
configuration with profile access but deterministic tools **disabled**
isolates the first half of that question directly, and the research
question in the manuscript's own Introduction ("which architectural layer is
responsible for the improvement") cannot be fully answered without it.

**Architectural justification.** `src/config.py::ModuleToggles` already has
the exact fields needed to express this configuration with zero new schema
work: `use_rag=True, use_tools=False, use_personalization=True,
use_constraints=False, use_candidate_catalogue=False`. Once the modular
pipeline in §7 exists, adding this configuration is a new `configs/
personalized_lite.yaml`, a new `ConfigurationName.PERSONALIZED_LITE` enum
member, and a new `src/agents/personalized_lite.py` that wires the same
modules as `personalized.py` minus the tools call -- not a new subsystem.

**If you decline:** the roadmap in §13 does not depend on
PERSONALIZED_LITE existing -- Stages A-C, E-H are unaffected; only Stage D's
scope shrinks by one configuration. State the decision explicitly before
Stage D begins; this document does not assume an answer.

## 6. Reusable components

- `OllamaLLMClient`, `baseline.py`'s parsing/abstention pattern (L1).
- `BM25Index`, `corpus.py`'s chunk schema (L2) -- integrate, do not rebuild.
- `Scenario.required_information`, `User` schema (L3) -- already the right
  shape for "which profile fields matter."
- The reference-policy engine's *formulas and rule-design pattern*
  (hard-constraint-then-soft-rank-then-tie-break), **not its code or its
  catalogue** (L4) -- re-derive independently against the copilot's own
  catalogue.
- `src/models/artifacts.py` schemas (L5) -- implement assembly/render
  functions against them, do not redesign the schema.
- `ExperimentConfig`/`ModuleToggles` (configuration layer) -- already
  expresses every configuration this roadmap needs, including
  PERSONALIZED_LITE.
- `experiments/run_experiment.py`'s dispatch pattern -- unchanged, already
  profile-aware and schema-validating; new agents plug into it without
  modification (it already branches on `_PROFILE_CONFIGURATIONS`).

## 7. Missing components (consolidated)

1. A retrieval-integration call site in RAG/PERSONALIZED/FULL_COPILOT (L2).
2. Deterministic financial tools (`src/tools/`) -- at minimum: liquidity
   ratio, savings-rate, debt-to-income, retirement-projection calculators.
3. A candidate-catalogue bridge between `src/models/candidate.py` and
   `src/decision/candidate_catalogue.py` **or** a documented decision that
   FULL_COPILOT's D1 will be scored by a new, catalogue-specific classifier
   analogous to `decision_classifier.py` rather than by direct ID comparison.
4. A hard-constraint engine (`src/constraints/`) targeting the copilot's own
   catalogue.
5. A ranking/confidence module analogous to `ranking.py`, independently
   implemented.
6. An abstention/missing-information module analogous to `ground_truth.py`'s
   structural pre-check, independently implemented.
7. An `AuditArtifact` assembly function and a `CommunicationArtifact` render
   function (L5), plus the D2 Test E consistency checker.
8. A minimal audit-log persistence path (`src/audit/`).
9. (If approved) `configs/personalized_lite.yaml` + `ConfigurationName.PERSONALIZED_LITE`
   + `src/agents/personalized_lite.py`.
10. A new, catalogue-aware D1/D3/D4/D5 evaluation extension (the existing
    `src/evaluation/` modules were built specifically for BASELINE's free-text
    output and the oracle's catalogue; they do not generalize automatically).

## 8. Technical debt

- **`tie_epsilon`** (`configs/base.yaml`, `src/config.py`) is defined but
  never read anywhere in `src/decision/` (confirmed, prior audit pass) --
  carried forward here because any new ranking module modeled on
  `ranking.py`'s pattern should decide explicitly whether to actually use an
  epsilon comparison or document, like the original, that exact-value
  catalogue ordering makes it moot.
- **The "Experiment Freeze" document** referenced three times in
  `src/models/candidate.py`'s docstrings ("Experiment Freeze, section 2/3/6")
  **does not exist anywhere in this repository** (confirmed via repo-wide
  grep this pass) -- either a document from an earlier planning round that
  was never committed, or a naming drift where `docs/experiment_design.md`/
  `docs/experiment_protocol.md` are its intended referents. Low priority,
  but worth a one-line doc fix so a future reader isn't sent looking for a
  file that isn't there.
- **`LIQUIDITY_RELEVANT_SCENARIOS`** in `src/models/candidate.py` carries an
  inline comment, "Open question 4... still needs sign-off on this exact
  set" -- referencing the same non-existent document. The set itself
  matches `docs/experiment_design.md`'s table exactly, so this is a stale
  comment, not an open technical question, but should be updated or removed
  rather than left pointing at nothing.

## 9. Financial logic concerns

- The two-candidate-catalogue divergence (§3, L4) is the primary concern and
  is covered above.
- Every reusable *formula* from `candidate_evaluator.py` (FV-of-annuity
  retirement projection, liquidity/savings-rate ratios) carries the same
  "synthetic benchmark assumption, not financial truth" caveat the oracle
  already states explicitly; any tool reusing these formulas for the real
  copilot must carry the same disclaimer, not present itself as more
  authoritative merely for living inside an "agent" rather than an "oracle."
- No new financial constant should be introduced without the same
  magic-number-with-a-comment discipline the oracle already follows
  (confirmed clean in the prior audit's software-correctness pass).

## 10. Testing gaps

See §13's per-stage "Tests" and "Acceptance criteria" -- summarized here:
zero integration tests exist for retrieval-in-an-agent, profile-sensitivity,
tool-output-in-a-decision, constraint-filtering-in-an-agent, or
artifact-to-explanation consistency, because none of the components they
would test exist yet. All adversarial/edge-case categories listed in the
task brief (missing profile data, contradictory data, no feasible
candidates, retrieval failure, model failure, etc.) currently have *zero*
coverage outside of BASELINE's own LLM-failure/parse-failure tests, since no
other configuration has any logic to fail.

## 11. Integration gaps

Precisely enumerated in §3 (L2) and §7. The single largest integration gap
is BM25 → any agent (zero wiring, confirmed by repo-wide grep in the prior
audit and reconfirmed this pass).

## 12. Recommended implementation architecture

**Pipeline-of-modules, not monolithic agents.** Each configuration's `run()`
becomes a thin orchestrator that calls a fixed sequence of independently
importable, independently testable functions, gated by that configuration's
`ModuleToggles`:

```
question/profile in
  -> (L1) intent/category interpretation            [LLM call site 1]
  -> (L2) retrieval, if use_rag                      [deterministic]
  -> (L3) profile-field selection, if use_personalization [deterministic]
  -> (L4) candidate generation (src/models/candidate.py catalogue) [deterministic]
  -> (L4) deterministic tool calls, if use_tools      [deterministic]
  -> (L4) hard-constraint filtering, if use_constraints [deterministic]
  -> (L4) ranking + confidence                        [deterministic]
  -> (L4) abstention check                             [deterministic]
  -> (L1) candidate framing in natural language         [LLM call site 2, wording only]
  -> (L5) AuditArtifact assembly                         [deterministic]
  -> (L1) explanation phrasing from AuditArtifact only    [LLM call site 3]
  -> (L5) CommunicationArtifact + audit log                [deterministic]
  -> ExperimentOutput (frozen schema, unchanged)
```

Every module is a pure function with a typed input/output (Pydantic models
already exist for most of the "out" side — `CandidateEvaluation`, `Decision`,
`Evidence`, `ToolTraceEntry`, `ConstraintRecord`). A configuration that
doesn't use a given module simply skips that call; `experiments/run_experiment.py`'s
existing dispatch and schema re-validation require no change.

## 13. Dependency graph

```
Stage A (typed contracts, candidate schema bridge decision)
   |
   v
Stage B (candidate generation + tools + constraints + ranking,
         against src/models/candidate.py's catalogue)
   |
   +---------------------+
   v                      v
Stage C (retrieval        Stage D (personalization:
integration)               profile -> module inputs)
   |                      |
   +----------+-----------+
              v
   Stage E (confidence + abstention,
            composing B/C/D's outputs)
              |
              v
   Stage F2 (explanation + audit,
            consuming E's decision + B/C/D's traces)
              |
              v
   Stage G (wire RAG / PERSONALIZED / (PERSONALIZED_LITE) / FULL_COPILOT
            as specific module-subsets of A-F)
              |
              v
   Stage H (end-to-end unit/integration/adversarial/reproducibility
            verification -- no model benchmark experiments)
```

C and D are independent of each other and can proceed in either order or in
parallel once B exists; both must exist before E, since confidence/abstention
need to know whether evidence was available and which profile-dependent
constraints applied.

## 14. Staged implementation roadmap

See `docs/full_copilot_implementation_spec.md` for full interface
signatures. Each stage below states objective, reusable components, files,
dependencies, tests, acceptance criteria, risks, frozen-artifact impact,
complexity, verification, and deliverables.

### Stage A -- Core decision-engine foundation
- **Status: implemented (this update).** The catalogue-bridge decision and
  the configuration definitions below were made explicitly by the user
  (Stage A, Decisions 1 and 2) rather than left to this roadmap. Delivered:
  `src/decision_engine/contracts.py` (`CopilotCandidateContext`,
  `DecisionStatus`, `CopilotDecisionArtifact`), `src/evaluation/
  candidate_bridge.py` (the evaluation-only bridge, 17/23 candidates
  mapped, 6 explicitly unmapped), `docs/catalogue_bridge_design.md` (full
  design record), `tests/test_decision_engine_contracts.py` and
  `tests/test_candidate_bridge.py` (20 tests total, all passing; full
  suite: 250 passed, 1 skipped, no regressions). Two items flagged, not
  resolved, by this stage (see `docs/full_copilot_implementation_spec.md`
  §6): (a) PERSONALIZED_LITE's newly-specified definition has no retrieval,
  superseding this document's earlier tentative proposal; (b) whether
  PERSONALIZED should include hard constraints is in tension with the
  existing frozen `configs/personalized.yaml` (`use_constraints: false`)
  and `docs/experiment_protocol.md` -- left for explicit resolution before
  Stage B/E implement constraint-checking behavior for PERSONALIZED.
  Nothing beyond typed contracts and the bridge was implemented: no
  candidate generation, scoring, constraints, retrieval integration,
  personalization integration, or explanation generation exists yet.
- **Objective:** typed contracts and the candidate-catalogue bridge
  decision, before any scoring logic is written.
- **Reusable:** `src/models/candidate.py` (catalogue, `Candidate`,
  `CandidateEvaluation`), `src/models/artifacts.py` (unchanged).
- **Files to create:** `src/decision_engine/__init__.py`,
  `src/decision_engine/contracts.py` (new module, distinct package from the
  frozen `src/decision/` oracle, to make the separation unmistakable in
  imports), a written decision record (`docs/candidate_catalogue_bridge.md`
  or a section of the spec) resolving §3's catalogue divergence.
- **Dependencies:** none (foundation stage).
- **Tests:** schema round-trip tests for any new typed contract.
- **Acceptance criteria:** the bridge decision is written down and
  concrete (either a mapping table or an explicit "no mapping, new
  classifier" decision) before Stage B's scoring code is written.
- **Risks:** deciding this late forces rework in Stage B/E; this is why it
  is Stage A, not deferred.
- **Frozen artifacts touched:** none.
- **Complexity:** low (design + schema, no behavior).

### Stage B -- Constraint and candidate pipeline
- **Status: implemented (this update).** Following the user's explicit
  resolution of the PERSONALIZED/FULL_COPILOT constraint-boundary question
  (preserve `configs/personalized.yaml` and `docs/experiment_protocol.md`
  unchanged; universal software-validity checks apply to both configs;
  the experimental hard-constraint module stays FULL_COPILOT-only),
  delivered: `src/decision_engine/candidates.py` (thin wrapper),
  `src/decision_engine/scoring.py` (original, independently-formulated
  per-candidate scoring for all 23 copilot candidates across 5 scenario
  types -- never itself judges feasibility), `src/decision_engine/
  validity.py` (the universal checks, new, not in the original sketch --
  catalogue-membership and `CopilotCandidateContext` monetary-field checks;
  score-range/finiteness is enforced by `CandidateEvaluation`'s own schema,
  so re-checking it would be dead code), `src/decision_engine/
  hard_constraints.py` (the experimental module, 15 rules across 5
  scenario types, prefixed `CP_`, with no built-in `ConfigurationName`
  awareness -- activation is entirely the caller's choice),
  `src/decision_engine/ranking.py` (lexicographic ranking + abstention,
  mirroring `src/decision/ranking.py`'s pattern), and
  `src/decision_engine/tools/` (4 files: `cash_flow.py`, `liquidity.py`,
  `debt_to_income.py`, `retirement_projection.py` -- not in the original
  sketch, added because scoring needed reusable, independently-testable
  arithmetic). 55 new tests (tools, scoring, validity/constraints,
  ranking), all meaningful (sensitivity to profile fields, not bare
  instantiation); full suite: 291 passed, 1 skipped, no regressions.
  Verified against the real 1000-user synthetic population (5,000
  scenario cases): every case decides or explicitly abstains, 0
  abstentions with the hard-constraint module enabled, and that module
  demonstrably rejects candidates (190-1,232 per scenario type) rather
  than being a no-op. **Not yet done:** `src/agents/personalized.py` and
  `full_copilot.py` are not wired to call any of this -- they remain
  1-line `build_stub_output(...)` calls (Stage G). No retrieval (Stage C)
  or formal profile-field-extraction layer (Stage D) exists yet; scoring
  reads `User` fields directly for now (see the Stage D note below on why
  that dependency ordering is intentional, not an oversight).
- **Objective:** candidate generation, feasibility, hard constraints,
  deterministic scoring and ranking, for the copilot's own catalogue.
- **Reusable:** the oracle's *formulas and rule pattern* (not code).
- **Files:** `src/decision_engine/candidates.py`, `hard_constraints.py`,
  `scoring.py`, `ranking.py`.
- **Dependencies:** Stage A.
- **Tests:** unit tests per scenario type's candidate set and hard
  constraints; property test that a feasible candidate always exists or the
  abstention path is reached (mirroring `tests/test_ground_truth.py`'s own
  coverage pattern).
- **Acceptance criteria:** deterministic, reproducible output for a fixed
  `(User, ExperimentInput)` pair; no LLM call anywhere in this module.
- **Risks:** silently reusing oracle constants without re-deriving them for
  the copilot's differently-grained catalogue.
- **Frozen artifacts touched:** none (new module, independent of
  `src/decision/`).
- **Complexity:** high -- this is the largest single stage.

### Stage C -- Retrieval integration
- **Status: implemented (this update), with a narrower objective than
  originally sketched here.** The user's actual Stage C instructions
  explicitly excluded agent wiring ("Do not wire the RAG agent or
  FULL_COPILOT agent in this stage... this is an implementation stage,
  not a new experimental evaluation stage") -- so this stage built a
  standalone, reusable evidence-grounding subsystem usable by a *future*
  agent, not an agent integration itself. That integration is now
  explicitly Stage G's job (§4.0/§4.5 of
  `docs/full_copilot_implementation_spec.md`), not this stage's.
  Delivered: `src/retrieval/evidence.py` (`RetrievedEvidence`,
  `EvidenceBundle`, `RetrievalStatus` -- 4 mutually-exclusive statuses:
  SUCCESS/NO_RESULTS/UNAVAILABLE/FAILURE, enforced by a model validator,
  mirroring Stage A's `DecisionStatus` pattern), `src/retrieval/
  provenance.py` (hand-verified per-document metadata transcribed from
  `docs/dataset_cards/financial_corpus.md`, deterministic corpus
  fingerprinting), `src/retrieval/validation.py` (cross-field/cross-record
  integrity checks the schema alone can't express), `src/retrieval/
  adapter.py` (`RetrievalAdapter` -- the one stable entry point, wraps
  the existing, unchanged `BM25Index`/`corpus.py`, never raises for an
  expected failure mode). Full spec: `docs/retrieval_integration_spec.md`.
  39 new tests (3 files), all against the real BM25 index and the real
  5-document corpus; full suite: 330 passed, 1 skipped, no regressions
  (up from 291). Verified: `src/retrieval/` imports nothing from
  `src.decision`, `src.decision_engine`, or `src.agents`
  (`tests/test_retrieval_independence.py`).
- **Objective (as actually scoped):** build a standalone, reusable
  retrieval/evidence-grounding subsystem any future agent can consume --
  not wiring one into an agent execution path yet.
- **Reusable:** `src/retrieval/corpus.py`, `bm25_index.py`, unchanged.
- **Files:** `src/retrieval/evidence.py`, `provenance.py`, `validation.py`,
  `adapter.py` (not `src/decision_engine/grounding.py` as originally
  sketched -- relocated to keep retrieval decoupled from the decision
  engine, per the user's explicit Stage C requirement).
- **Dependencies:** none beyond the existing BM25/corpus code; independent
  of Stage A/B (ran after them in sequence, but not blocked by either).
- **Tests:** retrieval, evidence-contract, provenance, and integration
  categories as specified by the user's Stage C message -- all
  implemented in `tests/test_retrieval_evidence_contract.py` and
  `tests/test_retrieval_adapter.py`.
- **Acceptance criteria:** empty/invalid query, missing corpus, and an
  unexpected exception during retrieval each resolve to an explicit,
  typed status (`FAILURE`/`UNAVAILABLE`) -- never an uncaught exception
  and never conflated with `NO_RESULTS` or `SUCCESS`. Not yet applicable:
  "always resolves to an explicit abstention path" (this document's
  original acceptance criterion) is Stage G's concern once an agent
  actually calls this adapter -- no abstention logic exists yet to
  resolve into.
- **Risks:** none beyond the existing singular/plural tokenization
  limitation, already documented, unchanged by this stage.
- **Frozen artifacts touched:** none -- `data/external/financial_corpus/`
  was not modified, re-extracted, or regenerated.
- **Complexity:** low-medium (the hard part, the index itself, already
  existed and was tested; this stage added a typed wrapper, not new
  retrieval logic).

### Stage D -- Personalization integration
- **Status: implemented (this update), broader scope than originally
  sketched here.** The user's actual Stage D instructions asked for a
  general-purpose, independent profile-validation/feature/context
  subsystem -- not the narrower, scenario-keyed `ProfileInputs` extraction
  this section originally sketched. Delivered: `src/personalization/
  profile.py` (`validate_profile`, `normalize_profile`,
  `profile_fingerprint`), `features.py` (`compute_features`, reusing
  `src.decision_engine.tools.*` directly rather than reimplementing any
  formula), `context.py` (`ProfileFieldScope`, `PersonalizationContext`,
  `assemble_profile_context`). 48 new tests (4 files), all against real
  `User` fixtures and the real 1000-user synthetic population; full
  suite: 378 passed, 1 skipped, no regressions (up from 330). Full spec:
  `docs/personalization_integration_spec.md`. **Not done**: no
  scenario-keyed field selection (filtering a context down to exactly
  `Scenario.required_information`) -- noted as a limitation, not added
  speculatively since the user's Stage D instructions did not ask for it;
  no agent wiring (Stage G); `scoring.py`'s profile-field-sensitivity
  property this section originally described (perturb one field, confirm
  the scoring *outcome* changes) is a Stage B-internal property, already
  implicitly true by construction (every scoring formula in §4.4's module
  reads specific named `User` fields), but was not re-verified by a new,
  dedicated test in this stage -- Stage D built the independent context
  subsystem the user actually asked for, not a retrospective audit of
  Stage B's own formulas.
- **Objective (as actually scoped):** build an independent, deterministic
  profile-validation/derived-feature/context-assembly subsystem a future
  decision-support component can consume -- not, as originally sketched,
  wiring `User` fields directly into Stage B's scoring signature (Stage
  B's `score_candidates(user, scenario_type)` already takes a `User`
  directly and needed no interface change for this stage to proceed).
- **Files:** `src/personalization/{profile,features,context}.py` (not
  `src/decision_engine/profile_inputs.py` as originally sketched --
  deliberately kept outside `src/decision_engine/`, mirroring Stage C's
  own decoupling requirement).
- **Dependencies:** Stage B only for feature reuse (`decision_engine.
  tools`), not for scoring itself -- `score_candidates` already accepted
  a full `User`, so this stage did not need to change Stage B's interface.
- **Tests:** the profile-contract, derived-feature, context-assembly, and
  independence categories specified by the user's Stage D message -- all
  implemented in the 4 test files above.
- **Acceptance criteria:** every record in the real synthetic population
  validates and assembles deterministically; a feature is marked
  explicitly unavailable (never fabricated) when its prerequisite field is
  excluded from scope; the independence AST checks pass.
- **Risks:** none newly introduced. The pre-existing risk this section
  originally worried about (conflating "field is in the prompt" with
  "field changed the decision") remains Stage B's concern, addressed by
  that stage's own scoring-sensitivity tests
  (`tests/test_decision_engine_scoring.py`), not retested here.
- **Frozen artifacts touched:** none.
- **Complexity:** medium.

### Stage E -- Confidence and abstention
- **Objective:** explicit uncertainty and missing-information handling,
  composing B/C/D's outputs.
- **Files:** `src/decision_engine/confidence.py`, `abstention.py`.
- **Dependencies:** B, C, D.
- **Tests:** every adversarial category in the task brief that is
  decision-logic-shaped (no feasible candidates, all candidates rejected,
  conflicting evidence, low confidence).
- **Acceptance criteria:** `Confidence.available=False` is still a valid,
  reachable state here (never fabricate a number), matching the frozen
  `Confidence` schema's existing validator.
- **Risks:** low.
- **Frozen artifacts touched:** none.
- **Complexity:** medium.

### Stage F2 -- Explanation and governance

> **Complete 2026-12-11:** `docs/explanation_faithfulness_spec.md`. Software-tested only.

> **Stage naming (2026-12-11):** Stage F is now end-to-end integration (`docs/end_to_end_integration_spec.md`). Explanation and governance, formerly Stage F, is **Stage F2**. Stage G onward is unchanged.
- **Objective:** `AuditArtifact` assembly, `CommunicationArtifact`
  rendering, D2 Test E consistency check, minimal audit log.
- **Files:** `src/explanation/assemble.py`, `render.py`; `src/audit/log.py`;
  `src/evaluation/faithfulness.py` (new, D2).
- **Dependencies:** B, C, D, E (needs their typed outputs to assemble from).
- **Tests:** artifact-consistency tests (every claim in the communication
  artifact resolves in the audit artifact); the explanation render function
  must be unit-testable with a hand-constructed `AuditArtifact` with no LLM
  call required for the test itself (only the final phrasing step calls an
  LLM).
- **Acceptance criteria:** D2 Test E (`docs/evaluation_protocol.md`) becomes
  computable for the first time.
- **Risks:** letting the render step read anything other than the
  `AuditArtifact` would silently reopen the "explanation can invent things"
  problem this whole project exists to prevent -- this is the one
  acceptance criterion to be strictest about.
- **Frozen artifacts touched:** none.
- **Complexity:** medium-high.

### Stage G -- FULL_COPILOT (and RAG/PERSONALIZED/[PERSONALIZED_LITE]) integration

> **Implemented 2026-12-11:** `docs/configuration_spec.md`. All five configurations wired; `_stub.py` removed. Not yet run with a real model (Stage H).
- **Objective:** wire each configuration as a specific module-subset.
- **Files:** rewrite `src/agents/rag.py`, `personalized.py`,
  `full_copilot.py` (and `personalized_lite.py` if approved) to call the
  Stage A-F pipeline instead of `build_stub_output`.
- **Dependencies:** A-F complete.
- **Tests:** per-configuration contract tests (reuse/extend
  `test_experiment_contracts.py`'s existing pattern).
- **Acceptance criteria:** `experiments/run_experiment.py` dispatches to
  each with zero modification (confirms the modular design actually
  decouples orchestration from agent internals, as designed in §12).
- **Risks:** scope creep -- a configuration must use *only* its assigned
  modules (e.g. PERSONALIZED must not accidentally exercise hard
  constraints).
- **Frozen artifacts touched:** **BASELINE itself is never modified** --
  confirm this explicitly as this stage's first acceptance check.
- **Complexity:** medium (mostly wiring, if A-F are solid).

### Stage H -- End-to-end verification
- **Objective:** full unit/integration/adversarial/reproducibility test
  pass across every new module and configuration.
- **Dependencies:** G.
- **Tests:** the full matrix in the task brief's §6.
- **Acceptance criteria:** deterministic components produce
  byte-identical output across repeated runs with fixed input; no
  non-determinism anywhere outside the LLM call sites themselves.
- **Explicitly excluded from this stage:** running any new configuration
  against the 35-scenario pilot or the full 5,000-scenario benchmark --
  that requires separate protocol approval (§7 of the task brief, §15
  below).
- **Frozen artifacts touched:** none.
- **Complexity:** medium (volume of tests, not novel logic).

## 15. Acceptance criteria summary

Each stage's acceptance criteria are stated inline above; the governing,
cross-stage criteria are: (1) no stage ever imports from `src/decision/` into
an agent; (2) no stage ever modifies a file under `data/synthetic/`,
`results/raw/baseline/`, `results/experiments/baseline_pilot/`,
`docs/pilot_protocol.md`, or `src/agents/baseline.py`; (3) every new module
is unit-testable without a live Ollama server; (4) no new experiment is run
until a separate, explicit protocol-approval step (next phase) covers
configuration definitions, sample selection, evaluation metrics, statistical
analysis, comparison methodology, execution budget, and reproducibility
requirements, exactly as the task brief's §7 specifies.

## 16. Risks

- ~~Catalogue-bridge decision (Stage A) deferred or rushed~~ -- **resolved**:
  decided explicitly by the user and implemented in Stage A
  (`src/evaluation/candidate_bridge.py`, `docs/catalogue_bridge_design.md`).
  Remaining residual risk: Stage B's scoring formulas must still be
  designed against the copilot's own catalogue semantics, not assumed
  identical to the oracle's, since the bridge covers only 17 of 23
  candidates.
- Tool/constraint formulas copied from the oracle without adaptation to the
  copilot's differently-shaped catalogue → silent semantic mismatch.
- Explanation-render step given access to raw inputs beyond the
  `AuditArtifact` → reopens the unfaithful-explanation problem the whole
  project is designed around.
- ~~PERSONALIZED_LITE decision left ambiguous into Stage G~~ -- **resolved**:
  the user decided explicitly (Stage A, Decision 2) to retain it with a
  no-retrieval definition.
- ~~PERSONALIZED `use_constraints` tension~~ -- **resolved**: the user
  decided explicitly to preserve the frozen `configs/personalized.yaml`
  and `docs/experiment_protocol.md` unchanged (`use_constraints: false`
  for PERSONALIZED); "constraints" in Decision 2's PERSONALIZED
  description is satisfied by the universal software-validity checks
  (`src/decision_engine/validity.py`), not the experimental hard-constraint
  module. Implemented in Stage B; see
  `docs/full_copilot_implementation_spec.md` §4.0.
- Running ahead to new experiments before protocol approval → violates the
  task brief's explicit, standing instruction.

## 17. Frozen artifact protection

Unchanged, re-affirmed: `data/synthetic/{users,scenarios,ground_truth,
experiment_manifest}.json`, `src/decision/*.py`, `results/raw/baseline/*`,
`results/experiments/baseline_pilot/*`, `docs/pilot_protocol.md`,
`src/agents/baseline.py`, `src/agents/prompts/baseline_v1.txt`,
`configs/baseline.yaml`. None of Stages A-H touches any of these; every new
file is additive, under new module paths (`src/decision_engine/`,
new agent files for RAG/PERSONALIZED/FULL_COPILOT only).

## Definition of a completed FULL_COPILOT research prototype

FULL_COPILOT is complete, for the purposes of this roadmap, when: (1) its
`run()` function performs real candidate generation, deterministic tool
computation, hard-constraint filtering, ranking, and confidence/abstention
against its own (`src/models/candidate.py`) catalogue, calling an LLM only
for intent interpretation, candidate framing, and explanation phrasing; (2)
every decision is accompanied by a populated `AuditArtifact` and a
`CommunicationArtifact` whose claims are verified to resolve inside that
`AuditArtifact`; (3) it passes the full unit/integration/adversarial/
reproducibility test suite in Stage H without requiring a live Ollama
server for anything except the three named LLM call sites; (4) it has never
been scored against the 5,000-scenario benchmark or compared to BASELINE's
pilot results, since that requires the separate protocol-approval step this
document explicitly defers. **It is not complete when it merely produces
plausible-looking output -- it is complete when every one of the above is
independently testable and tested**, mirroring the standard BASELINE's real
pilot was held to.
