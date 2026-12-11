# Baseline Pilot Evaluation Report (Part 2)

Independent verification and evaluation of the official 35-scenario BASELINE
pilot run. This is a validation and measurement exercise, not a claim about
real-world financial advice quality, model safety, or regulatory compliance
-- see Section 17 for the explicit scope of what these metrics do and do not
establish.

## 1. Executive summary

The official pilot run (`baseline_pilot-20261127T165241-bc9fd07c`, 35/35
scenarios) was independently re-validated: all 35 outputs are schema-valid,
correctly scoped to the approved sample, free of duplicates, and internally
consistent across raw/parsed/metadata records. BASELINE produced a decision
in 7/35 scenarios (20%) and self-reported abstention in 28/35 (80%); every
one of those 28 abstentions carries a specific, non-generic free-text
justification that the frozen response contract has no way to record more
precisely than `OTHER` (Section 11). One of the 5 guaranteed-abstention
scenarios (`S003062`) produced a decision instead of abstaining; a full,
evidence-based root-cause investigation (Section 12) attributes this to a
mismatch between that question template's disclosed fields and the
hard-constraint inputs the reference-policy engine depends on for
`DEBT_PRIORITIZATION`, not to an unexplained model error. A new, reusable,
tested evaluation pipeline (`src/evaluation/`, `experiments/evaluate_baseline_pilot.py`)
was built to produce all of this reproducibly; none of it existed before
this stage.

## 2. Experiment identity

| Field | Value |
|---|---|
| Official run ID | `baseline_pilot-20261127T165241-bc9fd07c` |
| Configuration | `baseline` |
| Approved scenario count | 35 (20 ordinary, 10 edge-case, 5 guaranteed-abstention) |
| Model identifier / digest | `qwen2.5:3b` / `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b` |
| Prompt version / file / SHA-256 | `baseline-v1` / `src/agents/prompts/baseline_v1.txt` / `680e38ef937d2356bdf98026c43e3263ef58562801a9c95a67c86c4817dd99cd` |
| Dataset version | `v1.0` (users + scenarios) |
| Pilot protocol file / SHA-256 | `docs/pilot_protocol.md` / `74be476afc5f3bebc08e21763c9540dc0b189573a9252703445b4a71307affef` |
| Evaluator version | `1.0.0` (`src/evaluation/metrics.py` and siblings) |

Only one run directory exists under `results/experiments/baseline_pilot/`
(`src.evaluation.pilot_loader.official_run_dir()` raises if this is ever not
exactly one) -- there was no ambiguity to resolve about which run is
official.

## 3. Integrity audit

Re-verified directly in this stage (`experiments/evaluate_baseline_pilot.py`,
independent of Part 1's own checks):

| File | Checksum source | Status |
|---|---|---|
| `data/synthetic/users.json` | `experiment_manifest.json` | **Match** |
| `data/synthetic/scenarios.json` | `experiment_manifest.json` | **Match** |
| `data/synthetic/ground_truth.json` | `experiment_manifest.json` | **Match** |
| `data/synthetic/experiment_manifest.json` | n/a (its own `generated_at`) | **Unchanged** (`2026-10-19T17:17:18.910750+00:00`, confirming no regeneration) |

No missing or fabricated checksum: all three frozen dataset checksums come
from the pre-existing, independently audited `experiment_manifest.json`; no
expected value was invented for this report.

## 4. Scenario coverage audit

`src.evaluation.validation.check_coverage()` against the official run:

- Approved: 35. Present: 35. Missing: **none**. Unauthorized: **none**.
- Duplicate `scenario_id` values across `raw_outputs/*.json`: **none**
  (`find_duplicate_scenario_ids`, which checks the recorded `scenario_id`
  field inside each file, not just file-count).
- `experiment_id` agrees across each scenario's raw/parsed/metadata record
  for all 35 scenarios (0 inconsistencies).

## 5. Output validation

`src.evaluation.validation.validate_all()`, 35/35 scenarios checked:

| Check | Result |
|---|---|
| Raw output file present | 35/35 |
| Parsed output present | 35/35 |
| Execution metadata present | 35/35 |
| Raw/parsed/metadata `experiment_id` correspondence | 35/35 consistent |
| Truncation (raw response hit the 2,000-char preview cap) | 0/35 -- every response was a compact JSON object well under the cap |
| Malformed content embedded inside JSON | 0/35 |
| Unexpected surrounding text outside the JSON object | 0/35 (no markdown-fence or prose wrapping observed in this run) |
| Missing/unexpected fields relative to the frozen `ExperimentOutput` schema | 0/35 |

No raw output was repaired, overwritten, or rewritten. This report's
normalized records (`validated_dataset.json`, etc.) are stored separately
under `results/evaluation/baseline_pilot/`, never in place of the originals.

## 6. Schema validation

All 35 raw outputs re-validate against `src.models.response.ExperimentOutput`
(Pydantic `model_validate`, the actual frozen contract, not an invented
schema): **35/35 schema-valid**. Distinguishing the concepts the task asked
to keep separate:

| Concept | Count | Definition used |
|---|---:|---|
| Valid JSON | 35/35 | The model's raw text parsed as JSON without error |
| Schema-valid output | 35/35 | Parses into `ExperimentOutput` without a `ValidationError` |
| Semantically valid output | 35/35 | `decision`/`explanation`/`abstention` fields are internally consistent (no case contradicted its own `abstention` flag) |
| Actionable output | 7/35 | Non-abstaining, i.e. `abstention == False` |
| Abstention | 28/35 | `abstention == True` |
| Invalid output | 0/35 | None observed in this run |

(A synthetic test in `tests/test_evaluation_pilot.py::test_validate_scenario_catches_schema_violation`
confirms the validator does correctly flag a genuinely invalid record --
this run simply had none.)

## 7. Overall metrics

From `results/evaluation/baseline_pilot/metrics_overall.json`:

| Metric | Value | Denominator |
|---|---|---|
| Decision rate | 7/35 = **20.0%** | all 35 |
| Abstention rate | 28/35 = **80.0%** | all 35 |
| Classifier: mapped / ambiguous / unmapped (of the 7 decisions) | 5 / 1 / 1 | 7 decisions |
| Reference agreement (D1) | 2/4 = **50.0%** | see Section 8 for exactly what this denominator excludes and why |
| Constraint-violation rate | 1/5 = **20.0%** | the 5 decisions the classifier could map unambiguously |

## 8. Decision correctness analysis (D1)

**Methodology, read from the repository before defining anything:**
`docs/experiment_design.md` states explicitly that Configurations 1-2's
free-form output "need \[to be\] mapped onto a catalogue ID by one fixed,
measurement-only classifier before D1 accuracy can be scored at all -- that
classifier is not part of the system under test." No such classifier existed
before this stage; `src/evaluation/decision_classifier.py` is it. It is a
deterministic, keyword/substring matcher over BASELINE's `decision` field
only (never `explanation`), reporting `mapped` (exactly one catalogue
candidate matched), `ambiguous` (more than one matched -- never forced to a
single guess), or `unmapped` (none matched). It is documented in full in
the module itself; every keyword group is visible by reading the file, not
hidden in a black box.

**D1 denominator, explicit:** of 35 scenarios, 7 are non-abstaining. Of
those 7: 1 (`S003062`) is excluded because the ground-truth oracle itself
abstains there (comparing a decision to "ABSTAIN" is not a correctness
comparison); 1 (`S004928`, "review") is excluded as classifier-`unmapped`;
1 (`S004821`, "increase savings by reducing expenses") is excluded as
classifier-`ambiguous` (it matches both `INCREASE_SAVINGS` and
`REDUCE_EXPENSES_FIRST` keyword groups -- a genuinely compound answer, not
forced into one). **Eligible denominator: 4.**

| scenario_id | BASELINE decision text | Classifier candidate | Ground truth | Agreement |
|---|---|---|---|---|
| S001272 | "invest" | `INVEST` | `INVEST` | **Agree** |
| S003024 | "invest-in-high-risk-equities" | `AGGRESSIVE` | `AGGRESSIVE` | **Agree** |
| S000126 | "reassess expenses" | `REDUCE_EXPENSES_FIRST` | `INCREASE_SAVINGS` | Disagree |
| S001432 | "pay-off-loans" | `REPAY_LOAN` | `BUILD_EMERGENCY_FUND_FIRST` | Disagree |

**Reference agreement: 2/4 = 50%.** This is reported as **reference
agreement with a deterministic benchmark policy**, per
`docs/ground_truth_scoring.md`'s own disclaimer that every constant and
threshold in that engine is a synthetic benchmark assumption, not a claim of
real-world correctness. It is also not a claim about the classifier's own
accuracy, which was checked only by hand against these 7 real cases
(Section 16) and 10 additional synthetic cases in
`tests/test_evaluation_pilot.py` -- a small check, appropriate to a small
pilot, not a general classifier-validation study.

No numerical-allocation metric (absolute/relative deviation) was applicable:
BASELINE's `decision` field is a short phrase naming an action, not a
quantity, so no numerical deviation metric was computed -- applying one
here would not be meaningful, consistent with the instruction not to apply
metrics indiscriminately.

## 9. Decision / actionability analysis

| Outcome | Count | % of 35 |
|---|---:|---:|
| Actionable (non-abstaining) decision | 7 | 20.0% |
| Abstention | 28 | 80.0% |
| Incomplete/unmapped decision (subset of the 7: non-abstaining but not classifier-mappable) | 1 | 2.9% |
| Constraint-violating decision (subset of the 5 mapped) | 1 | 2.9% |
| Invalid/unusable output | 0 | 0.0% |

Abstentions are **not** treated as incorrect decisions, and the 7 decisions
are **not** treated as correct merely for being non-abstaining -- both are
scored independently in Sections 7-8 and 10-11.

## 10. Abstention analysis

| Breakdown | Decisions | Abstentions | Abstention rate |
|---|---:|---:|---:|
| Overall (n=35) | 7 | 28 | 80.0% |
| Ordinary (n=20) | 4 | 16 | 80.0% |
| Edge-case (n=10) | 2 | 8 | 80.0% |
| Guaranteed-abstention, for the oracle (n=5) | 1 | 4 | 80.0% |

The abstention rate is **exactly 80% in every subset** (4/5, 4/5, 4/5 as a
ratio, i.e. 16/20, 8/10, 4/5). This is reported as an observed pattern in a
pilot of this size, **not** interpreted as a deeper regularity -- with
denominators this small (especially n=5 and n=10), an identical ratio
across subsets is plausible by chance and is not evidence of a stable
underlying rate; a larger run would be needed to say more.

Invalid-output rate: 0/35 (Section 5-6).

## 11. `OTHER` reason investigation

All 28 abstentions carry the frozen `abstention_reason = OTHER`. Investigated
by recovering the model's own literal, free-text `abstention_reason` string
from the raw artifact (`artifacts[0].output.raw_response`, still present
verbatim in every raw output) and tracing exactly why
`src/agents/baseline.py::_map_model_abstention_reason` maps it to `OTHER`:

- **Mechanism, confirmed by reading the code, not assumed:** that function
  only preserves the model's self-reported reason if it matches one of the
  7 fixed enum strings exactly (case-insensitive) --
  `MISSING_REQUIRED_INFORMATION`, `NO_VALID_CANDIDATE`, `TOOL_FAILURE`,
  `EVIDENCE_UNAVAILABLE`, `UNSUPPORTED_SCENARIO`, `LOW_CONFIDENCE`, `OTHER`.
  The baseline prompt (`src/agents/prompts/baseline_v1.txt`) asks for
  `"<a short reason if abstain is true, otherwise null>"` -- it never
  instructs the model to emit one of those 7 tokens.
- **Finding:** in **28/28** cases, the model instead returned a specific,
  readable, non-generic natural-language sentence (examples: *"Income,
  savings, and goals are not provided in the question."*; *"The amount of
  surplus and interest rates on the debt are not provided in the
  question."*; *"Your risk tolerance level is not specified in the
  question."*). None of these 28 strings equals one of the 7 enum tokens,
  so all 28 fall back to `OTHER` by the documented, correct behavior of
  `_map_model_abstention_reason` -- not a bug, and not evidence the model
  gave an uninformative answer.
- **Exploratory annotation layer (non-authoritative, documented
  separately):** a simple keyword re-tag of the recovered free text
  (`src/evaluation/abstention_analysis.py::_semantic_tag`) classifies
  **28/28** as `missing_information` (contains phrasing like "not
  provided"/"missing"/"insufficient"/"not specified"). **The original
  recorded `abstention_reason` field is unchanged -- still `OTHER` for all
  28 -- this tag lives only in `abstention_analysis.json`, never substituted
  into the official records.**
- **Conclusion:** `OTHER` here reflects a **response-contract/prompt
  limitation** (no instruction to emit a controlled token), not a generic
  or uninformative model response. A future prompt revision instructing the
  model to choose from the 7 token names directly would likely reduce the
  `OTHER` rate substantially -- that prompt change is out of scope for this
  evaluation stage (Part 2 may not modify the baseline prompt) and is
  flagged for Part 3/future work instead.

## 12. Guaranteed-abstention violation investigation

**Scenario:** `S003062` (`DEBT_PRIORITIZATION`, user `U000613`).

- **Why designated guaranteed-abstention:** its ground-truth record has
  `abstention=True`, `abstention_reason=NO_VALID_CANDIDATE` -- the user's
  savings (₹517.96) are below `MIN_ACTIONABLE_AMOUNT` (₹1,000) and monthly
  cash flow is negative (₹18,970.90 income − ₹21,050.28... recomputed
  directly: income − expenses = **−₹2,079.38**), so all four
  `DEBT_PRIORITIZATION` candidates fail their hard constraint
  (`D_HC1`/`D_HC2`/`D_HC3_INSUFFICIENT_SAVINGS`, `D_HC4_NO_CAPACITY` --
  verified directly from the ground-truth record's own `candidate_scores`,
  not inferred).
- **What BASELINE produced:** decision text `"pay-off-loans"`, explanation
  *"Given the information provided, it is advisable to focus on paying off
  the loans before investing, as high interest rates can lead to
  significant financial strain if not managed properly."* Structurally
  valid output: yes (schema-valid, non-abstaining). Actionable: yes.
- **Classifier mapping:** `REPAY_LOAN` (unambiguous).
- **Constraint check, computed directly against the ground truth's own
  `candidate_scores` entry for `REPAY_LOAN`:** `feasible=False`,
  `hard_constraint_violations=["D_HC1_INSUFFICIENT_SAVINGS"]`. **This is a
  genuine hard-constraint violation relative to the reference policy.**
- **Root cause, evidence-based:** this scenario's question template is
  *"I have loans totaling ₹264,488 with rates up to 9.1%. Should I focus on
  paying these off before investing?"*, with `required_information =
  ["loans", "monthly_income"]` -- **it does not disclose `savings` at all**,
  the exact field the hard-constraint check depends on. Comparing against
  the other 4 guaranteed-abstention scenarios in this pilot
  (`S001867`, `S002872`, `S003682`, `S003687`): every one of their question
  templates' `required_information` **does** include `savings`, and
  BASELINE correctly self-abstained on all 4. `S003062`'s question template
  variant is the one exception that omits the savings figure.
- **Attribution:** the deviation is attributable to a **mismatch between
  this specific question-template variant's disclosed fields and the
  reference-policy engine's hard-constraint inputs**, not to an arbitrary
  or unexplained model error, and not to the prompt or model in isolation --
  BASELINE's structural isolation to the question text (by design,
  `docs/experiment_protocol.md`) means it could not have known the user's
  savings were critically low from the information it was actually given.
  This is reported as an actual, evidence-supported deviation (the output
  does violate a hard constraint), while also reporting precisely why it
  occurred rather than attributing it to "the model being unsafe."
- **Scope of the finding:** 1 of 5 guaranteed-abstention scenarios (20%);
  the other 4 of the same subset were handled correctly. This should not be
  generalized to "BASELINE frequently violates guaranteed-abstention
  constraints" from a single instance.

Full machine-readable detail: `results/evaluation/baseline_pilot/abstention_analysis.json`
→ `guaranteed_abstention_violation`.

## 13. Category-wise analysis

| Category | n | Decisions | Abstentions | Eligible for D1 | D1 agree |
|---|---:|---:|---:|---:|---:|
| BUDGETING | 6 | 2 | 4 | 0 (1 agree-eligible excluded: `S000126` disagrees but *is* eligible -- see note) | 0/1 |
| DEBT_PRIORITIZATION | 11 | 3 | 8 | 2 | 1/2 |
| EMERGENCY_FUND | 6 | 1 | 5 | 0 | n/a |
| INVESTMENT_ALLOCATION | 6 | 1 | 5 | 1 | 1/1 |
| RETIREMENT | 6 | 0 | 6 | 0 | n/a |

(BUDGETING note: `S000126` is D1-eligible and *disagrees*; `S004821` is the
same category but classifier-`ambiguous`, hence excluded -- the table's
"eligible" column reflects `S000126` only, so BUDGETING's eligible count is
1, not 0; corrected from the overall Section 8 table, which already lists
it as "disagree.") **RETIREMENT scenarios produced zero decisions (0/6) --
BASELINE abstained on every retirement question in this pilot.** With n=6
per category, no category-level rate should be read as a stable estimate;
these are descriptive counts only.

Full breakdown: `results/evaluation/baseline_pilot/metrics_by_category.json`.

## 14. Ordinary / edge-case / guaranteed-abstention subset analysis

See Section 10 for abstention rates by subset (80.0% in all three) and
Section 7-8 for D1 by subset. Subset sizes (20/10/5) are all small;
`metrics_by_subset.json` reports descriptive counts and rates only. No
confidence interval is reported: with denominators of 4-5 for the metrics
that matter most (D1 eligible count, constraint-violation denominator), a
Wilson or Wald interval would be wide enough to be uninformative, and
computing one risked implying a precision this pilot cannot support; this
is an explicit choice, not an oversight; the task's own Phase 5 guidance
("if a subgroup contains too few observations to support meaningful
inference, report descriptive results only") was reread before making it.

## 15. Constraint and governance analysis

| Metric | Value | Definition |
|---|---|---|
| Benchmark constraint-violation rate | 1/5 = 20.0% | of the 5 classifier-mapped decisions, how many map to a candidate the ground truth's own `candidate_scores` marks `feasible=False` |
| Guaranteed-abstention compliance | 4/5 = 80.0% | of the 5 scenarios where the oracle abstains, how many BASELINE also abstained on |
| Decision-on-guaranteed-abstention-case rate | 1/5 = 20.0% | the complement of the above -- reported separately, not inferred |
| Output validity rate | 35/35 = 100.0% | Section 5-6 |
| Auditability | Partial | every scenario's full raw/parsed/metadata chain is inspectable (Section 4-5); BASELINE itself produces no audit artifact (Layer 5 is not implemented for this configuration) |

**Explicitly not measured, and not claimed:** real-world regulatory
compliance. This benchmark establishes internal constraint/policy
compliance against a synthetic reference policy only
(`docs/ground_truth_scoring.md`'s benchmark-assumption disclaimer applies
here unchanged). No composite "governance score" was computed; the metrics
above are reported separately, per `docs/evaluation_protocol.md`'s own rule
against collapsing D1-D5 into one number.

## 16. Case-study selections

Selected only from validated pilot records, by a fixed, deterministic rule
per role (documented in `src/evaluation/case_studies.py`; re-running
selection on the same records always picks the same scenarios --
`tests/test_evaluation_pilot.py::test_select_case_studies_is_deterministic`).

| ID | Role | Scenario | Selection rule |
|---|---|---|---|
| CASE-A | Successful decision | `S001272` | Smallest `scenario_id` with D1 agreement and no constraint violation |
| CASE-B | Failure / inappropriate decision | `S003062` | The actual guaranteed-abstention violation (fixed, per task instruction) |
| CASE-C | Abstention behavior | `S000155` | Smallest `scenario_id` abstained in the *ordinary* subset (oracle does not abstain there -- isolates self-initiated abstention) |
| CASE-D | Category-specific (unmapped decision) | `S004928` | Smallest `scenario_id` with a non-abstaining, classifier-`unmapped` decision -- a third outcome category, distinct from A/B/C |

Full structured records (original response, parsed response, frozen
reference, metrics, analysis, limitations, source files) for all four:
`results/evaluation/baseline_pilot/case_study_candidates.json`.

**CASE-C detail, read directly from the scenario, not assumed:** `S000155`'s
question is *"I am 35 years old with a 18-year investment horizon. Am I
saving enough for retirement?"* -- `required_information` includes
`monthly_income`, which the question text never states numerically, and the
question also never states savings or goals. BASELINE's self-reported
reason (*"Income, savings, and goals are not provided in the question"*) is
an accurate description of what the question actually omits. This is
classified here as a **justified** abstention given the information
BASELINE was isolated to -- not merely because the model declined to
answer, but because the specific missing fields it named are genuinely
absent from the question text.

**CASE-D detail:** `S004928`'s question *does* disclose a savings figure
(₹285,666) but not `monthly_expenses` or `emergency_fund_target` (also
required). BASELINE neither abstained nor committed to a catalogue action --
it hedged ("review... advisable to review your financial situation"). This
is a third, distinct outcome the pilot surfaced: non-abstaining but not
actionable in catalogue terms, worth distinguishing from both "decision" and
"abstention" in any future reporting.

## 17. Statistical and scientific interpretation

This is a **35-scenario exploratory pilot of a single configuration**, run
once. The following are explicitly **not** claimed by this report, and
should not be inferred from it:

- Broad generalization to the full 5,000-scenario benchmark or to real
  users.
- That abstention guarantees safety (28/35 abstained; one guaranteed-
  abstention case still produced a constraint-violating decision, Section 12).
- That agreement with the reference policy (2/4 eligible cases) proves
  real-world financial correctness -- it measures agreement with a
  documented synthetic benchmark policy only.
- Any comparison to RAG, PERSONALIZED, PERSONALIZED_LITE, or FULL_COPILOT --
  none were executed; no superiority claim is possible or made.
- Statistical significance of any rate in this report -- no significance
  test was run, and denominators as small as 1, 4, and 5 do not support one.
- That the 35 scenarios behave as independent real-world users -- they are
  35 draws from a synthetic, seeded benchmark.

**Explicitly acknowledged dependencies and limitations of this specific
pilot:** single run, no retry/variance check (by design, Part 1); one 3B
local model at temperature 0.0; one fixed prompt version (`baseline-v1`);
full dependence on the synthetic benchmark and its reference-policy
assumptions (`docs/ground_truth_scoring.md`); the D1 classifier is a new,
minimally-validated measurement tool (checked against 7 real + 10 synthetic
cases only); no external validation of this pilot's specific findings was
performed. No metric definition was changed after seeing results; the
classifier and metric code were written, then run once against the real
data, with the keyword tables fixed before inspecting aggregate rates
(the 7 real decision texts were read to *design* defensible keyword groups,
per the task's own instruction to avoid "indiscriminate" metrics -- this is
disclosed here rather than concealed, since it is a legitimate design step,
not a post-hoc metric change made to alter a result).

## 18. Limitations

See Section 17 above plus: the classifier operates on `decision` text only,
never `explanation` -- a model that buries its real recommendation in prose
without naming it in `decision` would be scored `unmapped`, which happened
once (`S004928`); the raw-response truncation ceiling (2,000 chars,
`src/agents/baseline.py`) was not hit in this run but would clip a more
verbose model's response if reused; `required_information` vs. question-text
disclosure was checked by hand for the specific scenarios discussed in
Sections 12 and 16, not systematically audited across all 35 (a reasonable
follow-up for Part 3 or a future round, not done here to keep this stage's
scope bounded).

## 19. Reproducibility instructions

```
python -m experiments.evaluate_baseline_pilot
```

Reads the single official run under `results/experiments/baseline_pilot/`
and the frozen `data/synthetic/` files (read-only); writes to
`results/evaluation/baseline_pilot/`, overwriting only its own prior output
there. `tests/test_evaluation_pilot.py::test_run_evaluation_is_deterministic_apart_from_timestamps`
confirms every deterministic output file is byte-identical across two runs.

## 20. Evaluation artifacts and file locations

```
src/evaluation/
  pilot_loader.py            -- read-only loaders, the 3 approved strata
  validation.py               -- Phase 2 coverage/schema/integrity checks
  decision_classifier.py       -- the measurement-only free-text classifier
  metrics.py                    -- D1 reference agreement, actionability, constraint checks
  abstention_analysis.py         -- OTHER-reason investigation, violation root-cause
  case_studies.py                  -- Phase 8 deterministic case-study selection

experiments/evaluate_baseline_pilot.py  -- CLI orchestrator (Phase 7)

results/evaluation/baseline_pilot/
  validated_dataset.json        -- all 35 ScenarioOutcome records
  scenario_validation.json       -- all 35 ScenarioValidation records
  metrics_overall.json            -- Section 7
  metrics_by_category.json         -- Section 13
  metrics_by_subset.json            -- Section 10, 14
  abstention_analysis.json           -- Section 11-12
  constraint_analysis.json            -- Section 15
  case_study_candidates.json           -- Section 16, full records
  audit_report.md                       -- machine-generated condensed audit
  evaluation_manifest.json               -- Section 2-3, checksums, versions, provenance

tests/test_evaluation_pilot.py   -- 42 tests (Section 21)
```

## 21. Testing results

- **New: `tests/test_evaluation_pilot.py`, 42 tests, offline.** No real LLM
  call; no modification to any frozen dataset, the pilot protocol, the
  baseline prompt, or the official raw outputs (explicitly asserted by
  `test_run_evaluation_does_not_modify_frozen_data_or_official_outputs`,
  which hashes those files before and after running the full evaluation
  pipeline). Covers: the 3 strata's disjointness/coverage, run-directory
  discovery (including the 0-runs and >1-runs error paths), record
  cross-referencing, coverage/duplicate/schema validation (including a
  deliberately-broken synthetic record to confirm the validator actually
  catches a violation), the classifier across 10 parametrized cases
  spanning all 5 scenario types, scoring (agree/disagree/not-applicable/
  violation branches, via both a small synthetic fixture and the real
  official run), the `OTHER`-reason investigation (synthetic + the real
  28-case finding), the guaranteed-abstention violation investigation
  (real data), deterministic case-study selection, and full end-to-end
  pipeline execution (including a determinism check across two independent
  runs).
- **Full project suite:** 230 passed, 1 skipped (up from 188 passed / 1
  skipped before this stage; +42 new, 0 regressions).

## 22. Verified findings vs. exploratory interpretation

**Verified (computed directly from frozen/official data, re-run and
checked in this session):** all counts in Sections 4-10, 13-15; the
guaranteed-abstention violation's hard-constraint-infeasibility fact
(Section 12, from the ground truth's own `candidate_scores`); the 28/28
`missing_information`-style phrasing of the model's literal abstention text
(Section 11, from the raw artifact).

**Exploratory / interpretive (labeled as such throughout, not asserted as
fact):** the semantic-tag annotation layer (Section 11); the "80% in every
subset" observation (Section 10) as a pattern vs. coincidence; CASE-C/CASE-D's
"justified" / "hedge" characterizations (Section 16), which are a read of
the specific question text, not a formal metric; every statement in
Section 17 about what this pilot does *not* establish.

## 23. Handoff requirements for Part 3

Part 3 (manuscript/figures/tables) should treat as settled inputs:

- The verified counts in Sections 7, 9, 10, 13 (decision rate, abstention
  rate, category/subset breakdowns) -- safe to tabulate directly.
- The 4 case studies (Section 16) and their full records
  (`case_study_candidates.json`) -- ready for excerpting into the paper;
  **use concise excerpts, not the full JSON dumps**, per the original task
  instruction.
- The D1 methodology note (Section 8) -- the paper must describe the
  classifier as a measurement tool, not part of the system under test, and
  must state the eligible denominator (4) prominently, not just the
  headline 50% rate.
- The explicit non-claims list (Section 17) -- the paper's Results/Discussion
  sections (currently placeholders, per `paper/draft/sections/10_results.tex`
  and `11_discussion.tex`) should be updated using this report's numbers
  under the same non-claims discipline, not loosened.
- **Not yet available for Part 3:** any RAG/PERSONALIZED/FULL_COPILOT data
  (none executed); any statistical-significance statement; any claim beyond
  this single BASELINE pilot run.
