# Corpus Quality Report (Stage I, Task 3, Step 3)

Audit only. The corpus is not changed, replaced, or re-indexed by this
report. Source: `docs/dataset_cards/financial_corpus.md` (the original
content audit, rounds 1-3) and `src/retrieval/provenance.py` (the frozen,
hand-transcribed per-document provenance table), both read, neither
modified.

## The 5 approved documents

| Document | Publisher confirmed? | Licence | PDF date | Relevance to Indian household finance |
|---|---|---|---|---|
| `budgeting_how_to_plan_your_budget` | **No** — NCFE tagline present, no letterhead | Unverified | 2015-01-20 | Generic 4-step budgeting method; no India-specific figures |
| `debt_fl_loans` | **Yes** — NCFE letterhead confirmed in-body (page 1 and page 6) | Unverified | 2017-01-12 | Loan cost, repayment planning, "don't borrow to repay debt" — directly on-topic |
| `emergency_savings` | **Yes** — NCFE letterhead confirmed in-body | Unverified | 2017-01-13 | Explicit, named "Always have an Emergency Fund" section |
| `investment_investor_guide` | **Yes** — AMFI, SEBI-recognized self-regulatory body, signed preface | Unverified | 2008-07-07 (3rd edition) | Fund-type/life-stage suitability guidance; **AUM/scheme-count statistics are 18 years stale and must not be cited as current** |
| `retirement_retirement_planning` | **No** — "The Palace School" narrative/competition template | Unverified | 2022-12-19 | General retirement-corpus methodology (worked example); **non-institutional authorship** |

**Licensing: unverified for all 5, without exception.** No document or its
e-library hosting page states reuse terms. This is not "verified as
permissively licensed" — it is simply unknown, and every retrieved
passage's `provenance.licence_status` field says so explicitly
(`src/retrieval/provenance.py`). This report does not claim otherwise.

**Currentness:** PDF creation dates range 2008-2022 (NCFE/AMFI dates are
PDF-metadata dates, not confirmed first-publication dates). The AMFI
investor guide's structural content (fund types, suitability) is
reasonably durable; its cited AUM/performance statistics are not and are
flagged as such in the dataset card.

**Source quality (NCFE/AMFI vs. non-institutional):** 2 of 5 documents
(`budgeting_how_to_plan_your_budget`, `retirement_retirement_planning`)
do not carry a confirmed institutional letterhead. The retirement document
in particular is a school student-competition narrative template (same
genre as the `debt_credit_score.pdf` candidate the dataset card's round 2
explicitly rejected in favor of `debt_fl_loans.pdf` for exactly this
reason) — it was kept as the RETIREMENT slot's primary document only
because no stronger general-methodology alternative was found among the
9 documents originally downloaded (the rejected `retirement_atal_pension_yojna.pdf`
is scheme-specific, not general guidance, so it would not have been a
better choice either). `src/retrieval/grounding.py`'s
`UNCONFIRMED_PUBLISHER_DOCUMENTS` set surfaces this at retrieval time
(`EvidenceStatus.UNTRUSTED_SOURCE`) rather than silently treating all 5
documents as equally authoritative.

## Known, pre-existing retrieval-quality limitation

`docs/dataset_cards/financial_corpus.md`'s round-3 entry already documents
this (not a new finding): no stemming is implemented
(`src/retrieval/corpus.py::tokenize`, frozen), so a query's singular term
("essential") can fail to token-match a page's plural form ("Essentials"),
measurably pushing a correct result down in rank (confirmed case:
BUDGETING's best match ranks 4th instead of top-3).
`src/retrieval/grounding.py`'s document-topic-level relevance check (this
stage's addition) is immune to this specific failure mode as long as
*some* chunk from the correct document lands in the top-`k`, but does not
fix the underlying ranking-quality issue.

## Questionable / dropped documents (not in the active corpus)

For completeness, documents considered and rejected during the original
content audit (`docs/dataset_cards/financial_corpus.md`), not re-litigated
here: `debt_credit_score.pdf` and `investment_basics_of_mutual_funds.pdf`
(both non-institutional, school-competition content),
`debt_types_of_loans_and_accounts.pdf` (no extractable text),
`retirement_atal_pension_yojna.pdf` (scheme-specific, not general
guidance). None of these are referenced by any code in this repository.

## Corpus-improvement proposal (NOT executed — proposal only)

Per the task's restriction, nothing below is implemented. This is a
list of what a future, separately-approved corpus round could do:

1. **Replace the retirement document.** Search specifically for an
   NCFE/RBI/PFRDA-authored general retirement-planning methodology
   document (not scheme-specific, like the rejected APY document) to
   close the one remaining `UNTRUSTED_SOURCE` slot.
2. **Add a second document per topic.** The current 1-document-per-topic
   design (`src/retrieval/grounding.py::SCENARIO_DOCUMENT`) makes
   `EvidenceStatus.CONTRADICTORY` structurally unreachable on real data —
   confirmed by `tests/test_retrieval_grounding.py`, which can only
   exercise it with a synthetic fixture. A second, independently-authored
   document per topic (ideally one that occasionally disagrees on a
   specific numeric guideline, e.g. a different illustrative inflation
   rate) would let contradiction-handling be tested against real
   retrieval instead of only unit-tested code.
3. **Investigate stemming**, e.g. a minimal suffix-stripping stemmer or an
   existing lightweight library, and re-run
   `tests/test_retrieval_bm25.py`'s manual query set to see whether it
   resolves the documented ranking issue without a larger dependency.
4. **Licence verification.** Contact NCFE/AMFI directly, or find an
   explicit reuse-rights statement, rather than continuing to mark every
   document `licence_status="unverified"`.
5. **A second corpus *version*** (not a silent edit): a new `raw/` set,
   a new `corpus_manifest.json` fingerprint, and an explicit side-by-side
   comparison against the current 5-document corpus — never an in-place
   replacement of the frozen one.

None of the above is scheduled; this section records options for a future
stage to choose from, not commitments.
