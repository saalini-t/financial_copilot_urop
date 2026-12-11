"""Loan-balance and debt-servicing metrics."""

from src.models.user import User


def total_loan_balance(user: User) -> float:
    return sum(loan.balance for loan in user.loans)


def has_loans(user: User) -> bool:
    return len(user.loans) > 0


def max_loan_apr(user: User) -> float:
    return max((loan.interest_rate for loan in user.loans), default=0.0)


def debt_to_annual_income_ratio(user: User) -> float:
    """`monthly_income` is schema-guaranteed `> 0`, so annual income is
    always `> 0` -- no division guard needed."""
    return total_loan_balance(user) / (user.monthly_income * 12)
