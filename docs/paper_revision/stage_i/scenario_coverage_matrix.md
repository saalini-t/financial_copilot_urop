# Stage I, Task 5 — Scenario Coverage Matrix

Computed directly against the frozen `data/synthetic/scenarios.json`
(5,000 scenarios) and `users.json` (1,000 users), cross-checked against
`src/decision_engine/scoring.py`. Companion to `benchmark_validity_report.md`.

## Coverage by scenario type

| Scenario type | Count | Question template variants | Fields ever disclosed in question text | Fields ground-truth scoring reads | Disclosure gap | Multi-constraint? | Reference outcome available? |
|---|---|---|---|---|---|---|---|
| `BUDGETING` | 1,000 | 4 | `monthly_income`, `monthly_expenses`, `savings` | + `emergency_fund_target` | 100% missing 1 field | No | Yes (`ground_truth.json`) |
| `DEBT_PRIORITIZATION` (with loan, 651) | 651 | 6 (5 "has loans" + variant split) | `loans`, `monthly_income`; `savings` in 459/651 (70.5%) | + `emergency_fund_target`, `monthly_expenses` always | 100% missing 2 fields; +29.5% missing a 3rd (`savings`) | No | Yes |
| `DEBT_PRIORITIZATION` (no loan, 349) | 349 | 2 | `loans` (confirmed empty), `monthly_income`/`savings` (variant-dependent) | same as above, moot since `has_loans=False` short-circuits most debt candidates | N/A — deliberately under-specified by design, not a gap | No | Yes |
| `EMERGENCY_FUND` | 1,000 | 3 | `emergency_fund_target`, `monthly_expenses`, `savings` | `savings`, `monthly_expenses`, `emergency_fund_target` | **0% — full match** | No | Yes |
| `INVESTMENT_ALLOCATION` | 1,000 | 3 | `investment_horizon_years`, `risk_tolerance`, `savings` | + `loans` (via `max_loan_apr`, feeds the `debt_first` candidate and hard constraint `CP_I_HC3`), `liquidity_requirements` | 100% missing 2 fields | No | Yes |
| `RETIREMENT` | 1,000 | 2 (3 if a retirement goal exists) | `age`, `financial_goals`, `investment_horizon_years`, `monthly_income` | + `monthly_expenses`, `savings`, `risk_tolerance` | 100% missing 3 fields | No | Yes |

## What "multi-constraint" coverage would require

None of the 5,000 frozen scenarios combines two scenario types' concerns
into one question (e.g., simultaneously high-interest debt and an
emergency-fund shortfall). Every scenario is generated from exactly one
`scenario_type`'s template set (`TEMPLATE_BUILDERS[scenario_type]` in
`simulations/generate_scenarios.py`), each reading only the fields relevant
to that one category. This is a structural property of the current
generator, not a sampling artifact — no amount of re-running the existing
generator with a different seed would produce a multi-constraint scenario,
since no template exists that could.

## Scenario difficulty — what varies, and what does not

Difficulty was never an explicit generation axis. What varies between
scenarios of the same type is only: (a) which of 2–6 random template
*variants* was chosen (affecting how much is disclosed — see the gap column
above), and (b) which user it is attached to (affecting whether the user's
actual situation makes the "obvious" answer correct or not — e.g., a
`maintain_contribution` RETIREMENT candidate for a user who is actually
behind on their on-track ratio requires the model to notice a contradiction
between the question's implicit framing and the correct answer). No
explicit easy/medium/hard label or stratification exists anywhere in the
scenario schema or metadata.

## Edge-case representation within scenarios

The 50 edge-case users (§1 of `benchmark_validity_report.md`) each receive
exactly 5 scenarios (one per type, like every other user) — there is no
dedicated "edge-case scenario template"; an edge-case user simply answers
the same template pool as everyone else, with their profile biased toward
one stressor. This means edge-case *coverage* at the scenario level is
indirect: a `very_low_savings` edge-case user's `EMERGENCY_FUND` scenario
will naturally surface that stress (since `savings` is always disclosed for
that type), but their `INVESTMENT_ALLOCATION` scenario will not mention
savings level at all in the question (only in `relevant_user_attributes`,
which BASELINE never reads) even though it is one of the fields that type's
scoring depends on.
