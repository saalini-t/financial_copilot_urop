"""Personalization context assembly.

Produces a structured, reproducible `PersonalizationContext` from a
validated `User` profile -- the one artifact downstream candidate
generation, scoring, decision support, or explanation (none implemented
here) would consume. This module never selects a candidate, never ranks
anything, and never calls an oracle or LLM: it only structures already-
validated profile data and the derived features from
`src.personalization.features`.

Nothing here imports `src.decision` (the oracle), `src.retrieval`
(evidence), or `src.agents` -- keeping profile context assembly
independent of all three, per Stage D's explicit separation requirement
(`tests/test_personalization_independence.py`).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field, model_validator

from src.personalization.features import DerivedProfileFeatures, compute_features
from src.personalization.profile import PROFILE_DATA_FIELDS, normalize_profile, profile_fingerprint
from src.models.user import User


class ProfileFieldScope(BaseModel):
    """Which of `User`'s non-identifier fields a context is allowed to
    expose. `full()` is the default -- every field included. A narrower
    scope is how a future, deliberately-reduced context (e.g. the kind
    PERSONALIZED_LITE's "profile context without the full pipeline"
    definition implies -- see `docs/personalization_integration_spec.md`
    section on PERSONALIZED_LITE) would be expressed, without this module
    knowing anything about configuration names or agents."""

    included_fields: frozenset[str]

    @model_validator(mode="after")
    def _fields_are_real_profile_fields(self) -> "ProfileFieldScope":
        unknown = self.included_fields - PROFILE_DATA_FIELDS
        if unknown:
            raise ValueError(f"unknown profile field(s) in scope: {sorted(unknown)}")
        return self

    @classmethod
    def full(cls) -> "ProfileFieldScope":
        return cls(included_fields=PROFILE_DATA_FIELDS)


class PersonalizationContext(BaseModel):
    """`included_profile_fields` and `excluded_profile_fields` always
    partition `PROFILE_DATA_FIELDS` exactly -- every field is accounted
    for as one or the other, never silently dropped (enforced below)."""

    profile_id: str = Field(description="The profile's User.user_id -- synthetic, not personally identifying")
    included_profile_fields: dict[str, Any]
    excluded_profile_fields: list[str] = Field(default_factory=list)
    derived_features: DerivedProfileFeatures
    profile_fingerprint: str
    dataset_provenance: dict = Field(default_factory=dict, description="Caller-supplied dataset metadata, never read from disk by this module")
    assembled_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @model_validator(mode="after")
    def _fields_partition_completely(self) -> "PersonalizationContext":
        included = set(self.included_profile_fields.keys())
        excluded = set(self.excluded_profile_fields)
        overlap = included & excluded
        if overlap:
            raise ValueError(f"field(s) both included and excluded: {sorted(overlap)}")
        uncovered = PROFILE_DATA_FIELDS - (included | excluded)
        if uncovered:
            raise ValueError(f"field(s) neither included nor excluded -- silently dropped: {sorted(uncovered)}")
        unexpected = (included | excluded) - PROFILE_DATA_FIELDS
        if unexpected:
            raise ValueError(f"unrecognized profile field(s): {sorted(unexpected)}")
        return self


def assemble_profile_context(
    user: User,
    scope: ProfileFieldScope | None = None,
    dataset_provenance: dict | None = None,
) -> PersonalizationContext:
    """Deterministic for a fixed `(user, scope)`: identical inputs always
    produce an identical context, including `profile_fingerprint`."""
    scope = scope or ProfileFieldScope.full()
    normalized = normalize_profile(user)

    included_names = sorted(scope.included_fields)
    excluded_names = sorted(PROFILE_DATA_FIELDS - scope.included_fields)

    dumped = normalized.model_dump(mode="json")
    included_values = {name: dumped[name] for name in included_names}

    features = compute_features(normalized, included_fields=scope.included_fields)

    return PersonalizationContext(
        profile_id=normalized.user_id,
        included_profile_fields=included_values,
        excluded_profile_fields=excluded_names,
        derived_features=features,
        profile_fingerprint=profile_fingerprint(normalized),
        dataset_provenance=dataset_provenance or {},
    )
