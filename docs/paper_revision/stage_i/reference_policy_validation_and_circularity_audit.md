# Stage I, Task 6 — Independent Reference-Policy Validation and Oracle Circularity Audit

Read-only audit of the frozen oracle (`src/decision/{candidate_evaluator,
ranking,candidate_catalogue,ground_truth}.py`) against the copilot's own
decision engine (`src/decision_engine/{scoring,hard_constraints,ranking,
abstention,candidates}.py`). No oracle, historical output, or frozen file
was modified. Builds on, and cross-checks rather than assumes,
`information_asymmetry_resolution.md`, `benchmark_validity_report.md`, and
`source_and_assumption_register.md`.

## 1. Reference-policy specification (Deliverable 1)

| # | Rule category | Exact implementation location | Summary |
|---|---|---|---|
| 1 | Candidate eligibility | `src/decision/candidate_catalogue.py::CANDIDATE_CATALOGUE` | A fixed list of 3–5 substantive candidates + `ABSTAIN`, per scenario type — e.g., BUDGETING has exactly `INCREASE_SAVINGS`, `MAINTAIN_CURRENT_SAVINGS`, `REDUCE_EXPENSES_FIRST`. No candidate is added or removed at runtime. |
| 2 | Hard constraints | `src/decision/candidate_evaluator.py`'s per-candidate `violations` lists (e.g. `_score_budgeting` lines 166, 180); enumerated in `HARD_CONSTRAINT_RULES` (lines 447–465) | A candidate with any non-empty `hard_constraint_violations` is eliminated before ranking (`ranking.py::rank`, line 52: `valid = [s for s in scores if s.feasible]`). Example: `D_HC1_NO_LOANS`/`D_HC1_INSUFFICIENT_SAVINGS` eliminate `REPAY_LOAN` unless the user both has a loan and `savings > MIN_ACTIONABLE_AMOUNT` (1000.0 INR). |
| 3 | Candidate scoring | `src/decision/candidate_evaluator.py`'s five `_score_*` functions | Four independently-reported `[0,1]` components per candidate: `goal_alignment`, `suitability_assessment` (lower is better), `financial_objective_score`, `liquidity_score`. Never blended into one number for ranking purposes (a composite exists nowhere in the oracle — unlike the copilot engine, see §2). |
| 4 | Ranking and tie-breaking | `src/decision/ranking.py::_sort_key`, lines 28–39 | **Lexicographic, not weighted-confidence** — the task's own caution is directly applicable here and is respected in this report: the sort key is `(-goal_alignment, suitability_assessment, -financial_objective_score, -liquidity_score, catalogue_order)`, read left to right as a strict priority order, not a weighted sum. A later component only matters when every earlier one ties exactly. |
| 5 | Abstention conditions | Three independent gates: (a) `ground_truth.py::evaluate_scenario`, lines 140–142 (structural: a `required_information` field absent from `relevant_user_attributes`); (b) `ranking.py::rank`, line 58 (`NO_VALID_CANDIDATE`: zero candidates survive hard constraints); (c) `ranking.py::rank`, line 67 (`UNRESOLVED_TIE`: documented as unreachable by construction, since `catalogue_order` is a strict total order — kept as an explicit safety valve, not a reachable path) | Four `AbstentionReason` values total (`ranking.py` lines 20–25): `MISSING_REQUIRED_INFORMATION`, `NO_VALID_CANDIDATE`, `UNSUPPORTED_SCENARIO` (defensive/unreachable — `ScenarioType` always has exactly the five covered members), `UNRESOLVED_TIE`. |
| 6 | Required information | `Scenario.required_information` (set per scenario at generation time, see `benchmark_validity_report.md`) checked against `Scenario.relevant_user_attributes` — not against the live user record directly | `ground_truth.py::_provenance` (lines 99–111) *does* independently re-derive the live value and records `matches_scenario_snapshot`, as a consistency check, but the actual abstention decision (line 140) uses the frozen snapshot, not the live user — so a scenario's required-information check is about what the *scenario record* claims, not what the user record *actually has*. These are expected to always agree (the snapshot is a direct copy at generation time) and this audit did not find a frozen scenario where they disagree. |
| 7 | Missing vs. zero-value handling | `ground_truth.py` line 140: `[f for f in scenario.required_information if f not in scenario.relevant_user_attributes]` | A field is "missing" only if structurally **absent as a key** from the snapshot dict — `loans: []` (confirmed empty) is present as a key with an empty-list value and is never treated as missing. This correctly implements the missing-vs-zero distinction `benchmark_validity_report.md` §5 described for the scenario layer. |
| 8 | Risk-tolerance handling | `candidate_evaluator.py` line 344 (`risk_base` dict, INVESTMENT_ALLOCATION only); hard constraints `I_HC1`/`I_HC2` (lines 355–363) | `risk_base = {LOW: 0.15, MODERATE: 0.45, HIGH: 0.75}` sets the center of `ideal_equity`; separately, `AGGRESSIVE` requires `risk_tolerance == HIGH` and `horizon >= 10`, `GROWTH` requires `risk_tolerance in {MODERATE, HIGH}` and `horizon >= 5` — risk tolerance acts both as a soft-scoring input and (for two of five candidates) a hard gate. Documented in-code (lines 63–69) that `risk_tolerance` and `investment_horizon_years` are strongly correlated by construction in the synthetic population (0/360 HIGH-risk users have horizon <15; 0/265 LOW-risk users have horizon ≥15), so the two cannot be treated as independent explanatory variables in any later analysis. |
| 9 | Financial-literacy adjustment | `candidate_evaluator.py` line 76–80, `LITERACY_EQUITY_ADJUSTMENT = {LOW: -0.07, MEDIUM: 0.0, HIGH: 0.07}`, applied line 348 | **Audited in depth in §4.** Affects only INVESTMENT_ALLOCATION's `ideal_equity` center. |
| 10 | Scenario-specific behavior | Five independent `_score_*` functions (`candidate_evaluator.py`), each with its own hard-constraint set and candidate catalogue | No shared scoring function exists across scenario types; `net_cash_flow`/`savings_rate`/`expense_ratio`/`emergency_fund_months` (lines 89–106) are the only cross-type shared *derived metrics*, not shared *decision rules*. |

## 2. Oracle-engine overlap matrix (Deliverable 2)

Every numeric assumption constant in both `src/decision/candidate_evaluator.py`
(oracle) and `src/decision_engine/scoring.py` + `src/decision_engine/
hard_constraints.py` (copilot engine), checked directly against both files'
current source — not assumed from either module's docstring claims of
independence:

| Constant / rule | Oracle value | Copilot engine value | Status |
|---|---|---|---|
| `HEALTHY_SAVINGS_RATE` | 0.20 | 0.20 | **Identical** |
| `MAX_PLAUSIBLE_SAVINGS_RATE` | 0.30 | 0.30 | **Identical** |
| `EXPENSE_RATIO_CONCERN_THRESHOLD` | 0.70 | 0.70 | **Identical** |
| `EXPENSE_RATIO_CONCERN_SPAN` | 0.30 | 0.30 | **Identical** |
| `HIGH_APR_CEILING` | 0.25 | 0.25 | **Identical** |
| `GROWTH_REALIZATION_HORIZON_YEARS` | 20.0 | 20.0 | **Identical** |
| `RETIREMENT_AGE_RISK_FLOOR` | 40 | 40 | **Identical** |
| `RETIREMENT_AGE_RISK_SPAN` | 30 | 30 | **Identical** |
| `RETIREMENT_HORIZON_EXTENSION_YEARS` | 5.0 | 5.0 | **Identical** |
| `ASSUMED_ANNUAL_RETURN` (by risk tier) | `{LOW:0.04, MODERATE:0.07, HIGH:0.10}` (`candidate_evaluator.py`) | `{LOW:0.04, MODERATE:0.07, HIGH:0.10}` (`decision_engine/tools/retirement_projection.py`) | **Identical**, in two different files |
| `MIN_ACTIONABLE_AMOUNT` / debt-savings floor | `1000.0` (named constant) | `1000.0` (inlined literal `u.savings > 1000.0`, 4 occurrences in `hard_constraints.py`) | **Identical value**, named in one module, inlined in the other |
| `has_loans(user)` predicate | `len(user.loans) > 0` (`candidate_evaluator.py` line 114) | `len(user.loans) > 0` (`decision_engine/tools/debt_to_income.py`) | **Identical logic, independently re-implemented** — both used as a hard-constraint gate (oracle's `D_HC1`/`D_HC2`; copilot's `CP_D_HC1`/`CP_D_HC2`/`CP_I_HC3`) |
| `EMERGENCY_FUND_MAX_TARGET_MONTHS` | 9.0 | 6.0 | Different — tracks each engine's own largest `BUILD_TO_X_MONTHS` candidate (oracle has a 9-month tier, copilot does not) |
| Investment risk-tier centers | `{LOW:0.15, MODERATE:0.45, HIGH:0.75}` | `INVESTMENT_RISK_BASE = {LOW:0.2, MODERATE:0.5, HIGH:0.8}` | Different, but structurally identical (evenly spaced by 0.30, shifted by a flat 0.05) |
| Equity-tier catalogue | 5 tiers: `{0.2,0.4,0.6,0.8,1.0}` | 3 tiers: `{0.2,0.5,0.8}` | Different granularity — independently authored, documented catalogues (`docs/catalogue_bridge_design.md`) |
| Financial-literacy adjustment | `{LOW:-0.07, MEDIUM:0.0, HIGH:0.07}`, read via `user.financial_literacy` | **Does not exist** — confirmed by grep: `financial_literacy` appears zero times anywhere in `src/decision_engine/` | **Oracle-only** — the copilot's own INVESTMENT_ALLOCATION scoring never reads this field at all |

**Quantified overlap:** of the 11 numeric constants/predicates compared
that have a direct counterpart in both engines, **9 are byte-identical**
(`HEALTHY_SAVINGS_RATE` through `has_loans`), 2 are structurally similar but
numerically different (`EMERGENCY_FUND_MAX_TARGET_MONTHS`, the risk-tier
centers), and the literacy adjustment and the 5-vs-3-tier equity catalogue
are genuinely independent design choices. **Approximately 80% of the
compared constants are shared outright**, not merely similar in spirit.

**Shared candidate definitions:** per `docs/catalogue_bridge_design.md`
(re-confirmed by this audit, not re-derived from scratch), 17 of 23 copilot
candidates have a documented, defensible 1:1 or many-to-1 counterpart in the
oracle's catalogue; 6 are explicitly left unmapped with a stated reason
(e.g., `reduce_savings_target` has no oracle equivalent; `maintain_cash` has
no oracle equivalent). The two catalogues are independently *authored*
(different candidate counts and IDs), but where they do overlap, they are
scored using **mostly the same documented assumption constants** (the table
above).

## 3. Circularity analysis (Deliverable 3)

**What is, and is not, shared:**

- **Shared:** 9 of the core scoring/threshold constants, the `has_loans`
  boolean predicate (independently coded but computing the identical
  function), and the general architectural pattern (four independently
  reported `[0,1]` components, hard-constraint elimination before ranking).
  This last point is explicitly disclosed in `scoring.py`'s own docstring
  ("The *pattern* ... mirrors that module's documented style, which Stage A,
  Decision 1 explicitly permits") — it is not a hidden coincidence, but it
  is also not nothing.
- **Independently implemented:** the candidate catalogues themselves (23 vs.
  ~20 candidates, different IDs, 6 genuinely unmapped), the ranking
  mechanics (copilot's `scoring.py` additionally computes a
  `_total_score`/confidence composite that the oracle never computes at
  all — the oracle has no analog to this field), the financial-literacy
  adjustment (oracle-only), retrieval/evidence grounding (copilot-only, the
  oracle has no retrieval concept whatsoever), and personalization context
  (copilot-only).

**How shared rules could inflate agreement without establishing independent
financial correctness, explained precisely:** wherever a copilot candidate
maps 1:1 onto an oracle candidate (17 of 23 cases) *and* both engines use
the same constant for the controlling threshold (9 of the compared
constants), a high agreement rate on that candidate/scenario-type pair
measures **consistency between two implementations of a closely related
design**, not an external, independent confirmation that e.g. "a 25% APR is
the right cutoff for calling a loan high-interest," or that "20% is a
healthy savings rate." Both numbers could be simultaneously wrong relative
to real financial guidance and still agree with each other perfectly. This
is the precise mechanism — not a vague suspicion — by which oracle-engine
agreement is circular evidence for *implementation consistency*, and
**not** evidence for *financial correctness*, exactly as
`comprehensive_implementation_status.md` (Part 7) already flagged at a
higher level; this audit grounds that flag in the specific shared constants
rather than restating it abstractly.

**What the shared constants do NOT make circular:** the oracle's abstention
logic, the oracle's lexicographic ranking *order* (as opposed to the
threshold *values* feeding each ranked component), the oracle's candidate
catalogue boundaries, and anything downstream of retrieval/personalization
(the copilot's own-only machinery) are not shared with the oracle at all, so
agreement on *those* dimensions is not subject to this circularity concern
in the same direct way — though it inherits the oracle's own unvalidated
status (§4, §5) regardless.

**No modification was made to the frozen oracle to produce this analysis.**

## 4. Financial-literacy adjustment audit (Deliverable 4 / Step 3)

1. **Exact formula:** `ideal_equity = clip01(risk_base[risk_tolerance] +
   clip01(horizon/30)*0.3 + LITERACY_EQUITY_ADJUSTMENT[literacy])`, where
   `LITERACY_EQUITY_ADJUSTMENT = {LOW: -0.07, MEDIUM: 0.0, HIGH: 0.07}`
   (`candidate_evaluator.py` lines 76–80, 344–349).
2. **Which candidate scores it affects:** only the `goal_alignment` component
   of all 5 INVESTMENT_ALLOCATION candidates (via the shared `ideal_equity`
   target each one's `goal_alignment = 1 - |equity_pct - ideal_equity|` is
   measured against) — no other scenario type, and no other score
   component of INVESTMENT_ALLOCATION, is affected.
3. **How many users/scenarios affected — re-derived independently in this
   audit, not merely cited:** of the 1,000 INVESTMENT_ALLOCATION scenarios,
   setting the adjustment to 0 changes the winning candidate for **69
   (6.9%)** — **28 of the 263 `high`-literacy users (10.6%) and 41 of the
   291 `low`-literacy users (14.1%)**; `medium`-literacy users are
   unaffected by construction (their adjustment is already 0). **This audit
   independently recomputed this exact result from the live oracle code**
   (not trusted from the pre-existing `paper/draft/analysis/
   literacy_adjustment.json` alone) and reproduced it exactly: 69 changed,
   28 high / 41 low — confirming the pre-existing artifact is genuine and
   reproducible, not stale or fabricated.
4. **Whether small changes alter selected decisions:** yes, and
   non-linearly. The pre-existing sensitivity run (same file) tested halving
   (0.035) and doubling (0.14) the magnitude: **halving changes only 55
   scenarios (5.5%, fewer than the zero case)**, while **doubling changes
   234 (23.4%, over 3× the zero case)**. This asymmetry indicates the
   adjustment's effect is concentrated near certain equity-tier boundaries
   that only the larger (doubled) perturbation pushes users across in bulk
   — a real finding, not merely "it's sensitive," worth reporting precisely
   rather than as a single aggregate percentage.
5. **Defensible financial rationale:** **partial.** The in-code comment
   (lines 70–75) gives a real, citable rationale for *why a literacy
   adjustment should exist at all* — financial literacy / investor
   sophistication is a standard, independent dimension in real investor
   questionnaires — and for *why it is kept small* (explicitly "deliberately
   kept subordinate to risk_tolerance (half a bucket-width at most) rather
   than a rebalancing hack"). What is **not** defended anywhere in-code or
   in the manuscript is the **specific value 0.07** — the manuscript itself
   says so explicitly (`06b_reference_policy.tex:98`, "no empirical
   derivation," confirmed present by this audit, not merely cited
   secondhand). This is a defensible *design choice with a stated rationale
   for its existence and rough magnitude*, not an *empirically-derived
   constant* — the two must not be conflated, and the manuscript currently
   does not conflate them (it states the limitation directly).
6. **Sensitivity analysis over reasonable alternative values — pre-existing
   design re-assessed, not re-chosen to flatter results:** the existing
   three test points (0, half, double) are a principled symmetric
   multiplicative design around the live value, not cherry-picked toward a
   particular outcome (confirmed: the task's own instruction "do not choose
   alternative values merely to improve benchmark results" is satisfied
   because this sensitivity analysis predates, and is independent of, any
   benchmark-result optimization concern — it was run against the ground
   truth itself, not against any model's agreement rate). One gap this
   audit identifies: no test of the **sign** reversed (i.e., high-literacy
   users nudged toward *less* equity, low toward *more*) — not recommended
   to add (it has no defensible rationale and would not improve external
   validity), but worth naming as a boundary never tested, for completeness.

## 5. Financial-policy source and assumption assessment (Deliverable 5 / Step 4)

| Category | Example from the oracle | Classification |
|---|---|---|
| Financial arithmetic (universally correct, not a policy choice) | `net_cash_flow = income - expenses`; `emergency_fund_months = savings / expenses`; compound/annuity future-value formula in `projected_retirement_value` | Not in dispute — these are definitional, not assumptions |
| Deterministic policy assumption (a modeling choice, documented as such) | `HEALTHY_SAVINGS_RATE=0.20`, `HIGH_APR_CEILING=0.25`, `MIN_ACTIONABLE_AMOUNT=1000.0`, `LITERACY_EQUITY_ADJUSTMENT`, `ASSUMED_ANNUAL_RETURN` | The large majority of the oracle's constants fall here — each has an in-code rationale for its *existence* and rough *magnitude*, but none cites an external authoritative source for its *exact value* (consistent with `source_and_assumption_register.md`'s finding for the generator side) |
| Empirical financial guidance (a claim this project did not generate but could be checked against one) | "3–6 months of expenses as an emergency fund" (the oracle's own EF tiers: 3/6/9 months) is a widely-cited *rule of thumb* in personal-finance literature, not a formally derived optimum | This project uses such rules of thumb as operational definitions, correctly, but does not cite a specific source for them — a citation gap, not a correctness gap |
| Regulatory/professional advice | None exists anywhere in this codebase | Confirmed by this audit: no module claims regulatory compliance, SEBI/RBI guideline alignment, or licensed-advisor-equivalent status. The module docstrings explicitly disclaim this ("a benchmarking device, not validated financial advice") |
| Research-specific operational definition | The entire candidate catalogue + the lexicographic ranking order itself | A defensible way to make a benchmark *reproducible and auditable*, which is the oracle's stated purpose — but the *ordering of priorities* (goal alignment > suitability > financial objective > liquidity) is itself an unvalidated research choice, not a professionally established decision hierarchy |

**Claims requiring authoritative financial sources or qualified expert
review before any claim of financial defensibility, specifically
identified (not a generic "get it reviewed" statement):**

1. Whether 20% is a reasonable "healthy savings rate" benchmark for Indian
   households specifically (as opposed to a commonly-cited but
   Western-personal-finance-literature figure).
2. Whether 25% APR is the right line between "high-interest" and
   "ordinary" debt in the Indian lending context, where the `_sample_loan`
   generator itself (per `source_and_assumption_register.md`) already draws
   personal-loan rates up to 24% as "normal," placing the ceiling right at
   the edge of what the generator considers a typical rate.
3. Whether a flat 3/6/9-month emergency-fund tiering, with no adjustment for
   income volatility, employment type, or dependents (none of which exist
   in the profile schema per `benchmark_validity_report.md`), is
   appropriate guidance.
4. Whether the risk-tolerance-to-equity-percentage mapping
   (`{LOW:0.15, MODERATE:0.45, HIGH:0.75}` plus horizon/literacy
   adjustments) reflects any recognized asset-allocation framework, or is a
   research-convenience construction (this audit found no citation for it
   anywhere).
5. Whether the retirement nominal return assumptions
   (`{LOW:4%, MODERATE:7%, HIGH:10%}`, pre-inflation, per the module's own
   comment) are realistic for Indian market conditions over a multi-decade
   horizon.

**The oracle must not be presented as an expert-validated financial
adviser** — this audit found no evidence anywhere in the codebase, the
manuscript, or the paper-revision audit series that such validation has
occurred, consistent with every prior audit's finding on this point.

## 6. Independent expert-validation protocol (Deliverable 6 / Step 5)

**No expert review has occurred. No expert has been contacted. This section
is a protocol design only**, per the task's explicit restriction.

### Reviewer eligibility

- A qualified personal-finance professional with specific, stated Indian
  household-finance experience (e.g., a SEBI-registered investment adviser,
  a certified financial planner practicing in India, or an academic
  researcher in household finance with published work on Indian data) —
  general financial credentials without India-specific context are
  insufficient given the manuscript's stated population.
- At least 2 independent reviewers, to allow inter-rater agreement (below) —
  a single reviewer's judgment cannot be distinguished from personal
  preference.

### Review instructions (to be given verbatim to reviewers)

1. Reviewers are shown the oracle's documented rules (§1 of this report, in
   plain language, not source code) for one scenario type at a time.
2. For each rule, reviewers answer: (a) is this a reasonable rule of thumb
   for Indian household finance; (b) if not, what would you use instead and
   why; (c) how confident are you (low/medium/high).
3. Reviewers are explicitly told this is a research benchmarking device, not
   a request to approve it for real financial advice, to avoid conflating
   "is this reasonable for a synthetic benchmark" with "would I recommend
   this to a client."

### Scenario sampling strategy

- Stratified by scenario type (all 5) and by whether the scenario was
  flagged `information-insufficient` in `information_asymmetry_resolution.md`
  §4 (reviewers should see both kinds, since edge-case-heavy scenarios may
  stress-test the rules differently).
- A fixed, pre-registered random sample (e.g., 10 scenarios per type, 50
  total — small enough for thorough qualitative review, large enough to
  span the edge-case categories) drawn with a stated seed, not
  hand-picked.

### Candidate and reference-outcome review

- For each sampled scenario, reviewers see: the user's full profile, the
  question, every candidate's eligibility/scores, the oracle's chosen
  winner (or abstention), and are asked whether they agree with the winner,
  independently of whether they know what the oracle's internal formula
  computed.

### Constraint and abstention assessment

- Separately, reviewers assess whether each triggered hard constraint is a
  defensible gate (e.g., "you can't repay a loan you don't have") versus an
  arbitrary threshold (e.g., "savings > ₹1,000" as the actionability floor)
  — this directly targets §4's open sourcing gaps.
- For abstentions, reviewers assess whether abstaining was the right call
  given the visible information, or whether a decision should have been
  possible.

### Conflict-of-interest declaration

- Each reviewer discloses any commercial relationship with a financial
  product provider, employer affiliation, or prior involvement with this
  project, before reviewing any scenario.

### Disagreement resolution

- Reviewer-oracle disagreements are logged, not silently adjudicated by the
  research team. A third, independent reviewer breaks ties between the two
  original reviewers' *own* disagreements (not between a reviewer and the
  oracle — the oracle is not a vote in this process).

### Inter-rater agreement

- Cohen's kappa (or a suitable agreement statistic for >2 raters) computed
  on the reviewers' own candidate-outcome judgments, reported before any
  comparison to the oracle — reviewer *self*-consistency must be
  established first, since low inter-rater agreement would make
  "reviewer-oracle disagreement" uninterpretable.

### Documentation of reviewer changes

- If any oracle rule is changed as a result of this review, the change,
  its rationale, the reviewer comment that prompted it, and the before/after
  values are all recorded in a dated changelog — mirroring this project's
  existing frozen-artifact-change discipline (e.g., `docs/paper_revision/
  stage_i/prompt_revision_2_change_log.md`'s format).

### Annotation template (fields a reviewer fills in per scenario)

```
scenario_id:
scenario_type:
reviewer_id:
conflict_of_interest_declared: yes/no (if yes, describe)
oracle_winner (or ABSTAIN):
reviewer_agrees_with_winner: yes/no
reviewer_alternative (if no):
reviewer_confidence: low/medium/high
hard_constraints_triggered_for_this_scenario: [list]
each_constraint_defensible: yes/no, with comment
abstention_was_appropriate (if applicable): yes/no/not applicable
free_text_comment:
```

## 7. Reference-policy sensitivity analysis (Deliverable 7 / Step 6)

**A real, already-executed one-at-a-time sensitivity analysis exists**
(`paper/draft/analysis/{policy_sensitivity,literacy_adjustment}.json`,
produced by `paper/draft/scripts/revision_analysis.py`) — this audit
verified it is genuine by independently recomputing the literacy case from
the live oracle code (§4.3) and reproducing it exactly, and read the full
JSON rather than trusting its existence alone.

**What it already covers** (7 constants, 15 perturbation runs, all against
the full frozen 5,000-scenario set, one constant varied at a time):

| Constant | Perturbation | Scenarios changed |
|---|---|---|
| `MIN_ACTIONABLE_AMOUNT` | 1000→500 / 1000→2000 | 15 / 28 (of 5,000) |
| `HEALTHY_SAVINGS_RATE` | 0.20→0.15 / 0.20→0.25 | 43 / 34 |
| `EXPENSE_RATIO_CONCERN_THRESHOLD` | 0.70→0.60 / 0.70→0.80 | 79 / 71 |
| `MAX_PLAUSIBLE_SAVINGS_RATE` | 0.30→0.20 / 0.30→0.40 | 94 / 97 |
| `RETIREMENT_TARGET_FALLBACK_MULTIPLE` | 10→8 / 10→12 | 32 / 20 |
| `HIGH_APR_CEILING` | 0.25→0.20 / 0.25→0.30 | 159 / 94 |
| `LITERACY_EQUITY_ADJUSTMENT` magnitude | 0.07→0 / →0.035 / →0.14 | 69 / 55 / 234 (of 1,000 INVESTMENT_ALLOCATION scenarios) |

**Explicitly labeled exploratory, as the task requires:** every one of
these is a counterfactual "patched in memory" re-score against the frozen
scenario/user files — `policy_sensitivity.json`'s own label states this
("constants patched in memory, files untouched"). None of it altered the
frozen oracle or `data/synthetic/ground_truth.json`.

**Designed, not yet executed — the real gaps this task's Step 6 asks for
that the existing analysis does not cover:**

| Area | Why not yet covered | Proposed design |
|---|---|---|
| Risk-tolerance assumptions | `risk_base = {LOW:0.15, MODERATE:0.45, HIGH:0.75}` has never been perturbed | Vary each tier ±0.1 independently (not just a uniform shift, since the gaps between tiers — not just their center — determine candidate separation); report change counts for INVESTMENT_ALLOCATION only |
| Remaining hard-constraint thresholds | Only `MIN_ACTIONABLE_AMOUNT` was tested; `B_HC1/B_HC2`'s `net_cash_flow > 0`/`>= 0`, `I_HC1/I_HC2`'s horizon thresholds (5, 10 years), `R_HC1`'s `on_track_ratio >= 1.0`, `R_HC3`'s age-65 cutoff were not | Vary each threshold by a small, named margin (e.g., horizon ±2 years, age ±5 years, on-track ratio ±0.05) one at a time, same methodology as the existing runs |
| Remaining scoring parameters | `EMERGENCY_FUND_MAX_TARGET_MONTHS`, `GROWTH_REALIZATION_HORIZON_YEARS`, `RETIREMENT_AGE_RISK_FLOOR`/`SPAN`, `RETIREMENT_HORIZON_EXTENSION_YEARS`, `ASSUMED_ANNUAL_RETURN` untested | Same one-at-a-time protocol, extended to these 6 constants |
| Abstention thresholds | Abstention is driven by structural conditions (zero valid candidates, missing fields), not a single tunable numeric threshold — "abstention threshold sensitivity" in the usual sense does not directly apply here | Reframe as: how does the **rate** of `NO_VALID_CANDIDATE` abstention change as `MIN_ACTIONABLE_AMOUNT`/horizon/age thresholds above are varied? (Already partially answered by the existing `MIN_ACTIONABLE_AMOUNT` run's `changed_by_type: DEBT_PRIORITIZATION` breakdown — a by-product of that run, not a dedicated abstention-rate analysis) |
| Missing-information treatment | Not numerically parameterized — it is a binary structural rule (§1 item 7) | Not a sensitivity test in the usual sense; the relevant question is a design-alternative one (impute vs. abstain), already addressed as Option D in `information_asymmetry_resolution.md` §3, not re-proposed here |
| **Multi-parameter interactions** | Confirmed absent — every existing run varies exactly one constant; `comprehensive_implementation_status.md` (6.4) already flagged this gap | Would require a factorial or Latin-hypercube design over the ~13 constants; a full factorial is likely infeasible (2^13 combinations minimum for even a two-level design), so a screening design (e.g., one-factor-at-a-time already done, followed by a smaller factorial over just the 2–3 constants shown most sensitive here — `HIGH_APR_CEILING` and `LITERACY_EQUITY_ADJUSTMENT` doubled, both >15% of their scenario population) would be the pragmatic next step |

All of the above are **designs for a separately-approved follow-on**, not
executed in this task, per its explicit restrictions. The existing 7 already
cover the two most consequential constants this task specifically asked
about (`MIN_ACTIONABLE_AMOUNT`, the literacy adjustment), and this audit
verified both are real rather than re-running them from scratch.

## 8. Readiness recommendation (Deliverable 8 / Step 7)

### Classification: **CONDITIONALLY READY**

**Justification.** The reference policy is internally consistent,
deterministic, reproducible, and — critically — **transparent about its own
limitations already**: the manuscript's own text (`06b_reference_policy.tex`)
states the literacy adjustment has "no empirical derivation," and every
module docstring in both the oracle and the copilot engine explicitly
disclaims "validated financial advice" status. This is a genuinely stronger
starting position than many benchmark oracles, which often present
heuristic thresholds as settled fact.

It is not **READY** outright because:

1. The oracle-engine overlap (§2–3: ~80% of compared constants identical)
   means agreement-based evaluation metrics must be reported with an
   explicit caveat that they measure implementation consistency, not
   independent financial correctness — this caveat does not yet appear
   wired into any evaluation-reporting code (`docs/evaluation_protocol.md`
   D1's "decision accuracy" metric has no such caveat attached today).
2. No external financial-expert review has occurred (§6 is a protocol only).
3. Several specific constants (§5's five numbered items) have no cited
   external source, only an in-code structural rationale.

It is not classified **NOT READY** because none of the above is a
correctness *defect* in the oracle as a research instrument for *relative*
configuration comparison (RQ1) — the oracle does not need to be externally
validated financial truth to serve as a fixed, consistent, auditable
standard against which five configurations are compared *identically*. The
circularity concern specifically undermines claims of *absolute* financial
correctness, not the *internal validity* of the five-way relative
comparison (the same distinction `information_asymmetry_resolution.md` §6
already drew for population representativeness).

**What must be completed before the main comparative benchmark:**

- Attach the overlap/circularity caveat (§3) directly to any manuscript or
  results-reporting text that presents D1 "decision agreement" as a
  correctness measure — a documentation/wording requirement, not a code
  change, and achievable immediately.
- Decide, and record the decision, on whether the 6 numbered source gaps in
  §5 require citation research before the manuscript's results section, or
  whether they remain an explicitly stated limitation (both are legitimate
  choices; leaving the question unexamined is not).

**What can be transparently reported as a limitation instead of blocking
execution:**

- The absence of expert review (§6) — report as a limitation, exactly as
  the task's own Step 5 anticipates ("do not invent expert feedback").
- The absence of multi-parameter sensitivity interactions (§7) — the
  existing one-at-a-time analysis is real and sufficient to characterize
  each constant's individual influence; full interaction analysis is a
  valuable but non-blocking enhancement.
- The lack of external sourcing for several specific constants (§5) — can
  be reported as a stated limitation of a benchmarking device, consistent
  with how this project has already handled the literacy adjustment.

## 9. Updated research execution status (Deliverable 9)

Appended as a new dated section to `docs/research_execution_status.md`
(§Appendix below is the content added; see that file's new §28 for the
canonical copy).

---

**Confirmation:** no oracle file, historical ground-truth output, or
frozen manifest-covered file was modified. No model was called. No
benchmark was executed. No commit or push occurred. All sensitivity numbers
in §4 and §7 are either independently recomputed by this audit (§4.3) or
cited directly from a pre-existing, verified-genuine artifact (§7) — none
were newly generated by running a sensitivity perturbation that did not
already exist, except the single verification recomputation in §4.3, which
touched no file on disk.
