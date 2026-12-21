# D3 (Personalization) — Implementation Specification

## 1. Audit: where D3 is defined, and what was missing

**Definition source (authoritative, two independent copies, checked for consistency):** `docs/evaluation_protocol.md` lines 75-79, and `paper/draft/sections/09_evaluation.tex` lines 60-66. Both give the identical three sub-metrics, word for word:

1. **Preference elicitation accuracy** — profile fields correctly reflected in ranking / total profile fields tested.
2. **Suitability violation rate** — retained candidates that should have been rejected / total retained.
3. **Profile sensitivity** — decisions that change appropriately when a profile field changes / total profile perturbations.

No conflicting definition was found anywhere else (`docs/paper_revision/reviewer_comment_evidence_matrix.md`, `docs/research_execution_status.md`, `docs/implementation_completion_gap_analysis.md` all either cite or restate the same text, never a different one).

**What was missing (confirmed by inspection, not assumed):**
- `src/evaluation/__init__.py`'s own docstring said D3 "cannot be implemented... requires an audit artifact no current agent configuration produces" — **stale**: `src/decision_engine/` (Stage B) already produces `CandidateEvaluation` lists and audit records with everything D3 needs; this docstring predates that work and was never updated.
- No file anywhere in `src/evaluation/` computed any of the three sub-metrics. `grep -rn "preference_elicitation\|suitability_violation\|profile_sensitivity" src/` returned nothing before this change.
- `src/decision_engine/contracts.py::CopilotCandidateContext.relevant_profile_fields` — a field explicitly documented as "which profile fields this candidate's scoring actually reads" — was declared but **never populated anywhere** (`grep -rn "relevant_profile_fields" src/` found only its own declaration). This field was clearly intended to be D3's ground-truth source and is not usable as one yet.

## 2. Ambiguities found, and how each is resolved

### Ambiguity 1 — what counts as "correctly reflected in ranking" / ground truth for field relevance

Since `relevant_profile_fields` is unpopulated, there is no existing ground-truth table saying which `User` field each candidate's score is supposed to depend on. Two options were considered:

- **(a) Derive relevance from `score_candidates`'s own runtime behavior** (e.g., perturb every field, see what moves). Rejected: checking the scorer's behavior against a "ground truth" derived from the same scorer's behavior is circular — it can never fail, so it measures nothing.
- **(b) Declare relevance independently, by reading every `_score_*` formula and the tool functions it calls, then verify that declaration empirically against the real `score_candidates` output.** Adopted. This is the same relationship D2's faithfulness checks already have to the audit record: an independently stated expectation, checked against real system behavior, able to catch both a regression (scoring silently drops a dependency) and an omission (a field that should matter, by the formulas' own design, but currently doesn't).

**Granularity decision, also flagged explicitly:** relevance is declared **per scenario type** (the union of fields any of that scenario's candidates reads), not per individual candidate. A per-candidate table would be about 5x larger (23 candidates across 5 scenario types) and more precise, but harder to keep in sync with `scoring.py` as it changes, for a research-stage metric. This implementation's `SCENARIO_RELEVANT_FIELDS` table (in `src/evaluation/personalization.py`) is the resulting declaration, with its derivation traced candidate-by-candidate in §4 below so a future stage can tighten it to per-candidate granularity without re-deriving from scratch.

### Ambiguity 2 — the suitability-violation threshold

`suitability_score`'s own documented scale (`src/models/candidate.py`: "1 = fully suitable / lowest risk") gives no stated pass/fail cutoff anywhere in the protocol or manuscript for what counts as "should have been rejected." Checking a retained candidate against `src/decision_engine/hard_constraints.py`'s own predicates would be circular for the same reason as Ambiguity 1 — `apply_hard_constraints` already guarantees a retained (`feasible=True`) candidate violates none of its own rules by construction, so that comparison would always report zero violations regardless of the system's actual behavior.

**Resolution:** `suitability_score` is computed by a *different* mechanism (`scoring.py`'s continuous formulas) than the one that sets `feasible` (`hard_constraints.py`'s binary predicates) — so comparing a retained candidate's `suitability_score` against a fixed threshold is not circular: a candidate can pass every hard constraint yet still carry a high-risk `suitability_score` (e.g. `growth_allocation`'s `suitability = equity * pressure` can be high even when the binding horizon/risk-tolerance gate is satisfied). This implementation sets the threshold at **0.5**, the scale's own documented midpoint ("more unsuitable than suitable"), as an explicit, named constant (`SUITABILITY_VIOLATION_THRESHOLD`) — flagged here as this implementation's own choice, not a value recovered from an existing specification. **This is the one point in this task genuinely requiring a judgment call beyond what the repository already states; it is reported, not hidden, per the task's instruction not to silently invent a definition.**

### Ambiguity 3 — "appropriately" in profile sensitivity

Resolved using the task's own Phase 1 text (the user's roadmap elaboration, consistent with the roadmap document it elaborates): a declared-relevant field changing the decision is appropriate; a declared-irrelevant field *not* changing the decision is appropriate; anything else is not. This does not require every relevant-field perturbation to flip the decision (a real financial threshold might not be crossed) — it is evaluated per realized trial, not as a universal requirement.

### Manuscript note, not an ambiguity in D3 itself

`paper/draft/sections/09_evaluation.tex` line 137 and its legend (line 155, `"unresolved" reflects personalized_lite's undocumented scope`) is stale relative to `05_architecture.tex:35`, which now defines `personalized_lite`. Noted for the manuscript-reconciliation phase; does not affect D3's definition or this implementation (manuscript edits are out of scope for this task).

## 3. Formal specification

**Unit of analysis:** a scenario (`User` × `ScenarioType`), not a scenario-type-level aggregate alone — each metric pools over whatever trials/evaluations it is given, exactly matching `src/evaluation/metrics.py`'s existing `overall_metrics`/`metrics_by_category` pattern (D1).

| Sub-metric | Numerator | Denominator | Direction |
|---|---|---|---|
| Preference elicitation accuracy | declared-relevant (scenario_type, field) trials where perturbing the field changed at least one candidate's score | declared-relevant (scenario_type, field) trials tested | higher is better |
| Suitability violation rate | retained (`feasible=True`) candidates with `suitability_score < 0.5` | retained candidates | **lower** is better |
| Profile sensitivity | trials where the winner changed iff the perturbed field was declared relevant | total profile perturbation trials | higher is better |

**Zero-denominator and missing-value treatment:** identical to the rest of the project's evaluation code (`src/evaluation/metrics.py::_rate`, `src/evaluation/faithfulness.py::_rate`) — a zero denominator reports `rate: None`, never `0` or `1`; numerator and denominator are always reported alongside the rate so a reader never sees a bare, unexplained number.

**Errors/abstentions:** `score_candidates` is a pure function of a validated `User` and never raises for a scenario type it supports (`KeyError` only for an unregistered scenario type — unreachable while `ScenarioType` has exactly the five members every scorer covers, per the function's own docstring). `rank()` can return `winner=None` (an engine-level abstention, `NO_VALID_CANDIDATE`/`UNRESOLVED_TIE`) — this is a valid trial outcome, not an error: `winner_before=None` vs `winner_after="some_id"` is itself a (relevant-field, changed) or (irrelevant-field, inappropriately-changed) outcome like any other, so no special-casing was added. There is no profile-validity failure mode inside this metric (`User` is already a validated Pydantic model by the time it reaches `score_candidates`); missing/invalid *raw* profile fields are a prerequisite step (`src/personalization/profile.py`, Stage D), out of scope here, exactly as D1/D2/D4/D5 all take an already-decided/scored record as their own starting point.

## 4. Per-candidate derivation of `SCENARIO_RELEVANT_FIELDS` (traced from `src/decision_engine/scoring.py` and `src/decision_engine/tools/*.py`)

| Scenario type | Candidate | `User` fields its score reads (via direct access or a tool function) |
|---|---|---|
| BUDGETING | `increase_monthly_savings` | `monthly_income`, `monthly_expenses` (rate, ncf); `savings`, `emergency_fund_target` (coverage) |
| BUDGETING | `maintain_current_budget` | same as above |
| BUDGETING | `reduce_discretionary_spending` | same as above |
| BUDGETING | `reduce_savings_target` | `monthly_income`, `monthly_expenses` only (suitability is a constant here) |
| DEBT_PRIORITIZATION | `repay_high_interest_debt` | `loans` (max APR), `savings` (repay_liquidity) |
| DEBT_PRIORITIZATION | `repay_low_interest_debt` | same |
| DEBT_PRIORITIZATION | `split_between_debt_and_savings` | `savings`, `emergency_fund_target` (ef_gap); `loans` (max APR) |
| DEBT_PRIORITIZATION | `maintain_cash` | `savings`, `emergency_fund_target` |
| DEBT_PRIORITIZATION | `invest_surplus` | `loans`; `savings`, `emergency_fund_target` |
| EMERGENCY_FUND | `build_to_3_months` / `build_to_6_months` | `emergency_fund_target`, `monthly_expenses` (target_months); `savings` (liquidity) |
| EMERGENCY_FUND | `maintain_current_level` | `savings`, `monthly_expenses`, `emergency_fund_target` |
| EMERGENCY_FUND | `increase_monthly_contribution` | `savings`, `monthly_expenses`, `emergency_fund_target`, `monthly_income` (rate) |
| INVESTMENT_ALLOCATION | `conservative_allocation` / `moderate_allocation` / `growth_allocation` | `risk_tolerance`, `investment_horizon_years` (ideal_equity); `savings`, `liquidity_requirements` (headroom/pressure) |
| INVESTMENT_ALLOCATION | `preserve_liquidity` | `savings`, `liquidity_requirements` |
| INVESTMENT_ALLOCATION | `debt_first` | `loans` |
| RETIREMENT | `increase_retirement_contribution` | `financial_goals`, `monthly_income`, `savings`, `risk_tolerance`, `investment_horizon_years`, `monthly_expenses` |
| RETIREMENT | `maintain_contribution` | same |
| RETIREMENT | `delay_retirement` | same, **plus `age`** (suitability only) |
| RETIREMENT | `reduce_retirement_target` | same as the first (no `age`) |
| RETIREMENT | `increase_current_savings` | same as the first (no `age`) |

`SCENARIO_RELEVANT_FIELDS[scenario_type]` is the union of each row's field set for that scenario type. `GLOBALLY_IRRELEVANT_FIELDS = {assets, liabilities, financial_literacy, user_id}` — confirmed by `grep -rn "\.assets\|\.liabilities\|\.financial_literacy\|\.user_id" src/decision_engine/` returning zero matches — are read by no scorer or tool function for any scenario type.

**One manual-derivation error the empirical test caught, as designed:** an earlier draft of this table included `monthly_expenses` in `DEBT_PRIORITIZATION`'s relevant-field set, reasoning (correctly, by inspection alone) that `ef_gap` reads `emergency_fund_months(user)` and `emergency_fund_target_months(user)`, both of which divide by `monthly_expenses`. But `ef_gap = 1 - ef_months/ef_target = 1 - (savings/expenses)/(emergency_fund_target/expenses)`, and `expenses` cancels out of that ratio algebraically — so `monthly_expenses` has **no actual effect** on any `DEBT_PRIORITIZATION` candidate's score, despite appearing in the formula. `tests/test_personalization_metrics.py::test_every_declared_relevant_field_actually_moves_some_candidates_score` failed against the real `score_candidates()` output and caught this before it shipped; the table above and the module's `SCENARIO_RELEVANT_FIELDS` were corrected to exclude it. This is exactly why the spec treats "declare independently, then verify empirically" (Ambiguity 1) as required, not optional.

## 5. Worked example

`User(age=30, monthly_income=50000, monthly_expenses=35000, savings=100000, loans=[Loan(balance=20000, interest_rate=0.15)], risk_tolerance=MODERATE, investment_horizon_years=10, emergency_fund_target=90000, liquidity_requirements=30000, ...)`, `ScenarioType.INVESTMENT_ALLOCATION`.

- **Preference elicitation trial**, field `risk_tolerance` (declared relevant): perturbing `risk_tolerance` from `MODERATE` to `HIGH` changes `ideal_equity`, which changes `goal_alignment_score` for all three allocation candidates → `changed=True` → counts as reflected.
- **Suitability check**: `growth_allocation`'s `suitability = equity(0.8) * pressure`. With `liquidity_requirements=30000` and `savings=100000`, `headroom=0.7`, `pressure=0.3` → `suitability=0.24 < 0.5` → a violation *if* `growth_allocation` is retained (`feasible=True`, which it is here — INVESTMENT_ALLOCATION has no hard-constraint module active for PERSONALIZED by `configs/personalized.yaml`, and even under FULL_COPILOT's `CP_I_HC1` rule this user qualifies: `risk_tolerance in (moderate, high)` and `horizon(10) >= 5`).
- **Sensitivity trial**, field `liabilities` (declared irrelevant): perturbing it from its base value to anything else leaves `score_candidates`'s output, and therefore `rank()`'s winner, unchanged → `appropriate=True`.

## 6. Required output fields

Every metric function returns a `dict` with at minimum `numerator`, `denominator`, `rate` (the shared `_rate()` convention), plus a metric-specific detail list (`unreflected_fields`, `violating_candidate_ids`, or `inappropriate_trials`) so a result is never just a bare number with no way to inspect what drove it — matching `src/evaluation/metrics.py`'s `violating_scenario_ids` precedent.
