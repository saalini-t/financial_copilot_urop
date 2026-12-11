"""Typed evidence contract for the retrieval subsystem (Stage C).

Distinct from, and not a replacement for, the leaner, configuration-
agnostic `src.models.artifacts.Evidence` that `ExperimentOutput` ultimately
carries -- that frozen schema has no room for the retrieval-specific
provenance (title, publisher, page, retrieval rank/score/method, corpus
fingerprint) this module exists to validate. Converting a `RetrievedEvidence`
into an `Evidence` is a future agent-integration concern (Stage G), not
performed by anything here; nothing in this module imports
`src.models.artifacts`, and nothing here makes a financial decision, ranks
a recommendation, or generates advice -- it only structures retrieved text.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field, model_validator


class RetrievalStatus(str, Enum):
    """Four statuses, never conflated: a successful retrieval, a
    successful retrieval that found nothing, a corpus/index that could not
    be loaded at all, and an error during the retrieval call itself."""

    SUCCESS = "success"
    NO_RESULTS = "no_results"
    UNAVAILABLE = "unavailable"
    FAILURE = "failure"


class RetrievedEvidence(BaseModel):
    """One retrieved chunk, with every provenance field this 5-document
    corpus actually supports. A field the corpus cannot support (e.g. no
    page *range*, since chunking is one page per chunk; no confirmed
    edition for 4 of 5 documents) is left `None`, never fabricated --
    see `src.retrieval.provenance`."""

    evidence_id: str = Field(description="Stable, unique within a corpus build -- the chunk_id")
    document_id: str
    chunk_id: str
    source_title: str | None = None
    source_publisher: str | None = None
    source_url: str | None = None
    publication_date: str | None = Field(
        default=None, description="PDF metadata creation date -- not a verified real-world publication date"
    )
    document_version: str | None = None
    page_number: int | None = None
    retrieved_text: str
    retrieval_score: float
    retrieval_rank: int = Field(ge=1)
    retrieval_method: str
    corpus_fingerprint: str
    provenance: dict = Field(default_factory=dict)


class EvidenceBundle(BaseModel):
    """The result of one retrieval call. `evidence` is empty for every
    status except SUCCESS -- a FAILURE or UNAVAILABLE bundle must never be
    mistaken for "ran fine, found nothing" (NO_RESULTS)."""

    query: str
    status: RetrievalStatus
    error_code: str | None = None
    error_detail: str | None = None
    evidence: list[RetrievedEvidence] = Field(default_factory=list)
    total_retrieved: int = 0
    requested_top_k: int | None = None
    retrieval_config: dict = Field(default_factory=dict)
    corpus_fingerprint: str | None = None
    corpus_provenance: dict = Field(default_factory=dict)
    retrieved_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @model_validator(mode="after")
    def _status_fields_are_not_conflated(self) -> "EvidenceBundle":
        if self.status == RetrievalStatus.SUCCESS:
            if not self.evidence:
                raise ValueError("status == SUCCESS requires at least one evidence record")
            if self.error_code is not None or self.error_detail is not None:
                raise ValueError("error_code/error_detail must be None when status == SUCCESS")
        elif self.status == RetrievalStatus.NO_RESULTS:
            if self.evidence:
                raise ValueError("evidence must be empty when status == NO_RESULTS")
            if self.error_code is not None or self.error_detail is not None:
                raise ValueError("error_code/error_detail must be None when status == NO_RESULTS")
        else:  # UNAVAILABLE or FAILURE
            if self.evidence:
                raise ValueError(f"evidence must be empty when status == {self.status.value}")
            if self.error_detail is None:
                raise ValueError(f"error_detail is required when status == {self.status.value}")
        return self
