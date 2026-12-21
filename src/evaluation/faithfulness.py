"""Claim-level faithfulness of an explanation to its audit record
(docs/explanation_faithfulness_spec.md).

Deterministic, and independent of the generator: it does not import
src.explanation.generate. Faithful means "agrees with the record", not "the
record is financially right".
"""

from __future__ import annotations

import math
from enum import Enum

from src.audit.log import CopilotAuditRecord
from src.decision_engine.contracts import DecisionStatus
from src.explanation.claims import (
    CATALOGUE_ORDER,
    PREDICATES,
    RANKING_CRITERIA,
    Category,
    Claim,
    Explanation,
    render,
)
from src.models.candidate import catalogue_order
from src.retrieval.grounding import EvidenceStatus, PremiseStatus


class Verdict(str, Enum):
    SUPPORTED = "supported"
    CONTRADICTED = "contradicted"
    NOT_VERIFIABLE = "not_verifiable"


S, C, U = Verdict.SUPPORTED, Verdict.CONTRADICTED, Verdict.NOT_VERIFIABLE

#: Declared tolerance for numeric claims.
TOLERANCE = 1e-9


def _same(a, b) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return math.isclose(a, b, rel_tol=TOLERANCE, abs_tol=TOLERANCE)
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(map(_same, a, b))
    return a == b


def _is(condition: bool) -> Verdict:
    return S if condition else C


def _evaluations(r: CopilotAuditRecord) -> dict:
    return {e.candidate_id: e for e in r.decision.candidate_evaluations}


# Each check returns U when the record lacks what is needed to judge, and C when
# the record holds it and it disagrees.

def _selected(r, a):
    return _is(r.decision.status == DecisionStatus.DECISION and r.decision.selected_candidate_id == a["candidate_id"])


def _selected_is_fallback(r, a):
    if _selected(r, a) != S:
        return C
    flag = r.decision.provenance.get("selected_is_fallback")
    return U if flag is None else _is(flag is True)


def _candidate_counts(r, a):
    found = _evaluations(r).values()
    if not found or not r.decision.constraint_results:
        return U
    return _is(a["total"] == len(found) and a["feasible"] == sum(e.feasible for e in found))


def _candidate_score(r, a):
    found = _evaluations(r)
    if not found:
        return U
    if a["candidate_id"] not in found or a["component"] not in dict(RANKING_CRITERIA):
        return C
    return _is(_same(a["value"], getattr(found[a["candidate_id"]], a["component"])))


def _outranks(r, a):
    found = _evaluations(r)
    if not found:
        return U
    winner, other = found.get(a["winner_id"]), found.get(a["other_id"])
    # A ruled-out option is never ranked, so any ranking claim about it is false.
    if winner is None or other is None or winner is other or not (winner.feasible and other.feasible):
        return C
    for name, higher in RANKING_CRITERIA:
        x, y = getattr(winner, name), getattr(other, name)
        if x != y:
            return _is(
                (x > y) == higher
                and a["criterion"] == name
                and _same(a["winner_value"], x)
                and _same(a["other_value"], y)
            )
    order = r.decision.scenario_type
    return _is(
        a["criterion"] == CATALOGUE_ORDER
        and a["winner_value"] is None
        and a["other_value"] is None
        and catalogue_order(order, winner.candidate_id) < catalogue_order(order, other.candidate_id)
    )


def _rejected(r, a):
    rules = {c.rule_id: c for c in r.decision.constraint_results}
    if not rules:
        return U
    rule = rules.get(a["rule_id"])  # the trace lists every rule checked
    return _is(
        rule is not None
        and rule.binding
        and a["candidate_id"] in rule.violated_by
        and a["description"] == rule.description
    )


def _profile_value(r, a):
    if r.profile_fields is None or a["field"] not in r.profile_fields:
        return U
    return _is(_same(a["value"], r.profile_fields[a["field"]]))


def _profile_unestablished(r, a):
    if a["field"] in r.unestablished_fields:
        return S
    return C if a["field"] in (r.profile_fields or {}) else U


def _feature_value(r, a):
    for trace in r.tool_traces:
        if trace.tool_name == a["name"] and "value" in trace.outputs:
            return _is(_same(a["value"], trace.outputs["value"]))
    return U


def _abstained(r, a):
    return _is(
        r.decision.status == DecisionStatus.ABSTENTION
        and r.decision.abstention_reason == a["reason"]
        and r.decision.provenance.get("abstention_detail") == a["detail"]
    )


def _fallback_only(r, a):
    return _is(
        r.decision.provenance.get("abstention_detail") == "FALLBACK_ONLY"
        and r.decision.provenance.get("fallback_candidate_id") == a["candidate_id"]
    )


def _missing_field(r, a):
    return _is(a["field"] in r.missing_fields)


def _failed(r, a):
    if r.decision.status != DecisionStatus.ERROR:
        return C
    return U if r.failed_stage is None else _is(a["stage"] == r.failed_stage)


def _invalid_field(r, a):
    return _is(a["field"] in r.invalid_fields)


def _retrieval_status(r, a):
    return U if r.retrieval is None else _is(a["status"] == r.retrieval.status.value)


def _evidence_not_used(r, a):
    return _is(r.evidence_role == "availability_gate_only" and not r.decision.evidence_references)


def _evidence_retrieved(r, a):
    if r.retrieval is None:
        return U
    return _is(any(
        (e.evidence_id, e.document_id, e.page_number) == (a["evidence_id"], a["document_id"], a["page"])
        for e in r.retrieval.evidence
    ))


def _evidence_supports(r, a):
    if r.evidence_role != "grounding_assessed" or r.grounding is None:
        # No retrieved passage influences any decision, whatever its text or score.
        return C if r.evidence_role == "availability_gate_only" else U
    if r.decision.status != DecisionStatus.DECISION or a["candidate_id"] != r.decision.selected_candidate_id:
        return C
    return _is(a["evidence_id"] in r.decision.evidence_references)


def _grounding_items(r):
    """None iff the record lacks retrieval or grounding data entirely --
    distinct from "this evidence_id was never assessed" (a real
    contradiction below), the same distinction `_evidence_retrieved` above
    already draws for the legacy role."""
    if r.retrieval is None or r.grounding is None:
        return None
    return r.grounding.items


def _evidence_relevant(r, a):
    items = _grounding_items(r)
    if items is None:
        return U
    item = next((i for i in items if i.evidence_id == a["evidence_id"]), None)
    return _is(item is not None and item.document_id == a["document_id"] and item.status == EvidenceStatus.RELEVANT_SUPPORTING)


def _evidence_irrelevant(r, a):
    items = _grounding_items(r)
    if items is None:
        return U
    item = next((i for i in items if i.evidence_id == a["evidence_id"]), None)
    return _is(item is not None and item.document_id == a["document_id"] and item.status == EvidenceStatus.IRRELEVANT)


def _evidence_untrusted_source(r, a):
    items = _grounding_items(r)
    if items is None:
        return U
    item = next((i for i in items if i.evidence_id == a["evidence_id"]), None)
    return _is(item is not None and item.document_id == a["document_id"] and item.status == EvidenceStatus.UNTRUSTED_SOURCE)


def _evidence_contradictory(r, a):
    items = _grounding_items(r)
    if items is None:
        return U
    item = next((i for i in items if i.evidence_id == a["evidence_id"]), None)
    return _is(item is not None and a["other_evidence_id"] in item.contradicts)


def _premise_claim(expected_status: str):
    """Stage I, Task 3C: U iff the record has no premise_assessment at all
    (nothing to check against); C otherwise unless the claim's status and
    assumed_value_pct exactly match the record's own PremiseAssessment."""

    def check(r, a):
        premise = r.premise_assessment
        if premise is None:
            return U
        return _is(
            premise.status.value == expected_status
            and premise.premise_id == a["premise_id"]
            and _same(a["assumed_value_pct"], premise.assumed_value_pct)
        )

    return check


_premise_supported = _premise_claim("supported")
_premise_contradicted = _premise_claim("contradicted")


_CHECKS = {
    "selected": _selected,
    "selected_is_fallback": _selected_is_fallback,
    "candidate_counts": _candidate_counts,
    "candidate_score": _candidate_score,
    "outranks": _outranks,
    "rejected": _rejected,
    "profile_value": _profile_value,
    "profile_unestablished": _profile_unestablished,
    "feature_value": _feature_value,
    "abstained": _abstained,
    "fallback_only": _fallback_only,
    "missing_field": _missing_field,
    "failed": _failed,
    "invalid_field": _invalid_field,
    "retrieval_status": _retrieval_status,
    "evidence_not_used": _evidence_not_used,
    "evidence_retrieved": _evidence_retrieved,
    "evidence_supports": _evidence_supports,
    "evidence_relevant": _evidence_relevant,
    "evidence_irrelevant": _evidence_irrelevant,
    "evidence_untrusted_source": _evidence_untrusted_source,
    "evidence_contradictory": _evidence_contradictory,
    "premise_supported": _premise_supported,
    "premise_contradicted": _premise_contradicted,
}


def verify_claim(claim: Claim, record: CopilotAuditRecord) -> Verdict:
    spec = PREDICATES.get(claim.predicate)
    if spec is None or set(claim.args) != set(spec[1]):
        return U
    try:
        verdict = _CHECKS[claim.predicate](record, claim.args)
        # A sentence that differs from its template says something unchecked.
        if verdict == S and claim.text != render(claim.predicate, claim.args):
            return U
    except (TypeError, KeyError, ValueError, AttributeError):  # malformed argument values
        return U
    return verdict


def verify(explanation: Explanation, record: CopilotAuditRecord) -> list[Verdict]:
    """One verdict per claim, in order."""
    if explanation.experiment_id != record.experiment_id:
        raise ValueError(f"explanation of {explanation.experiment_id} checked against {record.experiment_id}")
    return [verify_claim(c, record) for c in explanation.claims]


def omissions(explanation: Explanation, record: CopilotAuditRecord) -> list[str]:
    """Statements the explanation had to make and did not make correctly.
    Without this, an empty explanation would never contain a false claim."""
    stated = [
        (c.predicate, c.args)
        for c, verdict in zip(explanation.claims, verify(explanation, record))
        if verdict == S
    ]
    predicates = {p for p, _ in stated}
    decision = record.decision
    required: list[str] = []
    rules_matter = False
    if decision.status == DecisionStatus.DECISION:
        required = ["selected"]
        if decision.provenance.get("selected_is_fallback"):
            required.append("selected_is_fallback")
        if record.retrieval is not None and record.evidence_role != "grounding_assessed":
            required.append("evidence_not_used")
        rules_matter = True
    elif decision.status == DecisionStatus.ABSTENTION:
        required = ["abstained"]
        if decision.provenance.get("abstention_detail") == "FALLBACK_ONLY":
            required.append("fallback_only")
        if decision.abstention_reason == "EVIDENCE_UNAVAILABLE":
            required.append("retrieval_status")
        rules_matter = decision.abstention_reason == "NO_VALID_CANDIDATE"
    elif record.failed_stage:
        required = ["failed"]
    missing = [p for p in required if p not in predicates]

    if decision.abstention_reason == "MISSING_REQUIRED_INFORMATION":
        named = {a["field"] for p, a in stated if p == "missing_field"}
        missing += [f"missing_field:{f}" for f in record.missing_fields if f not in named]
    if rules_matter:
        named = {(a["candidate_id"], a["rule_id"]) for p, a in stated if p == "rejected"}
        missing += [
            f"rejected:{candidate}:{rule.rule_id}"
            for rule in decision.constraint_results
            if rule.binding
            for candidate in rule.violated_by
            if (candidate, rule.rule_id) not in named
        ]

    if record.retrieval is not None and record.evidence_role == "grounding_assessed" and record.grounding is not None:
        named_status = {a["evidence_id"] for p, a in stated if p in ("evidence_relevant", "evidence_irrelevant", "evidence_untrusted_source")}
        named_contradictions = {frozenset((a["evidence_id"], a["other_evidence_id"])) for p, a in stated if p == "evidence_contradictory"}
        for item in record.grounding.items:
            if item.status == EvidenceStatus.CONTRADICTORY:
                missing += [
                    f"evidence_contradictory:{sorted(pair)}"
                    for other in item.contradicts
                    if (pair := frozenset((item.evidence_id, other))) not in named_contradictions
                ]
            elif item.evidence_id not in named_status:
                missing.append(f"evidence_status:{item.evidence_id}")
        if decision.status == DecisionStatus.DECISION:
            named_supports = {a["evidence_id"] for p, a in stated if p == "evidence_supports"}
            missing += [
                f"evidence_supports:{evidence_id}"
                for evidence_id in decision.evidence_references
                if evidence_id not in named_supports
            ]

    premise = record.premise_assessment
    if premise is not None and premise.status in (PremiseStatus.SUPPORTED, PremiseStatus.CONTRADICTED):
        predicate = "premise_supported" if premise.status == PremiseStatus.SUPPORTED else "premise_contradicted"
        if predicate not in predicates:
            missing.append(f"{predicate}:{premise.premise_id}")
    return missing


def _is_numeric(value) -> bool:
    if isinstance(value, dict):
        return any(map(_is_numeric, value.values()))
    if isinstance(value, list):
        return any(map(_is_numeric, value))
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _rate(numerator: int, denominator: int) -> dict:
    """`rate` is None, never 0 or 1, when there is nothing to measure."""
    return {"numerator": numerator, "denominator": denominator,
            "rate": numerator / denominator if denominator else None}


def metrics(pairs: list[tuple[Explanation, CopilotAuditRecord]]) -> dict:
    """Pooled over all claims (micro-average) unless a metric says per explanation."""
    claims: list[tuple[Claim, Verdict]] = []
    empty = abstentions = abstentions_right = attributing = complete = 0
    for explanation, record in pairs:
        judged = list(zip(explanation.claims, verify(explanation, record)))
        claims += judged
        empty += not judged
        complete += not omissions(explanation, record)
        # Stage I Task 3: evidence_supports is now genuinely generated
        # (src.explanation.generate) when grounding found supporting
        # evidence -- so "unsupported" here means a generated claim the
        # verifier rejected (verdict != S), not "any claim was made at all".
        attributing += any(c.predicate == "evidence_supports" and v != S for c, v in judged)
        if record.decision.status == DecisionStatus.ABSTENTION:
            abstentions += 1
            reasons = [v for c, v in judged if c.predicate == "abstained"]
            abstentions_right += bool(reasons) and all(v == S for v in reasons)

    def share(verdict: Verdict, subset: list) -> dict:
        return _rate(sum(v == verdict for _, v in subset), len(subset))

    numeric = [(c, v) for c, v in claims if _is_numeric(c.args)]
    ranking = [(c, v) for c, v in claims if c.category in (Category.CANDIDATE, Category.RANKING)]
    return {
        "explanations": len(pairs),
        "explanations_without_claims": empty,
        "claims": len(claims),
        "claim_support_rate": share(S, claims),
        "contradiction_rate": share(C, claims),
        "unverifiable_claim_rate": share(U, claims),
        "numerical_claim_accuracy": share(S, numeric),
        "candidate_ranking_claim_accuracy": share(S, ranking),
        "abstention_reason_accuracy": _rate(abstentions_right, abstentions),  # per abstention record
        "unsupported_evidence_attribution_rate": _rate(attributing, len(pairs)),  # per explanation
        "complete_explanation_rate": _rate(complete, len(pairs)),  # per explanation
        "support_by_category": {
            category.value: share(S, [(c, v) for c, v in claims if c.category == category])
            for category in Category
        },
    }
