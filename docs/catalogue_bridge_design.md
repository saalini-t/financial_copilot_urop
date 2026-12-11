# Catalogue Bridge Design (Stage A)

Companion to `docs/full_copilot_implementation_spec.md` §2-§3 and
`docs/implementation_completion_gap_analysis.md` §3 (L4) / §14 (Stage A).
Records the design and implementation of the evaluation-only adapter
between the copilot's own candidate catalogue and the frozen oracle's
candidate catalogue, per the user's explicit Stage A, Decision 1.

## 1. The two catalogue systems

The repository has always contained two separate, non-interchangeable
candidate catalogues, each belonging to a different system:

| | `src/models/candidate.py` | `src/decision/candidate_catalogue.py` |
|---|---|---|
| Belongs to | The copilot (this project's own system under development) | The frozen reference-policy oracle (ground-truth engine) |
| ID style | lowercase snake_case (e.g. `increase_monthly_savings`) | uppercase (e.g. `INCREASE_SAVINGS`) |
| Candidates per scenario type | 4-5 | varies, independently designed |
| Used by | Nothing yet at inference time (Stages B+ will generate against it) | `src/decision/`'s own scoring/ranking, used only to build frozen `ground_truth.json` -- never called by any agent |
| Frozen? | No -- this is the copilot's own schema, open to extension in later stages | Yes -- part of the frozen reference-policy engine, never modified |

These are not duplicates of the same idea with a naming inconsistency --
they were independently designed for two different purposes (the oracle's
catalogue exists to produce ground truth; the copilot's catalogue exists to
be the action space a future candidate-generation module will search). The
candidate sets diverge: of the copilot's 23 total candidate_ids across 5
scenario types, only 17 have a defensible 1:1 counterpart in the oracle's
catalogue (see §3).

## 2. Why they remain independent

Per the user's Stage A, Decision 1: the copilot's inference pipeline must
never import, call, or depend on the oracle's catalogue, scoring, ranking,
or outputs. This is an architectural requirement, not a convenience --
without it, the copilot's decisions would be partially derived from the
same ground-truth engine used to score it, making any D1 correctness metric
circular. Documented financial assumptions and conceptual design patterns
from the oracle's rule logic may inform how the copilot's own candidates
and scoring are designed in later stages; the oracle's *executable code*
and *catalogue* may not be imported or called.

Enforced by:
- `tests/test_decision_engine_contracts.py::test_no_oracle_import_anywhere_in_decision_engine`
  -- parses every file under `src/decision_engine/` with `ast` and asserts
  no `import src.decision` / `from src.decision import ...` statement
  exists.
- `tests/test_candidate_bridge.py::test_no_inference_path_module_imports_the_bridge`
  -- parses every file under `src/agents/` and `src/decision_engine/` and
  asserts none imports `src.evaluation.candidate_bridge`.

## 3. The evaluation-only bridge

`src/evaluation/candidate_bridge.py` implements a strictly evaluation-side
adapter: given a `(scenario_type, copilot_candidate_id)` pair, it returns
the oracle candidate_id it corresponds to, if any, for use when scoring a
completed copilot decision against the frozen ground truth -- never for
producing that decision in the first place.

**Design properties (all satisfied, per Decision 1's explicit requirements):**
- **Outside the inference path.** Lives under `src/evaluation/`, not
  `src/decision_engine/` or `src/agents/`. No inference-path module imports
  it (tested, §2).
- **Never called by the copilot to generate a decision.** `bridge()` takes
  an already-selected `copilot_candidate_id` as input; it cannot be used to
  pick one.
- **Never exposes the oracle's decisions or scores to the copilot.** It
  reads only the oracle's candidate_id *strings* (static catalogue data,
  not behavior) to build a static lookup table at module-definition time --
  it never calls any function in `src/decision/`, never reads
  `ground_truth.json`, and never returns a score or a ranking.
- **Explicit mapping of supported semantics.** Every mapped entry is a
  deliberate, hand-reviewed judgment call that the two candidate_ids
  represent the same financial action (see the full table in §3.1).
- **Explicit handling of unmapped decisions -- no silent coercion.**
  `bridge()` returns `BridgeMappingStatus.UNMAPPED` with
  `oracle_candidate_id=None` for any `copilot_candidate_id` not present in
  the table; it never raises, and it never guesses a "closest" match.
- **Deterministic.** `bridge()` is a pure dict lookup: no I/O, no
  randomness, no network calls. Same input always returns the same
  `BridgeResult`.
- **Independently tested.** `tests/test_candidate_bridge.py` (8 tests):
  a known mapped lookup, a known unmapped lookup, an unknown/malformed
  candidate_id (still UNMAPPED, not an exception), determinism across
  repeated calls, every table entry validated against the live catalogue
  (catches typos/staleness), `coverage_summary()`'s counts validated
  against the live catalogue, a fixed-count regression check (17
  mapped / 6 unmapped, so a silent undocumented change to the table is
  caught by CI), and the no-inference-side-caller isolation test.
- **Preserves both original outputs; produces a comparison representation
  only for evaluation.** `BridgeResult` carries both `copilot_candidate_id`
  and `oracle_candidate_id` side by side and is never written back into a
  `CopilotDecisionArtifact` or fed back into any inference-path object --
  it is read-only evaluation output.
- **Does not modify the frozen reference-policy engine, oracle catalogue,
  frozen ground-truth data, or official BASELINE raw outputs.** No file
  under `src/decision/`, `data/`, or `results/raw/baseline/` was touched
  while building this module (verified by `git status` / checksum, Stage A
  final report).

### 3.1 The mapping table

| Scenario type | Copilot candidate_id | Oracle candidate_id | Status | Why |
|---|---|---|---|---|
| BUDGETING | `maintain_current_budget` | `MAINTAIN_CURRENT_SAVINGS` | mapped | Both mean "no change to current budget/savings behavior" |
| BUDGETING | `reduce_discretionary_spending` | `REDUCE_EXPENSES_FIRST` | mapped | Both mean "cut spending before anything else" |
| BUDGETING | `increase_monthly_savings` | `INCREASE_SAVINGS` | mapped | Direct equivalent |
| BUDGETING | `reduce_savings_target` | -- | **unmapped** | The oracle's catalogue has no "lower your savings goal" action for this scenario type -- asserting an equivalence here would be a guess, not a mapping |
| DEBT_PRIORITIZATION | `repay_high_interest_debt` | `REPAY_LOAN` | mapped | Oracle's catalogue does not distinguish high/low-interest repayment as separate actions; both copilot candidates map to the oracle's one generic repayment action (documented many-to-one, not a 1:1 claim) |
| DEBT_PRIORITIZATION | `repay_low_interest_debt` | `REPAY_LOAN` | mapped | See above |
| DEBT_PRIORITIZATION | `split_between_debt_and_savings` | `SPLIT_DEBT_AND_INVESTMENT` | mapped | Direct equivalent (oracle's "investment" here is the oracle's own umbrella term for non-debt allocation) |
| DEBT_PRIORITIZATION | `invest_surplus` | `INVEST` | mapped | Direct equivalent |
| DEBT_PRIORITIZATION | `maintain_cash` | -- | **unmapped** | No "hold as cash, do neither" action exists in the oracle's catalogue for this scenario type |
| EMERGENCY_FUND | `build_to_3_months` | `BUILD_TO_3_MONTHS` | mapped | Direct equivalent |
| EMERGENCY_FUND | `build_to_6_months` | `BUILD_TO_6_MONTHS` | mapped | Direct equivalent |
| EMERGENCY_FUND | `maintain_current_level` | `MAINTAIN_CURRENT` | mapped | Direct equivalent |
| EMERGENCY_FUND | `increase_monthly_contribution` | -- | **unmapped** | This is a rate-of-contribution target, a different dimension from the oracle's catalogue, which expresses targets as fund-coverage months -- mapping it onto any of the three oracle actions above would conflate "how fast you save" with "how much you're saving toward," so it is left unmapped rather than forced |
| INVESTMENT_ALLOCATION | `conservative_allocation` | `CONSERVATIVE` | mapped | Direct equivalent |
| INVESTMENT_ALLOCATION | `moderate_allocation` | `MODERATE` | mapped | Direct equivalent |
| INVESTMENT_ALLOCATION | `growth_allocation` | `GROWTH` | mapped | Direct equivalent |
| INVESTMENT_ALLOCATION | `preserve_liquidity` | -- | **unmapped** | Ambiguous against `CONSERVATIVE` -- "preserve liquidity" and "conservative allocation" are related but not identical concepts (liquidity preference vs. risk-tolerance level), and treating them as the same would overstate what the mapping can support |
| INVESTMENT_ALLOCATION | `debt_first` | -- | **unmapped** | Belongs conceptually to debt-prioritization logic, not this scenario type's oracle catalogue -- no corresponding action exists here |
| RETIREMENT | `increase_retirement_contribution` | `INCREASE_RETIREMENT_SAVING` | mapped | Direct equivalent |
| RETIREMENT | `maintain_contribution` | `ON_TRACK` | mapped | Both mean "current trajectory is adequate, no change needed" |
| RETIREMENT | `delay_retirement` | `EXTEND_RETIREMENT_HORIZON` | mapped | Direct equivalent |
| RETIREMENT | `reduce_retirement_target` | `REDUCE_RETIREMENT_SPENDING_TARGET` | mapped | Direct equivalent |
| RETIREMENT | `increase_current_savings` | -- | **unmapped** | Overlaps ambiguously with `increase_retirement_contribution` -- both describe saving more, but at different possible scopes (general savings vs. retirement-specific contribution); left unmapped pending a catalogue-design review rather than resolved by assumption |

**Totals: 17 of 23 copilot candidate_ids mapped (73.9%); 6 left explicitly
unmapped**, verified live via `coverage_summary()`:

```
BUDGETING:              3 mapped / 1 unmapped (reduce_savings_target)
DEBT_PRIORITIZATION:    4 mapped / 1 unmapped (maintain_cash)
EMERGENCY_FUND:         3 mapped / 1 unmapped (increase_monthly_contribution)
INVESTMENT_ALLOCATION:  3 mapped / 2 unmapped (preserve_liquidity, debt_first)
RETIREMENT:             4 mapped / 1 unmapped (increase_current_savings)
```

## 4. Isolation guarantees (summary)

1. No file under `src/decision_engine/` or `src/agents/` imports
   `src.evaluation.candidate_bridge` or anything under `src/decision/`.
2. `bridge()` and `coverage_summary()` are pure functions: no file I/O
   beyond importing `src.models.candidate.CANDIDATE_CATALOGUE` (data, not
   the oracle), no network calls, no randomness.
3. `BridgeResult` is never constructed inside `src/decision_engine/` and
   never appears as a field on `CopilotDecisionArtifact`
   (`src/decision_engine/contracts.py`) -- it exists only as a return value
   evaluation code may call and read after a decision has already been
   produced.

## 5. Tests

`tests/test_candidate_bridge.py` (8 tests, all passing):
`test_known_mapped_candidate`, `test_known_unmapped_candidate_is_explicit_not_a_guess`,
`test_unknown_candidate_id_is_unmapped_not_an_exception`,
`test_bridge_is_deterministic_across_repeated_calls`,
`test_every_mapping_table_entry_is_a_real_catalogue_id`,
`test_coverage_summary_matches_catalogue_counts_exactly`,
`test_coverage_summary_reports_six_total_unmapped_candidates`,
`test_no_inference_path_module_imports_the_bridge`.

## 6. Limitations

- The mapping table is a documented judgment call, not a derived or
  verified semantic equivalence -- each row's "why" in §3.1 is the
  reasoning offered for audit, not a proof. A reviewer may disagree with a
  specific mapping; the table is designed to make disagreement possible to
  localize to one row, not to make the mappings unquestionable.
- `DEBT_PRIORITIZATION`'s two-to-one mapping
  (`repay_high_interest_debt`/`repay_low_interest_debt` → `REPAY_LOAN`)
  means any evaluation metric built on this bridge cannot distinguish,
  on the oracle side, which specific repayment strategy the copilot chose
  -- only that it chose "some form of repayment." This should be stated
  explicitly in any future manuscript section using this bridge for D1
  scoring of a new configuration.
- The 6 unmapped candidates mean a future D1-style metric computed through
  this bridge will have incomplete oracle-side coverage for any experiment
  where the copilot selects one of them -- those cases must be reported as
  "unmapped" in results, not dropped silently or treated as misses.
- No scoring, ranking, or decision logic depends on this bridge today --
  it exists ahead of Stage B/E specifically so that whichever module
  eventually needs oracle-comparable evaluation output has a tested,
  already-reviewed table to call, rather than building one under schedule
  pressure later.

## 7. Future bridge extensions

- If `src/models/candidate.py`'s catalogue changes (Stage B might add
  candidates), `test_every_mapping_table_entry_is_a_real_catalogue_id` and
  `test_coverage_summary_reports_six_total_unmapped_candidates` will fail
  immediately, forcing this table and this document to be updated together
  rather than drifting apart.
- Resolving any of the 6 unmapped candidates (e.g. if a future catalogue
  revision adds an oracle-side liquidity-preservation action) should be
  done as a reviewed addition to §3.1's table plus a corresponding
  CHANGE note here, not a silent edit.
- This bridge does not attempt Option 2 from
  `docs/full_copilot_implementation_spec.md` §3 (a parallel re-derived
  reference computation). If a future stage needs oracle-comparable
  coverage for the 6 unmapped candidates specifically, that would be a new,
  separate design decision, not an extension of this table.
