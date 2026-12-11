"""Stage B tests: ranking over scored candidates, and the property test
the gap analysis's Stage B entry specifically calls for -- a feasible
candidate always exists, or the pipeline reaches an explicit abstention,
for every user in the real 1000-user synthetic population."""

from __future__ import annotations

import json
from pathlib import Path

from src.decision_engine.hard_constraints import apply_hard_constraints
from src.decision_engine.ranking import RankingAbstentionReason, rank
from src.decision_engine.scoring import score_candidates
from src.models.candidate import CandidateEvaluation
from src.models.scenario import ScenarioType
from src.models.user import User

REPO_ROOT = Path(__file__).resolve().parent.parent


def _evaluation(candidate_id, goal=0.5, suitability=0.5, financial_objective=0.5, liquidity=0.5, feasible=True) -> CandidateEvaluation:
    return CandidateEvaluation(
        candidate_id=candidate_id, feasible=feasible, goal_alignment_score=goal,
        suitability_score=suitability, financial_objective_score=financial_objective,
        liquidity_score=liquidity, total_score=0.5,
    )


def test_rank_picks_highest_goal_alignment_first():
    evaluations = [
        _evaluation("maintain_current_budget", goal=0.3),
        _evaluation("increase_monthly_savings", goal=0.9),
        _evaluation("reduce_discretionary_spending", goal=0.5),
    ]
    winner, valid_ids, rejected_ids, reason = rank(evaluations, ScenarioType.BUDGETING)
    assert winner == "increase_monthly_savings"
    assert reason is None
    assert rejected_ids == []


def test_rank_excludes_infeasible_candidates_entirely():
    evaluations = [
        _evaluation("increase_monthly_savings", goal=0.99, feasible=False),
        _evaluation("maintain_current_budget", goal=0.2, feasible=True),
    ]
    winner, valid_ids, rejected_ids, reason = rank(evaluations, ScenarioType.BUDGETING)
    assert winner == "maintain_current_budget"
    assert "increase_monthly_savings" in rejected_ids
    assert "increase_monthly_savings" not in valid_ids


def test_rank_abstains_with_no_valid_candidate_when_all_infeasible():
    evaluations = [_evaluation("increase_monthly_savings", feasible=False), _evaluation("maintain_current_budget", feasible=False)]
    winner, valid_ids, rejected_ids, reason = rank(evaluations, ScenarioType.BUDGETING)
    assert winner is None
    assert reason == RankingAbstentionReason.NO_VALID_CANDIDATE
    assert valid_ids == []


def test_rank_tie_break_uses_catalogue_order():
    # increase_monthly_savings is index 2, reduce_savings_target is index 3
    # in CANDIDATE_CATALOGUE[BUDGETING] -- identical scores must resolve to
    # the earlier catalogue position.
    evaluations = [
        _evaluation("reduce_savings_target", goal=0.5, suitability=0.5, financial_objective=0.5, liquidity=0.5),
        _evaluation("increase_monthly_savings", goal=0.5, suitability=0.5, financial_objective=0.5, liquidity=0.5),
    ]
    winner, _, _, reason = rank(evaluations, ScenarioType.BUDGETING)
    assert winner == "increase_monthly_savings"
    assert reason is None


def test_suitability_is_minimized_not_maximized():
    # Lower suitability_score wins when goal_alignment ties, per the
    # documented "1 = fully suitable / lowest risk" field semantics.
    evaluations = [
        _evaluation("maintain_current_budget", goal=0.5, suitability=0.1),
        _evaluation("increase_monthly_savings", goal=0.5, suitability=0.9),
    ]
    winner, _, _, _ = rank(evaluations, ScenarioType.BUDGETING)
    assert winner == "maintain_current_budget"


def test_full_pipeline_always_decides_or_explicitly_abstains_across_the_synthetic_population():
    users_path = REPO_ROOT / "data" / "synthetic" / "users.json"
    all_users = [User(**u) for u in json.loads(users_path.read_text())["users"]]

    for scenario_type in ScenarioType:
        for user in all_users:
            evaluations = score_candidates(user, scenario_type)
            evaluations, _ = apply_hard_constraints(evaluations, user, scenario_type)
            winner, valid_ids, rejected_ids, reason = rank(evaluations, scenario_type)
            assert (winner is not None) or (reason is not None), (
                f"{user.user_id}/{scenario_type.value}: neither a decision nor an "
                "abstention reason was produced"
            )
            assert (winner is None) or (winner not in rejected_ids)
