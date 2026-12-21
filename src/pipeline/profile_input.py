"""Turns a raw profile into a `User`, keeping "not established" distinct from
"none" and from "invalid" (docs/end_to_end_integration_spec.md section 5).

The `User` schema defaults `loans` and `financial_goals` to `[]`, so an omitted
loan list would look like a debt-free person. Here an omitted or null
collection is *unestablished*: the pipeline abstains if the scenario type needs
it, and otherwise proceeds with it excluded from the recorded profile.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from src.models.scenario import ScenarioType
from src.models.user import User
from src.personalization.profile import validate_profile

#: Fields the schema would silently default to "none".
COLLECTIONS = ("loans", "financial_goals")

#: Which of them each scenario type's scoring or constraints actually read.
#: tests/test_profile_input.py fails if an unlisted one starts to matter.
REQUIRED_COLLECTIONS: dict[ScenarioType, frozenset[str]] = {
    ScenarioType.BUDGETING: frozenset(),
    ScenarioType.DEBT_PRIORITIZATION: frozenset({"loans"}),
    ScenarioType.EMERGENCY_FUND: frozenset(),
    ScenarioType.INVESTMENT_ALLOCATION: frozenset({"loans"}),  # debt_first
    ScenarioType.RETIREMENT: frozenset({"financial_goals"}),  # retirement target
}


@dataclass
class ProfileInput:
    """Exactly one of `user`, `missing_fields` or `error` is set."""

    user: User | None = None
    missing_fields: list[str] = field(default_factory=list)
    invalid_fields: list[str] = field(default_factory=list)
    unestablished_fields: list[str] = field(default_factory=list)
    unknown_fields: list[str] = field(default_factory=list)
    error: str | None = None


def _bad_values(value, path: str = "") -> list[str]:
    """Paths holding NaN, infinity or a boolean. The schema accepts infinity
    (it satisfies `ge=0`) and coerces True to 1; no `User` field is boolean."""
    if isinstance(value, bool):
        return [path]
    if isinstance(value, float):
        return [] if math.isfinite(value) else [path]
    if isinstance(value, dict):
        items = value.items()
    elif isinstance(value, list):
        items = enumerate(value)
    else:
        return []
    return [p for key, item in items for p in _bad_values(item, f"{path}.{key}" if path else str(key))]


def _drop_nulls(data: dict) -> dict:
    """An explicit null means the same as an absent key: not established.
    A null *list element* is left in place -- that is malformed, not missing."""
    cleaned = {k: v for k, v in data.items() if v is not None}
    for name in COLLECTIONS:
        if isinstance(cleaned.get(name), list):
            cleaned[name] = [
                {k: v for k, v in item.items() if v is not None} if isinstance(item, dict) else item
                for item in cleaned[name]
            ]
    return cleaned


def read_profile(profile: dict | User, scenario_type: ScenarioType) -> ProfileInput:
    if isinstance(profile, User):
        data = profile.model_dump(mode="python")  # re-validated: model_copy skips validation
        for name in COLLECTIONS:
            if name not in profile.model_fields_set:  # defaulted, never supplied
                del data[name]
    elif isinstance(profile, dict):
        data = profile
    else:
        return ProfileInput(error=f"invalid profile: expected a dict, got {type(profile).__name__}")

    # Identity is not financial information that could be asked for.
    if data.get("user_id") is None:
        return ProfileInput(invalid_fields=["user_id"], error="invalid profile: user_id is required")

    data = _drop_nulls(data)
    bad = _bad_values({k: v for k, v in data.items() if k in User.model_fields})
    checked = validate_profile(data)
    unknown = checked.unknown_fields

    # Invalid beats missing. A cross-field failure has an empty location.
    invalid = sorted({name or "profile" for name in checked.invalid_fields} | set(bad))
    if invalid or (not checked.valid and not checked.missing_fields):
        detail = checked.error_detail or f"non-finite or boolean value in: {', '.join(bad)}"
        return ProfileInput(
            invalid_fields=invalid, missing_fields=checked.missing_fields, unknown_fields=unknown,
            error=f"invalid profile: {detail}",
        )

    missing = checked.missing_fields
    unestablished = [c for c in COLLECTIONS if c not in data or any(m.startswith(f"{c}.") for m in missing)]
    required = REQUIRED_COLLECTIONS[scenario_type]
    blocking = [m for m in missing if m.split(".")[0] not in COLLECTIONS or m.split(".")[0] in required]
    blocking += [c for c in unestablished if c in required and c not in data]
    if blocking:
        return ProfileInput(missing_fields=sorted(blocking), unestablished_fields=unestablished, unknown_fields=unknown)

    # The [] placeholder is never read by this scenario type, and is excluded
    # from the recorded profile and derived features.
    checked = validate_profile({**data, **{c: [] for c in unestablished}})
    if not checked.valid:
        return ProfileInput(
            invalid_fields=["profile"], unknown_fields=unknown, error=f"invalid profile: {checked.error_detail}"
        )
    bad = _bad_values(checked.profile.model_dump(mode="python"))  # e.g. the string "inf"
    if bad:
        return ProfileInput(invalid_fields=bad, unknown_fields=unknown, error=f"invalid profile: non-finite value in: {', '.join(bad)}")
    return ProfileInput(user=checked.profile, unestablished_fields=unestablished, unknown_fields=unknown)
