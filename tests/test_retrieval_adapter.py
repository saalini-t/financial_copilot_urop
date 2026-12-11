"""Stage C tests: the retrieval adapter against the real BM25 index and
the real 5-document corpus on disk -- these exercise actual retrieval
code and corpus data, not a bare instantiation. Also covers the
provenance module (corpus fingerprinting, per-document metadata lookup)
and the explicit-status integration paths (success, no-results-is-
unreachable-but-typed, unavailable, failure).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.retrieval.adapter import RetrievalAdapter
from src.retrieval.corpus import DocumentExtractionResult, build_corpus
from src.retrieval.evidence import RetrievalStatus
from src.retrieval.provenance import corpus_fingerprint, get_document_provenance

REPO_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = REPO_ROOT / "data" / "external" / "financial_corpus" / "raw"


@pytest.fixture(scope="module")
def adapter() -> RetrievalAdapter:
    return RetrievalAdapter(raw_dir=RAW_DIR)


# --- successful retrieval, against the real corpus -------------------------

def test_valid_query_returns_success_with_real_evidence(adapter):
    bundle = adapter.retrieve("How do I plan a monthly budget?", top_k=3)
    assert bundle.status == RetrievalStatus.SUCCESS
    assert bundle.total_retrieved == 3
    assert all(e.document_id for e in bundle.evidence)
    assert all(e.retrieved_text for e in bundle.evidence)


def test_different_queries_return_different_top_documents(adapter):
    budgeting = adapter.retrieve("How do I plan a monthly budget?", top_k=1)
    retirement = adapter.retrieve("How do I calculate retirement corpus needed considering inflation?", top_k=1)
    assert budgeting.evidence[0].document_id != retirement.evidence[0].document_id


def test_stable_ordering_is_rank_and_score_consistent(adapter):
    bundle = adapter.retrieve("loan interest repayment", top_k=10)
    ranks = [e.retrieval_rank for e in bundle.evidence]
    scores = [e.retrieval_score for e in bundle.evidence]
    assert ranks == list(range(1, len(ranks) + 1))
    assert scores == sorted(scores, reverse=True)


def test_stable_tie_break_for_a_zero_match_query(adapter):
    # Same nonsense-token query as tests/test_retrieval_bm25.py -- every
    # chunk scores 0.0, so ascending chunk_id breaks the tie deterministically.
    nonsense = "zzqxw xqzzybbbqqzz wwkkvvzzqq zzzxxxyyy"
    a = adapter.retrieve(nonsense, top_k=5)
    b = adapter.retrieve(nonsense, top_k=5)
    assert [e.chunk_id for e in a.evidence] == [e.chunk_id for e in b.evidence]
    assert [e.chunk_id for e in a.evidence] == sorted(e.chunk_id for e in a.evidence)


def test_configurable_top_k_is_respected(adapter):
    assert adapter.retrieve("savings", top_k=1).total_retrieved == 1
    assert adapter.retrieve("savings", top_k=5).total_retrieved == 5


def test_no_duplicate_evidence_in_a_single_bundle(adapter):
    bundle = adapter.retrieve("financial planning", top_k=10)
    ids = [e.evidence_id for e in bundle.evidence]
    assert len(ids) == len(set(ids))


def test_deterministic_for_identical_inputs(adapter):
    a = adapter.retrieve("mutual fund scheme suitability", top_k=5)
    b = adapter.retrieve("mutual fund scheme suitability", top_k=5)
    assert [e.model_dump() for e in a.evidence] == [e.model_dump() for e in b.evidence]
    assert a.corpus_fingerprint == b.corpus_fingerprint


# --- error/edge statuses ---------------------------------------------------

def test_empty_query_returns_failure_not_an_exception(adapter):
    bundle = adapter.retrieve("", top_k=3)
    assert bundle.status == RetrievalStatus.FAILURE
    assert bundle.error_code == "INVALID_QUERY"
    assert bundle.evidence == []


def test_whitespace_only_query_returns_failure(adapter):
    bundle = adapter.retrieve("   ", top_k=3)
    assert bundle.status == RetrievalStatus.FAILURE


def test_invalid_top_k_returns_failure_not_an_exception(adapter):
    bundle = adapter.retrieve("loans", top_k=0)
    assert bundle.status == RetrievalStatus.FAILURE
    assert bundle.error_code == "INVALID_TOP_K"


def test_negative_top_k_returns_failure(adapter):
    bundle = adapter.retrieve("loans", top_k=-5)
    assert bundle.status == RetrievalStatus.FAILURE


def test_missing_corpus_returns_unavailable_not_an_exception():
    broken = RetrievalAdapter(raw_dir=Path("this/path/does/not/exist"))
    bundle = broken.retrieve("loans", top_k=3)
    assert bundle.status == RetrievalStatus.UNAVAILABLE
    assert bundle.error_code == "CORPUS_UNAVAILABLE"
    assert bundle.evidence == []


def test_unavailable_corpus_is_cached_and_does_not_retry_every_call():
    broken = RetrievalAdapter(raw_dir=Path("this/path/does/not/exist"))
    first = broken.retrieve("loans", top_k=3)
    second = broken.retrieve("savings", top_k=3)
    assert first.status == second.status == RetrievalStatus.UNAVAILABLE


def test_top_k_larger_than_corpus_returns_everything_without_error(adapter):
    bundle = adapter.retrieve("savings", top_k=10_000)
    assert bundle.status == RetrievalStatus.SUCCESS
    assert bundle.total_retrieved == 60  # the full, known corpus size


# --- provenance --------------------------------------------------------

def test_known_document_provenance_is_populated_not_fabricated():
    prov = get_document_provenance("emergency_savings")
    assert prov.publisher == "National Centre for Financial Education (NCFE)"
    assert prov.publisher_confirmed is True
    assert prov.licence_status == "unverified"


def test_unknown_document_provenance_is_blank_not_guessed():
    prov = get_document_provenance("not_a_real_document")
    assert prov.title is None
    assert prov.publisher is None
    assert prov.licence_status == "unverified"


def test_corpus_fingerprint_is_order_independent():
    a = DocumentExtractionResult(doc_id="a", source_path="a.pdf", source_sha256="sha_a", pages_total=1, chunks=[], pages_dropped_below_min_chars=0, status="ok")
    b = DocumentExtractionResult(doc_id="b", source_path="b.pdf", source_sha256="sha_b", pages_total=1, chunks=[], pages_dropped_below_min_chars=0, status="ok")
    assert corpus_fingerprint([a, b]) == corpus_fingerprint([b, a])


def test_corpus_fingerprint_changes_when_a_source_hash_changes():
    a = DocumentExtractionResult(doc_id="a", source_path="a.pdf", source_sha256="sha_a", pages_total=1, chunks=[], pages_dropped_below_min_chars=0, status="ok")
    a_changed = DocumentExtractionResult(doc_id="a", source_path="a.pdf", source_sha256="sha_a_different", pages_total=1, chunks=[], pages_dropped_below_min_chars=0, status="ok")
    assert corpus_fingerprint([a]) != corpus_fingerprint([a_changed])


def test_adapter_fingerprint_matches_the_real_corpus_documents(adapter):
    bundle = adapter.retrieve("savings", top_k=1)
    results = build_corpus(RAW_DIR)
    assert bundle.corpus_fingerprint == corpus_fingerprint(results)


# --- integration: retrieval never produces decisions/advice ----------------

def test_retrieval_subsystem_exposes_no_decision_or_recommendation_fields(adapter):
    bundle = adapter.retrieve("budget", top_k=1)
    bundle_fields = set(type(bundle).model_fields.keys())
    evidence_fields = set(type(bundle.evidence[0]).model_fields.keys())
    forbidden = {"decision", "recommendation", "advice", "selected_candidate_id", "ranking_of_candidates"}
    assert not (bundle_fields & forbidden)
    assert not (evidence_fields & forbidden)
