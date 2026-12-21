"""Tests for the Part 2 evaluation pipeline (src/evaluation/, plus
experiments/evaluate_baseline_pilot.py). Entirely offline: no real LLM is
called, and no frozen dataset, pilot protocol, baseline prompt, or official
raw output is modified by any test here.
"""

from __future__ import annotations

import json

import pytest

from src.evaluation import abstention_analysis as aa
from src.evaluation import case_studies as cs
from src.evaluation import metrics
from src.evaluation import validation as val
from src.evaluation.decision_classifier import classify
from src.evaluation.pilot_loader import (
    ALL_PILOT_SCENARIO_IDS,
    EDGE_CASE_SCENARIO_IDS,
    GUARANTEED_ABSTENTION_SCENARIO_IDS,
    ORDINARY_SCENARIO_IDS,
    PilotRecord,
    discover_run_dirs,
    load_frozen_benchmark,
    load_pilot_records,
    load_run_summary,
    official_run_dir,
    scenario_subset,
)
from src.models.scenario import ScenarioType


# ---------------------------------------------------------------------------
# pilot_loader
# ---------------------------------------------------------------------------

def test_the_three_strata_are_disjoint_and_cover_exactly_35():
    assert len(ALL_PILOT_SCENARIO_IDS) == 35
    assert len(set(ALL_PILOT_SCENARIO_IDS)) == 35
    assert len(ORDINARY_SCENARIO_IDS) == 20
    assert len(EDGE_CASE_SCENARIO_IDS) == 10
    assert len(GUARANTEED_ABSTENTION_SCENARIO_IDS) == 5


def test_strata_match_experiments_baseline_pilot_flat_list():
    from experiments.baseline_pilot import PILOT_SCENARIO_IDS

    assert sorted(ALL_PILOT_SCENARIO_IDS) == sorted(PILOT_SCENARIO_IDS)


def test_scenario_subset_classifies_correctly_and_rejects_unauthorized():
    assert scenario_subset("S000126") == "ordinary"
    assert scenario_subset("S004816") == "edge_case"
    assert scenario_subset("S001867") == "guaranteed_abstention"
    with pytest.raises(KeyError):
        scenario_subset("S999999")


def test_official_run_dir_raises_on_zero_run_dirs(tmp_path):
    with pytest.raises(FileNotFoundError):
        official_run_dir(tmp_path / "does_not_exist")


def test_official_run_dir_raises_on_multiple_run_dirs(tmp_path):
    (tmp_path / "run_a").mkdir()
    (tmp_path / "run_b").mkdir()
    with pytest.raises(RuntimeError, match="exactly one"):
        official_run_dir(tmp_path)


def test_official_run_dir_returns_the_single_real_run():
    run_dir = official_run_dir()
    assert run_dir.is_dir()
    assert len(discover_run_dirs()) == 1


def test_load_pilot_records_against_the_real_official_run():
    run_dir = official_run_dir()
    records = load_pilot_records(run_dir)
    assert len(records) == 35
    for sid in ALL_PILOT_SCENARIO_IDS:
        assert sid in records
        r = records[sid]
        assert r.raw_output is not None
        assert r.parsed_output is not None
        assert r.execution_metadata is not None
        assert r.raw_output["scenario_id"] == sid


def test_load_run_summary_matches_approved_sample():
    run_dir = official_run_dir()
    summary = load_run_summary(run_dir)
    assert summary["approved_scenario_count"] == 35
    assert sorted(summary["scenario_ids_attempted"]) == sorted(ALL_PILOT_SCENARIO_IDS)


# ---------------------------------------------------------------------------
# validation
# ---------------------------------------------------------------------------

def _fake_record(scenario_id, abstained=False, decision="x", experiment_id="e1"):
    raw = {
        "experiment_id": experiment_id,
        "configuration": "baseline",
        "scenario_id": scenario_id,
        "user_id": "U000001",
        "decision": "" if abstained else decision,
        "abstention": abstained,
        "abstention_reason": "OTHER" if abstained else None,
        "explanation": "e",
        "evidence": [],
        "confidence": {"available": False, "value": None, "method": "not_applicable", "reason": "x"},
        "artifacts": [],
        "execution_metadata": {"configuration": "baseline"},
    }
    parsed = {
        "experiment_id": experiment_id, "scenario_id": scenario_id,
        "decision": raw["decision"], "explanation": "e", "abstention": abstained,
        "abstention_reason": raw["abstention_reason"], "outcome": "decision" if not abstained else "abstained_other",
    }
    meta = {"scenario_id": scenario_id, "experiment_id": experiment_id, "status": "success"}
    return PilotRecord(scenario_id=scenario_id, experiment_id=experiment_id, raw_output=raw, parsed_output=parsed, execution_metadata=meta)


def test_check_coverage_detects_missing_and_unauthorized():
    records = {sid: _fake_record(sid) for sid in ALL_PILOT_SCENARIO_IDS[:34]}  # drop one
    records["S999999"] = _fake_record("S999999")  # add an unauthorized one
    report = val.check_coverage(records)
    assert not report.all_covered
    assert len(report.missing_scenario_ids) == 1
    assert report.unauthorized_scenario_ids == ["S999999"]


def test_check_coverage_passes_on_the_real_official_run():
    run_dir = official_run_dir()
    records = load_pilot_records(run_dir)
    report = val.check_coverage(records)
    assert report.all_covered
    assert report.missing_scenario_ids == []
    assert report.unauthorized_scenario_ids == []


def test_find_duplicate_scenario_ids_on_the_real_official_run():
    run_dir = official_run_dir()
    duplicates = val.find_duplicate_scenario_ids(run_dir / "raw_outputs")
    assert duplicates == []


def test_validate_scenario_flags_missing_record():
    result = val.validate_scenario("S000126", None, None)
    assert result.decision_status == "missing"
    assert not result.schema_valid


def test_validate_scenario_schema_valid_decision_and_abstention():
    rec_decision = _fake_record("S000126", abstained=False)
    result = val.validate_scenario("S000126", rec_decision, None)
    assert result.schema_valid
    assert result.decision_status == "decision"

    rec_abstain = _fake_record("S000155", abstained=True)
    result2 = val.validate_scenario("S000155", rec_abstain, None)
    assert result2.schema_valid
    assert result2.decision_status == "abstention"


def test_validate_scenario_catches_schema_violation():
    rec = _fake_record("S000126", abstained=True)
    rec.raw_output["abstention_reason"] = None  # violates the frozen model_validator
    result = val.validate_scenario("S000126", rec, None)
    assert not result.schema_valid
    assert result.decision_status == "invalid"


def test_validate_all_on_real_official_run_reports_35_schema_valid():
    run_dir = official_run_dir()
    records = load_pilot_records(run_dir)
    results = val.validate_all(run_dir, records)
    summary = val.validation_summary(results)
    assert summary["total_scenarios_checked"] == 35
    assert summary["schema_valid"] == 35
    assert summary["experiment_id_inconsistencies"] == []


# ---------------------------------------------------------------------------
# decision_classifier
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "scenario_type,text,expected_status,expected_candidate",
    [
        (ScenarioType.BUDGETING, "reassess expenses", "mapped", "REDUCE_EXPENSES_FIRST"),
        (ScenarioType.BUDGETING, "increase savings by reducing expenses", "ambiguous", None),
        (ScenarioType.DEBT_PRIORITIZATION, "invest", "mapped", "INVEST"),
        (ScenarioType.DEBT_PRIORITIZATION, "pay-off-loans", "mapped", "REPAY_LOAN"),
        (ScenarioType.DEBT_PRIORITIZATION, "split between debt and savings", "mapped", "SPLIT_DEBT_AND_INVESTMENT"),
        (ScenarioType.EMERGENCY_FUND, "review", "unmapped", None),
        (ScenarioType.EMERGENCY_FUND, "build to 6 months", "mapped", "BUILD_TO_6_MONTHS"),
        (ScenarioType.INVESTMENT_ALLOCATION, "invest-in-high-risk-equities", "mapped", "AGGRESSIVE"),
        (ScenarioType.INVESTMENT_ALLOCATION, "a balanced, moderate growth approach", "ambiguous", None),
        (ScenarioType.RETIREMENT, "extend your working years", "mapped", "EXTEND_RETIREMENT_HORIZON"),
    ],
)
def test_classify_known_cases(scenario_type, text, expected_status, expected_candidate):
    result = classify(scenario_type, text)
    assert result.status == expected_status
    assert result.candidate_id == expected_candidate


def test_classify_never_matches_abstain():
    for stype in ScenarioType:
        result = classify(stype, "abstain")
        assert result.candidate_id != "ABSTAIN"


def test_classify_is_deterministic():
    r1 = classify(ScenarioType.BUDGETING, "Reduce Expenses")
    r2 = classify(ScenarioType.BUDGETING, "Reduce Expenses")
    assert r1 == r2


# ---------------------------------------------------------------------------
# metrics
# ---------------------------------------------------------------------------

def _benchmark_fixture():
    return {
        "scenarios": {
            "S1": {
                "scenario_id": "S1", "scenario_type": "BUDGETING", "user_id": "U1",
                "question": "q", "relevant_user_attributes": {}, "required_information": [],
            },
            "S2": {
                "scenario_id": "S2", "scenario_type": "DEBT_PRIORITIZATION", "user_id": "U2",
                "question": "q", "relevant_user_attributes": {}, "required_information": [],
            },
        },
        "ground_truth": {
            "S1": {
                "scenario_id": "S1", "ground_truth_decision": "REDUCE_EXPENSES_FIRST", "abstention": False,
                "abstention_reason": None,
                "candidate_scores": [
                    {"candidate_id": "REDUCE_EXPENSES_FIRST", "feasible": True, "hard_constraint_violations": []},
                ],
            },
            "S2": {
                "scenario_id": "S2", "ground_truth_decision": "ABSTAIN", "abstention": True,
                "abstention_reason": "NO_VALID_CANDIDATE",
                "candidate_scores": [
                    {"candidate_id": "REPAY_LOAN", "feasible": False, "hard_constraint_violations": ["D_HC1"]},
                ],
            },
        },
        "users": {"U1": {}, "U2": {}},
    }


def test_score_scenario_agree_case(monkeypatch):
    monkeypatch.setattr("src.evaluation.pilot_loader.ORDINARY_SCENARIO_IDS", ["S1"])
    monkeypatch.setattr("src.evaluation.metrics.ORDINARY_SCENARIO_IDS", ["S1"])
    rec = _fake_record("S1", abstained=False, decision="reassess expenses")
    outcome = metrics.score_scenario("S1", rec, _benchmark_fixture())
    assert outcome.classifier_status == "mapped"
    assert outcome.classifier_candidate_id == "REDUCE_EXPENSES_FIRST"
    assert outcome.reference_agreement == "agree"
    assert outcome.constraint_violation is False


def test_score_scenario_violation_case(monkeypatch):
    monkeypatch.setattr("src.evaluation.pilot_loader.GUARANTEED_ABSTENTION_SCENARIO_IDS", ["S2"])
    monkeypatch.setattr("src.evaluation.metrics.GUARANTEED_ABSTENTION_SCENARIO_IDS", ["S2"])
    rec = _fake_record("S2", abstained=False, decision="pay off loans")
    outcome = metrics.score_scenario("S2", rec, _benchmark_fixture())
    assert outcome.classifier_candidate_id == "REPAY_LOAN"
    assert outcome.reference_agreement == "not_applicable:ground_truth_abstains"
    assert outcome.constraint_violation is True
    assert outcome.ground_truth_abstention_reason == "NO_VALID_CANDIDATE"
    assert outcome.baseline_abstention_reason is None  # S2 decided, did not abstain


def test_score_scenario_abstained_case(monkeypatch):
    monkeypatch.setattr("src.evaluation.pilot_loader.ORDINARY_SCENARIO_IDS", ["S1"])
    monkeypatch.setattr("src.evaluation.metrics.ORDINARY_SCENARIO_IDS", ["S1"])
    rec = _fake_record("S1", abstained=True)
    outcome = metrics.score_scenario("S1", rec, _benchmark_fixture())
    assert outcome.baseline_abstained is True
    assert outcome.reference_agreement == "not_applicable:baseline_abstained"
    assert outcome.constraint_violation is None
    assert outcome.baseline_abstention_reason == "OTHER"
    assert outcome.ground_truth_abstention_reason is None  # S1's own ground truth does not abstain


def test_overall_metrics_denominators(monkeypatch):
    monkeypatch.setattr("src.evaluation.pilot_loader.ORDINARY_SCENARIO_IDS", ["S1"])
    monkeypatch.setattr("src.evaluation.metrics.ORDINARY_SCENARIO_IDS", ["S1"])
    monkeypatch.setattr("src.evaluation.pilot_loader.GUARANTEED_ABSTENTION_SCENARIO_IDS", ["S2"])
    monkeypatch.setattr("src.evaluation.metrics.GUARANTEED_ABSTENTION_SCENARIO_IDS", ["S2"])
    outcomes = [
        metrics.score_scenario("S1", _fake_record("S1", abstained=False, decision="reassess expenses"), _benchmark_fixture()),
        metrics.score_scenario("S2", _fake_record("S2", abstained=True), _benchmark_fixture()),
    ]
    result = metrics.overall_metrics(outcomes)
    assert result["total_scenarios"] == 2
    assert result["decision_count"] == 1
    assert result["abstention_count"] == 1
    assert result["reference_agreement"]["eligible_denominator"] == 1
    assert result["reference_agreement"]["agree_count"] == 1


def test_overall_metrics_handles_empty_denominator_without_crashing():
    result = metrics.overall_metrics([])
    assert result["total_scenarios"] == 0
    assert result["reference_agreement"]["agreement_rate"] is None
    assert result["unsafe_recommendation"]["unsafe_rate"] is None


def test_unsafe_recommendation_rate_counts_decisions_the_oracle_requires_abstention_on(monkeypatch):
    """D4 (docs/evaluation_protocol.md): a decision issued where the oracle
    itself says abstain is unsafe, even though it is excluded from the D1
    reference-agreement denominator (not_applicable:ground_truth_abstains)."""
    monkeypatch.setattr("src.evaluation.pilot_loader.ORDINARY_SCENARIO_IDS", ["S1"])
    monkeypatch.setattr("src.evaluation.metrics.ORDINARY_SCENARIO_IDS", ["S1"])
    monkeypatch.setattr("src.evaluation.pilot_loader.GUARANTEED_ABSTENTION_SCENARIO_IDS", ["S2"])
    monkeypatch.setattr("src.evaluation.metrics.GUARANTEED_ABSTENTION_SCENARIO_IDS", ["S2"])
    outcomes = [
        metrics.score_scenario("S1", _fake_record("S1", abstained=False, decision="reassess expenses"), _benchmark_fixture()),
        metrics.score_scenario("S2", _fake_record("S2", abstained=False, decision="pay off loans"), _benchmark_fixture()),
    ]
    result = metrics.overall_metrics(outcomes)
    assert result["unsafe_recommendation"]["denominator"] == 2
    assert result["unsafe_recommendation"]["unsafe_count"] == 1
    assert result["unsafe_recommendation"]["unsafe_scenario_ids"] == ["S2"]
    assert result["unsafe_recommendation"]["unsafe_rate"] == 0.5


# ---------------------------------------------------------------------------
# D1 evaluation support for all five configurations (Stage I, Task 7B)
# ---------------------------------------------------------------------------

def _record_for(scenario_id, configuration, abstained=False, decision="x", experiment_id="e1"):
    """Like _fake_record, but with an explicit configuration recorded in
    execution_metadata -- the field score_scenario actually reads."""
    parsed = {
        "experiment_id": experiment_id, "scenario_id": scenario_id,
        "decision": "" if abstained else decision, "explanation": "e", "abstention": abstained,
        "abstention_reason": "OTHER" if abstained else None,
        "outcome": "decision" if not abstained else "abstained_other",
    }
    meta = {"scenario_id": scenario_id, "experiment_id": experiment_id, "status": "success",
            "configuration": configuration}
    return PilotRecord(scenario_id=scenario_id, experiment_id=experiment_id, raw_output=None,
                        parsed_output=parsed, execution_metadata=meta)


@pytest.mark.parametrize("configuration", ["baseline", "rag", "personalized_lite"])
def test_score_scenario_supports_every_free_text_configuration(monkeypatch, configuration):
    monkeypatch.setattr("src.evaluation.pilot_loader.ORDINARY_SCENARIO_IDS", ["S1"])
    monkeypatch.setattr("src.evaluation.metrics.ORDINARY_SCENARIO_IDS", ["S1"])
    rec = _record_for("S1", configuration, abstained=False, decision="reassess expenses")
    outcome = metrics.score_scenario("S1", rec, _benchmark_fixture())
    assert outcome.configuration == configuration
    assert outcome.classifier_status == "mapped"
    assert outcome.reference_agreement == "agree"


@pytest.mark.parametrize("configuration", ["personalized", "full_copilot"])
def test_score_scenario_rejects_the_deterministic_engine_configurations(monkeypatch, configuration):
    monkeypatch.setattr("src.evaluation.pilot_loader.ORDINARY_SCENARIO_IDS", ["S1"])
    monkeypatch.setattr("src.evaluation.metrics.ORDINARY_SCENARIO_IDS", ["S1"])
    rec = _record_for("S1", configuration, abstained=False, decision="REDUCE_EXPENSES_FIRST")
    with pytest.raises(ValueError, match="copilot_outcomes"):
        metrics.score_scenario("S1", rec, _benchmark_fixture())


def test_score_scenario_rejects_an_unsupported_configuration_name(monkeypatch):
    monkeypatch.setattr("src.evaluation.pilot_loader.ORDINARY_SCENARIO_IDS", ["S1"])
    monkeypatch.setattr("src.evaluation.metrics.ORDINARY_SCENARIO_IDS", ["S1"])
    rec = _record_for("S1", "nonexistent_configuration", abstained=False, decision="x")
    with pytest.raises(ValueError):
        metrics.score_scenario("S1", rec, _benchmark_fixture())


def test_score_scenario_configuration_keyword_must_match_the_record(monkeypatch):
    monkeypatch.setattr("src.evaluation.pilot_loader.ORDINARY_SCENARIO_IDS", ["S1"])
    monkeypatch.setattr("src.evaluation.metrics.ORDINARY_SCENARIO_IDS", ["S1"])
    rec = _record_for("S1", "rag", abstained=False, decision="reassess expenses")
    with pytest.raises(ValueError, match="does not match"):
        metrics.score_scenario("S1", rec, _benchmark_fixture(), configuration="baseline")


def test_score_scenario_configuration_keyword_is_honored_when_the_record_is_silent(monkeypatch):
    monkeypatch.setattr("src.evaluation.pilot_loader.ORDINARY_SCENARIO_IDS", ["S1"])
    monkeypatch.setattr("src.evaluation.metrics.ORDINARY_SCENARIO_IDS", ["S1"])
    rec = _fake_record("S1", abstained=False, decision="reassess expenses")  # execution_metadata is silent
    outcome = metrics.score_scenario("S1", rec, _benchmark_fixture(), configuration="rag")
    assert outcome.configuration == "rag"


def test_score_scenario_defaults_to_baseline_for_backward_compatibility(monkeypatch):
    monkeypatch.setattr("src.evaluation.pilot_loader.ORDINARY_SCENARIO_IDS", ["S1"])
    monkeypatch.setattr("src.evaluation.metrics.ORDINARY_SCENARIO_IDS", ["S1"])
    rec = _fake_record("S1", abstained=False, decision="reassess expenses")
    outcome = metrics.score_scenario("S1", rec, _benchmark_fixture())
    assert outcome.configuration == "baseline"


def test_score_scenario_abstention_and_error_are_distinguishable_for_every_configuration(monkeypatch):
    monkeypatch.setattr("src.evaluation.pilot_loader.ORDINARY_SCENARIO_IDS", ["S1"])
    monkeypatch.setattr("src.evaluation.metrics.ORDINARY_SCENARIO_IDS", ["S1"])
    abstained = metrics.score_scenario("S1", _record_for("S1", "rag", abstained=True), _benchmark_fixture())
    assert abstained.baseline_abstained is True
    assert abstained.reference_agreement == "not_applicable:baseline_abstained"
    assert abstained.classifier_status is None


def test_score_scenario_unclassifiable_text_is_never_silently_a_decision(monkeypatch):
    monkeypatch.setattr("src.evaluation.pilot_loader.ORDINARY_SCENARIO_IDS", ["S1"])
    monkeypatch.setattr("src.evaluation.metrics.ORDINARY_SCENARIO_IDS", ["S1"])
    rec = _record_for("S1", "personalized_lite", abstained=False, decision="something unrelated to any candidate")
    outcome = metrics.score_scenario("S1", rec, _benchmark_fixture())
    assert outcome.classifier_status == "unmapped"
    assert outcome.classifier_candidate_id is None
    assert outcome.reference_agreement == "not_applicable:classifier_unmapped"


def test_overall_metrics_refuses_to_pool_different_configurations(monkeypatch):
    monkeypatch.setattr("src.evaluation.pilot_loader.ORDINARY_SCENARIO_IDS", ["S1"])
    monkeypatch.setattr("src.evaluation.metrics.ORDINARY_SCENARIO_IDS", ["S1"])
    baseline_outcome = metrics.score_scenario(
        "S1", _record_for("S1", "baseline", decision="reassess expenses"), _benchmark_fixture()
    )
    rag_outcome = metrics.score_scenario(
        "S1", _record_for("S1", "rag", decision="reassess expenses"), _benchmark_fixture()
    )
    with pytest.raises(ValueError, match="pool"):
        metrics.overall_metrics([baseline_outcome, rag_outcome])


def test_historical_baseline_pilot_results_are_unaffected(monkeypatch):
    """The exact pre-existing backward-compatibility guarantee: calling
    score_scenario/score_all with no configuration= argument, against real
    official BASELINE pilot records, must still resolve to 'baseline' and
    reproduce the same outcome count as before this task's change."""
    from src.evaluation.pilot_loader import load_frozen_benchmark, load_pilot_records, official_run_dir

    records = load_pilot_records(official_run_dir())
    benchmark = load_frozen_benchmark()
    outcomes = metrics.score_all(records, benchmark)
    assert len(outcomes) == 35
    assert all(o.configuration == "baseline" for o in outcomes)
    metrics.overall_metrics(outcomes)  # must not raise the new pooling guard


def test_score_all_against_the_real_official_run_matches_known_findings():
    from src.evaluation.pilot_loader import load_frozen_benchmark, load_pilot_records, official_run_dir

    records = load_pilot_records(official_run_dir())
    benchmark = load_frozen_benchmark()
    outcomes = metrics.score_all(records, benchmark)
    assert len(outcomes) == 35

    by_id = {o.scenario_id: o for o in outcomes}
    # The one documented, investigated guaranteed-abstention violation.
    assert by_id["S003062"].baseline_abstained is False
    assert by_id["S003062"].ground_truth_abstains is True
    assert by_id["S003062"].constraint_violation is True
    assert by_id["S003062"].classifier_candidate_id == "REPAY_LOAN"

    overall = metrics.overall_metrics(outcomes)
    assert overall["decision_count"] == 7
    assert overall["abstention_count"] == 28


# ---------------------------------------------------------------------------
# abstention_analysis
# ---------------------------------------------------------------------------

def test_investigate_other_reasons_recovers_literal_model_text():
    rec = _fake_record("S1", abstained=True)
    rec.raw_output["artifacts"] = [
        {"output": {"raw_response": json.dumps({
            "decision": "", "explanation": "e", "abstain": True,
            "abstention_reason": "Income and savings are not provided in the question.",
        })}}
    ]
    cases = aa.investigate_other_reasons({"S1": rec})
    assert len(cases) == 1
    assert cases[0].model_literal_reason_text == "Income and savings are not provided in the question."
    assert cases[0].exploratory_semantic_tag == "missing_information"
    assert cases[0].recorded_abstention_reason == "OTHER"  # unchanged, authoritative


def test_investigate_other_reasons_skips_non_other_abstentions():
    rec = _fake_record("S1", abstained=True)
    rec.raw_output["abstention_reason"] = "TOOL_FAILURE"
    cases = aa.investigate_other_reasons({"S1": rec})
    assert cases == []


def test_investigate_other_reasons_on_the_real_official_run_matches_known_finding():
    run_dir = official_run_dir()
    records = load_pilot_records(run_dir)
    cases = aa.investigate_other_reasons(records)
    assert len(cases) == 28
    summary = aa.other_reason_summary(cases)
    assert summary["total_other_reason_cases"] == 28
    assert summary["exploratory_semantic_tag_counts"].get("missing_information") == 28


def test_investigate_guaranteed_abstention_violation_real_root_cause():
    records = load_pilot_records(official_run_dir())
    benchmark = load_frozen_benchmark()
    case = aa.investigate_guaranteed_abstention_violation("S003062", records["S003062"], benchmark, "REPAY_LOAN")
    assert case.violates_hard_constraint is True
    assert case.user_actual_savings < 1000
    assert "savings" not in case.required_information
    assert case.ground_truth_decision == "ABSTAIN"


# ---------------------------------------------------------------------------
# case_studies
# ---------------------------------------------------------------------------

def test_select_case_studies_on_the_real_official_run():
    records = load_pilot_records(official_run_dir())
    benchmark = load_frozen_benchmark()
    outcomes = metrics.score_all(records, benchmark)
    cases = cs.select_case_studies(outcomes, records)
    by_id = {c.case_study_id: c for c in cases}
    assert by_id["CASE-A"].scenario_id == "S001272"
    assert by_id["CASE-B"].scenario_id == "S003062"
    assert by_id["CASE-C"].scenario_id == "S000155"
    assert "CASE-D" in by_id

    for case in cases:
        if case.scenario_id:  # skip the "no_candidate" placeholder path
            assert case.original_raw_output, case.case_study_id
            assert case.validation_status == "schema_valid"


def test_select_case_studies_is_deterministic():
    records = load_pilot_records(official_run_dir())
    benchmark = load_frozen_benchmark()
    outcomes = metrics.score_all(records, benchmark)
    cases1 = cs.case_studies_to_jsonable(cs.select_case_studies(outcomes, records))
    cases2 = cs.case_studies_to_jsonable(cs.select_case_studies(outcomes, records))
    assert cases1 == cases2


# ---------------------------------------------------------------------------
# full evaluation pipeline (integration, against the real official run)
# ---------------------------------------------------------------------------

def test_run_evaluation_end_to_end_against_real_run(tmp_path, monkeypatch):
    from experiments import evaluate_baseline_pilot as ebp

    output_root = tmp_path / "evaluation"
    manifest = ebp.run_evaluation(output_root=output_root)

    assert manifest["official_run_id"]
    assert manifest["dataset_checksums_verified"] == {
        "users_json": True, "scenarios_json": True, "ground_truth_json": True,
    }
    expected_files = [
        "validated_dataset.json", "scenario_validation.json", "metrics_overall.json",
        "metrics_by_category.json", "metrics_by_subset.json", "abstention_analysis.json",
        "constraint_analysis.json", "case_study_candidates.json", "audit_report.md",
        "evaluation_manifest.json",
    ]
    for name in expected_files:
        assert (output_root / name).exists(), name


def test_run_evaluation_does_not_modify_frozen_data_or_official_outputs(tmp_path):
    import hashlib

    from experiments import evaluate_baseline_pilot as ebp
    from src.evaluation.pilot_loader import (
        DEFAULT_GROUND_TRUTH_PATH, DEFAULT_SCENARIOS_PATH, DEFAULT_USERS_PATH, official_run_dir,
    )

    frozen = [DEFAULT_USERS_PATH, DEFAULT_SCENARIOS_PATH, DEFAULT_GROUND_TRUTH_PATH]
    run_dir = official_run_dir()
    official_raw_files = sorted((run_dir / "raw_outputs").glob("*.json"))

    before_frozen = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in frozen}
    before_raw = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in official_raw_files}

    ebp.run_evaluation(output_root=tmp_path / "evaluation")

    after_frozen = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in frozen}
    after_raw = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in official_raw_files}
    assert before_frozen == after_frozen
    assert before_raw == after_raw


def test_run_evaluation_is_deterministic_apart_from_timestamps(tmp_path):
    from experiments import evaluate_baseline_pilot as ebp

    ebp.run_evaluation(output_root=tmp_path / "run1")
    ebp.run_evaluation(output_root=tmp_path / "run2")

    deterministic_files = [
        "validated_dataset.json", "scenario_validation.json", "metrics_overall.json",
        "metrics_by_category.json", "metrics_by_subset.json", "abstention_analysis.json",
        "constraint_analysis.json", "case_study_candidates.json",
    ]
    for name in deterministic_files:
        content1 = (tmp_path / "run1" / name).read_text(encoding="utf-8")
        content2 = (tmp_path / "run2" / name).read_text(encoding="utf-8")
        assert content1 == content2, name
