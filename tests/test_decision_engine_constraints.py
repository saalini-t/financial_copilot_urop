"""Stage B tests: the universal software-validity layer (validity.py) and
the separate, config-gated experimental hard-constraint module
(hard_constraints.py) -- including the test the user's constraint-boundary
decision specifically requires: the two must stay independent, and the
hard-constraint module's activation must be the caller's choice, not
baked into scoring.
"""

from __future__ import annotations

from src.decision_engine.contracts import CopilotCandidateContext
from src.decision_engine.hard_constraints import HARD_CONSTRAINT_RULES, apply_hard_constraints
from src.decision_engine.scoring import score_candidates
from src.decision_engine.validity import check_all, check_candidate_context, check_candidate_evaluation
from src.models.candidate import CandidateEvaluation
from src.models.scenario import ScenarioType
from src.models.user import FinancialLiteracy, Loan, LoanType, RiskTolerance, User


def _user(**overrides) -> User:
    defaults = dict(
        user_id="U000001",
        age=30,
        monthly_income=50000.0,
        monthly_expenses=35000.0,
        savings=100000.0,
        assets=150000.0,
        liabilities=20000.0,
        loans=[],
        risk_tolerance=RiskTolerance.MODERATE,
        investment_horizon_years=10,
        emergency_fund_target=90000.0,
        financial_goals=[],
        liquidity_requirements=30000.0,
        financial_literacy=FinancialLiteracy.MEDIUM,
    )
    defaults.update(overrides)
    return User(**defaults)


# --- validity.py --------------------------------------------------------

def _valid_evaluation(candidate_id="increase_monthly_savings") -> CandidateEvaluation:
    return CandidateEvaluation(
        candidate_id=candidate_id, feasible=True, goal_alignment_score=0.5,
        suitability_score=0.5, financial_objective_score=0.5, liquidity_score=0.5, total_score=0.5,
    )


def test_valid_candidate_passes_validity_check():
    assert check_candidate_evaluation(_valid_evaluation(), ScenarioType.BUDGETING) == []


def test_malformed_candidate_id_fails_validity_check():
    errors = check_candidate_evaluation(_valid_evaluation("not_a_real_candidate"), ScenarioType.BUDGETING)
    assert len(errors) == 1
    assert errors[0].code == "MALFORMED_CANDIDATE"


def test_candidate_from_wrong_scenario_type_fails_validity_check():
    # "build_to_3_months" belongs to EMERGENCY_FUND, not BUDGETING.
    errors = check_candidate_evaluation(_valid_evaluation("build_to_3_months"), ScenarioType.BUDGETING)
    assert len(errors) == 1
    assert errors[0].code == "MALFORMED_CANDIDATE"


def test_candidate_context_with_valid_fields_passes():
    ctx = CopilotCandidateContext(candidate_id="increase_monthly_savings", financial_amount=5000.0, currency="INR")
    assert check_candidate_context(ctx) == []


def test_candidate_context_negative_amount_fails_as_invalid_numerical_value():
    ctx = CopilotCandidateContext(candidate_id="increase_monthly_savings", financial_amount=-100.0)
    errors = check_candidate_context(ctx)
    assert len(errors) == 1
    assert errors[0].code == "INVALID_NUMERICAL_VALUE"


def test_candidate_context_non_finite_amount_fails_as_calculation_error():
    ctx = CopilotCandidateContext(candidate_id="increase_monthly_savings", financial_amount=float("nan"))
    errors = check_candidate_context(ctx)
    assert len(errors) == 1
    assert errors[0].code == "CALCULATION_ERROR"


def test_candidate_context_wrong_currency_fails_as_invalid_unit():
    ctx = CopilotCandidateContext(candidate_id="increase_monthly_savings", currency="USD")
    errors = check_candidate_context(ctx)
    assert len(errors) == 1
    assert errors[0].code == "INVALID_UNIT"


def test_check_all_aggregates_evaluation_and_context_errors():
    bad_eval = _valid_evaluation("not_real")
    bad_ctx = CopilotCandidateContext(candidate_id="not_real", currency="USD")
    errors = check_all([bad_eval], ScenarioType.BUDGETING, [bad_ctx])
    assert {e.code for e in errors} == {"MALFORMED_CANDIDATE", "INVALID_UNIT"}


# --- hard_constraints.py --------------------------------------------------

def test_hard_constraints_reject_debt_repayment_with_no_loans():
    user = _user(loans=[], liabilities=0.0)
    evaluations = score_candidates(user, ScenarioType.DEBT_PRIORITIZATION)
    updated, records = apply_hard_constraints(evaluations, user, ScenarioType.DEBT_PRIORITIZATION)

    repay = next(e for e in updated if e.candidate_id == "repay_high_interest_debt")
    assert repay.feasible is False
    assert "CP_D_HC1" in repay.hard_constraint_violations


def test_hard_constraints_leave_candidate_feasible_when_rule_passes():
    user = _user(loans=[Loan(loan_type=LoanType.PERSONAL, balance=5000.0, interest_rate=0.18)], savings=50000.0)
    evaluations = score_candidates(user, ScenarioType.DEBT_PRIORITIZATION)
    updated, _ = apply_hard_constraints(evaluations, user, ScenarioType.DEBT_PRIORITIZATION)

    repay = next(e for e in updated if e.candidate_id == "repay_high_interest_debt")
    assert repay.feasible is True
    assert repay.hard_constraint_violations == []


def test_every_declared_rule_produces_a_constraint_record_even_when_non_binding():
    user = _user(loans=[Loan(loan_type=LoanType.PERSONAL, balance=5000.0, interest_rate=0.18)], savings=50000.0)
    evaluations = score_candidates(user, ScenarioType.DEBT_PRIORITIZATION)
    _, records = apply_hard_constraints(evaluations, user, ScenarioType.DEBT_PRIORITIZATION)

    recorded_ids = {r.rule_id for r in records}
    assert recorded_ids == set(HARD_CONSTRAINT_RULES[ScenarioType.DEBT_PRIORITIZATION])
    non_binding = [r for r in records if not r.binding]
    assert len(non_binding) > 0, "at least one rule must pass for a user with a small, affordable loan"


def test_candidate_with_no_declared_rule_is_always_left_feasible():
    # split_between_debt_and_savings for DEBT_PRIORITIZATION has rules, but
    # BUDGETING's reduce_discretionary_spending and reduce_savings_target
    # have none at all -- always-available fallbacks.
    user = _user(monthly_income=50000.0, monthly_expenses=49000.0)
    evaluations = score_candidates(user, ScenarioType.BUDGETING)
    updated, _ = apply_hard_constraints(evaluations, user, ScenarioType.BUDGETING)

    fallback = next(e for e in updated if e.candidate_id == "reduce_savings_target")
    assert fallback.feasible is True


def test_hard_constraints_do_not_mutate_the_input_list_objects():
    user = _user(loans=[], liabilities=0.0)
    evaluations = score_candidates(user, ScenarioType.DEBT_PRIORITIZATION)
    original = [e.model_copy() for e in evaluations]
    apply_hard_constraints(evaluations, user, ScenarioType.DEBT_PRIORITIZATION)
    assert evaluations == original


def test_hard_constraints_module_has_no_default_activation_hook():
    # The module itself must expose no "is this configuration allowed to
    # call me" logic -- activation is entirely the caller's responsibility
    # (Stage A's constraint-boundary decision). Asserting the module has no
    # ConfigurationName-aware symbol keeps that boundary from silently
    # growing back into this file.
    import src.decision_engine.hard_constraints as hc_module

    assert not hasattr(hc_module, "ConfigurationName")
