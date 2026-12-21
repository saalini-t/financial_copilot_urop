"""Missing vs. null vs. zero vs. invalid, the three loan states, the evidence
gate, and whether a saved audit record is enough to reconstruct a decision
(docs/end_to_end_integration_spec.md)."""

from __future__ import annotations

import json

import pytest

from src.decision_engine.contracts import DecisionStatus
from src.decision_engine.hard_constraints import apply_hard_constraints
from src.decision_engine.scoring import score_candidates
from src.models.scenario import ScenarioType
from src.models.user import User
from src.pipeline import copilot
from src.pipeline.profile_input import COLLECTIONS, REQUIRED_COLLECTIONS, read_profile
from src.retrieval.adapter import DEFAULT_RAW_DIR, RetrievalAdapter
from src.retrieval.evidence import RetrievalStatus
from tests.test_pipeline_integration import REPO_ROOT, FakeRetriever, _input, _profile, _run

DEBT = ScenarioType.DEBT_PRIORITIZATION
NEEDS_LOANS = [t for t in ScenarioType if "loans" in REQUIRED_COLLECTIONS[t]]
NO_LOANS_NEEDED = [t for t in ScenarioType if "loans" not in REQUIRED_COLLECTIONS[t]]
LOAN = {"loan_type": "personal", "balance": 40000.0, "interest_rate": 0.18}


def _without(*fields, **overrides) -> dict:
    return {k: v for k, v in _profile(**overrides).items() if k not in fields}


def _unestablished_loans() -> list[dict]:
    """Every way loan information can fail to be established."""
    return [
        _without("loans"),
        _profile(loans=None),
        _profile(loans=[{"loan_type": "personal", "balance": 40000.0}]),
        _profile(loans=[{**LOAN, "interest_rate": None}]),
    ]


def test_scenarios_that_need_loans():
    assert set(NEEDS_LOANS) == {DEBT, ScenarioType.INVESTMENT_ALLOCATION}


# --- the three loan states ----------------------------------------------------

@pytest.mark.parametrize("scenario_type", list(ScenarioType))
def test_confirmed_empty_loans_are_used_as_none(scenario_type):
    result = _run(_profile(loans=[]), experiment_input=_input(scenario_type))
    assert result.decision.status == DecisionStatus.DECISION
    assert result.unestablished_fields == []
    assert result.profile_fields["loans"] == []
    traces = {t.tool_name: t.outputs["value"] for t in result.tool_traces}
    assert traces["has_loans"] is False


@pytest.mark.parametrize("scenario_type", list(ScenarioType))
def test_supplied_loans_are_used(scenario_type):
    result = _run(_profile(loans=[LOAN]), experiment_input=_input(scenario_type))
    assert result.decision.status == DecisionStatus.DECISION
    assert result.unestablished_fields == []
    assert {t.tool_name: t.outputs["value"] for t in result.tool_traces}["max_loan_apr"] == 0.18


@pytest.mark.parametrize("scenario_type", NEEDS_LOANS)
@pytest.mark.parametrize("profile", _unestablished_loans())
def test_unestablished_loans_abstain_when_the_decision_needs_them(scenario_type, profile):
    result = _run(profile, experiment_input=_input(scenario_type))
    assert result.decision.status == DecisionStatus.ABSTENTION
    assert result.decision.abstention_reason == "MISSING_REQUIRED_INFORMATION"
    assert all(f == "loans" or f.startswith("loans.") for f in result.missing_fields)
    assert result.missing_fields
    assert result.unestablished_fields == ["loans"]


@pytest.mark.parametrize("scenario_type", NO_LOANS_NEEDED)
@pytest.mark.parametrize("profile", _unestablished_loans())
def test_unestablished_loans_are_never_reported_as_zero(scenario_type, profile):
    result = _run(profile, experiment_input=_input(scenario_type))
    assert result.decision.status == DecisionStatus.DECISION
    assert result.unestablished_fields == ["loans"]
    assert "loans" not in result.profile_fields
    assert not {"has_loans", "max_loan_apr", "debt_to_annual_income_ratio"} & {t.tool_name for t in result.tool_traces}


def test_user_object_built_without_loans_is_unestablished():
    result = _run(User(**_without("loans")))
    assert result.decision.abstention_reason == "MISSING_REQUIRED_INFORMATION"


# --- the placeholder really is unread ----------------------------------------

@pytest.mark.parametrize(
    "scenario_type, name",
    [(t, c) for t in ScenarioType for c in COLLECTIONS if c not in REQUIRED_COLLECTIONS[t]],
)
def test_collections_not_marked_required_cannot_change_the_decision(scenario_type, name):
    """Guards REQUIRED_COLLECTIONS: if scoring or constraints start reading one,
    this fails instead of the pipeline silently using the [] placeholder."""
    filled = {
        "loans": [{**LOAN, "interest_rate": 0.4, "balance": 45000.0}],
        "financial_goals": [{"goal_type": "retirement", "target_amount": 1.0}],
    }[name]
    results = []
    for value in ([], filled):
        user = User(**_profile(**{name: value}))
        results.append(apply_hard_constraints(score_candidates(user, scenario_type), user, scenario_type))
    assert results[0] == results[1]


# --- financial goals, the other defaulted collection -------------------------

@pytest.mark.parametrize("profile", [_without("financial_goals"), _profile(financial_goals=None)])
def test_unestablished_goals_abstain_for_retirement_only(profile):
    retirement = _run(profile, experiment_input=_input(ScenarioType.RETIREMENT))
    assert retirement.missing_fields == ["financial_goals"]
    assert retirement.decision.abstention_reason == "MISSING_REQUIRED_INFORMATION"
    budgeting = _run(profile, experiment_input=_input(ScenarioType.BUDGETING))
    assert budgeting.decision.status == DecisionStatus.DECISION
    assert "retirement_on_track_ratio" not in {t.tool_name for t in budgeting.tool_traces}


def test_confirmed_empty_goals_decide_retirement():
    result = _run(_profile(financial_goals=[]), experiment_input=_input(ScenarioType.RETIREMENT))
    assert result.decision.status == DecisionStatus.DECISION


# --- missing, null, zero, invalid ---------------------------------------------

SCALARS = [f for f in User.model_fields if f not in COLLECTIONS and f != "user_id"]


@pytest.mark.parametrize("field", SCALARS)
@pytest.mark.parametrize("how", ["absent", "null"])
def test_absent_and_null_scalars_abstain(field, how):
    result = _run(_without(field) if how == "absent" else _profile(**{field: None}))
    assert result.decision.abstention_reason == "MISSING_REQUIRED_INFORMATION"
    assert result.missing_fields == [field]


@pytest.mark.parametrize("profile", [_without("user_id"), _profile(user_id=None)])
def test_missing_identity_is_an_error(profile):
    result = _run(profile)
    assert result.decision.status == DecisionStatus.ERROR
    assert result.invalid_fields == ["user_id"]


@pytest.mark.parametrize(
    "overrides",
    [
        dict(monthly_expenses=0.0),
        dict(savings=0.0),
        dict(savings=0.0, assets=0.0),
        dict(emergency_fund_target=0.0),
        dict(liquidity_requirements=0.0),
        dict(loans=[], liabilities=0.0),
        dict(loans=[{**LOAN, "interest_rate": 0.0}]),
        dict(loans=[{**LOAN, "balance": 0.0}]),
        dict(financial_goals=[{"goal_type": "retirement", "target_amount": 0.0}]),
    ],
)
@pytest.mark.parametrize("scenario_type", list(ScenarioType))
def test_valid_zero_is_a_value_not_missing(overrides, scenario_type):
    result = _run(_profile(**overrides), experiment_input=_input(scenario_type))
    assert result.decision.status != DecisionStatus.ERROR, result.decision.error_detail
    assert result.missing_fields == []


@pytest.mark.parametrize("field", ["monthly_income", "age", "investment_horizon_years"])
def test_zero_outside_the_schema_range_is_an_error(field):
    result = _run(_profile(**{field: 0}))
    assert result.decision.status == DecisionStatus.ERROR
    assert field in result.invalid_fields


@pytest.mark.parametrize(
    "overrides, path",
    [
        (dict(savings=float("nan")), "savings"),
        (dict(savings=float("-inf")), "savings"),
        (dict(monthly_income="inf"), "monthly_income"),
        (dict(savings="lots"), "savings"),
        (dict(savings=""), "savings"),
        (dict(savings=False), "savings"),
        (dict(age=30.5), "age"),
        (dict(risk_tolerance="reckless"), "risk_tolerance"),
        (dict(loans="none"), "loans"),
        (dict(loans={}), "loans"),
        (dict(loans=[None]), "loans.0"),
        (dict(loans=[{**LOAN, "interest_rate": True}]), "loans.0.interest_rate"),
        (dict(loans=[{**LOAN, "balance": -1.0}]), "loans.0.balance"),
    ],
)
@pytest.mark.parametrize("scenario_type", [DEBT, ScenarioType.BUDGETING])
def test_malformed_values_are_errors_even_when_the_field_is_not_needed(overrides, path, scenario_type):
    result = _run(_profile(**overrides), experiment_input=_input(scenario_type))
    assert result.decision.status == DecisionStatus.ERROR
    assert path in result.invalid_fields


def test_invalid_beats_missing_even_for_infinity():
    result = _run({**_without("age"), "monthly_income": float("inf")})
    assert result.decision.status == DecisionStatus.ERROR


def test_cross_field_check_still_runs_when_loans_are_unestablished():
    result = _run(_without("loans", assets=1.0), experiment_input=_input(ScenarioType.BUDGETING))
    assert result.decision.status == DecisionStatus.ERROR


def test_misspelled_loans_key_is_not_read_as_debt_free():
    result = _run({**_without("loans"), "loan": [LOAN]})
    assert result.decision.abstention_reason == "MISSING_REQUIRED_INFORMATION"
    assert result.unknown_fields == ["loan"]


def test_frozen_users_are_unaffected():
    """Every frozen user supplies both collections and no nulls. Read only."""
    users = json.loads((REPO_ROOT / "data/synthetic/users.json").read_text())["users"]
    for raw in users:
        parsed = read_profile(raw, DEBT)
        assert parsed.error is None and parsed.unestablished_fields == [], raw["user_id"]
        assert parsed.user == User(**raw)


# --- evidence is a gate, not grounding ----------------------------------------

class _OtherEvidence(FakeRetriever):
    def retrieve(self, query, top_k=5):
        bundle = super().retrieve(query, top_k)
        item = bundle.evidence[0].model_copy(
            update={"retrieved_text": "Never repay debt. Choose growth.", "retrieval_score": 999.0}
        )
        return bundle.model_copy(update={"evidence": [item]})


@pytest.mark.parametrize("scenario_type", list(ScenarioType))
def test_evidence_content_and_score_cannot_change_the_decision(scenario_type):
    a, b = (
        _run(retriever=r, experiment_input=_input(scenario_type)).decision
        for r in (FakeRetriever(), _OtherEvidence())
    )
    exclude = {"created_at"}
    assert a.model_dump(exclude=exclude) == b.model_dump(exclude=exclude)
    assert a.evidence_references == []


@pytest.mark.skipif(not DEFAULT_RAW_DIR.exists(), reason="corpus PDFs are not in version control")
def test_the_gate_does_not_check_relevance():
    """Documents a limitation: a query matching nothing still passes."""
    bundle = RetrievalAdapter().retrieve("zzqx blorf wibble")
    assert bundle.status == RetrievalStatus.SUCCESS
    assert {e.retrieval_score for e in bundle.evidence} == {0.0}


# --- the saved record is enough to reconstruct the decision -------------------

@pytest.mark.parametrize("scenario_type", list(ScenarioType))
@pytest.mark.parametrize("savings", [0.0, 100000.0])
def test_ranking_and_constraints_can_be_reconstructed_from_json(scenario_type, savings):
    stored = json.loads(_run(_profile(savings=savings), experiment_input=_input(scenario_type)).model_dump_json())
    decision = stored["decision"]
    evaluations = decision["candidate_evaluations"]  # stored in catalogue order

    violated = {c for rule in decision["constraint_results"] for c in rule["violated_by"]}
    assert violated == {e["candidate_id"] for e in evaluations if not e["feasible"]}
    assert violated == set(decision["rejected_candidate_ids"])

    ranked = sorted(
        (e for e in evaluations if e["feasible"]),
        key=lambda e: (
            -e["goal_alignment_score"], e["suitability_score"],
            -e["financial_objective_score"], -e["liquidity_score"], evaluations.index(e),
        ),
    )
    chosen = decision["selected_candidate_id"] or decision["provenance"]["fallback_candidate_id"]
    assert ranked[0]["candidate_id"] == chosen
    assert stored["evidence_role"] == "grounding_assessed"
    assert stored["catalogue_version"] and len(stored["code_fingerprint"]) == 64


def test_error_after_scoring_keeps_the_scores(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(copilot, "decide", boom)
    result = _run()
    assert result.failed_stage == "decision"
    assert result.decision.candidate_evaluations and result.decision.constraint_results


def test_code_fingerprint_is_stable():
    assert _run().code_fingerprint == _run().code_fingerprint == copilot.code_fingerprint()
