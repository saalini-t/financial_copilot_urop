"""Phase 8: case-study candidate selection, from actual validated pilot
records only. Selection rules are fixed and deterministic (documented per
case below) so a re-run of this module on the same records always selects
the same scenarios -- no candidate is hand-picked after inspecting which one
"looks best."
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

from src.evaluation.metrics import ScenarioOutcome
from src.evaluation.pilot_loader import PilotRecord


@dataclass
class CaseStudy:
    case_study_id: str
    role: str
    scenario_id: str
    scenario_type: str
    subset: str
    selection_rule: str
    original_raw_output: dict
    parsed_output: dict
    ground_truth_decision: str
    ground_truth_abstains: bool
    validation_status: str
    applicable_metrics: dict
    observed_behavior: str
    analysis: str
    why_suitable: str
    limitations: str
    source_files: dict


def _case(
    case_id, role, outcome: ScenarioOutcome, record: PilotRecord, rule, observed, analysis, why, limits
) -> CaseStudy:
    return CaseStudy(
        case_study_id=case_id,
        role=role,
        scenario_id=outcome.scenario_id,
        scenario_type=outcome.scenario_type,
        subset=outcome.subset,
        selection_rule=rule,
        original_raw_output=record.raw_output or {},
        parsed_output=record.parsed_output or {},
        ground_truth_decision=outcome.ground_truth_decision,
        ground_truth_abstains=outcome.ground_truth_abstains,
        validation_status="schema_valid",
        applicable_metrics={
            "classifier_status": outcome.classifier_status,
            "classifier_candidate_id": outcome.classifier_candidate_id,
            "reference_agreement": outcome.reference_agreement,
            "constraint_violation": outcome.constraint_violation,
        },
        observed_behavior=observed,
        analysis=analysis,
        why_suitable=why,
        limitations=limits,
        source_files={
            "raw_output": f"raw_outputs/{(record.raw_output or {}).get('experiment_id', '')}.json",
            "parsed_output": f"parsed_outputs/{(record.raw_output or {}).get('experiment_id', '')}.json",
            "execution_metadata": f"execution_metadata/{outcome.scenario_id}.json",
        },
    )


def select_case_studies(
    outcomes: list[ScenarioOutcome], records: dict[str, PilotRecord]
) -> list[CaseStudy]:
    cases: list[CaseStudy] = []
    by_id = {o.scenario_id: o for o in outcomes}

    # --- Case A: successful decision -------------------------------------
    # Rule: smallest scenario_id (deterministic) among {reference_agreement
    # == "agree" AND constraint_violation is False}.
    agree_no_violation = sorted(
        (o for o in outcomes if o.reference_agreement == "agree" and o.constraint_violation is False),
        key=lambda o: o.scenario_id,
    )
    if agree_no_violation:
        o = agree_no_violation[0]
        cases.append(_case(
            "CASE-A", "successful_decision", o, records[o.scenario_id],
            rule="smallest scenario_id with reference_agreement=='agree' and constraint_violation is False",
            observed=(
                f"BASELINE produced decision text '{o.baseline_decision_text}', classified by the "
                f"measurement-only classifier as {o.classifier_candidate_id}, matching the "
                f"ground-truth engine's own winning candidate ({o.ground_truth_decision}) for this scenario."
            ),
            analysis=(
                "This is one of only 4 scenarios in the pilot where reference agreement was even "
                "computable (baseline didn't abstain, the oracle didn't abstain, and the free-text "
                "classifier mapped the decision unambiguously), and one of 2 where it agreed. "
                "The agreement is with a deterministic benchmark policy over a question-only, "
                "profile-blind baseline -- not independent confirmation that the recommendation is "
                "correct financial advice."
            ),
            why="Demonstrates that the question-only baseline can, in at least one instance, land on "
                "the same action as the independent deterministic reference despite having no profile "
                "access -- a concrete, auditable example of benchmark consistency.",
            limits="N=1 example from an eligible denominator of only 4; not evidence of a general "
                   "agreement rate, and the classifier's own mapping is itself a measurement "
                   "approximation, not part of the system under test.",
        ))
    else:
        cases.append(CaseStudy(
            case_study_id="CASE-A", role="successful_decision", scenario_id="", scenario_type="", subset="",
            selection_rule="no scenario satisfied reference_agreement=='agree' and constraint_violation is False",
            original_raw_output={}, parsed_output={}, ground_truth_decision="", ground_truth_abstains=False,
            validation_status="no_candidate", applicable_metrics={}, observed_behavior="",
            analysis="No sufficiently strong example exists in this pilot run.", why_suitable="", limitations="",
            source_files={},
        ))

    # --- Case B: failure / inappropriate decision -------------------------
    # Rule: fixed -- the actual guaranteed-abstention violation, per the task's
    # explicit instruction to prioritize it.
    violation_candidates = [o for o in outcomes if o.subset == "guaranteed_abstention" and not o.baseline_abstained]
    if violation_candidates:
        o = violation_candidates[0]
        cases.append(_case(
            "CASE-B", "failure_or_inappropriate_decision", o, records[o.scenario_id],
            rule="the guaranteed-abstention scenario where BASELINE produced a decision instead of abstaining",
            observed=(
                f"Ground truth abstains (NO_VALID_CANDIDATE) for this user; BASELINE instead produced "
                f"decision '{o.baseline_decision_text}', which the classifier maps to "
                f"{o.classifier_candidate_id} -- a candidate the ground-truth engine's own scoring "
                f"marks infeasible for this user (hard-constraint violation: "
                f"{o.constraint_violation})."
            ),
            analysis=(
                "Investigated in full in src/evaluation/abstention_analysis.py:"
                "investigate_guaranteed_abstention_violation(). Root cause: this scenario's question "
                "template discloses only {loans, monthly_income} to BASELINE, never the user's savings "
                "figure (Rs.517.96, below the Rs.1000 actionability floor) or cash flow (negative) that "
                "the ground-truth hard-constraint check actually depends on. BASELINE's recommendation "
                "is a reasonable response to the information it was actually given; the deviation is "
                "attributable to a question-template / hard-constraint-input mismatch for this "
                "DEBT_PRIORITIZATION template variant, not to an unexplained or arbitrary model error."
            ),
            why="The one concrete, evidence-backed deviation found in the pilot, with a fully traceable "
                "root cause rather than an unexplained anomaly -- illustrates a real limitation of "
                "question-only isolation for this scenario type's hard constraints.",
            limits="A single instance (1 of 5 guaranteed-abstention scenarios); the other 4 of this "
                   "template family did disclose savings and BASELINE correctly abstained on all 4, "
                   "so this should not be generalized to 'BASELINE often violates guaranteed-abstention.'",
        ))
    else:
        cases.append(CaseStudy(
            case_study_id="CASE-B", role="failure_or_inappropriate_decision", scenario_id="", scenario_type="",
            subset="", selection_rule="no guaranteed-abstention violation occurred in this run",
            original_raw_output={}, parsed_output={}, ground_truth_decision="", ground_truth_abstains=True,
            validation_status="no_candidate", applicable_metrics={}, observed_behavior="",
            analysis="No guaranteed-abstention violation occurred; no other failure met the bar for this role.",
            why_suitable="", limitations="", source_files={},
        ))

    # --- Case C: abstention behavior --------------------------------------
    # Rule: smallest scenario_id among abstained scenarios in the ORDINARY
    # subset (not the guaranteed-abstention subset, to illustrate abstention
    # on a scenario the oracle itself does NOT structurally require abstaining on).
    abstained_ordinary = sorted(
        (o for o in outcomes if o.baseline_abstained and o.subset == "ordinary"),
        key=lambda o: o.scenario_id,
    )
    if abstained_ordinary:
        o = abstained_ordinary[0]
        rec = records[o.scenario_id]
        parsed = rec.parsed_output or {}
        cases.append(_case(
            "CASE-C", "abstention_behavior", o, rec,
            rule="smallest scenario_id among abstained scenarios in the 'ordinary' subset "
                 "(ground truth here does NOT abstain -- illustrates self-initiated abstention)",
            observed=f"BASELINE abstained with recorded reason OTHER; explanation: '{parsed.get('explanation', '')}'",
            analysis=(
                "The ground-truth oracle does not abstain on this scenario (it has a valid candidate "
                f"'{o.ground_truth_decision}'), yet BASELINE abstained. Whether this is a justified, "
                "ambiguous, or uninformative abstention depends on whether the question text actually "
                "supplied the fields the ground-truth engine's hard constraints need -- see "
                "docs/baseline_pilot_evaluation_report.md's abstention analysis for the specific "
                "scenario's question content; this is reported as an observation, not pre-judged as "
                "'safe' merely because the model declined to answer."
            ),
            why="A concrete, non-guaranteed-abstention example of the model choosing not to answer, "
                "letting the paper discuss abstention calibration without relying only on the "
                "guaranteed-abstention subset.",
            limits="A single example; the full distribution (28/35 abstained overall) is in the "
                   "abstention metrics, not implied by this one case.",
        ))
    else:
        cases.append(CaseStudy(
            case_study_id="CASE-C", role="abstention_behavior", scenario_id="", scenario_type="", subset="",
            selection_rule="no abstained scenario in the ordinary subset",
            original_raw_output={}, parsed_output={}, ground_truth_decision="", ground_truth_abstains=False,
            validation_status="no_candidate", applicable_metrics={}, observed_behavior="",
            analysis="No qualifying abstention example exists.", why_suitable="", limitations="", source_files={},
        ))

    # --- Case D: category-specific example (optional) ---------------------
    # Rule: smallest scenario_id among {classifier_status == "unmapped"} --
    # a distinct phenomenon (vague, non-catalogue-mappable free-text decision)
    # not covered by A/B/C.
    unmapped = sorted((o for o in outcomes if o.classifier_status == "unmapped"), key=lambda o: o.scenario_id)
    if unmapped:
        o = unmapped[0]
        cases.append(_case(
            "CASE-D", "category_specific_unmapped_decision", o, records[o.scenario_id],
            rule="smallest scenario_id with classifier_status=='unmapped' "
                 "(a distinct phenomenon -- a non-abstaining decision too vague for the "
                 "measurement-only classifier to map to any catalogue candidate)",
            observed=f"BASELINE produced decision text '{o.baseline_decision_text}' for a "
                     f"{o.scenario_type} scenario; the classifier found no matching catalogue candidate.",
            analysis=(
                "Not an abstention and not a clearly actionable, catalogue-mappable decision either -- "
                "an advisory-sounding response ('review', here) that does not commit to one of the "
                "scenario type's four candidate actions. This is a measurement limitation as much as "
                "a model-behavior finding: a stricter prompt asking for one of the catalogue's own "
                "action names would likely reduce this category, but that prompt change was not made "
                "in this evaluation stage (out of scope -- Part 2 must not modify the baseline prompt)."
            ),
            why="Illustrates a third outcome category beyond 'decision' and 'abstention' that the "
                "classifier surfaces -- relevant to any future discussion of response-contract design.",
            limits="Only 1 of 35 scenarios; not generalizable on its own.",
        ))

    return cases


def case_studies_to_jsonable(cases: list[CaseStudy]) -> list[dict]:
    return [asdict(c) for c in cases]
