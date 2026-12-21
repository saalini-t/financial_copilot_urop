"""The deterministic pipeline, raw input to audit record
(docs/end_to_end_integration_spec.md). Runs FULL_COPILOT, and PERSONALIZED,
which is the same path without the hard-constraint module.

Composes existing subsystems; adds no scoring, constraint, ranking or
abstention logic of its own. No LLM call.

Retrieved evidence never reaches candidate scoring, hard constraints or
ranking -- those stay deterministic and unaffected by evidence content,
per Stage I Task 3's design boundary (docs/paper_revision/stage_i/
evidence_grounding_architecture_spec.md). The EVIDENCE_UNAVAILABLE
abstention gate is unchanged: it still fires only when the retrieval call
itself did not return SUCCESS (unavailable, failure, or no results), never
merely because what came back was off-topic -- irrelevant evidence must
not influence the decision (Task 3, Step 5). What's new is a separate,
additive layer: `src.retrieval.grounding` assesses each retrieved item for
topical relevance, source trust and mutual contradiction, and the decision
artifact's `evidence_references` names only the evidence that is actually
on-topic for the scenario, traceable through to the explanation
(src.explanation.generate) and independently checked by the faithfulness
verifier (src.evaluation.faithfulness). Imports neither the reference
policy (src.decision) nor evaluation code.

Stage I, Task 3C adds one narrow exception to "evidence never reaches a
decision": `src.retrieval.grounding.assess_premise` checks relevant
evidence's own numeric claims against one hard-coded scoring assumption
constant per scenario type (enabled for RETIREMENT only -- see
`src.retrieval.grounding.PREMISES`). A genuine, verified contradiction
abstains (decide()'s step 4b); it never changes a score, a hard-constraint
verdict, or a ranking -- abstention is the only lever this closes.
`CopilotCandidateContext.evidence_references`, populated by
`_candidate_contexts` below, is diagnostic/auditing only.
"""

from __future__ import annotations

import hashlib
import math
import re
from functools import lru_cache
from pathlib import Path

from src.audit.log import CopilotAuditRecord
from src.decision_engine.abstention import decide
from src.decision_engine.contracts import CopilotCandidateContext, CopilotDecisionArtifact, DecisionStatus
from src.decision_engine.hard_constraints import apply_hard_constraints
from src.decision_engine.scoring import score_candidates
from src.models.artifacts import ToolTraceEntry
from src.decision_engine.tools.retirement_projection import ASSUMED_ANNUAL_RETURN
from src.models.candidate import CANDIDATE_CATALOGUE, CATALOGUE_VERSION
from src.models.experiment import ConfigurationName, ExecutionMetadata, ExperimentInput, make_experiment_id
from src.models.scenario import ScenarioType
from src.models.user import RiskTolerance, User
from src.personalization.context import PersonalizationContext, ProfileFieldScope, assemble_profile_context
from src.personalization.features import FEATURE_PREREQUISITES
from src.personalization.profile import PROFILE_DATA_FIELDS
from src.pipeline.profile_input import read_profile
from src.retrieval.adapter import RetrievalAdapter
from src.retrieval.evidence import RetrievalStatus
from src.retrieval.grounding import PremiseAssessment, PremiseStatus, assess_bundle, assess_premise

#: configuration -> whether the hard-constraint module is applied.
USES_CONSTRAINTS = {ConfigurationName.FULL_COPILOT: True, ConfigurationName.PERSONALIZED: False}
_RUN_ID = re.compile(r"[A-Za-z0-9._-]+")  # it becomes part of a file name


@lru_cache(maxsize=1)
def code_fingerprint() -> str:
    """SHA-256 over every source file that can change a decision, so a stored
    record names the logic that produced it. Line endings are normalised."""
    src = Path(__file__).resolve().parent.parent
    files = [*src.glob("decision_engine/**/*.py"), *src.glob("pipeline/*.py"), *src.glob("personalization/*.py")]
    files += [src / "models" / "candidate.py", src / "models" / "user.py"]
    digest = hashlib.sha256()
    for path in sorted(files, key=lambda p: p.relative_to(src).as_posix()):
        digest.update(path.relative_to(src).as_posix().encode())
        digest.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()


def _tool_traces(context: PersonalizationContext) -> list[ToolTraceEntry]:
    features = context.derived_features.model_dump(exclude={"unavailable"})
    traces = []
    for name, value in features.items():
        if name in context.derived_features.unavailable:
            continue
        if isinstance(value, float) and not math.isfinite(value):
            value = str(value)  # JSON would turn it into null
        traces.append(
            ToolTraceEntry(
                tool_name=name,
                tool_version="unversioned",
                inputs={f: context.included_profile_fields[f] for f in sorted(FEATURE_PREREQUISITES[name])},
                outputs={"value": value},
            )
        )
    return traces


def _premise_assumed_value_pct(scenario_type: ScenarioType, user: User) -> float | None:
    """The value src.retrieval.grounding.assess_premise checks relevant
    evidence against, or None if no check applies -- this lookup, not
    grounding.py, is where RETIREMENT's MODERATE-only scope and the
    ASSUMED_ANNUAL_RETURN constant itself belong, since src.retrieval must
    stay decoupled from src.decision_engine (tests/test_retrieval_independence.py)."""
    if scenario_type == ScenarioType.RETIREMENT and user.risk_tolerance == RiskTolerance.MODERATE:
        return ASSUMED_ANNUAL_RETURN[RiskTolerance.MODERATE] * 100
    return None


def _candidate_contexts(scenario_type, premise: PremiseAssessment) -> list[CopilotCandidateContext]:
    """Diagnostic/auditing only (Stage I, Task 3C): one entry per catalogue
    candidate, naming the premise this scenario type was checked against and
    its outcome. Never read by decide(), score_candidates or
    apply_hard_constraints -- the premise's only effect on the decision is
    the explicit abstention check in src.decision_engine.abstention. Empty
    whenever no premise applies (every scenario type but RETIREMENT today)."""
    if premise.status == PremiseStatus.NOT_APPLICABLE:
        return []
    return [
        CopilotCandidateContext(
            candidate_id=candidate_id,
            evidence_references=list(premise.evidence_ids),
            provenance={"premise_id": premise.premise_id, "premise_status": premise.status.value},
        )
        for candidate_id in CANDIDATE_CATALOGUE[scenario_type]
    ]


def run_pipeline(
    experiment_input: ExperimentInput,
    profile: dict | User,
    run_id: str,
    execution_metadata: ExecutionMetadata,
    retriever: RetrievalAdapter,
    top_k: int = 5,
) -> CopilotAuditRecord:
    """Always returns a record with a DECISION, ABSTENTION or ERROR outcome.
    Raises ValueError only for caller mistakes that would mislabel the record.
    Reads and writes no results files; see `persist_audit_record`."""
    configuration = execution_metadata.configuration
    if configuration not in USES_CONSTRAINTS:
        raise ValueError(f"run_pipeline does not implement {configuration.value}")
    if not _RUN_ID.fullmatch(run_id):
        raise ValueError(f"run_id may contain only letters, digits, '.', '_' and '-' (got {run_id!r})")

    identity = dict(
        scenario_id=experiment_input.scenario_id,
        scenario_type=experiment_input.scenario_type,
        configuration=configuration,
        execution_metadata=execution_metadata,
    )
    audit: dict = {}  # filled stage by stage, so a failed run keeps what it had
    computed: dict = {}  # scores and constraint results, likewise

    def record(decision: CopilotDecisionArtifact, failed_stage: str | None = None) -> CopilotAuditRecord:
        return CopilotAuditRecord(
            experiment_id=make_experiment_id(configuration, experiment_input.scenario_id, run_id),
            run_id=run_id,
            user_id=experiment_input.user_id,
            question=experiment_input.question,
            decision=decision,
            failed_stage=failed_stage,
            catalogue_version=CATALOGUE_VERSION,
            code_fingerprint=code_fingerprint(),
            **audit,
        )

    def error(stage: str, detail: str) -> CopilotAuditRecord:
        return record(
            CopilotDecisionArtifact(
                status=DecisionStatus.ERROR, error_detail=f"{stage}: {detail}", **computed, **identity
            ),
            failed_stage=stage,
        )

    stage = "input"
    try:
        # 1. Input. Invalid is an ERROR; absent is an abstention.
        if not experiment_input.question.strip():
            return error(stage, "question is empty")
        if top_k < 1:
            return error(stage, f"top_k must be >= 1 (got {top_k})")
        parsed = read_profile(profile, experiment_input.scenario_type)
        audit.update(
            missing_fields=parsed.missing_fields,
            invalid_fields=parsed.invalid_fields,
            unestablished_fields=parsed.unestablished_fields,
            unknown_fields=parsed.unknown_fields,
        )
        if parsed.error:
            return error(stage, parsed.error)
        if parsed.missing_fields:
            return record(decide(evaluations=[], missing_fields=parsed.missing_fields, **identity))
        user = parsed.user
        if user.user_id != experiment_input.user_id:
            return error(stage, f"profile {user.user_id} does not belong to user {experiment_input.user_id}")

        # 2. Personalization context and tool traces.
        stage = "profile"
        scope = ProfileFieldScope(included_fields=PROFILE_DATA_FIELDS - set(parsed.unestablished_fields))
        context = assemble_profile_context(user, scope=scope)
        audit["profile_fingerprint"] = context.profile_fingerprint
        audit["profile_fields"] = context.included_profile_fields
        audit["tool_traces"] = _tool_traces(context)

        # 3. Evidence retrieval and grounding assessment. A reported failure
        # abstains (later, in decide); an exception is an ERROR. "Available"
        # still means only "the retrieval call succeeded" -- grounding adds
        # relevance/trust/contradiction on top, without changing this gate.
        stage = "retrieval"
        bundle = retriever.retrieve(experiment_input.question, top_k=top_k)
        grounding = assess_bundle(bundle, experiment_input.scenario_type)
        assumed_value_pct = _premise_assumed_value_pct(experiment_input.scenario_type, user)
        premise = assess_premise(bundle, grounding, assumed_value_pct)
        audit["retrieval"] = bundle
        audit["evidence_role"] = "grounding_assessed"
        audit["grounding"] = grounding
        audit["premise_assessment"] = premise

        # 4-5. Candidates, scores, hard constraints.
        stage = "candidates"
        evaluations = score_candidates(user, experiment_input.scenario_type)
        computed["candidate_evaluations"] = evaluations
        constraint_results = []
        if USES_CONSTRAINTS[configuration]:
            stage = "constraints"
            evaluations, constraint_results = apply_hard_constraints(evaluations, user, experiment_input.scenario_type)
            computed.update(candidate_evaluations=evaluations, constraint_results=constraint_results)

        # 6. Ranking and abstention (Stage E; 4b is Stage I, Task 3C).
        stage = "decision"
        return record(
            decide(
                evaluations=evaluations,
                constraint_results=constraint_results,
                evidence_available=bundle.status == RetrievalStatus.SUCCESS,
                evidence_references=grounding.relevant_evidence_ids,
                premise_contradicted=premise.status == PremiseStatus.CONTRADICTED,
                premise_detail={
                    "premise_id": premise.premise_id,
                    "assumed_value_pct": premise.assumed_value_pct,
                    "evidence_ids": premise.evidence_ids,
                },
                candidate_contexts=_candidate_contexts(experiment_input.scenario_type, premise),
                **identity,
            )
        )
    except Exception as exc:  # noqa: BLE001 -- a software fault is an ERROR outcome, never an abstention
        return error(stage, f"{type(exc).__name__}: {exc}")
