"""Hand-verified, per-document provenance for the 5-document financial
corpus, transcribed from `docs/dataset_cards/financial_corpus.md`'s content
audit (round 1/round 2) -- never inferred from filename or hosting URL
alone, matching that audit's own methodology. Each `title` is additionally
cross-checked against that document's own page-1 extracted text (see
`data/external/financial_corpus/index/chunks.json`), not copied from the
dataset card's section headings.

A doc_id missing from `DOCUMENT_PROVENANCE` gets a blank record (every
field `None`/the default) rather than a guess -- this corpus has exactly 5
primary documents; nothing here invents a 6th.

Every document's `licence_status` is `"unverified"`: the dataset card
states, for all 5, "no terms stated on the document or the e-library page"
-- this module does not and must not claim otherwise.
"""

from __future__ import annotations

import hashlib

from pydantic import BaseModel

from src.retrieval.corpus import DocumentExtractionResult


class DocumentProvenance(BaseModel):
    title: str | None = None
    publisher: str | None = None
    publisher_confirmed: bool = False
    source_url: str | None = None
    pdf_metadata_creation_date: str | None = None
    document_version: str | None = None
    licence_status: str = "unverified"
    retrieved_date: str | None = None


DOCUMENT_PROVENANCE: dict[str, DocumentProvenance] = {
    "budgeting_how_to_plan_your_budget": DocumentProvenance(
        title="How To Plan your Budget for a Month?",
        publisher=None,
        publisher_confirmed=False,
        source_url="https://ncfe.org.in/wp-content/uploads/2024/02/how-to-plan-your-budget.pdf",
        pdf_metadata_creation_date="2015-01-20",
        retrieved_date="2026-10-20",
    ),
    "debt_fl_loans": DocumentProvenance(
        title="Financial Literacy: Loans",
        publisher="National Centre for Financial Education (NCFE)",
        publisher_confirmed=True,
        source_url="https://ncfe.org.in/wp-content/uploads/2023/12/fl-loans.pdf",
        pdf_metadata_creation_date="2017-01-12",
        retrieved_date="2026-10-21",
    ),
    "emergency_savings": DocumentProvenance(
        title="Financial Literacy: Savings",
        publisher="National Centre for Financial Education (NCFE)",
        publisher_confirmed=True,
        source_url="https://ncfe.org.in/wp-content/uploads/2023/12/fl-savings.pdf",
        pdf_metadata_creation_date="2017-01-13",
        retrieved_date="2026-10-20",
    ),
    "investment_investor_guide": DocumentProvenance(
        title="Making Mutual Funds Work For You",
        publisher="Association of Mutual Funds in India (AMFI)",
        publisher_confirmed=True,
        source_url="https://ncfe.org.in/wp-content/uploads/2023/12/Investor-Guide.pdf",
        pdf_metadata_creation_date="2008-07-07",
        document_version="third edition",
        retrieved_date="2026-10-20",
    ),
    "retirement_retirement_planning": DocumentProvenance(
        title="The Palace School, Retirement Planning",
        publisher="The Palace School (narrative/competition template; non-institutional)",
        publisher_confirmed=False,
        source_url="https://ncfe.org.in/wp-content/uploads/2023/12/Retirement-Planning.pdf",
        pdf_metadata_creation_date="2022-12-19",
        retrieved_date="2026-10-20",
    ),
}


def get_document_provenance(doc_id: str) -> DocumentProvenance:
    """Returns a blank DocumentProvenance for an unrecognized doc_id --
    never raises, never guesses field values."""
    return DOCUMENT_PROVENANCE.get(doc_id, DocumentProvenance())


def corpus_fingerprint(extraction_results: list[DocumentExtractionResult]) -> str:
    """Deterministic fingerprint of corpus state: sha256 over each
    document's own (doc_id, source_sha256), sorted by doc_id so build
    order never affects the fingerprint. Changes iff a source PDF's bytes
    change or a document is added/removed/fails -- not on every build."""
    digest = hashlib.sha256()
    for result in sorted(extraction_results, key=lambda r: r.doc_id):
        digest.update(f"{result.doc_id}:{result.source_sha256}".encode("utf-8"))
    return digest.hexdigest()
