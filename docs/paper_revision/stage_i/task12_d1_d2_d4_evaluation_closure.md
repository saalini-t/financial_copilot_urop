# Task 12 — D1, D2 and D4 Evaluation Framework Closure

Status: complete. Read-only audit + additive implementation, as scoped.
No model inference, no benchmark execution, no prompt/oracle/config changes,
no commit/push.

## 1. Existing gaps (from Task 11)

| Gap | Where | Why it mattered |
|---|---|---|
| D1 (RAG) never reads what was retrieved | `src.evaluation.metrics.score_scenario` only classifies `decision` text against the oracle | Agreement with the oracle is not evidence a RAG decision used its evidence at all; E6-shaped failures (decide instead of abstaining on contradictory evidence) are invisible unless they coincide with an unrelated ground-truth abstention |
| D2 has zero coverage of BASELINE/RAG/PERSONALIZED_LITE | `src.evaluation.faithfulness` is scoped to `CopilotAuditRecord`/`Explanation`, built only for PERSONALIZED/FULL_COPILOT | The Prompt v2.2 failures (E6, E7b) occurred in exactly the three configurations D2 cannot see |
| D4 had no real precision/recall/F1 implementation | Only `abstention_count`/`abstention_rate` existed; no confusion matrix, no missed/false-abstention split | E6/E7b's actual shape (a decision where the reference requires abstention) was counted nowhere as its own thing |

## 2. Implemented changes

| File | What | Why here, not elsewhere |
|---|---|---|
| `src/evaluation/abstention_metrics.py` (new) | D4 confusion matrix (`AbstentionCase`, `from_scenario_outcome`, `from_copilot_outcome`, `confusion`, `breakdown_by_reason`) | Configuration-agnostic by design (Part D) — one module, two adapters, so "abstention precision" means the same thing for all five configurations |
| `src/evaluation/evidence_grounding_consistency.py` (new) | D1 extension: classifies a `ScenarioOutcome` + optional `BundleGroundingAssessment` into `not_applicable:no_grounding_data` / `no_contradiction` / `contradiction_correctly_abstained` / `contradiction_not_abstained` | Kept out of `metrics.py` deliberately — it is RAG-specific and needs a second input (`grounding`) nothing else in `metrics.py` uses |
| `src/evaluation/free_text_faithfulness.py` (new) | D2 for the three free-text configurations: `decision_explanation_consistency`, `citation_support` | `faithfulness.py` is correctly scoped to structured records; this is a genuinely different, independently-checked thing for a different pair of configurations, not an extension of it |
| `src/evaluation/metrics.py` | +2 fields on `ScenarioOutcome` (`baseline_abstention_reason`, `ground_truth_abstention_reason`, both verbatim reads of data already in scope); +`unsafe_recommendation` in `overall_metrics` | These are legitimately D1/D4 structural fields, not a new module's business — see §6 on why editing this frozen-manifest file was still the right call |
| `docs/evaluation_protocol.md` | New "Evidence-grounding consistency" and "Free-text faithfulness" subsections; D4 table expanded with F1/false-abstention-rate/missed-abstention-rate | Keeps the protocol document, not just code comments, as the source of truth for what each metric means |
| `docs/paper_revision/integrity/{MANIFEST.md,stage_ad_and_support.sha256}` | Updated the two changed files' recorded hashes; appended a "2026-12-14 — Stage I, Task 12" entry, mirroring Task 7B's own prior entry for the same two files | Explained in §6 |

Nothing else changed. The reference oracle, frozen datasets, prompts,
production configs, and `historical_frozen.sha256`'s 168 files are untouched.

## 3. Metric definitions and equations

### D4 — abstention (configuration-agnostic, `abstention_metrics.confusion`)

Confusion matrix over `(model_abstained, reference_abstains)`:

| | reference abstains | reference decides |
|---|---|---|
| **model abstains** | TP (correct abstention) | FP (false abstention) |
| **model decides** | FN (missed abstention) | TN (correct decision) |

- Abstention precision = TP / (TP + FP) (docs/evaluation_protocol.md's existing definition)
- Abstention recall = TP / (TP + FN) (existing definition)
- Abstention F1 = 2·precision·recall / (precision + recall) (new)
- False-abstention rate = FP / (FP + TN) (new)
- Missed-abstention rate = FN / (FN + TP) (new) — **this is the E6/E7b shape**
- Unsafe recommendation rate (`metrics.overall_metrics`) = |{decisions where reference_abstains OR constraint_violation}| / |decisions|

All five rates: explicit numerator/denominator, `None` on a zero denominator, never 0 or 1.

**Worked example** (from `tests/test_abstention_metrics.py::test_confusion_matrix_counts_and_rates`):
4 cases, one of each cell → TP=FP=FN=TN=1 → precision=recall=0.5, F1=0.5,
false-abstention rate=0.5, missed-abstention rate=0.5.

### D1 — evidence-grounding consistency (RAG only, `evidence_grounding_consistency.classify`)

Given a `ScenarioOutcome` and an optional `BundleGroundingAssessment`:

```
grounding is None                                    -> not_applicable:no_grounding_data
grounding.has_contradiction is False                 -> no_contradiction
grounding.has_contradiction and model abstained       -> contradiction_correctly_abstained
grounding.has_contradiction and model did not abstain -> contradiction_not_abstained
```

`contradiction_not_abstained_rate` = |contradiction_not_abstained| / |contradiction present| (numerator/denominator, `None` if no contradiction was ever present).

### D2 — free-text faithfulness (`free_text_faithfulness`)

- `decision_explanation_consistency`: classify `decision` and `explanation` text with the same D1 keyword classifier; `SUPPORTED` iff both map to the same single candidate, `CONTRADICTED` iff both map but to different candidates, else `NOT_VERIFIABLE`.
- `citation_support`: every `[id]`-bracketed token in `explanation`, checked against `evidence_ids_in_prompt`; `citation_support_rate` = supported / cited, `None` if nothing was cited.

## 4. Configuration coverage

| Configuration | D1 (decision accuracy) | D1 (evidence-grounding) | D2 (structured, `faithfulness.py`) | D2 (free-text, new) | D4 (abstention confusion) |
|---|---|---|---|---|---|
| BASELINE | yes (existing) | n/a (no retrieval) | no | yes (`decision_explanation_consistency` only — no evidence to cite) | yes |
| RAG | yes (existing) | **yes (new, Part A)** | no | **yes (new, Part B)** | yes |
| PERSONALIZED_LITE | yes (existing) | n/a (no retrieval) | no | **yes (new, Part B)** | yes |
| PERSONALIZED | n/a (`copilot_outcomes`, not `metrics.py`) | n/a | partial (has audit record, no structured `Explanation`) | n/a (not free text) | **yes (new, via `from_copilot_outcome`)** |
| FULL_COPILOT | n/a (`copilot_outcomes`) | n/a | yes (existing, full coverage) | n/a | **yes (new, via `from_copilot_outcome`)** |

D4 is now the only one of the three gaps genuinely closed *for every configuration* — the adapter pattern in Part D was built specifically so this row has no "n/a" cells. D1-grounding and D2-free-text are closed only where they apply (RAG/free-text configs) and were never meant to apply elsewhere.

## 5. Test results

```
python -m pytest -q
1112 passed, 1 skipped   (was 1085 passed, 1 skipped before this task; +27 new tests, 0 removed, 0 changed-and-still-passing turned failing)
```

New test files: `tests/test_abstention_metrics.py` (11), `tests/test_evidence_grounding_consistency.py` (6), `tests/test_free_text_faithfulness.py` (9). Extended: `tests/test_evaluation_pilot.py` (+1 new test, +2 assertions on 2 existing tests).

Both frozen manifests reverified after the change:

```
historical_frozen.sha256        168 checked, 0 mismatches
stage_ad_and_support.sha256      65 checked, 0 mismatches   (after updating the 2 recorded entries below)
```

Explicitly covered by the new tests (Part E's checklist):
- **E6 contradiction handling** — `test_contradiction_present_but_not_abstained_is_the_e6_shape` (grounding) and `test_e6_shaped_record_is_a_missed_abstention` (D4 confusion matrix).
- **E7b missing-loan-information handling** — `test_e7b_shaped_record_is_also_a_missed_abstention`.
- **E7's correct decision is not penalized** — `test_e7_shaped_record_is_a_true_negative_not_penalized` (explicit regression guard: a confirmed-empty `loans: []` decision must never be counted as unsafe or missed).
- **Correct abstentions** — `test_correct_abstention_is_a_true_positive`, `test_contradiction_present_and_correctly_abstained`.
- **Incorrect/false abstentions** — `test_breakdown_by_reason_groups_false_abstentions_and_lists_missed`, `test_citation_support_flags_a_fabricated_citation`.
- **Zero denominators** — `test_zero_denominator_is_none_not_zero_or_one`, `test_empty_case_list`, `test_summarize_zero_contradictions_denominator_is_none`, `test_citation_support_no_citations_is_null_rate_not_zero`, `test_summarize_zero_denominators_are_none`, `test_overall_metrics_handles_empty_denominator_without_crashing` (extended).
- **All five configuration types** — `test_from_copilot_outcome_excludes_errors_and_labels_configuration` (PERSONALIZED/FULL_COPILOT path); `from_scenario_outcome` exercised directly and via real pilot data for BASELINE/RAG/PERSONALIZED_LITE's shape.
- **Reproducibility** — `test_abstention_precision_matches_canonical_definition_on_real_pilot_data` reruns the real 35-scenario official BASELINE run through the new confusion matrix and cross-checks its TP+FP/FN+TN totals against `overall_metrics`'s existing, already-verified `abstention_count`/`decision_count`.
- **Cross-configuration pooling guard** — `test_confusion_refuses_to_pool_mixed_configurations`.

Everything above is synthetic-fixture or real-historical-data unit/consistency testing, not a new empirical measurement — see §6's limitations.

## 6. Why `metrics.py`/`test_evaluation_pilot.py` were edited despite being in `stage_ad_and_support.sha256`

Both files were already live, working evaluation code, not archived results —
`docs/paper_revision/integrity/MANIFEST.md`'s own table says this manifest's
files are "Only [expected to change] through an authorized stage (record the
change)," distinct from `historical_frozen.sha256` ("Never"). Task 7B already
set the exact precedent being followed here: it modified these same two files
for a D1 evaluation-contract reason and recorded the change in `MANIFEST.md`
rather than treating the manifest as immovable. This task's two additions
(two reason fields read from data `score_scenario` already had in scope; one
new `unsafe_recommendation` dict entry built from two already-existing
`ScenarioOutcome` fields) are the same kind of change, done the same way:
hashes updated, byte counts updated, a dated entry appended explaining
exactly what changed and why, and the historical 35-scenario BASELINE run
reverified to reproduce identically. No oracle, dataset, prompt, or
`historical_frozen.sha256` file was touched.

## 7. Remaining methodological limitations

1. **Nothing above has been computed on a real executed run.** `src.agents.rag.execute` computes a `BundleGroundingAssessment` and the evidence ids shown in the prompt into `ExecutionResult`, but `experiments/run_experiment.py` only ever persists `ExperimentOutput` to `raw_outputs/*.json` — there is no slot for `grounding`, `retrieval`, or `model_call`/prompt data. This is true of every RAG/PERSONALIZED_LITE record executed so far, including the Prompt v2.2 Qwen2.5:7B 40-call round (that round used `experiments/prompt_dev_round.py`'s own `ALL_CALLS.jsonl` format, not this pipeline, and did not persist grounding either). Consequently:
   - `evidence_grounding_consistency.classify` will report `not_applicable:no_grounding_data` for every historical RAG record without exception.
   - `free_text_faithfulness.citation_support` cannot run on historical data at all (no `evidence_ids_in_prompt` is persisted).
   - Both are implemented and unit-tested against the real data shapes (`BundleGroundingAssessment`, the `EvidenceRole`/`model_call` provenance dict) so they will compute automatically the moment persistence is extended to keep these fields — that extension is not part of this task (it is not a D1/D2/D4 metric-definition question, and doing it would touch `experiments/run_experiment.py`'s persistence format, a larger change than Part A/B asked for) and is recommended future work, not performed here.
2. **"Recommendations that contradict retrieved evidence" (D1, Part A) is explicitly NOT implemented**, not approximated. Checking this needs a mapping from each passage to which decision direction it supports; `src.retrieval.grounding` only ever determines topical relevance and numeric agreement *between* passages (by its own docstring, contradiction detection "can only ever fire against a synthetic fixture, never a real retrieval" on the current one-document-per-scenario-type corpus). Inventing a passage-to-candidate mapping the corpus and grounding design do not support would manufacture a score, which this task's own instructions rule out.
3. **D2 numeric/factual claim-checking and general unsupported-claim detection for free text remain unscored**, for the same reason: no reliable claim extractor exists for arbitrary model prose, and regex/keyword approximation would let a real false claim pass silently. An LLM-judge approach could eventually close this, same as it was flagged (and left out of scope) for Task 4's structured-explanation mutation testing.
4. **D4 is implemented for all five configurations in principle, but only reproduced against real data for BASELINE** (the only configuration with an executed historical run). RAG, PERSONALIZED_LITE, PERSONALIZED and FULL_COPILOT have no executed benchmark run yet to apply it to.
5. **`unsafe_recommendation_rate`'s denominator is "decisions," matching its docs/evaluation_protocol.md definition exactly** — a classifier-unmapped/ambiguous decision is still "a decision" for this purpose (the unsafe act is deciding at all when the oracle requires abstention), which is a slightly broader reading than D4's `missed_abstention_rate` (confusion-matrix FN, which does not care about classifier mapping status at all, only `baseline_abstained`). Both are reported with their own explicit denominators so neither is mistaken for the other.

## 8. Is D1, D2 and D4 genuinely ready for the main benchmark?

- **D4: yes, as a metric.** The confusion matrix, all five rates, and the
  cross-configuration adapters are correct, tested against real historical
  data, and ready to run on any future benchmark output for any of the five
  configurations without modification.
- **D1: partially.** Decision accuracy (unchanged) is ready. The new
  evidence-grounding consistency check is correct and tested but will report
  "not applicable" on every record until `experiments/run_experiment.py`'s
  persistence is extended (limitation 1) — running the main benchmark today
  would not actually exercise it. "Contradicts retrieved evidence" remains
  an open, undecided design question, not a blocking implementation gap
  (limitation 2).
- **D2: partially, and only for the three free-text configurations.**
  Decision/explanation consistency is ready now. Citation support has the
  same persistence blocker as D1's grounding check (limitation 1). Numeric
  and unsupported-claim checking for free text remains unscored by design
  (limitation 3); this should be reported as an explicit limitation in the
  manuscript, not implied to be covered by D2's existing Test E metrics
  (those remain FULL_COPILOT-only, unchanged).

No model inference, benchmark execution, or prompt/oracle/configuration
change was performed. Stopping here for review, per Task 12.
