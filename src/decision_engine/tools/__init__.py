"""Deterministic financial calculators used by `src.decision_engine.scoring`.

Every function in this package is pure arithmetic over `src.models.user.User`
fields: no LLM, no I/O, no randomness. These are the "deterministic financial
tools" Stage A, Decision 2 lists as part of PERSONALIZED and FULL_COPILOT.

Some assumption constants here (e.g. an assumed annual investment return per
risk tolerance) mirror a *documented conceptual modeling choice* already used
in `src/decision/candidate_evaluator.py` -- permitted reuse under Stage A,
Decision 1 ("documented financial assumptions/conceptual design patterns may
be reused"). Nothing in this package imports from `src.decision`.
"""
