# Dataset Provenance Audit

Independent, read-only inventory of every dataset downloaded, stored,
inspected, tested, executed, or evaluated in this project, with the
distinctions the audit brief specifically asked to be kept separate:
**downloaded / stored / inspected / exploratory analysis performed /
validation study performed / used in model inference / used in evaluation /
used in training.** These are different activities, and this document does
not describe one as another.

## 1. Synthetic household-finance benchmark (primary dataset)

| Activity | Status | Evidence |
|---|---|---|
| Generated | Yes | `simulations/generate_users.py`, `generate_scenarios.py`, seed 42 |
| Stored | Yes, tracked in `data/synthetic/` | `users.json` (1,000 records), `scenarios.json` (5,000 records), `ground_truth.json` (5,000 records) |
| Checksummed | Yes | `data/synthetic/experiment_manifest.json` — SHA-256 of all 3 files independently recomputed this audit and matched exactly |
| Used in model inference | Yes, BASELINE only | 35 of 5,000 scenarios (`docs/pilot_protocol.md`) |
| Used in evaluation | Yes | `results/evaluation/baseline_pilot/` |
| Used in training | No | No training code exists anywhere in this repository for any model |

No issue found. This dataset's provenance chain (generator → frozen file →
checksum → pilot selection → inference → evaluation) is fully reproducible
and was independently re-verified end to end during this audit.

## 2. Deterministic reference-policy records (ground truth)

| Activity | Status | Evidence |
|---|---|---|
| Generated | Yes | `src/decision/ground_truth.py`, reads only `users.json`+`scenarios.json` |
| Stored | Yes | `data/synthetic/ground_truth.json` |
| Used as evaluation oracle | Yes | `src/evaluation/metrics.py` joins pilot outputs to this file only after inference (confirmed: `experiments/run_experiment.py` has no import of `ground_truth.json` anywhere in its own module) |
| Used inside any agent | **No, by design** | Repo-wide grep for any `src/agents/*.py` importing `src.decision` → zero hits, confirmed this audit |

No issue found.

## 3. Home Credit Default Risk (Kaggle)

| Activity | Status | Evidence |
|---|---|---|
| Downloaded | Yes | `docs/dataset_cards/home_credit.md`: original 721,616,255-byte archive, downloaded via `kaggle competitions download` |
| Stored | Yes, locally only | `data/external/home_credit/`, 2.50 GB, 10 files — **confirmed present on disk this audit**, all 10 files dated 2019-12-11 (original download timestamps, unmodified since) |
| Gitignored | Yes | `.gitignore` has an explicit `data/external/` rule with an inline comment citing unverified licence terms; `git check-ignore -v` confirms the directory is actively ignored |
| Inspected (schema/content) | Yes, manually | `docs/dataset_cards/home_credit.md` documents row/column counts per file, the `TARGET` distribution, join coverage, and a column-by-column search of all 122 `application_train.csv` columns for profile-relevant fields |
| Referenced by any source code | **No** | Repo-wide grep this audit for `home_credit`, `application_train`, `HomeCredit`, `TARGET` across every `.py` file → the only hit is one descriptive prose sentence inside `reports/build_report.py` (a report-text string, not code that opens the file) |
| Exploratory analysis performed | **No** | No notebook, script, derived CSV, or plot exists anywhere in the repository that processes this dataset. `notebooks/` contains only a `.gitkeep` file. |
| Validation study performed | **No** | The dataset card's own "Preprocessing" section states this explicitly: "Not built yet. The intended scope, for approval before any code is written: ..." This is the dataset card accurately describing its own unperformed state, not an audit finding of inconsistency *within* the card. |
| Used in model inference | No | N/A — no code path exists |
| Used in evaluation | No | N/A |
| Used in training | No | N/A |
| Licensing/reuse status | **UNVERIFIED** | The dataset card states this explicitly and instructs: "check the 'Rules' tab on the competition page directly, logged in, before any publication, redistribution, or use beyond local research exploration" |

**Finding (NEEDS REVISION, propagated to the manuscript):** the dataset card
itself is accurate and appropriately hedged throughout. The **manuscript's**
Limitations section, however, states the dataset "was inspected only as a
narrow sanity check on debt-related thresholds" — this describes the
debt-threshold *comparison* (the proposed preprocessing) as having happened,
when only the raw files' schema and columns were manually read. This is the
single most important finding of this provenance audit: a clean example of
exactly the "dataset download vs. validation study" conflation the audit
brief warned against, found in the manuscript text (not in the dataset card,
which is already correct). See `docs/final_research_integrity_audit.md` §15
P1-1 for the exact recommended correction.

## 4. Financial evidence corpus (NCFE/AMFI documents)

| Activity | Status | Evidence |
|---|---|---|
| Downloaded | Yes | `docs/dataset_cards/financial_corpus.md` — 8 candidates downloaded round 1, 1 more round 2, direct HTTPS, originals preserved in `data/external/financial_corpus/raw/` |
| Stored | Yes, gitignored | 9 PDFs present on disk (confirmed this audit: `budgeting_how_to_plan_your_budget.pdf`, `debt_credit_score.pdf`, `debt_fl_loans.pdf`, `debt_types_of_loans_and_accounts.pdf`, `emergency_savings.pdf`, `investment_basics_of_mutual_funds.pdf`, `investment_investor_guide.pdf`, `retirement_atal_pension_yojna.pdf`, `retirement_retirement_planning.pdf`) |
| Content-inspected | Yes | Per-document provenance/content audit in the dataset card, including explicit authorship verification (e.g. 3 of 9 confirmed to be school student-competition submissions, not NCFE-authored) |
| Filtered to final corpus | Yes, 5 of 9 | 3 excluded (non-institutional authorship / redundant), 1 excluded (scheme-specific), 1 excluded (image-only PDF, no extractable text) |
| Checksummed | Yes | `data/external/financial_corpus/index/corpus_manifest.json` — **all 5 final-corpus PDFs' SHA-256 independently recomputed from the raw bytes this audit and matched exactly**, not merely re-read from the manifest |
| Chunked/indexed | Yes | 60 page-level chunks, **independently counted directly from `chunks.json` this audit** = 60 |
| Used in model inference | **No** | Confirmed this audit: zero `src.retrieval` import anywhere inside `src/agents/` |
| Used in evaluation | No | No evaluation artifact references retrieval |
| Licensing/reuse status | **UNVERIFIED** | No explicit terms found for any of the 5 documents; dataset card states this plainly |

No issue found beyond the pre-existing, already-disclosed UNVERIFIED
licensing status. The manuscript's framing ("implemented and tested as a
standalone component; not integrated into any agent") is accurate and was
independently reconfirmed.

## 5. Summary table

| Dataset | Downloaded | Stored | Inspected | Exploratory analysis | Validation study | Inference | Evaluation | Training |
|---|---|---|---|---|---|---|---|---|
| Synthetic benchmark | Yes | Yes | Yes | Yes (generation-time checks) | Yes (ground-truth audit) | Yes (BASELINE) | Yes | No |
| Reference-policy records | Generated | Yes | Yes | Yes | Yes | No (oracle only) | Yes | No |
| Home Credit Default Risk | Yes | Yes | Yes (schema/content only) | **No** | **No** | No | No | No |
| Financial evidence corpus | Yes | Yes | Yes | Yes (retrieval tests) | Partial (5-query manual relevance check) | **No** | No | No |

This table is the authoritative, independently-verified answer to "which
datasets were actually used for what" as of this audit.
