"""Stage I, Task 3C: rule/premise-level evidence grounding and the
contradiction-aware abstention hook. Controlled, deterministic fixtures
throughout; evidence text is synthetic (clearly labelled) except where a
test specifically reproduces the real corpus's own content.

Note on the real corpus: `retirement_retirement_planning` -- the one
document SCENARIO_DOCUMENT registers for RETIREMENT -- is itself in
UNCONFIRMED_PUBLISHER_DOCUMENTS, so `assess_bundle` always classifies it
UNTRUSTED_SOURCE, never RELEVANT_SUPPORTING, regardless of its text. The
premise mechanism below is therefore, on today's real corpus, in the same
category Task 3 already documented for item-vs-item contradiction: real
code, exercised only via a monkeypatch or a directly-constructed
BundleGroundingAssessment -- not yet reachable through a real retrieval call.
test_premise_is_unreachable_through_the_real_retirement_document below
proves and protects that limitation rather than hiding it."""

from __future__ import annotations

import pytest

from src.decision_engine.abstention import PREMISE_CONTRADICTED, decide
from src.decision_engine.contracts import CopilotCandidateContext, DecisionStatus
from src.decision_engine.scoring import score_candidates
from src.evaluation.faithfulness import Verdict, verify_claim
from src.explanation.claims import claim
from src.explanation.generate import explain
from src.models.experiment import ConfigurationName, ExecutionMetadata
from src.models.scenario import ScenarioType
from src.models.user import RiskTolerance, User
from src.pipeline.copilot import run_pipeline
from src.retrieval.evidence import EvidenceBundle, RetrievalStatus, RetrievedEvidence
import src.retrieval.grounding as grounding_module
from src.retrieval.grounding import (
    PREMISES,
    BundleGroundingAssessment,
    PremiseStatus,
    assess_bundle,
    assess_premise,
)
from tests.test_pipeline_integration import _input, _profile, _run

S, C = Verdict.SUPPORTED, Verdict.CONTRADICTED
RETIREMENT = ScenarioType.RETIREMENT
MODERATE_ASSUMED_PCT = 7.0  # ASSUMED_ANNUAL_RETURN[MODERATE] * 100, pinned so a frozen-file change is caught, not hidden


def _evidence(text: str, document_id: str = "retirement_retirement_planning", evidence_id: str = "e1") -> RetrievedEvidence:
    return RetrievedEvidence(
        evidence_id=evidence_id, document_id=document_id, chunk_id=f"{document_id}__p001",
        retrieved_text=text, retrieval_score=5.0, retrieval_rank=1, retrieval_method="fake", corpus_fingerprint="f",
    )


def _success_bundle(*items: RetrievedEvidence) -> EvidenceBundle:
    return EvidenceBundle(query="q", status=RetrievalStatus.SUCCESS, evidence=list(items), total_retrieved=len(items), corpus_fingerprint="f")


def _grounding(evidence_ids=(), bundle_status=RetrievalStatus.SUCCESS, has_contradiction=False) -> BundleGroundingAssessment:
    """Directly constructed, bypassing assess_bundle's own relevance/trust
    gate -- isolates assess_premise's own percent-matching logic from the
    separate (and, for the real RETIREMENT document, blocking) trust check."""
    return BundleGroundingAssessment(
        scenario_type=RETIREMENT, bundle_status=bundle_status, items=[],
        relevant_evidence_ids=list(evidence_ids), has_contradiction=has_contradiction,
    )


def _retirement_user(**overrides) -> User:
    profile = _profile(risk_tolerance="moderate")
    profile.update(overrides)
    return User(**profile)


# --- src.retrieval.grounding.assess_premise, in isolation -------------------

def test_relevant_evidence_matching_the_assumed_value_is_supported():
    bundle = _success_bundle(_evidence("Plan around a long-term return of about 7% per year."))
    premise = assess_premise(bundle, _grounding(["e1"]), MODERATE_ASSUMED_PCT)
    assert premise.status == PremiseStatus.SUPPORTED
    assert premise.evidence_ids == ["e1"]


def test_contradictory_evidence_on_the_required_premise_is_flagged():
    bundle = _success_bundle(_evidence("A conservative long-term plan should assume a 3% annual return."))
    premise = assess_premise(bundle, _grounding(["e1"]), MODERATE_ASSUMED_PCT)
    assert premise.status == PremiseStatus.CONTRADICTED
    assert premise.evidence_ids == ["e1"]


def test_irrelevant_evidence_has_no_effect_on_the_premise():
    # Not in relevant_evidence_ids at all -- its (deliberately contradicting)
    # number is never looked at.
    bundle = _success_bundle(_evidence("Assume only a 1% return.", evidence_id="irrelevant"))
    premise = assess_premise(bundle, _grounding([]), MODERATE_ASSUMED_PCT)
    assert premise.status == PremiseStatus.EVIDENCE_MISSING


def test_missing_required_evidence_does_not_fabricate_a_contradiction():
    bundle = EvidenceBundle(query="q", status=RetrievalStatus.NO_RESULTS, corpus_fingerprint="f")
    premise = assess_premise(bundle, _grounding([], bundle_status=RetrievalStatus.NO_RESULTS), MODERATE_ASSUMED_PCT)
    assert premise.status == PremiseStatus.EVIDENCE_MISSING


def test_relevant_evidence_with_no_percentage_is_not_assessed():
    bundle = _success_bundle(_evidence("Retirement planning should start early and be reviewed yearly."))
    premise = assess_premise(bundle, _grounding(["e1"]), MODERATE_ASSUMED_PCT)
    assert premise.status == PremiseStatus.NOT_ASSESSED


def test_retrieval_unavailable_is_distinguished_from_contradiction():
    bundle = EvidenceBundle(query="q", status=RetrievalStatus.UNAVAILABLE, error_detail="down", corpus_fingerprint="f")
    premise = assess_premise(bundle, _grounding([], bundle_status=RetrievalStatus.UNAVAILABLE), MODERATE_ASSUMED_PCT)
    assert premise.status == PremiseStatus.RETRIEVAL_UNAVAILABLE


def test_retrieval_failure_is_distinguished_from_contradiction():
    bundle = EvidenceBundle(query="q", status=RetrievalStatus.FAILURE, error_detail="boom", corpus_fingerprint="f")
    premise = assess_premise(bundle, _grounding([], bundle_status=RetrievalStatus.FAILURE), MODERATE_ASSUMED_PCT)
    assert premise.status == PremiseStatus.RETRIEVAL_FAILURE


def test_no_assumed_value_from_the_caller_is_not_applicable():
    # The caller (src.pipeline.copilot) passes assumed_value_pct=None for
    # every scenario type/tier this premise does not cover -- grounding.py
    # must not invent a value of its own.
    bundle = _success_bundle(_evidence("12%", document_id="debt_fl_loans"))
    premise = assess_premise(bundle, _grounding(["e1"]), None)
    assert premise.status == PremiseStatus.NOT_APPLICABLE


def test_rules_that_do_not_require_evidence_are_never_enabled():
    # Step 2's survey, enforced: only RETIREMENT is wired on, regardless of
    # what assumed_value_pct a (hypothetical, misbehaving) caller might pass.
    for scenario_type in (
        ScenarioType.BUDGETING, ScenarioType.DEBT_PRIORITIZATION,
        ScenarioType.INVESTMENT_ALLOCATION, ScenarioType.EMERGENCY_FUND,
    ):
        bundle = _success_bundle(_evidence("50%"))
        grounding = BundleGroundingAssessment(
            scenario_type=scenario_type, bundle_status=RetrievalStatus.SUCCESS,
            items=[], relevant_evidence_ids=["e1"], has_contradiction=False,
        )
        premise = assess_premise(bundle, grounding, 50.0)
        assert premise.status == PremiseStatus.NOT_APPLICABLE, scenario_type
        assert not PREMISES[scenario_type].requires_evidence


def test_premise_is_unreachable_through_the_real_retirement_document():
    """Documents, and protects against silent regression of, the real-corpus
    limitation this module's docstring and PREMISES[RETIREMENT] describe:
    the one real RETIREMENT document is UNCONFIRMED_PUBLISHER, so a real
    assess_bundle call never lets this premise see it as relevant -- SUPPORTED
    is not reachable through genuine retrieval today, whatever the text says."""
    bundle = _success_bundle(_evidence("A typical long-term plan assumes a 7% annual return."))
    real_grounding = assess_bundle(bundle, RETIREMENT)
    assert real_grounding.relevant_evidence_ids == []  # UNTRUSTED_SOURCE, not RELEVANT_SUPPORTING
    premise = assess_premise(bundle, real_grounding, MODERATE_ASSUMED_PCT)
    assert premise.status == PremiseStatus.EVIDENCE_MISSING


# --- src.decision_engine.abstention.decide, in isolation --------------------

def _decide(**overrides):
    fields = dict(
        scenario_id="S1", scenario_type=RETIREMENT, configuration=ConfigurationName.FULL_COPILOT,
        execution_metadata=ExecutionMetadata(configuration=ConfigurationName.FULL_COPILOT),
        evaluations=score_candidates(_retirement_user(), RETIREMENT), evidence_available=True,
    )
    fields.update(overrides)
    return decide(**fields)


def test_decide_abstains_on_premise_contradiction():
    result = _decide(premise_contradicted=True, premise_detail={"premise_id": "retirement_assumed_annual_return"})
    assert result.status == DecisionStatus.ABSTENTION
    assert result.provenance["abstention_detail"] == PREMISE_CONTRADICTED
    assert result.provenance["premise_id"] == "retirement_assumed_annual_return"
    assert result.selected_candidate_id is None


def test_decide_does_not_abstain_when_premise_not_contradicted():
    result = _decide(premise_contradicted=False)
    assert result.status == DecisionStatus.DECISION


def test_premise_contradiction_does_not_need_to_fire_through_the_unavailable_gate():
    # evidence_available=False already abstains at step 4; premise_contradicted
    # is correctly False whenever retrieval never succeeded (src.pipeline.copilot
    # never computes a premise against evidence that was never retrieved).
    result = _decide(evidence_available=False, premise_contradicted=False)
    assert result.status == DecisionStatus.ABSTENTION
    assert result.abstention_reason == "EVIDENCE_UNAVAILABLE"


def test_candidate_contexts_pass_through_decide():
    contexts = [CopilotCandidateContext(candidate_id="maintain_contribution", evidence_references=["e1"])]
    result = _decide(premise_contradicted=False, candidate_contexts=contexts)
    assert result.candidate_contexts == contexts


# --- Full pipeline integration (src.pipeline.copilot.run_pipeline) ----------
#
# monkeypatches UNCONFIRMED_PUBLISHER_DOCUMENTS to an empty set for these
# tests only: a targeted, explicit stand-in for "the corpus trust problem is
# fixed" (per corpus_quality_report.md's own standing improvement proposal),
# used only to prove the pipeline -> decide -> artifact -> explanation wiring
# is correct -- never to claim this works on today's real corpus.

@pytest.fixture
def _trust_the_retirement_document(monkeypatch):
    monkeypatch.setattr(grounding_module, "UNCONFIRMED_PUBLISHER_DOCUMENTS", frozenset())


def test_pipeline_abstains_when_retirement_evidence_contradicts_the_assumed_return(_trust_the_retirement_document):
    bundle = _success_bundle(_evidence("Plan for only a 3% annual return over the long run."))
    record = _run(
        profile=_retirement_user().model_dump(mode="json"),
        retriever=_FixedTextRetriever(bundle),
        experiment_input=_input(scenario_type=RETIREMENT, question="How is my retirement savings progressing?"),
    )
    assert record.decision.status == DecisionStatus.ABSTENTION
    assert record.decision.provenance["abstention_detail"] == PREMISE_CONTRADICTED
    assert record.premise_assessment.status == PremiseStatus.CONTRADICTED
    assert record.decision.candidate_contexts  # Step 4: populated for the one enabled scenario type
    assert all(ctx.evidence_references == ["e1"] for ctx in record.decision.candidate_contexts)


def test_pipeline_decides_when_retirement_evidence_supports_the_assumed_return(_trust_the_retirement_document):
    bundle = _success_bundle(_evidence("A typical long-term plan assumes a 7% annual return."))
    record = _run(
        profile=_retirement_user().model_dump(mode="json"),
        retriever=_FixedTextRetriever(bundle),
        experiment_input=_input(scenario_type=RETIREMENT, question="How is my retirement savings progressing?"),
    )
    assert record.decision.status == DecisionStatus.DECISION
    assert record.premise_assessment.status == PremiseStatus.SUPPORTED


def test_pipeline_leaves_non_retirement_scenarios_unaffected():
    bundle = _success_bundle(_evidence("12%", document_id="debt_fl_loans", evidence_id="e1"))
    record = _run(retriever=_FixedTextRetriever(bundle))  # default scenario: DEBT_PRIORITIZATION
    assert record.premise_assessment.status == PremiseStatus.NOT_APPLICABLE
    assert record.decision.candidate_contexts == []


def test_personalized_configuration_also_receives_the_hook(_trust_the_retirement_document):
    # USES_CONSTRAINTS[PERSONALIZED] is False, but run_pipeline computes the
    # premise identically for both configurations that call decide().
    bundle = _success_bundle(_evidence("Plan for only a 3% annual return over the long run."))
    record = run_pipeline(
        _input(scenario_type=RETIREMENT, question="How is my retirement savings progressing?"),
        _retirement_user().model_dump(mode="json"),
        "test-run",
        ExecutionMetadata(configuration=ConfigurationName.PERSONALIZED),
        _FixedTextRetriever(bundle),
    )
    assert record.decision.status == DecisionStatus.ABSTENTION
    assert record.decision.provenance["abstention_detail"] == PREMISE_CONTRADICTED


def test_hard_constraints_remain_authoritative_even_when_premise_is_supported(_trust_the_retirement_document):
    # maintain_contribution (CP_R_HC1) requires on_track_ratio >= 1.0; a
    # clearly-behind user must still fail it, regardless of premise status.
    behind = _retirement_user(savings=0.0, monthly_income=20000.0, monthly_expenses=19500.0, age=60, investment_horizon_years=2)
    bundle = _success_bundle(_evidence("A typical long-term plan assumes a 7% annual return."))
    record = _run(
        profile=behind.model_dump(mode="json"),
        retriever=_FixedTextRetriever(bundle),
        experiment_input=_input(scenario_type=RETIREMENT, question="How is my retirement savings progressing?"),
    )
    maintain = next(e for e in record.decision.candidate_evaluations if e.candidate_id == "maintain_contribution")
    assert maintain.feasible is False
    assert "CP_R_HC1" in maintain.hard_constraint_violations


# --- Explanation integration -------------------------------------------------

def test_explanation_reports_premise_contradiction_and_verifies_true(_trust_the_retirement_document):
    bundle = _success_bundle(_evidence("Plan for only a 3% annual return over the long run."))
    record = _run(
        profile=_retirement_user().model_dump(mode="json"),
        retriever=_FixedTextRetriever(bundle),
        experiment_input=_input(scenario_type=RETIREMENT, question="How is my retirement savings progressing?"),
    )
    explanation = explain(record)
    contradicted = [c for c in explanation.claims if c.predicate == "premise_contradicted"]
    assert len(contradicted) == 1
    assert contradicted[0].args["premise_id"] == "retirement_assumed_annual_return"
    assert verify_claim(contradicted[0], record) == S


def test_explanation_reports_premise_support_and_verifies_true(_trust_the_retirement_document):
    bundle = _success_bundle(_evidence("A typical long-term plan assumes a 7% annual return."))
    record = _run(
        profile=_retirement_user().model_dump(mode="json"),
        retriever=_FixedTextRetriever(bundle),
        experiment_input=_input(scenario_type=RETIREMENT, question="How is my retirement savings progressing?"),
    )
    explanation = explain(record)
    supported = [c for c in explanation.claims if c.predicate == "premise_supported"]
    assert len(supported) == 1
    assert verify_claim(supported[0], record) == S


def test_fabricated_premise_claim_is_rejected_by_the_verifier(_trust_the_retirement_document):
    bundle = _success_bundle(_evidence("A typical long-term plan assumes a 7% annual return."))
    record = _run(
        profile=_retirement_user().model_dump(mode="json"),
        retriever=_FixedTextRetriever(bundle),
        experiment_input=_input(scenario_type=RETIREMENT, question="How is my retirement savings progressing?"),
    )
    # The real record is SUPPORTED; claiming CONTRADICTED must be rejected.
    fake = claim("premise_contradicted", premise_id="retirement_assumed_annual_return", assumed_value_pct=7.0)
    assert verify_claim(fake, record) == C


class _FixedTextRetriever:
    """Synthetic fixture: always returns the one caller-supplied bundle."""

    def __init__(self, bundle: EvidenceBundle):
        self._bundle = bundle

    def retrieve(self, query, top_k=5):
        return self._bundle
