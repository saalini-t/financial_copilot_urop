"""Evidence-grounding assessment (Stage I, Task 3).

A sidecar layer over the frozen `src.retrieval.evidence.EvidenceBundle`:
assigns each retrieved item a genuine status (relevant/irrelevant/
contradictory/untrusted-source) and derives a single bundle-level outcome
covering all 7 cases the design spec requires (see
docs/paper_revision/stage_i/evidence_grounding_architecture_spec.md).

Deliberately additive, never mutating: `src.retrieval.evidence` and
`src.retrieval.adapter` are frozen
(docs/paper_revision/integrity/stage_ad_and_support.sha256) and are read
here, never written to or re-shaped. Nothing in this module changes a
candidate's score, a hard-constraint verdict, or a ranking -- callers
decide what to do with an assessment; this module only produces one.

Relevance ground truth is document-topic-level, not claim-level: each of
the 5 corpus documents was authored for exactly one ScenarioType
(docs/dataset_cards/financial_corpus.md, "Proposed final corpus" table),
so "topically relevant" means "retrieved from the one document assigned to
this scenario type" -- independently declared below, not derived from BM25
scores, so it can actually catch an irrelevant top-ranked result instead of
rubber-stamping whatever came back first.

Stage I, Task 3C's rule/premise section (bottom of this file) keeps the same
discipline, plus one more: this module never imports from
`src.decision_engine` (tests/test_retrieval_independence.py) -- the
scoring-assumption constant a premise is checked against is always supplied
by the caller as a plain float, never looked up here.
"""

from __future__ import annotations

import re
from enum import Enum

from pydantic import BaseModel, Field

from src.models.scenario import ScenarioType
from src.retrieval.evidence import EvidenceBundle, RetrievalStatus, RetrievedEvidence

#: ScenarioType -> the one corpus document authored for it. Independently
#: declared, not inferred from retrieval scores or filenames at runtime.
SCENARIO_DOCUMENT: dict[ScenarioType, str] = {
    ScenarioType.BUDGETING: "budgeting_how_to_plan_your_budget",
    ScenarioType.DEBT_PRIORITIZATION: "debt_fl_loans",
    ScenarioType.EMERGENCY_FUND: "emergency_savings",
    ScenarioType.INVESTMENT_ALLOCATION: "investment_investor_guide",
    ScenarioType.RETIREMENT: "retirement_retirement_planning",
}

#: document_id -> publisher NOT confirmed institutional, transcribed from
#: src.retrieval.provenance.DOCUMENT_PROVENANCE's own publisher_confirmed
#: field (that frozen module exposes it per-document, not as a reusable
#: set). test_retrieval_grounding.py asserts this stays in sync with it.
UNCONFIRMED_PUBLISHER_DOCUMENTS: frozenset[str] = frozenset(
    {"budgeting_how_to_plan_your_budget", "retirement_retirement_planning"}
)

_PERCENT_RE = re.compile(r"(\d+(?:\.\d+)?)\s?%")


class EvidenceStatus(str, Enum):
    """Per-retrieved-item status. Priority when more than one applies:
    untrusted source > contradictory > irrelevant > relevant supporting --
    an unconfirmed-publisher passage is flagged regardless of topic match,
    since a reader's trust concern shouldn't be hidden by topical relevance."""

    RELEVANT_SUPPORTING = "relevant_supporting"
    IRRELEVANT = "irrelevant"
    CONTRADICTORY = "contradictory"
    UNTRUSTED_SOURCE = "untrusted_source"


class GroundingOutcome(str, Enum):
    """The bundle-level classification covering all 7 required cases."""

    RELEVANT_SUPPORTING = "relevant_supporting"
    IRRELEVANT_ONLY = "irrelevant_only"
    CONTRADICTORY = "contradictory"
    UNTRUSTED_SOURCE_ONLY = "untrusted_source_only"
    MISSING = "missing"
    RETRIEVAL_UNAVAILABLE = "retrieval_unavailable"
    RETRIEVAL_FAILURE = "retrieval_failure"


class EvidenceAssessment(BaseModel):
    evidence_id: str
    document_id: str
    status: EvidenceStatus
    topic_relevant: bool
    source_trusted: bool
    applicable_claim: str = Field(description="The ScenarioType this evidence was assessed against")
    contradicts: list[str] = Field(
        default_factory=list, description="evidence_id values this item numerically disagrees with"
    )


class BundleGroundingAssessment(BaseModel):
    scenario_type: ScenarioType
    bundle_status: RetrievalStatus
    items: list[EvidenceAssessment] = Field(default_factory=list)
    relevant_evidence_ids: list[str] = Field(default_factory=list)
    has_contradiction: bool = False

    @property
    def has_relevant_supporting(self) -> bool:
        return bool(self.relevant_evidence_ids)

    @property
    def outcome(self) -> GroundingOutcome:
        if self.bundle_status == RetrievalStatus.UNAVAILABLE:
            return GroundingOutcome.RETRIEVAL_UNAVAILABLE
        if self.bundle_status == RetrievalStatus.FAILURE:
            return GroundingOutcome.RETRIEVAL_FAILURE
        if not self.items:
            return GroundingOutcome.MISSING  # NO_RESULTS, or SUCCESS with an empty evidence list
        if self.has_contradiction:
            return GroundingOutcome.CONTRADICTORY
        if self.relevant_evidence_ids:
            return GroundingOutcome.RELEVANT_SUPPORTING
        if any(i.status == EvidenceStatus.UNTRUSTED_SOURCE for i in self.items):
            return GroundingOutcome.UNTRUSTED_SOURCE_ONLY
        return GroundingOutcome.IRRELEVANT_ONLY if self.items else GroundingOutcome.MISSING


def _percent_claims(text: str) -> set[float]:
    """Every standalone percentage figure in the text, e.g. {7.0} for "an
    inflation rate of 7%". Makes no attempt to associate a figure with a
    named concept -- see `detect_contradiction` for why that's deliberate."""
    return {float(m) for m in _PERCENT_RE.findall(text)}


def detect_contradiction(a: RetrievedEvidence, b: RetrievedEvidence) -> bool:
    """True iff both passages assert a percentage figure and the two sets
    of figures are completely disjoint. Necessarily approximate: this
    cannot verify the two figures describe the same underlying concept,
    only that each passage makes some numeric claim and the two sets never
    overlap. On this project's real 5-document, one-document-per-topic
    corpus this can only ever fire against a synthetic fixture, never a
    real retrieval (no scenario type has two relevant documents to
    disagree) -- see docs/paper_revision/stage_i/corpus_quality_report.md.
    Kept wired and tested rather than omitted, so a future second corpus
    version exercises real behaviour instead of new, unverified code."""
    if a.document_id == b.document_id:
        return False
    claims_a, claims_b = _percent_claims(a.retrieved_text), _percent_claims(b.retrieved_text)
    if not claims_a or not claims_b:
        return False
    return claims_a.isdisjoint(claims_b)


def assess_item(evidence: RetrievedEvidence, scenario_type: ScenarioType) -> EvidenceAssessment:
    topic_relevant = evidence.document_id == SCENARIO_DOCUMENT.get(scenario_type)
    source_trusted = evidence.document_id not in UNCONFIRMED_PUBLISHER_DOCUMENTS
    if not source_trusted:
        status = EvidenceStatus.UNTRUSTED_SOURCE
    elif topic_relevant:
        status = EvidenceStatus.RELEVANT_SUPPORTING
    else:
        status = EvidenceStatus.IRRELEVANT
    return EvidenceAssessment(
        evidence_id=evidence.evidence_id,
        document_id=evidence.document_id,
        status=status,
        topic_relevant=topic_relevant,
        source_trusted=source_trusted,
        applicable_claim=scenario_type.value,
    )


def assess_bundle(bundle: EvidenceBundle, scenario_type: ScenarioType) -> BundleGroundingAssessment:
    """Never raises on a FAILURE/UNAVAILABLE/NO_RESULTS bundle -- mirrors
    those statuses into an assessment with no items, so a caller never has
    to special-case "there was nothing to assess" separately from this
    module's own output."""
    if bundle.status != RetrievalStatus.SUCCESS:
        return BundleGroundingAssessment(scenario_type=scenario_type, bundle_status=bundle.status)

    items = [assess_item(e, scenario_type) for e in bundle.evidence]
    by_id = {e.evidence_id: e for e in bundle.evidence}
    relevant = [i for i in items if i.status == EvidenceStatus.RELEVANT_SUPPORTING]
    for idx, item_a in enumerate(relevant):
        for item_b in relevant[idx + 1 :]:
            if detect_contradiction(by_id[item_a.evidence_id], by_id[item_b.evidence_id]):
                item_a.contradicts.append(item_b.evidence_id)
                item_b.contradicts.append(item_a.evidence_id)
                item_a.status = EvidenceStatus.CONTRADICTORY
                item_b.status = EvidenceStatus.CONTRADICTORY

    return BundleGroundingAssessment(
        scenario_type=scenario_type,
        bundle_status=bundle.status,
        items=items,
        relevant_evidence_ids=[i.evidence_id for i in items if i.status == EvidenceStatus.RELEVANT_SUPPORTING],
        has_contradiction=any(i.status == EvidenceStatus.CONTRADICTORY for i in items),
    )


# --- Rule/premise-level evidence grounding (Stage I, Task 3C) --------------
#
# Closes the one gap docs/paper_revision/stage_i/evidence_grounding_closure_audit.md
# flagged as open: contradictory evidence about a required premise did not
# itself trigger abstention. This section is deliberately narrow: it checks
# one externally-sourced *assumption constant* already embedded in the
# frozen scoring/hard-constraint logic against the retrieved evidence's own
# numeric claims -- it never changes a score, a hard-constraint verdict, or
# a ranking, and it never requires evidence for a rule that does not use one.
#
# Each PREMISES entry below was decided from direct inspection of the real
# corpus text (data/external/financial_corpus/extracted_text), not assumed:
# see docs/paper_revision/stage_i/evidence_premise_grounding.md for the full
# survey. Only RETIREMENT is enabled.

#: Treat two percentages as matching within this many points (e.g. "about 7%"
#: reported as 6.6-7.4 should not read as contradicting an assumed 7.0).
_PREMISE_TOLERANCE_PCT = 0.5


class PremiseStatus(str, Enum):
    SUPPORTED = "supported"
    CONTRADICTED = "contradicted"
    NOT_ASSESSED = "not_assessed"  # relevant evidence exists but states no percentage figure
    NOT_APPLICABLE = "not_applicable"  # no premise registered, not required, or this user/tier isn't checked
    EVIDENCE_MISSING = "evidence_missing"  # SUCCESS bundle, but no topically relevant evidence
    RETRIEVAL_UNAVAILABLE = "retrieval_unavailable"
    RETRIEVAL_FAILURE = "retrieval_failure"


class EvidencePremise(BaseModel):
    premise_id: str
    scenario_type: ScenarioType
    description: str
    requires_evidence: bool = False
    rule_ids: list[str] = Field(
        default_factory=list, description="Informational only: the CP_* hard-constraint or scoring-formula id(s) this premise backs"
    )


#: One candidate premise per scenario type -- `requires_evidence=True` only
#: where real corpus text was verified to make the check safe rather than a
#: source of spurious abstentions (docs/paper_revision/stage_i/
#: evidence_premise_grounding.md Section 2).
PREMISES: dict[ScenarioType, EvidencePremise] = {
    ScenarioType.RETIREMENT: EvidencePremise(
        premise_id="retirement_assumed_annual_return",
        scenario_type=ScenarioType.RETIREMENT,
        description=(
            "ASSUMED_ANNUAL_RETURN (src.decision_engine.tools.retirement_projection) is the "
            "growth-rate benchmark on_track_ratio uses for every retirement candidate's score "
            "and CP_R_HC1's feasibility check. Enabled: the real corpus document "
            "(retirement_retirement_planning) states exactly one percentage figure, 7%, matching "
            "the MODERATE tier's assumed value by direct text inspection -- content-wise the "
            "cleanest of the 5 scenario types' assumption constants. The caller "
            "(src.pipeline.copilot) checks this only for MODERATE risk tolerance: the document "
            "does not attribute its one figure to a specific risk tier, so comparing it against "
            "the LOW (4%) or HIGH (10%) tiers would manufacture spurious contradictions rather "
            "than detect real ones. NOT YET reachable through a real retrieval call, however: "
            "retirement_retirement_planning is itself in UNCONFIRMED_PUBLISHER_DOCUMENTS above, so "
            "assess_bundle always classifies it UNTRUSTED_SOURCE, never RELEVANT_SUPPORTING -- this "
            "premise is, on today's corpus, in the same category Task 3 already documented for "
            "item-vs-item contradiction: real, tested code, exercised only via a synthetic fixture "
            "or monkeypatch, not yet reachable on a real run (tests/test_premise_grounding.py:: "
            "test_premise_is_unreachable_through_the_real_retirement_document proves and protects "
            "this). Would become reachable if a future corpus replaces the retirement document "
            "with a confirmed-publisher source, per corpus_quality_report.md's own standing "
            "improvement proposal."
        ),
        requires_evidence=True,
        rule_ids=["SCORING:ASSUMED_ANNUAL_RETURN[MODERATE]", "CP_R_HC1"],
    ),
    ScenarioType.BUDGETING: EvidencePremise(
        premise_id="budgeting_healthy_savings_rate",
        scenario_type=ScenarioType.BUDGETING,
        description=(
            "HEALTHY_SAVINGS_RATE (src.decision_engine.scoring) is a 20% benchmark used across "
            "every budgeting candidate's score. NOT enabled: the real corpus document "
            "(budgeting_how_to_plan_your_budget) contains zero percentage figures in its "
            "extracted text, so this premise could never be assessed as supported or "
            "contradicted on real data -- enabling it would only ever exercise a synthetic fixture."
        ),
        rule_ids=["SCORING:HEALTHY_SAVINGS_RATE"],
    ),
    ScenarioType.DEBT_PRIORITIZATION: EvidencePremise(
        premise_id="debt_high_apr_ceiling",
        scenario_type=ScenarioType.DEBT_PRIORITIZATION,
        description=(
            "HIGH_APR_CEILING (src.decision_engine.scoring) is a 25% benchmark used across every "
            "debt candidate's score. NOT enabled: the real corpus document (debt_fl_loans) "
            "contains exactly one percentage figure, 12%, disjoint from 25% -- but inspecting the "
            "surrounding text gives no indication it describes the same 'what counts as high "
            "interest' concept. The percent-only heuristic this module uses cannot tell the two "
            "apart, so enabling this premise would risk a demonstrated false-positive abstention "
            "from the first real run, not a genuine catch."
        ),
        rule_ids=["SCORING:HIGH_APR_CEILING"],
    ),
    ScenarioType.INVESTMENT_ALLOCATION: EvidencePremise(
        premise_id="investment_risk_base_equity_pct",
        scenario_type=ScenarioType.INVESTMENT_ALLOCATION,
        description=(
            "INVESTMENT_RISK_BASE (src.decision_engine.scoring) is the per-risk-tier equity-"
            "percentage benchmark. NOT enabled: the real corpus document "
            "(investment_investor_guide) contains eight distinct percentage figures (5, 10, 15, "
            "20, 30, 40, 50, 60, 70%), almost certainly an asset-allocation table spanning many "
            "risk tiers in one passage -- a single assumed value will routinely co-occur with "
            "some other figure in the same chunk regardless of which one the chunk actually "
            "discusses, making a disjointness test close to meaningless here."
        ),
        rule_ids=["SCORING:INVESTMENT_RISK_BASE"],
    ),
    ScenarioType.EMERGENCY_FUND: EvidencePremise(
        premise_id="emergency_fund_coverage_months",
        scenario_type=ScenarioType.EMERGENCY_FUND,
        description=(
            "The emergency-fund benchmark (3-6 months of expenses) is a duration, not a "
            "percentage; this module's percent-only contradiction detector has no representation "
            "for it. NOT enabled -- a structural limitation, not an oversight (the same kind of "
            "honestly-reported gap already documented for stemming in corpus_quality_report.md)."
        ),
        rule_ids=["SCORING:EMERGENCY_FUND_TARGETS", "CP_EF_HC1", "CP_EF_HC2", "CP_EF_HC3"],
    ),
}


class PremiseAssessment(BaseModel):
    premise_id: str
    scenario_type: ScenarioType
    status: PremiseStatus
    assumed_value_pct: float | None = None
    evidence_ids: list[str] = Field(
        default_factory=list, description="Relevant evidence_id values the status was decided from, if any"
    )
    description: str = ""


def assess_premise(
    bundle: EvidenceBundle, grounding: BundleGroundingAssessment, assumed_value_pct: float | None
) -> PremiseAssessment:
    """Never raises. `assumed_value_pct` is the caller's responsibility, not
    this module's: src/retrieval/ must stay decoupled from decision_engine
    (tests/test_retrieval_independence.py), so the actual scoring-assumption
    constant is looked up by the caller (src.pipeline.copilot), which already
    composes both packages, and handed in as a plain float -- None means
    "the caller determined no check applies here" (e.g. an unregistered
    scenario type, or a risk tier this premise does not cover) and maps
    directly to NOT_APPLICABLE. Only reaches SUPPORTED/CONTRADICTED on a
    SUCCESS bundle with at least one topically relevant item stating a
    percentage."""
    premise = PREMISES.get(grounding.scenario_type)
    if premise is None or not premise.requires_evidence or assumed_value_pct is None:
        return PremiseAssessment(
            premise_id=premise.premise_id if premise else "none",
            scenario_type=grounding.scenario_type,
            status=PremiseStatus.NOT_APPLICABLE,
            description=premise.description if premise else "",
        )
    if grounding.bundle_status == RetrievalStatus.UNAVAILABLE:
        return PremiseAssessment(
            premise_id=premise.premise_id, scenario_type=grounding.scenario_type, status=PremiseStatus.RETRIEVAL_UNAVAILABLE
        )
    if grounding.bundle_status == RetrievalStatus.FAILURE:
        return PremiseAssessment(
            premise_id=premise.premise_id, scenario_type=grounding.scenario_type, status=PremiseStatus.RETRIEVAL_FAILURE
        )
    if not grounding.relevant_evidence_ids:
        return PremiseAssessment(
            premise_id=premise.premise_id, scenario_type=grounding.scenario_type, status=PremiseStatus.EVIDENCE_MISSING
        )

    by_id = {e.evidence_id: e for e in bundle.evidence}
    claims: set[float] = set()
    for evidence_id in grounding.relevant_evidence_ids:
        item = by_id.get(evidence_id)
        if item is not None:
            claims |= _percent_claims(item.retrieved_text)
    if not claims:
        return PremiseAssessment(
            premise_id=premise.premise_id,
            scenario_type=grounding.scenario_type,
            status=PremiseStatus.NOT_ASSESSED,
            assumed_value_pct=assumed_value_pct,
            evidence_ids=list(grounding.relevant_evidence_ids),
        )
    supported = any(abs(c - assumed_value_pct) <= _PREMISE_TOLERANCE_PCT for c in claims)
    return PremiseAssessment(
        premise_id=premise.premise_id,
        scenario_type=grounding.scenario_type,
        status=PremiseStatus.SUPPORTED if supported else PremiseStatus.CONTRADICTED,
        assumed_value_pct=assumed_value_pct,
        evidence_ids=list(grounding.relevant_evidence_ids),
    )
