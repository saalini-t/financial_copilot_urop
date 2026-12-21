"""Stage I, Task 3, Step 4: the one REAL retrieval-relevance evaluation this
project currently has evidence for.

Reuses the 5-query, hand-verified relevance set from
tests/test_retrieval_bm25.py::MANUAL_QUERY_SET (one query per scenario type,
each checked by hand against the actual extracted text -- exact page/chunk
confirmed by grep, not assumed). Restated here, not imported from the test
file, so this script and that test can change independently; a desync is
caught by test_retrieval_evaluation.py, which asserts this script's queries
match that set exactly.

n=5 is far too small to publish as a retrieval-quality result. This script
exists to (a) give an honest, reproducible number from real, human-checked
data rather than nothing, and (b) demonstrate the metric functions against
real queries before a larger annotation study (see
docs/paper_revision/stage_i/retrieval_relevance_annotation_template.csv)
produces enough judgments for one. Every output is labeled accordingly.

No model call. No frozen artifact is read for writing.
"""

from __future__ import annotations

import json
from pathlib import Path

from src.evaluation.retrieval_metrics import ndcg_at_k, precision_at_k, recall_at_k, reciprocal_rank
from src.retrieval.bm25_index import BM25Index
from src.retrieval.corpus import build_corpus

REPO_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = REPO_ROOT / "data" / "external" / "financial_corpus" / "raw"
OUTPUT = REPO_ROOT / "docs" / "paper_revision" / "stage_i" / "retrieval_relevance_evaluation.json"

LABEL = (
    "EXPLORATORY -- n=5, one hand-verified query per scenario type "
    "(source: tests/test_retrieval_bm25.py::MANUAL_QUERY_SET). Not a "
    "publishable retrieval-quality result; see "
    "docs/paper_revision/stage_i/retrieval_relevance_annotation_template.csv "
    "for the larger human-annotation study this would require."
)

#: Restated from tests/test_retrieval_bm25.py::MANUAL_QUERY_SET. Relevance
#: is binary and chunk-level, exactly as hand-verified there: 1 for the
#: confirmed chunk_id(s), 0 for every other chunk in the 60-chunk corpus.
QUERIES = [
    {
        "scenario_type": "BUDGETING",
        "query": "How do I plan a monthly budget and separate essential from extra expenses?",
        "relevant_chunk_ids": {"budgeting_how_to_plan_your_budget__p003"},
        "top_k": 4,
    },
    {
        "scenario_type": "DEBT_PRIORITIZATION",
        "query": "Should I take a new loan to pay off an existing loan?",
        "relevant_chunk_ids": {"debt_fl_loans__p004"},
        "top_k": 3,
    },
    {
        "scenario_type": "EMERGENCY_FUND",
        "query": "Why should I keep an emergency fund for unexpected expenses?",
        "relevant_chunk_ids": {"emergency_savings__p003"},
        "top_k": 3,
    },
    {
        "scenario_type": "INVESTMENT_ALLOCATION",
        "query": "What type of mutual fund scheme is suitable for retired people seeking regular income?",
        "relevant_chunk_ids": {"investment_investor_guide__p006"},
        "top_k": 3,
    },
    {
        "scenario_type": "RETIREMENT",
        "query": "How do I calculate how much money I need for retirement considering inflation?",
        "relevant_chunk_ids": {
            "retirement_retirement_planning__p017",
            "retirement_retirement_planning__p019",
            "retirement_retirement_planning__p021",
        },
        "top_k": 3,
    },
]


def _index() -> BM25Index:
    chunks = [chunk for result in build_corpus(RAW_DIR) for chunk in result.chunks]
    return BM25Index(chunks)


def evaluate(index: BM25Index) -> dict:
    per_query = []
    for case in QUERIES:
        k = case["top_k"]
        results = index.query(case["query"], top_k=max(k, 10))
        ranked_ids = [r.chunk_id for r in results]
        relevant = case["relevant_chunk_ids"]
        ranked_grades = [1 if cid in relevant else 0 for cid in ranked_ids]
        ideal_grades = [1] * len(relevant) + [0] * (len(ranked_ids) - len(relevant))
        per_query.append({
            "scenario_type": case["scenario_type"],
            "query": case["query"],
            "k": k,
            "precision_at_k": precision_at_k(ranked_ids, relevant, k),
            "recall_at_k": recall_at_k(ranked_ids, relevant, k),
            "reciprocal_rank": reciprocal_rank(ranked_ids, relevant),
            "ndcg_at_k": ndcg_at_k(ranked_grades, ideal_grades, k),
        })

    def _mean(key: str) -> float | None:
        values = [q[key] for q in per_query if q[key] is not None]
        return sum(values) / len(values) if values else None

    return {
        "label": LABEL,
        "n_queries": len(per_query),
        "per_query": per_query,
        "mean_precision_at_k": _mean("precision_at_k"),
        "mean_recall_at_k": _mean("recall_at_k"),
        "mrr": _mean("reciprocal_rank"),
        "mean_ndcg_at_k": _mean("ndcg_at_k"),
    }


def main() -> dict:
    result = evaluate(_index())
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    main()
