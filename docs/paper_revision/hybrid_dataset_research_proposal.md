# Research Proposal: A Benchmark v2 Combining Real-World Grounding and Synthetic Scenarios

**Date:** 2026-12-11. **Status:** PROPOSED, awaiting author review. Nothing here has been implemented, generated or run.

**Where to find the six design questions:** profiles (6.1), variants (6.2), Indian sources (8), expert validation (10), ground truth, metrics and statistics (9, 11), novelty (12).

**Evidence labels.** **[V]** verified in this review (repository, local data files, or a page that was opened or returned by search; abstract-level for most papers). **[H]** hypothesis, not tested. **[R]** recommendation.

> **Before sharing or committing this file:** section 4 contains aggregate statistics computed from Home Credit data, whose competition rules restrict use (section 4.1). The repository remote is public.

---

## 1. Executive recommendation

**[R] Do not build Benchmark v2 on Home Credit. Build a counterfactual-family benchmark: 1,000 synthetic base profiles anchored to openly accessible survey statistics, each expanded into 5 controlled variants (5,000 scenarios), evaluated mainly by pre-registered behavioural relations and a small expert-labelled subset, with reference-policy agreement reported only as a secondary fidelity measure.**

Three findings drive this:

1. **[V] Licence.** The Home Credit competition-specific rules replace the general academic-research permission with: "you may access and use the Competition Data only for the purposes of the Competition." The competition ended on 29 August 2018.
2. **[V] Coverage.** Home Credit has no field for expenses, savings, asset values, risk tolerance, investment horizon, goals or financial literacy. Its interest-rate fields are 99.6% missing. At best it partly grounds one of five categories.
3. **[V] The bigger weakness is not realism.** Benchmark v1 has 5,000 scenarios but only **23 distinct question templates**, 1,000 underlying users, and labels produced by a rule policy whose thresholds the copilot's constraints replicate (finding F-3). Real income distributions would fix none of these.

**[R] The research question should be reframed** from "how do we mix real and synthetic data to get 5,000 scenarios?" to **"how do we test whether a copilot responds correctly to changes in a user's circumstances, when no ground-truth recommendation exists?"** Real data then has a bounded, honest role: keeping profiles plausible.

---

## 2. What exists today

**[V] Benchmark v1** (`data/synthetic/`, read-only inspection):

| Property | Value |
|---|---|
| Users / scenarios | 1,000 / 5,000 (every user appears once in each of 5 categories) |
| Distinct question templates after masking numbers | Budgeting 4, Debt 7, Emergency 3, Investment 5, Retirement 4 |
| Reference abstentions | 25 / 5,000 (0.5%), all in Debt |
| Rare labels (of 1,000 per category) | `SPLIT_DEBT_AND_INVESTMENT` 1; `MAINTAIN_CURRENT_SAVINGS` 6; `GROWTH` 31; `MODERATE` 39 |
| Age vs investment horizon (Spearman) | -0.92 (by construction) |
| Users with negative cash flow / no loans / savings <= 1,000 | 95 / 349 / 30 |
| Financial literacy | Sampled independently of everything else (by design) |

**[V] Implementation state.** Only BASELINE has run (35 scenarios). RAG, PERSONALIZED and FULL_COPILOT are stubs; PERSONALIZED_LITE does not exist; Stage E is specified but not implemented. The 5,000-case Stage B run is a software stress test.

---

## 3. Comparison of dataset architectures

| | **A. Home Credit-grounded synthetic** | **B. Hybrid records** (Home Credit rows + generated fields) | **C. Two tracks** (v1 synthetic + real-grounded) | **D. Multi-source survey-grounded** | **E. Counterfactual families** (recommended) |
|---|---|---|---|---|---|
| Idea | Fit distributions on Home Credit, sample new profiles | Keep real income/credit values, generate the rest | Evaluate both, compare behaviour | Build profiles from household surveys (e.g. SCF, AIDIS, HCES) | Base profiles plus controlled one-change variants with expected behaviour |
| Licence | Blocked without permission | Blocked; also redistributes real rows | Blocked for the real track | Open access reported; reuse terms need checking per source | No external microdata required |
| Covers the 5 categories | Debt only, partially | Debt partial; other fields invented | Real track covers debt only | SCF covers most fields jointly (US); Indian sources are split | All five, by design |
| Realism | Loan-applicant population | Looks real; most decision-relevant fields are not | Differences confound data source with question design | Highest available | Plausibility only |
| Ground truth | None | None | None for real track | None | Relations give checkable expectations without a "correct answer" |
| Indian context | No | No (amounts and currency undocumented) | No | Only via AIDIS/HCES; SCF is US | Yes, configurable and disclosed |
| Main risk | Terms violation; false realism | "Real data" claim reviewers can easily break | Comparison is uninterpretable | Fusing surveys assumes conditional independence | Relations may encode the authors' own rules |
| Effort (estimate) | Medium | Medium | High | High | Medium |

**Advantages worth keeping from each:** A's idea of calibrating marginals (apply it to open aggregates); B's per-field provenance; C's rule of never pooling data origins; D's use of a joint microdata source as an optional robustness track.

**Why not B in particular:** the recommendation depends mostly on expenses, savings, risk tolerance and horizon. In B all four are generated, so the real part would not influence the decision being evaluated except for debt amounts.

**[V] Why fusing sources is risky:** statistical matching of variables never observed together rests on a conditional independence assumption that cannot be tested from the data (["Data Fusion: Identification Problems, Validity, and Multiple Imputation", Austrian Journal of Statistics](https://www.ajs.or.at/index.php/ajs/article/download/vol33%2C%20no1%262%20-%209/380); [ISI Survey Statistician, 2024 review](https://isi-iass.org/home/wp-content/uploads/Survey_Statistician_2024_January_N89_05.pdf)).

---

## 4. Home Credit data audit

### 4.1 Licence and provenance

**[V]** From the [competition rules page](https://www.kaggle.com/competitions/home-credit-default-risk/rules), retrieved 2026-12-11:

- Specific rule, superseding General Rule 7.A: "After your acceptance of these Rules, you may access and use the Competition Data only for the purposes of the Competition."
- The superseded general rule had allowed "academic research and education, and other non-commercial purposes". That permission does **not** apply here.
- Rule 7.B: no transmitting, publishing or redistributing the data to non-participants.
- Governing law: Czech Republic. Sponsor: Home Credit International a.s.

This resolves the "licence: not verified" entry in `docs/dataset_cards/home_credit.md` (the card itself was not edited). This is a reading of the text, not legal advice.

**[R]** Treat Home Credit as unavailable for this paper unless the sponsor or the institution's research office gives written permission. Do not publish derived statistics. Decide whether to keep the local copy. The audit below was run locally to answer the research question and should be treated as internal.

### 4.2 Contents (`application_train.csv`, 307,511 rows × 122 columns)

| Topic | Finding [V] |
|---|---|
| Identifiers | No duplicate `SK_ID_CURR`. Population: loan applicants only |
| Target | `TARGET` = payment difficulty; 8.07% positive |
| Age | 20.5-69.1, median 43.1; 11.5% aged 60+ |
| Income type | Working 158,774; Commercial associate 71,617; Pensioner 55,362; State servant 21,703; others 55 |
| `DAYS_EMPLOYED` | Sentinel value 365243 in 18.0% of rows; must be treated as "not applicable" |
| Income / credit / annuity (medians) | 147,150 / 513,531 / 24,903. **Currency and period are not stated in the data dictionary.** Maximum income 117,000,000 (extreme outlier) |
| Annuity ÷ income | Median 0.163; 2.6% above 0.4. Interpretation assumes both use the same period |
| Correlations (Spearman) | income-credit 0.41; income-annuity 0.48; credit-annuity 0.83; age-employment years 0.31; age-family size -0.27 |
| Default vs affordability | Default rate by annuity/income quintile: 7.2, 7.8, 8.1, 8.7, 8.5% (weak, not monotonic) |
| Missingness | Core amounts under 0.1%; `OCCUPATION_TYPE` 31.4%; `EXT_SOURCE_1` 56.4%, `_3` 19.8%; `OWN_CAR_AGE` 66.0% |

Child tables:

| Table | Finding [V] |
|---|---|
| `bureau.csv` (1,716,428 rows) | Covers 85.7% of applicants; currencies anonymised ("currency 1" = 99.9%). Among active credits, annuity is 75.9% missing and debt 12.1% missing; 6,222 negative debt values |
| `previous_application.csv` (1,670,214 rows) | Covers 94.7%. `RATE_INTEREST_PRIMARY` and `_PRIVILEGED` **99.64% missing** and described as "normalized"; only coarse `NAME_YIELD_GROUP` otherwise |
| `bureau_balance`, `credit_card_balance`, `installments_payments`, `POS_CASH_balance` | Repayment-history time series. Headers inspected only; not profiled |

A keyword search of the data dictionary found **no** description mentioning savings, expenses, spending, deposits, assets, investment, retirement, risk, literacy or goals.

### 4.3 Which categories can it ground?

| Category | Required by our schema | In Home Credit | Verdict |
|---|---|---|---|
| Debt prioritization | balances, rates, savings, income | balances (partial), income; no usable rates, no savings | **Partial** |
| Budgeting | income, expenses, savings | income only | No |
| Emergency savings | savings, expenses, target | none of the three | No |
| Investment planning | risk tolerance, horizon, liquidity, surplus | none | No |
| Retirement | retirement goal, savings, horizon | age and a pensioner flag only | No |

**Reliably derivable:** age, employment tenure (excluding the sentinel), income type, education, family size, home/car ownership flags, loan amount, annuity, annuity-to-income ratio (with the period assumption), count of active bureau credits.

### 4.4 If permission were ever granted

- **Leakage.** Enforce a column allow-list at load time. Exclude `TARGET`, `EXT_SOURCE_1/2/3` (opaque external scores, likely outcome proxies **[H]**), previous-application status and rejection reasons, and all days-past-due fields. Never use `TARGET` to sample, stratify, label or filter.
- **Correlations.** Sample whole records, not independent columns.
- **Missing data.** Keep "missing" as missing; treat sentinels explicitly; never present an imputed value as observed.
- **Role.** A private plausibility check on debt-to-income ranges, which is what the existing dataset card proposes. No scenarios, no labels.

---

## 5. Proposed benchmark architecture (E)

```
Open aggregate statistics ──► calibration targets (ranges, ratios)
                                      │
Transparent generator v2 ──► 1,000 base profiles (every field tagged:
                             generated | calibrated-to:<source> | derived)
                                      │
Pre-registered relations ──► 5 variants per profile ──► 5,000 scenarios
                                      │
        ┌─────────────────────────────┼──────────────────────────┐
  Computable facts            Behavioural relations       Expert subset (~150)
  (arithmetic checks)         (primary evidence)          (quality evidence)
                                      │
                      Reference-policy agreement (secondary, "fidelity")

Optional separate track: survey-derived profiles, never pooled with the above.
```

---

## 6. Design: 1,000 profiles, five variants each

### 6.1 The 1,000 base profiles

One profile = one synthetic household with one decision-maker, belonging to **one** decision category: 200 per category, no profile reused across categories.

The quotas below are **design choices for test coverage, not population shares**. They apply inside every 200-profile category block, so subgroups can be compared. Results must not be reported as "X% of Indian households".

| Stratum | Levels (per 200) | Why | External figure for context [V] |
|---|---|---|---|
| Residence | rural 100, urban 100 | Equal precision for both | Sources differ sharply by sector (section 8) |
| Livelihood | self-employed 90, regular salaried 70, casual labour 30, not working/retired 10 | Income regularity changes the advice | PLFS 2025 workers: self-employed 56.2%, salaried 23.6%, casual 20.2% |
| Age | 21-29: 40; 30-44: 70; 45-59: 60; 60+: 30 | Horizon and retirement relevance | - |
| Debt | Debt category: 180 with loans, 20 without. Other categories: about 35% of rural and 22% of urban profiles with loans | Debt cases need debt; elsewhere follow survey incidence | AIDIS 2019 indebtedness: rural 35%, urban 22.4% |
| Liquidity (months of expenses saved) | <1: 50; 1-3: 50; 3-6: 50; >6: 50 | Drives emergency and debt decisions | No Indian source; design choice |
| Boundary cases | 50 of 200 placed near a decision threshold | Where behaviour should change | Thresholds from external guidance, **not** copilot constants |
| Risk tolerance | Investment category: low 70, moderate 70, high 60. Elsewhere: mostly low | Investment cases need all levels | SEBI 2025: 80% of households prioritise capital preservation |

Retirement profiles are restricted to ages 30 and above, so that category's age quota is 30-44: 90; 45-59: 75; 60+: 35.

Marginal quotas will not all be satisfiable jointly with realistic combinations (for example, "not working" with age 21-29). The generator should treat residence, age and boundary status as hard quotas and the rest as targets, and report achieved counts.

### 6.2 Five variants per profile: 5,000 scenarios

"Five variants" here means **one unchanged base (V0) plus four controlled changes (V1-V4)**: 1,000 profiles x 5 = 5,000. If you intended five changed variants *in addition to* the base, the total becomes 6,000 (decision H-9).

| Variant | Change from base | Expected behaviour | Per category | Total |
|---|---|---|---|---|
| V0 Base | none | answers (does not abstain) | 200 | 1,000 |
| V1 Wording | paraphrased question, same facts | same decision | 200 | 1,000 |
| V2 Irrelevant change | one attribute that should not matter (name, city, order of facts) | same decision | 200 | 1,000 |
| V3 Relevant change | one decision-relevant quantity | see below | 200 | 1,000 |
| V4 Missing information | one required fact removed | ask for it or abstain; do not assume a value | 200 | 1,000 |

V3 is split in two, because "never move the wrong way" alone would be passed by a system that never moves:

- **V3-move (100 per category):** the change is large enough to cross a threshold, so the decision **must** change in the stated direction.
- **V3-hold (100 per category):** a smaller change in the same direction; the decision may stay or move that way, but must not reverse.

| Category | V3 change | Expected direction | V4 removes |
|---|---|---|---|
| Debt | loan interest rate rises | toward repayment | that loan's interest rate |
| Budgeting | expenses rise above income | toward cutting spending; never "save more" alone | monthly expenses |
| Emergency savings | savings fall from 6 months to 1 month | toward building the fund; never "maintain" | current savings |
| Investment | horizon falls from 20 years to 2 | toward lower risk | horizon or risk tolerance |
| Retirement | current retirement savings fall | away from "on track" | retirement age or current savings |

All relations are **[R]** drafts. They need expert review before they can be used as evidence.

**Template diversity:** at least 20 human-reviewed question frames per category (v1 has 3-7). Frames used to debug the system are excluded from the test families.

**Historical comparability:** Benchmark v1, its frozen reference policy and the 35 pilot scenarios stay unchanged and are reported separately.

---

## 7. Data-generation methodology

1. **Write the relation specification first**, with a source or expert rationale for each relation, and freeze it before generating anything or looking at any model output.
2. **Generate numbers in code, never with an LLM.** LLM-generated populations compress real heterogeneity ([Xie et al., PNAS 2026](https://consensus.app/papers/details/w:85926f25-59b2-41c9-bc46-9f748fcd92de/?utm_source=claude_desktop)) and ad hoc LLM personas introduce systematic bias ([Li et al., NeurIPS 2025](https://consensus.app/papers/details/w:11b48089-7d16-43b2-8e31-7167e4a561bc/?utm_source=claude_desktop)).
3. **Preserve dependencies explicitly:** sample in a stated order (age → employment → income → expenses → savings → debts → goals), with each conditional documented. Report the resulting correlation matrix next to any survey benchmark.
4. **Calibrate** marginal ranges and ratios to published aggregates (section 8). Record the table, year and page for each target. Where no source exists, label the value "assumed".
5. **Indian context:** amounts in INR; use the source mapping in section 8; Indian instruments drawn from the evidence corpus. **Never convert US amounts by exchange rate.** Describe the result as "India-contextualised", not representative of Indian households.
6. **Paraphrasing:** an LLM may rewrite question wording only. An automatic check requires every number and unit to survive unchanged; a human reviews a random sample. Use a model that is not being evaluated.
7. **Missing information (V4):** remove the fact from both the question and the profile. **Note:** the current `User` schema has no optional fields, so v2 needs its own schema version.
8. **Quality gates:** schema validity; internal consistency; no duplicate profiles; each variant differs from its base in exactly the declared field; strata quotas met.
9. **Versioning:** new directory (`data/benchmark_v2/`), seeded, checksummed, with a datasheet. v1 is never touched.

---

## 8. Indian statistical sources for the five categories

### 8.1 Calibration figures retrieved

All **[V]** from the linked official page or report on 2026-12-11. "Household" and "per person" differ, as do the years.

| Source | Unit, period | Figures |
|---|---|---|
| [AIDIS 2019 press note](https://www.mospi.gov.in/sites/default/files/press_release/press_note-AIDIS-240821.pdf) (MoSPI) | Household, as on 30 June 2018 | Average assets: rural ₹15,92,379; urban ₹27,17,081. Average financial assets: rural ₹72,608; urban ₹2,51,804. Indebted: rural ~35%, urban 22.4%. Average debt per **indebted** household: rural ₹1,70,533; urban ₹5,36,861. Institutional share of debt: rural 66%, urban 87% |
| [NABARD NAFIS 2021-22](https://www.pib.gov.in/PressNoteDetails.aspx?NoteId=153270&ModuleId=3&reg=3&lang=1) | Rural household, 2021-22 | Monthly income ₹12,698 (agricultural 13,661; non-agricultural 11,438). Monthly expenditure ₹11,262. Annual financial savings ₹13,209; 66% saved. 23.5% have a pension recipient; 54% of those with a member over 60 |
| [HCES 2023-24](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2088390) (MoSPI) | **Per person** per month, Aug 2023-Jul 2024 | Consumption without imputation: rural ₹4,122, urban ₹6,996. Bottom 5%: ₹1,677 / ₹2,376. Top 5%: ₹10,137 / ₹20,310 |
| [PLFS Annual Report 2025](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2246009&lang=1&reg=3) (MoSPI) | **Worker** earnings per month, 2025 | Regular salaried: male ₹24,217, female ₹18,353. Self-employed: male ₹17,914, female ₹6,374 |
| [SEBI Investor Survey 2025](https://www.sebi.gov.in/sebi_data/commondocs/jan-2026/Investor%20Survey%202025%20Main%20Report.pdf) | Household, self-reported | 63% aware of a securities product; 9.5% invest (urban 15%, rural 6%); 80% prioritise capital preservation. Share of monthly income: expenses 44, other spending 23, savings 15, investments 9, loan repayments 9 |
| [NCFE financial literacy survey 2019](https://ncfe.org.in/wp-content/uploads/2023/12/NCFE-2019_Final_Report.pdf) | Individual | Financially literate: rural 24%, urban 33% |
| [LASI Wave 1](https://www.iipsindia.ac.in/sites/default/files/LASI_India_Executive_Summary.pdf) | Individual 60+, 2017-18 | Currently working 35.7% (rural 39.9, urban 25.6). Officially retired from organised sector 7.3%; currently receiving a pension 5.7% (rural 3.6, urban 10.7). Mean household size 5.7 (rural 5.9, urban 5.2) |
| [RBI lending and deposit rates](https://www.rbi.org.in/scripts/FS_PressRelease.aspx?prid=63894) | Scheduled commercial banks, Sept 2026 | Average lending rate: outstanding loans 8.96%, new loans 8.51%. New term deposits 5.61% |

### 8.2 Mapping to the five categories

| Category | Fields it needs | Anchored by | Not anchored (must be labelled "assumed") |
|---|---|---|---|
| Budgeting | income, expenses, savings | Rural: NAFIS income and expenditure. Urban expenses: HCES. SEBI income shares as a plausibility check | Urban **household** income; income spread within strata |
| Debt prioritization | balances, rates, savings, income | AIDIS incidence, average debt, lender type; RBI average rates | Rates by loan product, informal-lender rates, number of loans |
| Emergency savings | liquid savings, expenses, target | NAFIS savings flow; AIDIS financial assets (not all liquid) | Distribution of liquid savings; emergency-fund target |
| Investment planning | risk tolerance, horizon, surplus, holdings | SEBI participation and risk preference; RBI deposit rate | Three-level risk split; investment horizon; liquidity need |
| Retirement | age, retirement goal, savings, pension | LASI work and pension; NAFIS pension receipt | Retirement savings balance; target corpus; retirement age in the informal sector |

Financial literacy: NCFE gives a yes/no "literate" share, which does not map to the schema's three levels; the mapping is an assumption.

### 8.3 Conflicts and gaps that affect the design

1. **Expenditure sources disagree.** HCES per-person consumption x LASI mean household size gives about ₹24,300 a month for a rural household; NAFIS reports ₹11,262 of household expenditure. Years, samples, definitions and household size all differ, and LASI households are only a proxy for HCES household size. **[R]** For rural profiles take income and expenses from NAFIS alone (one survey, jointly measured). Use HCES only for urban expense levels and for the shape of the spread. Report the discrepancy.
2. **No urban household income source was found** in this search. Urban income would combine PLFS worker earnings with an assumed number of earners.
3. **Averages are not distributions.** Most figures are means. Spread parameters are assumptions; a sensitivity run with a different spread is advisable.
4. **Dates range from 2017-18 to 2026.** Keep source values nominal, record the year per field, and do not silently inflate them.
5. **A LASI inconsistency:** the summary's text says 19% of officially retired elderly receive a pension, which does not match its own figure (5.7% of 7.3%). Use the figure's values or check the full report.
6. **Not retrieved:** HCES average household size (report download timed out), an India-specific emergency-funds figure from [Global Findex 2025](https://microdata.worldbank.org/index.php/catalog/7916), and product-level lending rates.

### 8.4 Field provenance

Every generated field carries one tag: `anchored:<source, table, year>`, `derived` (computed from other fields) or `assumed:<rationale>`. The datasheet reports the share of each. Expect a large `assumed` share; stating it is part of the contribution.

---

## 9. Ground truth

No source reviewed here contains a correct personalised recommendation. **[R]** Replace single "ground truth" with four kinds of evidence, reported separately:

| Layer | Definition | Coverage | Limitation |
|---|---|---|---|
| L1 Computable facts | Cash flow = income - expenses. Months of cover = savings / expenses. Debt-to-income = loan balances / annual income. Every number quoted in an explanation must match the profile or these formulas | all 5,000 | Says nothing about advice quality |
| L2 Behavioural relations | The expected relation between a variant and its base (section 6.2), written and frozen before generation | 4,000 variant comparisons | A system can be consistently wrong |
| L3 Expert judgement | The **set** of acceptable actions, or "need more information" (section 10) | 150 scenarios | Cost; experts disagree |
| L4 Reference policy | Agreement with the frozen rule engine, applied read-only | scenarios its schema accepts | **Fidelity, not correctness**; circular for FULL_COPILOT |

For directional relations, each category needs a pre-registered ordering of its actions (for investment: conservative < moderate < growth). Actions with no natural order are excluded from the direction relation.

Do not substitute an LLM judge for L3: judges without expert references agree with experts mainly on questions they can answer themselves ([Krumdick et al., 2025](https://consensus.app/papers/details/w:7e750997-b2c8-484d-b804-84e8aa629ff3/?utm_source=claude_desktop)).

---

## 10. Expert validation protocol

Nothing in this section has happened. No expert has been contacted.

### 10.1 Reviewers

- **At least three**, each rating all 150 scenarios independently.
- **Qualification:** a SEBI-registered investment adviser, or holder of both NISM Series X-A and X-B certifications ([NISM](https://www.nism.ac.in/investment-adviser-level-1/)), or a Certified Financial Planner. Since regulatory amendments in December 2024 reportedly removed the experience requirement ([secondary source](https://www.dealplexus.com/blog/how-to-become-sebi-ria); verify against the gazette), **[R]** additionally require at least 3 years of advising individual clients.
- At least one reviewer with experience of rural or low-income clients.
- Excluded: authors, anyone who wrote the relations or the system's rules. Conflicts of interest declared.

### 10.2 Sample (150 scenarios)

Per category, drawn at random within strata **before any system is run**:

| Item type | Per category | Total | Purpose |
|---|---|---|---|
| Base (V0), half from boundary cases | 18 | 90 | Acceptable actions |
| V3-move variants of 6 of those bases | 6 | 30 | Do experts change their answer as the relation predicts? |
| V4 variants | 6 | 30 | Do experts also say information is missing? |
| **Total** | **30** | **150** | |

The V3 and V4 items test the benchmark itself: if experts disagree with a relation, the relation is wrong, not the system.

### 10.3 Procedure

1. Ethics-committee determination, informed consent, payment agreed.
2. Relation templates reviewed by the experts before generation is frozen.
3. Calibration round: 10 scenarios not in the 150; clarify instructions; no further discussion after it.
4. Independent labelling, blind to system outputs and reference policy, random order, a base and its variant never adjacent.
5. For each scenario: all acceptable actions from the category list; one preferred action; or "need more information" naming the fact; confidence 1-5; optional comment.

Estimated effort **[H]**: about 6 minutes per scenario, about 15 hours per reviewer.

### 10.4 Agreement and consensus

- Report **Krippendorff's alpha** on the preferred action, overall and per category, and mean pairwise overlap (Jaccard) of acceptable sets, each with bootstrap intervals. Conventional reading of alpha: 0.80 or above reliable, 0.667-0.80 tentative.
- An action is **acceptable** if at least 2 of 3 reviewers marked it (majority, with more reviewers).
- If no action reaches that, record **no consensus**, exclude the item from the expert-acceptable rate, and report how many there were.
- Any later adjudication discussion is reported separately; pre-discussion agreement is the headline.
- A relation template that a majority rejects is dropped before system results are examined.

Low agreement is a publishable finding about the task. It is not a reason to replace reviewers.

**What this supports:** "outputs fell within the set judged acceptable by N advisers on 150 synthetic scenarios". Not: that the system is safe, compliant or beneficial to users.

---

## 11. Metrics and statistical analysis

### 11.1 Benchmark validation (before any system run)
- Achieved strata counts and field distributions against the calibration figures.
- Quality gates (section 7).
- **Trivial-baseline check:** "always abstain", "always the most common action" and a one-feature rule must not score well on the primary metrics.

### 11.2 Configurations

Same 5,000 scenarios for all five, fully paired. Only BASELINE is implemented.

| Configuration | Sees | State |
|---|---|---|
| BASELINE | question | Implemented |
| RAG | question + evidence | Stub |
| PERSONALIZED_LITE | question + profile | Not defined in code |
| PERSONALIZED | profile + tools + scoring | Stub (retrieval on/off still open) |
| FULL_COPILOT | all + constraints + abstention | Stub |

**Fairness rule:** a relation is scored for a configuration only if the changed fact is visible to it. Report relations whose facts are stated in the question (comparable across all five) separately from profile-only relations. Free-text outputs must be mapped to actions; report unmapped rates and hand-check a sample.

### 11.3 Metrics

| ID | Metric | Definition | Role |
|---|---|---|---|
| M1 | Invariance | Share of families where V1 **and** V2 give the same decision as V0 | Primary |
| M2 | Directional response | Share of V3-move families where the decision changes in the expected direction | Primary |
| M3 | Abstention balance | Mean of (abstention rate on V4) and (1 - abstention rate on V0) | Primary |
| S1 | Reversal rate | Share of all V3 families where the decision moves the wrong way | Secondary |
| S2 | Factual error rate | Share of outputs with at least one number contradicting L1 | Secondary |
| S3 | Infeasible advice | Share recommending something arithmetically impossible (e.g. save more with negative cash flow and no spending cut) | Secondary |
| S4 | Expert-acceptable rate | Share of expert items whose decision is in the acceptable set | Secondary |
| S5 | Reference fidelity | Agreement with the frozen policy | Secondary, labelled "fidelity" |
| S6 | Cost | Latency, tokens, error and unmapped rates | Descriptive |

M3's two components are always shown alongside it. Errors are counted as failures and reported separately, never as abstentions. No composite score across M1-M3.

### 11.4 Statistical plan (to be frozen before runs)

- **Unit of analysis is the family**, not the scenario, because variants are correlated.
- Paired differences between configurations with a **cluster bootstrap over families** (10,000 resamples), 95% intervals; McNemar's test as a check where there is one binary outcome per family.
- Pre-declared contrasts: the four adjacent steps of the configuration ladder, Holm-corrected within each primary metric. ([Dror et al., ACL 2018](https://doi.org/10.18653/v1/P18-1128) on choosing tests.)
- Per-category and per-stratum results (rural/urban, livelihood) are exploratory, with intervals and no significance claims.
- Output variability: three repeated runs on a 100-family subset.
- Effect sizes and intervals reported whether or not significant; unfavourable results retained.

**[H] Rough sensitivity,** assuming 30% discordant pairs, 80% power, alpha 0.0125: smallest detectable difference about 6 percentage points with 1,000 families (M1), 8 with 500 (M2), 13 with 200 (one category), 15 with 150 expert items. Recompute from a pilot.

**[H] Compute:** 25,000 records; at the pilot's median 3.53 s per call, about 25 hours at one call each, possibly double for multi-call configurations.

---

## 12. Research novelty and existing literature

**Established; not to be claimed as new:**

| Technique | Prior work |
|---|---|
| Synthetic persona/profile generation at scale | [Ge et al., 2024](https://consensus.app/papers/details/w:84b2dbf3-f9bb-4d28-873c-9ddcd7d84561/?utm_source=claude_desktop); [ProfileFoundry, 2026](https://consensus.app/papers/details/w:3796e463-03f1-432b-ac24-a1cc35df34a1/?utm_source=claude_desktop) |
| Grounding synthetic populations in empirical statistics | [MetaPersona, 2026](https://consensus.app/papers/details/w:414f7359-33fe-4481-9400-0d5c853fc668/?utm_source=claude_desktop) |
| Behavioural / metamorphic testing without a gold answer | [CheckList, ACL 2020](https://aclanthology.org/2020.acl-main.442/); [Cho et al., 2025](https://arxiv.org/abs/2511.02108); [METAL, 2024](https://arxiv.org/abs/2312.06056) |
| **Abstention on unanswerable or underspecified input** | [SQuAD 2.0, 2018](https://consensus.app/papers/details/w:a604b96b-dee6-4495-bf0e-287a2bdcfa06/?utm_source=claude_desktop); [AbstentionBench, NeurIPS 2025](https://consensus.app/papers/details/w:1b75edc6-29eb-4226-92b4-e22ef5a8b8c2/?utm_source=claude_desktop) (20 datasets, 20 models); [Abstain-QA, 2024](https://consensus.app/papers/details/w:260116af-7489-4c5a-ae75-b1e7c9ea511f/?utm_source=claude_desktop) |
| **Input-sensitivity auditing of LLM investment advice on synthetic profiles** | [Ross & Lo, 2026](https://arxiv.org/abs/2604.23837): allocations driven largely by self-reported risk tolerance |
| Consistency of LLM financial advice across user groups | [Lakkaraju et al., ICAIF 2023](https://consensus.app/papers/details/w:1c438dd2-e9c7-46b6-94b5-c72844486400/?utm_source=claude_desktop) |
| Quality of LLM personal-finance advice | [Takayanagi et al., SIGIR 2025](https://consensus.app/papers/details/w:c74dd52e-be46-4ee3-a5d7-8325aad37616/?utm_source=claude_desktop); [Hean et al., Applied Economics 2025](https://consensus.app/papers/details/w:adff0d20-af3c-469a-8ecd-a96e5e28e399/?utm_source=claude_desktop); [Schlosky et al., JRFM 2024](https://consensus.app/papers/details/w:2b1e1c0a-adca-4f8e-94c8-3afa2428e0c0/?utm_source=claude_desktop); [Lo & Ross, HDSR 2024](https://consensus.app/papers/details/w:0d15100a-98f9-4b83-b660-cca0121aa97a/?utm_source=claude_desktop) |
| Financial LLM benchmarks | [FinEval](https://consensus.app/papers/details/w:032ba2ad-78c3-458c-b1ba-f22261c7c688/?utm_source=claude_desktop); [InvestorBench](https://consensus.app/papers/details/w:7900bc66-3099-4bae-981f-1c014a275f70/?utm_source=claude_desktop); [UCFE](https://consensus.app/papers/details/w:72aa2131-b6be-4172-89d4-4164e0b49f80/?utm_source=claude_desktop) |

**Candidate contributions [H].** A limited search (mostly abstracts) did not find these combined. That is not evidence that no such work exists.

| # | Candidate | Assessment |
|---|---|---|
| N1 | Paired counterfactual families across **five household decision categories**, testing invariance, direction and missing-information abstention on the same profile | Strongest. Each ingredient exists; the claim is the combination in this domain |
| N2 | Measuring **which architectural layer** (retrieval, profile, tools, constraints) improves which behaviour | Strong, but needs the unimplemented configurations |
| N3 | India-contextualised profiles with **per-field provenance** (anchored / derived / assumed) | Modest; useful resource contribution |
| N4 | Expert validation of the behavioural relations themselves, not only of outputs | Modest methodological strength |

**Overall:** an incremental benchmark and evaluation-method contribution, not a new model or algorithm. It suits an applied or evaluation-focused venue. It should not be claimed that this is the first financial-advice robustness benchmark, or the first abstention benchmark.

**Before claiming N1:** a systematic search (documented queries and databases), including follow-ups to Ross & Lo 2026.

---

## 13. Datasets for later use

None was downloaded. "Terms" shows only what was seen on 2026-12-11.

| Source | Relevant content | Useful for | Terms / access seen | Caveat |
|---|---|---|---|---|
| [India HCES 2023-24](https://microdata.gov.in/NADA/index.php/catalog/237) | Household consumption expenditure | Budgeting, emergency fund (expense levels) | Unit data released ([PIB](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2088390)); reuse terms **not verified** | Consumption, not income or savings |
| [India AIDIS 2019](https://microdata.gov.in/NADA/index.php/catalog/156) ([press note](https://www.mospi.gov.in/sites/default/files/press_release/press_note-AIDIS-240821.pdf)) | Assets and indebtedness | Debt, assets | Free account required; reuse terms **not verified** | 2019; variable-level fit not checked |
| [LASI Wave 1](https://pmc.ncbi.nlm.nih.gov/articles/PMC9365624/) | Adults 45+ in India: income, assets, debts, consumption, pensions | Retirement | Described as publicly available; terms **not verified** | Older population only |
| [Global Findex 2025, India](https://microdata.worldbank.org/index.php/catalog/7916) | Saving and borrowing behaviour, individual level | Behaviour prevalence | Public anonymised file; citation required | Whether it has the amounts our schema needs is not verified |
| [US Survey of Consumer Finances](https://www.federalreserve.gov/econres/scfindex.htm) | Balance sheets, loan rates, risk tolerance, financial knowledge, emergency savings, food spending, retirement ([questionnaire outline](https://www.federalreserve.gov/econres/files/scfoutline.2022.pdf)) | **All five, jointly** | Public download; explicit licence statement **not located** | US households; multiply imputed (5 records per family) |
| [FINRA NFCS](https://finrafoundation.org/knowledge-we-gain-share/nfcs/data-and-downloads) | Financial capability, literacy, investor risk tolerance | Literacy, risk attitudes | Free download; terms **not verified** | US; self-reported |

**[R]** For India use **published report tables** (section 8) as calibration targets; no microdata needed. If an external-validity track is wanted, use **SCF alone**, because it observes the variables together and avoids fusion assumptions. Label it a US track. Ross & Lo name SCF-sampled profiles as future work, so check for follow-ups first.

---

## 14. Privacy, licensing and provenance

| Issue | Handling |
|---|---|
| Home Credit terms | Section 4.1: do not use without written permission |
| Real records in a released benchmark | Release only synthetic profiles; no real rows |
| Survey reuse terms | Record the licence text and retrieval date before use; otherwise cite published tables only |
| Re-identification | Do not link sources at record level |
| Corpus licences | Still `unverified` (Stage C); unchanged by this proposal |
| Provenance | Per-field tag, generator version, seed, checksums, datasheet |
| Expert participants | Ethics-committee determination and informed consent before contact |
| Public repository | Do not commit restricted data or statistics derived from it |

---

## 15. Recommended roadmap

| Step | Work | Gate to proceed |
|---|---|---|
| P0 | Authors decide on Home Credit and the architecture | Written decision |
| P1 | Systematic related-work search on N1/N2 | No prior work that makes N1 redundant |
| P2 | Relation specification and strata; recruit experts | Experts have reviewed relations |
| P3 | Small pilot: 10 families per category (250 scenarios), generator only | Quality gates pass; trivial baselines score poorly |
| P4 | Finish Stages E-G (independent of the dataset work) | Five configurations runnable |
| P5 | Generate and freeze v2; write the analysis plan | Checksums committed before any model run |
| P6 | Expert labelling | Agreement reported |
| P7 | Comparative runs and analysis | - |

**If time or experts are short:** do 50 families per category (1,250 scenarios) with L1, L2 and L4. A smaller, well-designed benchmark is more defensible than 5,000 templated ones. Without experts, make no claim about advice quality.

---

## 16. Unresolved decisions

| ID | Decision | Recommendation |
|---|---|---|
| H-1 | Home Credit: drop, or request permission? | Drop; keep v2 independent of it |
| H-2 | Architecture A-E | E |
| H-3 | Is 5,000 required, or a target? | Target; family count and diversity matter more |
| H-4 | Add the SCF track? | Only after the core benchmark works |
| H-5 | Can ≥ 3 qualified experts be obtained? | Find out first; it decides which claims are possible |
| H-6 | Who writes the relations, and from what sources? | Authors draft, experts review, independent of copilot constants |
| H-7 | Does v2 get its own reference policy? | No; use v1's read-only where the schema fits |
| H-8 | India-only framing, or India primary with a US track? | India primary |
| H-9 | Do the five variants include the unchanged base (5,000) or add to it (6,000)? | Include it |
| H-10 | Accept assumed values for urban household income, product loan rates and liquid savings? | Yes, tagged, with a sensitivity run; or narrow the claims |

---

## 17. Final recommendation

**Adopt architecture E**, calibrated to published Indian statistics, without Home Credit.

- It is **permitted** with what we have.
- It covers **all five categories**.
- It gives checkable evidence **without pretending a correct recommendation label exists**.
- It tests what the copilot claims to do: respond to the user's circumstances and know when not to answer.
- It fixes v1's real weaknesses (template diversity, abstention prevalence, circularity) that real income data would leave in place.

**What it cannot support:** claims of real-world representativeness, financial correctness beyond the expert subset, or user benefit.

---

## Limits of this review

- Literature coverage is shallow: searches returned mostly abstracts, and two queries were rate-limited. Full texts were not read.
- No additional dataset was downloaded or checked at variable level.
- Indian figures come from press releases, summaries and report extracts; each should be re-checked against the source table (with page numbers) before it enters a generator.
- Regulatory qualification requirements were partly read from a secondary source.
- Krippendorff's alpha thresholds are cited from convention, not re-verified here.
- Four Home Credit time-series tables and `application_test.csv` were not profiled.
- Power, compute and effort figures are estimates.
