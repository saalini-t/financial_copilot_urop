"""Universal software-validity checks.

Per the user's explicit decision (resolving the PERSONALIZED vs.
FULL_COPILOT constraint-boundary question): schema validation, invalid
numerical values, malformed candidates, invalid units, and
calculation-error handling are **not** the experimental hard-constraint
module (`src.decision_engine.hard_constraints`, config-gated, financial
domain rules). They are basic software correctness checks that must hold
for every configuration that runs the decision engine at all --
PERSONALIZED and FULL_COPILOT alike -- regardless of whether the
experimental hard-constraint module is enabled.

This module does not re-validate what Pydantic's `CandidateEvaluation`
schema already enforces at construction time: every score field is
`Field(ge=0, le=1)`, and Pydantic rejects NaN and +/-inf against those
bounds too (`float('nan') >= 0` and `float('inf') <= 1` are both `False`
in Python, so the `ge`/`le` check itself fails) -- so an out-of-range or
non-finite `CandidateEvaluation` score can never exist in the first place.
That schema constraint *is* this project's calculation-error/invalid-
numerical-value check for `CandidateEvaluation`; this module exists for
what the schema cannot enforce: that a `candidate_id` (an unconstrained
`str`) actually belongs to the catalogue for its scenario_type, and that
`CopilotCandidateContext`'s monetary fields (`financial_amount`, unbounded;
`currency`, unconstrained), when present, are finite, non-negative, and in
the one currency this project uses.
"""

import math

from pydantic import BaseModel

from src.decision_engine.contracts import CopilotCandidateContext
from src.models.candidate import CANDIDATE_CATALOGUE, CandidateEvaluation
from src.models.scenario import ScenarioType


class ValidityError(BaseModel):
    code: str
    candidate_id: str
    detail: str


def check_candidate_evaluation(evaluation: CandidateEvaluation, scenario_type: ScenarioType) -> list[ValidityError]:
    """Returns every validity error found; an empty list means valid.
    Never raises -- a validity failure is data (for an ERROR-status
    CopilotDecisionArtifact to report), not an uncaught exception.

    Score-range and finiteness are not re-checked here: `CandidateEvaluation`
    .goal_alignment_score (and the other three score fields) are already
    `Field(ge=0, le=1)`, which Pydantic enforces at construction -- a NaN or
    infinite value fails that same bound check, so it can never reach this
    function. Only `candidate_id` (an unconstrained `str`) needs checking."""
    if evaluation.candidate_id not in CANDIDATE_CATALOGUE.get(scenario_type, []):
        return [
            ValidityError(
                code="MALFORMED_CANDIDATE",
                candidate_id=evaluation.candidate_id,
                detail=f"'{evaluation.candidate_id}' is not in the catalogue for {scenario_type.value}",
            )
        ]
    return []


def check_candidate_context(context: CopilotCandidateContext) -> list[ValidityError]:
    errors: list[ValidityError] = []

    if context.financial_amount is not None:
        if not math.isfinite(context.financial_amount):
            errors.append(
                ValidityError(
                    code="CALCULATION_ERROR",
                    candidate_id=context.candidate_id,
                    detail=f"financial_amount is not finite (got {context.financial_amount!r})",
                )
            )
        elif context.financial_amount < 0:
            errors.append(
                ValidityError(
                    code="INVALID_NUMERICAL_VALUE",
                    candidate_id=context.candidate_id,
                    detail=f"financial_amount must be >= 0 (got {context.financial_amount})",
                )
            )

    if context.currency != "INR":
        errors.append(
            ValidityError(
                code="INVALID_UNIT",
                candidate_id=context.candidate_id,
                detail=f"currency must be INR, the only unit this project uses (got {context.currency!r})",
            )
        )

    return errors


def check_all(
    evaluations: list[CandidateEvaluation],
    scenario_type: ScenarioType,
    contexts: list[CopilotCandidateContext] | None = None,
) -> list[ValidityError]:
    errors: list[ValidityError] = []
    for evaluation in evaluations:
        errors.extend(check_candidate_evaluation(evaluation, scenario_type))
    for context in contexts or []:
        errors.extend(check_candidate_context(context))
    return errors
