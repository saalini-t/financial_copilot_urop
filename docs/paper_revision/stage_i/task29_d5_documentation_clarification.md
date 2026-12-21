# Task 29 — Clarify D5 Deferred-Metric Documentation

Status: **complete.** Documentation-only. No statistical or production logic changed, no inference or benchmark execution occurred. The main benchmark remains **NOT AUTHORIZED**.

## 1. The gap (from Task 28)

`DEFERRED_METRICS["D5"]` (`experiments/benchmark_analysis.py`) previously held one flat string that explained only the decision-reproducibility denominator problem (no repeats in the single-pass design). D5 names three sub-metrics (`docs/evaluation_protocol.md`'s D5 section: audit completeness, provenance completeness, decision reproducibility); the flat string implied all three were waiting on the same thing (repeated inference), which is true only for decision reproducibility. Audit completeness and provenance completeness are absent for an unrelated, already-approved reason.

## 2. Source-of-truth decisions, quoted

- **Task 19, Decision 5** (`docs/paper_revision/stage_i/task19_researcher_decisions_and_benchmark_protocol.md` lines 147–174): "Audit completeness. ... **Recommendation: do not implement as a tracked rate**... Pydantic already enforces every non-`Optional` field's presence at construction... the existing grounding-presence distinction (Task 13) [is] the place a genuinely informative version of this idea already lives." "Provenance completeness. Confirmed trivially 1.0 for every record `explain()` processes... A metric that cannot vary under the current architecture is not informative as a *rate*. **Recommendation: do not implement as a metric.** Instead, convert the underlying guarantee into a **regression test** (not a result)..."
- **Task 20, item 5** (`docs/paper_revision/stage_i/task20_protocol_finalization_and_go_no_go.md` lines 41–44): "**D5 sub-metrics**: audit completeness and provenance completeness are not implemented as tracked rates. A regression test for the provenance invariant is proposed... Decision reproducibility (already implemented, Task 18) is retained." This confirms Task 19's recommendation was approved, not merely proposed.

Neither decision mentions repeated inference as a reason for audit/provenance completeness's absence — that reasoning applies to decision reproducibility only.

## 3. Change made

`DEFERRED_METRICS["D5"]` changed from a flat string to a dict with three keys, mirroring the dict shape `DEFERRED_METRICS["D2"]` already uses (Task 26) — `_render_markdown`'s existing generic dict-handling branch required no change to render it.

**Before:**
```python
"D5": "decision reproducibility requires repeated calls on the same scenario; the primary "
"single-pass benchmark has exactly one call per (scenario, configuration) pair by design "
"(Task 22 decision), so D5 has no denominator here. Computable only from the separate, "
"optional confirmatory repeated-inference sub-study if that is run.",
```

**After:**
```python
"D5": {
    "decision_reproducibility": "requires repeated calls on the same scenario; the primary "
    "single-pass benchmark has exactly one call per (scenario, configuration) pair by design "
    "(Task 22 decision), so it has no denominator here. Computable only from the separate, "
    "optional confirmatory repeated-inference sub-study if that is run -- this is a design "
    "limitation (no repeats), not a non-implementation.",
    "audit_completeness": "not implemented as a tracked rate, by approved researcher decision "
    "(Task 19 Decision 5, confirmed Task 20 item 5) -- not awaiting repeated inference. Pydantic "
    "already enforces every non-Optional field's presence at construction, so an 'every typed "
    "field required' rate would mostly restate a check that already can't fail; the "
    "grounding-presence distinction (src.evaluation.evidence_grounding_consistency, Task 13) is "
    "where a genuinely informative version of this idea already lives.",
    "provenance_completeness": "not implemented as a metric, by approved researcher decision "
    "(Task 19 Decision 5, confirmed Task 20 item 5) -- not awaiting repeated inference. Confirmed "
    "trivially 1.0 for every record under the current 'explanation reads only the record' "
    "architectural guarantee, so a rate that cannot vary is not informative; a regression test "
    "guarding that guarantee was proposed in its place (Task 20 S6), not a result.",
},
```

Each of the three entries now states its own, distinct reason. The two "not implemented... decision" entries explicitly say "not awaiting repeated inference," closing the exact ambiguity Task 28 flagged.

## 4. File changed

- `experiments/benchmark_analysis.py`: `DEFERRED_METRICS["D5"]` only. No other key, function, or value changed. `_render_markdown` was not modified — its existing `isinstance(reason, dict)` branch (added for D2 in Task 26) already renders this shape correctly.

## 5. Wording-to-decision match, confirmed directly

Each of the three new D5 entries was checked against its source sentence above, not paraphrased from memory: "audit_completeness" restates Task 19's Pydantic/grounding-distinction rationale and Task 20's "not implemented as tracked rates" approval; "provenance_completeness" restates Task 19's "trivially 1.0... not informative as a rate... regression test in its place" and Task 20's same approval line; "decision_reproducibility" is otherwise unchanged from the prior wording (only reworded to read naturally as one of three keys, and given an explicit "design limitation, not a non-implementation" contrast against the other two).

## 6. Verification

- `tests/test_benchmark_analysis.py`: **19/19 passed**, unchanged — no test asserted D5's internal shape (only `set(report["deferred_metrics"]) == {"D2", "D3", "D5"}`, the top-level key set, which is unchanged), so none needed updating.
- Full regression suite: **1162 passed, 1 skipped** — unchanged from Task 28 (documentation-only change, no new tests expected or added).
- `historical_frozen.sha256`: **168/168** clean.
- `stage_ad_and_support.sha256`: **65/65** clean.
- Prompt hashes (BASELINE/RAG/PERSONALIZED_LITE v2.2, served text): recomputed, byte-identical to every prior record.
- Git working-tree status: **133 lines, unchanged**. The only file touched (`experiments/benchmark_analysis.py`) was already untracked. No `git add`, `commit`, or `push` was run.

## 7. Confirmation

Documentation-only change, confined to one dict literal's structure and wording. No statistical method, threshold, comparison, model configuration, prompt, dataset, or oracle was touched. No LLM inference or benchmark execution occurred. **The main 5,000-scenario benchmark remains NOT AUTHORIZED.**
