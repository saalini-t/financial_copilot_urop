# Retrieval Evaluation Framework (Stage I, Task 3, Step 4)

## Status

**Metric implementation: done.** `src/evaluation/retrieval_metrics.py`
(precision@K, recall@K, reciprocal rank/MRR, nDCG@K), tested with synthetic
worked examples in `tests/test_retrieval_metrics.py`.

**Real evaluation: done, but n=5 and explicitly exploratory.** No
large-scale human relevance annotation exists for this corpus. The only
human-verified relevance judgment in the repository is the 5-query set in
`tests/test_retrieval_bm25.py::MANUAL_QUERY_SET` (one query per scenario
type, each hand-checked against the actual extracted text, with the exact
page/chunk confirmed by `grep` before the test was written — see that
file's own docstring). `experiments/retrieval_relevance_evaluation.py`
restates that same 5-query set (kept in sync by
`tests/test_retrieval_evaluation.py::test_queries_match_the_hand_verified_test_set_exactly`)
and computes the four metrics above against the real BM25 index over the
real 60-chunk corpus — no fabricated queries, no fabricated judgments.

**Large-scale human annotation: pending, not performed.** Per the task's
own instruction ("If human annotations are required, prepare the
annotation template and report that the evaluation is pending"), this
stage prepares the template only
(`docs/paper_revision/stage_i/retrieval_relevance_annotation_template.csv`)
and does not run a larger study.

## The real n=5 result (reproducible, not a finding)

Run: `python -m experiments.retrieval_relevance_evaluation`. Output:
`docs/paper_revision/stage_i/retrieval_relevance_evaluation.json`, every
record labeled `"EXPLORATORY -- n=5, ..."`.

| Scenario type | k | precision@k | recall@k | reciprocal rank | nDCG@k |
|---|---|---|---|---|---|
| BUDGETING | 4 | 0.25 | 1.0 | 1.0 | 1.0 |
| DEBT_PRIORITIZATION | 3 | 0.333 | 1.0 | 1.0 | 1.0 |
| EMERGENCY_FUND | 3 | 0.333 | 1.0 | 1.0 | 1.0 |
| INVESTMENT_ALLOCATION | 3 | 0.333 | 1.0 | 1.0 | 1.0 |
| RETIREMENT | 3 | 0.333 | 0.333 | 0.333 | 0.235 |
| **Mean** | | **0.317** | **0.867** | **0.717 (MRR)** | **0.733** |

Why RETIREMENT is the outlier: it accepts any of 3 chunks (pages 17/19/21,
a calculation spanning several pages); only one of the three landed in the
top-3 this run, so its recall and nDCG take the single-relevant-chunk
denominator on the chin even though the test's own (looser) pass condition
— "at least one acceptable chunk in top-k" — is still satisfied. This is
not a new finding: it's the same limitation `tests/test_retrieval_bm25.py`
and `docs/dataset_cards/financial_corpus.md` already documented (no
stemming; a worked example spanning multiple pages has no single "the"
relevant chunk).

**What this number does and does not support:** it demonstrates the
metric functions are implemented correctly against real data, and that
each of the 5 hand-verified queries' best-matching content is retrievable.
It does **not** support any general claim about this corpus's or this
retrieval method's quality — n=5, one query per topic, cannot generalize.

## Annotation protocol for a real (larger) study

Not run. Template:
`docs/paper_revision/stage_i/retrieval_relevance_annotation_template.csv`.

Columns: `query_id, scenario_type, query_text, retrieved_rank, chunk_id,
document_id, retrieval_score, relevance_grade, annotator_id,
annotator_notes`.

Protocol, if run:

1. **Query set.** Draw a sample of real benchmark question texts (not
   invented queries) — e.g. 10-20 per scenario type from the frozen
   benchmark once it exists, or from the historical 35-scenario pilot's
   question text today.
2. **Pooling.** For each query, retrieve top-`k` (k=10 recommended, wider
   than the k the pipeline actually uses, so an annotator can judge
   results the system would have discarded too).
3. **Grading.** `relevance_grade`: 0 = not relevant, 1 = partially
   relevant/background, 2 = directly answers the query. Blank cells are
   filled by the annotator; this script never fills them.
4. **Annotators.** At least 2 independent annotators per query, to compute
   inter-annotator agreement (e.g. Cohen's kappa) before trusting the
   judgments — not run or estimated here.
5. **Computation.** Feed the completed CSV's `(chunk_id, relevance_grade)`
   pairs straight into `src/evaluation/retrieval_metrics.py`'s functions,
   grouped by `query_id`.

This is a protocol, not a schedule commitment — running it is future work,
not claimed as done.
