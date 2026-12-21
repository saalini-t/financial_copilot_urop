# Stage I, Task 5 — Benchmark Validity Report

Audit of `simulations/generate_users.py`, `simulations/generate_scenarios.py`,
and the frozen `data/synthetic/{users,scenarios}.json` (1,000 users, 5,000
scenarios, seed 42). **Read-only**: the frozen files were loaded and
analyzed, never modified or regenerated. All statistics below were computed
directly against the actual frozen files, not estimated.

Companion documents: `source_and_assumption_register.md`,
`scenario_coverage_matrix.md`, `sensitivity_analysis_design.md`.

## 1. Profile validation (Step 1)

Computed from the real 1,000-user frozen population:

| Field | Mean | Median | p10 | p90 | Notes |
|---|---|---|---|---|---|
| Age | 41.9 | 41.5 | 25 | 59 | `Normal(42, 13)` clipped [18, 80] |
| Monthly income (INR) | 53,953 | 46,110 | 20,390 | 96,175 | `Lognormal(ln 45000, 0.6)` clipped [8,000, 400,000] |
| Monthly expenses (INR) | 40,844 | 33,510 | — | — | income × `Normal(0.75, 0.18)` ratio, clipped [0.35, 1.3] |
| Savings (INR) | 131,739 | 78,669 | 4,683 | 321,755 | driven by net cash flow × accumulation months; 0% exactly zero |
| Assets (INR) | 480,807 | 293,119 | — | — | savings + age/income-scaled non-liquid assets |
| Liabilities (INR) | 1,156,441 | 483,968 | — | — | loan balances + an unmodeled revolving-debt buffer; 0% exactly zero (see §1.1) |
| % with ≥1 loan | 65.1% | — | — | — | `Categorical([0,1,2,3], p=[.35,.35,.2,.1])` |
| Debt-to-annual-income | 2.13 (mean) | 0.855 (median) | — | — | mean driven up by a right-skewed minority; median is the more representative figure |
| % negative net cash flow | 9.5% | — | — | — | expenses > income |
| Risk tolerance | moderate 375 / high 360 / low 265 | — | — | — | correlated with horizon and (inversely) age |
| Financial literacy | medium 446 / low 291 / high 263 | — | — | — | `p=[.3,.45,.25]`, **independent of every other field by construction** |

**§1.1 — a real, minor profile-realism finding:** `liabilities` is computed
as `total_loan_balance + extra_liabilities`, where `extra_liabilities =
uniform(0, monthly_income * uniform(0, 2))`. Because this second term is
drawn independently of whether the user has any loans, **0.0% of the 1,000
users have `liabilities == 0.0`, including all 349 users with `loans == []`**
(confirmed by direct query against the frozen file). A user coded as the
`no_loans` edge case can still carry a nonzero, uncited "revolving-debt
buffer." This is not a validation failure (the field was never claimed to
equal `total_loan_balance`), but it means `liabilities == 0` cannot be used
anywhere downstream as a proxy for "debt-free" — `loans == []` is the correct
check, and every piece of decision/scoring code already correctly uses
`has_loans`/`total_loan_balance`, not `liabilities`, for that purpose
(confirmed by reading `src/decision_engine/tools/debt_to_income.py`'s
callers). Documented here because it was not documented anywhere before this
audit.

**Edge-case coverage:** 50 of 1,000 users (5%, `_num_edge_cases`) are
reserved, cycling through the 10 named categories
(`very_low_savings`, `high_expense_ratio`, `high_debt_to_income`, `no_loans`,
`no_goals`, `multiple_goals`, `very_high_liquidity_requirement`,
`short_horizon`, `long_horizon`, `insufficient_emergency_savings`) — 5 users
per category. Each edge case biases *only* the sampling steps needed for
that category (confirmed by reading `_generate_one`); it never patches an
already-built record, so cross-field invariants (e.g., savings ≤ assets,
horizon ≤ 80 − age) hold by construction for edge cases exactly as for
ordinary users. No edge case combines two stressors (e.g., "high debt AND
very low savings") — each is a single, isolated stressor, which is a real,
named limitation, not an oversight (see §3.3 below for the same limitation
restated for scenarios).

**Which assumptions are documented/justified vs. arbitrary:** see
`source_and_assumption_register.md` for the complete, field-by-field
register. Summary: every numeric distribution has an in-code comment stating
*what relationship it is meant to produce* (e.g., "expenses is a noisy
multiple of income"), but **none cites an external source or dataset** for
its specific parameter values (the `45,000` lognormal center, the `0.75`
expense ratio, the loan-rate ranges, the `[.3,.45,.25]` literacy split, etc.)
— they are plausible, internally consistent, but admittedly invented
constants. This was true before this audit and remains true; this audit's
contribution is making it explicit and comparing the result against real
external statistics (§2) rather than asserting it.

## 2. Indian household context (Step 2)

**Methodology:** three real, dated, named national surveys compared against
the frozen synthetic population. Every comparison below states the source,
its reference date, its measurement unit, and why it is *not* a like-for-like
comparison with this project's synthetic field — per the task's explicit
instruction not to treat unlike measures as equivalent.

| # | Synthetic statistic | External source | Source date / reference period | What the source actually measures | Comparability limitation |
|---|---|---|---|---|---|
| 1 | Median monthly income ₹46,110 (annual ≈₹553,319) | [HCES 2022-23 Fact Sheet](https://ruralindiaonline.org/en/library/resource/household-consumption-expenditure-survey-2022-23-fact-sheet-august-2022--july-2023/), MoSPI | Aug 2022 – Jul 2023 | **Monthly per-capita consumption expenditure** (MPCE), not household income: rural ≈₹3,773, urban ≈₹6,459 (current prices) | Consumption ≠ income (consumption is typically lower, especially for higher-income households that save); per-capita ≠ household (this project's `monthly_income` is explicitly a household-level figure — Loan/goal amounts are sized off it directly). A rough household-equivalent (urban MPCE × ~4 household members ≈ ₹25,800/month) is still well below the synthetic median, suggesting the synthetic population is weighted toward urban, above-median-income households — plausible for a household financial-copilot's target market, but not representative of the national income distribution, and the manuscript should not describe it as such |
| 2 | 65.1% of synthetic users hold ≥1 loan | [AIDIS 2019](https://pib.gov.in/PressReleasePage.aspx?PRID=1753935) (NSS 77th Round, Report No. 588), MoSPI | Fielded Jan–Dec 2019; reference date 30 June 2018 | **Incidence of indebtedness**: 35.0% of rural households, 22.4% of urban households carried any outstanding cash debt as of the reference date | AIDIS's "indebted household" is a formally defined cash-debt measure; this project's `loans` field is a *designed* list sampled at `p(≥1 loan)=0.65` for scenario-generation diversity, not calibrated to any population incidence target. 65.1% is roughly 2–3× the official national incidence rate (even a broader "any outstanding loan" estimate the CEDA-Ashoka research group reports — ~50% urban, ~33% rural — is still well under 65%). The synthetic population substantially over-represents indebted households relative to any available Indian survey, by design, not by error — it maximizes DEBT_PRIORITIZATION scenario diversity, but the manuscript must not describe 65.1% as realistic population incidence |
| 3 | Mean liabilities ₹1,156,441; median ₹483,968 | AIDIS 2019, same source as #2 | Same reference date | **Average debt per indebted household**: rural ₹170,533 (cultivator ₹184,903 / non-cultivator ₹143,557); urban figure not confirmed by this audit (not found in the sources checked) | AIDIS's average is conditional on being indebted and is a national rural figure; this project's `liabilities` also includes the unmodeled, always-nonzero "revolving-debt buffer" from §1.1, so even the indebted-only subset of the synthetic population is not computing the same quantity as AIDIS. The ~6–7× gap (synthetic median ₹483,968 vs. AIDIS rural ₹170,533) is consistent with #1's finding that the synthetic population skews toward a higher income band than the national rural average |
| 4 | Financial literacy: 29.1% low / 44.6% medium / 26.3% high (categorical, independent of income) | [Dash & Ranjan (2023)](https://journals.sagepub.com/doi/10.1177/09726527251320228), cited secondarily via a 2025 SAGE article; original NCFE 2019 national survey also exists but its topline figure could not be confirmed from primary source in this audit | Dash & Ranjan: 2023 estimate; NCFE: fielded 2018-19 | Dash & Ranjan report ~38.5% of the population, on average, as "financially knowledgeable" (a continuous score, with reported regional variation), a different instrument and scale than this project's 3-category field | Not a like-for-like comparison: different measurement instrument, different categorization (continuous score vs. 3-way categorical), and this audit could not locate the NCFE survey's own topline percentage from a primary source to compare against directly. The synthetic field's independence from income (by deliberate design, "so it never becomes a proxy for income") is itself a modeling choice with no claim to match any observed correlation structure — real financial literacy and income are generally found to be correlated in the literature, which this project's generator explicitly does not reproduce |
| 5 | 9.5% of synthetic users have negative net cash flow | Not compared | — | — | No equivalent national statistic was located in this audit; flagged as an open comparison, not a claimed validation |

**Overall conclusion of §2:** the synthetic population is **internally
consistent** (its distributions behave exactly as the generator's comments
describe, confirmed in §1) but is **not calibrated to, and should not be
described as representative of, the Indian household population** by any
of the four dimensions checked. It appears designed to maximize scenario
diversity and edge-case coverage for a decision-support benchmark, which is
a defensible design goal, but is a different goal from population realism —
the two should not be conflated in the manuscript.

## 3. Scenario validation (Step 3)

**3.1 — Realistic financial situations.** All five scenario types
(`BUDGETING`, `DEBT_PRIORITIZATION`, `EMERGENCY_FUND`,
`INVESTMENT_ALLOCATION`, `RETIREMENT`) produce plausible household finance
questions (confirmed by reading every template in
`simulations/generate_scenarios.py`); no template produces an internally
contradictory or nonsensical question.

**3.2 — Essential information missing (quantified; see §5 for the full
audit).** Every scenario type's question text discloses a *strict subset* of
the fields its own deterministic ground-truth scoring function
(`src/decision_engine/scoring.py`) actually reads. For `INVESTMENT_ALLOCATION`
and `RETIREMENT` this gap is **100%** — no scenario of either type ever
mentions a field its own scoring depends on. This is the most significant
finding of this task; see §5.

**3.3 — Multiple constraints interacting.** **Not present.** Each scenario
is generated from exactly one `scenario_type`'s template set, which samples
fields relevant to only that one category. No scenario in the frozen 5,000
poses a question that requires reasoning about two interacting constraints
at once (e.g., "I have high-interest debt *and* an emergency-fund shortfall
*and* a short investment horizon" as a single question). This matches §1's
finding that edge cases are also single-stressor, not combined. This is a
genuine, previously undocumented coverage gap for a copilot that is meant to
reason about "interacting financial constraints" (per this task's own Step
4 heading) — see Proposed Improvements, §6.

**3.4 — Scenario difficulty balance.** Exactly 1,000 scenarios per type
(5,000 total, confirmed from the frozen metadata) — type-balanced by
construction (`SCENARIO_TYPE_ORDER[i % 5]` per user). Within a type, 2-4
question-template *variants* are chosen uniformly at random per scenario
(not weighted by difficulty), so "difficulty" was never an explicit
generation axis; it is an emergent property of which fields each template
variant happens to disclose (§5), not a deliberately balanced one.

**3.5 — Defensible reference outcome.** `data/synthetic/ground_truth.json`
exists and (per `docs/final_research_integrity_audit.md`, an earlier,
independent audit of this same question for the 35-scenario BASELINE pilot
subset) was already spot-checked against hand recomputation for several
scenarios including S003062 itself. This audit did not re-derive ground
truth for the full 5,000-scenario set (out of scope for a benchmark-validity
task; that is a reference-policy validation question, covered by the
existing `docs/paper_revision/audits/*` series, not duplicated here).

**3.6 — The S003062 missing-savings issue, investigated from source (not
assumed).** Re-derived independently in this audit, without relying on the
prior finding as given:

- `S003062`'s question is *"I have loans totaling ₹264,488 with rates up to
  9.1%. Should I focus on paying these off before investing?"*, with
  `required_information: ["loans", "monthly_income"]` — confirmed directly
  from the frozen scenario record.
- This is template variant #2 of 3 in `_debt_templates`'s "has loans" branch
  (`simulations/generate_scenarios.py` lines 95–99), whose own declared
  field list is `["loans", "monthly_income"]` — `savings` was never a
  candidate field for *this specific template variant*, regardless of which
  user it is applied to. This is a **template-authoring choice, not a
  per-scenario bug**: the question's own phrasing ("before investing") implies
  surplus cash exists to invest, yet the template never discloses whether it
  actually does.
- The user's real savings (₹517.96, from the frozen `users.json`) is
  negligible relative to the ₹264,488 loan balance, and the user has
  negative net cash flow (₹18,970.90 − ₹21,050.28 = −₹2,079.38/month,
  recomputed directly from frozen data) — so a model answering only from the
  question text has no way to detect that this user cannot plausibly fund
  both loan repayment and investment.
- **Quantified, not anecdotal:** this exact template variant (fields
  `["loans", "monthly_income"]`, no `savings`) was selected for 192 of the
  651 `DEBT_PRIORITIZATION` scenarios where the user has ≥1 loan — **29.5%**,
  confirmed by direct query against the frozen scenario file. S003062 is one
  instance of a systematic, template-level pattern affecting roughly
  three-tenths of debt scenarios with a loan, not an isolated data error.

## 4. Sensitivity analysis (Step 4)

Design only in this report; see `sensitivity_analysis_design.md` for the
full protocol, the one concrete feasibility demonstration already run
(3 small seed-varied populations, n=200 each, output kept entirely outside
the repository and the frozen benchmark), and what remains to be executed
under separate approval.

## 5. Missing-information audit (Step 5)

Quantified directly against the frozen `scenarios.json`/`users.json`, cross-
referenced against the fields each scenario type's deterministic scoring
function (`src/decision_engine/scoring.py`) actually reads (traced by
reading the scoring code directly, function by function, not inferred):

| Scenario type | Fields the question ever discloses (`required_information`, any variant) | Fields the ground-truth scoring actually reads | Undisclosed-but-used fields | % of scenarios of this type affected |
|---|---|---|---|---|
| `BUDGETING` | `monthly_income`, `monthly_expenses`, `savings` | + `emergency_fund_target` (`_score_budgeting` → `emergency_fund_months`/`target_months`) | `emergency_fund_target` | 100% (1,000/1,000) |
| `DEBT_PRIORITIZATION` | `loans`, `monthly_income`, `savings` (variant-dependent — see below) | + `emergency_fund_target`, `monthly_expenses` (`_score_debt` → `emergency_fund_months`/`target_months`) | `emergency_fund_target`, `monthly_expenses` always; `savings` in 192/651 (29.5%) of scenarios with a loan (§3.6) | 100% for EF target/expenses; 29.5% (of 651) additionally for savings |
| `EMERGENCY_FUND` | `emergency_fund_target`, `monthly_expenses`, `savings` | `savings`, `monthly_expenses`, `emergency_fund_target` (`_score_emergency_fund`) | **None** | 0% — full match |
| `INVESTMENT_ALLOCATION` | `investment_horizon_years`, `risk_tolerance`, `savings` | + `loans` (`max_loan_apr`, feeds `debt_first` candidate and its hard constraint `CP_I_HC3`), `liquidity_requirements` (`liquidity_headroom`) | `loans`, `liquidity_requirements` | 100% (1,000/1,000) for both fields |
| `RETIREMENT` | `age`, `financial_goals`, `investment_horizon_years`, `monthly_income` | + `monthly_expenses`, `savings` (`net_cash_flow`, `on_track_ratio`), `risk_tolerance` (feeds `on_track_ratio`'s suitability calc) | `monthly_expenses`, `savings`, `risk_tolerance` | 100% (1,000/1,000) for all three fields |

**This generalizes and substantially extends the known S003062 finding.**
Every one of the five scenario types withholds at least one
scoring-materially-relevant field from the question text in 100% of its
1,000 scenarios, except `EMERGENCY_FUND` (0% gap — fields match exactly) and
`DEBT_PRIORITIZATION`'s `savings` field specifically (a 29.5% partial gap,
template-dependent, not 100%).

**Why this matters for RQ1 (not previously documented):** `src/agents/
baseline.py` has **no profile parameter in its signature at all** and
explicitly never reads `relevant_user_attributes` (confirmed directly from
the module's own docstring and `tests/test_experiment_contracts.py::
test_baseline_and_rag_have_no_profile_parameter`) — the question text is its
*only* channel of information about the user. The deterministic ground-truth
engine, by contrast, always scores against the user's complete profile,
regardless of configuration. For `INVESTMENT_ALLOCATION` and `RETIREMENT`,
this means BASELINE is being asked to match a reference decision that
depends on fields it structurally cannot see in *any* of the 2,000 scenarios
of those two types — a BASELINE disagreement on those scenario types may
reflect withheld information, not a reasoning failure, and the two causes
are currently indistinguishable in any existing evaluation artifact. This is
a genuine benchmark-validity concern for a configuration-comparison
experiment, not merely a data-quality nitpick — see Critical Gap C1 in
§6 below.

**Genuinely unknown vs. confirmed zero/empty — distinguished correctly where
it matters:** the `no_loans` `DEBT_PRIORITIZATION` branch (349/1,000 users)
is a deliberate, code-commented design (`"Deliberately under-specified: the
question implies debt that this user's profile does not actually contain —
a natural abstention/suitability case"`) — `loans == []` there is a
*confirmed* empty collection the question is designed to probe, not a gap.
The §5 table above is about a different phenomenon: fields the question
simply never surfaces at all, for users whose true value may be anything —
*genuinely unknown to a model reading only the question*, even though the
value is a well-defined, non-missing number in the underlying profile.

## 6. Proposed improvements (ranked)

1. **(Critical) C1 — Document, and account for in analysis, the structural
   information asymmetry found in §5** before drawing any RQ1 conclusion
   that compares BASELINE against PERSONALIZED/FULL_COPILOT on
   `INVESTMENT_ALLOCATION` or `RETIREMENT` scenarios. At minimum: flag these
   scenario types' cross-configuration comparisons as confounded by design
   in the manuscript; at best, add an optional "disclose full relevant
   profile in the question text" scenario variant to measure how much of any
   observed BASELINE gap is attributable to withheld information versus
   reasoning ability.
2. **(High) C2 — Do not describe the synthetic population as representative
   of the Indian household population** in the manuscript. Per §2, it is
   internally consistent but not calibrated to any of the four external
   benchmarks checked (income level, debt incidence, debt magnitude,
   financial literacy). If population realism is a manuscript claim, either
   recalibrate the generator's sampling parameters against a cited source
   (a nontrivial, separately-scoped task) or soften the claim to "plausible
   synthetic household profiles for benchmark diversity," which is what the
   evidence here actually supports.
3. **(Medium) C3 — Add multi-constraint scenarios.** §3.3's finding (zero
   scenarios combine two interacting financial stressors) is a real coverage
   gap relative to real household decisions, which rarely involve exactly
   one isolated concern.
4. **(Medium) C4 — Resolve the `DEBT_PRIORITIZATION` savings-disclosure
   split deliberately.** The 29.5% variant-dependent gap (§3.6) is either an
   intended design choice (testing whether a model asks for missing
   information) or an oversight; right now it is neither — it is an
   unexamined side effect of uniform-random template selection. A decision
   either way should be made and documented, not left implicit.
5. **(Lower) C5 — Document the §1.1 `liabilities`-is-never-zero behavior**
   in the generator's own module docstring, so a future reader does not use
   `liabilities == 0` as a debt-free check.

No code, configuration, or frozen data file was changed to produce this
report. `data/synthetic/{users,scenarios,ground_truth}.json` and
`data/synthetic/experiment_manifest.json` were read only.
