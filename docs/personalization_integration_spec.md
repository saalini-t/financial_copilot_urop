# Personalization Integration Specification (Stage D)

Companion to `docs/full_copilot_implementation_spec.md` and
`docs/implementation_completion_gap_analysis.md`. Documents the
structured personalization and profile-context subsystem built in
Stage D: a reusable, deterministic, validated layer that consumes a
synthetic `User` profile and assembles a reproducible personalization
context, usable by a future decision-support component without coupling
to the oracle, retrieval, or any agent.

**This is an implementation-only stage.** Nothing in this document, or in
the code it describes, wires personalization into `src/agents/
personalized.py` or `full_copilot.py` (both remain unmodified
`build_stub_output(...)` stubs). Nothing here redefines PERSONALIZED_LITE
or changes its frozen configuration/protocol (section 10).

## 1. Architecture

```
src/personalization/
  __init__.py       -- package docstring (updated from the Phase 1 placeholder)
  profile.py          -- validate_profile(), normalize_profile(), profile_fingerprint()
  features.py           -- compute_features(): reuses src.decision_engine.tools, never reimplements
  context.py               -- ProfileFieldScope, PersonalizationContext, assemble_profile_context()
```

Nothing under `src/personalization/` imports from `src.decision` (the
oracle), `src.retrieval` (evidence), or `src.agents` (any agent) --
`tests/test_personalization_independence.py` checks this by AST, the same
pattern already used for Stages A/B/C's isolation guarantees. The one
permitted cross-package dependency is narrow and one-directional:
`features.py` imports pure arithmetic functions from
`src.decision_engine.tools.*` (not `scoring.py`/`hard_constraints.py`/
`ranking.py` -- also checked by AST) -- reusing Stage B's already-tested
formulas rather than reimplementing them a second time, per the explicit
"avoid unnecessary duplication of existing schemas" requirement. This
dependency runs *into* `decision_engine.tools` only; nothing in
`decision_engine` depends on `personalization`.

The subsystem never selects a candidate, ranks anything, enforces a hard
constraint, or calls an LLM -- `PersonalizationContext` has no field
resembling one (checked by
`tests/test_personalization_independence.py::test_personalization_context_has_no_decision_shaped_field`).

## 2. Profile schema (existing, reused -- not duplicated)

`src.models.user.User` is the canonical, validated profile representation
(`docs/data_dictionary.md` has the full field-by-field reference; summarized
here only as needed). This stage adds **no new profile schema** -- `User`
already has every field required and range-checked:

| Property | Finding |
|---|---|
| Optional scalar fields | **None.** Every scalar field is required. |
| Missing-value sentinel | **None exists.** The schema has no `null`/`None` representation for a scalar field. |
| "Absence" representation | `loans: list[Loan] = []` and `financial_goals: list[FinancialGoal] = []` -- an empty list is a meaningful "none of this", not a missing value. |
| Units | INR for every monetary field; years for age/horizon; a plain annual rate (e.g. `0.11` = 11%) for `interest_rate`. All stated once in `docs/data_dictionary.md`, not restated here. |
| Cross-field validation | `assets >= savings`; `liabilities >= sum(loans[].balance)` -- enforced by `User`'s own `@model_validator`, unchanged. |
| Source | `simulations/generate_users.py` (Phase 3) -- every record in `data/synthetic/users.json` already satisfies every constraint by construction; no record in that frozen dataset is malformed. |

**Consequence for Stage D's "missing value" requirements:** since the
frozen synthetic dataset has no missing values, "missing field" below
refers to either (a) a raw, less-trusted profile-like dict a caller might
pass to `validate_profile()` that is incomplete, or (b) a deliberately
*excluded* field in a reduced `PersonalizationContext` (section 5) -- never
to a defect in the existing dataset.

**`PROFILE_DATA_FIELDS`** (`src/personalization/profile.py`): every `User`
field except `user_id`, read live from `User.model_fields.keys()` (never
hardcoded, so it cannot drift if `User` changes). `user_id` is treated as
the profile's *identifier*, not one of the financial attributes a context
includes or excludes (section 7).

## 3. Validation and normalization

`validate_profile(data: dict) -> ProfileValidationResult`
(`src/personalization/profile.py`):

- Attempts `User(**data)`. On success: `valid=True`, `profile` set.
- On a Pydantic `ValidationError`: parses `exc.errors()` into
  `missing_fields` (error type `"missing"`) and `invalid_fields`
  (everything else -- wrong type, out of range, the cross-field
  validators) -- reported separately, never conflated.
- `unknown_fields`: keys in `data` that are neither a constructor field
  nor a computed field (`loan_interest_rates`) of `User`. `User` itself
  silently ignores these (Pydantic's default `extra='ignore'`); this
  function surfaces them instead of letting them vanish unreported --
  they do not, by themselves, invalidate the profile.
- A non-`dict` input (e.g. `None`, a string) is reported as invalid, never
  raised as an unrelated `TypeError`.
- **No value is ever imputed.** A missing or invalid field always leaves
  `profile=None`; nothing here guesses a default to "fix" the input.

`normalize_profile(user: User) -> User` (`src/personalization/profile.py`):
the **only** normalization this stage performs -- deterministically
reorders `loans` (by `loan_type`, `balance`, `interest_rate`) and
`financial_goals` (by `goal_type`, `target_amount`). This changes list
*order* only, never a value: two profiles with the same loans listed in a
different order are the same financial position, but would otherwise
serialize or hash differently depending on generation/transmission order.
No rounding, no unit conversion, no coercion of any value -- there is
exactly one currency and no alternate units anywhere in this schema, so
none of those normalizations would be justified.

## 4. Derived features

`src/personalization/features.py` reuses, never reimplements, the pure
functions already written for Stage B's scoring
(`src.decision_engine.tools.*`):

| Feature | Formula (reused function) | Prerequisites | Zero-denominator behavior |
|---|---|---|---|
| `net_cash_flow` | `monthly_income - monthly_expenses` | income, expenses | n/a |
| `savings_rate` | `net_cash_flow / monthly_income` | income, expenses | n/a (`monthly_income` is schema-guaranteed `> 0`) |
| `expense_ratio` | `monthly_expenses / monthly_income` | income, expenses | n/a (same guarantee) |
| `emergency_fund_months` | `savings / monthly_expenses` | savings, expenses | `monthly_expenses <= 0` -> `float('inf')` (documented fallback in `tools/liquidity.py`) |
| `emergency_fund_target_months` | `emergency_fund_target / monthly_expenses` | EF target, expenses | `monthly_expenses <= 0` -> `3.0` (documented fallback) |
| `liquidity_headroom` | `max(0, (savings - liquidity_requirements) / savings)` | savings, liquidity requirements | `savings <= 0` -> `0.0` |
| `has_loans` | `len(loans) > 0` | loans | n/a |
| `max_loan_apr` | `max(loan.interest_rate for loan in loans, default=0.0)` | loans | n/a |
| `debt_to_annual_income_ratio` | `total_loan_balance / (monthly_income * 12)` | loans, income | n/a (same income guarantee) |
| `retirement_on_track_ratio` | `projected_retirement_value / retirement_goal_target` | goals, income, expenses, savings, risk tolerance, horizon | `target <= 0` -> `1.0` |

All six zero-denominator guards above live in `src/decision_engine/tools/`
(unchanged by this stage) -- `features.py` adds no arithmetic of its own,
only the availability bookkeeping below. None of these values is a
prediction, a recommendation, or a ranking input; they are the same
descriptive quantities `src.decision_engine.scoring` already computes
internally for a different purpose (candidate scoring).

**Missing-prerequisite behavior:** `FEATURE_PREREQUISITES` maps each
feature name to the `User` field names it needs. `compute_features(user,
included_fields=...)` computes a feature only if every one of its
prerequisites is present in `included_fields`; otherwise the feature is
`None` and `DerivedProfileFeatures.unavailable[feature_name]` names exactly
which field(s) were missing. With `included_fields=None` (the default),
every feature is computed -- this is the "full access" path, and it is
what every record in the real 1000-user synthetic population exercises
without producing a single `unavailable` entry (verified directly, see
section 9).

**This mechanism exists to support a deliberately reduced profile view**
(section 5) -- it does not model a data-quality problem that does not
occur in this dataset.

## 5. Context assembly

`assemble_profile_context(user, scope=None, dataset_provenance=None) ->
PersonalizationContext` (`src/personalization/context.py`):

1. Normalizes the profile (section 3).
2. Partitions `PROFILE_DATA_FIELDS` into `included_profile_fields` (a
   `dict[str, Any]` of field name -> value) and `excluded_profile_fields`
   (a `list[str]`) according to `scope` (default: everything included).
3. Computes derived features (section 4) using only the included fields
   as prerequisites.
4. Computes `profile_fingerprint` (section 6).
5. Attaches `dataset_provenance` -- whatever dict the caller passes;
   **this function never reads a file itself** (consistent with
   `docs/full_copilot_implementation_spec.md` section 0.3's "no module
   reads a file path that isn't passed to it" convention). A caller that
   wants `data/synthetic/users.json`'s own metadata block attached would
   read it and pass it in.

`ProfileFieldScope(included_fields: frozenset[str])`: validated to be a
subset of `PROFILE_DATA_FIELDS` (an unknown field name, including
`"user_id"` itself, raises) -- `ProfileFieldScope.full()` is the default.

`PersonalizationContext`'s own validator enforces that
`included_profile_fields` and `excluded_profile_fields` **exactly
partition** `PROFILE_DATA_FIELDS`: no field is in both, none is in
neither (which would be a silent drop), and no unrecognized field name
appears in either. This is checked whether the context was built via
`assemble_profile_context` or constructed directly.

## 6. Serialization and reproducibility

`profile_fingerprint(user) -> str` (`src/personalization/profile.py`):
SHA-256 over the *normalized* profile's `model_dump_json()`. Two
profiles with identical field values but differently-ordered
`loans`/`financial_goals` produce the same fingerprint (normalization
runs first); any actual value difference produces a different one.

`assemble_profile_context` is deterministic for a fixed `(user, scope)`:
identical inputs produce identical `PersonalizationContext` content,
including `profile_fingerprint`, every time
(`tests/test_personalization_context.py::test_assembly_is_deterministic_for_identical_input`,
and directly against the real 1000-user population). The only
non-deterministic field is `assembled_at` (a wall-clock timestamp,
intentionally -- it records *when* assembly happened, not what was
assembled).

`PersonalizationContext.model_dump_json()` round-trips cleanly (tested).

## 7. Privacy-conscious context design

The synthetic `User` schema contains no name, address, contact detail, or
real account number anywhere (`docs/data_dictionary.md`) -- there is no
real PII to protect in this dataset. Even so, this subsystem's design
keeps the identifier separate from the data it identifies: `profile_id`
(= `User.user_id`, e.g. `"U000001"`) is always present as a bare
identifier field, never bundled into `included_profile_fields`/
`excluded_profile_fields`'s partition of the actual financial attributes
-- so a future caller can log or compare `profile_id` values without
necessarily handling the full financial payload, and a reduced-scope
context (section 5) can expose *which* profile it describes without
exposing any of that profile's financial data at all (an empty
`included_profile_fields` is a valid, tested context).

## 8. Error handling

- `validate_profile` never raises -- every outcome (valid, missing
  fields, invalid fields, unknown fields, non-dict input) is a field on
  `ProfileValidationResult`.
- `ProfileFieldScope` and `PersonalizationContext` raise
  `pydantic.ValidationError` for a genuine contract violation (unknown
  field name in scope; a field in both or neither partition) -- these are
  programming-contract violations by the caller of this module, not
  profile-data-quality issues, so they are not swallowed into a result
  object the way `validate_profile`'s outcomes are.
- `compute_features` never raises for a missing prerequisite -- it
  reports `unavailable[feature_name]`.

## 9. Testing

4 new test files, 48 tests, all exercising real profile data (the actual
1000-user synthetic population, not only hand-built fixtures) and real
logic, not bare instantiation:

- `tests/test_personalization_profile.py` (18 tests): valid/invalid/
  missing/unknown-field validation (including every record in the real
  synthetic dataset), normalization order-independence and value
  preservation, fingerprint stability/order-independence/sensitivity.
- `tests/test_personalization_features.py` (10 tests): full-scope
  computation matches the reused tool functions exactly (confirming reuse,
  not a parallel reimplementation), missing-prerequisite behavior per
  feature, the two documented zero-denominator fallbacks, determinism.
- `tests/test_personalization_context.py` (16 tests): scope validation,
  full and partial assembly, the partition invariant's both rejection
  paths, determinism/serialization, assembly against a 50-record slice of
  the real synthetic population, isolation from retrieval-evidence-shaped
  fields.
- `tests/test_personalization_independence.py` (4 tests): AST-based --
  no import of `src.decision`/`src.retrieval`/`src.agents` anywhere in
  `src/personalization/`; the one permitted cross-package import reaches
  only `src.decision_engine.tools`, never `scoring.py`/`ranking.py`/
  `hard_constraints.py`; assembling a context for a user does not affect
  that user's independent `src.decision_engine.scoring` output.

**These tests demonstrate software correctness of the validation/
normalization/feature/assembly pipeline -- not financial correctness,
recommendation quality, or any claim about how a future agent should use
this context. No agent, prompt, or model call exists in this stage.**

## 10. PERSONALIZED_LITE implications (no protocol change made)

The user's prior architectural decision (Stage A) defines PERSONALIZED_LITE
as "a controlled profile-context ablation" -- structured profile context
without the integrated deterministic decision engine, candidate-ranking
engine, or full retrieval pipeline. **This stage does not create
`configs/personalized_lite.yaml`, does not add a `ConfigurationName`
member, and does not wire anything into an agent** -- that remains a
later, separately-approved stage.

What this stage *does* provide, for that later stage to use without
redesigning anything: `ProfileFieldScope` already gives a precise
mechanism for "profile context, deliberately reduced" -- a future
PERSONALIZED_LITE integration could call `assemble_profile_context(user,
scope=<some narrower ProfileFieldScope>)` to produce exactly the kind of
ablated context its definition calls for, with the omitted fields
explicitly recorded in `excluded_profile_fields` rather than silently
absent. This is a capability this stage makes available, not a decision
about what PERSONALIZED_LITE's actual scope should be -- that decision is
out of scope here, per the user's explicit instruction not to redefine
PERSONALIZED_LITE's experimental meaning in this stage.

## 11. Limitations

- **No scenario-aware field selection.** This subsystem assembles a
  context from a `User` alone; it does not consult
  `Scenario.required_information` (which exists, per
  `src/models/scenario.py`, but is a separate, scenario-specific concept)
  to decide which fields matter for a particular question. That
  integration, if wanted, belongs to whatever later stage wires this
  subsystem into an actual pipeline.
- **`compute_features`'s prerequisite map is hand-maintained.** If a
  future stage adds a new derived feature, its prerequisites must be
  added to `FEATURE_PREREQUISITES` by hand; there is no automatic
  derivation from the reused tool function's source code.
- **No cross-user or population-level features** (e.g. percentile rank
  within the dataset) -- every feature here is computed from one user's
  own fields only, consistent with "no fabricated inputs."
- **`ScoringWeights` (`src.config.ExperimentConfig.scoring_weights`:
  `w_goal`/`w_risk`/`w_obj`/`w_liq`) is unrelated to, and not used by, this
  stage** -- noted only because it was discovered during this stage's
  audit that `src.decision_engine.scoring`'s own `_total_score` composite
  (Stage B) uses hardcoded weights rather than reading `ScoringWeights`
  from the loaded `ExperimentConfig`. This is a pre-existing Stage B
  observation, not something Stage D introduces or fixes -- flagged here
  for visibility, not resolved (resolving it would be a Stage B
  interface change, out of this stage's scope).

## 12. Future integration boundaries

- A future Stage E (confidence/abstention) or Stage F (explanation) would
  consume a `PersonalizationContext` as one of several inputs; neither is
  implemented here, and nothing in this stage anticipates their exact
  interface beyond what `PersonalizationContext`'s existing fields already
  expose.
- A future Stage G agent integration (`src/agents/personalized.py`,
  `full_copilot.py`, and -- if separately approved -- `personalized_lite.py`)
  would call `assemble_profile_context` directly; this stage defines that
  entry point precisely so Stage G does not need to design it.
- `src/personalization/` must continue to import nothing from
  `src.decision`, `src.retrieval`, or `src.agents` as later stages are
  added -- `tests/test_personalization_independence.py` is the permanent
  guard for that invariant, not a one-time check.
