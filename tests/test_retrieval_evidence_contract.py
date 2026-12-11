"""Stage C tests: the typed evidence contract (RetrievedEvidence,
EvidenceBundle) and the independent validation module -- construction
validity/invalidity, status conflation rejection, and the integrity checks
validation.py performs that the schema alone cannot."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from src.retrieval.evidence import EvidenceBundle, RetrievalStatus, RetrievedEvidence
from src.retrieval.validation import validate_evidence_bundle, validate_evidence_record


def _evidence(**overrides) -> RetrievedEvidence:
    defaults = dict(
        evidence_id="doc_a__p001",
        document_id="doc_a",
        chunk_id="doc_a__p001",
        retrieved_text="some retrieved text",
        retrieval_score=5.0,
        retrieval_rank=1,
        retrieval_method="BM25Okapi(k1=1.5, b=0.75)",
        corpus_fingerprint="abc123",
    )
    defaults.update(overrides)
    return RetrievedEvidence(**defaults)


# --- RetrievedEvidence / EvidenceBundle construction ----------------------

def test_valid_evidence_constructs():
    ev = _evidence()
    assert ev.evidence_id == "doc_a__p001"


def test_evidence_missing_optional_metadata_defaults_to_none_not_fabricated():
    ev = _evidence()
    assert ev.source_title is None
    assert ev.source_publisher is None
    assert ev.document_version is None


def test_success_bundle_requires_at_least_one_evidence_record():
    with pytest.raises(ValidationError, match="requires at least one evidence record"):
        EvidenceBundle(query="q", status=RetrievalStatus.SUCCESS, corpus_fingerprint="abc")


def test_success_bundle_rejects_an_error_code():
    with pytest.raises(ValidationError, match="must be None when status == SUCCESS"):
        EvidenceBundle(
            query="q", status=RetrievalStatus.SUCCESS, evidence=[_evidence()],
            corpus_fingerprint="abc", error_code="SOMETHING",
        )


def test_no_results_bundle_rejects_nonempty_evidence():
    with pytest.raises(ValidationError, match="must be empty when status == NO_RESULTS"):
        EvidenceBundle(query="q", status=RetrievalStatus.NO_RESULTS, evidence=[_evidence()])


def test_unavailable_bundle_requires_error_detail():
    with pytest.raises(ValidationError, match="error_detail is required when status == unavailable"):
        EvidenceBundle(query="q", status=RetrievalStatus.UNAVAILABLE)


def test_failure_bundle_requires_error_detail():
    with pytest.raises(ValidationError, match="error_detail is required when status == failure"):
        EvidenceBundle(query="q", status=RetrievalStatus.FAILURE, error_code="X")


def test_failure_bundle_rejects_nonempty_evidence():
    with pytest.raises(ValidationError, match="must be empty when status == failure"):
        EvidenceBundle(
            query="q", status=RetrievalStatus.FAILURE, error_detail="boom", evidence=[_evidence()],
        )


def test_valid_unavailable_bundle_constructs():
    bundle = EvidenceBundle(query="q", status=RetrievalStatus.UNAVAILABLE, error_code="CORPUS_UNAVAILABLE", error_detail="no corpus")
    assert bundle.evidence == []


# --- validate_evidence_record ---------------------------------------------

def test_valid_record_has_no_validation_errors():
    assert validate_evidence_record(_evidence()) == []


def test_record_with_mismatched_chunk_and_document_id_is_flagged():
    ev = _evidence(document_id="doc_a", chunk_id="doc_b__p001", evidence_id="doc_b__p001")
    errors = validate_evidence_record(ev)
    assert any("not consistent" in e for e in errors)


def test_record_with_empty_text_is_flagged():
    # retrieved_text has no min_length on the schema (empty string is a
    # valid *str*), so this exercises validation.py's own check, not a
    # schema constraint.
    ev = _evidence(retrieved_text="")
    errors = validate_evidence_record(ev)
    assert any("retrieved_text is empty" in e for e in errors)


def test_record_with_non_finite_score_is_flagged():
    ev = RetrievedEvidence(
        evidence_id="doc_a__p001", document_id="doc_a", chunk_id="doc_a__p001",
        retrieved_text="text", retrieval_score=float("nan"), retrieval_rank=1,
        retrieval_method="BM25Okapi", corpus_fingerprint="abc",
    )
    errors = validate_evidence_record(ev)
    assert any("not finite" in e for e in errors)


# --- validate_evidence_bundle ---------------------------------------------

def test_valid_bundle_has_no_validation_errors():
    bundle = EvidenceBundle(
        query="q", status=RetrievalStatus.SUCCESS,
        evidence=[_evidence(retrieval_rank=1, retrieval_score=5.0), _evidence(retrieval_rank=2, retrieval_score=3.0, evidence_id="doc_a__p002", chunk_id="doc_a__p002")],
        corpus_fingerprint="abc",
    )
    assert validate_evidence_bundle(bundle) == []


def test_bundle_with_duplicate_evidence_ids_is_flagged():
    bundle = EvidenceBundle(
        query="q", status=RetrievalStatus.SUCCESS,
        evidence=[_evidence(retrieval_rank=1), _evidence(retrieval_rank=2)],
        corpus_fingerprint="abc",
    )
    errors = validate_evidence_bundle(bundle)
    assert any("duplicate evidence_id" in e for e in errors)


def test_bundle_with_non_sequential_ranks_is_flagged():
    bundle = EvidenceBundle(
        query="q", status=RetrievalStatus.SUCCESS,
        evidence=[_evidence(retrieval_rank=1, evidence_id="a", chunk_id="doc_a__p001"), _evidence(retrieval_rank=3, evidence_id="b", chunk_id="doc_a__p002")],
        corpus_fingerprint="abc",
    )
    errors = validate_evidence_bundle(bundle)
    assert any("not sequential" in e for e in errors)


def test_bundle_with_increasing_scores_is_flagged():
    bundle = EvidenceBundle(
        query="q", status=RetrievalStatus.SUCCESS,
        evidence=[
            _evidence(retrieval_rank=1, retrieval_score=1.0, evidence_id="a", chunk_id="doc_a__p001"),
            _evidence(retrieval_rank=2, retrieval_score=5.0, evidence_id="b", chunk_id="doc_a__p002"),
        ],
        corpus_fingerprint="abc",
    )
    errors = validate_evidence_bundle(bundle)
    assert any("not non-increasing" in e for e in errors)


def test_success_bundle_without_fingerprint_is_flagged():
    # Constructed by bypassing the model's own validator intent via
    # model_construct (we're testing validation.py's independent check,
    # not re-testing the EvidenceBundle schema's own validator).
    bundle = EvidenceBundle.model_construct(
        query="q", status=RetrievalStatus.SUCCESS, evidence=[_evidence()],
        error_code=None, error_detail=None, total_retrieved=1, requested_top_k=1,
        retrieval_config={}, corpus_fingerprint=None, corpus_provenance={},
    )
    errors = validate_evidence_bundle(bundle)
    assert any("corpus_fingerprint is required" in e for e in errors)
