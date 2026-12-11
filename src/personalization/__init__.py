"""Structured personalization and profile-context subsystem (Stage D).

Validates a raw profile against `src.models.user.User` (`profile.py`),
derives descriptive features by reusing `src.decision_engine.tools`
(`features.py`), and assembles a reproducible `PersonalizationContext`
(`context.py`) -- independent of the oracle, retrieval, and every agent.
No candidate generation, hard-constraint logic, ranking, recommendation
selection, LLM call, or agent wiring exists here or anywhere in this
package; see `docs/personalization_integration_spec.md` for the full
specification and `docs/implementation_completion_gap_analysis.md` for
this stage's place in the overall roadmap.
"""
