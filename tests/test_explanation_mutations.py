"""Stage I, Task 4: comprehensive explanation-faithfulness mutation testing.

Each test here is a controlled mutation of a real, generated explanation
claim, verified against the real audit record it was generated from. This
file adds only the mutation categories not already exercised by
tests/test_explanation.py or tests/test_grounding_integration.py -- see
docs/paper_revision/stage_i/explanation_faithfulness_mutation_testing.md for
the full 13-category catalog and which test proves each one.

Software/mutation tests only. Mutation-detection performance is not
real-world explanation accuracy (docs/paper_revision/stage_i/
explanation_faithfulness_mutation_testing.md, Validation section).
"""

from __future__ import annotations

from src.decision_engine.contracts import DecisionStatus
from src.evaluation.faithfulness import Verdict, omissions, verify_claim
from src.explanation.claims import Explanation, claim
from src.explanation.generate import explain
from src.models.scenario import ScenarioType
from tests.test_explanation import _claims, _decision_record
from tests.test_grounding_integration import _FixedRetriever
from tests.test_pipeline_integration import _input, _run

S, C, U = Verdict.SUPPORTED, Verdict.CONTRADICTED, Verdict.NOT_VERIFIABLE


def _relevant_record():
    """One RELEVANT_SUPPORTING evidence item, cited by the winning candidate
    (same fixture as test_grounding_integration.test_relevant_evidence_is_
    traceable_to_the_winning_candidate)."""
    return _run(retriever=_FixedRetriever("debt_fl_loans"), experiment_input=_input(ScenarioType.DEBT_PRIORITIZATION))


def _untrusted_record():
    """retirement_retirement_planning is permanently UNCONFIRMED_PUBLISHER
    (src.retrieval.grounding), so this item is always UNTRUSTED_SOURCE
    regardless of the scenario's topic -- same documented trust-over-topic
    priority exercised by tests/test_retrieval_grounding.py."""
    return _run(retriever=_FixedRetriever("retirement_retirement_planning"),
                experiment_input=_input(ScenarioType.DEBT_PRIORITIZATION))


# --- incorrect interest rates (nested list-of-dict numeric claim) -----------------

def test_incorrect_interest_rate_inside_a_profile_value_claim_is_contradicted():
    record = _decision_record()  # debt scenario: profile includes a loan
    original = _claims(explain(record), "profile_value")
    loans_claim = next(c for c in original if c.args["field"] == "loans")
    mutated_loans = [{**loan, "interest_rate": loan["interest_rate"] + 0.5} for loan in loans_claim.args["value"]]
    mutated = claim("profile_value", field="loans", value=mutated_loans)
    assert verify_claim(mutated, record) == C


# --- claims of support from evidence that is not trustworthy -----------------------

def test_claim_of_relevance_for_untrusted_evidence_is_contradicted():
    record = _untrusted_record()
    assert record.grounding.items[0].status.value == "untrusted_source"  # sanity check on the fixture
    fabricated = claim("evidence_relevant", evidence_id="e1", document_id="retirement_retirement_planning")
    assert verify_claim(fabricated, record) == C


def test_claim_of_support_from_untrusted_evidence_is_contradicted():
    record = _untrusted_record()
    assert record.decision.status == DecisionStatus.DECISION
    assert record.decision.evidence_references == []  # untrusted -- never cited
    fabricated = claim("evidence_supports", evidence_id="e1", candidate_id=record.decision.selected_candidate_id)
    assert verify_claim(fabricated, record) == C


# --- claims that contradict recorded evidence (fabricated conflict) ----------------

def test_fabricated_contradiction_between_real_evidence_is_contradicted():
    record = _relevant_record()
    fabricated = claim("evidence_contradictory", evidence_id="e1", other_evidence_id="nonexistent_evidence_id")
    assert verify_claim(fabricated, record) == C


# --- omitted material conditions: grounding and premise claims ---------------------

def test_omitting_an_evidence_status_claim_is_reported():
    record = _relevant_record()
    full = explain(record)
    partial = full.model_copy(update={"claims": [c for c in full.claims if c.predicate != "evidence_relevant"]})
    assert "evidence_status:e1" in omissions(partial, record)


def test_omitting_the_evidence_supports_claim_is_reported():
    record = _relevant_record()
    assert record.decision.evidence_references == ["e1"]
    full = explain(record)
    partial = full.model_copy(update={"claims": [c for c in full.claims if c.predicate != "evidence_supports"]})
    assert "evidence_supports:e1" in omissions(partial, record)


def test_omitting_the_premise_contradicted_claim_is_reported(monkeypatch):
    import src.retrieval.grounding as grounding_module
    from tests.test_premise_grounding import _evidence, _retirement_user, _success_bundle

    monkeypatch.setattr(grounding_module, "UNCONFIRMED_PUBLISHER_DOCUMENTS", frozenset())
    record = _run(
        profile=_retirement_user().model_dump(mode="json"),
        retriever=_FixedTextRetrieverForOmissionTest(
            _success_bundle(_evidence("Plan for only a 3% annual return over the long run."))
        ),
        experiment_input=_input(scenario_type=ScenarioType.RETIREMENT, question="How is my retirement savings progressing?"),
    )
    assert record.premise_assessment.status.value == "contradicted"
    full = explain(record)
    assert full.claims  # premise_contradicted is one of them (see test_premise_grounding.py)
    partial = full.model_copy(update={"claims": [c for c in full.claims if c.predicate != "premise_contradicted"]})
    assert "premise_contradicted:retirement_assumed_annual_return" in omissions(partial, record)


def test_omitting_the_premise_supported_claim_is_reported(monkeypatch):
    import src.retrieval.grounding as grounding_module
    from tests.test_premise_grounding import _evidence, _retirement_user, _success_bundle

    monkeypatch.setattr(grounding_module, "UNCONFIRMED_PUBLISHER_DOCUMENTS", frozenset())
    record = _run(
        profile=_retirement_user().model_dump(mode="json"),
        retriever=_FixedTextRetrieverForOmissionTest(
            _success_bundle(_evidence("A typical long-term plan assumes a 7% annual return."))
        ),
        experiment_input=_input(scenario_type=ScenarioType.RETIREMENT, question="How is my retirement savings progressing?"),
    )
    assert record.premise_assessment.status.value == "supported"
    full = explain(record)
    partial = full.model_copy(update={"claims": [c for c in full.claims if c.predicate != "premise_supported"]})
    assert "premise_supported:retirement_assumed_annual_return" in omissions(partial, record)


class _FixedTextRetrieverForOmissionTest:
    """Same as tests/test_premise_grounding.py::_FixedTextRetriever -- duplicated
    locally only to avoid importing a non-fixture class across test modules."""

    def __init__(self, bundle):
        self._bundle = bundle

    def retrieve(self, query, top_k=5):
        return self._bundle
