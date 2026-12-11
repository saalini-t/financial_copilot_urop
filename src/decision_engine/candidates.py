"""Candidate generation for the copilot's own, independent catalogue.

Thin wrapper over `src.models.candidate.get_candidates` -- exists so every
downstream decision_engine module imports from here, never reaching past it
into `src.models.candidate` directly (per
`docs/full_copilot_implementation_spec.md` section 4.1). No LLM call.
"""

from src.models.candidate import Candidate, get_candidates
from src.models.scenario import ScenarioType


def generate_candidates(scenario_type: ScenarioType) -> list[Candidate]:
    return get_candidates(scenario_type)
