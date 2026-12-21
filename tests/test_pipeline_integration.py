"""Stage F end-to-end tests: raw input -> pipeline -> audit record -> evaluation
view (docs/end_to_end_integration_spec.md). Software tests only. Frozen data is
read, never written."""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from src.audit.log import CopilotAuditRecord, persist_audit_record
from src.decision_engine.contracts import DecisionStatus
from src.evaluation.copilot_outcomes import report
from src.models.candidate import CANDIDATE_CATALOGUE
from src.models.experiment import ConfigurationName, ExecutionMetadata, ExperimentInput
from src.models.scenario import ScenarioType
from src.models.user import User
from src.pipeline import copilot
from src.pipeline.copilot import run_pipeline
from src.retrieval.adapter import DEFAULT_RAW_DIR, RetrievalAdapter
from src.retrieval.evidence import EvidenceBundle, RetrievalStatus, RetrievedEvidence

REPO_ROOT = Path(__file__).resolve().parent.parent
DEBT = ScenarioType.DEBT_PRIORITIZATION
METADATA = ExecutionMetadata(configuration=ConfigurationName.FULL_COPILOT)


def _profile(**overrides) -> dict:
    profile = dict(
        user_id="U000001",
        age=30,
        monthly_income=50000.0,
        monthly_expenses=35000.0,
        savings=100000.0,
        assets=150000.0,
        liabilities=50000.0,
        loans=[{"loan_type": "personal", "balance": 40000.0, "interest_rate": 0.18}],
        risk_tolerance="moderate",
        investment_horizon_years=10,
        emergency_fund_target=90000.0,
        financial_goals=[],
        liquidity_requirements=30000.0,
        financial_literacy="medium",
    )
    profile.update(overrides)
    return profile


def _input(scenario_type=DEBT, **overrides) -> ExperimentInput:
    fields = dict(user_id="U000001", scenario_id="S000001", scenario_type=scenario_type, question="Should I repay my loan?")
    fields.update(overrides)
    return ExperimentInput(**fields)


class FakeRetriever:
    def __init__(self, status=RetrievalStatus.SUCCESS):
        self.status = status
        self.queries = []

    def retrieve(self, query, top_k=5):
        self.queries.append(query)
        if self.status == RetrievalStatus.SUCCESS:
            item = RetrievedEvidence(
                evidence_id="doc__p001", document_id="doc", chunk_id="doc__p001", retrieved_text="text",
                retrieval_score=7.5, retrieval_rank=1, retrieval_method="fake", corpus_fingerprint="f",
            )
            return EvidenceBundle(query=query, status=self.status, evidence=[item], total_retrieved=1, corpus_fingerprint="f")
        detail = None if self.status == RetrievalStatus.NO_RESULTS else "down"
        return EvidenceBundle(query=query, status=self.status, error_detail=detail)


def _run(profile=None, retriever=None, experiment_input=None, **kwargs) -> CopilotAuditRecord:
    return run_pipeline(
        experiment_input or _input(),
        _profile() if profile is None else profile,
        kwargs.pop("run_id", "test-run"),
        METADATA,
        retriever or FakeRetriever(),
        **kwargs,
    )


def _assert_error(result: CopilotAuditRecord, stage: str):
    assert result.decision.status == DecisionStatus.ERROR
    assert result.failed_stage == stage
    assert result.decision.error_detail.startswith(f"{stage}:")
    assert result.decision.abstention_reason is None
    assert result.decision.selected_candidate_id is None


def _round_trip(result: CopilotAuditRecord, tmp_path: Path) -> dict:
    path = persist_audit_record(result, tmp_path)
    text = path.read_text(encoding="utf-8")
    assert CopilotAuditRecord.model_validate_json(text) == result
    return json.loads(text)


# --- decisions end to end ---------------------------------------------------

@pytest.mark.parametrize("scenario_type", list(ScenarioType))
def test_decision_end_to_end_for_every_category(scenario_type, tmp_path):
    retriever = FakeRetriever()
    result = _run(experiment_input=_input(scenario_type), retriever=retriever)
    decision = result.decision

    assert decision.status == DecisionStatus.DECISION
    assert decision.selected_candidate_id in CANDIDATE_CATALOGUE[scenario_type]
    assert len(decision.candidate_evaluations) == len(CANDIDATE_CATALOGUE[scenario_type])
    assert decision.constraint_results
    assert [e.evidence_id for e in result.retrieval.evidence] == ["doc__p001"]
    assert decision.evidence_references == []  # retrieved, but not used to decide
    assert result.failed_stage is None
    assert result.profile_fingerprint and result.tool_traces
    assert retriever.queries == [result.question]  # the profile is never sent to retrieval

    stored = _round_trip(result, tmp_path)
    assert "confidence" in stored["decision"] and stored["decision"]["confidence"] is None


def test_user_object_and_dict_give_the_same_result():
    a, b = _run(_profile()), _run(User(**_profile()))
    exclude = {"recorded_at": True, "decision": {"created_at"}, "retrieval": {"retrieved_at"}}
    assert a.model_dump(exclude=exclude) == b.model_dump(exclude=exclude)


# --- abstention -------------------------------------------------------------

def test_fallback_only_abstention_end_to_end(tmp_path):
    result = _run(_profile(savings=1000.0))
    assert result.decision.status == DecisionStatus.ABSTENTION
    assert result.decision.provenance["abstention_detail"] == "FALLBACK_ONLY"
    assert _round_trip(result, tmp_path)["decision"]["confidence"] is None


@pytest.mark.parametrize("field", ["savings", "monthly_income", "risk_tolerance"])
def test_missing_field_abstains_without_retrieval_or_scoring(field, tmp_path):
    profile = _profile()
    del profile[field]
    retriever = FakeRetriever()
    result = _run(profile, retriever=retriever)
    assert result.decision.status == DecisionStatus.ABSTENTION
    assert result.decision.abstention_reason == "MISSING_REQUIRED_INFORMATION"
    assert result.missing_fields == [field]
    assert result.retrieval is None and result.profile_fields is None
    assert retriever.queries == []
    _round_trip(result, tmp_path)


def test_missing_nested_loan_rate_abstains():
    result = _run(_profile(loans=[{"loan_type": "personal", "balance": 40000.0}]))
    assert result.decision.abstention_reason == "MISSING_REQUIRED_INFORMATION"
    assert result.missing_fields == ["loans.0.interest_rate"]


@pytest.mark.parametrize(
    "status", [RetrievalStatus.NO_RESULTS, RetrievalStatus.UNAVAILABLE, RetrievalStatus.FAILURE]
)
def test_reported_evidence_failure_abstains_and_keeps_the_bundle(status, tmp_path):
    result = _run(retriever=FakeRetriever(status))
    assert result.decision.status == DecisionStatus.ABSTENTION
    assert result.decision.abstention_reason == "EVIDENCE_UNAVAILABLE"
    assert result.retrieval.status == status
    assert result.decision.candidate_evaluations  # scoring still audited
    _round_trip(result, tmp_path)


def test_real_adapter_with_missing_corpus_abstains(tmp_path):
    result = _run(retriever=RetrievalAdapter(tmp_path / "no_corpus"))
    assert result.decision.abstention_reason == "EVIDENCE_UNAVAILABLE"
    assert result.retrieval.status == RetrievalStatus.UNAVAILABLE


@pytest.mark.skipif(not DEFAULT_RAW_DIR.exists(), reason="corpus PDFs are not in version control")
def test_real_corpus_end_to_end():
    result = _run(retriever=RetrievalAdapter(), top_k=3)
    assert result.decision.status == DecisionStatus.DECISION
    assert len(result.retrieval.evidence) == 3
    assert result.retrieval.corpus_fingerprint


# --- invalid input is ERROR -------------------------------------------------

@pytest.mark.parametrize(
    "overrides, bad_field",
    [
        (dict(savings=-1.0), "savings"),
        (dict(age="thirty"), "age"),
        (dict(savings=True), "savings"),
        (dict(assets=1.0), "profile"),  # cross-field: assets < savings
        (dict(savings=float("nan")), "savings"),
        (dict(monthly_income=float("inf")), "monthly_income"),
        (dict(loans=[{"loan_type": "personal", "balance": 1.0, "interest_rate": float("inf")}]), "loans.0.interest_rate"),
    ],
)
def test_invalid_profile_is_an_error(overrides, bad_field, tmp_path):
    result = _run(_profile(**overrides))
    _assert_error(result, "input")
    assert bad_field in result.invalid_fields
    _round_trip(result, tmp_path)


def test_invalid_beats_missing():
    profile = _profile(savings=-1.0)
    del profile["age"]
    result = _run(profile)
    _assert_error(result, "input")
    assert result.missing_fields == ["age"] and result.invalid_fields == ["savings"]


def test_user_object_modified_without_validation_is_still_checked():
    _assert_error(_run(User(**_profile()).model_copy(update={"savings": -5.0})), "input")


@pytest.mark.parametrize(
    "kwargs",
    [
        dict(profile="not a profile"),
        dict(experiment_input=_input(question="   ")),
        dict(experiment_input=_input(user_id="U000002")),
        dict(top_k=0),
    ],
)
def test_other_invalid_input_is_an_error(kwargs):
    _assert_error(_run(**kwargs), "input")


# --- software faults are ERROR, tagged with the stage -----------------------

def _boom(*args, **kwargs):
    raise RuntimeError("boom")


@pytest.mark.parametrize(
    "function, stage",
    [
        ("assemble_profile_context", "profile"),
        ("score_candidates", "candidates"),
        ("apply_hard_constraints", "constraints"),
        ("decide", "decision"),
    ],
)
def test_exception_in_any_stage_is_an_error(function, stage, monkeypatch, tmp_path):
    monkeypatch.setattr(copilot, function, _boom)
    result = _run()
    _assert_error(result, stage)
    assert "RuntimeError: boom" in result.decision.error_detail
    _round_trip(result, tmp_path)


def test_real_financial_tool_failure_is_an_error():
    # a horizon this long overflows the retirement projection
    result = _run(_profile(investment_horizon_years=10**6), experiment_input=_input(ScenarioType.RETIREMENT))
    assert result.decision.status == DecisionStatus.ERROR
    assert "OverflowError" in result.decision.error_detail


def test_retriever_exception_is_an_error_not_missing_evidence():
    class Broken:
        retrieve = staticmethod(_boom)

    _assert_error(_run(retriever=Broken()), "retrieval")


def test_infinite_tool_output_survives_serialization(tmp_path):
    result = _run(_profile(monthly_expenses=0.0), experiment_input=_input(ScenarioType.BUDGETING))
    assert result.decision.status == DecisionStatus.DECISION
    traces = {t["tool_name"]: t["outputs"]["value"] for t in _round_trip(result, tmp_path)["tool_traces"]}
    assert traces["emergency_fund_months"] == "inf"


# --- caller mistakes and persistence ----------------------------------------

def test_wrong_configuration_raises():
    with pytest.raises(ValueError):
        run_pipeline(_input(), _profile(), "r", ExecutionMetadata(configuration=ConfigurationName.RAG), FakeRetriever())


@pytest.mark.parametrize("run_id", ["", "../escape", "a b"])
def test_unsafe_run_id_raises(run_id):
    with pytest.raises(ValueError):
        _run(run_id=run_id)


def test_audit_records_are_never_overwritten(tmp_path):
    path = persist_audit_record(_run(), tmp_path)
    before = path.read_bytes()
    with pytest.raises(FileExistsError):
        persist_audit_record(_run(_profile(savings=0.0)), tmp_path)
    assert path.read_bytes() == before
    assert path.parent == tmp_path / "full_copilot"


# --- boundaries -------------------------------------------------------------

def test_pipeline_output_feeds_both_evaluation_views():
    result = _run(_profile(savings=0.0))
    truth = {"S000001": {"scenario_id": "S000001", "ground_truth_decision": None, "abstention": True}}
    views = report([result.decision], truth)
    assert views["primary"]["overall"]["abstentions"] == 1
    assert views["sensitivity"]["overall"]["decisions"] == 1


def test_frozen_scenarios_run_through_the_pipeline():
    """Input compatibility only: reads one frozen scenario per category and
    compares nothing with ground truth."""
    users = {u["user_id"]: u for u in json.loads((REPO_ROOT / "data/synthetic/users.json").read_text())["users"]}
    scenarios = json.loads((REPO_ROOT / "data/synthetic/scenarios.json").read_text())["scenarios"]
    first = {}
    for scenario in scenarios:
        first.setdefault(scenario["scenario_type"], scenario)
    assert len(first) == 5
    for scenario in first.values():
        experiment_input = ExperimentInput(
            **{k: scenario[k] for k in ("user_id", "scenario_id", "scenario_type", "question")}
        )
        result = _run(users[scenario["user_id"]], experiment_input=experiment_input)
        assert result.decision.status != DecisionStatus.ERROR, result.decision.error_detail


@pytest.mark.parametrize("package", ["pipeline", "audit"])
def test_no_reference_policy_or_evaluation_imports(package):
    for path in (REPO_ROOT / "src" / package).glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else []
            if isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            for name in names:
                assert name != "src.decision" and not name.startswith(("src.decision.", "src.evaluation")), (path, name)
