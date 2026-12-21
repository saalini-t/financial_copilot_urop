# Stage I, Task 5 — Sensitivity Analysis Design

Design for the sensitivity tests this task's Step 4 asked for, plus one
small, already-executed feasibility demonstration. **No frozen file was
touched**: the demonstration below used the existing, unmodified
`simulations/generate_users.py` CLI with `--output`/`--summary-output`
pointed outside the repository entirely (the session scratch directory),
and nothing it produced was written anywhere under `data/`. The remaining
designed tests were not executed — they would require either re-running the
CLI with additional small populations (cheap, safe, same pattern as the demo)
or a parameterized variant of the generator (a code change, out of scope for
a read-only validity audit, proposed here for separate approval).

## 1. What "sensitivity" means for three different objects (kept separate)

The task's Step 4 lists six things to vary. These decompose into three
different kinds of sensitivity that must not be conflated:

1. **Generator sensitivity** — does the *synthetic population itself* change
   materially under a different random seed, or under different
   distribution parameters? (This document's focus.)
2. **Reference-policy sensitivity** — does the *scoring/ground-truth
   engine's output* change materially under small parameter perturbations
   (e.g., `HEALTHY_SAVINGS_RATE`, `HIGH_APR_CEILING`)? Out of scope here —
   this is reference-policy validation, already the subject of the separate
   `docs/paper_revision/audits/*` series (Part 7 of the comprehensive
   audit) and Task 5's own §7 boundary; not duplicated.
3. **Evaluation-outcome sensitivity** — does a *model's* decision/abstention
   rate change materially under a perturbed population? Requires running
   the LLM benchmark, explicitly prohibited by this task's restrictions
   ("Do not run the main LLM benchmark").

Only #1 is executed or designed for execution in this document.

## 2. Executed feasibility demonstration: seed sensitivity

**Method:** ran `python simulations/generate_users.py --num-users 200
--seed {42,7,123} --output <scratch>/sens_users_seed{seed}.json
--summary-output <scratch>/sens_summary_seed{seed}.json` — the real,
unmodified generator, at 1/5 the frozen population size, three different
seeds, output kept entirely outside the repository.

| Seed | Income mean | Income median | % with ≥1 loan | Debt-to-income (mean) | Risk tolerance (high/mod/low) |
|---|---|---|---|---|---|
| 42 | 54,463 | 48,054 | 65.0% | 2.069 | 76/68/56 |
| 7 | 50,697 | 40,030 | 70.0% | 2.310 | 80/60/60 |
| 123 | 51,640 | 42,832 | 58.0% | 1.911 | 76/76/48 |

**Interpretation:** at n=200, sampling variance alone produces a ±6-point
swing in "% with ≥1 loan" (58–70%) and a ~20% relative swing in income
median (₹40,030–48,054) purely from the seed — before any parameter is
touched. This is expected statistical variance at this sample size, not a
generator defect, but it quantifies how much of the frozen population's
specific numbers (§1 of `benchmark_validity_report.md`) should be read as
"one particular draw from the generator's distributions" rather than an
exact, reproducible population fact — relevant context for interpreting any
manuscript claim that cites the frozen dataset's specific summary numbers
as if they were deterministic properties of the generator design, rather
than one sampled realization of it. At the frozen population's actual size
(n=1,000, 5× larger), sampling variance would be correspondingly smaller
(∝ 1/√n), but was not separately re-demonstrated here to avoid generating
and discarding a second, larger throwaway population for a result this
audit's smaller one already establishes qualitatively.

## 3. Designed, not executed: distribution-parameter sensitivity

Would require a parameterized variant of
`simulations/generate_users.py` (the frozen script hardcodes its
distribution parameters as module-level constants and literals inside
`_generate_one` — there is no CLI flag to perturb e.g. the income
lognormal's center). Proposed protocol, for separate approval:

| Parameter | Current value | Proposed perturbation range | What to measure |
|---|---|---|---|
| Income lognormal center | `ln(45,000)` | ±20% (≈ ln(36,000) to ln(54,000)) | Shift in median income, % with loans (loan terms scale off income), goal-amount feasibility |
| Expense ratio mean | 0.75 | 0.65–0.85 | % negative net cash flow, savings accumulation |
| Loan-count probabilities | `[.35,.35,.2,.1]` | Re-weight toward AIDIS's observed ~30% incidence (`benchmark_validity_report.md` §2) vs. the current 65% | DEBT_PRIORITIZATION scenario composition, hard-constraint trigger rates |
| Financial-literacy independence | Fully independent of income | Add an explicit income-correlated variant (e.g., literacy probability shifted by income tercile) | Whether this changes any downstream decision (it should not, since no scoring function reads `financial_literacy` today — worth confirming explicitly) |
| Edge-case proportion | 5% | 2%–10% | Whether headline summary statistics (mean/median) are sensitive to the edge-case tail at all realistic proportions |

**Why not executed in this task:** each of these requires editing
generator internals (not just CLI flags), which this read-only validity
audit's restrictions ("Do not regenerate the original dataset or modify
historical scenarios") make prudent to defer to an explicitly approved,
separately-scoped follow-on — the seed-only demonstration in §2 needed zero
code changes and stays unambiguously inside this task's restrictions.

## 4. Designed, not executed: missing-field and interacting-constraint
sensitivity

Two items from Step 4 that are about *scenario* generation, not *user*
generation, and so belong with the `scenario_coverage_matrix.md` findings
rather than a new dataset:

- **Missing-profile-field sensitivity** — §5 of `benchmark_validity_report.md`
  already found the real-world instance of this (100% disclosure gaps for 2
  of 5 scenario types). A sensitivity *test* on top of that finding would
  mean generating a second scenario set where each template additionally
  discloses its scoring-relevant fields, and comparing BASELINE's decision
  rate between the two — this is an evaluation-outcome-sensitivity test
  (category 3 in §1), requiring LLM calls, out of scope here.
- **Interacting-constraint sensitivity** — `scenario_coverage_matrix.md`
  found zero multi-constraint scenarios exist in the frozen set at all;
  there is nothing to vary until a multi-constraint template is designed and
  built (Critical gap C3 in `benchmark_validity_report.md` §6).

## 5. Keeping sensitivity datasets separate from the frozen benchmark

Any future execution of §3's design must: (a) write to a path outside
`data/synthetic/` (e.g., `data/sensitivity/<param>_<value>/`), (b) carry its
own `generator_version`/parameter-set identifier in its metadata, distinct
from `v1.0`, (c) never overwrite `data/synthetic/{users,scenarios,
ground_truth}.json`, and (d) be excluded from any integrity manifest that
asserts those three files are frozen. This task's own demonstration (§2)
already satisfies all four by writing outside the repository entirely.
