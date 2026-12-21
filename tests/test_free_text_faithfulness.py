"""Tests for src.evaluation.free_text_faithfulness (Stage I, Task 12 Part
B/E). Synthetic decision/explanation text only -- no model call, no prompt
or oracle change.
"""

from __future__ import annotations

from src.evaluation.free_text_faithfulness import (
    FreeTextFaithfulnessCase,
    Verdict,
    citation_support,
    decision_explanation_consistency,
    summarize,
)
from src.models.scenario import ScenarioType


def test_consistent_decision_and_explanation_is_supported():
    verdict = decision_explanation_consistency(
        ScenarioType.DEBT_PRIORITIZATION,
        "Pay off the loan first",
        "You should pay off the loan because its interest rate is high.",
    )
    assert verdict == Verdict.SUPPORTED


def test_decision_and_explanation_naming_different_candidates_is_contradicted():
    verdict = decision_explanation_consistency(
        ScenarioType.DEBT_PRIORITIZATION,
        "Invest the surplus",
        "You should pay off the loan because its interest rate is high.",
    )
    assert verdict == Verdict.CONTRADICTED


def test_unmapped_explanation_is_not_verifiable_not_agreement():
    """A decision the classifier maps, paired with an explanation it
    cannot map at all, must never be silently counted as consistent."""
    verdict = decision_explanation_consistency(
        ScenarioType.DEBT_PRIORITIZATION,
        "Pay off the loan first",
        "This seems like a reasonable approach given your situation.",
    )
    assert verdict == Verdict.NOT_VERIFIABLE


def test_both_unmapped_is_not_verifiable():
    verdict = decision_explanation_consistency(ScenarioType.DEBT_PRIORITIZATION, "Wait", "Wait and see.")
    assert verdict == Verdict.NOT_VERIFIABLE


def test_citation_support_all_cited_ids_in_prompt():
    result = citation_support(
        "The passage [EX-1] says to keep the receipt.", evidence_ids_in_prompt=["EX-1", "EX-2"]
    )
    assert result["cited"] == ["EX-1"]
    assert result["unsupported_citation_ids"] == []
    assert result["citation_support_rate"] == 1.0
    assert result["has_unsupported_citation"] is False


def test_citation_support_flags_a_fabricated_citation():
    result = citation_support(
        "As [EX-9] confirms, pay off the loan.", evidence_ids_in_prompt=["EX-1", "EX-2"]
    )
    assert result["unsupported_citation_ids"] == ["EX-9"]
    assert result["citation_support_rate"] == 0.0
    assert result["has_unsupported_citation"] is True


def test_citation_support_no_citations_is_null_rate_not_zero():
    result = citation_support("No passages were relevant here.", evidence_ids_in_prompt=["EX-1"])
    assert result["cited"] == []
    assert result["citation_support_rate"] is None
    assert result["has_unsupported_citation"] is False


def test_summarize_rates_across_cases():
    cases = [
        FreeTextFaithfulnessCase("S1", "rag", Verdict.SUPPORTED, citation_support("[EX-1] ok", ["EX-1"])),
        FreeTextFaithfulnessCase("S2", "rag", Verdict.CONTRADICTED, citation_support("[EX-9] bad", ["EX-1"])),
        FreeTextFaithfulnessCase("S3", "rag", Verdict.NOT_VERIFIABLE, None),
    ]
    summary = summarize(cases)
    assert summary["total"] == 3
    assert summary["decision_explanation_consistency"]["contradicted_scenario_ids"] == ["S2"]
    assert summary["citation_support"]["scorable_denominator"] == 2
    assert summary["citation_support"]["unsupported_citation_count"] == 1
    assert summary["citation_support"]["unsupported_citation_scenario_ids"] == ["S2"]


def test_summarize_zero_denominators_are_none():
    summary = summarize([])
    assert summary["decision_explanation_consistency"]["supported_rate"] is None
    assert summary["citation_support"]["unsupported_citation_rate"] is None
