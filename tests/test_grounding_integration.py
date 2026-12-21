"""Stage I, Task 3, Step 5 integration checks: genuine evidence grounding
through the real pipeline (src.pipeline.copilot), not just the standalone
src.retrieval.grounding unit tests. Software tests only."""

from __future__ import annotations

from src.decision_engine.contracts import DecisionStatus
from src.evaluation.faithfulness import Verdict, verify_claim
from src.explanation.claims import claim
from src.explanation.generate import explain
from src.models.scenario import ScenarioType
from src.retrieval.evidence import EvidenceBundle, RetrievalStatus, RetrievedEvidence
from tests.test_pipeline_integration import FakeRetriever, _input, _profile, _run

C, S = Verdict.CONTRADICTED, Verdict.SUPPORTED


class _FixedRetriever:
    """Returns one caller-chosen RetrievedEvidence, regardless of query."""

    def __init__(self, document_id: str, evidence_id: str = "e1"):
        self._document_id, self._evidence_id = document_id, evidence_id

    def retrieve(self, query, top_k=5):
        item = RetrievedEvidence(
            evidence_id=self._evidence_id, document_id=self._document_id,
            chunk_id=f"{self._document_id}__p001", retrieved_text="text",
            retrieval_score=5.0, retrieval_rank=1, retrieval_method="fake", corpus_fingerprint="f",
        )
        return EvidenceBundle(query=query, status=RetrievalStatus.SUCCESS, evidence=[item],
                               total_retrieved=1, corpus_fingerprint="f")


def test_relevant_evidence_is_traceable_to_the_winning_candidate():
    record = _run(retriever=_FixedRetriever("debt_fl_loans"), experiment_input=_input(ScenarioType.DEBT_PRIORITIZATION))
    assert record.decision.status == DecisionStatus.DECISION
    assert record.decision.evidence_references == ["e1"]
    explanation = explain(record)
    supports = [c for c in explanation.claims if c.predicate == "evidence_supports"]
    assert supports and supports[0].args == {"evidence_id": "e1", "candidate_id": record.decision.selected_candidate_id}
    assert verify_claim(supports[0], record) == S


def test_irrelevant_evidence_does_not_change_the_decision_or_scores():
    relevant = _run(retriever=_FixedRetriever("debt_fl_loans"), experiment_input=_input(ScenarioType.DEBT_PRIORITIZATION))
    irrelevant = _run(retriever=_FixedRetriever("budgeting_how_to_plan_your_budget"),
                       experiment_input=_input(ScenarioType.DEBT_PRIORITIZATION))
    assert relevant.decision.selected_candidate_id == irrelevant.decision.selected_candidate_id
    assert relevant.decision.candidate_evaluations == irrelevant.decision.candidate_evaluations
    assert relevant.decision.constraint_results == irrelevant.decision.constraint_results
    assert irrelevant.decision.evidence_references == []  # not topically relevant -- not cited


def test_hard_constraints_are_unaffected_by_evidence_relevance():
    # DEBT_PRIORITIZATION with no loans: repay_* candidates are hard-constraint-infeasible
    # regardless of what, if anything, was retrieved.
    no_loans = _profile(loans=[], liabilities=0.0)
    with_relevant = _run(no_loans, retriever=_FixedRetriever("debt_fl_loans"),
                          experiment_input=_input(ScenarioType.DEBT_PRIORITIZATION))
    with_irrelevant = _run(no_loans, retriever=FakeRetriever(),
                            experiment_input=_input(ScenarioType.DEBT_PRIORITIZATION))
    assert with_relevant.decision.rejected_candidate_ids == with_irrelevant.decision.rejected_candidate_ids
    assert with_relevant.decision.constraint_results == with_irrelevant.decision.constraint_results


def test_missing_evidence_differs_from_retrieval_failure_in_the_grounding_outcome():
    no_results = _run(retriever=FakeRetriever(RetrievalStatus.NO_RESULTS))
    failure = _run(retriever=FakeRetriever(RetrievalStatus.FAILURE))
    assert no_results.grounding.outcome.value == "missing"
    assert failure.grounding.outcome.value == "retrieval_failure"
    assert no_results.grounding.outcome != failure.grounding.outcome
    # Both still abstain EVIDENCE_UNAVAILABLE -- the gate is unchanged (Step 5:
    # irrelevant/missing evidence must not invent a *new* abstention path).
    assert no_results.decision.abstention_reason == "EVIDENCE_UNAVAILABLE"
    assert failure.decision.abstention_reason == "EVIDENCE_UNAVAILABLE"


def test_explanation_cannot_claim_support_from_unused_evidence():
    record = _run(retriever=_FixedRetriever("debt_fl_loans"), experiment_input=_input(ScenarioType.DEBT_PRIORITIZATION))
    fabricated = claim("evidence_supports", evidence_id="never_retrieved", candidate_id=record.decision.selected_candidate_id)
    assert verify_claim(fabricated, record) == C


def test_grounding_survives_json_round_trip():
    from src.audit.log import CopilotAuditRecord

    record = _run(retriever=_FixedRetriever("debt_fl_loans"), experiment_input=_input(ScenarioType.DEBT_PRIORITIZATION))
    reloaded = CopilotAuditRecord.model_validate_json(record.model_dump_json())
    assert reloaded.grounding == record.grounding
    assert reloaded.evidence_role == "grounding_assessed"
