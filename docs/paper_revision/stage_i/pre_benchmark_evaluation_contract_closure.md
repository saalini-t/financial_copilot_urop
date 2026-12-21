# Stage I, Task 7B — Pre-Benchmark Evaluation Contract Closure

Targeted implementation closing the two outstanding evaluation-framework
gaps Task 7's audit identified
(`docs/paper_revision/stage_i/five_configuration_integration_readiness.md`
section 4/6). No main benchmark execution, no new model inference, no
prompt changes, no oracle/dataset modification, no commit/push.

## Part A: D1 evaluation support

### Step 1: Audit (as found, before this task's changes)

| Configuration | D1 path before this task | Gap |
|---|---|---|
| BASELINE | `src.evaluation.metrics.score_scenario` → `decision_classifier.classify` | None -- the only configuration this module's docstring and `ScenarioOutcome`'s field names (`baseline_abstained`, `baseline_decision_text`) actually named |
| RAG | Same function, same classifier -- architecturally identical free-text shape | Functionally worked already (`classify()` has no configuration branch), but undocumented: `decision_classifier.py`'s own rationale cited only "Configurations 1-2" |
| PERSONALIZED_LITE | Same function would also work mechanically (same `ExperimentOutput.decision` free-text shape) | **Never documented as supported at all** -- not named in `decision_classifier.py`'s rationale, no test exercised it, and nothing prevented a caller from assuming it needed a different path |
| PERSONALIZED | `src.evaluation.copilot_outcomes.classify_outcome` → reads `CopilotDecisionArtifact.selected_candidate_id` directly, no text classification | Correctly scoped, but **nothing stopped a PERSONALIZED/FULL_COPILOT record from being fed into `score_scenario` by mistake** -- see the contamination risk below |
| FULL_COPILOT | Same as PERSONALIZED | Same risk |

**Error handling (pre-existing, confirmed unchanged):** `score_scenario`
already distinguished abstention (`baseline_abstained`), classifier
ambiguity (`"ambiguous"`), and non-mapping (`"unmapped"`) --
none of these counted as agreement with ground truth. This task did not
need to add that distinction; it already existed.

**The concrete contamination risk this audit found, not merely
hypothesized:** PERSONALIZED/FULL_COPILOT's `ExperimentOutput.decision`
field holds a raw catalogue `candidate_id` (e.g. `REDUCE_EXPENSES_FIRST`),
set directly from `decision.selected_candidate_id` in
`src/agents/_engine.py:54`. `decision_classifier.classify()`'s BUDGETING
keyword groups include `["expense"]` for `REDUCE_EXPENSES_FIRST` and
`["increase", "saving"]` for `INCREASE_SAVINGS` -- candidate IDs are
*named* with the same words the classifier looks for, by design, on both
sides independently. Running a PERSONALIZED/FULL_COPILOT record through
`score_scenario` would very plausibly produce a classifier "match" that
looks like a correctly-scored free-text decision, while actually measuring
nothing about reasoning at all. This was confirmed by direct code reading
(`_normalize` lowercases and despaces both hyphens and underscores, so
`REDUCE_EXPENSES_FIRST` normalizes to `"reduce expenses first"`, which
contains the `"expense"` keyword) -- not asserted without evidence.

### Step 2: Design

**Decision: additive, compatibility-preserving, not a rename.** Grepped
every consumer of `ScenarioOutcome.baseline_abstained`/`baseline_decision_text`
before deciding: 9 files reference these fields directly, including
`paper/draft/scripts/{generate_tables,revision_analysis}.py` (manuscript
generation) and `experiments/evaluate_baseline_pilot.py`. Renaming them
would be a backward-incompatible change touching manuscript-generation
code for no functional benefit -- the task's own Step 2 explicitly asked
this question, and the evidence settles it. Chosen design:

1. Keep the existing field names (`baseline_abstained`, `baseline_decision_text`)
   unchanged. Add a new `configuration: str` field instead, so the module's
   historical naming remains intact while the actual configuration that
   produced each outcome is now always recorded.
2. Add a `FREE_TEXT_CONFIGURATIONS = {"baseline", "rag", "personalized_lite"}`
   constant and a `_resolve_configuration()` helper: resolves the
   configuration from an explicit `configuration=` keyword if given,
   else from `record.execution_metadata.get("configuration")`, else
   defaults to `"baseline"` (the exact historical behavior, confirmed
   against real production pilot data: `results/experiments/baseline_pilot/
   .../execution_metadata/S000126.json` genuinely has
   `"configuration": "baseline"` at the top level already). Raises if the
   explicit keyword contradicts the record's own recorded configuration, or
   if the resolved configuration is not in `FREE_TEXT_CONFIGURATIONS` --
   this is exactly what closes the contamination risk above: a
   PERSONALIZED/FULL_COPILOT record now raises immediately with a message
   pointing to `copilot_outcomes` instead of silently producing a plausible
   wrong number.
3. `score_scenario`/`score_all` gain an optional `configuration=` keyword,
   defaulting to `None` -- every one of the 9 existing call sites continues
   to work with zero changes, confirmed by running them (see Part C).
4. `overall_metrics` gains a guard: if a list of outcomes contains more than
   one distinct `configuration`, it raises. This directly enforces the
   project-wide rule stated repeatedly across this stage ("do not pool
   results from different model versions/configurations") at the one place
   results actually get aggregated.
5. `decision_classifier.py`'s docstring is updated to state explicitly that
   `classify()` applies to all three free-text configurations, not just
   "Configurations 1-2" -- no behavior change, since the function itself
   never had a configuration-specific branch.

## Part B: Information-sufficiency stratification

### Step 1: Reproducing the exact pre-registered definition

Read `docs/paper_revision/stage_i/information_asymmetry_resolution.md`
sections 1, 2 and 4 directly (not from memory). The rule, exactly as
written there, is **scenario-type-level, not per-scenario**: section 4's
own worked conclusion states it as a flat per-type classification
("DEBT_PRIORITIZATION, INVESTMENT_ALLOCATION, RETIREMENT meet this";
"BUDGETING is treated as information-sufficient for all 1,000 scenarios
despite the nominal disclosure gap"). This resolves an ambiguity the
document's own wording ("its question template omits a field that...")
could otherwise raise if read as per-scenario (since section 1's table
shows `DEBT_PRIORITIZATION`'s `savings` field is disclosed in a
template-variant-dependent way, 29.5%/70.5% split, not uniformly) --
section 4's own final, declarative classification settles this
unambiguously at the type level, so no interpretation was invented; the
document's explicit worked answer was used directly. This is flagged here,
not silently resolved, in case a future stage wants type-level and
per-template-variant granularity to diverge.

The exact 10% threshold, rates, and denominator, copied verbatim from
section 2's table (not recomputed):

| Scenario type | Top-candidate changed | Feasible-set changed | Stratum |
|---|---|---|---|
| BUDGETING | 3.2% | 0.0% | sufficient (both below 10%) |
| DEBT_PRIORITIZATION | 24.7% | 1.7% | insufficient (top-candidate ≥ 10%) |
| INVESTMENT_ALLOCATION | 14.5% | 21.7% | insufficient (both ≥ 10%) |
| RETIREMENT | 21.2% | 22.7% | insufficient (both ≥ 10%) |
| EMERGENCY_FUND | n/a (0% gap by construction) | n/a | sufficient (never stratified at all) |

Applies only to BASELINE and RAG (section 1: "PERSONALIZED_LITE,
PERSONALIZED, and FULL_COPILOT are never stratified this way").

### Step 2: Implementation

New module `src/evaluation/information_sufficiency.py`. `classify()` is a
pure function of `(scenario_id, scenario_type, configuration)` -- confirmed
by a dedicated test that inspects its own signature
(`test_no_model_output_or_reference_outcome_is_consulted`), so it
structurally cannot read a model output, the oracle, or an observed
benchmark result; `scenario_id` is carried through unused, purely so a
caller can join the result back by id without a second lookup.
`classify_all()` takes `benchmark["scenarios"]` (the exact shape
`pilot_loader.load_frozen_benchmark()` returns) and reads only each
scenario's `scenario_type` -- nothing about the frozen benchmark file is
read elsewhere or modified anywhere.

## Part C: Evaluation integration

| Requirement | Verified how |
|---|---|
| D1 outputs can be aggregated across all five configurations | `test_score_scenario_supports_every_free_text_configuration` (3 configs) + `test_score_scenario_rejects_the_deterministic_engine_configurations` (2 configs, confirmed via the explicit raise, not silently accepted) |
| Strata can be joined to results by scenario ID | `test_strata_join_to_d1_outcomes_by_scenario_id_for_every_configuration` -- builds a real `ScenarioOutcome` and a real `SufficiencyClassification` and joins them by `scenario_id` |
| Category-wise reporting remains available | `metrics_by_category`/`metrics_by_subset` unchanged; full existing test suite for them still passes |
| Paired comparisons use matching scenarios | Unchanged from Task 2/7 -- not retested here, since no code touched that path |
| Undefined/inapplicable metrics remain explicit | `information_sufficiency.summarize()` follows the existing `None`-for-zero-denominator convention; `not_applicable:<reason>` strings follow `metrics.py`'s own existing convention |
| Historical BASELINE results remain reproducible | See the dedicated section below |

## Historical compatibility report (Deliverable 5)

Ran `score_all` against the real, official 35-scenario BASELINE pilot run
with **no changes to the call site** (no `configuration=` argument passed,
exactly as all 9 existing consumers call it today):

```
records = load_pilot_records(official_run_dir())
benchmark = load_frozen_benchmark()
outcomes = metrics.score_all(records, benchmark)
assert len(outcomes) == 35
assert all(o.configuration == "baseline" for o in outcomes)
metrics.overall_metrics(outcomes)  # does not raise the new pooling guard
```

This reproduces the exact same 35 outcomes as before this task (confirmed:
`test_score_all_against_the_real_official_run_matches_known_findings`,
pre-existing and unmodified, still passes unchanged). The new
`configuration` field resolves to `"baseline"` for every one of the 35
real records, matching their actual recorded
`execution_metadata["configuration"]` value. **No historical BASELINE
pilot number changes as a result of this task.**

## Tests (Deliverable 4)

- `tests/test_evaluation_pilot.py`: 13 new tests -- one parametrized over
  all 3 free-text configurations (supported), one parametrized over both
  deterministic configurations (rejected with a clear error), an
  unsupported-configuration-name rejection, a configuration-keyword/record
  mismatch rejection, a configuration-keyword-honored-when-record-is-silent
  case, a default-to-baseline backward-compatibility case, an
  abstention/error distinguishability case, an unclassifiable-free-text
  case (confirms it is never silently counted as a decision), the
  cross-configuration pooling-guard rejection, and the historical-pilot
  reproduction test above. All 42 pre-existing tests in this file continue
  to pass unchanged.
- `tests/test_information_sufficiency.py` (new file): 23 tests -- every
  scenario type × both stratified configurations against Task 5B's table,
  all three profile-aware configurations confirmed never stratified, exact
  boundary behavior at precisely the 10% threshold (both just-at and
  just-below), either-rate-sufficient logic, reproducibility, scenario-
  identifier preservation, non-modification of the input scenarios dict, a
  function-signature pin proving no model/reference-outcome dependency can
  be silently added later without this test failing first, null-rate
  reporting for an all-not-applicable batch, stratum counting, every
  scenario type resolving without a `KeyError`, and the cross-module join
  test.

**Full regression suite: 1085 passed, 1 skipped** (up from 1049 before this
task; zero regressions in any pre-existing test).

## Integrity finding and correction (not a deliverable, but reported)

`src/evaluation/metrics.py`, `src/evaluation/decision_classifier.py`, and
`tests/test_evaluation_pilot.py` are covered by
`docs/paper_revision/integrity/stage_ad_and_support.sha256`. Modifying them
caused that manifest to drop from 65/65 to 62/65 partway through this task.
Unlike `historical_frozen.sha256` (documented as "Never" expected to
change), this manifest's own stated rule is "Only through an authorized
stage (record the change)" -- and this task's own explicit instructions
directed exactly these changes, making this an authorized stage. Updated
`stage_ad_and_support.sha256` (3 new hashes) and
`docs/paper_revision/integrity/MANIFEST.md` (byte counts, hashes, and a new
"Recorded changes" section naming the before/after values for each file)
to reflect this, then re-verified clean: **65/65**. `historical_frozen.sha256`
was never touched and remained **168/168** throughout.

## Remaining benchmark-readiness blockers (Deliverable 8)

This task closed exactly the two gaps it was scoped to close. It did
**not** change the overall main-benchmark readiness picture from Task 7's
recommendation:

1. Prompt Revision 2 (v2.2) approval and wiring -- still open.
2. The stronger-model decision (`qwen2.5:7b-instruct` vs. further
   iteration vs. `phi4-mini`) -- still open.
3. PERSONALIZED_LITE's D1 path is now *available and tested*, but has
   never been exercised against real executed data -- PERSONALIZED_LITE
   still has zero benchmark runs.
4. The information-sufficiency stratification is now *implemented and
   tested*, but has only ever been run against the fixed, pre-registered
   materiality table from Task 5B's one-at-a-time counterfactual
   measurement -- that measurement itself was not re-validated or extended
   in this task.
5. Reference-policy circularity (Task 6) and corpus trust/licensing (Task
   3) remain exactly as previously reported -- untouched by this task.

**Net effect on readiness:** the two specific "Conditional" items Task 7
flagged for D1/stratification are now closer to "Complete" (implemented,
tested, documented) rather than "Conditional" (identified but unresolved).
The main benchmark is still not recommended to start until the two
upstream decisions in items 1-2 above are made.

---

**Confirmation:** no main benchmark was executed; no new model inference
occurred; no prompt file was changed; no oracle or frozen dataset/scenario
file was modified; the one frozen-manifest conflict found was corrected
and recorded, not silently bypassed; all pre-existing uncommitted
working-tree modifications from earlier, unrelated work were left exactly
as found. No commit or push occurred.
