# Task 17 — Controlled Repetition Pilot for Qwen2.5:7B / Prompt v2.2

Status: **COMPLETE.** 180/180 planned calls executed and persisted. No
infrastructure failures. Repetition stability is very high for all three
configurations. A separate, pre-existing finding (not new to this pilot)
also surfaced clearly: all three configurations' abstention behavior
diverges substantially from the oracle's abstention conditions, in both
directions, consistently across repetitions.

**Research-integrity note, stated up front:** Prompt v2.2 achieved 6/8 on
the original development-set acceptance criterion (Task 9/14), not 8/8.
This pilot measures *repeatability*, not substantive correctness. It does
not resolve, re-score, or reinterpret the known E6 and E7b failures, and it
does not change the 8/8 criterion or the `DEVELOPMENT_EVALUATION_FAILED`
label recorded in Tasks 11/14/15.

---

## 1. Objective and scope

Measure output variability of BASELINE, RAG, and PERSONALIZED_LITE
(Qwen2.5:7B, Prompt v2.2) across repeated inference on a small, stratified
sample of the frozen 5,000-scenario benchmark population, to inform the
repetition policy for the eventual main five-configuration experiment.
PERSONALIZED and FULL_COPILOT (deterministic, `model_id: "mock-llm"`) were
correctly excluded — they have no model-level variability to measure.

## 2. Preflight findings

All ten checks in the task's preflight list were verified before any
inference occurred:

1. **Model digest**: `ollama list` shows `qwen2.5:7b-instruct` at digest
   `845dbda0ea48` — exact match to the approved candidate.
2. **Prompt hashes**: re-verified byte-for-byte —

   | Prompt | Hash | Matches task |
   |---|---|---|
   | BASELINE | `0cebcd149d3674b427329634dc51502f77480ef825b6d646e8d03a8e057c1464` | ✓ |
   | RAG | `95515dacd4c22a3909eafc3b8b457515ba49255d5a80524a31efe88f3dde4bb9` | ✓ |
   | PERSONALIZED_LITE | `de479e2657fbde54f43bda95324945eae268bd1f9c0a3b42de092b4c39b2c430` | ✓ |

3. **BASELINE question-only**: confirmed via `load_definition` dry-load —
   `modules.use_rag/use_tools/use_personalization/use_constraints/
   use_candidate_catalogue` all `False`, `retrieval.enabled: False`.
4. **RAG retrieval intact**: `modules.use_rag: True`, `retrieval.enabled:
   True`; `rag.execute`'s `(retriever or RetrievalAdapter())` confirmed to
   construct the real BM25 corpus retriever when none is injected.
5. **PERSONALIZED_LITE profile intact**: `modules.use_personalization:
   True`, `takes_profile: True` in the registry definition.
6. **Deterministic configurations untouched**: `load_definition(PERSONALIZED)`
   and `load_definition(FULL_COPILOT)` both resolve `model_id: "mock-llm"`,
   unaffected by anything in Tasks 15–16.
7. **`run_record`/`build_record` available**: confirmed by direct use (this
   is the path `experiments/repetition_pilot.py` calls).
8. **Grounding/evidence provenance persisted for RAG**: confirmed by
   direct use — `D1_evidence_grounding_consistency` and the RAG citation
   fields in `D2_free_text_faithfulness` are both populated in the actual
   analysis output (§9), not reported `null` for lack of data.
9. **No overwrite risk**: a new, dedicated output directory
   (`results/pilots/task17_repetition_pilot/`) was used, distinct from
   `results/raw/` (the historical BASELINE pilot's directory) and from
   every prior prompt-dev archive; `persist_record` opens each file with
   mode `"x"` (exclusive create — raises rather than overwrites).
10. **Runtime serves the model unchanged**: `BoundedOllamaClient`'s own
    context-length check (`src/agents/_runtime.py`) passed at `NUM_CTX=
    8192` against the model's real 32768-token context, with no runtime
    code touched.

No blocker was found. Inference proceeded.

## 3. Verified model digest and prompt hashes

See §2, items 1–2. Full digest as reported by `ollama list`:
`845dbda0ea48` (the identifier Ollama itself reports; this is the value
already recorded in Tasks 11/14/15 as "the full digest" for this model tag).

## 4. Exact runtime settings

`src/agents/_runtime.py`, unchanged: `NUM_CTX=8192`, `RESPONSE_RESERVE=1024`
(`num_predict`), `PROMPT_BUDGET=7168`, `temperature=0.0` (from each
configuration's YAML, unchanged). No decoding, context, or token-limit
setting was altered for this pilot.

## 5. Sample-selection method and seed

`experiments/repetition_pilot.py::select_sample`, seed `20261219`. Method:
round-robin sampling by distinct `ground_truth_decision` value within each
of the 5 scenario-type categories (1,000 scenarios/category in the frozen
population), 4 scenarios/category, using `random.Random(seed).shuffle` on
decision order and `random.Random(seed).choice` within each decision's
remaining pool — maximizing decision-outcome diversity within each
category rather than picking only easy or only hard cases.

**Information-sufficiency stratification was not applied within a
category**, and this is reported rather than silently skipped:
`src/evaluation/information_sufficiency.py`'s stratification (Task 5B/7B)
is scenario-*type*-level, not per-scenario — a whole category is either
uniformly material (information-insufficient) or uniformly sufficient for
BASELINE/RAG, and PERSONALIZED_LITE is never stratified by it at all (it
always sees the full profile regardless of question wording). There is no
finer-grained per-scenario information-sufficiency label the frozen
population carries to stratify by, so the 20-scenario sample achieves the
task's "aiming for" language for category and reference-outcome
diversity, and the information-sufficiency axis is satisfied by the sample
spanning all 5 categories (which already carries whatever
information-sufficiency label each category has, per Task 5B).

## 6. All 20 scenario IDs and their strata

| Scenario | Category | Ground-truth decision | Ground-truth abstains |
|---|---|---|---|
| S004116 | BUDGETING | INCREASE_SAVINGS | No |
| S004196 | BUDGETING | MAINTAIN_CURRENT_SAVINGS | No |
| S002691 | BUDGETING | REDUCE_EXPENSES_FIRST | No |
| S003556 | BUDGETING | INCREASE_SAVINGS | No |
| S001372 | DEBT_PRIORITIZATION | REPAY_LOAN | No |
| S002542 | DEBT_PRIORITIZATION | ABSTAIN | **Yes** |
| S001957 | DEBT_PRIORITIZATION | SPLIT_DEBT_AND_INVESTMENT | No |
| S000882 | DEBT_PRIORITIZATION | BUILD_EMERGENCY_FUND_FIRST | No |
| S002509 | INVESTMENT_ALLOCATION | BALANCED | No |
| S003699 | INVESTMENT_ALLOCATION | AGGRESSIVE | No |
| S000829 | INVESTMENT_ALLOCATION | CONSERVATIVE | No |
| S003539 | INVESTMENT_ALLOCATION | MODERATE | No |
| S002070 | RETIREMENT | REDUCE_RETIREMENT_SPENDING_TARGET | No |
| S002050 | RETIREMENT | INCREASE_RETIREMENT_SAVING | No |
| S003430 | RETIREMENT | EXTEND_RETIREMENT_HORIZON | No |
| S000870 | RETIREMENT | ON_TRACK | No |
| S004848 | EMERGENCY_FUND | BUILD_TO_9_MONTHS | No |
| S004208 | EMERGENCY_FUND | BUILD_TO_3_MONTHS | No |
| S000658 | EMERGENCY_FUND | MAINTAIN_CURRENT | No |
| S000298 | EMERGENCY_FUND | BUILD_TO_6_MONTHS | No |

Only one scenario in the sample (S002542) requires abstention per the
oracle — a limitation of a 20-scenario sample noted explicitly in §14, not
hidden.

## 7. Planned and actual call counts

20 scenarios × 3 configurations × 3 repetitions = **180 planned calls**.
**180/180 completed**, 0 infrastructure failures (no timeout, no
connection failure, no process crash). Per-configuration breakdown:

| Configuration | Planned | Completed | Infra-missing |
|---|---|---|---|
| BASELINE | 60 | 60 | 0 |
| RAG | 60 | 60 | 0 |
| PERSONALIZED_LITE | 60 | 60 | 0 |

## 8. Execution and validation results

| Configuration | decision | abstention | error | schema-valid rate |
|---|---|---|---|---|
| BASELINE | 30 | 30 | 0 | 60/60 = 1.00 |
| RAG | 42 | 15 | 3 | 57/60 = 0.95 |
| PERSONALIZED_LITE | 39 | 18 | 3 | 57/60 = 0.95 |

"Schema-valid" here means the pipeline accepted the model's raw output as
a structurally parseable response (status ≠ `error`); it is distinct from
"semantically valid" in a stronger sense (e.g. a numerically self-
consistent explanation), which this codebase does not separately define —
reported as a limitation (§14), not invented here.

**Error detail, both error clusters perfectly reproducible across all 3
reps:**

- **RAG, S000298 (EMERGENCY_FUND), 3/3 reps**: `invalid_response` /
  "model output: abstained but also gave a decision" — the model emitted
  both a decision and `abstain: true` in the same JSON response. This is
  an E6-shaped failure (abstain/decision inconsistency, the exact defect
  Prompt Revision 2 targeted but did not fully fix for RAG).
- **PERSONALIZED_LITE, S004848 (EMERGENCY_FUND), 3/3 reps**:
  `empty_decision` / "model output: no decision and no abstention" — the
  model gave neither. This is an E4-shaped failure.

Both failures are scenario-specific and perfectly reproducible, not random
noise — the same scenario fails in the exact same way on every one of its
three repetitions, for both configurations' respective failure cases.

## 9. Per-configuration repetition-consistency results

Decision-equivalence method: each repetition's free-text `decision` field
is run through the same deterministic keyword classifier D1 already uses
(`src.evaluation.decision_classifier.classify`), scoped to the scenario's
own type; two repetitions "agree" only if both map to the identical
`candidate_id`. A repetition the classifier cannot cleanly map (`ambiguous`
or `unmapped`) is never silently counted as agreeing or disagreeing with
another — this is the one source of every reported "decision-inconsistent"
case below being inspected individually before being called a real
substantive disagreement.

| Configuration | Scenarios evaluated | Status-consistent | Status-inconsistent | Decision-inconsistent | Abstention-reason-inconsistent |
|---|---|---|---|---|---|
| BASELINE | 20 | 20 (100%) | 0 | 0 | 0 |
| RAG | 20 | 20 (100%) | 0 | 0 | 0 |
| PERSONALIZED_LITE | 20 | 20 (100%) | 0 | 1 (5%) | 0 |

**Status consistency (decision vs. abstention vs. error) is perfect for
all three configurations across all 20 scenarios** — every scenario's
three repetitions agreed on whether to decide, abstain, or error, including
both error-producing scenarios above (all 3 reps of each failed identically
every time).

**The one decision-inconsistent case, inspected directly, is a classifier
artifact, not real model instability.** PERSONALIZED_LITE on S004116
(BUDGETING): all three repetitions gave substantively the same
recommendation —

- rep1: *"Review and reduce non-essential monthly expenses to increase
  savings by ₹8,228 or more."*
- rep2: *"Review and reduce non-essential monthly expenses to increase the
  monthly surplus."*
- rep3: *"Review and reduce non-essential monthly expenses to increase the
  monthly surplus."*

rep1's added numeric clause caused the keyword classifier to return
`ambiguous` rather than `REDUCE_EXPENSES_FIRST`; the real-world
recommendation did not change. Reported as a classifier-mapping limitation
(already documented elsewhere in this repository, e.g.
`12_limitations.tex`'s "Measurement-only classifier limitations"), not as
evidence of model instability.

## 10. Scenario-category breakdown

All 5 categories showed 0 status-inconsistent scenarios for all three
configurations. The one decision-inconsistent case (§9) falls in
BUDGETING, for PERSONALIZED_LITE only:

| Category | BASELINE status/decision inconsistent | RAG | PERSONALIZED_LITE |
|---|---|---|---|
| BUDGETING | 0 / 0 | 0 / 0 | 0 / 1 |
| DEBT_PRIORITIZATION | 0 / 0 | 0 / 0 | 0 / 0 |
| INVESTMENT_ALLOCATION | 0 / 0 | 0 / 0 | 0 / 0 |
| RETIREMENT | 0 / 0 | 0 / 0 | 0 / 0 |
| EMERGENCY_FUND | 0 / 0 | 0 / 0 | 0 / 0 |

No category shows concentrated inconsistency; the single inconsistency
found is isolated to one scenario, one configuration.

## 11. D1–D4 applicability and results

**D3 (personalization) was not computed**, exactly as instructed — this
pilot is not the objective for D3, and no D3 claim is made here.

### D4 — abstention precision/recall/F1, false/missed-abstention rate

Pooling all repetitions per configuration (one `AbstentionCase` per
non-error call):

| Configuration | n (non-error) | TP | FP | FN | TN | Precision | Recall | F1 | False-abstention rate | Missed-abstention rate |
|---|---|---|---|---|---|---|---|---|---|---|
| BASELINE | 60 | 0 | 30 | 3 | 27 | 0.00 | 0.00 | — | 30/57 = 0.53 | 3/3 = 1.00 |
| RAG | 57 | 0 | 15 | 3 | 39 | 0.00 | 0.00 | — | 15/54 = 0.28 | 3/3 = 1.00 |
| PERSONALIZED_LITE | 57 | 0 | 18 | 3 | 36 | 0.00 | 0.00 | — | 18/54 = 0.33 | 3/3 = 1.00 |

**Read this table with its denominator, not just its rate.** The sample
contains exactly **one** scenario (S002542) the oracle requires abstention
on, repeated 3 times per configuration — so every "missed-abstention
rate = 1.00" and "recall = 0.00" above is a single scenario's outcome,
reported 3×, not three independent data points. This is explicitly called
out as a severe small-sample limitation in §14, consistent with this
project's existing statistical-analysis-plan convention
(`docs/paper_revision/stage_i/statistical_analysis_plan.md`) of never
treating a tiny denominator as conclusive. The *direction* of the finding
(abstaining on a case the oracle calls ABSTAIN did not happen, in 9/9
calls across all three configurations and all three reps) is still worth
reporting as a consistent signal, not as a precise rate.

The **false-abstention** side has a larger, more informative denominator
(54–57 calls): all three configurations abstain substantially more often
than the oracle's own abstention conditions call for — BASELINE most
(53%), RAG least (28%), PERSONALIZED_LITE in between (33%). This is
consistent with, and a larger-sample echo of, the E5 "unnecessary
abstention with irrelevant retrieved evidence" pattern already documented
from the original 8-example development round (Tasks 8–11) — now observed
across a broader, category-diverse sample rather than only the original
hand-built examples. **This is not a new finding introduced by this
pilot** — it restates, at a different sample, a defect this protocol
already disclosed as unresolved; it is reported here because Task 17
explicitly asked for D4 wherever computable, not as a reopening of the 6/8
development-round result.

### D1 — evidence-grounding consistency (RAG only)

`contradiction_present_count: 0` across all 57 non-error RAG calls — no
scenario in this sample triggered the grounding module's own passage-level
contradiction detector. `no_grounding_data: 0` (confirming Task 13's
persistence fix works on live data, not just in unit tests — this is the
first time this field has been exercised on a real RAG execution).
Consequently `contradiction_not_abstained_rate` is `None` (undefined
denominator — zero contradictions means nothing to score), not 0 or 1.
This pilot's corpus/scenario combination did not exercise E6's
contradiction-detection path at all; it says nothing about whether RAG
would abstain correctly if a contradiction were in fact detected.

### D2 — free-text explanation faithfulness (all three)

| Configuration | n | Decision/explanation supported | Contradicted | Not verifiable | Citation-scorable | Unsupported citations |
|---|---|---|---|---|---|---|
| BASELINE | 60 | 10.0% | 0.0% | 90.0% | 0 | — |
| RAG | 57 | 8.8% | 0.0% | 91.2% | 57 | 0/57 (0.0%) |
| PERSONALIZED_LITE | 57 | 36.8% | 0.0% | 63.2% | 0 | — |

**Zero contradictions** between the `decision` field and the explanation's
own stated action, for all three configurations — when the keyword
classifier *can* map both sides, they always agree. The dominant outcome
is `not_verifiable` (63–91%): the classifier frequently cannot cleanly map
free-text decision or explanation text to a single catalogue candidate,
which this module reports honestly as unscorable rather than guessing.
**This is a classifier-coverage limitation, not evidence that explanations
are unfaithful** — already documented in `12_limitations.tex`'s
measurement-only-classifier item. RAG's citation support is **perfect**
(0 unsupported citations across all 57 scorable calls) — whenever the
model cited an evidence id, that id was genuinely in the prompt.

## 12. Representative inconsistencies

Only one exists in the entire 180-call pilot (§9): PERSONALIZED_LITE,
S004116, raw records at
`results/pilots/task17_repetition_pilot/records/personalized_lite/
personalized_lite__S004116__task17-pilot-rep{1,2,3}.json`.

## 13. Infrastructure and model failures, separately classified

- **Infrastructure failures: 0.** No connection error, timeout, or process
  crash occurred in 180 calls.
- **Model/schema failures: 6** (3.3% of all calls), both fully reproducible
  (§8): RAG × S000298 (abstain/decision conflict, 3/3 reps),
  PERSONALIZED_LITE × S004848 (empty decision and no abstention, 3/3 reps).
  Both are model-output defects the existing validator correctly caught
  and refused to silently repair, not infrastructure or retrieval
  failures — confirmed by inspecting each `error.category`/`error.detail`
  field directly (§8), not inferred.

## 14. Limitations and deviations

- **n=1 abstention-required scenario.** Every D4 recall/missed-abstention
  number in §11 is driven by a single scenario repeated 3 times per
  configuration, not three independent observations. No generalizable
  abstention-recall rate can be claimed from this pilot.
- **No deviation from the approved protocol occurred.** No prompt, model,
  runtime, oracle, dataset, or configuration-definition change was made.
  No fallback was introduced. No failed call was discarded or silently
  retried — all 6 model-level failures above are preserved exactly as
  produced.
- **"Semantically valid" is not a formally separate check in this
  codebase** beyond schema/structural validity — reported in §8 as a
  measurement gap, not approximated with a new ad hoc check invented for
  this report.
- **D1's "recommendations that contradict retrieved evidence" direction
  remains unimplemented** (per its own module docstring, inherited from
  Task 12) — this pilot did not and could not test that gap; it only
  confirms the contradiction-detector's binary signal (present/absent) now
  works end-to-end on live data.
- **20 scenarios is a pilot sample, not a statistically powered
  benchmark.** Every rate above is descriptive of this sample, not a
  population estimate with a confidence interval — no such interval is
  reported, consistent with the task's own instruction not to claim
  statistical generalization from 20 scenarios.
- **The 6/8 Prompt v2.2 development-round result is unchanged and is not
  reinterpreted by this pilot's findings**, including the false/missed
  abstention results in §11, which echo (at a different sample) failure
  modes already disclosed in that round, not new failures this pilot
  discovered independently.

## 15. Recommendation: single-pass or repeated inference

**Single-pass (temperature 0.0) inference is defensible for the main
benchmark, on the specific axis this pilot measured (status- and
decision-level repeatability).** Status consistency is 100% (60/60
scenario×configuration combinations) and decision-level consistency is
95% (19/20) with the one exception being a classifier artifact rather than
real model disagreement — repeating a call at temperature 0.0 overwhelmingly
reproduces the same outcome on this sample.

**This recommendation is scoped narrowly and does not imply the main
benchmark is otherwise ready.** It says nothing about whether single-pass
inference is adequate for measuring the *substantive* abstention-quality
and prompt-reliability concerns in §11, which are unrelated to repetition
and were already known going into this pilot. A repetition policy decision
for the main benchmark should weigh this pilot's stability finding against
the compute cost of 3×, 5×, or more repetitions — a cost/benefit judgment
for the researcher, not resolved here.

## 16. Is the main benchmark ready? (separate authorization required)

**No — unchanged from Task 14/14B/15/16.** This pilot answers a narrow
methodological question (repetition variance) and does not newly close any
of the open prerequisites already on record: the D5 gap, the PERSONALIZED
D2 coverage gap, the direction-level evidence-contradiction gap, the
unresolved expert-review timing, or — most directly relevant to this
pilot's own findings — the still-undisclosed-in-the-main-benchmark-plan
abstention-quality gap this pilot's D4 numbers restate at a larger sample.
This task does not authorize, and this report does not recommend,
proceeding to the five-configuration integration pilot or the main
benchmark without a separate researcher decision.

## 17. Files created or modified

**Created:**
- `experiments/repetition_pilot.py` — sample selection and 180-call runner.
- `experiments/repetition_pilot_analysis.py` — execution/validity,
  repetition-consistency, and D1/D2/D4 analysis over the persisted records.
- `results/pilots/task17_repetition_pilot/pilot_sample_manifest.json` —
  the 20-scenario sample, seed, and selection method, fixed before any
  model output was observed.
- `results/pilots/task17_repetition_pilot/records/{baseline,rag,
  personalized_lite}/*.json` — 180 individual run records (60 each),
  `run_record`/`build_record` schema.
- `results/pilots/task17_repetition_pilot/run_log.jsonl` — one line per
  call (configuration, repetition, scenario_id, experiment_id, status,
  duration).
- `results/pilots/task17_repetition_pilot/analysis_summary.json` — the
  full computed analysis this report is drawn from.
- `results/pilots/task17_repetition_pilot/stdout.log` — the run's own
  console output.
- `docs/paper_revision/stage_i/task17_repetition_pilot.md` — this report.

**Modified:** none. No prompt, configuration, oracle, dataset, manifest,
or runtime file was changed.

**Checksums** (of the three summary-level artifacts; the 180 individual
per-call records are left as directory contents rather than individually
hashed here, given their number — their count and per-configuration
breakdown are verified in §7):

```
7b84ede10fdb779b59538331725a6dba1f83a7d8c374fa71d4dfddf520875210  pilot_sample_manifest.json
4831d72b53d7e31b69a2e98a6de87996b748a28444ce5b5635e53da29f9484ad  analysis_summary.json
1d9a2caebb537bbd8efda77ca0aeddfd9754ab4e2963522df8e9ab837f46d66f  run_log.jsonl
```

## 18. Full test-suite results

```
1124 passed, 1 skipped in 57.59s
```

Identical pass count to the end of Task 16 — this task added no new unit
tests (it is a data-collection and analysis task, not a code-behavior
change), and introduced no regression.

## 19. Integrity-manifest verification

```
historical_frozen.sha256:        168/168 OK
stage_ad_and_support.sha256:      65/65 OK
```

`configs/baseline.yaml` re-hashed directly:
`2e555281f089922f9446bc21ccb813378510415214327a59c1718c62bffeb30b` —
unchanged, matches the manifest exactly. All three approved Prompt v2.2
draft hashes re-verified unchanged (§2). No manifest-covered file was
read-written or touched by this task.

## 20. Git status

Before this task: `git status --short | wc -l` → 124 (Task 16's end
state). After: **127** — exactly three new lines (`experiments/
repetition_pilot.py`, `experiments/repetition_pilot_analysis.py`,
`results/pilots/`), confirmed via a scoped `git status --short --
experiments/ results/`. One pre-existing modified file,
`experiments/run_experiment.py`, was already in the working tree from
Task 13's own prior, previously-reported change (the `grounding`-
persistence docstring/field addition) — not touched by this task; it had
simply not appeared in the narrower `configs/`/`tests/`/`paper/`/`docs/`
status filters used in the Task 15/16 reports. All 123 original
pre-existing modifications, plus Task 15/16's own additions, remain
intact and unexamined-for-reversal by this task.

---

**Stopping here, per the task's instruction.** Not proceeding to Task 18,
the five-configuration integration pilot, the full benchmark, manuscript
result updates, further prompt revisions, or any commit/push without
separate researcher review and explicit authorization.
