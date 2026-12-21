"""Stage G: the five configurations (docs/configuration_spec.md). Software tests
with fake model clients and retrievers -- no model is called, and nothing here is
an experimental result."""

from __future__ import annotations

import ast
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import requests
import yaml

from src.agents import baseline, full_copilot
from src.agents._llm_client import LLMClientError, LLMResponse
from src.agents.registry import CONFIGS_DIR, DEFINITIONS, ConfigurationError, execute, load_definition
from src.agents.result import ExecutionResult
from src.decision_engine.contracts import DecisionStatus
from src.evaluation.faithfulness import Verdict, verify
from src.models.experiment import ConfigurationName, ExecutionMetadata
from src.models.response import AbstentionReason
from src.models.scenario import ScenarioType
from src.models.user import User
from src.pipeline import copilot
from src.retrieval.evidence import RetrievalStatus
from tests.test_pipeline_integration import FakeRetriever, _input, _profile

REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIGS = REPO_ROOT / "configs"
B, R = ConfigurationName.BASELINE, ConfigurationName.RAG
L, P, F = ConfigurationName.PERSONALIZED_LITE, ConfigurationName.PERSONALIZED, ConfigurationName.FULL_COPILOT
MODEL = [B, R, L]
ENGINE = [P, F]
WITH_PROFILE = [L, P, F]
WITH_RETRIEVAL = [R, P, F]

DECIDE = '{"decision": "repay debt", "explanation": "fake", "abstain": false, "abstention_reason": null}'
SAVINGS = 123457.0  # appears nowhere but in the profile


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("a test tried to reach the network")

    monkeypatch.setattr(requests, "post", refuse)


class FakeModel:
    def __init__(self, text=DECIDE, fail=False):
        self.text, self.fail, self.prompts = text, fail, []

    def count_tokens(self, prompt):
        return len(prompt.split())

    def generate(self, prompt, *, temperature=0.0):
        self.prompts.append(prompt)
        if self.fail:
            raise LLMClientError("backend down")
        return LLMResponse(raw_text=self.text, model="fake")


class SentinelRetriever(FakeRetriever):
    def __init__(self, status=RetrievalStatus.SUCCESS, text="SENTINEL-PASSAGE", score=7.5):
        super().__init__(status)
        self.text, self.score = text, score

    def retrieve(self, query, top_k=5):
        bundle = super().retrieve(query, top_k)
        items = [e.model_copy(update={"retrieved_text": self.text, "retrieval_score": self.score}) for e in bundle.evidence]
        return bundle.model_copy(update={"evidence": items})


def _user(**overrides) -> User:
    return User(**_profile(**{"savings": SAVINGS, "assets": 200000.0, **overrides}))


def _execute(configuration, *, profile=None, model=None, retriever=None, experiment_input=None, **kwargs):
    definition = DEFINITIONS[configuration]
    if definition.takes_profile:
        kwargs["profile"] = profile or _user()
    if definition.uses_model:
        kwargs["llm_client"] = model or FakeModel()
    if definition.modules.use_rag:
        kwargs["retriever"] = retriever or SentinelRetriever()
    return execute(configuration, experiment_input or _input(), "run-1", **kwargs)


def _stable(result: ExecutionResult) -> dict:
    return result.model_dump(
        mode="json",
        exclude={"duration_seconds": True, "audit_record": {"recorded_at": True, "decision": {"created_at"}, "retrieval": {"retrieved_at"}},
                 "retrieval": {"retrieved_at"}},
    )


# --- each configuration -------------------------------------------------------

def test_there_are_exactly_five_configurations():
    assert set(DEFINITIONS) == set(ConfigurationName) and len(DEFINITIONS) == 5


@pytest.mark.parametrize("configuration", list(ConfigurationName))
def test_each_configuration_runs_and_returns_the_envelope(configuration):
    result = _execute(configuration)
    assert result.configuration == result.output.configuration == configuration
    assert result.status == DecisionStatus.DECISION and result.output.decision
    assert result.output.scenario_id == "S000001" and result.output.user_id == "U000001"
    assert result.output.experiment_id == f"{configuration.value}__S000001__run-1"
    assert result.scenario_type == ScenarioType.DEBT_PRIORITIZATION
    assert len(result.configuration_version) == 64
    assert result.output.evidence == [] and result.output.confidence.available is False
    assert ExecutionResult.model_validate_json(result.model_dump_json()) == result


@pytest.mark.parametrize("configuration", MODEL)
def test_model_configurations_keep_raw_output_and_have_no_audit_record(configuration):
    #: Stage I, Task 16: configs/baseline.yaml stays frozen (one of the 168
    #: files in docs/paper_revision/integrity/historical_frozen.sha256,
    #: policy "Never"), but execute()'s default configs_dir now resolves
    #: BASELINE to the separate, unfrozen configs/baseline_v2/ candidate --
    #: see src/agents/registry.py's _ACTIVE_CONFIGS_DIR and
    #: docs/paper_revision/stage_i/task16_baseline_decouple.md. All three
    #: LLM-based configurations resolve to qwen2.5:7b-instruct by default.
    result = _execute(configuration)
    assert result.raw_model_output == DECIDE
    assert result.audit_record is None and result.explanation is None
    assert not result.faithfulness_scorable
    assert result.output.execution_metadata.model_identifier == "qwen2.5:7b-instruct"


@pytest.mark.parametrize("configuration", ENGINE)
def test_engine_configurations_have_an_audit_record_and_no_model(configuration):
    result = _execute(configuration)
    assert result.raw_model_output is None
    assert result.audit_record.decision.configuration == configuration
    assert result.audit_record.experiment_id == result.output.experiment_id
    assert result.output.execution_metadata.model_identifier is None
    assert result.output.execution_metadata.prompt_version is None
    assert result.output.decision == result.audit_record.decision.selected_candidate_id


def test_only_full_copilot_is_faithfulness_scorable():
    scorable = {c for c in ConfigurationName if _execute(c).faithfulness_scorable}
    assert scorable == {F}
    result = _execute(F)
    assert set(verify(result.explanation, result.audit_record)) == {Verdict.SUPPORTED}
    assert result.output.explanation == result.explanation.text


def test_evidence_role_is_declared_per_configuration():
    assert {c: _execute(c).evidence_role for c in ConfigurationName} == {
        B: "none", R: "prompt_context", L: "none",
        P: "grounding_assessed", F: "grounding_assessed",
    }


# --- feature activation and leakage --------------------------------------------

@pytest.mark.parametrize("configuration", list(ConfigurationName))
def test_exactly_the_declared_features_are_used(configuration, monkeypatch):
    called = set()

    def spy(name, real):
        def wrapper(*args, **kwargs):
            called.add(name)
            return real(*args, **kwargs)
        return wrapper

    for name in ("score_candidates", "apply_hard_constraints", "assemble_profile_context", "_tool_traces"):
        monkeypatch.setattr(copilot, name, spy(name, getattr(copilot, name)))
    model, retriever = FakeModel(), SentinelRetriever()
    _execute(configuration, model=model, retriever=retriever)
    modules = DEFINITIONS[configuration].modules

    assert bool(model.prompts) == DEFINITIONS[configuration].uses_model
    assert bool(retriever.queries) == modules.use_rag
    assert ("score_candidates" in called) == modules.use_candidate_catalogue
    assert ("_tool_traces" in called) == modules.use_tools
    assert ("apply_hard_constraints" in called) == modules.use_constraints


def test_model_prompts_contain_only_what_the_configuration_may_see():
    prompts = {}
    for configuration in MODEL:
        model = FakeModel()
        _execute(configuration, model=model)
        prompts[configuration] = model.prompts[0]
    assert all(_input().question in p for p in prompts.values())
    assert [c for c in MODEL if "SENTINEL-PASSAGE" in prompts[c]] == [R]
    assert [c for c in MODEL if str(SAVINGS) in prompts[c]] == [L]
    for derived in ("emergency_fund_months", "max_loan_apr", "repay_high_interest_debt"):
        assert not any(derived in p for p in prompts.values()), derived


def test_model_prompts_share_the_same_response_instructions():
    def instructions(name):
        text = (REPO_ROOT / "src" / "agents" / "prompts" / name).read_text(encoding="utf-8").replace("\r\n", "\n")
        return text[text.index("Respond with a single JSON object"):]

    assert instructions("rag_v1.txt") == instructions("baseline_v1.txt")
    assert instructions("personalized_lite_v1.txt") == instructions("baseline_v1.txt")


@pytest.mark.parametrize("configuration", [B, R])
def test_no_profile_configurations_refuse_a_profile(configuration):
    with pytest.raises(ConfigurationError, match="must not receive a profile"):
        execute(configuration, _input(), "r", profile=_user(), llm_client=FakeModel())


@pytest.mark.parametrize("configuration", WITH_PROFILE)
def test_profile_configurations_require_a_profile(configuration):
    with pytest.raises(ConfigurationError, match="requires a profile"):
        execute(configuration, _input(), "r")


@pytest.mark.parametrize("configuration", ENGINE)
def test_engine_configurations_refuse_a_model_client(configuration):
    with pytest.raises(ConfigurationError, match="calls no model"):
        execute(configuration, _input(), "r", profile=_user(), llm_client=FakeModel())


@pytest.mark.parametrize("configuration", [B, L])
def test_configurations_without_retrieval_refuse_a_retriever(configuration):
    profile = _user() if configuration == L else None
    with pytest.raises(ConfigurationError, match="does not use retrieval"):
        execute(configuration, _input(), "r", profile=profile, llm_client=FakeModel(), retriever=SentinelRetriever())


def test_personalized_and_full_copilot_differ_only_through_constraints():
    user = _user(savings=1000.0, assets=150000.0)
    personalized, full = _execute(P, profile=user), _execute(F, profile=user)
    p, f = personalized.audit_record, full.audit_record

    assert p.profile_fields == f.profile_fields and p.tool_traces == f.tool_traces
    scores = lambda record: [(e.candidate_id, e.goal_alignment_score, e.suitability_score,
                              e.financial_objective_score, e.liquidity_score)
                             for e in record.decision.candidate_evaluations]
    assert scores(p) == scores(f)
    assert p.decision.constraint_results == [] and p.decision.rejected_candidate_ids == []
    assert f.decision.constraint_results and f.decision.rejected_candidate_ids
    assert personalized.status == DecisionStatus.DECISION
    assert full.status == DecisionStatus.ABSTENTION
    assert f.decision.provenance["abstention_detail"] == "FALLBACK_ONLY"


# --- retrieval availability -----------------------------------------------------

@pytest.mark.parametrize("status", [RetrievalStatus.NO_RESULTS, RetrievalStatus.UNAVAILABLE, RetrievalStatus.FAILURE])
@pytest.mark.parametrize("configuration", WITH_RETRIEVAL)
def test_unsuccessful_retrieval_abstains(configuration, status):
    model = FakeModel()
    result = _execute(configuration, model=model, retriever=SentinelRetriever(status))
    assert result.status == DecisionStatus.ABSTENTION
    assert result.output.abstention_reason == AbstentionReason.EVIDENCE_UNAVAILABLE
    assert result.retrieval.status == status
    assert model.prompts == []  # RAG does not answer without its passages


@pytest.mark.parametrize("configuration", WITH_RETRIEVAL)
def test_retriever_exception_is_an_error(configuration):
    class Broken:
        def retrieve(self, query, top_k=5):
            raise RuntimeError("boom")

    result = _execute(configuration, retriever=Broken())
    assert result.status == DecisionStatus.ERROR and "boom" in result.error_detail


@pytest.mark.parametrize("configuration", ENGINE)
def test_passage_text_and_score_do_not_change_an_engine_decision(configuration):
    a = _execute(configuration, retriever=SentinelRetriever(text="Repay debt now.", score=999.0))
    b = _execute(configuration, retriever=SentinelRetriever(text="Never repay debt.", score=0.0))
    assert a.output.decision == b.output.decision
    assert a.audit_record.decision.candidate_evaluations == b.audit_record.decision.candidate_evaluations
    assert a.audit_record.decision.evidence_references == []


@pytest.mark.parametrize("configuration", WITH_RETRIEVAL)
def test_top_k_comes_from_the_configuration_file(configuration):
    asked = []

    class Recording(SentinelRetriever):
        def retrieve(self, query, top_k=5):
            asked.append(top_k)
            return super().retrieve(query, top_k)

    _execute(configuration, retriever=Recording())
    assert asked == [load_definition(configuration).retrieval["top_k"]]


# --- personalization -------------------------------------------------------------

@pytest.mark.parametrize("configuration", ENGINE)
def test_engine_decisions_depend_on_the_profile(configuration):
    a = _execute(configuration, profile=_user(loans=[{"loan_type": "personal", "balance": 40000.0, "interest_rate": 0.24}]))
    b = _execute(configuration, profile=_user(loans=[{"loan_type": "personal", "balance": 40000.0, "interest_rate": 0.02}]))
    assert a.output.decision != b.output.decision


def _without_loans() -> User:
    data = _profile(liabilities=0.0)
    del data["loans"]
    return User(**data)


def test_lite_leaves_an_unsupplied_collection_out_of_the_prompt():
    """Checked against the provenance the production code itself used to
    decide what to show, not a `"loans"` substring search over the whole
    rendered prompt: Prompt v2.2's own few-shot examples legitimately
    mention "loans" (Stage I, Task 15), so that substring is no longer a
    reliable proxy for "this scenario's actual profile omitted loans"."""
    model = FakeModel()
    result = _execute(L, profile=_without_loans(), model=model)
    assert result.status == DecisionStatus.DECISION
    shown = result.output.artifacts[0].provenance["profile_fields_in_prompt"]
    assert "loans" not in shown and "financial_goals" in shown


@pytest.mark.parametrize("configuration", ENGINE)
def test_engine_abstains_when_a_needed_collection_was_never_supplied(configuration):
    result = _execute(configuration, profile=_without_loans())
    assert result.output.abstention_reason == AbstentionReason.MISSING_REQUIRED_INFORMATION


@pytest.mark.parametrize("configuration", WITH_PROFILE)
def test_invalid_profile_is_an_error_without_a_model_call(configuration):
    model = FakeModel()
    result = _execute(configuration, profile=_user().model_copy(update={"savings": -1.0}), model=model)
    assert result.status == DecisionStatus.ERROR
    assert model.prompts == []


@pytest.mark.parametrize("configuration", WITH_PROFILE)
def test_another_users_profile_is_an_error(configuration):
    result = _execute(configuration, profile=_user(user_id="U000002"))
    assert result.status == DecisionStatus.ERROR


# --- model outcomes ---------------------------------------------------------------

@pytest.mark.parametrize("configuration", MODEL)
def test_model_backend_failure_is_an_error(configuration):
    result = _execute(configuration, model=FakeModel(fail=True))
    assert result.status == DecisionStatus.ERROR and "backend down" in result.error_detail
    assert result.output.abstention_reason == AbstentionReason.TOOL_FAILURE
    assert result.raw_model_output is None


@pytest.mark.parametrize("configuration", MODEL)
def test_unreadable_model_output_is_an_error_and_is_preserved(configuration):
    result = _execute(configuration, model=FakeModel("I think you should save more." * 200))
    assert result.status == DecisionStatus.ERROR
    assert result.raw_model_output == "I think you should save more." * 200  # not truncated


@pytest.mark.parametrize("configuration", MODEL)
def test_model_abstention_is_an_abstention(configuration):
    text = '{"decision": "", "explanation": "not enough", "abstain": true, "abstention_reason": "MISSING_REQUIRED_INFORMATION"}'
    result = _execute(configuration, model=FakeModel(text))
    assert result.status == DecisionStatus.ABSTENTION
    assert result.output.abstention_reason == AbstentionReason.MISSING_REQUIRED_INFORMATION


# --- baseline preservation ----------------------------------------------------------

@pytest.mark.parametrize("model", [FakeModel(), FakeModel("not json"), FakeModel(fail=True)])
def test_baseline_through_the_registry_matches_the_historical_agent(model, tmp_path):
    #: Stage I, Task 16: execute()'s default configs_dir now resolves
    #: BASELINE to the active configs/baseline_v2/ candidate, not the frozen
    #: v1 file -- see src/agents/registry.py's _ACTIVE_CONFIGS_DIR. This
    #: builds an explicit v1 configs_dir, byte-identical to the
    #: still-frozen configs/baseline.yaml, to exercise the v1 dispatch.
    v1_dir = tmp_path / "v1"
    v1_dir.mkdir()
    (v1_dir / "base.yaml").write_bytes((CONFIGS_DIR / "base.yaml").read_bytes())
    (v1_dir / "baseline.yaml").write_bytes((CONFIGS_DIR / "baseline.yaml").read_bytes())
    through_registry = _execute(B, model=model, configs_dir=v1_dir)
    direct = baseline.run(_input(), "run-1", through_registry.output.execution_metadata, llm_client=model)
    assert through_registry.output == direct
    assert model.prompts[0] == model.prompts[1] == baseline.PROMPT_TEMPLATE.format(question=_input().question)


# --- reproducibility ------------------------------------------------------------------

@pytest.mark.parametrize("configuration", list(ConfigurationName))
def test_same_inputs_give_the_same_result(configuration):
    assert _stable(_execute(configuration)) == _stable(_execute(configuration))


def test_each_configuration_has_its_own_version():
    assert len({_execute(c).configuration_version for c in ConfigurationName}) == 5


# --- unsupported or incomplete configurations -------------------------------------------

@pytest.mark.parametrize("name", ["full", "FULL_COPILOT", "personalized_v2", "", None])
def test_unsupported_configuration_is_an_explicit_error(name):
    with pytest.raises(ConfigurationError, match="unsupported configuration"):
        execute(name, _input(), "r")


def _broken_configs(tmp_path: Path, configuration, change) -> Path:
    shutil.copytree(CONFIGS, tmp_path, dirs_exist_ok=True)
    path = tmp_path / f"{configuration.value}.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return tmp_path


@pytest.mark.parametrize("configuration,change,message", [
    (F, lambda d: d["modules"].pop("use_constraints"), "must state exactly"),
    (F, lambda d: d["modules"].update(use_constraint=True), "must state exactly"),
    (F, lambda d: d.pop("modules"), "must state exactly"),
    (F, lambda d: d["modules"].update(use_constraints=False), "use_constraints must be True"),
    (P, lambda d: d["modules"].update(use_constraints=True), "use_constraints must be False"),
    (B, lambda d: d["modules"].update(use_rag=True), "use_rag must be False"),
    (R, lambda d: d.update(config_name="full_copilot"), "config_name"),
    (R, lambda d: d.pop("model_id"), "model_id"),
    (L, lambda d: d.update(temperature=0.7), "temperature"),
    (R, lambda d: d["retrieval"].pop("top_k"), "top_k"),
    (P, lambda d: d["retrieval"].update(top_k=0), "top_k"),
    (P, lambda d: d["retrieval"].update(enabled=False), "retrieval.enabled"),
    (R, lambda d: d.pop("tool_config"), "tool_config.enabled"),
])
def test_incomplete_or_inconsistent_definition_is_rejected(tmp_path, configuration, change, message):
    configs = _broken_configs(tmp_path, configuration, change)
    with pytest.raises(ConfigurationError, match=message):
        load_definition(configuration, configs)


def test_missing_file_is_rejected_without_falling_back(tmp_path):
    shutil.copytree(CONFIGS, tmp_path, dirs_exist_ok=True)
    (tmp_path / "personalized_lite.yaml").unlink()
    with pytest.raises(ConfigurationError, match="missing configuration file"):
        execute(L, _input(), "r", profile=_user(), llm_client=FakeModel(), configs_dir=tmp_path)


def test_agent_refuses_another_configurations_metadata():
    with pytest.raises(ValueError, match="given metadata for personalized"):
        full_copilot.run(_input(), _user(), "r", ExecutionMetadata(configuration=P), SentinelRetriever())


# --- independence of the reference policy ---------------------------------------------

def test_no_copilot_code_imports_the_reference_policy():
    packages = ("agents", "pipeline", "explanation", "audit", "decision_engine", "personalization", "retrieval")
    offenders = []
    for package in packages:
        for path in (REPO_ROOT / "src" / package).rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                names = [a.name for a in node.names] if isinstance(node, ast.Import) else []
                if isinstance(node, ast.ImportFrom):
                    names = [node.module or ""] + [f"{node.module}.{a.name}" for a in node.names]
                offenders += [(path.name, n) for n in names if n == "src.decision" or n.startswith("src.decision.")]
    assert offenders == []


def test_loading_the_configurations_never_loads_the_reference_policy():
    code = "import sys, src.agents.registry; print([m for m in sys.modules if m == 'src.decision' or m.startswith('src.decision.')])"
    loaded = subprocess.run([sys.executable, "-c", code], cwd=REPO_ROOT, capture_output=True, text=True, check=True)
    assert loaded.stdout.strip() == "[]"
