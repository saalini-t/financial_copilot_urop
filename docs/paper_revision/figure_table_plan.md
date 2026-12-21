# Figure and Table Plan

> **Status update (2026-12-11).** Stages E, F, F2 and G are **implemented and
> software-tested**. All five configurations are wired (`docs/configuration_spec.md`);
> only BASELINE has ever been run on benchmark scenarios (the historical pilot).
> PERSONALIZED retrieval is resolved as on. Retrieval is an availability safeguard,
> not decision grounding (in RAG it is model input, with unmeasured effect).
> Explanation faithfulness is **not empirically validated**; free-text outputs need
> a separately validated evaluation method. Software tests are not financial
> validation. Text below that predates this note is kept as the historical record.


> **Stage naming (2026-12-11):** Stage F is end-to-end integration (implemented, see `docs/end_to_end_integration_spec.md`). Explanation and explanation-faithfulness work is **Stage F2**. Stage G onward is unchanged. Retrieval is an evidence-availability check only; it does not ground the recommendation.

**Prepared:** 2026-12-11. Plan only. No figure or table has been produced. Every empirical figure must be generated **by script from an evaluation artefact**. Extend `paper/draft/scripts/generate_figures.py` / `generate_tables.py`, and add new scripts rather than editing outputs by hand. No figure may be drawn from hypothetical results.

## Global conventions

**Six-level evidence legend** (used in every architecture/pipeline/status graphic and the status table):

| Level | Meaning | Visual |
|---|---|---|
| Proposed | Designed only | Dashed outline, no fill |
| Implemented | Code exists | Thin solid outline, light fill |
| Tested | Unit/integration tests pass | Solid outline + ✓ badge |
| Integrated | Called from an agent `run()` | Solid outline, medium fill |
| Executed | Run on benchmark scenarios under a run ID | Thick outline |
| Evaluated | Metric computed against a predefined reference | Thick outline + dark fill |

Use a colour-blind-safe palette, with the legend on every figure. The status of each box is generated from a single source table (`docs/paper_revision/component_status.csv`, created when figures are built), so figures and text cannot drift apart.

**Typography and layout (reviewer request for Figs. 5, 6, 8):** ≥ 8 pt text at final print size; axis titles with units; denominators printed on or beside every bar ("2/4"); 95% CI error bars where defined; "n/a" drawn as hatched placeholders, never as a zero bar; single-column 3.5 in or double-column 7.1 in width; vector PDF/SVG output.

**Tables 8 and 12 split across pages (reviewer):** In Word, set "Keep with next" on all rows but the last, and turn off "Allow row to break across pages". Repeat the header row. In LaTeX, use `table` floats with `[t]` placement, or `\begin{minipage}`. Keep tables under ~0.6 of the page height, and move long tables (e.g. full constraint lists) to appendices. Table 12 is replaced by T10 below.

## Figures

| # | Figure | Status now | What it must show | Depends on | Must not show |
|---|---|---|---|---|---|
| 1 | Five-layer architecture | Conceptual figure exists (Fig. 1) | L1–L5 components with the six-level legend; module names (`src/...`); the LLM boundary drawn as a hard line; oracle drawn **outside** the system, linked to evaluation only | Status table after Stage G | Any component at a higher evidence level than verified |
| 2 | End-to-end execution pipeline | Partial (Fig. 2: BASELINE executed / FULL proposed) | The real data flow for FULL_COPILOT: profile → validation → features → candidates → tools → constraints → ranking → Stage E → evidence → audit assembly → explanation → claim validator → output. Swim-lanes for LLM vs deterministic. Branch arrows for each abstention reason. | Stages E–H | Paths not integrated (drawn dashed if shown at all) |
| 3 | Configuration comparison matrix | Fig. 3 (design status) | Rows = 5 configurations; columns = toggles (question, retrieval, profile, tools, catalogue, constraints, Stage E, Stage F2) + evidence level per cell. A second panel shows results only after K. | G (panel a), K (panel b) | Result values before K |
| 4 | Data generation and benchmark construction | Not present | Generator → users (n, seed) → templates (23) → scenarios (5,000) → oracle → ground truth (5,000; 25 abstentions) → checksummed manifest. Pilot/comparative subsets drawn from it with their selection rules. | None (can be drawn now) | — |
| 5 | Reference-policy filtering and ranking | Partly in Table 2 | Worked example: one scenario's candidates → hard-constraint pass/fail with rule IDs → lexicographic sort → winner; second panel: all-fail → ABSTAIN (e.g. S003062's oracle record) | None (from frozen `ground_truth.json`) | Weighted-sum "confidence" (F-1) |
| 6 | Retrieval and evidence provenance | Not present | Query → BM25 (k1, b) → ranked chunks with doc_id, page, publisher, date, licence status → `EvidenceBundle` (status) → audit artefact link; corpus fingerprint | Stage C (now); audit link after F | Licence as "verified" unless verified |
| 7 | Personalization context assembly | Not present | Raw profile → validation report → normalisation → ten derived features → field scope (included/excluded partition) → context; P_LITE vs PERSONALIZED consumers | Stage D (now), G for consumers | — |
| 8 | Explanation and audit trail | Not present | Audit artefact fields → explanation sections (ten) → claims with `source_field` → validator verdicts; one passing and one flagged example | Stage F2, H | An LLM-written rationale presented as the audit |
| 9 | Experimental methodology | Fig. 4 (pilot pipeline) | Protocol freeze → inference (per configuration, isolated) → raw persistence → separate evaluation process → oracle join → metrics → SAP. Historical pilot shown as a separate lane. | J | — |
| 10 | Comparative configuration results | Fig. 5 (BASELINE only) | Small multiples per metric (coverage, agreement, unsafe-decision rate, abstention F1, constraint violation, latency), 5 configurations, CIs, denominators, n/a hatched | K | A composite score |
| 11 | Retrieval evaluation | Not present | P@K, R@K, MRR, nDCG@K per corpus version with bootstrap CIs; per-type breakdown; evidence-support stacked bars (entails / consistent / unsupported) | I, K | Retrieval relevance presented as recommendation support |
| 12 | Abstention and constraint outcomes | Fig. 8 (BASELINE only) | Confusion-matrix tiles per configuration vs both references; abstention-reason distribution; unsafe decisions by scenario type | E, K | Abstention presented as automatically good or bad |
| 13 | Case-study comparison | Table 11 (BASELINE only) | One row per case, five configuration columns: decision/abstention, agreement, explanation verdict | K | Cherry-picked cases (selection rule printed in the caption) |

Existing Fig. 6 (category-wise) is merged into Fig. 10's per-type panel. Existing Fig. 7 (conceptual faithfulness framework) is replaced by Fig. 8 once Stage F2 exists. Until then it stays labelled "conceptual".

## Tables

| # | Table | Content | Source | When |
|---|---|---|---|---|
| T1 | Dataset distributions | Median [P5–P95] per numeric field; category counts; age and income bands; risk × horizon; missing dimensions listed | Script over frozen `users.json` (as in this audit) | Now |
| T2 | Generator parameters | Distribution and parameters per field with a code line reference | `simulations/generate_users.py` | Now |
| T3 | Candidate catalogues | Oracle catalogue and copilot catalogue side by side; bridge mapping (17/23; 6 unmapped with reason); per-candidate selection frequency (reachability, F-6) | Code + `ground_truth.json` | Now |
| T4 | Constraint definitions | Every oracle rule (B/D/E/I/R_HC*) and copilot rule (CP_*) with formula, the candidate it applies to, and binding frequency on the population | Code + frozen GT; copilot counts from a software check (labelled) | Now / after E |
| T5 | Configuration matrix | Toggles and inputs per configuration; prompt version; LLM calls per record | Configs + Stage G | After G |
| T6 | Metric definitions | Name, formula, denominator, reference, valid configurations (roadmap §4) | Stage J | After J |
| T7 | Experimental protocol | Scenario sets, model + digest, temperature, repeats, run IDs, seeds | Stage J manifest | After J |
| T8 | Comparative results | Rows = metrics, cols = configurations; value (k/n) [95% CI]; n/a | Stage K evaluation artefacts | After K |
| T9 | Statistical analysis | Confirmatory comparisons: discordant pairs, effect size [CI], exact p, Holm-adjusted p | SAP outputs | After K |
| T10 | Component status (replaces old Table 12) | Component × six evidence levels (ticks), with evidence pointer | `component_status.csv` | Updated at each stage |
| T11 | Case studies | Historical 4 (verbatim) + new pre-declared cases | Stage K | After K |
| T12 | Limitations / threats to validity | Threat, type, mitigation, residual risk | Manuscript | Any time |
| T13 | Historical pilot (old Tables 7–10) | Values verbatim + post-hoc Wilson CIs, labelled | Frozen `results/evaluation/baseline_pilot/` | Now |
| T14 | Literacy-adjustment analysis | Counterfactual reachability (0, ±0.035, ±0.07, ±0.10) and outcome × literacy | In-memory audit → re-run by a Stage L.1 script with a saved artefact before publication | Now (script needed) |
| T15 | Corpus provenance | v1 and v2 documents: publisher (confirmed?), date, URL, licence evidence, chunks | `provenance.py` + v2 manifest | Now (v1), after I (v2) |

**Note on T14:** the numbers in the evidence matrix were produced by an in-memory audit check. Before they appear in the paper, they must be regenerated by a committed Stage L.1 script that writes a versioned artefact.
