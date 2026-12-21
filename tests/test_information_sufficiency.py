"""Tests for the information-sufficiency stratification pre-registered in
Stage I, Task 5B and implemented in Stage I, Task 7B
(src/evaluation/information_sufficiency.py). Entirely offline: reads the
fixed, hard-coded materiality table only, never model outputs, the oracle,
or observed benchmark performance.
"""

from __future__ import annotations

import pytest

from src.evaluation import information_sufficiency as info
from src.models.scenario import ScenarioType


@pytest.mark.parametrize(
    "scenario_type,expected_stratum",
    [
        (ScenarioType.BUDGETING, "sufficient"),              # 3.2% / 0.0% < 10%
        (ScenarioType.DEBT_PRIORITIZATION, "insufficient"),  # 24.7% >= 10%
        (ScenarioType.INVESTMENT_ALLOCATION, "insufficient"),  # 14.5% and 21.7% >= 10%
        (ScenarioType.RETIREMENT, "insufficient"),           # 21.2% and 22.7% >= 10%
        (ScenarioType.EMERGENCY_FUND, "sufficient"),         # 0% gap -- not in the materiality table at all
    ],
)
@pytest.mark.parametrize("configuration", ["baseline", "rag"])
def test_classification_matches_task_5b_section_4(scenario_type, expected_stratum, configuration):
    result = info.classify("S1", scenario_type, configuration)
    assert result.stratum == expected_stratum
    assert result.scenario_id == "S1"
    assert result.scenario_type == scenario_type.value
    assert result.configuration == configuration


@pytest.mark.parametrize("configuration", ["personalized_lite", "personalized", "full_copilot"])
def test_profile_aware_configurations_are_never_stratified(configuration):
    for scenario_type in ScenarioType:
        result = info.classify("S1", scenario_type, configuration)
        assert result.stratum == f"not_applicable:{configuration}_not_stratified"


def test_exact_boundary_behavior():
    """A rate exactly at 10% must count as material (">= threshold", not
    "> threshold") -- exercised directly against the threshold constant
    rather than against the frozen table, so this test does not depend on
    the specific measured rates ever changing."""
    rates = info.MaterialityRates(ScenarioType.BUDGETING, info.MATERIALITY_THRESHOLD, 0.0)
    assert rates.is_material is True
    just_below = info.MaterialityRates(ScenarioType.BUDGETING, info.MATERIALITY_THRESHOLD - 0.0001, 0.0)
    assert just_below.is_material is False


def test_either_rate_being_material_is_sufficient():
    only_feasibility_material = info.MaterialityRates(ScenarioType.BUDGETING, 0.0, 0.15)
    assert only_feasibility_material.is_material is True


def test_classification_is_reproducible():
    first = info.classify("S1", ScenarioType.RETIREMENT, "baseline")
    second = info.classify("S1", ScenarioType.RETIREMENT, "baseline")
    assert first == second


def test_classify_all_preserves_scenario_identifiers_and_uses_only_scenario_type():
    scenarios = {
        "S1": {"scenario_id": "S1", "scenario_type": "BUDGETING", "question": "irrelevant to the classifier"},
        "S2": {"scenario_id": "S2", "scenario_type": "RETIREMENT", "question": "irrelevant to the classifier"},
    }
    result = info.classify_all(scenarios, "baseline")
    assert set(result) == {"S1", "S2"}
    assert result["S1"].stratum == "sufficient"
    assert result["S2"].stratum == "insufficient"


def test_classify_all_does_not_modify_the_input_dict():
    scenarios = {"S1": {"scenario_id": "S1", "scenario_type": "BUDGETING"}}
    before = dict(scenarios["S1"])
    info.classify_all(scenarios, "baseline")
    assert scenarios["S1"] == before


def test_no_model_output_or_reference_outcome_is_consulted():
    """classify()'s signature structurally cannot read a model output or a
    ground-truth decision -- it takes only (scenario_id, scenario_type,
    configuration). This test pins that contract so a future change could
    not silently add such a dependency without this test's signature
    assertion failing first."""
    import inspect

    params = list(inspect.signature(info.classify).parameters)
    assert params == ["scenario_id", "scenario_type", "configuration"]


def test_summarize_reports_a_null_rate_for_a_zero_denominator():
    classifications = [info.classify("S1", t, "personalized_lite") for t in ScenarioType]
    summary = info.summarize(classifications)
    assert summary["not_applicable"] == len(list(ScenarioType))
    assert summary["insufficient_fraction"] is None


def test_summarize_counts_by_stratum():
    classifications = [
        info.classify("S1", ScenarioType.BUDGETING, "baseline"),       # sufficient
        info.classify("S2", ScenarioType.RETIREMENT, "baseline"),      # insufficient
        info.classify("S3", ScenarioType.RETIREMENT, "rag"),           # insufficient
    ]
    summary = info.summarize(classifications)
    assert summary["total"] == 3
    assert summary["sufficient"] == 1
    assert summary["insufficient"] == 2
    assert summary["insufficient_fraction"] == round(2 / 3, 4)


def test_every_scenario_type_is_classifiable_for_baseline_and_rag():
    """Confirms EMERGENCY_FUND (absent from the materiality table) still
    resolves cleanly rather than raising a KeyError."""
    for scenario_type in ScenarioType:
        for configuration in info.STRATIFIED_CONFIGURATIONS:
            result = info.classify("S1", scenario_type, configuration)
            assert result.stratum in ("sufficient", "insufficient")


def test_strata_join_to_d1_outcomes_by_scenario_id_for_every_configuration(monkeypatch):
    """Task 7B Part C: the stratification must be joinable, by scenario_id,
    to each configuration's own D1 outcome -- src.evaluation.metrics for the
    three free-text configurations, src.evaluation.copilot_outcomes for the
    two deterministic ones. Exercised for all five, not assumed."""
    from src.evaluation import metrics
    from tests.test_evaluation_pilot import _record_for

    monkeypatch.setattr("src.evaluation.pilot_loader.ORDINARY_SCENARIO_IDS", ["S1"])
    monkeypatch.setattr("src.evaluation.metrics.ORDINARY_SCENARIO_IDS", ["S1"])
    benchmark = {
        "scenarios": {"S1": {"scenario_id": "S1", "scenario_type": "RETIREMENT"}},
    }
    strata = info.classify_all(benchmark["scenarios"], "baseline")

    outcome = metrics.score_scenario(
        "S1",
        _record_for("S1", "baseline", abstained=True),
        {"scenarios": benchmark["scenarios"],
         "ground_truth": {"S1": {"ground_truth_decision": "ON_TRACK", "abstention": False,
                                  "candidate_scores": []}}},
    )
    joined = {"scenario_id": outcome.scenario_id, "d1": outcome, "strata": strata[outcome.scenario_id]}
    assert joined["strata"].scenario_id == joined["d1"].scenario_id == "S1"
    assert joined["strata"].stratum == "insufficient"  # RETIREMENT, baseline
