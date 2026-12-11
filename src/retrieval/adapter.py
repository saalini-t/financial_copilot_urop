"""The retrieval adapter: a stable interface between the existing BM25
retrieval infrastructure (`src.retrieval.bm25_index`, `src.retrieval.corpus`)
and any future agent, returning a structured, validated `EvidenceBundle` --
never a decision, a ranking of financial recommendations, or advice. No
new retrieval algorithm is implemented here (Stage C, section 6): this
module only wraps the existing, tested `BM25Index`.

Builds the corpus and BM25 index once per process (not per query), lazily
on first use, and caches the result -- mirroring the "one index per
process" design already sketched as `GroundingIndex` in
`docs/full_copilot_implementation_spec.md` section 4.5. This supersedes
that sketch's planned package location: Stage C's own instructions require
retrieval to stay decoupled from decision-engine/agent code, so this
adapter lives under `src/retrieval/`, not `src/decision_engine/`. A future
agent integration (Stage G) calls this adapter directly, or through a thin
wrapper, rather than reimplementing index management.
"""

from __future__ import annotations

from pathlib import Path

from src.retrieval.bm25_index import BM25_B, BM25_K1, BM25_VARIANT, BM25Index
from src.retrieval.corpus import build_corpus
from src.retrieval.evidence import EvidenceBundle, RetrievalStatus, RetrievedEvidence
from src.retrieval.provenance import corpus_fingerprint, get_document_provenance
from src.retrieval.validation import validate_evidence_bundle

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_RAW_DIR = REPO_ROOT / "data" / "external" / "financial_corpus" / "raw"


class RetrievalAdapter:
    def __init__(self, raw_dir: Path = DEFAULT_RAW_DIR):
        self._raw_dir = raw_dir
        self._index: BM25Index | None = None
        self._fingerprint: str | None = None
        self._load_error: str | None = None
        self._loaded = False

    def _ensure_loaded(self) -> None:
        """Builds the index at most once per adapter instance. A load
        failure (missing raw_dir, every document failing extraction, an
        unexpected exception) is recorded, never raised -- `retrieve()`
        turns it into an explicit UNAVAILABLE bundle instead."""
        if self._loaded:
            return
        self._loaded = True
        try:
            results = build_corpus(self._raw_dir)
        except Exception as exc:  # noqa: BLE001 -- any corpus-load failure becomes UNAVAILABLE, never a crash
            self._load_error = f"{type(exc).__name__}: {exc}"
            return

        chunks = [chunk for result in results for chunk in result.chunks]
        if not chunks:
            self._load_error = "corpus produced zero usable chunks (every document failed or was missing)"
            return

        self._index = BM25Index(chunks)
        self._fingerprint = corpus_fingerprint(results)

    def retrieve(self, query: str, top_k: int = 5) -> EvidenceBundle:
        self._ensure_loaded()
        retrieval_config = {"method": BM25_VARIANT, "k1": BM25_K1, "b": BM25_B}

        if self._index is None:
            return self._validated(
                EvidenceBundle(
                    query=query or "",
                    status=RetrievalStatus.UNAVAILABLE,
                    error_code="CORPUS_UNAVAILABLE",
                    error_detail=self._load_error,
                    requested_top_k=top_k,
                    retrieval_config=retrieval_config,
                )
            )

        try:
            results = self._index.query(query, top_k=top_k)
        except ValueError as exc:
            error_code = "INVALID_QUERY" if "query_text" in str(exc) else "INVALID_TOP_K"
            return self._validated(
                EvidenceBundle(
                    query=query or "",
                    status=RetrievalStatus.FAILURE,
                    error_code=error_code,
                    error_detail=str(exc),
                    requested_top_k=top_k,
                    retrieval_config=retrieval_config,
                    corpus_fingerprint=self._fingerprint,
                )
            )
        except Exception as exc:  # noqa: BLE001 -- any other failure becomes an explicit FAILURE status, never a crash
            return self._validated(
                EvidenceBundle(
                    query=query or "",
                    status=RetrievalStatus.FAILURE,
                    error_code="UNEXPECTED_ERROR",
                    error_detail=f"{type(exc).__name__}: {exc}",
                    requested_top_k=top_k,
                    retrieval_config=retrieval_config,
                    corpus_fingerprint=self._fingerprint,
                )
            )

        if not results:
            # Unreachable with this 60-chunk corpus -- BM25Index always
            # returns min(top_k, len(chunks)) results once top_k/query are
            # valid and len(chunks) > 0 (both already guaranteed above).
            # Kept as an explicit, tested status, not assumed impossible.
            return self._validated(
                EvidenceBundle(
                    query=query,
                    status=RetrievalStatus.NO_RESULTS,
                    requested_top_k=top_k,
                    retrieval_config=retrieval_config,
                    corpus_fingerprint=self._fingerprint,
                )
            )

        evidence = [self._to_evidence(result) for result in results]
        return self._validated(
            EvidenceBundle(
                query=query,
                status=RetrievalStatus.SUCCESS,
                evidence=evidence,
                total_retrieved=len(evidence),
                requested_top_k=top_k,
                retrieval_config=retrieval_config,
                corpus_fingerprint=self._fingerprint,
                corpus_provenance={"document_count": len({e.document_id for e in evidence})},
            )
        )

    def _to_evidence(self, result) -> RetrievedEvidence:
        doc_provenance = get_document_provenance(result.doc_id)
        page_number = int(result.chunk_id.rsplit("__p", 1)[1]) if "__p" in result.chunk_id else None
        return RetrievedEvidence(
            evidence_id=result.chunk_id,
            document_id=result.doc_id,
            chunk_id=result.chunk_id,
            source_title=doc_provenance.title,
            source_publisher=doc_provenance.publisher,
            source_url=doc_provenance.source_url,
            publication_date=doc_provenance.pdf_metadata_creation_date,
            document_version=doc_provenance.document_version,
            page_number=page_number,
            retrieved_text=result.text,
            retrieval_score=result.score,
            retrieval_rank=result.rank,
            retrieval_method=f"{BM25_VARIANT}(k1={BM25_K1}, b={BM25_B})",
            corpus_fingerprint=self._fingerprint,
            provenance={
                "licence_status": doc_provenance.licence_status,
                "publisher_confirmed": doc_provenance.publisher_confirmed,
                "retrieved_date": doc_provenance.retrieved_date,
            },
        )

    @staticmethod
    def _validated(bundle: EvidenceBundle) -> EvidenceBundle:
        """Raises iff this adapter itself produced an internally
        inconsistent bundle -- an invariant violation in this module's own
        code, never a caller-reachable input error (those are already
        FAILURE/UNAVAILABLE bundles by the time this runs)."""
        errors = validate_evidence_bundle(bundle)
        if errors:
            raise ValueError(f"RetrievalAdapter produced an invalid EvidenceBundle: {errors}")
        return bundle
