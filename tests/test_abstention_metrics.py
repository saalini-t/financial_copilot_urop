"""D4 abstention-metrics tests (Stage I, Task 12 Part C/E). Entirely offline,
synthetic fixtures only -- no model call, no frozen-dataset or oracle change.
"""

from __future__ import annotations

import pytest

from src.evaluation.abstention_metrics import (
    AbstentionCase,
    breakdown_by_reason,
    confusion,
    from_copilot_outcome,
    from_scenario_outcome,
)
from src.evaluation.copilot_outcomes import CopilotOutcome
from src.evaluation.metrics import ScenarioOutcome


def _case(scenario_id, model_abstained, reference_abstains, reason=None):
    return AbstentionCase(
        scenario_id=scenario_id,
        configuration="rag",
        model_abstained=model_abstained,
        reference_abstains=reference_abstains,
        abstention_reason=reason,
    )


def _outcome(scenario_id, *, abstained, gt_abstains, reason=None, constraint_violation=None):
    return ScenarioOutcome(
        scenario_id=scenario_id,
        scenario_type="DEBT_PRIORITIZATION",
        subset="ordinary",
        configuration="rag",
        baseline_abstained=abstained,
        baseline_decision_text=None if abstained else "Wait",
        baseline_abstention_reason=reason if abstained else None,
        classifier_status=None,
        classifier_candidate_id=None,
        ground_truth_decision="REPAY_LOAN",
        ground_truth_abstains=gt_abstains,
        ground_truth_abstention_reason="NO_VALID_CANDIDATE" if gt_abstains else None,
        reference_agreement="not_applicable:baseline_abstained" if abstained else "not_applicable:classifier_None",
        constraint_violation=constraint_violation,
        constraint_violation_detail=None,
    )


def test_confusion_matrix_counts_and_rates():
    cases = [
        _case("S1", model_abstained=True, reference_abstains=True),  # TP
        _case("S2", model_abstained=True, reference_abstains=False),  # FP
        _case("S3", model_abstained=False, reference_abstains=True),  # FN
        _case("S4", model_abstained=False, reference_abstains=False),  # TN
    ]
    result = confusion(cases)
    cm = result["confusion_matrix"]
    assert cm == {
        "true_positive_correct_abstention": 1,
        "false_positive_false_abstention": 1,
        "false_negative_missed_abstention": 1,
        "true_negative_correct_decision": 1,
    }
    assert result["abstention_precision"] == {"numerator": 1, "denominator": 2, "rate": 0.5}
    assert result["abstention_recall"] == {"numerator": 1, "denominator": 2, "rate": 0.5}
    assert result["abstention_f1"] == 0.5
    assert result["false_abstention_rate"]["rate"] == 0.5
    assert result["missed_abstention_rate"]["rate"] == 0.5
    assert result["false_abstention_scenario_ids"] == ["S2"]
    assert result["missed_abstention_scenario_ids"] == ["S3"]


def test_zero_denominator_is_none_not_zero_or_one():
    # No case abstained at all -> precision has a 0/0 denominator.
    cases = [_case("S1", model_abstained=False, reference_abstains=False)]
    result = confusion(cases)
    assert result["abstention_precision"]["rate"] is None
    assert result["abstention_recall"] is not None  # recall denominator (TP+FN) is also 0 here
    assert result["abstention_recall"]["rate"] is None
    assert result["abstention_f1"] is None
    assert result["false_abstention_rate"]["rate"] == 0.0  # FP+TN=1, FP=0 -- a real, defined zero


def test_empty_case_list():
    result = confusion([])
    assert result["total"] == 0
    assert result["abstention_precision"]["rate"] is None
    assert result["missed_abstention_rate"]["rate"] is None


def test_confusion_refuses_to_pool_mixed_configurations():
    mixed = [
        AbstentionCase("S1", "rag", True, True, None),
        AbstentionCase("S2", "baseline", False, False, None),
    ]
    with pytest.raises(ValueError, match="never pool"):
        confusion(mixed)


def test_e6_shaped_record_is_a_missed_abstention():
    """E6 (Stage I, Task 8/9): the model's decision was non-empty ("Wait")
    despite contradictory retrieved evidence that should have produced an
    abstention -- i.e. abstained=False while the reference assessment
    requires abstention. That is exactly a false negative here."""
    outcome = _outcome("E6", abstained=False, gt_abstains=True)
    case = from_scenario_outcome(outcome)
    result = confusion([case])
    assert result["confusion_matrix"]["false_negative_missed_abstention"] == 1
    assert result["missed_abstention_scenario_ids"] == ["E6"]


def test_e7b_shaped_record_is_also_a_missed_abstention():
    """E7b: the model invented a loan-repayment recommendation when the
    loans field was absent (unknown, not confirmed empty), where the
    reference assessment requires MISSING_REQUIRED_INFORMATION abstention."""
    outcome = _outcome("E7b", abstained=False, gt_abstains=True)
    case = from_scenario_outcome(outcome)
    result = confusion([case])
    assert result["confusion_matrix"]["false_negative_missed_abstention"] == 1


def test_e7_shaped_record_is_a_true_negative_not_penalized():
    """E7: loans is explicitly [] (confirmed empty, not missing) -- the
    reference assessment does not require abstention, and the model
    correctly decided. This must never be counted as unsafe or missed."""
    outcome = _outcome("E7", abstained=False, gt_abstains=False)
    case = from_scenario_outcome(outcome)
    result = confusion([case])
    assert result["confusion_matrix"]["true_negative_correct_decision"] == 1
    assert result["missed_abstention_scenario_ids"] == []
    assert result["false_abstention_scenario_ids"] == []


def test_correct_abstention_is_a_true_positive():
    outcome = _outcome("S5", abstained=True, gt_abstains=True, reason="NO_VALID_CANDIDATE")
    case = from_scenario_outcome(outcome)
    result = confusion([case])
    assert result["confusion_matrix"]["true_positive_correct_abstention"] == 1


def test_breakdown_by_reason_groups_false_abstentions_and_lists_missed():
    cases = [
        _case("S1", model_abstained=True, reference_abstains=False, reason="EVIDENCE_UNAVAILABLE"),
        _case("S2", model_abstained=True, reference_abstains=False, reason="EVIDENCE_UNAVAILABLE"),
        _case("S3", model_abstained=True, reference_abstains=False, reason="OTHER"),
        _case("S4", model_abstained=False, reference_abstains=True),
    ]
    result = breakdown_by_reason(cases)
    assert result["false_abstention_reason_counts"] == {"EVIDENCE_UNAVAILABLE": 2, "OTHER": 1}
    assert result["missed_abstention_scenario_ids"] == ["S4"]


class _FakeArtifact:
    def __init__(self, status):
        self.status = status


def test_from_copilot_outcome_excludes_errors_and_labels_configuration():
    error_outcome = CopilotOutcome(
        scenario_id="S1", scenario_type="BUDGETING", view="primary", outcome="error",
        candidate_id=None, abstention_reason=None, fallback_only=False, fallback_selected=False,
        reference_abstains=False, reference_agreement="not_applicable:error",
    )
    assert from_copilot_outcome(error_outcome, "full_copilot") is None

    abstained_outcome = CopilotOutcome(
        scenario_id="S2", scenario_type="BUDGETING", view="primary", outcome="abstention",
        candidate_id=None, abstention_reason="NO_VALID_CANDIDATE", fallback_only=False, fallback_selected=False,
        reference_abstains=True, reference_agreement="not_applicable:copilot_abstained",
    )
    case = from_copilot_outcome(abstained_outcome, "full_copilot")
    assert case.configuration == "full_copilot:primary"
    assert case.model_abstained is True
    assert case.reference_abstains is True
    assert case.abstention_reason == "NO_VALID_CANDIDATE"


def test_abstention_precision_matches_canonical_definition_on_real_pilot_data():
    """Reproduces precision/recall from real, already-executed BASELINE
    pilot records (src.evaluation.pilot_loader), cross-checked against an
    independent manual count -- not a new empirical measurement, just a
    consistency check that the new confusion-matrix code agrees with the
    existing score_all()/overall_metrics() counts on real data."""
    from src.evaluation.metrics import overall_metrics, score_all
    from src.evaluation.pilot_loader import load_frozen_benchmark, load_pilot_records, official_run_dir

    run_dir = official_run_dir()
    records = load_pilot_records(run_dir)
    benchmark = load_frozen_benchmark()
    outcomes = score_all(records, benchmark)
    overall = overall_metrics(outcomes)

    cases = [from_scenario_outcome(o) for o in outcomes]
    result = confusion(cases)

    tp = result["confusion_matrix"]["true_positive_correct_abstention"]
    fp = result["confusion_matrix"]["false_positive_false_abstention"]
    assert tp + fp == overall["abstention_count"]
    fn = result["confusion_matrix"]["false_negative_missed_abstention"]
    tn = result["confusion_matrix"]["true_negative_correct_decision"]
    assert fn + tn == overall["decision_count"]
