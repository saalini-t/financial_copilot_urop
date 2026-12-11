"""Profile validation and normalization.

Reuses `src.models.user.User` directly as the canonical, validated profile
representation -- every field `User` declares is already required and
range-checked (see `docs/data_dictionary.md`), so this module does not
duplicate that schema. It adds two things `User` alone cannot give a
caller: (1) structured, field-level reporting of *why* a raw profile
dict failed validation (missing vs. invalid vs. unrecognized fields),
instead of a raw `pydantic.ValidationError` or a silent default, and (2)
deterministic normalization for stable serialization/hashing.

`User` has no optional scalar fields and no missing-value sentinel --
every generated record satisfies every constraint (`docs/data_dictionary.md`,
`simulations/generate_users.py`). "Missing field" below therefore refers to
a raw, less-trusted input (e.g. a dict from an external source) that omits
a required key -- not to anything that occurs in the frozen synthetic
dataset itself. `loans`/`financial_goals` default to `[]`, which is a
meaningful "none", not a missing value.
"""

from __future__ import annotations

import hashlib

from pydantic import BaseModel, Field, ValidationError

from src.models.user import User

#: The profile's own identifier field, reported separately from the
#: include/exclude scope in `src.personalization.context` -- it identifies
#: *which* profile a context describes, it is not itself a financial
#: attribute to include or ablate.
PROFILE_ID_FIELD = "user_id"

#: Every other field `User` declares -- read from the live schema, not
#: hardcoded, so this never drifts if `User` gains or loses a field.
PROFILE_DATA_FIELDS: frozenset[str] = frozenset(User.model_fields.keys()) - {PROFILE_ID_FIELD}


class ProfileValidationResult(BaseModel):
    """Never raises -- a validation failure is reported data, not an
    uncaught exception. `profile` is set iff `valid` is `True`."""

    valid: bool
    profile: User | None = None
    missing_fields: list[str] = Field(default_factory=list, description="Required fields absent from the input")
    invalid_fields: list[str] = Field(default_factory=list, description="Fields present but failing a type/range check")
    unknown_fields: list[str] = Field(
        default_factory=list,
        description="Keys in the input that are not a User field -- User itself silently ignores these "
        "(Pydantic's default extra='ignore'); reported here for transparency, not treated as an error",
    )
    error_detail: str | None = Field(default=None, description="The underlying ValidationError text, if invalid")


def validate_profile(data: dict) -> ProfileValidationResult:
    """Validates a raw profile dict against the frozen `User` schema.
    Never imputes a missing value, never coerces a value in a way that
    would change its financial meaning -- it only reports what Pydantic's
    own validation already decided, in a structured, inspectable form."""
    if not isinstance(data, dict):
        return ProfileValidationResult(
            valid=False, error_detail=f"expected a dict, got {type(data).__name__}"
        )

    # Recognized keys are every constructor field plus every computed
    # field (e.g. `loan_interest_rates`, derived from `loans`) -- a
    # serialized User (model_dump(mode="json")) includes both, and neither
    # is "unknown".
    recognized = set(User.model_fields.keys()) | set(User.model_computed_fields.keys())
    unknown_fields = sorted(set(data.keys()) - recognized)

    try:
        user = User(**data)
    except ValidationError as exc:
        missing = sorted({".".join(str(p) for p in e["loc"]) for e in exc.errors() if e["type"] == "missing"})
        invalid = sorted({".".join(str(p) for p in e["loc"]) for e in exc.errors() if e["type"] != "missing"})
        return ProfileValidationResult(
            valid=False,
            missing_fields=missing,
            invalid_fields=invalid,
            unknown_fields=unknown_fields,
            error_detail=str(exc),
        )

    return ProfileValidationResult(valid=True, profile=user, unknown_fields=unknown_fields)


def normalize_profile(user: User) -> User:
    """The only normalization this module performs: deterministically
    reorders `loans` and `financial_goals` -- lists whose *order* carries
    no financial meaning (two profiles with the same loans listed in a
    different order are the same financial position), but which would
    otherwise serialize/hash differently depending on generation or
    transmission order. No value is changed, rounded, or dropped."""
    sorted_loans = sorted(user.loans, key=lambda loan: (loan.loan_type.value, loan.balance, loan.interest_rate))
    sorted_goals = sorted(user.financial_goals, key=lambda goal: (goal.goal_type.value, goal.target_amount))
    return user.model_copy(update={"loans": sorted_loans, "financial_goals": sorted_goals})


def profile_fingerprint(user: User) -> str:
    """Deterministic SHA-256 over the normalized profile's canonical JSON.
    Two profiles with identical field values but differently-ordered
    loans/goals produce the same fingerprint; any actual value difference
    produces a different one."""
    normalized = normalize_profile(user)
    return hashlib.sha256(normalized.model_dump_json().encode("utf-8")).hexdigest()
