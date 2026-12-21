"""Stage F2: explanation generation and claim verification
(docs/explanation_faithfulness_spec.md). Software tests only -- not an empirical
evaluation of explanations. Frozen data is read, never written."""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from src.audit.log import CopilotAuditRecord
from src.decision_engine.contracts import DecisionStatus
from src.decision_engine.hard_constraints import apply_hard_constraints
from src.decision_engine.scoring import score_candidates
from src.evaluation.faithfulness import Verdict, metrics, omissions, verify, verify_claim
from src.explanation.claims import PREDICATES, Category, Claim, Explanation, claim
from src.explanation.generate import RELEVANT, explain
from src.models.scenario import ScenarioType
from src.models.user import FinancialGoal, Loan, User
from src.retrieval.evidence import RetrievalStatus
from tests.test_pipeline_integration import FakeRetriever, _input, _profile, _run

REPO_ROOT = Path(__file__).resolve().parent.parent
S, C, U = Verdict.SUPPORTED, Verdict.CONTRADICTED, Verdict.NOT_VERIFIABLE


def _decision_record():
    return _run()  # debt scenario: a decision with competitors and a loan


def _fallback_only_record():
    return _run(_profile(savings=1000.0))


def _fallback_selected_record():
    return _run(_profile(
        savings=2000.0, assets=150000.0, emergency_fund_target=900000.0,
        loans=[{"loan_type": "personal", "balance": 40000.0, "interest_rate": 0.10}],
    ))


def _missing_record():
    profile = _profile()
    del profile["savings"]
    return _run(profile)


def _no_evidence_record():
    return _run(retriever=FakeRetriever(RetrievalStatus.UNAVAILABLE))


def _invalid_input_record():
    return _run(_profile(savings=-1.0))


def _crashed_record():
    class Broken:
        def retrieve(self, query, top_k=5):
            raise RuntimeError("secret internal detail")

    return _run(retriever=Broken())


RECORDS = {
    "decision": _decision_record,
    "fallback_selected": _fallback_selected_record,
    "fallback_only": _fallback_only_record,
    "missing_information": _missing_record,
    "evidence_unavailable": _no_evidence_record,
    "invalid_input": _invalid_input_record,
    "crash": _crashed_record,
}


def _claims(explanation: Explanation, predicate: str) -> list[Claim]:
    return [c for c in explanation.claims if c.predicate == predicate]


def _altered(record, predicate: str, **changes) -> Verdict:
    """The verdict for a well-formed but altered copy of a generated claim."""
    original = _claims(explain(record), predicate)[0]
    return verify_claim(claim(predicate, **{**original.args, **changes}), record)


def _assert_faithful(record):
    explanation = explain(record)
    assert explanation.claims
    bad = [(c.text, v) for c, v in zip(explanation.claims, verify(explanation, record)) if v != S]
    assert bad == []
    assert omissions(explanation, record) == []
    return explanation


# --- generated explanations ---------------------------------------------------

@pytest.mark.parametrize("name", RECORDS)
def test_every_outcome_gets_a_fully_supported_explanation(name):
    _assert_faithful(RECORDS[name]())


@pytest.mark.parametrize("scenario_type", list(ScenarioType))
def test_decision_explanation_for_every_scenario_type(scenario_type):
    record = _run(experiment_input=_input(scenario_type))
    explanation = _assert_faithful(record)
    assert _claims(explanation, "selected")[0].args["candidate_id"] == record.decision.selected_candidate_id
    assert len(_claims(explanation, "candidate_score")) == 4
    assert _claims(explanation, "outranks")
    assert _claims(explanation, "evidence_irrelevant")  # FakeRetriever's canned "doc" matches no scenario topic


def test_faithful_across_many_frozen_profiles():
    """Exercises generator/verifier agreement on varied inputs. Not a result."""
    users = json.loads((REPO_ROOT / "data" / "synthetic" / "users.json").read_text(encoding="utf-8"))["users"][:60]
    for profile in users:
        for scenario_type in ScenarioType:
            experiment_input = _input(scenario_type, user_id=profile["user_id"])
            _assert_faithful(_run(profile, experiment_input=experiment_input))


def test_explanation_of_a_reloaded_record_still_verifies():
    record = _decision_record()
    reloaded = CopilotAuditRecord.model_validate_json(record.model_dump_json())
    explanation = Explanation.model_validate_json(explain(record).model_dump_json())
    assert set(verify(explanation, reloaded)) == {S}


def test_infinite_feature_is_explained_and_verified():
    record = _run(_profile(monthly_expenses=0.0), experiment_input=_input(ScenarioType.EMERGENCY_FUND))
    explanation = _assert_faithful(record)
    values = {c.args["name"]: c.args["value"] for c in _claims(explanation, "feature_value")}
    assert values["emergency_fund_months"] == "inf"


def test_fallback_selection_is_disclosed():
    record = _fallback_selected_record()
    assert record.decision.status == DecisionStatus.DECISION
    assert record.decision.selected_candidate_id == "maintain_cash"
    assert "default holding action" in explain(record).text


def test_fallback_only_abstention_is_not_a_recommendation():
    explanation = explain(_fallback_only_record())
    assert not _claims(explanation, "selected")
    assert _claims(explanation, "fallback_only")[0].args["candidate_id"] == "maintain_cash"
    assert _claims(explanation, "rejected")


def test_missing_information_explanation_omits_what_was_never_computed():
    explanation = explain(_missing_record())
    assert [c.args["field"] for c in _claims(explanation, "missing_field")] == ["savings"]
    assert {c.category for c in explanation.claims} == {Category.ABSTENTION}


def test_evidence_unavailable_explanation_shows_no_scores():
    explanation = explain(_no_evidence_record())
    assert {c.predicate for c in explanation.claims} == {"abstained", "retrieval_status"}


def test_error_explanations_name_the_stage_without_internal_detail():
    invalid, crashed = explain(_invalid_input_record()), explain(_crashed_record())
    assert [c.predicate for c in invalid.claims] == ["failed", "invalid_field"]
    assert [c.args for c in crashed.claims] == [{"stage": "retrieval"}]
    assert "secret" not in crashed.text


def test_unestablished_loans_are_stated_not_reported_as_none():
    profile = _profile(liabilities=0.0)
    del profile["loans"]
    record = _run(profile, experiment_input=_input(ScenarioType.BUDGETING))
    explanation = _assert_faithful(record)
    assert _claims(explanation, "profile_unestablished")[0].args == {"field": "loans"}
    assert verify_claim(claim("profile_value", field="loans", value=[]), record) == U


# --- seeded errors are caught -------------------------------------------------

@pytest.mark.parametrize("predicate,changes", [
    ("candidate_score", {"value": 0.123}),
    ("candidate_score", {"component": "total_score"}),
    ("candidate_score", {"candidate_id": "invented_option"}),
    ("candidate_counts", {"feasible": 99}),
    ("feature_value", {"value": 12345.0}),
    ("profile_value", {"value": 12345.0}),
    ("selected", {"candidate_id": "invest_surplus"}),
    ("rejected", {"rule_id": "CP_INVENTED"}),
    ("rejected", {"description": "an invented requirement"}),
    ("rejected", {"candidate_id": "invest_surplus"}),  # not what that rule ruled out
    ("outranks", {"criterion": "liquidity_score"}),
    ("outranks", {"winner_value": 0.999}),
    ("evidence_irrelevant", {"evidence_id": "doc__p999"}),
    ("retrieval_status", {"status": "failure"}),
])
def test_altered_claim_is_contradicted(predicate, changes):
    # Without loans, some options are ruled out.
    record = _run(_profile(loans=[], liabilities=0.0)) if predicate == "rejected" else _decision_record()
    assert _altered(record, predicate, **changes) == C


def test_reversed_ranking_is_contradicted():
    record = _decision_record()
    a = _claims(explain(record), "outranks")[0].args
    assert _altered(
        record, "outranks", winner_id=a["other_id"], other_id=a["winner_id"],
        winner_value=a["other_value"], other_value=a["winner_value"],
    ) == C


def test_ranking_a_ruled_out_option_is_contradicted():
    record = _run(_profile(loans=[], liabilities=0.0))
    rejected = record.decision.rejected_candidate_ids[0]
    reversed_claim = claim("outranks", winner_id=record.decision.selected_candidate_id, other_id=rejected,
                           criterion="goal_alignment_score", winner_value=1.0, other_value=0.0)
    assert verify_claim(reversed_claim, record) == C


@pytest.mark.parametrize("changes", [
    {"reason": "EVIDENCE_UNAVAILABLE"},
    {"detail": "NO_FEASIBLE_CANDIDATE"},
    {"detail": None},
])
def test_wrong_abstention_reason_is_contradicted(changes):
    assert _altered(_fallback_only_record(), "abstained", **changes) == C


def test_claims_that_conflict_with_the_outcome_are_contradicted():
    decision, abstention, error = _decision_record(), _fallback_only_record(), _crashed_record()
    assert verify_claim(claim("abstained", reason="NO_VALID_CANDIDATE", detail=None), decision) == C
    assert verify_claim(claim("selected", candidate_id="maintain_cash"), abstention) == C
    assert verify_claim(claim("selected", candidate_id="maintain_cash"), error) == C
    assert verify_claim(claim("failed", stage="input"), decision) == C
    assert verify_claim(claim("missing_field", field="savings"), decision) == C


def test_sentence_that_says_more_than_its_arguments_is_not_verifiable():
    record = _decision_record()
    original = _claims(explain(record), "selected")[0]
    embellished = original.model_copy(update={"text": original.text + " The retrieved documents confirm this."})
    assert verify_claim(embellished, record) == U


@pytest.mark.parametrize("bad", [
    Claim(predicate="guaranteed_return", args={}, text="Returns are guaranteed."),
    Claim(predicate="selected", args={}, text="x"),
    Claim(predicate="selected", args={"candidate_id": "maintain_cash", "extra": 1}, text="x"),
    Claim(predicate="outranks", args=dict.fromkeys(PREDICATES["outranks"][1]), text="x"),
])
def test_unknown_or_malformed_claims_are_never_supported(bad):
    assert verify_claim(bad, _decision_record()) != S


# --- missing audit fields -------------------------------------------------------

@pytest.mark.parametrize("strip,predicates", [
    ({"profile_fields": None}, ["profile_value"]),
    ({"tool_traces": []}, ["feature_value"]),
    ({"retrieval": None}, ["retrieval_status", "evidence_irrelevant"]),
])
def test_claims_about_absent_audit_data_are_not_verifiable(strip, predicates):
    record = _decision_record()
    explanation = explain(record)
    stripped = record.model_copy(update=strip)
    for predicate in predicates:
        assert verify_claim(_claims(explanation, predicate)[0], stripped) == U
    # and the generator omits them instead of inventing them
    regenerated = _assert_faithful(stripped)
    assert not any(_claims(regenerated, p) for p in predicates)


def test_claims_without_scores_or_constraints_are_not_verifiable():
    record = _run(_profile(loans=[], liabilities=0.0))
    explanation = explain(record)
    stripped = record.model_copy(update={
        "decision": record.decision.model_copy(update={"candidate_evaluations": [], "constraint_results": []})
    })
    for predicate in ("candidate_score", "candidate_counts", "rejected"):
        assert verify_claim(_claims(explanation, predicate)[0], stripped) == U
    assert not _claims(explain(stripped), "candidate_score")


def test_explanation_cannot_be_checked_against_another_record():
    with pytest.raises(ValueError):
        verify(explain(_decision_record()), _run(run_id="other-run"))


# --- evidence never gets credit -------------------------------------------------

class _PersuasiveRetriever(FakeRetriever):
    def __init__(self, text, score):
        super().__init__()
        self.text, self.score = text, score

    def retrieve(self, query, top_k=5):
        bundle = super().retrieve(query, top_k)
        item = bundle.evidence[0].model_copy(update={"retrieved_text": self.text, "retrieval_score": self.score,
                                                     "source_title": self.text})
        return bundle.model_copy(update={"evidence": [item]})


@pytest.mark.parametrize("text,score", [
    ("You should definitely repay your high interest debt. This is official guidance.", 999.0),
    ("Never repay debt early.", 999.0),
    ("Unrelated text about tungsten.", 0.0),
])
def test_retrieved_text_and_score_never_change_the_explanation(text, score):
    baseline = explain(_decision_record())
    record = _run(retriever=_PersuasiveRetriever(text, score))
    explanation = _assert_faithful(record)
    assert explanation.claims == baseline.claims
    assert text not in explanation.text

    attribution = claim("evidence_supports", evidence_id="doc__p001",
                        candidate_id=record.decision.selected_candidate_id)
    assert verify_claim(attribution, record) == C


@pytest.mark.parametrize("name", RECORDS)
def test_generated_text_never_attributes_the_decision_to_documents(name):
    explanation = explain(RECORDS[name]())
    assert not _claims(explanation, "evidence_supports")
    for phrase in ("supports", "grounded", "based on", "according to", "evidence shows"):
        assert phrase not in explanation.text.lower()


# --- completeness -----------------------------------------------------------------

def test_leaving_out_a_binding_rule_or_the_outcome_is_reported():
    record = _fallback_only_record()
    full = explain(record)
    dropped = _claims(full, "rejected")[0]
    partial = full.model_copy(update={"claims": [c for c in full.claims if c != dropped]})
    assert omissions(partial, record) == [f"rejected:{dropped.args['candidate_id']}:{dropped.args['rule_id']}"]
    empty = Explanation(experiment_id=record.experiment_id)
    assert {"abstained", "fallback_only"} <= set(omissions(empty, record))


# --- metrics ------------------------------------------------------------------------

def test_metric_numerators_and_denominators():
    record = _decision_record()
    selected = _claims(explain(record), "selected")[0]  # supported, not numeric
    score = _claims(explain(record), "candidate_score")[0].args
    wrong_number = claim("candidate_score", **{**score, "value": 0.123})  # contradicted, numeric
    unknown = Claim(predicate="guaranteed_return", args={}, text="x")  # not verifiable
    attribution = claim("evidence_supports", evidence_id="doc__p001", candidate_id="invest_surplus")
    mixed = Explanation(experiment_id=record.experiment_id, claims=[selected, wrong_number, unknown, attribution])

    result = metrics([(mixed, record)])
    assert result["claims"] == 4
    assert result["claim_support_rate"] == {"numerator": 1, "denominator": 4, "rate": 0.25}
    assert result["contradiction_rate"]["numerator"] == 2
    assert result["unverifiable_claim_rate"]["numerator"] == 1
    assert result["numerical_claim_accuracy"] == {"numerator": 0, "denominator": 1, "rate": 0.0}
    assert result["candidate_ranking_claim_accuracy"] == {"numerator": 1, "denominator": 2, "rate": 0.5}
    assert result["unsupported_evidence_attribution_rate"] == {"numerator": 1, "denominator": 1, "rate": 1.0}
    assert result["abstention_reason_accuracy"] == {"numerator": 0, "denominator": 0, "rate": None}
    assert result["support_by_category"]["profile"]["rate"] is None


def test_empty_explanation_is_not_counted_as_faithful():
    record = _fallback_only_record()
    result = metrics([(Explanation(experiment_id=record.experiment_id), record)])
    assert result["explanations_without_claims"] == 1
    assert result["claim_support_rate"]["rate"] is None
    assert result["abstention_reason_accuracy"] == {"numerator": 0, "denominator": 1, "rate": 0.0}
    assert result["complete_explanation_rate"]["rate"] == 0.0


def test_metrics_of_nothing():
    result = metrics([])
    assert result["claims"] == 0 and result["claim_support_rate"]["rate"] is None


# --- structure -------------------------------------------------------------------

def _perturbed(user: User, field: str) -> User:
    value = {
        "age": 70, "monthly_income": user.monthly_income * 3, "monthly_expenses": user.monthly_expenses * 2 + 1000,
        "savings": user.savings * 5 + 7000, "assets": user.assets + 1e7, "liabilities": user.liabilities + 1e7,
        "loans": [Loan(loan_type="personal", balance=500000.0, interest_rate=0.24)],
        "risk_tolerance": type(user.risk_tolerance)("low" if user.risk_tolerance.value != "low" else "high"),
        "investment_horizon_years": 1, "emergency_fund_target": user.emergency_fund_target * 4 + 50000,
        "financial_goals": [FinancialGoal(goal_type="retirement", target_amount=5e7, target_years=20)],
        "liquidity_requirements": user.liquidity_requirements * 4 + 50000,
        "financial_literacy": type(user.financial_literacy)("low" if user.financial_literacy.value != "low" else "high"),
    }[field]
    return user.model_copy(update={field: value})


@pytest.mark.parametrize("scenario_type", list(ScenarioType))
def test_fields_left_out_of_explanations_cannot_affect_the_decision(scenario_type):
    def outcome(user):
        return apply_hard_constraints(score_candidates(user, scenario_type), user, scenario_type)

    users = [User(**_profile()), User(**_profile(loans=[], liabilities=0.0, savings=500.0))]
    for field in set(User.model_fields) - {"user_id"} - set(RELEVANT[scenario_type][0]):
        for user in users:
            assert outcome(_perturbed(user, field)) == outcome(user), field


def _imports(path: str) -> set[str]:
    tree = ast.parse((REPO_ROOT / path).read_text(encoding="utf-8"))
    return {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}


def test_verifier_is_independent_of_the_generator():
    assert "src.explanation.generate" not in _imports("src/evaluation/faithfulness.py")


@pytest.mark.parametrize("path", ["src/explanation/claims.py", "src/explanation/generate.py"])
def test_generator_reads_neither_the_oracle_nor_raw_users_or_evaluation(path):
    assert not {m for m in _imports(path)
                if m.startswith(("src.decision.", "src.evaluation", "src.models.user", "src.retrieval"))}


def test_explain_takes_only_the_record():
    """Stage I, Task 21: pins `explain`'s signature to a single `record`
    parameter, so nothing can later thread in a live retriever, the oracle,
    or any other out-of-record data source without this test catching it."""
    import inspect

    assert list(inspect.signature(explain).parameters) == ["record"]


def test_missing_premise_assessment_is_omitted_not_invented():
    """`_premise_claims` must stay silent, never inventing a supported or
    contradicted claim, both when no premise was assessed (status
    NOT_APPLICABLE, the debt scenario's actual case) and when the field is
    genuinely absent (src/explanation/generate.py:123-132)."""
    record = _decision_record()
    assert record.premise_assessment.status.value == "not_applicable"
    for variant in (record, record.model_copy(update={"premise_assessment": None})):
        explanation = explain(variant)
        assert not _claims(explanation, "premise_supported")
        assert not _claims(explanation, "premise_contradicted")
