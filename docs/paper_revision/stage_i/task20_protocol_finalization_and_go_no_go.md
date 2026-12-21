# Task 20 — Protocol Finalization and Go/No-Go Report

Read-only verification and documentation only. No model inference, no benchmark
execution, no dataset/oracle/prompt/config modification, no commit or push.

## 1. Executive summary

The researcher has approved all six Task 19 decisions (verbatim, Section 2
below) and authorized Task 20 to: record those decisions, finalize the
preregistered benchmark protocol, statically verify configuration wiring and
all frozen artifacts, and produce a go/no-go report. **The main 5,000-scenario
benchmark remains explicitly NOT AUTHORIZED.** Everything below is inspection
of files already on disk (hashes, YAML contents, registry code, test suite)
and new documentation; nothing was executed against a model.

Result: engineering readiness is confirmed — wiring, prompts, dataset, oracle
and manifests all verify clean, and the test suite passes in full. The
protocol itself is now fully specified with no remaining undecided items.
**Recommendation: CONDITIONALLY READY → READY pending only your explicit
command to execute**, i.e. there is no further preparatory work this session
can do before that command; the "conditional" in every earlier task's
assessment was the six decisions, and those are now resolved.

## 2. Six decisions recorded as approved

These are recorded exactly as you approved them (Task 19 recommendations,
confirmed without amendment):

1. **Model/prompt**: Qwen2.5:7B/v2.2 is the benchmark candidate, permanently
   disclosed as having achieved 6/8 on the original prompt-development
   acceptance bar — never described as having passed it.
2. **Repetition**: single-pass inference is the primary benchmark design. An
   optional confirmatory repeated-inference sub-study is described on paper
   only in this task (Section 6) and is not authorized to run.
3. **D4 denominator**: moot under single-pass (call-level and scenario-level
   denominators coincide at one call per scenario). Both denominators and a
   preregistered majority-vote aggregation rule are documented now in case
   repeated inference is adopted later.
4. **PERSONALIZED's D2**: disclosed as unavailable / not evaluated. No
   hypothetical or template-tautology substitute is introduced.
5. **D5 sub-metrics**: audit completeness and provenance completeness are not
   implemented as tracked rates. A regression test for the provenance
   invariant is proposed (not implemented in this task — see Section 6).
   Decision reproducibility (already implemented, Task 18) is retained.
6. **RAG contradiction scope**: passage-level-only contradiction detection is
   retained for this benchmark round; direction-level, rule-to-evidence
   mapping remains a disclosed limitation, not commissioned.

## 3. Configuration wiring and version-pinning verification (static only)

Inspected `src/agents/registry.py`, the five `configs/*.yaml` files, and
`src/agents/_prompts.py`. No file was executed or imported with side effects
beyond reading source; no pipeline call was made.

| Configuration | `model_id` | Prompt version | Resolves to file | Registry `uses_model` |
|---|---|---|---|---|
| BASELINE | `qwen2.5:7b-instruct` | `baseline-v2-2` | `src/agents/prompts/baseline_v2_2.txt` | `True` |
| RAG | `qwen2.5:7b-instruct` | `rag-v2-2` | `src/agents/prompts/rag_v2_2.txt` | `True` |
| PERSONALIZED_LITE | `qwen2.5:7b-instruct` | `personalized-lite-v2-2` | `src/agents/prompts/personalized_lite_v2_2.txt` | `True` |
| PERSONALIZED | *(none — deterministic)* | `personalized-v1` | n/a | `False` |
| FULL_COPILOT | *(none — deterministic)* | `full-copilot-v1` | n/a | `False` |

- The three LLM-based configurations are pinned to the identical model
  identifier and to the three approved v2.2 prompt versions; `src/agents/registry.py`'s
  `DEFINITIONS` dict confirms `uses_model=True` for exactly these three and
  `False` for PERSONALIZED/FULL_COPILOT, consistent with their being
  deterministic-engine configurations (Task 7/18).
- `_ACTIVE_CONFIGS_DIR` redirects BASELINE's active resolution to
  `configs/baseline_v2/baseline.yaml` (Task 16's decouple), leaving the
  historical `configs/baseline.yaml` untouched — confirmed byte-identical to
  its manifest-recorded hash (Section 4).
- Wired prompt hashes, recomputed directly from the three files
  `src/agents/registry.py` actually loads, match Task 15's recorded "wired
  hash (banner stripped)" table exactly:

  | Prompt | Wired SHA-256 (recomputed) | Matches Task 15 record |
  |---|---|---|
  | BASELINE | `9ca243b3...fb236` | ✓ |
  | RAG | `036b1d98...cccf` | ✓ |
  | PERSONALIZED_LITE | `067b3d46...9d9f46` | ✓ |

- `git diff -- configs/rag.yaml` (the one tracked file showing as modified)
  contains exactly the expected Task 15 change (`prompt_version: rag-v1` →
  `rag-v2-2`, `model_id: qwen2.5:7b-instruct` added) — nothing else.

## 4. Frozen artifact and manifest verification

Run directly against the live files, not a reimplementation:

```
historical_frozen.sha256:        168/168 OK
stage_ad_and_support.sha256:      65/65 OK
```

- `data/synthetic/scenarios.json`: 5,000 scenarios, hash-verified via the
  manifest above (unchanged).
- `data/synthetic/users.json`: 1,000 users, hash-verified via the manifest
  above (unchanged).
- `data/synthetic/ground_truth.json` (the reference-policy/oracle output) and
  `data/synthetic/experiment_manifest.json`: both hash-verified via the
  manifest above (unchanged). The oracle's code (`src/decision/ground_truth.py`
  and its dependencies) is not itself manifest-covered, but `git diff` on
  `src/decision/` and `src/decision_engine/` shows no tracked modifications,
  and all files there appear only as pre-existing untracked (`??`) working-tree
  content consistent with this entire session never having run `git add`.
- `git status --short | wc -l` → **129** — unchanged from before this task.

No frozen artifact, oracle, dataset, or approved prompt was modified by this
task.

## 5. Full regression suite

```
1130 passed, 1 skipped
```

Unchanged from Task 18's count. No test was added or removed in Task 20 (no
code changes were made).

## 6. Optional confirmatory repeated-inference sub-study (documentation only — not run)

Per Decision 2, this sub-study exists only as a specification. It is **not**
part of the primary benchmark and is **not authorized to execute** under this
or any prior task.

- **Trigger condition**: run only if, after the primary single-pass benchmark
  completes, a reviewer or researcher raises a concrete concern that
  single-pass results may be sensitive to model stochasticity in a way the
  primary analysis cannot address. It is not run automatically and not run
  pre-emptively.
- **Sample**: a fresh stratified sample, distinct from Task 17's 20 pilot
  scenarios and from any scenario already inspected in Tasks 17/18 (to avoid
  re-analyzing scenarios whose behavior is already known), size 20–30,
  stratified across the five scenario categories in roughly the same
  proportions as the full 5,000-scenario set.
- **Selection method**: deterministic seeded sampling from the frozen
  scenario set, following the same seeded-manifest pattern Task 17 already
  used (`pilot_manifest_seed`), with a newly drawn seed recorded in the
  sub-study's own manifest so it is reproducible and auditable as a distinct
  artifact from Task 17's.
- **Repetitions**: 3 per scenario per LLM-based configuration (matching
  Task 17's design), producing the same kind of repetition-consistency and D4
  confusion-matrix output Task 17 already produces — this sub-study reuses
  Task 17's existing pilot machinery with a new sample, not new code.
- **Status of results**: explicitly exploratory per Task 19 Decision 2 and the
  approved statistical plan (Task 14) — never pooled into the primary
  benchmark's confidence intervals, reported in a clearly separated section of
  the eventual results.

## 7. Compute and execution requirement (carried forward, non-authoritative)

Carried forward verbatim from Task 19 §5 with its caveat preserved:

> 15,000 LLM calls at single-pass (3 configs × 5,000 scenarios) plus 2×5,000
> deterministic runs (PERSONALIZED/FULL_COPILOT, no LLM cost); at Task 17's
> observed average latency (~8s/call, up to ~110s cold-start outliers), the
> 15,000 LLM calls alone project to roughly 30+ hours of sequential
> wall-clock time on this hardware — **a rough extrapolation from a 180-call
> sample, not a measured figure at scale, and not an authorization to run
> it.**

This task adds no new measurement and does not upgrade this estimate's
status. Any real timing figure requires an actual execution run, which is not
authorized.

## 8. Finalized preregistered benchmark protocol

Everything below is now fixed, with no remaining undecided item. Items are
tagged by provenance, not confidence:

| Item | Status | Source |
|---|---|---|
| Five configurations, as wired in Section 3 | **Approved, verified** | Task 15/16; re-verified Task 20 |
| Frozen 1,000-user / 5,000-scenario dataset | **Approved, verified** | historical_frozen.sha256; re-verified Task 20 |
| Model: `qwen2.5:7b-instruct`, disclosed as 6/8 dev-acceptance | **Approved (Decision 1)** | Task 11/19 |
| Prompt: v2.2, three wired hashes verified | **Approved, verified** | Task 15; re-verified Task 20 |
| Reference policy / oracle: `ground_truth.json`, unchanged | **Approved, verified; READY per Task 6** | Task 6; re-verified Task 20 |
| Repetition: single-pass primary, optional exploratory sub-study specified only | **Approved (Decision 2)** | Task 19; specified Task 20 §6 |
| D1 (reference agreement, stratification, RAG grounding-consistency) | **Implemented** | Task 1, 7B, 12 |
| D2 (structured for FULL_COPILOT; free-text for BASELINE/RAG/PERSONALIZED_LITE; PERSONALIZED unavailable) | **Implemented, with Decision 4 gap disclosed** | Task 12, 19 |
| D3 (personalization applicability) | **Implemented** | Task 1 |
| D4 (abstention confusion matrix; denominator granularity moot under single-pass) | **Implemented (Decision 3)** | Task 12, 19 |
| D5 (decision reproducibility only; other two sub-metrics declined) | **Implemented (Decision 5)** | Task 18, 19 |
| Scenario-category-wise reporting (5 categories) | **Approved, implemented** | Task 5B/7B/17 |
| Information-sufficiency stratification (BASELINE/RAG only) | **Approved, implemented** | `src/evaluation/information_sufficiency.py`, Task 5B/7B |
| Error/exclusion handling (`ERROR` excluded from D4 denominators) | **Approved, tested** | Task 12; verified firing correctly Task 17/18 |
| Statistical plan (Wilson/Clopper-Pearson CIs, exact McNemar, paired Wilcoxon, seeded bootstrap, Holm correction) | **Approved** | Task 14 |
| Reproducibility/audit logging (`run_record`/`build_record` persistence) | **Approved, implemented; not yet exercised at scale** | Task 13 |
| RAG contradiction scope: passage-level only | **Approved (Decision 6)** | Task 3C, 19 |
| Compute/time requirement | **Non-authoritative estimate carried forward** | Task 19 §5; Task 20 §7 |

No item above is "pending your decision" any longer. The only remaining gate
is your explicit command to execute the benchmark itself.

## 9. Remaining implementation tasks (deferred, not blocking)

Carried forward from Task 19, none of which block execution and none of
which were done in this task (no code changes were made):

- Decision 5's regression test for `generate.py`'s "reads only the record"
  invariant — small, additive, no metric attached, can be added before or
  after the benchmark without affecting its results.
- `docs/evaluation_protocol.md`'s D2/D4 eligibility language still reads as
  if RAG/PERSONALIZED_LITE abstention data has never been computed at all —
  stale since Task 17; a documentation-only fix, not a methodology change.
- If the optional confirmatory sub-study (Section 6) is ever approved to run,
  its seed and sample need to be drawn at that time, not now.

## 10. Risks and limitations

- The 6/8 prompt-development disclosure (Decision 1) remains a genuine,
  disclosed limitation of the candidate — not resolved, only accepted.
- PERSONALIZED's D2 gap (Decision 4) means one of the three LLM/near-LLM
  configurations has no explanation-faithfulness comparison point; this
  should be stated plainly wherever results are reported, not implied away.
- D5 reports only one of three originally named sub-metrics; the evaluation
  protocol's D5 section should eventually be edited to match (not done here —
  out of scope, flagged in Task 19 §6 already).
- The compute estimate (Section 7) is unverified at scale; actual execution
  time could differ materially, including from the cold-start outliers
  Task 17 already observed.
- No main-benchmark-scale data has ever been collected; every D1–D5 result to
  date comes from Task 17's 180-call pilot or smaller.

## 11. Final go/no-go checklist

| Item | Status |
|---|---|
| Six researcher decisions | **Approved (Section 2)** |
| Five configurations wired, version-pinned, statically verified | **Done (Section 3)** |
| Frozen dataset, oracle, prompts, manifests verified | **Done (Section 4)** |
| Full regression suite | **1130 passed, 1 skipped — unchanged** |
| Preregistered protocol fully specified | **Done (Section 8) — no remaining undecided item** |
| Optional sub-study specified (not run) | **Done (Section 6)** |
| Compute estimate carried forward with caveat | **Done (Section 7)** |
| Git status / integrity manifests | **129 lines unchanged; 168/168 and 65/65 clean** |
| Main 5,000-scenario benchmark | **NOT AUTHORIZED — awaiting your explicit command** |

## 12. Confirmation

No model inference, no benchmark execution, no dataset/oracle/prompt/config
modification, and no commit or push occurred in this task. All changes made
in this task are the addition of this one documentation file.

Stop. Wait for explicit authorization before any benchmark execution.
