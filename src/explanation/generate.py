"""Deterministic explanation of one audit record. No LLM.

Reads only the record. Anything the record does not hold is omitted. Never
reads retrieved text or retrieval scores directly -- only the per-item
status a `src.retrieval.grounding` assessment already assigned (record.grounding),
or, for the legacy "availability_gate_only" role, the bare availability check.

Likewise for record.premise_assessment (Stage I, Task 3C): reports whether
it was supported/contradicted, never the raw evidence text it was decided
from.
"""

from __future__ import annotations

from src.audit.log import CopilotAuditRecord
from src.decision_engine.contracts import DecisionStatus
from src.explanation.claims import CATALOGUE_ORDER, RANKING_CRITERIA, Claim, Explanation, claim
from src.models.candidate import CandidateEvaluation, catalogue_order
from src.models.scenario import ScenarioType

# String literals, not the src.retrieval.grounding.EvidenceStatus enum: this
# module must not import src.retrieval (tests/test_explanation.py asserts
# it), and EvidenceStatus is a (str, Enum), so plain strings compare equal.
_RELEVANT, _UNTRUSTED, _CONTRADICTORY = "relevant_supporting", "untrusted_source", "contradictory"
# Same reasoning for src.retrieval.grounding.PremiseStatus (Stage I, Task 3C).
_PREMISE_SUPPORTED, _PREMISE_CONTRADICTED = "supported", "contradicted"

#: What each question type's scoring and rules read: (profile fields, features).
#: tests/test_explanation.py fails if an unlisted profile field starts to matter.
RELEVANT: dict[ScenarioType, tuple[tuple[str, ...], tuple[str, ...]]] = {
    ScenarioType.BUDGETING: (
        ("monthly_income", "monthly_expenses", "savings", "emergency_fund_target"),
        ("net_cash_flow", "savings_rate", "expense_ratio", "emergency_fund_months", "emergency_fund_target_months"),
    ),
    ScenarioType.DEBT_PRIORITIZATION: (
        ("savings", "monthly_expenses", "emergency_fund_target", "loans"),
        ("has_loans", "max_loan_apr", "emergency_fund_months", "emergency_fund_target_months"),
    ),
    ScenarioType.EMERGENCY_FUND: (
        ("monthly_income", "monthly_expenses", "savings", "emergency_fund_target"),
        ("savings_rate", "emergency_fund_months", "emergency_fund_target_months"),
    ),
    ScenarioType.INVESTMENT_ALLOCATION: (
        ("risk_tolerance", "investment_horizon_years", "savings", "liquidity_requirements", "loans"),
        ("liquidity_headroom", "has_loans", "max_loan_apr"),
    ),
    ScenarioType.RETIREMENT: (
        ("age", "monthly_income", "monthly_expenses", "savings", "risk_tolerance",
         "investment_horizon_years", "financial_goals"),
        ("net_cash_flow", "retirement_on_track_ratio"),
    ),
}

MAX_COMPETITORS = 2


def _ranked(evaluations: list[CandidateEvaluation], scenario_type: ScenarioType) -> list[CandidateEvaluation]:
    def key(e):
        scores = tuple(-getattr(e, name) if higher else getattr(e, name) for name, higher in RANKING_CRITERIA)
        return scores + (catalogue_order(scenario_type, e.candidate_id),)

    return sorted((e for e in evaluations if e.feasible), key=key)


def _comparison(winner: CandidateEvaluation, other: CandidateEvaluation) -> Claim:
    for name, _ in RANKING_CRITERIA:
        a, b = getattr(winner, name), getattr(other, name)
        if a != b:
            break
    else:
        name, a, b = CATALOGUE_ORDER, None, None
    return claim("outranks", winner_id=winner.candidate_id, other_id=other.candidate_id,
                 criterion=name, winner_value=a, other_value=b)


def _rejections(record: CopilotAuditRecord) -> list[Claim]:
    return [
        claim("rejected", candidate_id=candidate_id, rule_id=rule.rule_id, description=rule.description)
        for rule in record.decision.constraint_results
        if rule.binding
        for candidate_id in rule.violated_by
    ]


def _counts(record: CopilotAuditRecord) -> list[Claim]:
    evaluations = record.decision.candidate_evaluations
    if not evaluations or not record.decision.constraint_results:
        return []  # without a rule trace, nothing "passed the rules"
    return [claim("candidate_counts", total=len(evaluations), feasible=sum(e.feasible for e in evaluations))]


def _inputs(record: CopilotAuditRecord) -> list[Claim]:
    fields, features = RELEVANT[record.decision.scenario_type]
    claims = [claim("profile_unestablished", field=f) for f in record.unestablished_fields]
    profile = record.profile_fields or {}
    claims += [claim("profile_value", field=f, value=profile[f]) for f in fields if f in profile]
    traced = {t.tool_name: t.outputs["value"] for t in record.tool_traces if "value" in t.outputs}
    claims += [claim("feature_value", name=n, value=traced[n]) for n in features if n in traced]
    return claims


def _grounding_claims(record: CopilotAuditRecord) -> list[Claim]:
    seen_pairs: set[frozenset[str]] = set()
    claims: list[Claim] = []
    for item in record.grounding.items:
        if item.status == _RELEVANT:
            claims.append(claim("evidence_relevant", evidence_id=item.evidence_id, document_id=item.document_id))
        elif item.status == _UNTRUSTED:
            claims.append(
                claim("evidence_untrusted_source", evidence_id=item.evidence_id, document_id=item.document_id)
            )
        elif item.status == _CONTRADICTORY:
            for other_id in item.contradicts:
                pair = frozenset((item.evidence_id, other_id))
                if pair not in seen_pairs:
                    seen_pairs.add(pair)
                    claims.append(claim("evidence_contradictory", evidence_id=item.evidence_id, other_evidence_id=other_id))
        else:
            claims.append(claim("evidence_irrelevant", evidence_id=item.evidence_id, document_id=item.document_id))
    return claims


def _premise_claims(record: CopilotAuditRecord) -> list[Claim]:
    premise = record.premise_assessment
    if premise is None:
        return []
    args = dict(premise_id=premise.premise_id, assumed_value_pct=premise.assumed_value_pct)
    if premise.status == _PREMISE_SUPPORTED:
        return [claim("premise_supported", **args)]
    if premise.status == _PREMISE_CONTRADICTED:
        return [claim("premise_contradicted", **args)]
    return []  # NOT_APPLICABLE / NOT_ASSESSED / EVIDENCE_MISSING / retrieval states: nothing to report


def _evidence(record: CopilotAuditRecord) -> list[Claim]:
    if record.retrieval is None:
        return []
    claims = [claim("retrieval_status", status=record.retrieval.status.value)]
    if record.evidence_role == "grounding_assessed" and record.grounding is not None:
        return claims + _grounding_claims(record)
    claims.append(claim("evidence_not_used"))
    claims += [
        claim("evidence_retrieved", evidence_id=e.evidence_id, document_id=e.document_id, page=e.page_number)
        for e in record.retrieval.evidence
    ]
    return claims


def _decision(record: CopilotAuditRecord) -> list[Claim]:
    decision = record.decision
    selected = decision.selected_candidate_id
    claims = [claim("selected", candidate_id=selected)]
    if decision.provenance.get("selected_is_fallback"):
        claims.append(claim("selected_is_fallback", candidate_id=selected))
    claims += _counts(record)
    ranked = _ranked(decision.candidate_evaluations, decision.scenario_type)
    winner = next((e for e in ranked if e.candidate_id == selected), None)
    if winner:
        claims += [
            claim("candidate_score", candidate_id=selected, component=name, value=getattr(winner, name))
            for name, _ in RANKING_CRITERIA
        ]
        # Only compare when the record's scores reproduce the recorded winner.
        if ranked[0] is winner:
            claims += [_comparison(winner, other) for other in ranked[1 : 1 + MAX_COMPETITORS]]
    supports = [
        claim("evidence_supports", evidence_id=evidence_id, candidate_id=selected)
        for evidence_id in decision.evidence_references
    ]
    return claims + _rejections(record) + _inputs(record) + _evidence(record) + supports + _premise_claims(record)


def _abstention(record: CopilotAuditRecord) -> list[Claim]:
    decision = record.decision
    reason = decision.abstention_reason
    detail = decision.provenance.get("abstention_detail")
    claims = [claim("abstained", reason=reason, detail=detail)]
    if reason == "MISSING_REQUIRED_INFORMATION":
        claims += [claim("missing_field", field=f) for f in record.missing_fields]
    elif reason == "EVIDENCE_UNAVAILABLE":
        # Scores exist but are not shown: they would read as a recommendation.
        claims += _evidence(record)
    elif reason == "NO_VALID_CANDIDATE":
        fallback = decision.provenance.get("fallback_candidate_id")
        if fallback:
            claims.append(claim("fallback_only", candidate_id=fallback))
        claims += _counts(record) + _rejections(record) + _inputs(record) + _evidence(record)
    elif detail == "PREMISE_CONTRADICTED":
        # Stage I, Task 3C: scores exist but are not shown, same reasoning as
        # EVIDENCE_UNAVAILABLE above -- a contested assumption, not a result.
        claims += _evidence(record) + _premise_claims(record)
    return claims


def _error(record: CopilotAuditRecord) -> list[Claim]:
    # error_detail is left out: it is developer text and may echo raw input.
    claims = [claim("failed", stage=record.failed_stage)] if record.failed_stage else []
    return claims + [claim("invalid_field", field=f) for f in record.invalid_fields]


_BUILDERS = {
    DecisionStatus.DECISION: _decision,
    DecisionStatus.ABSTENTION: _abstention,
    DecisionStatus.ERROR: _error,
}


def explain(record: CopilotAuditRecord) -> Explanation:
    return Explanation(experiment_id=record.experiment_id, claims=_BUILDERS[record.decision.status](record))
