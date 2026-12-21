# Task 3B — Evidence Grounding Closure Audit

Read-only audit. No code, config, prompt, or frozen artifact changed. Both
integrity manifests re-verified clean after this audit
(`historical_frozen.sha256`: 168/168; `stage_ad_and_support.sha256`:
65/65).

## Recommendation up front

**PARTIALLY COMPLETE.** Levels A (evidence traceability) and B
(explanation-level evidence support) are implemented, tested, and — for
the claims they cover — independently verified. Level C (decision-level
evidence grounding: evidence changing eligibility, scoring, ranking, or
abstention) is **not implemented and was explicitly never attempted** —
Stage I Task 3's own design spec documents this as a deliberate boundary,
not an oversight. Task 3's final report did describe the result
accurately in its own limitations section ("linkage is scenario-topic-
level... RAG's prompt/model call is untouched"), but a reader skimming
only the headline ("genuine RAG grounding," `evidence_supports` "now
genuinely generated and verified") could reasonably come away believing
more was achieved than A+B. This audit exists to make that boundary
explicit and unambiguous, matching this task's purpose.

## Step 1: Runtime trace, with exact file/line references

1. **Are retrieved passages actually supplied to the RAG model? Yes.**
   `src/agents/rag.py:75-77` (`render()` builds `evidence=passages` from
   the actual `retrieved_text` of each included item) ->
   `src/agents/rag.py:81` (`fit_passages(bundle.evidence, render, ...)`)
   -> `src/agents/rag.py:87-90` (`call_model(..., prompt, client, ...)`).
   The prompt genuinely contains passage text. Whether the model's answer
   is actually grounded in it is **not measured** — confirmed absent from
   this file and not claimed otherwise in its own docstring
   (`src/agents/rag.py:7-13`).

2. **Does the grounding module classify those same passages? Yes, for
   RAG — but passively, after the fact.** `src/agents/rag.py:68`
   (`grounding = assess_bundle(bundle, experiment_input.scenario_type)`)
   runs on the exact same `bundle` whose evidence is rendered into the
   prompt at line 76. `grounding` is attached to the `ExecutionResult`
   (`src/agents/rag.py:56, 92`) but is **never read before or during** the
   `render()`/`call_model()` calls — it cannot filter, reorder, or
   annotate what the model sees, because it is computed independently and
   stored only for later inspection.

3. **Does evidence classification affect the decision artifact?
   Partially — only `evidence_references`.** For FULL_COPILOT/PERSONALIZED:
   `src/pipeline/copilot.py:171` (`grounding = assess_bundle(...)`) feeds
   exactly one value forward into the decision:
   `src/pipeline/copilot.py:193` (`evidence_references=grounding.relevant_evidence_ids`),
   passed into `decide()` (`src/decision_engine/abstention.py:48`), stored
   unused except as a passive field
   (`src/decision_engine/abstention.py:68`: `evidence_references=evidence_references or []`).
   For RAG: **no**, nothing from `grounding` reaches the decision at all
   (RAG has no decision artifact in this sense — its "decision" is
   whatever the model outputs, unaffected by grounding entirely).

4. **Does it affect candidate eligibility, scoring, ranking, or
   abstention? No — confirmed by direct grep, zero matches.**
   `grep -n "evidence" src/decision_engine/{scoring,hard_constraints,ranking,candidates}.py`
   returns nothing: `score_candidates` (`src/decision_engine/scoring.py`),
   `apply_hard_constraints` (`src/decision_engine/hard_constraints.py`),
   and `rank` (`src/decision_engine/ranking.py`) take no evidence
   parameter and never import `src.retrieval` in any form. The only
   evidence-adjacent input to `decide()` is the boolean
   `evidence_available` (`src/decision_engine/abstention.py:47`), and —
   confirmed in Task 3's own design spec §2 — that boolean is
   `bundle.status == RetrievalStatus.SUCCESS`
   (`src/pipeline/copilot.py:192`), **not** derived from `grounding` at
   all. Topical relevance/contradiction/trust cannot trigger, prevent, or
   change an abstention; only raw retrieval success/failure can.

5. **Does it affect only explanation claims and evidence references?
   Yes, precisely.** The full list of what `grounding`'s output can
   touch: `decision.evidence_references` (§3 above) and the explanation
   claims built in `src/explanation/generate.py:93-113` (`_grounding_claims`,
   emitting `evidence_relevant`/`evidence_irrelevant`/
   `evidence_untrusted_source`/`evidence_contradictory`) and
   `src/explanation/generate.py:145-150` (`evidence_supports`, one claim
   per cited id). Nothing else in the codebase reads
   `BundleGroundingAssessment` or `EvidenceAssessment`.

6. **Can an explanation claim evidence support that was never used by the
   decision process? No, by construction, for the claims this system
   actually emits** — but the *predicate* itself does not enforce this;
   the *generator* does, and only for one specific claim.
   `src/explanation/generate.py:145-149` only emits `evidence_supports`
   for ids already in `decision.evidence_references`, so the generator
   cannot manufacture an unsupported one. `src/evaluation/
   faithfulness.py:195-200` (`_evidence_supports`) independently re-checks
   this against the record rather than trusting the claim, and returns
   `CONTRADICTED` for a claim naming an id outside `evidence_references`
   — confirmed by `tests/test_grounding_integration.py::
   test_explanation_cannot_claim_support_from_unused_evidence`. **The
   caveat:** "used by the decision process" here means only "named in
   `evidence_references`" — a field that, per finding 3-4 above, itself
   has **no causal effect on the decision**. So the claim honestly
   reflects "this evidence was *cited*," not "this evidence *changed
   anything*" — those are the same thing only because nothing in this
   system lets evidence change anything yet.

7. **Can the system identify which financial rule or factual premise each
   evidence item supports? No — only which scenario topic.**
   `src/retrieval/grounding.py:146-147` (`assess_item`): relevance is
   `evidence.document_id == SCENARIO_DOCUMENT.get(scenario_type)` — a
   document-to-scenario-type match, one level above "which candidate" and
   two levels above "which rule or premise." There is no map from an
   evidence item to a specific `rule_id` in `src/decision_engine/
   hard_constraints.py`'s `_RULES` table, nor to a specific term in any
   `src/decision_engine/scoring.py` formula. `CopilotCandidateContext.
   evidence_references` (`src/decision_engine/contracts.py`, frozen) —
   the one field in the schema actually designed for a per-candidate
   link — remains unpopulated, exactly as Task 3's own design spec §4
   states explicitly ("not populated by this stage... out of scope").

`src/agents/registry.py` and `src/agents/_prompts.py` were inspected and
confirm the above: `registry.py` wires `rag.execute`/`personalized.execute`/
`full_copilot.execute` with no grounding-aware logic of its own (grounding
is entirely internal to each agent/pipeline module), and `_prompts.py`
defines prompt templates with no grounding-related placeholder — the RAG
prompt format string takes only `evidence` (raw text) and `question`.

## Step 2: Three levels of grounding, defined

**A. Evidence traceability.** Can the system record, for a retrieved
item, what it is (document, chunk, score, provenance) and what it was
classified as (relevant/irrelevant/contradictory/untrusted)? Implemented
by `src/retrieval/grounding.py`; traceable through `CopilotAuditRecord.
grounding` (`src/audit/log.py`) and `ExecutionResult.grounding`
(`src/agents/result.py`).

**B. Explanation-level evidence support.** Can the system state, in a
checkable claim, that a specific evidence item supported a specific
candidate — and have that claim independently verified against the
record rather than trusted at face value? Implemented by
`src/explanation/{claims,generate}.py` + `src/evaluation/
faithfulness.py::_evidence_supports` and the 4 new per-item checks.

**C. Decision-level evidence grounding.** Does evidence classification
change which candidates are eligible, how they score, how they rank, or
whether the system abstains? **Not implemented.** No code path exists
from `grounding`'s output into `score_candidates`, `apply_hard_constraints`,
`rank`, or the `evidence_available` boolean.

## Step 3: Configuration-level grounding matrix

| Configuration | A: traceability | B: explanation-level support | C: decision-level grounding | Empirically evaluated? |
|---|---|---|---|---|
| BASELINE | N/A (no retrieval) | N/A | N/A | N/A |
| RAG | **Implemented**, but passive/diagnostic only — computed after the prompt is already built, never fed back | **Not implemented** — RAG has no structured `Explanation`/audit record at all (`faithfulness_scorable` is `False` for every configuration except FULL_COPILOT, confirmed `src/agents/result.py` + `tests/test_configurations.py::test_only_full_copilot_is_faithfulness_scorable`) | **Not implemented** — passages go straight into the prompt; grounding cannot filter or reorder them | No — this stage added zero RAG-specific empirical evaluation; the only empirical retrieval evaluation (Step 5) is corpus/query-level, not RAG-decision-level |
| PERSONALIZED_LITE | N/A (no retrieval in this configuration) | N/A | N/A | N/A |
| PERSONALIZED | **Implemented** | **Not implemented** — PERSONALIZED's explanation is "one fixed sentence, not claim-structured" (`src/agents/_engine.py::_summary`); it never calls `explain()`, so none of the new claims are ever generated for this configuration, even though `grounding` is computed and `evidence_references` is populated internally | **Not implemented** | No |
| FULL_COPILOT | **Implemented** | **Implemented and unit-tested** (`tests/test_grounding_integration.py`, `tests/test_retrieval_grounding.py`) — this is the only configuration where B is reachable at all | **Not implemented** | No — all of this is software-test validation (synthetic fixtures + `FakeRetriever`), not an empirical benchmark result; no configuration has been run against real benchmark scenarios with real retrieval for this purpose |

**Do not read "Implemented and unit-tested" as "fully evidence-grounded":**
only FULL_COPILOT reaches B, and no configuration reaches C. This matches
the audit's own instruction not to label A+B as full grounding.

## Step 4: Safety-boundary analysis

| Evidence role | Should it... | Current behavior | Correct? |
|---|---|---|---|
| Support a factual statement in an explanation | Yes, if genuinely topic-relevant and attributed | `evidence_relevant`/`evidence_supports`, independently verified | Yes |
| Support an external financial-rule claim (e.g. "this document says X about loans") | Only if a verified rule-to-evidence map exists | **No such map exists.** The system can say "this evidence is about the DEBT_PRIORITIZATION topic," not "this evidence supports rule `CP_D_HC1`" | Correctly conservative: the system does not claim a rule-level link it cannot verify |
| Inform (change) a decision candidate's eligibility or score | Only after a reviewed map from rule/candidate to passage, a relevance test, and conflict/age/insufficiency handling — exactly the bar `docs/end_to_end_integration_spec.md` §4.1 set when it chose the availability-gate design over "Option A" | Not done; still gated behind the same unmet feasibility bar that document identified before this stage | Correct not to have crossed this bar yet |
| Override a deterministic hard constraint | **Never** | Never happens — `hard_constraints.py` takes no evidence | Correct |
| Trigger abstention when critical evidence is missing or contradictory | Only for *missing* (already true: `NO_RESULTS`/`UNAVAILABLE`/`FAILURE` -> `EVIDENCE_UNAVAILABLE`). For *contradictory*: an earlier attempt in this stage tried making relevance (not just availability) gate abstention and was reverted — see Task 3's own design spec §2 — specifically because it let *irrelevant* evidence newly cause abstentions, which is the wrong direction. Contradiction currently never triggers abstention; it is recorded (`evidence_contradictory`) and both contradicting items are excluded from `evidence_references`, but the decision proceeds | Partially correct: missing-evidence abstention is right; contradictory evidence is handled safely (excluded, not arbitrarily resolved) but does **not** itself trigger abstention even when the contradiction is about something the decision actually needs — this is a real, open gap, not a false claim |

**This audit does not recommend making every retrieved passage influence
scoring** (per the task's own instruction) — the correct next increment,
if pursued, is narrower: a reviewed rule-to-evidence map for a specific
high-value case (e.g., "does a contradiction in RETIREMENT's assumed
inflation rate warrant abstention"), not a blanket policy change.

## Step 5: Minimal closure design (not implemented)

To genuinely close the gap from retrieved evidence to a decision artifact
via an applicable rule or premise, the smallest change would be:

1. **A rule-to-evidence map**, analogous in spirit to
   `src/decision_engine/hard_constraints.py::_RULES` but for evidence:
   `dict[ScenarioType, dict[str, list[str]]]` mapping `rule_id` (or a new,
   explicit `premise_id`) to the chunk_ids that can support or contradict
   it — independently authored and reviewed, not derived from BM25 scores
   (mirroring how `SCENARIO_DOCUMENT` was independently declared, not
   inferred).
2. **A narrow, explicit decision hook**, added to `apply_hard_constraints`
   or a new sibling function, that can abstain (never silently re-rank)
   when a specific, pre-declared "evidence-required" rule has no
   supporting evidence or has a flagged contradiction — scoped to
   specific named rules opted in one at a time, not a blanket "all
   retrieval now matters" switch.
3. **A new `CopilotCandidateContext.evidence_references`-populating
   step**, finally using the frozen field that already exists for this
   purpose, so the per-candidate (not just per-scenario) link becomes
   real.
4. **Required tests**, before any of the above is implemented:
   (a) a rule with declared required evidence abstains correctly when
   that evidence is absent; (b) the same rule does not abstain when
   irrelevant evidence is present instead; (c) a contradiction on a
   declared-critical premise abstains, while a contradiction on a
   non-critical one does not; (d) every other rule's behavior is
   unchanged (regression-tested against the full existing suite).

This is a design sketch only, per the task's restriction — not
implemented, not scheduled.

## Step 6: Reproducibility audit of the 5-query evaluation

Checked against `experiments/retrieval_relevance_evaluation.py` and
`tests/test_retrieval_evaluation.py`, re-run live for this audit.

- **Query identifiers:** 5, one per `ScenarioType`, restated from
  `tests/test_retrieval_bm25.py::MANUAL_QUERY_SET`. A dedicated test
  (`test_queries_match_the_hand_verified_test_set_exactly`) asserts the
  two sets agree on `query`, `top_k`, and relevant-chunk-id(s); re-run now
  — passes.
- **Relevance labels:** binary, chunk-level, hand-verified by direct
  `grep` against extracted text at the time `MANUAL_QUERY_SET` was
  written (per that file's own docstring) — not re-derived or re-labeled
  by this audit or by Task 3.
- **Corpus and index version:** `src/retrieval/corpus.py::build_corpus` +
  `src/retrieval/bm25_index.py::BM25Index`, both frozen
  (`stage_ad_and_support.sha256`, confirmed unchanged by this audit's own
  re-verification), over the same 5-document, 60-chunk corpus used
  throughout this project — no second corpus version exists.
- **K values:** 4 for BUDGETING, 3 for the other 4 scenario types —
  identical to `MANUAL_QUERY_SET`'s own `top_k` values (4 was specifically
  widened there for a documented stemming-related ranking miss).
- **Metric denominators:** `recall_at_k`'s denominator is
  `len(relevant_ids)` (3 for RETIREMENT's multi-chunk acceptable set, 1
  for the other 4) — confirmed in `src/evaluation/retrieval_metrics.py`;
  this is why RETIREMENT's recall (0.333) is lower than the others (1.0)
  despite satisfying the same "at least one acceptable chunk in top-k"
  pass condition the original test uses.
- **Reproducibility:** re-ran `python -m experiments.retrieval_relevance_evaluation`
  live for this audit. Output is byte-identical in content to the version
  reported in Task 3's final report (mean precision@k 0.317, recall@k
  0.867, MRR 0.717, nDCG 0.733) — deterministic, as expected (BM25 over a
  fixed corpus, no randomness).
- **Exploratory-study limitations:** the output JSON's own `label` field
  states `"EXPLORATORY -- n=5, ..."` verbatim; this audit does not add,
  remove, or relabel any relevance judgment, and does not present this
  result as confirmatory. n=5, one query per topic, cannot support a
  general retrieval-quality claim — reconfirmed, not re-litigated.

## Deliverables checklist

1. Runtime trace — Step 1 above, with exact file/line citations throughout.
2. Three-level grounding status matrix — Step 2.
3. Configuration-level grounding matrix — Step 3.
4. Safety-boundary analysis — Step 4.
5. Minimal closure design — Step 5 (not implemented, as instructed).
6. Reproducibility audit — Step 6.
7. **Recommendation: PARTIALLY COMPLETE.**
