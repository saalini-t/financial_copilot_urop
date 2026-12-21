"""Stage I, Task 3: src/retrieval/grounding.py.

Synthetic fixtures only -- clearly labeled where used, per the task's own
restriction that synthetic data may validate implementation behaviour but
must never be presented as a research finding. The real 5-document corpus
cannot produce a CONTRADICTORY outcome (one document per scenario topic);
that case is exercised here with a hand-built synthetic EvidenceBundle.
"""

from __future__ import annotations

from src.retrieval.evidence import EvidenceBundle, RetrievalStatus, RetrievedEvidence
from src.retrieval.grounding import (
    SCENARIO_DOCUMENT,
    UNCONFIRMED_PUBLISHER_DOCUMENTS,
    EvidenceStatus,
    GroundingOutcome,
    assess_bundle,
    detect_contradiction,
)
from src.retrieval.provenance import DOCUMENT_PROVENANCE
from src.models.scenario import ScenarioType


def _evidence(document_id, text="text", evidence_id="e1", score=5.0, rank=1) -> RetrievedEvidence:
    return RetrievedEvidence(
        evidence_id=evidence_id, document_id=document_id, chunk_id=f"{document_id}__p001",
        retrieved_text=text, retrieval_score=score, retrieval_rank=rank,
        retrieval_method="fake", corpus_fingerprint="f",
    )


def _bundle(*evidence: RetrievedEvidence, status=RetrievalStatus.SUCCESS) -> EvidenceBundle:
    if status != RetrievalStatus.SUCCESS:
        return EvidenceBundle(query="q", status=status, error_detail="x" if status != RetrievalStatus.NO_RESULTS else None)
    return EvidenceBundle(query="q", status=status, evidence=list(evidence), total_retrieved=len(evidence), corpus_fingerprint="f")


def test_sync_with_provenance_py_unconfirmed_publishers():
    """This module's trust table is a deliberate duplication of
    src.retrieval.provenance's own per-document data (both frozen); this
    test is the thing that keeps them from silently drifting apart."""
    unconfirmed_in_provenance = {
        doc_id for doc_id, p in DOCUMENT_PROVENANCE.items() if not p.publisher_confirmed
    }
    assert UNCONFIRMED_PUBLISHER_DOCUMENTS == unconfirmed_in_provenance


def test_every_scenario_type_has_exactly_one_assigned_document():
    assert set(SCENARIO_DOCUMENT) == set(ScenarioType)
    assert len(set(SCENARIO_DOCUMENT.values())) == len(ScenarioType)


def test_relevant_supporting_when_document_matches_scenario_topic():
    bundle = _bundle(_evidence("debt_fl_loans"))
    result = assess_bundle(bundle, ScenarioType.DEBT_PRIORITIZATION)
    assert result.outcome == GroundingOutcome.RELEVANT_SUPPORTING
    assert result.has_relevant_supporting
    assert result.relevant_evidence_ids == ["e1"]
    assert result.items[0].status == EvidenceStatus.RELEVANT_SUPPORTING


def test_irrelevant_when_document_does_not_match_scenario_topic():
    bundle = _bundle(_evidence("debt_fl_loans"))
    result = assess_bundle(bundle, ScenarioType.BUDGETING)
    assert result.outcome == GroundingOutcome.IRRELEVANT_ONLY
    assert not result.has_relevant_supporting
    assert result.items[0].status == EvidenceStatus.IRRELEVANT


def test_untrusted_source_overrides_topic_match():
    # retirement_retirement_planning IS the RETIREMENT scenario's assigned
    # document, but its publisher is unconfirmed (docs/dataset_cards/
    # financial_corpus.md) -- trust is flagged regardless of topic match.
    bundle = _bundle(_evidence("retirement_retirement_planning"))
    result = assess_bundle(bundle, ScenarioType.RETIREMENT)
    assert result.outcome == GroundingOutcome.UNTRUSTED_SOURCE_ONLY
    assert not result.has_relevant_supporting
    assert result.items[0].status == EvidenceStatus.UNTRUSTED_SOURCE


def test_missing_on_no_results():
    result = assess_bundle(_bundle(status=RetrievalStatus.NO_RESULTS), ScenarioType.BUDGETING)
    assert result.outcome == GroundingOutcome.MISSING
    assert result.items == []


def test_retrieval_unavailable_and_failure_are_distinguished():
    unavailable = assess_bundle(_bundle(status=RetrievalStatus.UNAVAILABLE), ScenarioType.BUDGETING)
    failure = assess_bundle(_bundle(status=RetrievalStatus.FAILURE), ScenarioType.BUDGETING)
    assert unavailable.outcome == GroundingOutcome.RETRIEVAL_UNAVAILABLE
    assert failure.outcome == GroundingOutcome.RETRIEVAL_FAILURE
    assert unavailable.outcome != failure.outcome


def test_contradiction_is_synthetic_and_unreachable_on_the_real_corpus(monkeypatch):
    """Two different, topically-relevant documents asserting disjoint
    percentage figures. No real scenario type has two assigned documents
    (SCENARIO_DOCUMENT is single-valued), so this patches assess_bundle's
    per-item classifier to force both items relevant -- the actual unit
    under test here is the pairwise merge, not topic classification
    (already covered above). This input shape cannot occur against the
    real corpus; see docs/paper_revision/stage_i/corpus_quality_report.md."""
    import src.retrieval.grounding as grounding_module

    a = _evidence("retirement_retirement_planning", text="a 7% inflation rate", evidence_id="a")
    b = _evidence("investment_investor_guide", text="a 12% inflation rate", evidence_id="b")
    assert detect_contradiction(a, b) is True

    def _always_relevant(evidence, scenario_type):
        return grounding_module.EvidenceAssessment(
            evidence_id=evidence.evidence_id, document_id=evidence.document_id,
            status=EvidenceStatus.RELEVANT_SUPPORTING, topic_relevant=True, source_trusted=True,
            applicable_claim=scenario_type.value,
        )

    monkeypatch.setattr(grounding_module, "assess_item", _always_relevant)
    bundle = _bundle(a, b)
    result = grounding_module.assess_bundle(bundle, ScenarioType.RETIREMENT)
    assert result.outcome == GroundingOutcome.CONTRADICTORY
    assert result.has_contradiction
    assert {i.status for i in result.items} == {EvidenceStatus.CONTRADICTORY}
    assert result.items[0].contradicts == ["b"]
    assert result.items[1].contradicts == ["a"]


def test_no_contradiction_without_a_shared_or_disjoint_numeric_claim():
    a = _evidence("debt_fl_loans", text="pay off your loan first", evidence_id="a")
    b = _evidence("debt_fl_loans", text="save before you borrow more", evidence_id="b")
    assert detect_contradiction(a, b) is False  # same document_id -- can't contradict itself here


def test_overlapping_percent_claims_are_not_a_contradiction():
    a = _evidence("x", text="a 7% rate", evidence_id="a")
    b = _evidence("y", text="a 7% rate too", evidence_id="b")
    assert detect_contradiction(a, b) is False  # the sets of figures overlap
