# Draft manuscript — working notes

Companion to `paper/draft/main.tex`. Updated across three production stages:
the initial draft (placeholders only), Part 2's evaluation-stage findings,
and Part 3 (final manuscript, figures, tables, bibliography verification,
and the editable DOCX). See `docs/final_paper_reproducibility.md` for how to
regenerate every generated artifact from source.

## How this draft was produced (initial stage)

Written directly from the repository's current implementation, tests, and
design documents (full list inspected: `README.md`,
`docs/research_execution_status.md`, `docs/experiment_design.md`,
`docs/experiment_protocol.md`, `docs/reproducibility.md`,
`docs/architecture.md`, `docs/data_dictionary.md`,
`docs/evaluation_protocol.md`, `docs/ground_truth_scoring.md`,
`docs/dataset_cards/financial_corpus.md`, `docs/dataset_cards/home_credit.md`,
`src/decision/*.py`, `simulations/generate_users.py`,
`simulations/generate_scenarios.py`, `src/agents/baseline.py`,
`src/agents/_llm_client.py`, `src/agents/prompts/baseline_v1.txt`,
`configs/*.yaml`, `src/retrieval/corpus.py`, `src/retrieval/bm25_index.py`,
`experiments/build_retrieval_index.py`,
`data/external/financial_corpus/index/corpus_manifest.json`, the test suite
under `tests/`). `README.md` was read but explicitly **not** relied on for
status claims, since it remains stale (states "133/133 automated tests
passing" vs. the current 230 passed/1 skipped, and lists real LLM/RAG calls
as "not yet implemented" vs. the current real BASELINE inference and tested
BM25 index) — not updated during Parts 1-3, since none of those tasks' scope
included general repository documentation beyond the manuscript itself.

**No frozen dataset, experiment configuration, reference-policy
implementation, pilot protocol, baseline prompt, or official experimental
output was ever modified while producing this manuscript, across Parts 1-3.**
Nothing was committed or pushed.

## LaTeX toolchain and figures (updated, Part 3)

No `pdflatex`, `xelatex`, `latexmk`, `tectonic`, or `pandoc` is installed in
this environment (checked repeatedly across all three production stages) --
**the manuscript has still never been compiled**. `paper/draft/scripts/audit_latex.py`
performs a structural audit instead (brace/math balance, citation/reference
resolution, file existence, table column-count consistency, no leftover
placeholder markers) and currently reports **0 errors, 0 warnings**. All
figures that were originally hand-written as inline `tikzpicture`
environments (Figures 2-4, 7, plus the dataset/reference-policy/retrieval
pipeline diagrams) were converted to pre-rendered matplotlib images during
Part 3, specifically because they could not be compile-verified and because
a DOCX cannot embed a `tikzpicture` at all -- this reduced compile risk
rather than adding it. See `docs/final_paper_reproducibility.md` for the
full figure/table/DOCX regeneration pipeline.

## 1. Bibliography verification (resolved, Part 3)

All 16 references in `references.bib` were checked against live sources
(arXiv, ACL Anthology, NeurIPS/NIPS proceedings, ICLR/KDD/IJCAI venue pages,
Kaggle) via web search. **Full report: `docs/paper_reference_verification_report.md`.**

- **15/16 confirmed exactly as cited.**
- **1 real error found and corrected:** `yu2025finmem` (FinMem) was
  inherited from the pre-existing `report/main.tex` with the wrong venue/year
  ("IEEE Transactions on Big Data, 2025" -- no such publication found). The
  actual venue is the AAAI Spring Symposium Series (2024); corrected and the
  citation key updated to `yu2024finmem` throughout.
- **1 entry (`ribeiro2016lime`, LIME) could not be re-confirmed live** --
  one search hit a rate-limit error, not retried. Reported from training
  knowledge only; flag for a final check before any external submission.
- `yao2023react` (previously flagged as present in the `.bib` but unused in
  body text) is now actually cited, in Section 5 (architecture), where it is
  topically relevant (the reason-then-act pattern of the LLM's three call
  sites) -- resolved by using it correctly, not by deleting it.
- **Still open:** a real literature search for personalization-specific and
  abstention/governance-specific prior work (Section 2, "Related Work")
  was not performed in any of the three stages -- flagged there explicitly
  rather than filled with a loosely-fitting citation.

## 2. Unresolved research-design decisions

1. **`PERSONALIZED_LITE`'s exact scope is undocumented.** Still true as of
   Part 3. The manuscript (Tables in Sections 8-9) lists it as "unresolved"
   throughout rather than guessing a definition. **Action needed:** write
   its scope into `docs/experiment_design.md` / `docs/experiment_protocol.md`
   before it is ever evaluated.
2. **Whether the existing BM25 index should be integrated into
   `src/agents/rag.py` before or after the next pilot round.** Still not
   decided anywhere in the repository.
3. **RAG's, PERSONALIZED's, and FULL_COPILOT's fate for the next pilot
   round.** Still not decided for the eventual full 5,000-scenario run
   (the BASELINE-only scoping is settled only for the pilot already run).
4. **No statistical-analysis plan exists** for a future cross-configuration
   comparison. The manuscript (Section 10, "Statistical interpretation")
   explicitly states why none was attempted for this single-configuration
   pilot, which is the right call for *this* result, but a plan must still
   be written before any multi-configuration run is scored.
5. **Where the pilot protocol and any future pilot manifest should live**
   -- still `docs/pilot_protocol.md` (markdown) vs. a frozen, checksum-bearing
   JSON artifact. Not decided.
6. **Licensing/reuse status of the five retrieval-corpus documents and the
   Home Credit dataset remains UNVERIFIED.** Blocking before any publication,
   redistribution, or external sharing of derived material -- including this
   manuscript, if it is ever submitted somewhere that would redistribute the
   corpus text itself (the manuscript currently only quotes short excerpts).
7. ~~No minimal D1 scorer exists~~ -- **resolved** (Part 2):
   `src/evaluation/metrics.py` + `decision_classifier.py`.
8. **The D1 classifier is a fresh, minimally-checked dependency** (checked
   against only 7 real + 10 synthetic cases). Every D1 number in the
   manuscript discloses the eligible denominator (4) alongside the rate, by
   design -- never just "50%" alone.
9. **No systematic audit exists of question-template field disclosure vs.
   ground-truth hard-constraint inputs** across scenario types -- only the
   one `S003062` case (Case Study B) was root-caused by hand. The manuscript
   (Case Study B's "Limitation" and Section 11) explicitly declines to
   generalize from this single instance. Worth a dedicated audit before any
   claim broader than "this one template has this one gap."
10. **New (Part 3): no automatic section numbering survives into the DOCX**
    (see `docs/final_paper_reproducibility.md`) -- cross-references there
    resolve to heading titles, not numbers. Not a research-design issue, but
    worth knowing before using the DOCX as a numbered-reference document.

## 3. Current manuscript status (Part 3 -- complete for this round)

The manuscript now reports the actual, verified 35-scenario BASELINE pilot
throughout. Every item previously listed under "sections that must be
updated after experiments" is done for this round:

- **Abstract:** rewritten (not appended) to report the actual pilot scope
  and headline numbers, with the explicit non-claims the pilot does not
  support.
- **Results (Section 10):** complete, with 5 tables and 4 figures generated
  directly from `results/evaluation/baseline_pilot/*.json` -- no hand-typed
  measured number anywhere in these tables (see `generate_tables.py`).
- **Case Studies (new Section, between Results and Discussion):** all four
  cases (CASE-A `S001272`, CASE-B `S003062`, CASE-C `S000155`, CASE-D
  `S004928`) integrated with verbatim quotes from the official records.
- **Discussion (Section 11):** rewritten as an empirical discussion of what
  the executed pilot actually shows, with explicit boundaries on what it
  does not (no cross-configuration claim, no safety claim).
- **Evaluation Framework (Section 9):** the "planned evaluation matrix" now
  marks D1 and D4 "measured" (bold, with the exact denominator) for
  BASELINE; a new subsection documents the D1 classifier as a measurement
  tool, per `docs/experiment_design.md`'s own anticipation of this need.
- **Methodology (Section 8), pilot-design subsection:** rewritten from
  "proposed, not executed" to a factual execution report (model digest,
  retry policy, completion counts), with Figure 4 (the full executed
  pipeline) and Figure 3 (configuration matrix) added.
- **Limitations (Section 12):** extended with pilot-execution-specific
  limitations (single run, single prompt/model, classifier validity scope,
  question-only-baseline scope) on top of the pre-existing benchmark-level
  limitations.
- **Bibliography:** verified (Section 1 above).

**What remains genuinely unavailable, and is stated as such throughout the
manuscript rather than worked around:** anything about RAG, PERSONALIZED,
PERSONALIZED_LITE, or FULL_COPILOT (none executed); any statistical-
significance claim; any cross-configuration comparison; D2/D3/full-D5
(no audit artifact exists to measure them against).

## Files added or modified in Part 3

```
paper/draft/main.tex                        (status box + new section \input updated)
paper/draft/sections/00_abstract.tex          (rewritten)
paper/draft/sections/01_introduction.tex       (RQ framing + contributions updated)
paper/draft/sections/02_related_work.tex        (yu2024finmem key fix)
paper/draft/sections/05_architecture.tex         (Figure 2 + ReAct citation added)
paper/draft/sections/06_benchmark_dataset.tex     (tikz -> image figures; cross-refs added)
paper/draft/sections/07_retrieval.tex              (tikz -> image; Figure 7 + subsection added)
paper/draft/sections/08_methodology.tex             (Figures 3-4; pilot-execution rewrite)
paper/draft/sections/09_evaluation.tex               (D1-classifier subsection; matrix updated)
paper/draft/sections/10_results.tex                   (full rewrite: real results, 5 tables, 4 figures)
paper/draft/sections/10b_case_studies.tex               (new: 4 case studies + summary table)
paper/draft/sections/11_discussion.tex                   (full rewrite: empirical discussion)
paper/draft/sections/12_limitations.tex                   (extended)
paper/draft/sections/13_conclusion.tex                     (rewritten)
paper/draft/references.bib                                  (yu2024finmem fix, SHAP pages added)
paper/draft/figures/{fig2-fig8,pipeline_*}.{pdf,png}          (new, generated)
paper/draft/figures/architecture_diagram.png                   (copied in; was missing)
paper/draft/tables/*_body.tex                                   (new, generated data-table rows)
paper/draft/scripts/generate_figures.py                          (new)
paper/draft/scripts/generate_tables.py                            (new)
paper/draft/scripts/build_docx.py                                  (new)
paper/draft/scripts/audit_latex.py                                   (new)
paper/draft/main.docx                                                 (new, generated)
docs/paper_reference_verification_report.md                            (new)
docs/final_paper_reproducibility.md                                      (new)
```

Unchanged from the initial stage (figures reused as-is):
`paper/draft/figures/risk_tolerance_distribution.png`,
`income_expenses_scatter.png`, `financial_literacy_distribution.png`
(the last remains unused by `main.tex`).
