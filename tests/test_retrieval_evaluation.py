"""experiments/retrieval_relevance_evaluation.py: the one real (n=5,
hand-verified) retrieval-relevance evaluation this project has evidence
for. Software tests only -- running main() here is a reproducibility
check, not a reported result."""

from __future__ import annotations

from experiments.retrieval_relevance_evaluation import QUERIES, evaluate, _index
from tests.test_retrieval_bm25 import MANUAL_QUERY_SET


def test_queries_match_the_hand_verified_test_set_exactly():
    """Guards against the two query sets silently drifting apart -- this
    script restates tests/test_retrieval_bm25.py::MANUAL_QUERY_SET rather
    than importing it, precisely so a change to one doesn't silently
    change the other without this test catching it."""
    by_scenario = {c["scenario_type"]: c for c in MANUAL_QUERY_SET}
    assert {c["scenario_type"] for c in QUERIES} == set(by_scenario)
    for case in QUERIES:
        source = by_scenario[case["scenario_type"]]
        assert case["query"] == source["query"]
        assert case["top_k"] == source.get("top_k", 3)
        expected = source.get("acceptable_chunk_ids") or {source["expected_chunk_id"]}
        assert case["relevant_chunk_ids"] == expected


def test_every_query_finds_its_relevant_chunk_in_the_real_corpus():
    result = evaluate(_index())
    assert result["n_queries"] == 5
    for query_result in result["per_query"]:
        # test_retrieval_bm25.py's own pass condition is "at least one
        # acceptable chunk in top-k", not "every acceptable chunk" -- the
        # RETIREMENT query accepts any of 3 chunks, so its recall can be
        # as low as 1/3 while still satisfying that condition.
        assert query_result["recall_at_k"] > 0.0
        assert query_result["reciprocal_rank"] > 0.0


def test_result_is_explicitly_labeled_exploratory_not_a_finding():
    result = evaluate(_index())
    assert "EXPLORATORY" in result["label"]
    assert "n=5" in result["label"]
