"""src/evaluation/retrieval_metrics.py. Synthetic worked examples only --
not a retrieval-quality result; see test_retrieval_evaluation.py for the
one real (hand-verified, n=5) evaluation this project has."""

from __future__ import annotations

from src.evaluation.retrieval_metrics import ndcg_at_k, precision_at_k, recall_at_k, reciprocal_rank


def test_precision_at_k_worked_example():
    ranked = ["a", "b", "c", "d", "e"]
    assert precision_at_k(ranked, {"a", "c"}, k=5) == 2 / 5
    assert precision_at_k(ranked, {"a", "c"}, k=2) == 0.5
    assert precision_at_k(ranked, {"z"}, k=3) == 0.0


def test_precision_at_k_invalid_k_is_none_not_zero():
    assert precision_at_k(["a"], {"a"}, k=0) is None
    assert precision_at_k(["a"], {"a"}, k=-1) is None


def test_recall_at_k_worked_example():
    ranked = ["a", "b", "c"]
    assert recall_at_k(ranked, {"a", "c", "z"}, k=3) == 2 / 3
    assert recall_at_k(ranked, {"a"}, k=1) == 1.0
    assert recall_at_k(ranked, {"a"}, k=0) == 0.0


def test_recall_at_k_no_relevant_ids_is_none_not_zero():
    assert recall_at_k(["a", "b"], set(), k=2) is None


def test_reciprocal_rank_worked_example():
    assert reciprocal_rank(["a", "b", "c"], {"b"}) == 1 / 2
    assert reciprocal_rank(["a", "b", "c"], {"a"}) == 1.0
    assert reciprocal_rank(["a", "b", "c"], {"z"}) == 0.0


def test_ndcg_at_k_perfect_ranking_is_one():
    assert ndcg_at_k([3, 2, 1], [3, 2, 1], k=3) == 1.0


def test_ndcg_at_k_reversed_ranking_is_less_than_one():
    value = ndcg_at_k([1, 2, 3], [3, 2, 1], k=3)
    assert 0.0 < value < 1.0


def test_ndcg_at_k_nothing_relevant_is_none_not_zero():
    assert ndcg_at_k([0, 0, 0], [0, 0, 0], k=3) is None
