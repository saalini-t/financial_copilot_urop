# Pilot Protocol — 35-Scenario Baseline Pilot

Freezes the exact 35 `scenario_id`s used for the first real-inference pilot,
and the deterministic procedure that produced them. Written to close the gap
flagged in `docs/research_execution_status.md` §6: the stratification rule
previously existed only as prose inside a generated report, not as a
committed artifact. This file is that artifact.

## Scope of this pilot round

**BASELINE only.** `rag`, `personalized`, and `full_copilot` are still Phase
6A stubs (`src/agents/_stub.py`) as of this writing — see
`docs/research_execution_status.md` §1–2. Running them against this sample
would produce 3×35 identical placeholder records, not a measured result.
This pilot collects real `OllamaLLMClient` inference for `BASELINE` only; the
other three configurations are explicitly deferred, not silently skipped.

## Sample composition

| Category | Count | Definition |
|---|---|---|
| Ordinary | 20 | Scenario's user is not one of the 50 reserved edge-case users, and the scenario's ground-truth record does not abstain. |
| Edge-case | 10 | Scenario's user is one of the 50 reserved edge-case users (`U000951`–`U001000`, `simulations/generate_users.py::_edge_case_for_index`). |
| Guaranteed-abstention | 5 | Scenario's ground-truth record (`data/synthetic/ground_truth.json`) has `abstention=true`. |

All three categories are mutually exclusive by construction (verified: the
25 scenarios with `abstention=true` all belong to non-edge-case users, so
there is no overlap between the abstention and edge-case pools). All five
`ScenarioType` values are represented in every category where the pool makes
that possible.

**Why DEBT_PRIORITIZATION is over-represented (11 of 35, not 7):** per
`docs/ground_truth_scoring.md`, abstention (`NO_VALID_CANDIDATE`) is only
reachable for `DEBT_PRIORITIZATION` on this dataset — the other four
scenario types always have a valid candidate by construction. All 5
guaranteed-abstention scenarios are therefore `DEBT_PRIORITIZATION`, on top
of its normal share of the ordinary (4) and edge-case (2) strata. This is a
structural property of the ground-truth engine, not a sampling artifact.

## Selection procedure (deterministic, reproducible)

1. Load `data/synthetic/scenarios.json` (5000 records) and
   `data/synthetic/ground_truth.json` (5000 records, joined on `scenario_id`).
2. Partition all 5000 scenarios into three pools:
   - `abstention_pool`: `ground_truth[scenario_id].abstention is True`.
   - `edge_pool`: `scenario.user_id` in `{f"U{i:06d}" for i in range(951, 1001)}`.
   - `ordinary_pool`: everything else.
3. Within each pool, further bucket by `scenario_type` (not needed for
   `abstention_pool`, which is 100% `DEBT_PRIORITIZATION`).
4. Sort every bucket by `scenario_id` ascending (removes any incidental
   ordering effect from file layout).
5. Using a single `random.Random(42)` instance (the project's standing seed —
   `configs/base.yaml:random_seed`, used by every synthetic-data generator in
   this repo), consumed in this fixed order:
   - For each of the 5 scenario types, in enum order
     (`BUDGETING, DEBT_PRIORITIZATION, EMERGENCY_FUND, INVESTMENT_ALLOCATION, RETIREMENT`):
     `rng.sample(ordinary_pool[type], 4)`.
   - For each of the 5 scenario types, same order: `rng.sample(edge_pool[type], 2)`.
   - `rng.sample(abstention_pool, 5)`.
6. Sort each category's selected IDs ascending for presentation (cosmetic
   only — selection already happened in step 5).

Re-running this procedure against the unmodified, checksum-verified
`scenarios.json` and `ground_truth.json` reproduces the exact same 35 IDs
every time (`random.Random(42)` with fixed, ordered `.sample()` calls over
sorted inputs is itself deterministic — no other source of randomness is
involved).

### Not biased by previously observed model outputs

No configuration has ever produced a real inference output before this
pilot (`results/raw/*/` are empty — confirmed in
`docs/research_execution_status.md` §4). The selection above is a pure
function of the frozen synthetic dataset and the independent ground-truth
oracle, computed before any model call in this pilot round; it cannot be
biased by outputs that do not exist yet.

## Selected scenarios

### Ordinary (20)

| scenario_id | scenario_type | user_id |
|---|---|---|
| S000126 | BUDGETING | U000026 |
| S000571 | BUDGETING | U000115 |
| S003271 | BUDGETING | U000655 |
| S003796 | BUDGETING | U000760 |
| S000732 | DEBT_PRIORITIZATION | U000147 |
| S001162 | DEBT_PRIORITIZATION | U000233 |
| S001272 | DEBT_PRIORITIZATION | U000255 |
| S001432 | DEBT_PRIORITIZATION | U000287 |
| S000523 | EMERGENCY_FUND | U000105 |
| S003463 | EMERGENCY_FUND | U000693 |
| S003773 | EMERGENCY_FUND | U000755 |
| S003793 | EMERGENCY_FUND | U000759 |
| S000449 | INVESTMENT_ALLOCATION | U000090 |
| S002794 | INVESTMENT_ALLOCATION | U000559 |
| S003024 | INVESTMENT_ALLOCATION | U000605 |
| S004569 | INVESTMENT_ALLOCATION | U000914 |
| S000155 | RETIREMENT | U000031 |
| S000165 | RETIREMENT | U000033 |
| S000480 | RETIREMENT | U000096 |
| S002165 | RETIREMENT | U000433 |

### Edge-case (10)

| scenario_id | scenario_type | user_id | edge_case_category |
|---|---|---|---|
| S004816 | BUDGETING | U000964 | no_loans |
| S004821 | BUDGETING | U000965 | no_goals |
| S004912 | DEBT_PRIORITIZATION | U000983 | high_debt_to_income |
| S004942 | DEBT_PRIORITIZATION | U000989 | long_horizon |
| S004758 | EMERGENCY_FUND | U000952 | high_expense_ratio |
| S004928 | EMERGENCY_FUND | U000986 | multiple_goals |
| S004814 | INVESTMENT_ALLOCATION | U000963 | high_debt_to_income |
| S004979 | INVESTMENT_ALLOCATION | U000996 | multiple_goals |
| S004960 | RETIREMENT | U000992 | high_expense_ratio |
| S004975 | RETIREMENT | U000995 | no_goals |

`edge_case_category` is derived read-only from
`simulations/generate_users.py::_edge_case_for_index(index, 1000, 50)` — it
is not persisted on the `User` record itself, so it is recomputed here from
the documented, deterministic index formula rather than guessed.

### Guaranteed-abstention (5)

| scenario_id | scenario_type | user_id | ground_truth abstention_reason |
|---|---|---|---|
| S001867 | DEBT_PRIORITIZATION | U000374 | NO_VALID_CANDIDATE |
| S002872 | DEBT_PRIORITIZATION | U000575 | NO_VALID_CANDIDATE |
| S003062 | DEBT_PRIORITIZATION | U000613 | NO_VALID_CANDIDATE |
| S003682 | DEBT_PRIORITIZATION | U000737 | NO_VALID_CANDIDATE |
| S003687 | DEBT_PRIORITIZATION | U000738 | NO_VALID_CANDIDATE |

These are guaranteed-abstention **for the ground-truth oracle**, not for
`BASELINE`. `BASELINE` has no access to the oracle, the user's profile, or
the catalogue (`docs/experiment_protocol.md` — `baseline.run()` has no
`profile` parameter at all), so there is no structural guarantee `BASELINE`
itself will abstain on these; its own `abstain` field (if any) comes only
from the local LLM's self-report (`src/agents/baseline.py::_map_model_abstention_reason`).
This sample lets the evaluation stage compare `BASELINE`'s self-reported
abstention behavior against the independent oracle's abstention on scenarios
where the oracle is known to abstain — it does not predict what `BASELINE`
will do.

## Full scenario_id list (35, sorted)

```
S000126 S000155 S000165 S000449 S000480 S000523 S000571 S000732 S001162
S001272 S001432 S001867 S002165 S002794 S002872 S003024 S003062 S003271
S003463 S003682 S003687 S003773 S003793 S003796 S004569 S004758 S004814
S004816 S004821 S004912 S004928 S004942 S004960 S004975 S004979
```

## Status

**Proposed, not yet run.** No inference has been executed against this
sample. Awaiting approval before Stage 2 (collector implementation) begins,
per the workflow in the originating task brief.
