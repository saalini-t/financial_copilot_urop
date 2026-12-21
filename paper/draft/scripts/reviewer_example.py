"""Illustration for reviewer comment 6: a HYPOTHETICAL household (INR 50,000 savings,
two loans, thin emergency fund) run through the rule-based FULL_COPILOT path.
Made-up profile, no model call, not a benchmark scenario, not a result."""

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
from src.evaluation.faithfulness import metrics, omissions, verify
from src.explanation.generate import explain
from src.models.experiment import ConfigurationName, ExecutionMetadata, build_experiment_input
from src.models.scenario import Scenario, ScenarioType
from src.models.user import FinancialGoal, FinancialLiteracy, GoalType, Loan, LoanType, RiskTolerance, User
from src.pipeline.copilot import run_pipeline
from src.retrieval.adapter import RetrievalAdapter

user = User(
    user_id="U999999", age=35, monthly_income=60000.0, monthly_expenses=42000.0, savings=50000.0,
    assets=120000.0, liabilities=520000.0,
    loans=[Loan(loan_type=LoanType.PERSONAL, balance=300000.0, interest_rate=0.16),
           Loan(loan_type=LoanType.VEHICLE, balance=200000.0, interest_rate=0.09)],
    risk_tolerance=RiskTolerance.MODERATE, investment_horizon_years=20, emergency_fund_target=252000.0,
    financial_goals=[FinancialGoal(goal_type=GoalType.EMERGENCY_FUND, target_amount=252000.0)],
    liquidity_requirements=30000.0, financial_literacy=FinancialLiteracy.MEDIUM)
scenario = Scenario(
    scenario_id="S999999", scenario_type=ScenarioType.DEBT_PRIORITIZATION, user_id="U999999",
    question="I have INR 50,000 in savings and two loans. Should I repay a loan or invest the money?",
    relevant_user_attributes={"savings": 50000.0}, required_information=["loans", "savings"],
    expected_decision_type="DEBT_PRIORITIZATION")
meta = ExecutionMetadata(configuration=ConfigurationName.FULL_COPILOT)
rec = run_pipeline(build_experiment_input(scenario), user, "paper-hypothetical", meta, RetrievalAdapter())
exp = explain(rec)
out = {
    "label": "HYPOTHETICAL profile and scenario written for illustration; not benchmark data, not a result",
    "audit_decision": json.loads(rec.decision.model_dump_json()),
    "explanation_text": exp.text,
    "verdicts": [v.value for v in verify(exp, rec)],
    "omissions": omissions(exp, rec),
    "metrics": metrics([(exp, rec)]),
}
(REPO / "paper/draft/analysis/reviewer_example.json").write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
print(exp.text)
print({k: out["metrics"][k] for k in ("claims", "claim_support_rate", "complete_explanation_rate")}, out["omissions"])
print(rec.decision.status, rec.decision.selected_candidate_id, rec.decision.abstention_reason)
for c in rec.decision.candidate_evaluations:
    print(c.candidate_id, c.feasible, c.hard_constraint_violations, round(c.goal_alignment_score, 4), round(c.suitability_score, 4), round(c.financial_objective_score, 4), round(c.liquidity_score, 4))
