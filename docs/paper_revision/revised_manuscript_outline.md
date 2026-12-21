# Revised Manuscript Outline

> **Status update (2026-12-11).** Stages E, F, F2 and G are **implemented and
> software-tested**. All five configurations are wired (`docs/configuration_spec.md`);
> only BASELINE has ever been run on benchmark scenarios (the historical pilot).
> PERSONALIZED retrieval is resolved as on. Retrieval is an availability safeguard,
> not decision grounding (in RAG it is model input, with unmeasured effect).
> Explanation faithfulness is **not empirically validated**; free-text outputs need
> a separately validated evaluation method. Software tests are not financial
> validation. Text below that predates this note is kept as the historical record.


> **Stage naming (2026-12-11):** Stage F is end-to-end integration (implemented, see `docs/end_to_end_integration_spec.md`). Explanation and explanation-faithfulness work is **Stage F2**. Stage G onward is unchanged. Retrieval is an evidence-availability check only; it does not ground the recommendation.

**Prepared:** 2026-12-11. A blueprint, not manuscript text. The original manuscript is **not** modified. Results sections are placeholders: no number below the historical pilot may appear in the paper until it exists in an evaluation artefact.

---

## 0. Title: decide after Stage K, conditional on evidence

| Evidence at submission | Recommended title | Rationale |
|---|---|---|
| **Scenario A:** Stages E–K complete; all five configurations evaluated; Stage F2 validator measured | *An Auditable, Constraint-Aware Generative AI Copilot for Household Financial Decision Support: Design and Controlled Evaluation on a Synthetic Benchmark* | Keeps the copilot framing (now implemented). "Auditable" and "constraint-aware" name the mechanisms (K1, K2). "Synthetic benchmark" scopes the claims. "Explainable" is replaced by "auditable" unless D2 is measured. Then *"Explainable and Auditable ..."* is acceptable. |
| **Scenario B:** E–H complete; only the 35-scenario comparative pilot (K1) run | *Separating Generation from Decision: An Auditable Financial Decision-Support Architecture with a Preliminary Five-Configuration Evaluation* | Honest about the preliminary evidence. Signals the core idea. |
| **Scenario C:** no further implementation | *Towards an Explainable Financial Copilot: Architecture, Synthetic Benchmark and a Question-Only Baseline Pilot* | The reviewers' own fallback ("architecture proposal and preliminary baseline evaluation") |

**Current recommendation:** plan for A, and commit to B as the minimum viable revision. **Do not retain** "Explainable ... Personalized and Automated Financial Decision Support": "Automated" implies execution, which is out of scope (original §3). "Explainable" needs measured D2.

## Section-by-section plan

Each entry gives: **Now** (what the original says) · **Change** · **Implementation evidence required** · **Experimental evidence required** · **Tables/figures**.

### 1. Abstract
- **Now:** Implemented artefacts listed; BASELINE pilot results; other configurations not evaluated.
- **Change:** Structured abstract (problem / approach / evaluation / results / limits). Separate "implemented and evaluated" from "designed". State the synthetic scope and the absence of expert validation, unless it occurred.
- **Impl:** Stages reached. **Exp:** headline comparative results with denominators and CIs.
- **T/F:** none.

### 2. Introduction
- **Now:** Grounding, personalisation and constraint handling motivation; 5 contribution bullets.
- **Change:** The problem statement says *fluent ≠ appropriate / grounded / constraint-compliant / faithfully explained*. Objectives become research questions (§4). Contributions are rewritten as K1–K6, ordered by evidence (novelty plan §2).
- **Impl/Exp:** each bullet cites its evidence section.
- **T/F:** none (or a one-row teaser of the S003062 failure, if kept historical).

### 3. Research gap and related work
- **Now:** Financial LLMs/agents; benchmarks; retrieval; explainability; abstention. Personalisation not searched.
- **Change:** Add personalised LLM advice (Takayanagi 2025; Lo & Ross 2024), robo-advice (D'Acunto 2019), LLM-Modulo (Kambhampati 2024), citation evaluation (ALCE, RAGAS), abstention methods (Feng 2024), the FinLLM survey (Nie 2024), and governance (NIST AI RMF; RBI FREE-AI). Research-gap table + capability matrix (novelty plan §3, §6). Remove any universal negative.
- **T/F:** T-gap (research-gap table).

### 4. Research questions and contributions
- **New section.** Proposed RQs:
  - **RQ1** (layer effects): How do decision coverage, reference agreement, abstention and constraint violation change as retrieval, profile context, deterministic tools/ranking and hard constraints are added one at a time?
  - **RQ2** (abstention): Can typed abstention distinguish missing information from infeasibility, and how do configurations compare against oracle-based and disclosure-based references?
  - **RQ3** (explanations): Are explanations derived from decision artefacts verifiably supported, and does the validator detect seeded unfaithful claims?
  - **RQ4** (grounding): How well does BM25 retrieve relevant evidence (v1 vs v2), and are cited claims supported by the retrieved passages?
  - **RQ5** (benchmark validity): How sensitive are reference decisions to policy constants and generator parameters?
- Contributions K1–K6.

### 5. Problem formulation
- **Now:** Informal tuples (s, p, C_τ, h, d, artefacts).
- **Change:** Formal definitions: feasible set; lexicographic selection (evidence matrix Comment 4 §4.1); abstention predicate with typed reasons; confidence as a margin (Stage E); audit artefact as a typed record; claim validity as a resolvable path + value match. State explicitly that "suitability" is a risk score that is minimised (F-5).
- **Impl:** Stage E definitions frozen. **T/F:** T-notation (compact).

### 6. System architecture
- **Now:** Five layers with implementation status; Figs. 1–2.
- **Change:** Redraw with the six-level evidence legend. Show the copilot pipeline as implemented after Stage G. Add the end-to-end worked trace (Comment 2), including one abstention trace.
- **Impl:** Stages E–H. **T/F:** F1 (architecture), F2 (execution pipeline), T-config matrix (moved here from methodology).

### 7. Synthetic benchmark and data generation
- **Now:** Brief description; Table 1.
- **Change:** Exact parameter table (from code). Empirical distribution table. Explicit list of missing dimensions (employment, household, region…). Descriptive comparison with AIDIS 2019, clearly labelled non-validation. Template inventory (23 templates). Disclosure-gap audit (F-7). Reachability of every candidate (F-6). Sensitivity summary (Stage L.2) if run.
- **Exp:** L.2 (optional). **T/F:** T-generator, T-distribution, T-reachability, F4 (benchmark construction).

### 8. Reference policy and decision engine
- **Now:** Table 2 (pipeline, weights, constants), Table 3 (catalogue), the 0.07 audit note.
- **Change:** **Correct Table 2's confidence row (F-1).** Per-type hard-constraint table. The lexicographic formulation. Two worked examples (selection; full rejection → ABSTAIN). The literacy adjustment analysis (counterfactual table + outcome-by-literacy). Copilot vs oracle catalogues and the bridge (17/23). The circularity disclosure (F-3). Validity ladder (software / internal / reasonableness / expert / real-world).
- **Exp:** L.1 sensitivity; L.3 expert results if obtained. **T/F:** T-catalogue (both catalogues), T-constraints, F5 (filter-and-rank).

### 9. Retrieval and evidence grounding
- **Now:** Corpus table; pipeline; five-query check; licensing unverified.
- **Change:** Correct the retirement-document description (F-2). Corpus v1 vs v2 provenance table with licence evidence. Relevance-set construction and inter-annotator agreement. IR metrics. Evidence-support results (separate subsection).
- **Exp:** Stage I. **T/F:** T-corpus, T-retrieval-metrics, F6 (provenance), F11 (retrieval results).

### 10. Personalization
- **New section** (Stage D was not in the original).
- **Content:** Profile validation, lossless normalisation, ten derived features, field scoping, explicit unavailability. The difference between P_LITE (context to the LLM) and PERSONALIZED (context to deterministic tools). The personalisation-sensitivity method (D3).
- **Exp:** D3 profile-perturbation results. **T/F:** F7 (context assembly), T-features.

### 11. Confidence, abstention and constraints
- **New section** (Stage E).
- **Content:** Taxonomy and precedence; confidence definition and pre-registered threshold; the F-4 fallback rule (decision D-2); the two abstention references.
- **Exp:** RQ2 results. **T/F:** T-abstention-taxonomy, F12 (abstention and constraint outcomes).

### 12. Explanation and governance
- **New section** (Stage F2).
- **Content:** Ten-section explanation contract; deterministic vs LLM-rendered; claim validation; mutation-test design; audit persistence; reproducibility from the artefact (D5).
- **Exp:** RQ3 results. **T/F:** F8 (explanation and audit trail), T-explanation-contract, an example explanation (boxed).

### 13. Experimental methodology
- **Now:** Configuration ladder; isolation; model/prompt; pilot design.
- **Change:** The comparative protocol v2 (Stage J): scenario sets S1–S3 with the stratification rationale. State that **S1 (the historical 35) is deliberately non-representative**, and report population-weighted rates where meaningful. Configurations and toggles. Prompts with hashes. Model and digest. Repeats. Run-ID scheme. The metric-validity matrix. Historical pilot kept as a separate, clearly labelled study.
- **Not a clean ablation (Stage I, Task 22):** state explicitly that the five configurations are not an isolated-feature ablation. BASELINE, RAG and PERSONALIZED_LITE are LLM-based (free-text decision/explanation from `qwen2.5:7b-instruct`); PERSONALIZED and FULL_COPILOT are deterministic (decision-engine candidate scoring/ranking/hard constraints, with FULL_COPILOT additionally producing a structured, audit-record-based explanation). Because configurations differ in implementation kind as well as in which modules are toggled, an observed difference between any two configurations must not be attributed causally to one toggled module in isolation -- it may also reflect the deterministic/LLM boundary itself. Report differences descriptively per configuration pair; do not phrase results as "adding module X caused effect Y."
- **T/F:** T-protocol, T-metrics, F9 (methodology).

### 14. Results
- **Change:** 14.1 historical BASELINE pilot (verbatim numbers + post-hoc CIs, labelled). 14.2 comparative results per RQ1–RQ4, each metric with its denominator, CI and "n/a" where undefined. 14.3 category-wise and stratum-wise results. 14.4 failure analysis (unmapped, ERROR, unsafe decisions). No composite score.
- **T/F:** T-comparative, F10, F12.

### 15. Statistical analysis
- **New section.** The SAP, frozen in Stage J before inference:
  - **Unit of analysis:** scenario (paired across configurations). With repeats: scenario × repeat, analysed with a scenario-level summary (majority or mean) for confirmatory tests, and repeat-level variability reported descriptively.
  - **Primary outcomes** (confirmatory, pre-declared, few): (P1) unsafe-decision rate, FULL vs BASELINE; (P2) reference agreement, PERSONALIZED vs P_LITE; (P3) abstention F1 (oracle reference), FULL vs BASELINE. Everything else is secondary or exploratory.
  - **Tests:** binary paired outcomes use exact McNemar (or a mid-p variant) on discordant pairs. Effect size: paired risk difference with a Newcombe/Tango CI, and the discordant-pair odds ratio. Multi-configuration binary use Cochran's Q, then pairwise McNemar. Continuous or ratio metrics (latency, tokens, nDCG per query) use the paired Wilcoxon signed-rank test or a paired bootstrap of the mean difference (BCa CI, 10,000 resamples, fixed seed). Composite metrics with scenario-dependent denominators (P/R/F1, agreement over eligible) use the paired bootstrap over scenarios, recomputing the metric in each resample.
  - **Proportions** carry Wilson 95% CIs (Clopper–Pearson as a sensitivity check for n < 10).
  - **Multiplicity:** Holm correction within the confirmatory family -- which, by researcher decision (Stage I, Task 27), means exactly P1 and P2. P3 (abstention F1) reports its own paired bootstrap point estimate and 95% CI but is not Holm-adjusted and must not be described as a Holm-adjusted confirmatory finding; the method specified for it (a scenario-paired bootstrap) returns a CI, not a p-value, so it cannot literally enter a Holm step-down. Secondary outcomes reported with unadjusted CIs and labelled exploratory.
  - **Missing / failed inference:** ERROR records remain in the denominator of coverage and are reported per configuration. For agreement metrics, they are excluded from the eligible set, with a sensitivity analysis counting ERROR as failure (worst case). No re-runs except under a pre-declared infrastructure-failure rule, logged.
  - **Strata:** by scenario type and by sampling stratum (ordinary / edge / oracle-abstention / disclosure-gap). Stratum results are descriptive, and the minimum n is shown.
  - **Model-level variation:** if a secondary model is used, report it separately. No pooling across models.
  - **Forbidden inferences:** no significance from CI overlap; no causal claim from single scenarios; no claim from post-hoc subgroup p-values.
  - **Category-wise reporting (Stage I, Task 22):** the five scenario-category breakdown is descriptive/exploratory only. It does not form a second confirmatory family alongside P1–P3, and does not receive its own multiple-comparison correction.
  - **D5 decision reproducibility (Stage I, Task 22):** reported with a Wilson 95% CI, as a secondary/descriptive metric -- not part of the confirmatory family, not a between-configuration comparison.
  - **Information-sufficiency stratified analysis (Stage I, Task 22):** within each stratum, reuses the same primary test-selection rules as the unstratified comparison (paired binary outcomes: exact McNemar; composite metrics: paired bootstrap, 10,000 resamples) -- not a different method. Remains secondary/exploratory with unadjusted intervals, as already specified.
- **T/F:** T-statistics (effect sizes, CIs, adjusted p).

### 16. Case studies
- **Now:** 4 BASELINE cases selected by a fixed rule.
- **Change:** Keep the 4 historical cases verbatim (labelled historical). Add cases selected by a **pre-declared rule** from Stage K covering: agreement; disagreement; correct abstention; false abstention; unsafe decision; constraint-based abstention by FULL; the S003062 three-condition comparison; an explanation that the validator flags. Show each case across all five configurations side by side.
- **T/F:** T-cases, F13 (case-study comparison).

### 17. Discussion
- **Change:** Practical implications per RQ. What the deterministic boundary buys and what it costs (coverage, latency). Why benchmark agreement ≠ correctness. The circularity caveat. What a 3B model can and cannot do.

### 18. Limitations and threats to validity
- **Change:** Organise by validity type: internal (oracle–copilot rule overlap; single annotator where applicable), construct (benchmark policy ≠ financial truth; free-text classifier), external (synthetic profiles; missing household dimensions; one model family; English-only corpus), statistical (sample sizes; the S1 selection), and reliability (temperature, repeats). Include F-9's Home Credit correction.

### 19. Ethical and regulatory considerations
- **New section.** Educational decision support vs "investment advice" under the SEBI (Investment Advisers) Regulations, 2013 (quote the definition from the current text). RBI FREE-AI as an advisory framework. Safeguards before any consumer use: licensed-human oversight; disclosure that the system is not a registered adviser; suitability profiling consent and data protection; refusal/abstention for regulated advice; monitoring and incident logging; fairness review of profile-conditioned rules (cf. the literacy finding); evaluation on real anonymised data under ethics approval. **No claim of compliance or safety.**

### 20. Conclusion and future work
- **Change:** Only claims backed by §14–15. A status table (moved from the original Table 12) with the six-level legend.

### 21. References
- Verified list (novelty plan §4 + re-verified originals). No unverified "C" items.

## Appendices (proposed)
A. Full generator parameter table and template inventory. B. Complete constraint and scoring formulas (oracle and copilot). C. Prompts with hashes. D. Relevance-judgment guidelines. E. Expert-review protocol (and results if any). F. Reproducibility: commands, checksums, run IDs.

## What must not change
The historical pilot's numbers, run ID, case quotations and the OTHER-reason finding. They are reported verbatim and labelled historical. New intervals and derivations are labelled post hoc.
