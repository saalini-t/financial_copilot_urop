# Recommended Execution Roadmap — Dependency-Ordered

This orders work by what must exist before what else can validly happen — not by the reviewer brief's own part numbering, and not by implementation effort. Several tracks can run in parallel (noted explicitly); everything inside a numbered phase is a hard prerequisite for the phases below it. This is a roadmap recommendation only — nothing in this document authorizes execution; every phase that involves model inference, benchmark execution, prompt wiring, or manuscript edits still requires separate explicit approval, consistent with every prior stage in this project.

---

## Phase 0 — Protocol decisions (no code, no experiments; decisions only)

These are judgment calls, not implementation tasks, and gate everything downstream:

- **Which prompt version runs the main benchmark?** v2.1c as-is (accepting its known, undemonstrated-at-scale E6 risk), or the drafted-but-unapproved v2.2 (`configs/prompt_v2_2/`, review in `docs/paper_revision/stage_i/prompt_revision_2_review.md`) once approved and itself tested. **This must be decided before Phase 2.**
- **Is the 7-category abstention taxonomy / REVIEW status actually required for this research, or should the existing 3-status (`decision`/`abstention`/`error`) design be kept and the taxonomy idea dropped from any document that implies it exists?** Affects Phase 2's schema and Phase 4's metrics.
- **What is the actual benchmark scope for this round** — the full 5,000-scenario set across all 5 configurations × repetitions, or a smaller, still-defensible subset chosen up front and documented as such? This determines compute/time budget for Phase 7 and should be fixed now, not discovered mid-run.
- **Is retrieval's gate-only design being kept as-is (fast, no further build) or upgraded toward evidence-grounded decisions (relevance threshold + decision-evidence mapping, slower)?** Gates Phase 3.

## Phase 1 — Prompt/output contract stabilization (depends on Phase 0's prompt decision)

Blocks Phase 2 and Phase 7. Must happen before any model benchmark execution, because changing the contract after a benchmark run invalidates that run.

1. If v2.2 is selected: review and, if approved, run it through the same 40-call comparison protocol already used for v2.1c (not yet done — v2.2 has only had static review, per `prompt_revision_2_review.md`), to confirm it actually fixes E6/E7b before trusting it at benchmark scale.
2. Resolve Phase 0's taxonomy/REVIEW-status decision in the schema (`src/agents/_response_schema.py`) if a change was decided — or explicitly close this out as "no change" if not.
3. Freeze the result: the chosen prompt version's SHA-256, the schema version, and the model identifier/digest, recorded in a protocol-freeze document analogous to the existing `docs/paper_revision/integrity/MANIFEST.md`.

## Phase 2 — Wire the frozen contract (depends on Phase 1)

Currently `src/agents/_prompts.py::PROMPT_FILES` would serve `baseline-v1` to any benchmark run by default (confirmed: the 35-scenario pilot already did exactly this). Wiring the chosen version (and, if changed, the schema) is a small, mechanical, but load-bearing step — doing Phase 7 without it silently reproduces C5 from `critical_research_gaps.md`.

## Phase 3 — Retrieval relevance/evidence integration decision (depends on Phase 0; can run in parallel with Phase 1-2)

- If gate-only is being kept: document this explicitly wherever RAG/FULL_COPILOT results will be reported, so no reader interprets "RAG decided X" as "evidence Y caused decision X."
- If upgrading: build the relevance threshold and/or decision-evidence mapping (`R.4`, `R.5` in the implementation matrix) and re-test `src/retrieval/` and the explanation/faithfulness layer (`_evidence_supports()` currently hard-codes the gate-only assumption — this function itself would need to change) **before** Phase 7, since retrieval-affecting code changes after a benchmark run would invalidate it.
- Independent of the integration decision, and not blocking it: verify document licences and publisher provenance (`R.10`), and decide whether to replace the non-institutional retirement document (`R.11`) — these affect what claims can be made about the corpus, not the integration architecture.

## Phase 4 — Evaluation metric validation (depends on nothing upstream except Phase 0's scope decision; should complete before Phase 7, can start immediately)

This is explicitly called out because running Phase 7 before this is done means the benchmark produces data that *cannot yet be analyzed* for one of its five intended dimensions:

1. **Implement D3 (personalization effectiveness)** — currently has zero code. This is the most urgent item in this phase: build and unit-test it against the *existing* 35-scenario BASELINE pilot data (comparing it to nothing yet, but validating the metric's mechanics) so it's ready the moment PERSONALIZED/PERSONALIZED_LITE data exists.
2. **Implement statistical significance testing / confidence intervals**, validated against the existing pilot data first (same reasoning — build and test now, against data that already exists, rather than discovering a need for it after the full benchmark completes).
3. Extend D1, D4, D5's existing (BASELINE-only) calculations to run against any configuration's output generically, rather than being pilot-specific, if they are not already generic (spot-check before Phase 7).
4. Decide whether D5's current oracle-vs-oracle internal-consistency check should be supplemented with an actual FULL_COPILOT-output-vs-hard-constraint-module check once Phase 7 produces FULL_COPILOT data — this is a small addition, not a new system.

## Phase 5 — Benchmark/population validity checks (depends on nothing upstream; should complete before drawing any population-level conclusion from Phase 7's results, not necessarily before running Phase 7 itself)

These don't block *execution* but block *interpretation*:

- Compare the synthetic population's distributions (already computed in this audit: age, income, expense, savings, assets, liabilities, risk tolerance, literacy) against Indian household statistics (NSSO/RBI/census), or explicitly scope every downstream claim as "synthetic-population-only, not validated against real households."
- Decide whether the missing profile dimensions (employment type, dependants, irregular income, region) and the single-issue-only scenario design are acceptable limitations to state, or require generator changes — a generator change would need to happen **before** Phase 7 (it would invalidate any already-run benchmark), so decide this now even though the check itself isn't urgent.
- Resolve or retract the unverifiable "~75% debt-question omission" figure wherever it's currently cited externally to this repo.

## Phase 6 — Experiment configuration freeze (depends on Phases 1-5 being decided, not necessarily fully executed)

Formalize, in one place, exactly what Phase 7 will run: prompt version + hash (Phase 1), schema version (Phase 1), model identifier + digest, retrieval configuration (Phase 3's decision), scenario subset/count (Phase 0), repetition count (new — currently 0 at benchmark scale, per `critical_research_gaps.md` H3), and which metrics will be computed (Phase 4). This mirrors the project's own existing practice (`docs/paper_revision/integrity/MANIFEST.md`'s frozen-artifact pattern) applied to the *next* run instead of the past ones.

## Phase 7 — Execute the main benchmark (depends on Phases 1, 2, 3, 4, 6; requires separate explicit approval — this roadmap does not authorize it)

Run all five configurations (or the Phase-0-decided subset) on the frozen scenario set, with the frozen prompt/schema/model, with a repetition count decided in Phase 6. This is the step that actually closes C1 from `critical_research_gaps.md`.

## Phase 8 — Statistical analysis (depends on Phase 7 producing valid output, and Phase 4's metrics already existing)

Compute D1-D5 (now including D3) across all executed configurations; run the significance/CI code (built in Phase 4) on the real comparative data. This is also where paired comparisons across configurations become possible for the first time in this project.

## Phase 9 — External/expert validation (independent track — can start at any time, does not depend on Phase 7)

This does not require the benchmark to have run: an independent financial expert could review the reference policy's rules and thresholds (closing C4 from `critical_research_gaps.md`) at any point, since the policy itself is already frozen and complete. The same is true for a second independent reviewer re-deriving the candidate-bridge mapping (H5). **Recommendation: start this track in parallel with Phases 1-6**, since it is on nobody else's critical path and currently has the longest lead time (external participation to arrange).

## Phase 10 — Manuscript reconciliation (depends on Phase 8 for new results sections; the two already-known inconsistencies (H4) can be fixed independently, at any time, without waiting)

- Fix the two persisting inconsistencies (PERSONALIZED_LITE scope language, evaluation-protocol "not implemented" phrasing) — no dependency, can happen immediately.
- Once Phase 8's real results exist, reconcile the manuscript's Results/Discussion/Abstract/Conclusion against them, and re-run the full Part-10-style consistency check against the *updated* document (the structural LaTeX checker won't catch this; a manual or scripted semantic pass, per `critical_research_gaps.md` L3, would help).

## Phase 11 — Final integrity pass (depends on everything above)

Extend the existing SHA-256 integrity-manifest pattern to cover the new benchmark artifacts and any newly-wired code, and refresh the one confirmed-stale document (`docs/manuscript_claim_evidence_matrix.md`), before submission.

---

### Summary dependency chain

```
Phase 0 (decisions)
  ├─> Phase 1 (prompt/schema freeze) ──> Phase 2 (wire it) ──┐
  ├─> Phase 3 (retrieval decision) ────────────────────────┤
  ├─> Phase 4 (metric validation, can start now) ──────────┼──> Phase 6 (freeze config) ──> Phase 7 (RUN) ──> Phase 8 (stats) ──> Phase 10b (reconcile manuscript)
  └─> Phase 5 (validity checks, can start now) ─────────────┘

Phase 9 (external validation) ── runs independently, any time, no dependency on the chain above
Phase 10a (fix known manuscript inconsistencies) ── runs independently, any time
Phase 11 (final integrity pass) ── after everything else
```
