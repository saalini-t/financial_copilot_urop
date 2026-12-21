# FULL_COPILOT Implementation Specification

> **Stage naming (2026-12-11):** Stage F is now end-to-end integration (`docs/end_to_end_integration_spec.md`). Explanation and governance, formerly Stage F, is **Stage F2**. Stage G onward is unchanged.

Companion to `docs/implementation_completion_gap_analysis.md` (read that
first for the gap analysis and staged roadmap; this document is the
interface-level specification for executing Stages A-G without
architectural confusion). **Specification only for Stages B-G -- nothing
described in those stages has been implemented.** All function/class
signatures below are proposed interfaces, not existing code, unless
explicitly marked "(existing)" or "(Stage A, implemented)."

**Stage A status: implemented** (typed contracts, the evaluation-only
catalogue bridge). **Stage B status: implemented** (candidate scoring,
the universal validity layer, the config-gated experimental hard-constraint
module, ranking -- see §4.0-§4.4). **Stage C status: implemented** (the
retrieval/evidence-grounding subsystem -- see §4.5; full detail in
`docs/retrieval_integration_spec.md`). **Stage D status (this update):
implemented** (the structured personalization/profile-context subsystem
-- see §4.6, rewritten below; full detail in
`docs/personalization_integration_spec.md`). Confidence/abstention
composition (Stage E, section 8) and end-to-end integration (Stage F)
are now implemented; explanation generation (Stage F2) remains
specification only. No agent (`rag.py`, `personalized.py`,
`full_copilot.py`) has been wired to call any of Stage A/B/C/D's code --
that is Stage G.

## 0. Non-negotiable boundaries (apply to every stage)

1. `src/decision/` (the reference-policy oracle) is never imported from
   `src/agents/` or from any new module under `src/decision_engine/`. The
   oracle's *formulas* may inform a new module's design; its *code* is never
   called at inference time.
2. `src/agents/baseline.py`, `src/agents/prompts/baseline_v1.txt`,
   `configs/baseline.yaml`, and every file under `data/synthetic/` are never
   modified by this work.
3. Every new deterministic module is a pure function or a class with no
   hidden state beyond an explicitly-constructed index/cache object (e.g.
   the BM25 index) -- no module reads a file path that isn't passed to it or
   resolved from `configs/*.yaml` via `src.config.load_config`.
4. An LLM is called at exactly three points in the full pipeline: (a) intent/
   category interpretation, (b) candidate framing in natural language
   (wording only -- never inventing a candidate ID), (c) explanation
   phrasing from a completed `AuditArtifact`. No other call site may invoke
   an LLM.

## 1. Package layout

```
src/decision_engine/            -- NEW package, the copilot's own reasoning (distinct from src/decision/, the oracle)
  __init__.py
  contracts.py                   -- Stage A: shared typed inputs/outputs for this package
  candidates.py                  -- Stage B: candidate generation against src/models/candidate.py's catalogue
  hard_constraints.py             -- Stage B
  scoring.py                       -- Stage B
  ranking.py                        -- Stage B
  validity.py                        -- Stage B: universal software-validity checks (NEW, not in the original sketch)
  tools/                               -- Stage B, deterministic financial calculators
    __init__.py
    cash_flow.py
    liquidity.py
    debt_to_income.py
    retirement_projection.py
  confidence.py                        -- not built (confidence abstention disabled)
  abstention.py                         -- Stage E

src/personalization/             -- Stage D: profile context (NOT under decision_engine/, see §4.6)
  profile.py                        -- validate_profile(), normalize_profile(), profile_fingerprint()
  features.py                        -- compute_features() -- reuses decision_engine.tools, never reimplements
  context.py                          -- ProfileFieldScope, PersonalizationContext, assemble_profile_context()

src/retrieval/                   -- Stage C: retrieval/evidence-grounding (NOT under decision_engine/, see §4.5)
  corpus.py, bm25_index.py          -- existing, unchanged
  evidence.py                       -- NEW, Stage C: RetrievedEvidence / EvidenceBundle / RetrievalStatus
  provenance.py                      -- NEW, Stage C: per-document metadata + corpus fingerprinting
  validation.py                       -- NEW, Stage C: evidence/bundle integrity checks
  adapter.py                           -- NEW, Stage C: RetrievalAdapter, the one stable entry point

src/pipeline/                    -- Stage F (implemented): end-to-end composition
  copilot.py                       -- run_pipeline()

src/explanation/                 -- Stage F2 (existing empty package, not yet populated)
  assemble.py                      -- AuditArtifact construction
  render.py                         -- CommunicationArtifact rendering (the one LLM call site here)

src/audit/
  log.py                            -- Stage F (implemented): CopilotAuditRecord and its persistence

src/evaluation/
  faithfulness.py                 -- NEW, Stage F2: D2 Test E consistency checker
  candidate_bridge.py              -- NEW, Stage A/B: resolves the two-catalogue divergence (see §3)

src/agents/
  rag.py, personalized.py, full_copilot.py   -- Stage G: rewritten to call the above, not build_stub_output
  personalized_lite.py                        -- Stage G, only if approved (§6)

configs/
  personalized_lite.yaml                      -- Stage G, only if approved
```

## 2. Core typed contracts (Stage A -- implemented)

All new types are Pydantic `BaseModel`s, consistent with every existing
schema in this repository. None of these replace or modify an existing
frozen model (`ExperimentInput`, `ExperimentOutput`, `User`, `Scenario`,
`Evidence`, `Artifact`, `AuditArtifact`, `CommunicationArtifact` all stay
exactly as they are).

**Implemented as `src/decision_engine/contracts.py`, superseding the
earlier sketch below in two respects:** (1) `CopilotCandidate` was not
reintroduced as a new type -- the existing frozen `CandidateEvaluation`
(`src/models/candidate.py`) already covers the same fields
(`candidate_id`, `feasible`, `hard_constraint_violations`,
`goal_alignment_score`, `suitability_score`, `financial_objective_score`,
`liquidity_score`, `rejection_reasons`), so `CopilotDecisionArtifact.
candidate_evaluations` is typed `list[CandidateEvaluation]` directly rather
than duplicating the schema. (2) `CopilotDecision` was renamed
`CopilotDecisionArtifact` and given a `status: DecisionStatus` field
(`DECISION` / `ABSTENTION` / `ERROR`) with a `model_validator` enforcing
that exactly one of `selected_candidate_id` / `abstention_reason` /
`error_detail` is set per status -- the earlier sketch's `abstained: bool`
could not represent an execution error distinctly from an abstention, which
Phase A3 required. `ToolInvocation` is not yet implemented; no tool layer
exists to produce one (Stage B), so defining it now would be speculative.

```python
# src/decision_engine/contracts.py (as implemented)

class CopilotCandidateContext(BaseModel):
    """Candidate metadata CandidateEvaluation doesn't carry: description,
    financial_amount, currency, preconditions, relevant_profile_fields,
    evidence_references, provenance. Composed with Candidate/
    CandidateEvaluation by shared candidate_id, not a replacement."""
    candidate_id: str
    description: str = ""
    financial_amount: float | None = None
    currency: str = "INR"
    preconditions: list[str] = []
    relevant_profile_fields: list[str] = []
    evidence_references: list[str] = []
    provenance: dict = {}

class DecisionStatus(str, Enum):
    DECISION = "decision"
    ABSTENTION = "abstention"
    ERROR = "error"

class CopilotDecisionArtifact(BaseModel):
    status: DecisionStatus
    scenario_id: str
    scenario_type: ScenarioType
    configuration: ConfigurationName
    selected_candidate_id: str | None = None      # required iff status == DECISION
    candidate_evaluations: list[CandidateEvaluation] = []
    candidate_contexts: list[CopilotCandidateContext] = []
    rejected_candidate_ids: list[str] = []
    constraint_results: list[ConstraintRecord] = []
    evidence_references: list[str] = []
    confidence: float | None = None
    abstention_reason: str | None = None          # required iff status == ABSTENTION
    error_detail: str | None = None               # required iff status == ERROR
    provenance: dict = {}
    execution_metadata: ExecutionMetadata
    created_at: datetime
    # model_validator: exactly one of selected_candidate_id/abstention_reason/
    # error_detail is set, gated by status -- see tests/test_decision_engine_contracts.py
```

## 3. The candidate-catalogue bridge (Stage A -- decided and implemented)

Per the gap analysis §3 (L4), `src/models/candidate.py` and
`src/decision/candidate_catalogue.py` define **different candidate sets**
for every scenario type, and the user has now made an explicit
architectural decision (Stage A, Decision 1) that settles this rather than
leaving it to this document: **the copilot's own candidate catalogue
(`src/models/candidate.py`) remains fully independent of the oracle's
catalogue, reference-policy logic, scoring, and outputs at inference
time.** Nothing under `src/decision_engine/` or `src/agents/` may import
`src.decision` -- enforced by
`tests/test_decision_engine_contracts.py::test_no_oracle_import_anywhere_in_decision_engine`.

This resolves in favor of a variant of **Option 1** below: a hand-reviewed
explicit mapping table, but built as a strictly **evaluation-only adapter**
outside the inference path, not a bridge the copilot ever calls to produce
a decision. Implemented as `src/evaluation/candidate_bridge.py`:
`CANDIDATE_BRIDGE: dict[ScenarioType, dict[str, str]]`, 17 of 23 copilot
candidate_ids mapped, 6 explicitly left `UNMAPPED` (never guessed or
coerced) with the reasoning for each omission documented inline and in
`docs/catalogue_bridge_design.md`. `bridge()` is a pure, deterministic
lookup function; `coverage_summary()` reports mapped/unmapped counts
per scenario type by reading the live catalogue, not a hardcoded count.
Full design rationale, isolation guarantees, and limitations: see
`docs/catalogue_bridge_design.md`.

Option 2 (a parallel, catalogue-specific re-derived reference computation)
was not pursued -- the explicit mapping table satisfies Decision 1's
requirements at much lower cost, and the 6 deliberately unmapped candidates
are reported as such rather than forced into a potentially misleading
comparison.

~~Original options considered (superseded by the above):~~

**Option 1 -- Explicit mapping table.** Define
`BRIDGE: dict[ScenarioType, dict[str, str]]` mapping each
`src/models/candidate.py` candidate_id to the single
`src/decision/candidate_catalogue.py` candidate_id it is closest to in
intent (e.g. `reduce_discretionary_spending` -> `REDUCE_EXPENSES_FIRST`).

**Option 2 -- New, catalogue-specific classifier.** Build
`src/evaluation/full_copilot_classifier.py`, analogous to
`decision_classifier.py` but operating on FULL_COPILOT's own
`selected_candidate_id` and comparing against a *re-derived* reference
decision computed by re-running the oracle's logic pattern (not its code)
against the copilot's catalogue.

## 4. Module responsibilities and signatures

**Stage B status: implemented.** §4.1-§4.4 below are updated to the
as-implemented signatures and the resolved constraint-boundary decision;
§4.5 onward (Stage C+) remains specification only.

### 4.0 The PERSONALIZED/FULL_COPILOT constraint-boundary decision (resolved)

The user resolved the tension this document previously flagged (§6, and
`docs/implementation_completion_gap_analysis.md` §4/§14) without modifying
the frozen `configs/personalized.yaml` or `docs/experiment_protocol.md`:

- **Universal software-validity checks** -- schema validation, invalid
  numerical values, malformed candidates, invalid units, and
  calculation-error handling -- are **not** the experimental hard-constraint
  module. They apply to every configuration that runs the decision engine
  at all. Implemented as `src/decision_engine/validity.py`.
- **The experimental hard-constraint module** (financial domain rules, e.g.
  "you can't repay a loan you don't have") is config-gated by the caller:
  disabled for PERSONALIZED, enabled for FULL_COPILOT -- exactly matching
  the existing, frozen `ModuleToggles.use_constraints` values already set
  in `configs/personalized.yaml` (`false`) and `configs/full_copilot.yaml`
  (`true`). Implemented as `src/decision_engine/hard_constraints.py`, an
  independent module with **no knowledge of `ConfigurationName` at all** --
  it has no built-in notion of "am I allowed to run"; the caller decides
  whether to invoke it, per `ModuleToggles.use_constraints`. Verified by
  `tests/test_decision_engine_constraints.py::test_hard_constraints_module_has_no_default_activation_hook`.
- **Candidate scoring** (`src/decision_engine/scoring.py`) always runs for
  both PERSONALIZED and FULL_COPILOT and never itself makes a feasibility
  judgment: every `CandidateEvaluation` it returns has `feasible=True`,
  `hard_constraint_violations=[]` -- feasibility is only ever changed by
  `hard_constraints.apply_hard_constraints`, when the caller chooses to run
  it.

### 4.1 `src/decision_engine/candidates.py` (Stage B -- implemented)

```python
def generate_candidates(scenario_type: ScenarioType) -> list[Candidate]:
    """Thin wrapper over src.models.candidate.get_candidates. No LLM call."""
```

### 4.2 `src/decision_engine/validity.py` (Stage B -- implemented, new since the original sketch)

Not in the original Stage B sketch; added to implement §4.0's
software-validity/hard-constraint split.

```python
class ValidityError(BaseModel):
    code: str          # MALFORMED_CANDIDATE | INVALID_NUMERICAL_VALUE | CALCULATION_ERROR | INVALID_UNIT
    candidate_id: str
    detail: str

def check_candidate_evaluation(evaluation: CandidateEvaluation, scenario_type: ScenarioType) -> list[ValidityError]:
    """Only checks candidate_id catalogue membership -- CandidateEvaluation's
    own Field(ge=0, le=1) score constraints already reject NaN/out-of-range
    scores at construction, so re-checking that here would be dead code."""

def check_candidate_context(context: CopilotCandidateContext) -> list[ValidityError]:
    """Checks financial_amount (finite, >= 0) and currency == "INR" --
    fields CopilotCandidateContext leaves intentionally unconstrained at
    the schema level."""

def check_all(evaluations, scenario_type, contexts=None) -> list[ValidityError]: ...
```

### 4.3 `src/decision_engine/hard_constraints.py` (Stage B -- implemented)

```python
def apply_hard_constraints(
    evaluations: list[CandidateEvaluation],
    user: User,
    scenario_type: ScenarioType,
) -> tuple[list[CandidateEvaluation], list[ConstraintRecord]]:
    """Returns (evaluations with feasibility updated, every rule's
    ConstraintRecord -- including non-binding ones). A candidate with no
    declared rule for its scenario_type is always left feasible (an
    always-available fallback by design)."""

HARD_CONSTRAINT_RULES: dict[ScenarioType, list[str]]  # every rule ID checked per scenario type
```

Each rule is a `(rule_id, description, predicate)` tuple keyed by
candidate_id, rule IDs prefixed `CP_` (e.g. `CP_D_HC1`) to stay visually
distinguishable from the oracle's `D_HC1`-style IDs in any report showing
both. Independently designed for the copilot's own candidate set (see
`docs/catalogue_bridge_design.md` for how that set diverges from the
oracle's) -- not copied from `src/decision/`.

### 4.4 `src/decision_engine/scoring.py` and `ranking.py` (Stage B -- implemented)

```python
# scoring.py
def score_candidates(user: User, scenario_type: ScenarioType) -> list[CandidateEvaluation]:
    """Pure function: no I/O, no LLM. Every score in [0,1] via the frozen
    CandidateEvaluation schema's own Field(ge=0, le=1) bounds. Independently
    formulated per candidate (not copied from src/decision/
    candidate_evaluator.py); reuses that module's documented pattern
    (four independently-reported components, a _clip01 helper, named
    assumption constants) and, where stated inline, its documented
    conceptual assumptions (e.g. ASSUMED_ANNUAL_RETURN by risk tolerance) --
    permitted reuse under Stage A, Decision 1."""

# ranking.py
def rank(evaluations: list[CandidateEvaluation], scenario_type: ScenarioType) -> tuple[str | None, list[str], list[str], RankingAbstentionReason | None]:
    """Lexicographic key over feasible candidates only (maximize
    goal_alignment, minimize suitability, maximize financial_objective,
    maximize liquidity), tie-break via src.models.candidate.catalogue_order.
    Mirrors, does not import, src/decision/ranking.py's documented pattern."""
```

Deterministic financial tools scoring.py depends on live under
`src/decision_engine/tools/` (`cash_flow.py`, `liquidity.py`,
`debt_to_income.py`, `retirement_projection.py`) -- not in the original
sketch's package layout (§1), added because scoring needed reusable,
independently-testable arithmetic primitives rather than inlining them.

**Verification (property test, run against the real 1000-user synthetic
population, all 5 scenario types = 5,000 cases):** every case either
decides or reaches an explicit `RankingAbstentionReason` -- never neither.
With the experimental hard-constraint module enabled (the FULL_COPILOT
path), 0 of 5,000 cases abstained (every user retained at least one
feasible candidate per scenario type), while the module did genuinely
reject candidates (190-1,232 per scenario type across the population,
confirming it is not a no-op).

### 4.5 Retrieval/evidence grounding (Stage C -- implemented, relocated from this sketch)

The original sketch above (`GroundingIndex` under `src/decision_engine/`)
is **superseded**: Stage C's own instructions required retrieval to stay
decoupled from decision-engine/agent code, so the implementation lives
under `src/retrieval/` instead, as a standalone subsystem any future agent
can call directly -- not something only `src/decision_engine/` can reach.
Full specification: `docs/retrieval_integration_spec.md`. Summary:

```python
# src/retrieval/adapter.py
class RetrievalAdapter:
    """Caches one BM25Index per instance (built once, lazily, not per
    call). A corpus-load failure is cached too -- every subsequent
    retrieve() call returns UNAVAILABLE immediately, not a retried load."""
    def __init__(self, raw_dir: Path = DEFAULT_RAW_DIR): ...
    def retrieve(self, query: str, top_k: int = 5) -> EvidenceBundle:
        """Never raises for an expected failure mode: empty query / invalid
        top_k -> FAILURE; missing/empty corpus -> UNAVAILABLE; an
        unexpected exception during the query -> FAILURE. Returns the
        existing RetrievalResult list converted into the typed
        RetrievedEvidence contract (src/retrieval/evidence.py) -- not the
        frozen src.models.artifacts.Evidence, which has no room for this
        subsystem's provenance fields; that conversion is future agent-work
        (Stage G), not performed here."""
```

`Evidence` (the frozen schema) is not constructed anywhere in Stage C --
nothing in `src/retrieval/` imports `src.models.artifacts`.

### 4.6 Personalization/profile context (Stage D -- implemented, broader scope than this sketch)

The original sketch above (`ProfileInputs`/`extract_profile_inputs` under
`src/decision_engine/`, scenario-keyed via `Scenario.required_information`)
is **superseded**: the user's actual Stage D instructions asked for a
general-purpose profile-context subsystem, not one keyed to a specific
scenario's declared field needs, and required it to stay independent of
the decision engine's own package (no new file was added under
`src/decision_engine/` in this stage). Full specification:
`docs/personalization_integration_spec.md`. Summary:

```python
# src/personalization/profile.py
def validate_profile(data: dict) -> ProfileValidationResult:
    """Never raises. Reports missing/invalid/unknown fields separately;
    never imputes a value."""

def normalize_profile(user: User) -> User:
    """The only normalization performed: deterministic loans/
    financial_goals reordering. No value is changed."""

# src/personalization/features.py
def compute_features(user: User, included_fields: frozenset[str] | None = None) -> DerivedProfileFeatures:
    """Reuses src.decision_engine.tools.* directly -- no reimplemented
    formula. A feature is None (and named in .unavailable) iff a
    prerequisite field was excluded from included_fields."""

# src/personalization/context.py
class ProfileFieldScope(BaseModel):
    """A validated subset of PROFILE_DATA_FIELDS. full() is the default."""

def assemble_profile_context(user: User, scope: ProfileFieldScope | None = None, dataset_provenance: dict | None = None) -> PersonalizationContext:
    """Deterministic. included_profile_fields/excluded_profile_fields
    always exactly partition PROFILE_DATA_FIELDS."""
```

A future scenario-aware extraction layer (filtering a
`PersonalizationContext` down to exactly `Scenario.required_information`)
remains unimplemented and is explicitly noted as a limitation in
`docs/personalization_integration_spec.md` section 11 -- it was not
required by Stage D's actual instructions and was not added speculatively.

### 4.7 `src/decision_engine/abstention.py` (Stage E)

Specified in section 8. (The earlier sketch here used types that were never
built -- `CopilotCandidate`, `ProfileInputs`, `CopilotDecision` -- and is
replaced.)

### 4.8 `src/explanation/assemble.py`, `render.py` (Stage F2)

Implemented differently: see `docs/explanation_faithfulness_spec.md`, which
supersedes the sketches in 4.8 and 4.9. No LLM rendering step exists.

```python
def assemble_audit_artifact(
    decision: CopilotDecision,
    evidence: list[Evidence],
    tool_traces: list[ToolTraceEntry],
    constraints: list[ConstraintRecord],
    configuration: ConfigurationName,
) -> AuditArtifact:
    """Pure data assembly -- every field sourced from an argument, nothing
    invented, nothing re-derived. This function's test is a structural
    round-trip: given hand-constructed inputs, the output's fields equal
    those inputs, field for field."""

def render_communication_artifact(
    audit: AuditArtifact,
    llm_client: OllamaLLMClient,
) -> CommunicationArtifact:
    """The ONLY function in src/explanation/ that calls an LLM. Its prompt
    template receives *only* a serialized view of `audit` -- never the raw
    User object, never the raw retrieved text beyond what's already in
    audit.retrieved_evidence, never anything the pipeline didn't already
    compute. Every NumericalClaim.source_field it emits must name a real
    field path inside `audit` (checked by src.evaluation.faithfulness, not
    trusted here)."""
```

### 4.9 `src/evaluation/faithfulness.py` (Stage F2, D2 Test E)

```python
def check_claim_support(comm: CommunicationArtifact, audit: AuditArtifact) -> dict:
    """Returns {"supported_claims": int, "total_verifiable_claims": int,
    "unsupported": list[str], "faithfulness_score": float}. A claim is
    supported iff its source_field resolves to a matching value inside
    `audit`. This is the computation docs/evaluation_protocol.md's D2 Test E
    specifies -- not previously implemented anywhere in the repository."""
```

### 4.10 `src/audit/log.py` (Stage F, implemented)

Implemented as `CopilotAuditRecord` and `persist_audit_record`, not the sketch
below: `AuditArtifact` cannot represent an ERROR outcome or unbounded BM25
scores. See `docs/end_to_end_integration_spec.md` section 6.

```python
def persist_audit_artifact(artifact: AuditArtifact, experiment_id: str, results_dir: Path) -> Path:
    """Thin wrapper over src.utils.save_json, writing to
    results/audit/<configuration>/<experiment_id>.json -- a new, additive
    results subdirectory, parallel to results/raw/."""
```

## 5. Pipeline flow (full, for FULL_COPILOT; subsets for other configs)

The deterministic path (steps 2-9 and 13) is implemented in
`src/pipeline/copilot.py`; see `docs/end_to_end_integration_spec.md`. The LLM
steps (1, 10, 12) and steps 11 and 14 are not.

```
run(experiment_input, profile, run_id, execution_metadata):
  1.  category = interpret_intent(experiment_input.question)        # LLM call 1; must equal experiment_input.scenario_type
                                                                      # in the vast majority of cases -- a mismatch is itself
                                                                      # logged, not silently overridden
  2.  bundle = RetrievalAdapter().retrieve(question, top_k=...) if use_rag else None   # src/retrieval/adapter.py (Stage C)
  3.  context = assemble_profile_context(profile) if use_personalization else None   # src/personalization/context.py (Stage D)
  4.  candidates = candidates.generate(scenario_type)
  5.  tool_traces = run deterministic tools, if use_tools             # scoring.py's inputs
  6.  survivors, constraint_records = hard_constraints.apply(...) if use_constraints else (candidates, [])
  7.  scored = [scoring.score(c, ...) for c in survivors]
  8.  ranked = ranking.rank(scored)
  9.  decision = abstention.decide(ranked, profile_inputs, experiment_input, evidence)
  10. framed = frame_candidate_in_nl(decision)                        # LLM call 2, wording only
  11. audit = assemble.assemble_audit_artifact(decision, evidence, tool_traces, constraint_records, configuration)
  12. comm = render.render_communication_artifact(audit, llm_client)  # LLM call 3
  13. audit.log.persist_audit_artifact(audit, experiment_id, results_dir)
  14. return ExperimentOutput(..., decision=..., evidence=evidence, artifacts=[...], ...)  # frozen schema, unchanged
```

RAG skips steps 3, 5, 6, 9's profile/constraint branches. PERSONALIZED skips
step 6 only (per the already-frozen Configuration 3 definition). 
PERSONALIZED_LITE (if approved) skips steps 5 and 6.

## 6. Configuration definitions (implemented in Stage G, 2026-12-11)

> **Current definitions: `docs/configuration_spec.md`.** The PERSONALIZED retrieval
> question in footnote \*\* below is resolved as **on** (availability gate only),
> following the frozen YAML. The text below is the Stage A record.

The user's Stage A message gave explicit, precise definitions for all five
configuration names. These **supersede** this document's and the gap
analysis's earlier, tentative PERSONALIZED_LITE proposal (which had
`use_rag: true`) in one respect: PERSONALIZED_LITE is now explicitly defined
as a **controlled profile-context ablation with no retrieval** --
`use_rag: false`. `ModuleToggles` already has every field needed to express
all five configurations; no schema change is required.

| Field | BASELINE | RAG | PERSONALIZED_LITE | PERSONALIZED | FULL_COPILOT |
|---|---|---|---|---|---|
| `use_rag` | false | true | **false** | true\*\* | true |
| `use_tools` | false | false | false | true | true |
| `use_personalization` | false | false | true | true | true |
| `use_constraints` | false | false | false | false\*\*\* | true |
| `use_candidate_catalogue` | false | false | false | true | true |

\*\* The user's Decision 2 states retrieval is "not included unless the
existing configuration design explicitly requires otherwise, with the
intended separation documented." The existing, frozen
`configs/personalized.yaml` already sets `use_rag: true`, with an inline
comment stating this was "already required by the frozen Configuration 3
definition." This is a pre-existing frozen design choice, not something
Stage A introduces or resolves -- flagged here, not silently overridden;
`configs/personalized.yaml` has not been modified.

\*\*\* **Resolved (post-Stage-A decision, see §4.0).** The tension this
footnote previously flagged -- Decision 2's prose listing "constraints"
among PERSONALIZED's capabilities vs. the frozen `configs/
personalized.yaml` (`use_constraints: false`) and `docs/
experiment_protocol.md` (hard constraints as FULL_COPILOT-only) -- is
resolved in favor of **preserving the existing frozen configuration and
protocol unchanged**: `use_constraints` stays `false` for PERSONALIZED. The
word "constraints" in Decision 2's PERSONALIZED description is satisfied by
the **universal software-validity checks** (`src/decision_engine/
validity.py`), which run for PERSONALIZED too -- not by the experimental
hard-constraint module (`src/decision_engine/hard_constraints.py`), which
remains FULL_COPILOT-only. Neither `configs/personalized.yaml` nor
`docs/experiment_protocol.md` was modified.

## 7. Constraint semantics

A hard constraint rule returns `True` (candidate survives) or `False`
(candidate rejected, `rule_id` recorded in both
`CopilotCandidate.hard_constraint_violations` and a `ConstraintRecord` with
`binding=True`). A rule that was checked but did not reject anything is
still recorded, with `binding=False` and empty `violated_by` -- this is what
makes `AuditArtifact.constraints` a complete trace, not just a list of
failures, matching the schema's own field description.

## 8. Abstention semantics (Stage E -- implemented 2026-12-11)

Implements the approved resolution of Decision #3
(`docs/paper_revision/unresolved_decisions.md` section 3): constraint-based
abstention on fallback-only outcomes, with a primary and a sensitivity
evaluation view.

### 8.1 Substantive and fallback candidates -- approved by the author

- **Substantive candidate:** a meaningful financial action intended to address
  the user's situation. This includes "maintain" candidates that carry an
  adequacy condition, because choosing them is a positive finding that no
  change is needed.
- **Fallback candidate:** a generic default or holding action that does not act
  on the question asked, for use when a meaningful recommendation cannot be
  justified.

Classification is by purpose. Having a hard-constraint rule is recorded but
does not decide it. The catalogue stores IDs only; purposes below are read from
the IDs, `scoring.py` and `docs/catalogue_bridge_design.md`. No result or
agreement figure was used.

| # | Candidate ID | Rule | Purpose | Class | Reason |
|---|---|---|---|---|---|
| | **BUDGETING** | | | | |
| 1 | `maintain_current_budget` | yes | Keep a budget that already works | substantive | Conditional finding: requires non-negative cash flow |
| 2 | `reduce_discretionary_spending` | no | Cut non-essential spending | substantive | Concrete action that improves cash flow |
| 3 | `increase_monthly_savings` | yes | Save more each month | substantive | Concrete action |
| 4 | `reduce_savings_target` | no | Lower the savings goal when expenses take most income | substantive (borderline) | Changes the plan in response to a specific condition; code calls it "a last-resort lever, not a default" |
| | **DEBT_PRIORITIZATION** | | | | |
| 5 | `repay_high_interest_debt` | yes | Direct money to the costliest debt | substantive | Concrete action |
| 6 | `repay_low_interest_debt` | yes | Pay down cheaper debt | substantive | Concrete action |
| 7 | `split_between_debt_and_savings` | yes | Divide money between repayment and savings | substantive | Concrete allocation |
| 8 | `maintain_cash` | no | Hold cash; neither repay nor invest | **fallback** | Holding action; code calls it the "do neither" option |
| 9 | `invest_surplus` | yes | Invest spare money instead of repaying | substantive | Concrete action |
| | **EMERGENCY_FUND** | | | | |
| 10 | `build_to_3_months` | yes | Reach 3 months of expenses | substantive | Concrete target |
| 11 | `build_to_6_months` | yes | Reach 6 months of expenses | substantive | Concrete target |
| 12 | `maintain_current_level` | yes | Keep an adequate fund | substantive | Conditional finding: requires at least 3 months |
| 13 | `increase_monthly_contribution` | no | Raise the rate of contribution | substantive | Concrete action; a rate target rather than a coverage target |
| | **INVESTMENT_ALLOCATION** | | | | |
| 14 | `conservative_allocation` | no | Invest at about 20% equity | substantive | A specific allocation matched to low risk or short horizon |
| 15 | `moderate_allocation` | yes | Invest at about 50% equity | substantive | Specific allocation |
| 16 | `growth_allocation` | yes | Invest at about 80% equity | substantive | Specific allocation |
| 17 | `preserve_liquidity` | no | Keep money accessible because of a stated liquidity need | substantive | Responds to a user-stated condition: its goal alignment is the share of savings tied up by `liquidity_requirements`, and is zero without one |
| 18 | `debt_first` | yes | Repay debt before investing | substantive | Redirects money to a concrete action |
| | **RETIREMENT** | | | | |
| 19 | `increase_retirement_contribution` | yes | Contribute more toward retirement | substantive | Concrete action |
| 20 | `maintain_contribution` | yes | Continue an on-track plan | substantive | Conditional finding: requires being on track |
| 21 | `delay_retirement` | yes | Retire later | substantive | Concrete plan change |
| 22 | `reduce_retirement_target` | no | Aim for lower retirement spending | substantive | Concrete plan change that closes the gap; has a reference equivalent |
| 23 | `increase_current_savings` | yes | Save more generally | substantive | Concrete action |

Totals: 22 substantive, 1 fallback (`maintain_cash`), written out as the
constant `FALLBACK_CANDIDATES` in `abstention.py`.

### 8.2 Outcome definitions and reachability

Let F = feasible candidates after hard constraints, S = substantive candidates.

- **Candidate rejection** (per candidate, not an outcome): a hard constraint
  sets `feasible=False`. **It causes no abstention while F contains a member of
  S.**
- **No feasible candidate:** F is empty.
- **Fallback-only:** F is non-empty and contains no member of S.
- **Fallback selected:** F contains a member of S but ranking puts a fallback
  first. A DECISION, flagged `selected_is_fallback=true`.
- **Substantive decision:** ranking puts a member of S first.

| Scenario type | Survives maximum rejection | Constraint abstention |
|---|---|---|
| BUDGETING | `reduce_discretionary_spending`, `reduce_savings_target` | unreachable |
| DEBT_PRIORITIZATION | `maintain_cash` only | **reachable: savings <= 1000** |
| EMERGENCY_FUND | `increase_monthly_contribution` plus at least one coverage candidate | unreachable |
| INVESTMENT_ALLOCATION | `conservative_allocation`, `preserve_liquidity` | unreachable |
| RETIREMENT | `reduce_retirement_target` | unreachable |

F is never empty with the current catalogue.

The fallback is ranked like any other candidate and can win:

- `maintain_cash` (goal alignment = emergency-fund gap) outranks the options of
  a borrower with savings > 1000 when that gap exceeds both `a` and `1 - a`,
  where `a` = highest APR / 0.25, clipped to [0, 1].

Scoring, ranking and the catalogue are not changed.

### 8.3 Decision flow

Checks run in this order; the first that triggers determines the result. Hard
constraints run before check 3 and only filter candidates.

| # | Check | Result | `abstention_reason` (frozen token) | `provenance` additions |
|---|---|---|---|---|
| 1 | Invalid input: `validity.check_all` returns errors, or the evaluations are not exactly the catalogue for the scenario type | ERROR | -- (`error_detail`) | -- |
| 2 | Required information missing | ABSTENTION | `MISSING_REQUIRED_INFORMATION` | -- |
| 3 | No feasible candidate, or unresolved tie | ABSTENTION | `NO_VALID_CANDIDATE` (`OTHER` for a tie) | `abstention_detail` = `NO_FEASIBLE_CANDIDATE` or `UNRESOLVED_TIE` |
| 4 | Configuration requires evidence and none is available | ABSTENTION | `EVIDENCE_UNAVAILABLE` | -- |
| 4b | Stage I, Task 3C: relevant retrieved evidence numerically contradicts a required scoring premise (`src.retrieval.grounding.PREMISES` -- RETIREMENT only today) | ABSTENTION | `OTHER` | `abstention_detail` = `PREMISE_CONTRADICTED`, `premise_id`, `assumed_value_pct`, `evidence_ids` |
| 5 | FULL_COPILOT and fallback-only | ABSTENTION | `NO_VALID_CANDIDATE` | `abstention_detail` = `FALLBACK_ONLY`, `fallback_candidate_id` |
| 6 | Otherwise | DECISION | -- | `selected_is_fallback` (bool) |

"No feasible substantive candidate" is checks 3 and 5 together: 3 when nothing
at all survives, 5 when only fallbacks do. Check 5 follows the evidence check so
that the sensitivity view never overrides a second reason to abstain.

**Confidence-based abstention is disabled.** `confidence` is `None`,
`LOW_CONFIDENCE` is never emitted, and no formula or threshold is defined.
`min_confidence: 0.60` in `configs/base.yaml` is not calibrated and is not read.
Enabling it requires a separately approved formula and calibration method.

### 8.4 Required implementation changes

No file listed in either integrity manifest is edited.

| File | Content |
|---|---|
| `src/decision_engine/abstention.py` | `FALLBACK_CANDIDATES` constant; `is_fallback_only(evaluations) -> bool`; `decide(...) -> CopilotDecisionArtifact` implementing 8.3 |
| `src/evaluation/copilot_outcomes.py` | `classify_outcome(artifact, ground_truth_record, view)` where `view` is `primary` or `sensitivity`; `summarize(outcomes)`; `report(artifacts, ground_truth_by_id)`, which always returns both views (8.6); may import the bridge |
| `src/models/decision.py` | `Decision.confidence` becomes `Optional[float]`, still required, so an audit record can state that no confidence exists |
| `tests/test_abstention.py`, `tests/test_copilot_outcomes.py` | Section 8.7 |

No `confidence.py` is built in this stage.

```python
def decide(
    *,
    scenario_id: str,
    scenario_type: ScenarioType,
    configuration: ConfigurationName,
    execution_metadata: ExecutionMetadata,
    evaluations: list[CandidateEvaluation],   # after hard_constraints, if enabled
    constraint_results: list[ConstraintRecord] | None = None,
    missing_fields: list[str] | None = None,
    invalid_fields: list[str] | None = None,
    evidence_available: bool | None = None,   # None = configuration needs no evidence
    evidence_references: list[str] | None = None,
) -> CopilotDecisionArtifact: ...
```

Reasons reuse `src.models.response.AbstentionReason`; no new enum and no
change to `contracts.py` (the fallback detail travels in `provenance`).
The completeness part of check 1 runs after check 2, because nothing can be
scored when information is missing; invalid fields and malformed candidates are
still checked first.
`abstention.py` must not import `src.decision` or the candidate bridge.

### 8.5 Errors and edge cases

| Case | Handling |
|---|---|
| Invalid or incomplete evaluation list | ERROR. An incomplete list must never look like fallback-only |
| Exception in a tool or in scoring | ERROR, never an abstention |
| F empty (impossible with today's catalogue) | Abstention with `NO_FEASIBLE_CANDIDATE`; abstention in **both** views |
| Constraints disabled (PERSONALIZED) | Check 5 does not apply; behaviour unchanged |
| Savings exactly 1000 | Follows the existing predicate (`> 1000`): rejected |
| Fallback-only and also no evidence | Reported as `EVIDENCE_UNAVAILABLE`; abstention in both views |

### 8.6 Evaluation views and outputs

Both views are computed from the same stored artifacts. Nothing is re-run and
the artifacts are not rewritten.

| Copilot artifact | Primary view | Sensitivity view |
|---|---|---|
| DECISION, candidate has a reference equivalent | decision; `agree` / `disagree` | same |
| DECISION, no reference equivalent | decision; `not_applicable:no_reference_equivalent` | same |
| ABSTENTION `FALLBACK_ONLY` | **abstention**; `not_applicable:copilot_abstained` | **decision** on `fallback_candidate_id`; `not_applicable:no_reference_equivalent` |
| Any other ABSTENTION | abstention; `not_applicable:copilot_abstained` | same |
| ERROR | error; `not_applicable:error` | same |

The fallback has no reference equivalent, so **the two views give
the same agreement figure**. They differ only in the decision and abstention
counts and the 2x2 abstention table.

For a decision where the reference policy abstained, agreement is
`not_applicable:ground_truth_abstains`; this is checked before the equivalence
lookup (same order as `metrics.score_scenario`).

Agreement = agree / (agree + disagree). `not_applicable` cases are in neither
term, are never counted as disagreement, and are never dropped from the
report. If the denominator is 0 the value is reported as undefined.

Each view reports, overall and per scenario type: total; errors; abstentions by
reason, with fallback-only listed separately; decisions, with the number of
fallback selections; agree; disagree; each `not_applicable` reason; agreement
with its numerator and denominator; the scoreable fraction
(agree + disagree) / total; and a 2x2 table of copilot abstention against
reference abstention. The primary view is always labelled primary, and the
two are always published together.

### 8.7 Tests and acceptance criteria

| ID | Acceptance criterion | Tests |
|---|---|---|
| A1 | Every catalogue candidate is classified, and the fallback set is exactly the approved one | Constant equals `{maintain_cash}`; all other catalogue IDs are substantive |
| A2 | A top-ranked substantive candidate yields DECISION | One per scenario type |
| A3 | Debt with only `maintain_cash` feasible yields ABSTENTION `FALLBACK_ONLY` | Savings = 1000 abstains, 1000.01 does not; `fallback_candidate_id` set, `selected_candidate_id` None |
| A4 | The other four types cannot abstain on constraints | Under the maximum-rejection profile of each, a substantive candidate survives and the result is DECISION |
| A5 | Ordinary rejection does not cause abstention | One case per scenario type with at least one rejection |
| A6 | A fallback outranking a feasible substantive candidate is a flagged DECISION | `maintain_cash` case; a winning `preserve_liquidity` is not flagged |
| A7 | Primary view treats fallback-only as abstention | Excluded from agreement numerator and denominator |
| A8 | Sensitivity view reports it as a decision | `not_applicable:no_reference_equivalent`, or `not_applicable:ground_truth_abstains`; never `agree`/`disagree` |
| A9 | Confidence abstention is off | `confidence` is None in every artifact; no path emits `LOW_CONFIDENCE` |
| A10 | Flow is ordered and deterministic | Each adjacent pair in 8.3; empty F via constructed input; ERROR is never an abstention; same input, same artifact apart from timestamps |
| A11 | Other configurations unchanged | PERSONALIZED with A3 inputs yields DECISION; existing tests pass unmodified |
| A12 | Frozen reference policy and benchmark unchanged | Both manifests verify before and after; no import of `src.decision` from `src/decision_engine/` |

These are software tests, not evidence of financial validity. Stage E does not
wire the pipeline into an agent (Stage G) and runs no experiment.

### 8.8 Open questions

- **Q1 (resolved).** The author approved `maintain_cash` as the only fallback.
  Constraint abstention exists only because of this one classification.
- **Q2.** Constraint abstention is reachable in one of five scenario types. This
  is a limitation to report; changing it would need a versioned catalogue or new
  constraint rules.
- **Q3.** A fallback can outrank a feasible substantive candidate, although its
  definition says it is for when no meaningful recommendation is justified.
  Implemented: kept as a flagged decision, and the count is reported. Abstaining would
  go beyond the approved rule; re-ranking would change ranking.
- **Q4.** The one reachable abstention uses the same savings threshold as the
  reference policy (finding F-3), so matching abstentions are not independent
  evidence.
- **Q5 (resolved).** `Decision.confidence` now accepts an explicit `None`.
- **Q6 (for Stage G).** `decide` takes `missing_fields`, `invalid_fields` and
  `evidence_available` from its caller. Deriving them from raw input and
  retrieval status, and turning tool or scoring exceptions into ERROR
  artifacts, belongs to pipeline wiring.

## 9. Explanation-generation requirements

1. `render_communication_artifact`'s LLM prompt is built from a serialization
   of `AuditArtifact` only -- no other data source.
2. Every `NumericalClaim` must carry a `source_field` that
   `check_claim_support` can resolve.
3. `constraint_claims` text may only describe `ConstraintRecord`s actually
   present in the artifact passed in.
4. No prompt in this module asks the model to "explain your reasoning" or
   "think step by step" about anything not already in the structured
   `AuditArtifact` -- this is the architectural commitment stated in
   `docs/architecture.md` ("explanations are assembled, not asked for"),
   made literally enforceable by this function's signature only accepting
   `AuditArtifact`, never the original free-text question or profile.

## 10. Audit requirements

Every `ExperimentOutput` produced by RAG/PERSONALIZED/FULL_COPILOT (once
implemented) is accompanied by a persisted `AuditArtifact` under
`results/audit/<configuration>/<experiment_id>.json`. BASELINE is
unaffected -- it has no audit artifact by design (Layer 5 is not implemented
for a question-only configuration), consistent with the current manuscript.

## 11. Testing specifications

| Module | Unit tests | Integration tests |
|---|---|---|
| `candidates.py` | catalogue completeness per scenario type | n/a |
| `hard_constraints.py` | each rule, both branches (survive/reject) | candidates → constraint filter |
| `scoring.py` | every score in [0,1]; matches a hand-computed example | constraint filter → scoring |
| `ranking.py` | lexicographic order respected; deterministic tie-break | scoring → ranking |
| `grounding.py` | empty query, failed index load | retrieval → evidence artifact |
| `src/personalization/*.py` (Stage D, implemented) | 48 tests: validation/normalization/fingerprint, feature correctness/prerequisites/zero-denominator, context assembly/partition/determinism, AST independence | profile → `PersonalizationContext` → (future) decision pipeline, not yet wired |
| `abstention.py` | section 8.7 | evidence/profile/candidates → decision |
| `assemble.py` | structural round-trip | decision artifact → explanation |
| `render.py` | mocked LLM client, deterministic prompt construction | decision artifact → audit log |
| `faithfulness.py` | a claim with a valid/invalid `source_field`, both branches | n/a |
| Full pipeline | n/a | full pipeline, per configuration, mocked LLM |

Adversarial/edge-case tests (missing profile data, contradictory profile
data, incomplete financial information, no feasible candidates, all
candidates rejected, conflicting retrieved documents, no retrieval results,
retrieval failure, model failure, invalid structured output, financial
calculation edge cases -- e.g. zero income, hard-constraint violations, low
confidence, abstention, unsupported question, out-of-scope question,
malformed input) are distributed across the module tests above, each owned
by whichever module is responsible for that failure mode (e.g. "retrieval
failure" belongs to `grounding.py`'s tests, not a separate adversarial test
file) -- this avoids duplicating the same scenario in two places.

Reproducibility tests: every deterministic module above gets a
fixed-input/fixed-output test (same pattern as
`tests/test_ground_truth.py::test_regenerating_...is_byte_identical`);
`make_experiment_id`'s existing determinism guarantee is unchanged and needs
no new test.

## 12. Integration acceptance criteria

1. `experiments/run_experiment.py` dispatches to RAG/PERSONALIZED/FULL_COPILOT
   with **zero modification** to that file.
2. `tests/test_experiment_contracts.py`'s existing fairness tests
   (profile-isolation, no-mutation) continue to pass unmodified against the
   new, real implementations -- these tests were written against the
   contract, not the stub, so this is a meaningful regression check, not a
   formality.
3. BASELINE's 35-scenario pilot results are byte-identical before and after
   this entire body of work (checksum the `results/raw/baseline/` directory
   before Stage A and after Stage H).
4. No new configuration is run against any scenario until the separate
   protocol-approval step named in the gap analysis §15 is completed.
