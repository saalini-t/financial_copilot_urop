# Evidence-Grounding Architecture Spec (Stage I, Task 3)

## 1. Current-state audit (before this stage)

Traced flow: question -> retrieval -> relevance assessment -> evidence
validation -> decision logic -> decision artifact -> explanation.

| Stage | Before this stage | File |
|---|---|---|
| Retrieval | BM25 over 60 chunks, returns `EvidenceBundle` with full provenance | `src/retrieval/adapter.py` (frozen) |
| Relevance assessment | **Did not exist.** No relevance threshold; a BM25 top-result from the wrong document returns `RetrievalStatus.SUCCESS` exactly like a correct one | — |
| Evidence validation | Structural only (ids, score ordering) — not topical | `src/retrieval/validation.py` (frozen) |
| Decision logic (PERSONALIZED/FULL_COPILOT) | `evidence_available = bundle.status == SUCCESS` — an availability check only; retrieved text/score never read by scoring, constraints or ranking | `src/pipeline/copilot.py` (pre-change), `src/decision_engine/scoring.py` + `hard_constraints.py` (frozen, never imported evidence) |
| Decision logic (RAG) | Passages placed verbatim in an LLM prompt; no relevance filter, no post-hoc check of what the model actually used | `src/agents/rag.py` (pre-change) |
| Decision artifact | `evidence_references` field existed in the frozen schema but no caller ever populated it | `src/decision_engine/contracts.py` (frozen) |
| Explanation | `evidence_role: Literal["availability_gate_only"]` (single value — structurally could not be anything else); explanation stated "evidence played no part," always, regardless of what was retrieved | `src/audit/log.py`, `src/explanation/generate.py` (pre-change) |
| Faithfulness verifier | `_evidence_supports` hard-coded to return `CONTRADICTED` for every record, by construction — a claim of influence could be *expressed* but was *never checked for truth*, because it could never be true | `src/evaluation/faithfulness.py` (pre-change) |

**Conclusion matching the critical-gaps audit (H1,
`docs/paper_revision/audits/critical_research_gaps.md`): this was
correctly described as an availability gate, not evidence-grounded
decision-making.** Nothing above is a bug; every file explicitly and
accurately documented its own limitation (e.g. `evidence_role`'s own field
description: "Retrieved passages played no part in scoring, constraints or
ranking"). The gap was the absence of a genuine relevance/trust/
contradiction layer and genuine evidence-to-claim traceability, not
incorrect code.

## 2. What changed, and the one design correction made along the way

**New, additive module:** `src/retrieval/grounding.py` — never mutates or
re-shapes the frozen `RetrievedEvidence`/`EvidenceBundle` (`src/retrieval/
evidence.py`, frozen); reads them and produces a separate
`BundleGroundingAssessment` sidecar.

**Per-item status** (`EvidenceStatus`): `RELEVANT_SUPPORTING`,
`IRRELEVANT`, `CONTRADICTORY`, `UNTRUSTED_SOURCE`. **Bundle-level outcome**
(`GroundingOutcome`, derived, covers all 7 required cases):
`RELEVANT_SUPPORTING`, `IRRELEVANT_ONLY`, `CONTRADICTORY`,
`UNTRUSTED_SOURCE_ONLY`, `MISSING`, `RETRIEVAL_UNAVAILABLE`,
`RETRIEVAL_FAILURE`.

**Relevance ground truth is document-topic-level**, declared
independently in `SCENARIO_DOCUMENT` (one of the 5 corpus documents per
`ScenarioType`, matching `docs/dataset_cards/financial_corpus.md`'s own
"one document per scenario type" corpus design) — not derived from BM25
scores, so it can catch a wrong-document top result instead of
rubber-stamping it.

**Trust ground truth** (`UNCONFIRMED_PUBLISHER_DOCUMENTS`) is transcribed
from `src/retrieval/provenance.py`'s own `publisher_confirmed` field (kept
in sync by `tests/test_retrieval_grounding.py::test_sync_with_provenance_py_unconfirmed_publishers`),
and takes priority over topic relevance: a topically-relevant passage from
an unconfirmed-publisher document is flagged `UNTRUSTED_SOURCE`, not
silently folded into `RELEVANT_SUPPORTING`.

**Contradiction detection** (`detect_contradiction`) is a narrow,
explicitly labeled heuristic: two relevant items from *different*
documents each asserting a percentage figure, with disjoint figure sets.
It cannot verify the two figures describe the same underlying concept.
On the real 5-document, one-document-per-topic corpus, two items can
never *both* be `RELEVANT_SUPPORTING` for the same scenario, so this path
is wired and tested (`tests/test_retrieval_grounding.py`, via a synthetic
fixture) but structurally unreachable on a real retrieval today — see
`corpus_quality_report.md`'s improvement proposal #2.

### The design correction: relevance does not gate abstention

The first implementation of this stage made `evidence_available` (the
`EVIDENCE_UNAVAILABLE` abstention gate in `src/decision_engine/
abstention.py::decide`, called from `src/pipeline/copilot.py`) depend on
*topical relevance* (`grounding.has_relevant_supporting`) rather than
mere retrieval success. This immediately broke roughly 90 existing tests:
many fixture questions are generic enough that BM25 returns an
off-topic top-k, which would now abstain where it previously decided.

That is exactly backwards relative to this task's own Step 5 requirement:
*"Irrelevant evidence does not influence decisions."* Making retrieval's
*topical content* able to flip a DECISION into an ABSTENTION is evidence
influencing the decision — the opposite of the intended, additive
design. **The fix:** `evidence_available` was reverted to its original
meaning, `bundle.status == RetrievalStatus.SUCCESS` (did the call
succeed, regardless of what it returned) — the pre-existing `NO_RESULTS`
vs. `UNAVAILABLE` vs. `FAILURE` distinction in the frozen `RetrievalStatus`
enum already covers required behaviors 4-6 ("missing" / "retrieval
unavailable" / "retrieval failure") without any change needed. Grounding
is purely additive on top: it governs `evidence_references` (which
evidence gets *cited*, for explanation/traceability) and the explanation's
per-item claims, never whether a decision is made at all.

This is the correct resolution of the apparent tension in the task text
between "do not let retrieved passages override deterministic hard
constraints" (satisfied either way, since scoring/constraints never read
evidence) and "irrelevant evidence does not influence decisions" (only
satisfied by this correction). Documented here because it is a real
design decision made mid-implementation, not an assumption to accept
silently.

## 3. Behavior definitions (the 7 required cases)

1. **Relevant supporting evidence** — `EvidenceStatus.RELEVANT_SUPPORTING`.
   Cited in `decision.evidence_references`; genuinely checkable
   `evidence_supports` claim generated (see §5).
2. **Irrelevant evidence** — `EvidenceStatus.IRRELEVANT`. Recorded in the
   explanation (`evidence_irrelevant` claim); never cited; never changes
   `evidence_available`, scores, constraints, or ranking.
3. **Contradictory evidence** — `EvidenceStatus.CONTRADICTORY`. Recorded
   (`evidence_contradictory`, naming both conflicting items); **not
   resolved by picking one arbitrarily** — neither contradicting item is
   cited in `evidence_references`, and the deterministic decision proceeds
   exactly as if neither had been retrieved.
4. **Missing evidence** — `GroundingOutcome.MISSING`
   (`RetrievalStatus.NO_RESULTS`, or `SUCCESS` with an empty evidence
   list). Triggers `EVIDENCE_UNAVAILABLE`, same as before this stage.
5. **Retrieval unavailable** — `GroundingOutcome.RETRIEVAL_UNAVAILABLE`
   (`RetrievalStatus.UNAVAILABLE`, e.g. corpus failed to load). Triggers
   `EVIDENCE_UNAVAILABLE`, same as before.
6. **Retrieval failure** — `GroundingOutcome.RETRIEVAL_FAILURE`
   (`RetrievalStatus.FAILURE`, e.g. a bad query). Triggers
   `EVIDENCE_UNAVAILABLE`, same as before. (4/5/6 are distinguishable in
   `grounding.outcome` and in the underlying `retrieval.status`/
   `retrieval.error_code`, even though they currently share one
   abstention reason — unifying their abstention handling was already
   `decide()`'s pre-existing design, not changed here.)
7. **Invalid or untrusted source** — `EvidenceStatus.UNTRUSTED_SOURCE`.
   Recorded (`evidence_untrusted_source`); never cited as support, exactly
   like irrelevant evidence, but distinguished in the explanation so a
   reader can tell "nothing on-topic was found" apart from "something
   on-topic was found, but from an unconfirmed source."

## 4. How evidence links to claims/rules

Linkage is **scenario-topic-level**, not candidate-level or
sentence-level: an item relevant to `DEBT_PRIORITIZATION` is treated as
potentially supporting *the scenario's winning candidate*, not a specific
clause of `src/decision_engine/scoring.py`'s formulas. This is coarser
than the ideal (a true claim-to-citation map), and is stated as a
limitation, not hidden: `CopilotCandidateContext.evidence_references`
(the frozen, candidate-level field already in `src/decision_engine/
contracts.py`) is **not** populated by this stage — doing so would need
per-candidate topic granularity the 5-document, 1-per-scenario corpus
cannot support, and was explicitly out of scope to avoid inventing
unfounded per-candidate links.

## 5. Explanation and verification (the actual enforcement mechanism)

New claims (`src/explanation/claims.py`): `evidence_relevant`,
`evidence_irrelevant`, `evidence_untrusted_source`, `evidence_contradictory`,
and — critically — `evidence_supports` is now **genuinely generated**
(`src/explanation/generate.py::_decision`) only when
`decision.evidence_references` contains the cited evidence id, and
**genuinely verified** (`src/evaluation/faithfulness.py::_evidence_supports`):
`SUPPORTED` iff the decision really is a `DECISION` and the cited evidence
id really is in `evidence_references` for the selected candidate;
`CONTRADICTED` otherwise. Before this stage the same claim predicate
existed but could only ever be rejected — "so that a claim of influence
can be expressed and is then rejected by the verifier," per its own
original comment. It can now be expressed and genuinely accepted.
`tests/test_grounding_integration.py::test_explanation_cannot_claim_support_from_unused_evidence`
checks the negative case directly: a fabricated `evidence_supports` claim
naming evidence that was never retrieved is `CONTRADICTED`, not silently
accepted.

`omissions()` (`src/evaluation/faithfulness.py`) was extended so a
`grounding_assessed` explanation must state a status claim for *every*
retrieved item (or a contradiction claim for a contradictory pair) and an
`evidence_supports` claim for every cited evidence id — an incomplete
explanation is now detectable, the same discipline already applied to
constraint-rule claims (`rejected:...`).

## 6. What this does NOT do (explicit, not hidden)

- Does not change `src/decision_engine/scoring.py`, `hard_constraints.py`,
  `ranking.py`, or any frozen tool (all frozen; none import evidence).
- Does not change which candidate is selected, ever, based on evidence
  content.
- Does not change the RAG agent's (`src/agents/rag.py`) prompt or model
  call — a passive `grounding` diagnostic is attached to its
  `ExecutionResult` for later citation-correctness analysis, never fed
  back into the prompt.
- Does not implement a second corpus version, stemming, or licence
  verification (see `corpus_quality_report.md`).
- Does not run a large-scale human relevance-annotation study (see
  `retrieval_evaluation_framework.md`) — template only.

## 7. Task 3C (follow-on): the one place evidence content can change the outcome

`docs/paper_revision/stage_i/evidence_grounding_closure_audit.md` (the
read-only audit that followed this spec) found one open gap: contradictory
evidence about a premise the scoring/constraint logic relies on did not
itself trigger abstention, even though contradictory evidence about *other*
evidence was already detected and recorded. Task 3C closed it narrowly:
`src.retrieval.grounding.assess_premise` checks relevant evidence's own
numeric claims against one hard-coded scoring-assumption constant,
registered per scenario type in `PREMISES` (enabled for RETIREMENT only,
after surveying all five — see `evidence_premise_grounding.md`). A genuine,
verified contradiction makes `src.decision_engine.abstention.decide` abstain
(a new step 4b) — the one and only lever this adds. It still never changes
a score, a hard-constraint verdict, or a ranking; Section 6's list above is
otherwise unchanged by Task 3C.

`CopilotCandidateContext.evidence_references` — noted above as unpopulated
by this stage — is now populated by `src.pipeline.copilot._candidate_contexts`,
but only for the one scenario type with a registered premise, and only as a
diagnostic/auditing field: never read by `decide()`, scoring, or
constraints.
