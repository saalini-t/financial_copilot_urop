# Final Research Integrity Audit

Independent, skeptical, read-only audit of the repository against the
manuscript (the PDF provided by the user, hereafter "the manuscript"). This
audit does not assume any earlier report in this repository — including
`docs/baseline_pilot_execution_report.md`, `docs/baseline_pilot_evaluation_report.md`,
and `docs/research_execution_status.md` — is correct; every substantive
claim below was re-checked against source code, data files, or a fresh,
independent recomputation during this audit, not against prior summaries.
Nothing was modified: no frozen dataset, reference policy, official raw
output, or approved protocol was touched. No new experiment was run.

## 1. Executive summary

**The manuscript's experimental claims are accurate.** Every headline pilot
number (decision rate, abstention rate, D1 agreement, constraint-violation
rate, guaranteed-abstention compliance, the full category and subset
breakdowns, and all four S003062 sub-claims) was independently recomputed
from the raw per-scenario JSON files using fresh code that imports nothing
from this project's own evaluation modules, and **every single value matched
exactly** — the official evaluation artifacts, and the manuscript's printed
figures. No fabricated number, no mislabeled denominator, and no discrepancy
was found anywhere in the experimental pipeline.

**The manuscript's implementation-status claims are also accurate.** RAG,
PERSONALIZED, and FULL_COPILOT were independently re-confirmed to be
schema-only stubs with zero retrieval/tool/constraint logic and zero real
output files; PERSONALIZED_LITE was confirmed to have **zero** code, config,
or test presence anywhere in the repository (not merely "incomplete" — it
does not exist as an artifact at all beyond its name in prose documents).
The BM25 retrieval index was independently confirmed to be genuinely
unwired from every agent (a repo-wide grep found zero import of
`src.retrieval` inside `src/agents/`).

**One real, if narrow, factual-accuracy problem was found**, introduced
during a manuscript revision pass that happened *after* this project's own
tooling handed off an editable Word document (see §2 for the evidence this
is what happened): the Limitations section's sentence on the Home Credit
Default Risk dataset ("was inspected only as a narrow sanity check on
debt-related thresholds") describes an analysis that, per the repository's
own dataset card, was **never built** — only the raw files' schema and
column content were inspected, not the comparative debt-threshold analysis
the sentence describes as having happened. This is reported as a P1 finding
(§15) with the exact correction needed.

**One genuine documentation/code mismatch was found** in the reference-policy
engine: `tie_epsilon` (and the manuscript's own Table 2, "Tie handling:
float ties use epsilon = 1e-6") is never actually read anywhere in
`src/decision/`; the real tie-breaking mechanism is exact-value catalogue
ordering, which happens to make ties structurally unreachable regardless of
epsilon. This does not affect any computed result (verified: the population's
actual `catalogue_order` values are a strict total order, so no tie is ever
reached on real data), but the documented *mechanism* is not what the code
does.

**Three new bibliography references appear in the manuscript PDF but not in
the repository's `references.bib`** (Wen et al. 2025 abstention survey;
Robertson & Zaragoza 2009 BM25; Qwen Team 2024 Qwen2.5 technical report).
All three were independently verified as real, accurately cited, relevant
additions — but the repository's canonical `.tex`/`.bib` source currently
cannot reproduce the PDF's full reference list, a reproducibility gap (§8,
§15).

No regulatory-compliance, safety, or real-world-correctness claim was found
anywhere in the manuscript; no comparative claim about RAG/PERSONALIZED/
PERSONALIZED_LITE/FULL_COPILOT was found; the manuscript does not claim the
"full copilot" has been validated.

## 2. Repository state

- `git log --oneline`: exactly 2 commits (`4701b23` initial commit,
  `e2b35cd` "feat: add baseline inference and BM25 retrieval"). HEAD =
  `e2b35cd2d79ceccfce7133984ead6ae335f58a33`. **No commit was made during
  any prior session's work on this project** -- everything from the pilot
  execution onward exists only as uncommitted, untracked files.
- `git status --short`: exactly one tracked-file modification
  (`src/evaluation/__init__.py`, a docstring update describing the new
  evaluation modules — not a frozen file); every other change is new,
  untracked files (the pilot run, evaluation artifacts, new `src/evaluation/`
  modules, the manuscript, and this audit's own outputs).
- `python -m pytest -q`: **230 passed, 1 skipped** (the skipped test is the
  opt-in, live-Ollama-required smoke test).
- All three frozen dataset checksums (`users.json`, `scenarios.json`,
  `ground_truth.json`) were recomputed with `hashlib` directly during this
  audit and matched `experiment_manifest.json`'s recorded values exactly.
- **New finding, this audit:** `paper/draft/~$main.docx` exists on disk, a
  Microsoft Word lock/auto-save file, timestamped **after** this project's
  tooling last wrote `paper/draft/main.docx`. This is conclusive evidence
  that **the user opened the generated `.docx` in Microsoft Word and edited
  it there** -- which is exactly what an editable DOCX deliverable is for.
  This explains why the manuscript PDF provided for this audit contains
  content (3 additional references, condensed/retitled prose, IEEE-style
  numbered sections) not present in the repository's current
  `paper/draft/sections/*.tex` files: **the PDF is a further-edited
  descendant of this project's DOCX output, not a separate or fabricated
  document, and not reproducible from the current `.tex` source as-is.**
  This audit treats the PDF as the authoritative statement of what the
  "manuscript" currently claims, and checks those claims against the
  repository, rather than treating the `.tex`/PDF divergence itself as an
  error.

## 3. Dataset and provenance audit

See `docs/dataset_provenance_audit.md` for the complete, dataset-by-dataset
account. Summary: the synthetic benchmark (1,000 users, 5,000 scenarios,
ground truth) is fully reproducible and checksum-verified; the Home Credit
dataset was downloaded, stored, and manually inspected, but **no exploratory
or validation analysis was ever coded or run on it** (confirmed: zero
references to it in any `.py` file outside one descriptive sentence in a
report-generation script, no notebook, no derived CSV/plot); the financial
evidence corpus (5 documents, 60 chunks) is provenance-audited with
independently-recomputed SHA-256 hashes matching the build manifest exactly.

## 4. Home Credit audit

Full detail in `docs/dataset_provenance_audit.md`. Headline finding: the
dataset exists on disk (2.5 GB, 10 files, gitignored), was manually
inspected and described accurately in `docs/dataset_cards/home_credit.md`
(which itself correctly labels its proposed preprocessing as "Not built
yet"), but **the manuscript's Limitations section overstates this** by
describing an "inspect[ion]... as a narrow sanity check on debt-related
thresholds" that was never actually coded or executed. See §15, P1-1 for the
exact correction.

## 5. Financial corpus audit

60-chunk claim independently confirmed by direct count of
`data/external/financial_corpus/index/chunks.json`. All 5 source PDFs'
SHA-256 independently recomputed from the raw files on disk and matched
`corpus_manifest.json` exactly (the manifest was not merely re-read, its
claims were re-derived from the actual bytes). BM25 integration into any
agent independently re-confirmed as **not present** (zero `src.retrieval`
imports inside `src/agents/`). Retrieval-quality claim in the manuscript
("a hand-written five-query relevance set... returned the correct document
for every query... No retrieval-quality claim... is made from five queries")
is appropriately scoped and not contradicted by anything found.

## 6. Five-layer implementation audit

| Config | Implemented | Tested | Integrated | Executed | Evaluated |
|---|---|---|---|---|---|
| BASELINE | Real: calls `OllamaLLMClient.generate()`, parses JSON, handles abstention/error paths (`src/agents/baseline.py`) | `test_baseline_agent.py` (10), `test_experiment_contracts.py` (30, incl. signature-level profile-isolation `TypeError` checks), `test_baseline_llm_smoke.py` (1, opt-in, skipped) | N/A (sole real config) | 35 real JSON files in `results/raw/baseline/` | 10 artifact files in `results/evaluation/baseline_pilot/` |
| RAG | **Stub only** -- `run()` is one line, `return build_stub_output(...)`; zero retrieval call | Generic contract/stub tests only | **Confirmed not integrated** -- zero `src.retrieval` import in `src/agents/` | `results/raw/rag/` contains only `.gitkeep` | None |
| PERSONALIZED | **Stub only** -- `profile` is passed through to `build_stub_output` only to populate `provenance["profile_user_id"]`, never used in any decision logic | Generic contract/stub tests only | N/A -- no logic to integrate | `results/raw/personalized/` contains only `.gitkeep` | None |
| FULL_COPILOT | **Stub only**, identical pattern to PERSONALIZED | Generic contract/stub tests only | N/A | `results/raw/full_copilot/` contains only `.gitkeep` | None |
| PERSONALIZED_LITE | **Does not exist in code.** Zero hits for `personalized_lite` in any `.py`/`.yaml` file; no `configs/personalized_lite.yaml`; every hit is in prose documentation | None | N/A | No `results/raw/personalized_lite/` directory exists at all | None |

`src/models/artifacts.py`'s `AuditArtifact`/`CommunicationArtifact` classes
exist but are never imported or instantiated by any agent -- confirming the
manuscript's own claim ("BASELINE records one `llm_inference` entry, which
is not an audit artefact in the Layer 5 sense").

**This table exactly matches the manuscript's own Table 12 and Fig. 3.**
No overclaim found anywhere in this area.

## 7. Configuration matrix

See §6 above -- the manuscript's Fig. 3 (experimental configuration matrix)
is accurate against the independently re-derived table.

## 8. Financial reference-policy audit

Full detail from an independent, fresh read of `src/decision/*.py` (not
re-trusting `docs/ground_truth_scoring.md`'s own framing):

- **Software correctness:** No off-by-one, sign, or clipping-bound errors
  found. Division-by-zero is guarded at every divisor actually reachable on
  the real population, with one exception: `retirement_goal_target`'s
  fallback path has no explicit zero-income guard. This is a **latent, not
  active, bug** -- unreachable on the current frozen dataset, since
  `generate_users.py`'s income distribution has a floor of ₹8,000 -- but it
  is not defensively guarded in code, so a future population with zero-income
  users would hit a `ZeroDivisionError`.
- **Internal logical consistency:** The documented priority order (hard
  constraints → lexicographic soft-score key → catalogue-order tie-break) is
  exactly what `ranking.py` does, traced line by line. **However:**
  `tie_epsilon` (`configs/base.yaml`, and the manuscript's Table 2) is
  defined but **never read anywhere in `src/decision/`** -- the actual tie
  check is exact tuple equality, and ties are structurally unreachable
  because `catalogue_order` is a unique integer per candidate (confirmed:
  `test_catalogue_order_is_stable_and_zero_indexed` passes). This is a real
  mismatch between the documented mechanism and the actual code, though it
  has no effect on any computed result.
- **Financial plausibility:** constants are internally consistent (e.g.
  `ASSUMED_ANNUAL_RETURN` rises monotonically with risk tolerance;
  `MIN_ACTIONABLE_AMOUNT` is small relative to the simulated income
  distribution). No internally-contradictory constant found.
- **External validity:** accurately and explicitly disclaimed in the code's
  own docstrings and in `docs/ground_truth_scoring.md` -- no oversell found.
- **Unverified assumptions:** every magic number in `candidate_evaluator.py`
  is asserted by comment, none cites an external source -- consistent with,
  and correctly disclosed as, "synthetic benchmark assumption," never
  presented as validated.
- **Population bias:** the previously-documented MODERATE/GROWTH
  reachability fix was independently re-verified against the *current*
  frozen data (not merely re-stated): risk-tolerance/horizon correlation
  computed fresh at **0.877**; current INVESTMENT_ALLOCATION ground-truth
  distribution (of 1,000) is AGGRESSIVE 347, BALANCED 328, CONSERVATIVE 255,
  MODERATE 39, GROWTH 31 -- matching the documented post-fix claim exactly.

`python -m pytest tests/test_ground_truth.py tests/test_candidate_catalogue.py -v`
→ **33 passed**, independently re-run during this audit.

## 9. Experimental integrity audit

Independently re-derived the 35-scenario sample from scratch (re-implementing
`docs/pilot_protocol.md`'s documented `random.Random(42)` procedure against
the live `scenarios.json`/`ground_truth.json`), and it matches the documented
list and the actual scenario IDs present in the official run's
`raw_outputs/` exactly. All file counts (35 raw/parsed/metadata records, 35
in `results/raw/baseline/`) confirmed directly.

## 10. Independently recomputed metrics

Using fresh code that imports nothing from this project's own
`src/evaluation/`:

| Metric | Independently recomputed | Official evaluation artifact | Manuscript | Match? |
|---|---|---|---|---|
| Decisions / Abstentions / Total | 7 / 28 / 35 | 7 / 28 / 35 | 7/35, 28/35 | ✓ |
| Abstention rate by subset | ordinary 16/20, edge 8/10, guaranteed 4/5 (all 80%) | same | same | ✓ |
| Category decisions/abstentions | BUDGETING 2/4, DEBT 3/8, EMERGENCY 1/5, INVESTMENT 1/5, RETIREMENT 0/6 | same | same | ✓ |
| Guaranteed-abstention, per scenario | S001867/S002872/S003682/S003687 abstained; **S003062 alone did not** | same | same | ✓ |
| D1: eligible / agree | 4 / 2 | 4 / 2 | 4/2 (50%) | ✓ |
| Constraint violations | 1 of 5 classifier-mapped decisions, `[S003062]` | same | 1/5 (20%) | ✓ |
| S003062: savings | ₹517.96 (raw `users.json`) | n/a | ₹517.96 | ✓ |
| S003062: cash flow | 18,970.9 − 21,050.28 = **−2,079.38** (recomputed) | n/a | −₹2,079.38 | ✓ |
| S003062: REPAY_LOAN feasibility | `feasible=False`, `D_HC1_INSUFFICIENT_SAVINGS` (raw `ground_truth.json`) | same | same | ✓ |
| S003062: question discloses savings? | No (`"I have loans totaling ₹264,488..."`) | n/a | correctly stated as omitted | ✓ |

**Zero discrepancies found anywhere in this table.** A minor **labeling
clarity issue**, not a correctness issue, is worth fixing: the manuscript's
Table 7 lists both "Constraint-violation rate: 1/5 (the 5 classifier-mapped
decisions)" and, two rows below, "Guaranteed-abstention compliance: 4/5 (the
5 guaranteed-abstention scenarios)" -- these are two *different* sets of
five, and a reader skimming the table could conflate them. The manuscript's
own footnote text already disambiguates this correctly in words; a bolder
visual distinction (e.g. a table rule or distinct note) would help.

## 11. D1-D5 audit

| Dimension | Protocol exists | Metric computation exists | Tested | Executed | Reported |
|---|---|---|---|---|---|
| D1 Correctness | Yes (`docs/evaluation_protocol.md`) | Yes (`src/evaluation/metrics.py`, `decision_classifier.py`) | Yes (`tests/test_evaluation_pilot.py`) | Yes, on the 35-scenario pilot | Yes -- 2/4, with denominator disclosed |
| D2 Faithfulness | Yes (5 perturbation tests, A-E) | No | No | No | Correctly reported as not measured (no audit artifact exists) |
| D3 Personalisation | Yes | No | No | No | Correctly reported as not measured (no profile access) |
| D4 Abstention | Yes (3 metrics: unsafe rate, precision, recall) | **Partial** -- only guaranteed-abstention compliance and constraint-violation counts are computed; abstention precision/recall against reference abstentions (which would require abstention outside the guaranteed subset to be checked against the oracle) is **not implemented** | Partially | Partially | Manuscript correctly states "Precision and recall not computed" |
| D5 Governance | Yes (3 metrics) | No | No | No | Correctly reported as not measured |

No mismatch found between what the manuscript claims is measured and what
`src/evaluation/` actually computes for any of the five dimensions.

## 12. Manuscript claim audit

See `docs/manuscript_claim_evidence_matrix.md` for the full claim-by-claim
table. Summary: of the manuscript's substantive claims, the overwhelming
majority are VERIFIED IMPLEMENTATION / VERIFIED EXPERIMENT / SUPPORTED
INTERPRETATION. One claim is classified **NEEDS REVISION** (the Home Credit
Limitations sentence, §15 P1-1). No claim is classified INCORRECT in the
sense of contradicting a measured number; the Home Credit sentence is
"NEEDS REVISION" because it describes an unperformed analysis as performed,
which is a category error (inspection vs. validation study), not a false
number.

## 13. Figures and tables audit

All figures reused or regenerated by `paper/draft/scripts/generate_figures.py`
were independently checked. The three claimed-empirical figures (5, 6, 8)
read exactly the JSON fields they claim, with current values matching; the
conceptual figures (1-4, 7, plus the three pipeline diagrams) contain zero
data-loading calls, confirming they carry no hidden real numbers. **One
cosmetic-only deviation found:** the "35/35" output-validity figure in
Figures 5/8 and the first two rows of `table_main_results` are hardcoded
literals rather than read from `evaluation_manifest.json`'s
`scenario_validation_summary` field -- the value (35/35) is correct, but
this is a real, if harmless, departure from the scripts' own stated
principle that no number should be hand-typed.

## 14. Reference audit

16/16 existing `references.bib` entries previously verified (see
`docs/paper_reference_verification_report.md`). The 3 references newly
appearing in the manuscript PDF were independently verified in this audit:

| Ref | Claim | Verification |
|---|---|---|
| Wen et al., "Know Your Limits: A Survey of Abstention in LLMs" | TACL vol. 13, pp. 529-556, 2025, DOI 10.1162/tacl_a_00754 | **Confirmed** -- author list, venue, pages, DOI all match exactly |
| Robertson & Zaragoza, "The Probabilistic Relevance Framework: BM25 and Beyond" | Found. Trends Inf. Retr. vol. 3, no. 4, pp. 333-389, 2009 | **Confirmed exactly** |
| Qwen Team, "Qwen2.5 Technical Report" | arXiv:2412.15115, 2024 | **Confirmed** |

**Gap:** none of these 3 exist yet in `paper/draft/references.bib` -- the
repository's LaTeX source cannot currently reproduce the PDF's full
bibliography (see §2's explanation of why, and §15 P1-2 for the fix).

## 15. Prioritized issues

### P0 -- Critical integrity problems
**None found.** No fabricated result, no fabricated reference, no
mislabeled denominator, no claim of validation/safety/compliance beyond
what the data supports, and no confusion between the oracle and an agent's
own decision logic was found anywhere in the manuscript or repository.

### P1 -- Required before submission

1. **Home Credit Limitations sentence overstates what was done.** The
   manuscript states the dataset "was inspected only as a narrow sanity
   check on debt-related thresholds." The repository's own dataset card
   (`docs/dataset_cards/home_credit.md`, "Preprocessing" section) states
   this specific comparative analysis is "Not built yet... awaiting
   approval." Only the raw files' schema/columns were manually inspected,
   not the debt-threshold comparison the sentence describes.
   **Required action:** revise to something like "The Home Credit Default
   Risk dataset's schema was manually inspected to confirm it lacks fields
   for risk tolerance, horizon, goals, liquidity and literacy; the
   debt-threshold sanity-check comparison itself has not yet been built or
   run." Does not touch any frozen artifact; a text-only manuscript
   correction. Not a blocker on frozen research artifacts and requires no
   new experiment.
2. **3 new references not synced into `paper/draft/references.bib`.** Add
   `wen2025abstention`, `robertson2009bm25`, `qwen2024technical` entries
   (all independently verified above) so the LaTeX source can reproduce the
   PDF's bibliography. Does not touch frozen artifacts.
3. **`tie_epsilon` documentation/code mismatch.** Either (a) correct
   `docs/ground_truth_scoring.md` and the manuscript's Table 2 to say tie
   handling is by exact catalogue order (epsilon is defined but unused), or
   (b) actually wire `tie_epsilon` into the soft-score comparison in
   `ranking.py` for defensive correctness even though it currently never
   changes behavior. (a) is the minimal, non-code-touching fix; (b) would
   be a small, low-risk code change requiring explicit authorization since
   it touches the frozen reference-policy engine.
4. **Table 7's two distinct "5" denominators could confuse a reader.**
   Low-effort clarity fix: a footnote or visual separation distinguishing
   "the 5 classifier-mapped decisions" from "the 5 guaranteed-abstention
   scenarios."

### P2 -- Valuable additional research
1. Add an explicit zero-income guard to `retirement_goal_target` for
   defensive correctness (currently unreachable, not urgent, but a genuine
   latent gap).
2. Systematically audit all question templates for the S003062-style
   disclosure gap (already named as future work in the manuscript).
3. Investigate the RETIREMENT category's 0/6 decision rate with evidence
   (already named as future work).
4. Replace the hardcoded "35/35" literals in `generate_figures.py`/
   `generate_tables.py` with a read from `evaluation_manifest.json` for full
   consistency with the scripts' own stated design principle.

### P3 -- Future work (correctly not represented as completed anywhere)
RAG/PERSONALIZED/FULL_COPILOT implementation and evaluation; resolving and
implementing PERSONALIZED_LITE; the full 5,000-scenario benchmark run; a
pre-registered statistical-analysis plan; literature search specifically on
personalization in AI financial decision support (the abstention-specific
gap is now partially filled by the Wen et al. citation, but the
personalization-specific gap remains open, and the manuscript says so).

## 16. Exact list of outstanding implementation and verification tasks

See P1/P2/P3 above; nothing additional to add beyond what is already listed
there.

## 17. Submission-readiness assessment

**The manuscript's experimental and implementation claims are sound and
independently verified.** Before external submission, address the 4 P1
items above (all text/bibliography fixes or a documentation correction; none
require a new experiment or touch a frozen artifact). The P2 items would
strengthen the paper but are not blockers. No P0 issue exists. The research,
as reported, is an honest account of a single-configuration exploratory
pilot with disclosed, appropriate limitations -- the independent audit found
no instance of a result, implementation status, or reference being
overstated beyond the one P1 sentence identified in §4/§15.
