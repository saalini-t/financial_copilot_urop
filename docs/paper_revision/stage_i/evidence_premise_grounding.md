# Stage I, Task 3C — Rule/Premise-Level Evidence Grounding

Closes the one open gap `evidence_grounding_closure_audit.md` identified:
contradictory evidence about a required financial premise did not itself
trigger abstention. This document is the survey behind `src/retrieval/
grounding.py`'s `PREMISES` registry and `assess_premise`, referenced from
the code rather than duplicated there.

## 1. What a "premise" is here

Every rule in `src/decision_engine/hard_constraints.py` and every scoring
formula in `src/decision_engine/scoring.py` is a deterministic calculation
over `User` fields — none of them *need* external evidence to run. A few of
them, however, embed a hard-coded **assumption constant** that describes a
fact about the world outside the user's own profile (an assumed investment
return, a "healthy" savings-rate benchmark, a "high interest" APR
threshold) — the kind of claim a personal-finance document might
corroborate or contradict. A "premise," in this module, is one such
constant, registered for exactly one scenario type, checked against the
numeric claims actually present in topically-relevant retrieved evidence.

This is **assumption-auditing, not evidence-driven decision-making**: the
scoring/constraint calculation itself never changes, never reads evidence,
and is not re-run with a different constant. The only effect a contradicted
premise can have is to make the pipeline abstain instead of reporting a
decision built on a constant that today's evidence disputes.

## 2. Survey: which scenario types were enabled, and why (empirical, not assumed)

Every corpus document's real extracted text (`data/external/
financial_corpus/extracted_text/*.txt`) was inspected directly for this
survey — `grep -oE "[0-9]+(\.[0-9]+)?%"`, not estimated.

| Scenario type | Candidate assumption constant | Real document's percentage figures | Decision |
|---|---|---|---|
| RETIREMENT | `ASSUMED_ANNUAL_RETURN[MODERATE]` = 7% | `retirement_retirement_planning`: exactly `7%` | **Enabled.** Single figure, exact match, topically dedicated document. |
| BUDGETING | `HEALTHY_SAVINGS_RATE` = 20% | `budgeting_how_to_plan_your_budget`: none | **Not enabled.** Zero percentage figures in the real text — the premise could never be assessed as SUPPORTED or CONTRADICTED on real data; it would only ever exercise a synthetic fixture. |
| DEBT_PRIORITIZATION | `HIGH_APR_CEILING` = 25% | `debt_fl_loans`: `12%` | **Not enabled.** `12%` is disjoint from `25%`, but nothing in the surrounding text indicates it describes "what counts as high interest" rather than some other loan statistic. The percent-only heuristic this module uses cannot tell the two apart — enabling this premise would risk a demonstrated false-positive abstention from the very first real run, not a genuine catch. |
| INVESTMENT_ALLOCATION | `INVESTMENT_RISK_BASE` (0.2/0.5/0.8) | `investment_investor_guide`: `5,10,15,20,30,40,50,60,70%` | **Not enabled.** Eight distinct figures, almost certainly a multi-tier allocation table in one passage — any single assumed value will routinely co-occur with some other figure regardless of which one the chunk actually discusses, making a disjointness test close to meaningless. |
| EMERGENCY_FUND | 3/6-month coverage targets | `emergency_savings`: n/a | **Not enabled.** The benchmark is a duration, not a percentage; the existing percent-only contradiction detector has no representation for it — a structural limitation, not an oversight. |

Result: **one** scenario type (RETIREMENT) has `requires_evidence=True` in
`PREMISES`. This is not a reluctance to extend the mechanism further — it
is what the real corpus content actually supports without manufacturing a
new, unjustified heuristic (e.g. keyword-proximity matching) to paper over
the other four.

## 3. The RETIREMENT premise is still not reachable on today's real corpus

A second, independent check applies on top of topical relevance:
`UNCONFIRMED_PUBLISHER_DOCUMENTS` (declared in Task 3's own `grounding.py`,
transcribed from `src.retrieval.provenance`) flags
`retirement_retirement_planning` — the one document `SCENARIO_DOCUMENT`
registers for RETIREMENT — as having an unconfirmed publisher.
`assess_item` gives trust priority over topical relevance (an explicit Task
3 design decision, not revisited here), so this document is always
classified `UNTRUSTED_SOURCE`, never `RELEVANT_SUPPORTING`, regardless of
what it says. Consequently `assess_premise` can never see this document's
evidence as "relevant" through a genuine `assess_bundle` call, and the
premise's status is always `EVIDENCE_MISSING` on real retrieval today —
confirmed and pinned by `tests/test_premise_grounding.py::
test_premise_is_unreachable_through_the_real_retirement_document`.

This was discovered during this stage's own testing, not assumed in
advance, and corrected a draft version of this document and
`PREMISES[RETIREMENT].description` that had (incorrectly) claimed the
SUPPORTED case was "empirically verified." It is not, yet. It joins Task
3's own `detect_contradiction` (item-vs-item contradiction, also
structurally unreachable on the real 1-document-per-topic corpus) in the
same category: real, unit- and integration-tested code, exercised today
only through a monkeypatch or a directly-constructed
`BundleGroundingAssessment`, not through a genuine end-to-end retrieval
call. It would become reachable if a future corpus version replaces the
retirement document with a confirmed-publisher source — already a standing
item in `corpus_quality_report.md`'s improvement proposal, not a new one
invented here.

## 4. Design: where the assumed value is looked up, and why

`src/retrieval/` must stay decoupled from `src/decision_engine/`
(`tests/test_retrieval_independence.py`). `assess_premise` therefore never
imports `ASSUMED_ANNUAL_RETURN` itself — it takes `assumed_value_pct` as a
plain `float | None` parameter. The lookup (including the decision to check
only the MODERATE risk tier, since the document's one figure is not
attributed to a specific tier) lives in `src.pipeline.copilot.
_premise_assumed_value_pct`, the one module that already legitimately
composes both packages.

## 5. Safety properties preserved

- Never changes a candidate score, hard-constraint verdict, or ranking —
  confirmed by `tests/test_premise_grounding.py::
  test_hard_constraints_remain_authoritative_even_when_premise_is_supported`.
- Never fires for a rule/scenario type with no registered, enabled premise
  — confirmed by `test_rules_that_do_not_require_evidence_are_never_enabled`.
- Never fires merely because evidence is irrelevant, untrusted, or
  retrieval failed/was unavailable — those map to `EVIDENCE_MISSING`,
  `RETRIEVAL_UNAVAILABLE`/`RETRIEVAL_FAILURE`, which the abstention hook
  (`src/decision_engine/abstention.py` step 4b) never treats as
  `premise_contradicted`.
- `CopilotCandidateContext.evidence_references`, populated by
  `src.pipeline.copilot._candidate_contexts` for the one scenario type with
  a registered premise, is diagnostic/auditing only — never read by
  `decide()`, `score_candidates`, or `apply_hard_constraints`.

## 6. Limitations

- Covers one premise, for one scenario type, for one risk tier. The other
  four scenario types are explicitly surveyed and excluded for concrete,
  demonstrated reasons (Section 2), not silently omitted.
- Not reachable on the real corpus today (Section 3) — synthetic-fixture-
  and monkeypatch-tested only, exactly as disclosed.
- The percent-only contradiction heuristic (shared with Task 3's
  `detect_contradiction`) cannot verify that two numbers describe the same
  underlying concept — this is precisely why DEBT_PRIORITIZATION and
  INVESTMENT_ALLOCATION were not enabled, and the same caveat applies in
  principle to RETIREMENT's one figure, though its single-figure,
  single-topic document makes a coincidental mismatch far less likely than
  the other two.
- `CopilotCandidateContext` population is scenario-type-wide (every
  candidate in the catalogue gets the same `evidence_references`), not
  per-candidate — there is currently no finer-grained map from a specific
  candidate to the specific evidence that bears on it.
