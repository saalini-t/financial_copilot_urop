"""Stage E: abstention and decision behaviour
(`docs/full_copilot_implementation_spec.md` section 8).

Turns already-scored (and, for FULL_COPILOT, already-constrained) candidates
into a `CopilotDecisionArtifact`. Changes no score, rank or constraint.

Confidence-based abstention is disabled: there is no calibrated confidence
formula, so `confidence` is always None, `LOW_CONFIDENCE` is never emitted,
and `min_confidence` in configs/base.yaml is not read.

Stage I, Task 3C added one further, narrowly-scoped check (4b): abstain when
the caller reports that retrieved evidence numerically contradicts a
required financial premise. Still changes no score, rank or constraint --
see `src.retrieval.grounding.PREMISES` for which scenario types this can
ever fire for (one, today).
"""

from src.decision_engine.contracts import CopilotCandidateContext, CopilotDecisionArtifact, DecisionStatus
from src.decision_engine.ranking import RankingAbstentionReason, rank
from src.decision_engine.validity import check_all
from src.models.artifacts import ConstraintRecord
from src.models.candidate import CANDIDATE_CATALOGUE, CandidateEvaluation
from src.models.experiment import ConfigurationName, ExecutionMetadata
from src.models.response import AbstentionReason
from src.models.scenario import ScenarioType

#: Generic holding actions that do not act on the question asked. Classified by
#: purpose, not by whether a hard-constraint rule exists. Every other catalogue
#: candidate is substantive.
FALLBACK_CANDIDATES = frozenset({"maintain_cash"})

FALLBACK_ONLY = "FALLBACK_ONLY"
NO_FEASIBLE_CANDIDATE = "NO_FEASIBLE_CANDIDATE"
UNRESOLVED_TIE = "UNRESOLVED_TIE"
#: Stage I, Task 3C: reuses AbstentionReason.OTHER (no new enum member --
#: src.models.response is not touched), carried in abstention_detail exactly
#: like FALLBACK_ONLY/UNRESOLVED_TIE above.
PREMISE_CONTRADICTED = "PREMISE_CONTRADICTED"


def is_fallback_only(evaluations: list[CandidateEvaluation]) -> bool:
    """True iff something survived and everything that survived is a fallback."""
    feasible = {e.candidate_id for e in evaluations if e.feasible}
    return bool(feasible) and feasible <= FALLBACK_CANDIDATES


def decide(
    *,
    scenario_id: str,
    scenario_type: ScenarioType,
    configuration: ConfigurationName,
    execution_metadata: ExecutionMetadata,
    evaluations: list[CandidateEvaluation],
    constraint_results: list[ConstraintRecord] | None = None,
    missing_fields: list[str] | None = None,
    invalid_fields: list[str] | None = None,
    evidence_available: bool | None = None,
    evidence_references: list[str] | None = None,
    premise_contradicted: bool = False,
    premise_detail: dict | None = None,
    candidate_contexts: list[CopilotCandidateContext] | None = None,
) -> CopilotDecisionArtifact:
    """Apply the section 8.3 checks in order; the first that triggers wins.

    `evaluations` come from `score_candidates`, passed through
    `apply_hard_constraints` only if the configuration enables constraints.
    They may be empty when `missing_fields` is non-empty (nothing can be scored).
    `evidence_available` is None for configurations that need no evidence.

    `premise_contradicted`/`premise_detail` (Stage I, Task 3C): plain
    primitives, not a `src.retrieval.grounding.PremiseAssessment` -- this
    module stays independent of the retrieval package's own types, exactly
    as it already does for `evidence_available`/`evidence_references`. The
    caller (src.pipeline.copilot) decides what counts as "contradicted";
    this function only decides what to do once told.
    """

    def artifact(status: DecisionStatus, **fields) -> CopilotDecisionArtifact:
        return CopilotDecisionArtifact(
            status=status,
            scenario_id=scenario_id,
            scenario_type=scenario_type,
            configuration=configuration,
            execution_metadata=execution_metadata,
            candidate_evaluations=evaluations,
            rejected_candidate_ids=[e.candidate_id for e in evaluations if not e.feasible],
            constraint_results=constraint_results or [],
            evidence_references=evidence_references or [],
            candidate_contexts=candidate_contexts or [],
            confidence=None,
            **fields,
        )

    def abstain(reason: AbstentionReason, **provenance) -> CopilotDecisionArtifact:
        return artifact(DecisionStatus.ABSTENTION, abstention_reason=reason.value, provenance=provenance)

    # 1. Invalid input is an error, never an abstention.
    errors = [f"invalid input field: {name}" for name in invalid_fields or []]
    errors += [e.detail for e in check_all(evaluations, scenario_type)]
    if errors:
        return artifact(DecisionStatus.ERROR, error_detail="; ".join(errors))

    # 2. Missing information.
    if missing_fields:
        return abstain(AbstentionReason.MISSING_REQUIRED_INFORMATION, missing_fields=list(missing_fields))

    # Still input validity: a partial list must never look like fallback-only.
    # Checked after (2) because with missing information nothing can be scored.
    if sorted(e.candidate_id for e in evaluations) != sorted(CANDIDATE_CATALOGUE[scenario_type]):
        return artifact(
            DecisionStatus.ERROR,
            error_detail=f"evaluations are not exactly the catalogue for {scenario_type.value}",
        )

    # 3. Nothing to choose, or no way to choose.
    winner, _, _, ranking_reason = rank(evaluations, scenario_type)
    if ranking_reason == RankingAbstentionReason.NO_VALID_CANDIDATE:
        return abstain(AbstentionReason.NO_VALID_CANDIDATE, abstention_detail=NO_FEASIBLE_CANDIDATE)
    if ranking_reason == RankingAbstentionReason.UNRESOLVED_TIE:
        return abstain(AbstentionReason.OTHER, abstention_detail=UNRESOLVED_TIE)

    # 4. Required evidence is unavailable.
    if evidence_available is False:
        return abstain(AbstentionReason.EVIDENCE_UNAVAILABLE)

    # 4b. Retrieved evidence numerically contradicts a required financial
    # premise (Stage I, Task 3C) -- distinct from (4): the retrieval call
    # succeeded and found topically relevant evidence, but that evidence
    # disagrees with an assumption this scenario's scoring/constraints rely
    # on. Never fires merely because evidence is irrelevant, untrusted, or
    # retrieval failed/was unavailable (those are handled above, or not at
    # all) -- only a genuine, verified numeric disagreement.
    if premise_contradicted:
        return abstain(AbstentionReason.OTHER, abstention_detail=PREMISE_CONTRADICTED, **(premise_detail or {}))

    # 5. Only a fallback survived the constraints.
    if configuration == ConfigurationName.FULL_COPILOT and is_fallback_only(evaluations):
        fallback_id = winner  # the top-ranked of the surviving fallbacks
        return abstain(
            AbstentionReason.NO_VALID_CANDIDATE,
            abstention_detail=FALLBACK_ONLY,
            fallback_candidate_id=fallback_id,
        )

    # 6. Decide; flag it if a fallback outranked a feasible substantive candidate.
    return artifact(
        DecisionStatus.DECISION,
        selected_candidate_id=winner,
        provenance={"selected_is_fallback": winner in FALLBACK_CANDIDATES},
    )
