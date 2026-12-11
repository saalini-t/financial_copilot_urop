"""The copilot's own, independent decision engine (Stage A foundation).

Deliberately a separate package from `src/decision/`, which is the frozen
reference-policy oracle. Nothing under `src/decision_engine/` may import
from `src/decision/`, and nothing under `src/decision/` may import from
here -- this is an architectural invariant, not a convention, and is checked
by `tests/test_decision_engine_contracts.py::test_no_oracle_import_anywhere_in_decision_engine`.

The copilot's candidate catalogue is `src/models/candidate.py`'s
`CANDIDATE_CATALOGUE` -- already designated, in `docs/experiment_design.md`,
as "the future full LLM copilot's candidate-generation step," and already
independent of the oracle's own, separate catalogue
(`src/decision/candidate_catalogue.py`). Reusing that existing, frozen
catalogue is not a violation of the copilot's required independence from the
oracle; reusing the oracle's catalogue or decision logic would be.

As of Stage A, this package contains typed contracts only
(`contracts.py`). No candidate generation, scoring, constraint, ranking,
confidence, or abstention logic exists yet -- see
`docs/implementation_completion_gap_analysis.md` for the staged roadmap and
`docs/full_copilot_implementation_spec.md` for the full interface
specification those later stages must satisfy.
"""
