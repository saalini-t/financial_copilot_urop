"""Stage D test: the personalization subsystem must stay independent of
the oracle, retrieval, and every agent -- it validates and structures
profile data only, never a decision. Verified by AST, the same pattern
already used for Stage A/B/C's isolation guarantees."""

from __future__ import annotations

import ast
from pathlib import Path

from src.decision_engine.scoring import score_candidates
from src.models.scenario import ScenarioType
from src.models.user import FinancialLiteracy, Loan, LoanType, RiskTolerance, User
from src.personalization.context import assemble_profile_context

REPO_ROOT = Path(__file__).resolve().parent.parent
# "src.decision" is forbidden (the oracle); "src.decision_engine" is an
# explicitly allowed exception (derived features reuse its tools/) --
# checked as whole dotted segments, not a bare prefix, so "src.decision"
# never accidentally matches "src.decision_engine".
FORBIDDEN_MODULES = ("src.decision", "src.retrieval", "src.agents")
ALLOWED_EXCEPTIONS = ("src.decision_engine",)


def _is_forbidden(module_name: str) -> bool:
    if any(module_name == allowed or module_name.startswith(allowed + ".") for allowed in ALLOWED_EXCEPTIONS):
        return False
    return any(module_name == forbidden or module_name.startswith(forbidden + ".") for forbidden in FORBIDDEN_MODULES)


def test_personalization_subsystem_imports_only_itself_and_decision_engine_tools():
    personalization_dir = REPO_ROOT / "src" / "personalization"
    py_files = list(personalization_dir.glob("*.py"))
    assert py_files, "expected at least one file directly under src/personalization/"

    for path in py_files:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not _is_forbidden(alias.name), (
                        f"{path} imports {alias.name} -- src/personalization/ must stay decoupled "
                        "from the oracle, retrieval, and every agent"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not _is_forbidden(node.module), (
                    f"{path} imports from {node.module} -- src/personalization/ must stay decoupled "
                    "from the oracle, retrieval, and every agent"
                )


def test_personalization_subsystem_only_reaches_decision_engine_tools_not_scoring_or_ranking():
    # The allowed exception is narrow: src/decision_engine/tools/, not the
    # scoring/ranking/hard_constraints modules that actually make decisions.
    personalization_dir = REPO_ROOT / "src" / "personalization"
    for path in personalization_dir.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("src.decision_engine"):
                assert node.module.startswith("src.decision_engine.tools"), (
                    f"{path} imports from {node.module} -- personalization may reuse "
                    "src.decision_engine.tools only, not scoring/ranking/hard_constraints"
                )


def test_personalization_context_has_no_decision_shaped_field():
    user = User(
        user_id="U000001", age=30, monthly_income=50000.0, monthly_expenses=35000.0,
        savings=100000.0, assets=150000.0, liabilities=20000.0,
        loans=[Loan(loan_type=LoanType.PERSONAL, balance=20000.0, interest_rate=0.15)],
        risk_tolerance=RiskTolerance.MODERATE, investment_horizon_years=10,
        emergency_fund_target=90000.0, financial_goals=[], liquidity_requirements=30000.0,
        financial_literacy=FinancialLiteracy.MEDIUM,
    )
    ctx = assemble_profile_context(user)
    forbidden = {"decision", "selected_candidate_id", "recommendation", "ranking", "abstention_reason"}
    assert not (set(type(ctx).model_fields.keys()) & forbidden)


def test_personalization_assembly_does_not_affect_independent_candidate_scoring():
    # Assembling a context for a user must not mutate or otherwise affect
    # that same user's independent decision-engine scoring -- the two
    # subsystems share only the read-only User input.
    user = User(
        user_id="U000001", age=30, monthly_income=50000.0, monthly_expenses=35000.0,
        savings=100000.0, assets=150000.0, liabilities=20000.0,
        loans=[Loan(loan_type=LoanType.PERSONAL, balance=20000.0, interest_rate=0.15)],
        risk_tolerance=RiskTolerance.MODERATE, investment_horizon_years=10,
        emergency_fund_target=90000.0, financial_goals=[], liquidity_requirements=30000.0,
        financial_literacy=FinancialLiteracy.MEDIUM,
    )
    before = score_candidates(user, ScenarioType.BUDGETING)
    assemble_profile_context(user)
    after = score_candidates(user, ScenarioType.BUDGETING)
    assert [e.model_dump() for e in before] == [e.model_dump() for e in after]
