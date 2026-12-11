"""Evidence-bundle and per-record integrity validation. Never modifies
what it validates -- returns a list of violation strings (empty = valid).
Checks what `RetrievedEvidence`/`EvidenceBundle`'s own Pydantic schema
cannot: cross-field consistency (chunk_id vs. document_id), cross-record
consistency within a bundle (duplicate IDs, rank sequencing, score
ordering), and the SUCCESS-requires-a-fingerprint invariant.
"""

from __future__ import annotations

import math

from src.retrieval.evidence import EvidenceBundle, RetrievalStatus, RetrievedEvidence


def validate_evidence_record(evidence: RetrievedEvidence) -> list[str]:
    errors: list[str] = []
    if not evidence.evidence_id:
        errors.append("evidence_id is empty")
    if not evidence.document_id:
        errors.append("document_id is empty")
    if not evidence.chunk_id:
        errors.append("chunk_id is empty")
    if not evidence.retrieved_text:
        errors.append("retrieved_text is empty")
    if evidence.chunk_id and evidence.document_id and not evidence.chunk_id.startswith(evidence.document_id):
        errors.append(f"chunk_id {evidence.chunk_id!r} is not consistent with document_id {evidence.document_id!r}")
    if not math.isfinite(evidence.retrieval_score):
        errors.append(f"retrieval_score is not finite (got {evidence.retrieval_score!r})")
    return errors


def validate_evidence_bundle(bundle: EvidenceBundle) -> list[str]:
    errors: list[str] = []
    for evidence in bundle.evidence:
        errors.extend(f"{evidence.evidence_id}: {e}" for e in validate_evidence_record(evidence))

    ids = [e.evidence_id for e in bundle.evidence]
    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    if duplicates:
        errors.append(f"duplicate evidence_id values: {duplicates}")

    ranks = [e.retrieval_rank for e in bundle.evidence]
    if ranks != list(range(1, len(ranks) + 1)):
        errors.append(f"retrieval_rank values are not sequential starting at 1: {ranks}")

    scores = [e.retrieval_score for e in bundle.evidence]
    if scores != sorted(scores, reverse=True):
        errors.append(f"retrieval_score values are not non-increasing with rank: {scores}")

    if bundle.status == RetrievalStatus.SUCCESS and not bundle.corpus_fingerprint:
        errors.append("corpus_fingerprint is required when status == SUCCESS")

    return errors
