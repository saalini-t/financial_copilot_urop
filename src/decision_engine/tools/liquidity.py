"""Emergency-fund coverage and liquidity-headroom metrics."""

from src.models.user import User


def emergency_fund_months(user: User) -> float:
    """How many months of expenses `user.savings` currently covers.
    `monthly_expenses` is schema-guaranteed `>= 0`; a user with zero expenses
    has infinite coverage by definition -- guarded explicitly rather than
    raising ZeroDivisionError."""
    if user.monthly_expenses <= 0:
        return float("inf")
    return user.savings / user.monthly_expenses


def emergency_fund_target_months(user: User) -> float:
    """The user's own stated target, expressed in months of expenses."""
    if user.monthly_expenses <= 0:
        return 3.0  # documented fallback: a 3-month target when expenses are zero
    return user.emergency_fund_target / user.monthly_expenses


def liquidity_headroom(user: User) -> float:
    """Fraction of savings still free above the user's stated minimum liquid
    reserve. 1.0 = fully free, 0.0 = entirely reserved or exceeded."""
    if user.savings <= 0:
        return 0.0
    return max(0.0, (user.savings - user.liquidity_requirements) / user.savings)
