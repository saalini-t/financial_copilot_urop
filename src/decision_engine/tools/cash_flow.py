"""Cash-flow metrics. `User.monthly_income` is schema-guaranteed `> 0`
(src/models/user.py), so no division guard is needed here."""

from src.models.user import User


def net_cash_flow(user: User) -> float:
    return user.monthly_income - user.monthly_expenses


def savings_rate(user: User) -> float:
    """Net cash flow as a fraction of income. Not clipped to [0,1] -- can be
    negative; callers that need a [0,1] score clip it themselves."""
    return net_cash_flow(user) / user.monthly_income


def expense_ratio(user: User) -> float:
    return user.monthly_expenses / user.monthly_income
