# Stage I, Task 5 — Source and Assumption Register

Every distributional or constant choice in `simulations/generate_users.py`,
field by field, with whether it is justified by a cited external source,
justified only by an in-code structural comment (no external source), or
unjustified/arbitrary. Companion to `benchmark_validity_report.md`.

| Field / assumption | Value(s) used | In-code structural justification? | External source cited? | Classification |
|---|---|---|---|---|
| Age | `Normal(42, 13)` clipped [18, 80] | No comment on why 42/13 specifically | No | Arbitrary |
| Monthly income | `Lognormal(ln 45000, 0.6)` clipped [8,000, 400,000] | No comment on why 45,000/0.6 specifically | No | Arbitrary |
| Expense ratio | `Normal(0.75, 0.18)` clipped [0.35, 1.3] | "expenses is a noisy multiple of income" — structural relationship only | No | Arbitrary magnitude, documented structure |
| Savings accumulation | `net_cash_flow × Uniform(0.5, 18) months + noise floor` | "driven by net cash flow ... with an accumulation-time factor" | No | Arbitrary magnitude, documented structure |
| Non-liquid assets | `income × 12 × 0.15 × (years_working/10) × Lognormal(0, 0.8)` | "scales with income and years of working life ... heavy multiplicative noise for diversity" | No | Arbitrary magnitude, documented structure |
| Investment horizon | `(60 − age) × Uniform(0.6, 1.3)`, or `Uniform(1,8)` post-retirement | "bounded by distance to retirement age" | No (retirement age 60 is a common convention, not independently cited) | Arbitrary magnitude, documented structure |
| Risk tolerance | `0.5×horizon_score + 0.3×age_score + 0.2×Uniform(0,1)`, thresholds 0.66/0.4 | "correlated with horizon and (inversely) age, but a random term keeps it from being perfectly determined" | No | Arbitrary weights/thresholds, documented structure |
| Financial literacy | `Categorical(low/medium/high, p=[.3,.45,.25])`, fully independent of all other fields | "fully independent, so it never becomes a proxy for income" | No — and the independence assumption itself contradicts the general finding in the financial-literacy literature that literacy correlates with income/education (see `benchmark_validity_report.md` §2 row 4) | Arbitrary, and the independence design choice is not supported by external literature |
| Loan count | `Categorical([0,1,2,3], p=[.35,.35,.2,.1])` → 65.1% with ≥1 loan | None | No — and found materially inconsistent with AIDIS 2019's 22.4%–35.0% official indebtedness incidence (`benchmark_validity_report.md` §2 row 2) | Arbitrary, and empirically checked against a real source (found to diverge substantially, by design, not defended as realistic) |
| Loan rates (by type) | Home 7–11%, Vehicle 8–14%, Education 6–12%, Personal 11–24% | "Plausible synthetic loan terms by type. Not modeled on any real lender's product." (the module's own comment) | No — explicitly disclaimed in-code as not sourced | Arbitrary, and the code itself says so |
| Emergency fund target multiple | `Categorical([1,3,6,9] months, p=[.1,.45,.35,.1])` | None | No (3–6 months is a common personal-finance rule of thumb, not independently cited in-code) | Arbitrary |
| Goal amounts (by type) | Per-type `Uniform` ranges, e.g., home purchase ₹500k–5M | None beyond the range itself | No | Arbitrary |
| Edge-case proportion | `max(10, round(n × 0.05))` → 5% | "Intentionally guaranteed edge-case categories" | No — a round-number design choice | Arbitrary |
| Liabilities buffer | `Uniform(0, income × Uniform(0,2))`, added regardless of loan status | "a small unmodeled revolving-debt buffer" | No | Arbitrary, and see `benchmark_validity_report.md` §1.1 for the resulting always-nonzero `liabilities` field |

## External sources consulted for §2 of the validity report (full citations)

| Source | Publisher | Date | What it measures |
|---|---|---|---|
| Household Finance Committee Report | Reserve Bank of India (chaired by Prof. Tarun Ramadorai) | Published 2017 | Indian household balance-sheet composition, asset allocation, debt sourcing. Headline figures (5% financial-asset share, 56% unsecured-debt share) were found only in secondary summaries during this audit, not independently confirmed against the primary RBI PDF — flagged, not asserted, in the validity report |
| All India Debt & Investment Survey 2019 (NSS 77th Round, Report No. 588) | Ministry of Statistics and Programme Implementation (MoSPI) | Fielded Jan–Dec 2019; reference date 30 June 2018; headline results released 10 Sep 2021 | Household asset ownership and composition, incidence of indebtedness, average debt per indebted household, institutional vs. non-institutional debt share |
| Household Consumption Expenditure Survey 2022-23 Fact Sheet | MoSPI | Survey period Aug 2022 – Jul 2023 | Monthly per-capita consumption expenditure (MPCE), rural/urban, current and 2011-12 prices |
| Dash & Ranjan (2023), cited via a 2025 SAGE journal article | SAGE Publications (secondary citation) | 2023 estimate | Average financial-knowledge score across Indian regions (~38.5% "financially knowledgeable") |
| CEDA-Ashoka "Trends in borrowings of Indian households from 2003–2019" | Centre for Economic Data and Analysis, Ashoka University | Analysis of 2013/2019 survey rounds | A broader "any outstanding loan" incidence estimate (~50% urban, ~33% rural), contrasted against AIDIS's official narrower cash-debt definition |

No source above was used to alter any frozen file. All are cited for the
comparison in `benchmark_validity_report.md` §2 only.
