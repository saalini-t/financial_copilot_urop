# Critical Research Gaps — Ranked

Derived from `comprehensive_implementation_status.md`. Ranking reflects how much each gap threatens the *validity of a research conclusion*, not how much engineering effort it would take to close.

---

## CRITICAL — prevents valid research conclusions

**C1. Four of five configurations (RAG, PERSONALIZED_LITE, PERSONALIZED, FULL_COPILOT) have zero executed benchmark scenarios; the fifth (BASELINE) has only a 35-scenario pilot (0.7% of the 5,000-scenario benchmark), run on the unrefined `baseline-v1` prompt.**
*Why it matters:* RQ1 (how coverage/agreement/abstention/violations change as capabilities are added one at a time) is an explicitly comparative, incremental question. With one configuration's pilot-scale data and four configurations' zero data, no comparison — paired, descriptive, or statistical — can be made. Any current claim that answers RQ1 is not supported by evidence.
*What would close it:* execute all five configurations on the same frozen scenario set, using the same (approved, wired) prompt/model version, at a size large enough to support the intended analysis. 1.1-1.11 in the matrix.

**C2. D3 (personalization effectiveness) has no implemented calculation at all — not partial, not untested, simply absent.**
*Why it matters:* "does personalization help" is one of this project's core research claims (it's in the five-dimension evaluation framework by design). There is no code path anywhere that compares PERSONALIZED/PERSONALIZED_LITE outcomes against BASELINE. Even if C1 were resolved and all five configurations had real data tomorrow, this specific research question would still be unanswerable because the metric to answer it does not exist.
*What would close it:* implement a D3 metric function in `src/evaluation/`, with its own unit tests, before or alongside C1's data becoming available — otherwise C1's data arrives with no way to consume it for this specific question.

**C3. No statistical significance testing or confidence intervals exist anywhere in the codebase.**
*Why it matters:* every planned comparison (BASELINE vs. RAG, with vs. without personalization, with vs. without constraints) is currently, at best, a raw count difference. Without significance testing, "configuration A had fewer violations than configuration B" cannot be distinguished from noise, especially once sample sizes shrink to subsets or when comparing configurations evaluated on different scenario counts.
*What would close it:* implement and test a significance/CI module against the *existing* 35-scenario pilot data first (it doesn't require new experiments to build and validate the code), before it's needed for the full benchmark.

**C4. The reference policy and the copilot's experimental hard-constraint engine share a rule family and candidate catalogue; their agreement is fidelity to a shared specification, not independent evidence of correctness — and no external financial-expert review of either exists.**
*Why it matters:* this is the single biggest threat to any claim that the system's recommendations are *correct*, as opposed to merely self-consistent. The project's own manuscript already discloses this risk (`12_limitations.tex`, "Circular evaluation"), which is a genuine strength — but disclosure is not resolution. Any D1 "agreement with oracle" number, however well-computed, cannot be read as a correctness result without this caveat attached every time it's cited, and it currently cannot be strengthened without step outside this repository (expert review).
*What would close it:* commission or arrange an independent financial-domain expert review of the reference policy's rules/thresholds (not the code, the financial reasoning), explicitly scoped as the one thing that would convert "internal consistency" into "external validity" for this specific research thread.

**C5. The only prompt version ever run on a real benchmark scenario is `baseline-v1` — the version containing none of the E4/E5/E6/E7b fixes developed and tested across this project's three prompt-revision rounds.**
*Why it matters:* if the main benchmark runs today without this being fixed, it would reproduce (at minimum) the E4-style empty-decision defect and the E7b-style unsupported-loan-recommendation defect at full scale, on real scenarios, after they were specifically identified and addressed on toy examples — wasted compute and a benchmark result that doesn't reflect the project's actual current prompt engineering.
*What would close it:* explicitly decide and wire (`src/agents/_prompts.py::PROMPT_FILES`) which approved prompt version the benchmark run will use — v2.1c at minimum, or the not-yet-approved v2.2 draft once reviewed — *before* any benchmark execution, not after.

---

## HIGH — required before a defensible benchmark

**H1. Retrieval is an availability gate only: irrelevant passages can return SUCCESS, there is no relevance threshold, and the explanation/faithfulness layer is architecturally guaranteed to reject any claim that evidence influenced a decision.** This is a real, intentional, well-documented design choice — the gap is that a benchmark run framed as evaluating "RAG" without this caveat attached would overstate what RAG is actually doing in this system. *Close by:* explicitly scoping every RAG-related benchmark claim to "evidence availability, not evidence-grounded decision-making," or building the relevance-threshold/decision-mapping machinery first if grounded decisions are actually the research goal.

**H2. PERSONALIZED and FULL_COPILOT are built, deterministic, unit/integration-tested (143 tests) — and have never been run on a single real scenario.** This is the most "ready to close" gap on this list: the hard part (implementation) is done. *Close by:* run them as part of C1's benchmark execution; no further implementation is blocking this.

**H3. No repetition protocol exists at benchmark scale for the LLM-driven configurations (BASELINE, RAG, PERSONALIZED_LITE).** A single call per scenario, even at temperature 0, has only been checked for determinism on 8 toy examples, not on 5,000 real ones; model-output variability at benchmark scale is simply unmeasured. *Close by:* decide and apply a repetition count (even a small one, e.g. 3) before or during C1's execution — adding it after the fact means re-running everything.

**H4. The manuscript's two previously-flagged inconsistencies (PERSONALIZED_LITE "unresolved" vs. defined; evaluation protocol "not implemented" vs. the verifier being implemented) persist, unresolved, in subtler forms across different sections.** *Close by:* a targeted editorial pass reconciling `09_evaluation.tex`/`11_discussion.tex` with `05_architecture.tex`/`08_methodology.tex` (inconsistency 1), and rewriting `12_limitations.tex:133-134` to distinguish "mechanism implemented, population-scale measurement not" rather than a blanket "not implemented" (inconsistency 2). This is a manuscript-only fix, not a code fix, and does not block running the experiment — but blocks the manuscript being internally consistent once results are added.

**H5. The candidate bridge's 17/23 mapping has never had a second independent reviewer or an agreement statistic, despite directly gating D1's "eligible" denominator.** A systematically mis-mapped candidate would silently bias every agreement number computed downstream. *Close by:* a second reviewer re-deriving the mapping independently and reporting Cohen's kappa or raw agreement against the existing mapping, before the mapping is relied on at benchmark scale.

---

## MEDIUM — strengthens the evaluation

**M1.** Retrieval has no precision@K/recall@K/MRR/nDCG, no human relevance judgments, no stemming, and only one corpus version — standalone retrieval quality is simply unmeasured, independent of H1's integration question.

**M2.** The non-institutional retirement document (Atal Pension Yojna PDF) remains in the corpus unreplaced; document licence status is explicitly `"unverified"` for all nine source PDFs.

**M3.** No comparison of the synthetic population against Indian household statistics (NSSO/RBI/census); the project's own docs already self-disclose this, which is a strength, but the comparison itself still doesn't exist.

**M4.** No sensitivity analysis of the synthetic data generator (only the reference policy has had any sensitivity testing, and that is one-factor-at-a-time only — no multi-parameter interaction analysis exists for either).

**M5.** The synthetic schema omits employment type, number of dependants, irregular income, and region; all 5,000 scenarios are single-issue (no multi-constraint scenarios exist).

**M6.** The externally-reported "~75% debt-question omission" figure cannot be found anywhere in this repository and could not be reproduced under three different reasonable methodologies (54.4%-83.6%, depending on denominator). It should not be repeated as a validated statistic without its original source methodology.

---

## LOWER PRIORITY — manuscript or presentation improvements

**L1.** Dead, never-wired prompt files (`*_v2_1.txt`, `*_v2_1b.txt`) could be removed or explicitly archived for clarity.

**L2.** `docs/manuscript_claim_evidence_matrix.md` is stale (predates the retrieval-wiring code by ~2 weeks) and should be refreshed — the underlying substance it describes (gate-only retrieval, no comparative claim) is still correct, only one specific "not yet wired" sentence is outdated.

**L3.** The existing LaTeX structural checker (`scripts/audit_latex.py`) only checks brace/citation/reference/figure well-formedness, not semantic cross-section consistency — it would not have caught either of the two manuscript inconsistencies in H4. A lightweight semantic-consistency check (e.g., grep for configuration names flagged "unresolved"/"undefined" and cross-check against sections that define them) could be added as a cheap guard against recurrence.
