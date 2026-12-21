"""The explanation contract (docs/explanation_faithfulness_spec.md).

An explanation is a list of structured claims. Each claim's sentence is rendered
from its predicate and arguments by a fixed template, so the sentence cannot say
more than the checkable arguments do. There is no free-text field.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class Category(str, Enum):
    PROFILE = "profile"
    DERIVED_FEATURE = "derived_feature"
    CALCULATION = "calculation"
    CANDIDATE = "candidate"
    CONSTRAINT = "constraint"
    RANKING = "ranking"
    ABSTENTION = "abstention"
    ERROR = "error"
    EVIDENCE = "evidence"


#: Ranking criteria in the order they are applied: (score field, higher wins).
#: After these comes fixed catalogue order.
RANKING_CRITERIA: tuple[tuple[str, bool], ...] = (
    ("goal_alignment_score", True),
    ("suitability_score", False),
    ("financial_objective_score", True),
    ("liquidity_score", True),
)
CATALOGUE_ORDER = "catalogue_order"

_ABSTENTION_TEXT = {
    "MISSING_REQUIRED_INFORMATION": "required information is missing",
    "EVIDENCE_UNAVAILABLE": "the required document-availability check did not succeed",
    "NO_VALID_CANDIDATE": "no suitable option is available",
}
_DETAIL_TEXT = {
    "FALLBACK_ONLY": "only a default holding action passed the rules",
    "NO_FEASIBLE_CANDIDATE": "no option passed the rules",
    "UNRESOLVED_TIE": "two options could not be separated",
}


def _words(identifier: str) -> str:
    return identifier.replace("_", " ")


def _show(value) -> str:
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float):
        return f"{value:.6g}"
    if isinstance(value, list):
        return "; ".join(_show(v) for v in value) if value else "none"
    if isinstance(value, dict):
        return ", ".join(f"{_words(k)} {_show(v)}" for k, v in value.items())
    return str(value)


def _abstained(a: dict) -> str:
    reason = _ABSTENTION_TEXT.get(a["reason"], "see the recorded reason code")
    detail = f"; {_DETAIL_TEXT.get(a['detail'], a['detail'])}" if a["detail"] else ""
    return f"No recommendation was made: {reason}{detail} ({a['reason']})."


def _outranks(a: dict) -> str:
    head = f"{_words(a['winner_id'])} ranked above {_words(a['other_id'])}"
    if a["criterion"] == CATALOGUE_ORDER:
        return f"{head}: all four scores were equal, so the fixed catalogue order decided."
    better = "higher" if dict(RANKING_CRITERIA)[a["criterion"]] else "lower"
    return (
        f"{head} on the first criterion where they differ, {_words(a['criterion'])} "
        f"({better} is preferred: {_show(a['winner_value'])} against {_show(a['other_value'])})."
    )


#: predicate -> (category, argument names, sentence)
PREDICATES = {
    "selected": (Category.CANDIDATE, ("candidate_id",),
                 lambda a: f"The selected option is: {_words(a['candidate_id'])}."),
    "selected_is_fallback": (Category.CANDIDATE, ("candidate_id",),
                             lambda a: f"{_words(a['candidate_id'])} is a default holding action: it does not act on the question asked."),
    "candidate_counts": (Category.CALCULATION, ("total", "feasible"),
                         lambda a: f"{a['feasible']} of {a['total']} options passed the rules."),
    "candidate_score": (Category.CANDIDATE, ("candidate_id", "component", "value"),
                        lambda a: f"{_words(a['candidate_id'])} has {_words(a['component'])} {_show(a['value'])} (scale 0 to 1)."),
    "outranks": (Category.RANKING, ("winner_id", "other_id", "criterion", "winner_value", "other_value"), _outranks),
    "rejected": (Category.CONSTRAINT, ("candidate_id", "rule_id", "description"),
                 lambda a: f"{_words(a['candidate_id'])} was ruled out by {a['rule_id']}: {a['description']}."),
    "profile_value": (Category.PROFILE, ("field", "value"),
                      lambda a: f"Recorded {_words(a['field'])}: {_show(a['value'])}."),
    "profile_unestablished": (Category.PROFILE, ("field",),
                              lambda a: f"Your {_words(a['field'])} were not established, so nothing is assumed about them."),
    "feature_value": (Category.DERIVED_FEATURE, ("name", "value"),
                      lambda a: f"Calculated {_words(a['name'])}: {_show(a['value'])}."),
    "abstained": (Category.ABSTENTION, ("reason", "detail"), _abstained),
    "fallback_only": (Category.ABSTENTION, ("candidate_id",),
                      lambda a: f"The only option left was {_words(a['candidate_id'])}, which is not offered as a recommendation."),
    "missing_field": (Category.ABSTENTION, ("field",),
                      lambda a: f"Missing information: {_words(a['field'])}."),
    "failed": (Category.ERROR, ("stage",),
               lambda a: f"No recommendation was made because processing failed at the {a['stage']} stage."),
    "invalid_field": (Category.ERROR, ("field",),
                      lambda a: f"Invalid input: {_words(a['field'])}."),
    "retrieval_status": (Category.EVIDENCE, ("status",),
                         lambda a: f"Document retrieval status: {a['status']}."),
    "evidence_not_used": (Category.EVIDENCE, (),
                          lambda a: "Documents are retrieved only as an availability check. "
                                    "They played no part in scoring, rules or ranking."),
    "evidence_retrieved": (Category.EVIDENCE, ("evidence_id", "document_id", "page"),
                           lambda a: f"Retrieved during the check, not used to decide: {a['evidence_id']} "
                                     f"(document {a['document_id']}, page "
                                     f"{'not recorded' if a['page'] is None else a['page']})."),
    # Generated only when evidence_role == "grounding_assessed" and the named
    # evidence_id is genuinely in decision.evidence_references for the
    # selected candidate (src.explanation.generate._evidence) -- verified,
    # not assumed, by src.evaluation.faithfulness._evidence_supports.
    "evidence_supports": (Category.EVIDENCE, ("evidence_id", "candidate_id"),
                          lambda a: f"{a['evidence_id']} supports {_words(a['candidate_id'])}."),
    "evidence_relevant": (Category.EVIDENCE, ("evidence_id", "document_id"),
                         lambda a: f"{a['evidence_id']} (document {a['document_id']}) is topically relevant to "
                                   "this question and was treated as supporting evidence."),
    "evidence_irrelevant": (Category.EVIDENCE, ("evidence_id", "document_id"),
                           lambda a: f"{a['evidence_id']} (document {a['document_id']}) was retrieved but is not "
                                     "topically relevant to this question; it did not influence scoring, rules or ranking."),
    "evidence_untrusted_source": (Category.EVIDENCE, ("evidence_id", "document_id"),
                                 lambda a: f"{a['evidence_id']} (document {a['document_id']}) comes from a source "
                                           "whose publisher is not confirmed; treated as uncorroborated, not used as supporting evidence."),
    "evidence_contradictory": (Category.EVIDENCE, ("evidence_id", "other_evidence_id"),
                              lambda a: f"{a['evidence_id']} conflicts with {a['other_evidence_id']}; neither was "
                                        "used as supporting evidence, and scoring, rules and ranking used neither."),
    # Stage I, Task 3C: whether relevant evidence numerically agrees or
    # disagrees with the one scoring assumption this scenario type registers
    # (src.retrieval.grounding.PREMISES) -- verified, not assumed, by
    # src.evaluation.faithfulness._premise_supported/_premise_contradicted.
    "premise_supported": (Category.EVIDENCE, ("premise_id", "assumed_value_pct"),
                         lambda a: f"Retrieved evidence agrees with the assumption used in this decision's "
                                   f"calculations ({a['premise_id']}, {_show(a['assumed_value_pct'])}%)."),
    "premise_contradicted": (Category.EVIDENCE, ("premise_id", "assumed_value_pct"),
                            lambda a: f"No recommendation was made: retrieved evidence conflicts with the "
                                      f"assumption this decision's calculations would otherwise rely on "
                                      f"({a['premise_id']}, {_show(a['assumed_value_pct'])}%)."),
}


def render(predicate: str, args: dict) -> str:
    return PREDICATES[predicate][2](args)


class Claim(BaseModel):
    predicate: str
    args: dict = Field(default_factory=dict)
    text: str

    @property
    def category(self) -> Category | None:
        spec = PREDICATES.get(self.predicate)
        return spec[0] if spec else None


def claim(predicate: str, **args) -> Claim:
    return Claim(predicate=predicate, args=args, text=render(predicate, args))


DISCLAIMER = (
    "This describes what a software prototype recorded. It has not been validated as "
    "financial advice, and it does not show how the scores were calculated."
)


class Explanation(BaseModel):
    experiment_id: str
    claims: list[Claim] = Field(default_factory=list)

    @property
    def text(self) -> str:
        return "\n".join([c.text for c in self.claims] + [DISCLAIMER])
