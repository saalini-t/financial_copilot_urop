# Retrieval Integration Specification (Stage C)

Companion to `docs/full_copilot_implementation_spec.md` and
`docs/implementation_completion_gap_analysis.md`. Documents the
evidence-grounding and retrieval subsystem built in Stage C: a reusable,
tested, provenance-preserving layer over the existing standalone BM25
retrieval infrastructure, usable by a future RAG or FULL_COPILOT agent
without coupling retrieval to the oracle, baseline, or decision-engine
code.

**This is an implementation and technical-verification stage, not an
experimental evaluation stage.** Nothing in this document, or in the code
it describes, wires retrieval into `src/agents/rag.py` or
`src/agents/full_copilot.py` (both remain unmodified `build_stub_output(...)`
stubs), and nothing here claims end-to-end grounding faithfulness has been
measured. That remains unmeasured until a separately-approved experiment
runs an agent that actually calls this subsystem.

## 1. Architecture

```
src/retrieval/
  corpus.py        -- (existing, unchanged) PyMuPDF extraction + per-page chunking from raw/ PDFs
  bm25_index.py     -- (existing, unchanged) BM25Okapi wrapper, deterministic tie-break by chunk_id
  evidence.py        -- NEW: typed RetrievedEvidence / EvidenceBundle / RetrievalStatus contracts
  provenance.py        -- NEW: hand-verified per-document metadata + corpus fingerprinting
  validation.py          -- NEW: evidence/bundle integrity checks, independent of the schema
  adapter.py               -- NEW: RetrievalAdapter, the one stable entry point for future agents
```

Nothing under `src/retrieval/` imports from `src.decision` (the oracle),
`src.decision_engine` (the copilot's independent decision engine), or
`src.agents` (any agent, including the frozen BASELINE) --
`tests/test_retrieval_independence.py` checks this by AST, the same
pattern already used for Stage A/B's oracle-isolation guarantees. The
subsystem only retrieves, ranks, and structures text; it never makes a
financial decision, ranks a financial recommendation, enforces a financial
constraint, or generates advice -- `RetrievedEvidence`/`EvidenceBundle`
have no field resembling one (checked by
`tests/test_retrieval_adapter.py::test_retrieval_subsystem_exposes_no_decision_or_recommendation_fields`).

`corpus.py` and `bm25_index.py` are **unchanged** from the existing,
already-tested implementation (`tests/test_retrieval_corpus.py`,
`tests/test_retrieval_bm25.py`, both still passing, both still part of the
full suite) -- Stage C did not rebuild the BM25 system; it wraps it.

## 2. Retrieval interface (existing, reused)

`BM25Index.query(query_text: str, top_k: int = 5) -> list[RetrievalResult]`
is the only retrieval method (no embeddings, no vector database, no
hybrid pipeline, no new retrieval algorithm -- none added in this stage).
It already provides, and the adapter preserves rather than reimplements:

- Configurable top-k.
- Deterministic ordering: BM25 score descending, tie-break by ascending
  `chunk_id` (never insertion order).
- `ValueError` on an empty/whitespace-only query or a non-positive
  `top_k` -- the adapter (section 6) turns these into explicit `FAILURE`
  bundles rather than letting them propagate as exceptions.
- `RetrievalResult(query, doc_id, chunk_id, rank, score, text)` -- the
  existing, unchanged evidence-only record the adapter converts into the
  richer `RetrievedEvidence` contract (section 3).

## 3. Evidence contract

`src/retrieval/evidence.py::RetrievedEvidence` -- one retrieved chunk,
every provenance field this 5-document corpus actually supports:

| Field | Source | Notes |
|---|---|---|
| `evidence_id` | = `chunk_id` | Already stable/unique per `corpus.py`'s own chunk-ID scheme |
| `document_id`, `chunk_id` | `BM25Index`/`corpus.py` | Unchanged |
| `source_title` | `provenance.py`, transcribed from each doc's own page-1 text | `None` if not confidently extractable |
| `source_publisher` | `provenance.py`, from `docs/dataset_cards/financial_corpus.md`'s audit | `None` for 1 of 5 documents (unconfirmed) |
| `source_url` | `provenance.py`, from the dataset card | Always present for these 5 documents |
| `publication_date` | `provenance.py` | **PDF metadata creation date**, explicitly not a verified real-world publication date |
| `document_version` | `provenance.py` | `None` for 4 of 5 (no stated edition); "third edition" for the AMFI investor guide |
| `page_number` | parsed from `chunk_id` | Single page number; this corpus has no multi-page chunks, so no page *range* exists to report |
| `retrieved_text`, `retrieval_score`, `retrieval_rank` | `BM25Index` | Unchanged |
| `retrieval_method` | adapter | e.g. `"BM25Okapi(k1=1.5, b=0.75)"` |
| `corpus_fingerprint` | `provenance.corpus_fingerprint()` | Section 7 |
| `provenance` (free-form dict) | adapter | `licence_status` (always `"unverified"` for this corpus), `publisher_confirmed`, `retrieved_date` |

Distinct from, and not a replacement for, the leaner `src.models.artifacts.
Evidence` that a frozen `ExperimentOutput` ultimately carries -- that
schema has no room for this record's retrieval-specific provenance.
Converting a `RetrievedEvidence` into an `Evidence` is future agent-work
(section 13), not performed by anything in this stage.

**No fabricated metadata.** Every `None` above is a genuine "this corpus
does not support this field," not an omission -- see
`docs/dataset_provenance_audit.md`'s and this corpus's own dataset card for
the per-document inspection each value is drawn from.

## 4. Evidence bundle and statuses

`src/retrieval/evidence.py::EvidenceBundle` wraps one retrieval call:
`query`, `status`, `error_code`/`error_detail`, `evidence` (list), 
`total_retrieved`, `requested_top_k`, `retrieval_config`,
`corpus_fingerprint`, `corpus_provenance`, `retrieved_at`.

Four statuses, enforced mutually exclusive by a `model_validator`
(`RetrievalStatus`, mirroring `src.decision_engine.contracts.DecisionStatus`'s
established pattern):

| Status | Meaning | `evidence` | `error_code`/`error_detail` |
|---|---|---|---|
| `SUCCESS` | Retrieval ran, found >=1 chunk | non-empty | both `None` |
| `NO_RESULTS` | Retrieval ran, found 0 chunks | `[]` | both `None` |
| `UNAVAILABLE` | The corpus/index could not be loaded at all | `[]` | `error_detail` required |
| `FAILURE` | An error occurred during the retrieval call itself (invalid input, unexpected exception) | `[]` | `error_detail` required |

A `FAILURE` or `UNAVAILABLE` bundle can never be mistaken for "ran fine,
found nothing" -- the validator raises if any status's fields are
conflated. `NO_RESULTS` is unreachable with this specific 60-chunk corpus
(every valid, non-empty query against a non-empty index returns
`min(top_k, len(chunks)) >= 1` results by `BM25Index`'s own construction)
-- kept as an explicit, typed, tested status rather than assumed
impossible, the same documented-unreachable-safety-valve pattern already
used for `src.decision_engine.ranking`'s `UNRESOLVED_TIE`.

## 5. Provenance

Audited in `docs/dataset_cards/financial_corpus.md` (full per-document
content audit, rounds 1-2) and `docs/dataset_provenance_audit.md`. Summary
per the 5 primary documents, transcribed into
`src/retrieval/provenance.py::DOCUMENT_PROVENANCE`:

| doc_id | Publisher | Confirmed? | Licence |
|---|---|---|---|
| `budgeting_how_to_plan_your_budget` | None named | No (suggestive NCFE tagline only) | unverified |
| `debt_fl_loans` | National Centre for Financial Education (NCFE) | Yes (in-body letterhead) | unverified |
| `emergency_savings` | National Centre for Financial Education (NCFE) | Yes (in-body letterhead) | unverified |
| `investment_investor_guide` | Association of Mutual Funds in India (AMFI) | Yes (signed preface) | unverified |
| `retirement_retirement_planning` | "The Palace School" (narrative/competition template) | No (non-institutional) | unverified |

**No licence or reuse permission is claimed for any document.** The
dataset card states, for every one of the 5: "no terms stated on the
document or the e-library page" -- `DocumentProvenance.licence_status`
defaults to, and stays, `"unverified"` across the board. This stage did
not re-audit licensing; it carries forward the existing, already-performed
audit's finding unchanged.

Nothing under `data/external/financial_corpus/` was modified, re-extracted,
or regenerated in this stage -- `corpus.py`/`bm25_index.py` are untouched,
and the adapter calls `build_corpus()` exactly as the existing tests
already do.

## 6. Corpus fingerprinting

`src/retrieval/provenance.py::corpus_fingerprint()`: SHA-256 over each
document's own `(doc_id, source_sha256)` pair, sorted by `doc_id` so build
order never affects the result. Changes iff a source PDF's bytes change or
a document is added/removed/fails extraction -- not on every build, and
not dependent on chunk text or chunking parameters (those are separately
recorded in the existing `corpus_manifest.json`, unchanged by this stage).
Computed once per `RetrievalAdapter` instance (section 8) and attached to
every `EvidenceBundle` and `RetrievedEvidence` it produces.

## 7. The retrieval adapter

`src/retrieval/adapter.py::RetrievalAdapter` is the one stable interface
between the existing BM25 infrastructure and any future agent:

```python
adapter = RetrievalAdapter()          # raw_dir defaults to data/external/financial_corpus/raw
bundle = adapter.retrieve(query, top_k=5)   # -> EvidenceBundle, never raises for an expected failure mode
```

- Builds the corpus + `BM25Index` **once per instance**, lazily on first
  call, not per query -- mirroring the "one index per process" design
  already sketched as `GroundingIndex` in
  `docs/full_copilot_implementation_spec.md` section 4.5 (superseded in
  package location: this lives under `src/retrieval/`, not
  `src/decision_engine/`, to keep retrieval decoupled per section 2).
- A corpus-load failure (missing `raw_dir`, every document failing
  extraction, an unexpected exception) is recorded once and every
  subsequent `retrieve()` call returns `UNAVAILABLE` immediately --
  it does not retry the failed load on every call.
- `ValueError` from `BM25Index.query()` (empty query, invalid `top_k`) is
  caught and reported as `FAILURE` with `error_code` `INVALID_QUERY` or
  `INVALID_TOP_K`.
- Any other exception during the query itself is caught and reported as
  `FAILURE` with `error_code` `UNEXPECTED_ERROR` -- nothing from this
  adapter propagates an uncaught exception for a retrieval-time failure.
- Every `EvidenceBundle` the adapter returns is run through
  `validate_evidence_bundle()` (section 9) before being returned; a
  violation there raises -- an internal invariant failure in this
  adapter's own code, never a caller-reachable input error (those are
  already explicit `FAILURE`/`UNAVAILABLE` bundles by that point).

No additional retrieval algorithm, embedding, vector database, or
cross-encoder was added -- the adapter's only retrieval call is
`BM25Index.query()`.

## 8. Determinism

For a fixed query, `top_k`, and corpus state (unchanged source PDFs):
`RetrievalAdapter.retrieve()` returns byte-identical `EvidenceBundle`
content on repeated calls (`tests/test_retrieval_adapter.py::
test_deterministic_for_identical_inputs`), including an identical
`corpus_fingerprint`. Determinism follows directly from `BM25Index`'s own
existing guarantee (deterministic scores + deterministic chunk-ID
tie-break) plus the adapter adding no randomness, I/O timing dependence,
or external calls of its own.

## 9. Validation

`src/retrieval/validation.py` checks what the Pydantic schema cannot:

- **Per record** (`validate_evidence_record`): non-empty `evidence_id`/
  `document_id`/`chunk_id`/`retrieved_text`; `chunk_id` is prefixed by
  `document_id` (document/chunk consistency); `retrieval_score` is finite.
- **Per bundle** (`validate_evidence_bundle`): no duplicate `evidence_id`
  values; `retrieval_rank` values are sequential starting at 1; 
  `retrieval_score` values are non-increasing with rank; a `SUCCESS`
  bundle always carries a `corpus_fingerprint`.

Validation never modifies what it checks -- it returns a list of
violation strings (empty = valid) and never silently repairs or drops a
record.

## 10. Testing

3 new test files, 39 tests, all exercising real retrieval code and real
corpus data (not bare instantiation):

- `tests/test_retrieval_evidence_contract.py` (18 tests): valid/invalid
  construction, every status-conflation rejection path, per-record and
  per-bundle validation checks (mismatched chunk/document ID, non-finite
  score, duplicate IDs, non-sequential ranks, non-monotonic scores,
  missing fingerprint).
- `tests/test_retrieval_adapter.py` (20 tests, against the real 5-document
  corpus): valid query, different queries return different top documents,
  stable ordering/tie-break, configurable top-k, no duplicates, 
  determinism, empty query -> `FAILURE`, invalid `top_k` -> `FAILURE`,
  missing corpus -> `UNAVAILABLE` (cached, not retried every call),
  `top_k` larger than the corpus, known/unknown document provenance,
  fingerprint order-independence and sensitivity to a changed hash,
  fingerprint matches a direct `build_corpus()` call, no decision/
  recommendation-shaped fields anywhere in the contract.
- `tests/test_retrieval_independence.py` (1 test): AST-based, asserts
  `src/retrieval/` imports nothing from `src.decision`, `src.decision_engine`,
  or `src.agents`.

Plus the existing, unchanged `tests/test_retrieval_corpus.py` (12 tests)
and `tests/test_retrieval_bm25.py` (14 tests), still passing.

**These tests demonstrate technical correctness of the retrieval/evidence
pipeline -- not financial faithfulness, relevance quality beyond the
existing 5-query manually-reviewed set in `test_retrieval_bm25.py`, or any
claim about real-world retrieval usefulness. No new relevance evaluation
was performed in this stage.**

## 11. Limitations

- **No stemming, no stopword removal** (pre-existing, documented in
  `corpus.py`/`bm25_index.py`): a measured limitation already found before
  this stage (singular/plural query-term mismatch ranking the correct
  budgeting page 4th instead of top-3). Unchanged by Stage C.
- **`NO_RESULTS` is currently unreachable**, not merely untested -- with
  this 60-chunk corpus, any valid query against a loaded index returns at
  least one result. The status exists for architectural completeness and
  for a future, larger or differently-partitioned corpus where it could
  become reachable (e.g. a per-category sub-index with a category that
  has zero chunks).
- **Document-level provenance is hand-transcribed**, not programmatically
  re-verified in this stage -- `DOCUMENT_PROVENANCE` carries forward the
  existing dataset-card audit's findings; it does not re-fetch or re-audit
  licensing, authorship, or currency of the 5 documents.
- **Licence/reuse status is unverified for all 5 documents** -- this is
  not a limitation introduced by Stage C; it is the existing, carried-
  forward state, reported accurately rather than silently dropped.
- **Corpus fingerprinting covers only source-PDF identity** (via SHA-256),
  not chunking parameters or BM25 hyperparameters -- those are already
  recorded separately in `corpus_manifest.json` (unchanged) and are not
  duplicated into the fingerprint to avoid two sources of truth for the
  same information.
- **No relevance/faithfulness claim**: the manual 5-query relevance set in
  `test_retrieval_bm25.py` remains the only human-reviewed relevance
  check anywhere in this repository. This stage adds no new relevance
  judgments.

## 12. Future RAG integration (not performed in this stage)

A future `src/agents/rag.py` implementation would construct one
module-level or per-process `RetrievalAdapter`, call `.retrieve(question,
top_k=...)` once per scenario, and convert `SUCCESS` evidence into
whatever evidence representation that agent's `ExperimentOutput` carries
(likely via a new, explicit conversion function into
`src.models.artifacts.Evidence` -- not written here). A `NO_RESULTS`,
`UNAVAILABLE`, or `FAILURE` bundle should map to an explicit abstention
(`AbstentionReason.EVIDENCE_UNAVAILABLE`, already defined in
`src.models.response`), never to a silent empty-evidence answer.

## 13. Future FULL_COPILOT integration (not performed in this stage)

Same adapter, same conversion concern as RAG, plus: a future
`src/decision_engine/grounding.py` (per the existing dependency graph's
Stage C entry in `docs/implementation_completion_gap_analysis.md`) could
be a thin wrapper that imports `RetrievalAdapter` from `src/retrieval/`
and exposes a decision-engine-flavored interface (e.g. returning
`list[Evidence]` directly) -- it would be the *only* file under
`src/decision_engine/` permitted to import from `src/retrieval/`, and it
still would not import from `src.decision`. Not created in this stage, to
avoid pre-committing to a grounding-layer interface before Stage E/F
(confidence, abstention, explanation) define what they actually need from
retrieved evidence.
