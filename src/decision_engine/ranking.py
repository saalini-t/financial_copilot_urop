"""Deterministic ranking and abstention over already-scored candidates.

Separated from `scoring.py` on purpose, mirroring
`src/decision/ranking.py`'s own documented separation of concerns (hard
constraints, soft scoring, final ranking, and abstention stay
distinguishable steps, never blended into one opaque number) -- the
*pattern* is reused, not the oracle's code; this module imports nothing
from `src.decision`.
"""

from enum import Enum

from src.models.candidate import CandidateEvaluation, catalogue_order
from src.models.scenario import ScenarioType


class RankingAbstentionReason(str, Enum):
    NO_VALID_CANDIDATE = "NO_VALID_CANDIDATE"
    UNRESOLVED_TIE = "UNRESOLVED_TIE"


def _sort_key(evaluation: CandidateEvaluation, scenario_type: ScenarioType) -> tuple:
    """Ascending sort => first wins: maximize goal_alignment, minimize
    suitability, maximize financial_objective, maximize liquidity, then
    fixed catalogue order as the tie-break of last resort."""
    return (
        -evaluation.goal_alignment_score,
        evaluation.suitability_score,
        -evaluation.financial_objective_score,
        -evaluation.liquidity_score,
        catalogue_order(scenario_type, evaluation.candidate_id),
    )


def rank(
    evaluations: list[CandidateEvaluation], scenario_type: ScenarioType
) -> tuple[str | None, list[str], list[str], RankingAbstentionReason | None]:
    """Returns (winner_candidate_id_or_None, valid_ids, rejected_ids,
    abstention_reason). A `feasible=False` evaluation (set by
    `hard_constraints.apply_hard_constraints`, if that config-gated module
    ran) can never be overridden by a higher soft score -- infeasible
    candidates are removed before ranking, never merely sorted last."""
    valid = [e for e in evaluations if e.feasible]
    rejected = [e for e in evaluations if not e.feasible]
    valid_ids = [e.candidate_id for e in valid]
    rejected_ids = [e.candidate_id for e in rejected]

    if not valid:
        return None, valid_ids, rejected_ids, RankingAbstentionReason.NO_VALID_CANDIDATE

    ranked = sorted(valid, key=lambda e: _sort_key(e, scenario_type))

    # Catalogue order is a strict total order over a finite, duplicate-free
    # set, so two candidates can never tie all the way through the sort key
    # -- unreachable by construction, kept as an explicit safety valve.
    if len(ranked) >= 2 and _sort_key(ranked[0], scenario_type) == _sort_key(ranked[1], scenario_type):
        return None, valid_ids, rejected_ids, RankingAbstentionReason.UNRESOLVED_TIE

    return ranked[0].candidate_id, valid_ids, rejected_ids, None
