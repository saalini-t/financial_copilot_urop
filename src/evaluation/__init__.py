"""Evaluation engine (D1-D5 metrics).

As of the baseline-pilot evaluation stage (docs/baseline_pilot_evaluation_report.md),
this package implements D1 (reference agreement) and supporting infrastructure
for the BASELINE configuration only: pilot_loader.py (read-only loaders),
validation.py (schema/coverage integrity), decision_classifier.py (the
measurement-only free-text-to-catalogue mapper required by
docs/experiment_design.md before D1 can be scored at all), metrics.py
(reference agreement, actionability, constraint-violation checks),
abstention_analysis.py, and case_studies.py. D2 (faithfulness), D3
(personalization), and D5 (governance beyond the constraint checks here)
are not implemented -- they require an audit artifact no current agent
configuration produces (see docs/architecture.md, Layer 5).
"""
