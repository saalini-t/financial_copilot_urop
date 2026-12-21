"""Stage I, Task 3, Step 4: generic retrieval-quality metrics.

Precision@K, recall@K, reciprocal rank (for MRR) and nDCG@K, computed
against a caller-supplied relevance judgment -- this module holds no
corpus, no query set and no judgments of its own. It cannot be run on
anything without a relevance judgment to score against; see
`experiments/retrieval_relevance_evaluation.py` for the only two judgment
sources this project actually has (a 5-query hand-verified set, and a
pending larger human-annotation protocol), and why a third, fabricated one
is not an option.
"""

from __future__ import annotations

import math


def precision_at_k(ranked_ids: list[str], relevant_ids: set[str], k: int) -> float | None:
    """None iff k <= 0 -- there is nothing to rank; never silently 0."""
    if k <= 0:
        return None
    top_k = ranked_ids[:k]
    if not top_k:
        return 0.0
    return sum(doc_id in relevant_ids for doc_id in top_k) / len(top_k)


def recall_at_k(ranked_ids: list[str], relevant_ids: set[str], k: int) -> float | None:
    """None iff there are no relevant ids at all -- a 0 would misreport
    "nothing relevant exists" as "we found none of it"."""
    if not relevant_ids:
        return None
    if k <= 0:
        return 0.0
    found = sum(doc_id in relevant_ids for doc_id in ranked_ids[:k])
    return found / len(relevant_ids)


def reciprocal_rank(ranked_ids: list[str], relevant_ids: set[str]) -> float:
    """0.0 (not None) when nothing relevant was found in the ranking --
    MRR's own definition treats a miss as a 0 contribution, not undefined."""
    for rank, doc_id in enumerate(ranked_ids, start=1):
        if doc_id in relevant_ids:
            return 1.0 / rank
    return 0.0


def _dcg(grades: list[int], k: int) -> float:
    return sum(grade / math.log2(i + 2) for i, grade in enumerate(grades[:k]))


def ndcg_at_k(ranked_grades: list[int], ideal_grades: list[int], k: int) -> float | None:
    """`ranked_grades`: the relevance grade (0 = irrelevant, higher = more
    relevant) of each result in the order actually returned.
    `ideal_grades`: every grade the judgment assigns, in best-possible
    order (usually just sorted descending). None iff the ideal DCG is 0 --
    nothing in the judgment is relevant, so nDCG is undefined, not 0."""
    ideal = _dcg(sorted(ideal_grades, reverse=True), k)
    if ideal == 0.0:
        return None
    return _dcg(ranked_grades, k) / ideal
