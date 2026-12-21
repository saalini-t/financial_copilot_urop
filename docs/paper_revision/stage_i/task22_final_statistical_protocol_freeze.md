# Task 22 — Final Statistical Decisions and Protocol Freeze

Preparatory work only. No model inference, no benchmark/pilot execution, no
dataset/oracle/prompt/config modification, no historical-result change, no
`git add`/commit/push/reset/checkout.

## 1. Researcher decisions recorded

All three decisions below were supplied as already-decided, not as an
options menu, and are recorded verbatim, closing the three ambiguities
`task21_final_protocol_consistency_and_regression_closure.md` §5 flagged:

1. **Category-wise results** (five scenario categories) are
   descriptive/exploratory only — not a second confirmatory family, no
   multiple-comparison correction of their own.
2. **D5 decision reproducibility** is reported with a Wilson 95% confidence
   interval, as a secondary/descriptive metric.
3. **Information-sufficiency stratified analysis** reuses the primary
   test-selection rules within each stratum (paired binary outcomes: exact
   McNemar; composite metrics: paired bootstrap, 10,000 resamples); results
   stay secondary/exploratory, unadjusted.

None of the three touches P1–P3's definition, comparison, or test
assignment, and none widens the Holm-corrected confirmatory family beyond
its existing three members (verified in §4).

## 2. Additional reporting requirement — not a clean ablation

Recorded explicitly, closing Task 14b's decision #7 (previously only
"recommended," never acted on — confirmed absent verbatim anywhere in the
repository by Task 14's own search). Added to
`docs/paper_revision/revised_manuscript_outline.md` §13 (Experimental
methodology):

> BASELINE, RAG and PERSONALIZED_LITE are LLM-based (free-text decision/
> explanation from `qwen2.5:7b-instruct`); PERSONALIZED and FULL_COPILOT are
> deterministic (decision-engine candidate scoring/ranking/hard constraints,
> with FULL_COPILOT additionally producing a structured, audit-record-based
> explanation). Because configurations differ in implementation kind as well
> as in which modules are toggled, an observed difference between any two
> configurations must not be attributed causally to one toggled module in
> isolation — it may also reflect the deterministic/LLM boundary itself.
> Report differences descriptively per configuration pair; do not phrase
> results as "adding module X caused effect Y."

This is a disclosure requirement for how results get *written up*, not a
change to any metric, test, or configuration definition.

## 3. Exact files changed

| File | Change | Tracked before this task |
|---|---|---|
| `docs/paper_revision/revised_manuscript_outline.md` | §15 (Statistical analysis): added the three decisions as sub-bullets. §13 (Experimental methodology): added the "not a clean ablation" disclosure paragraph. | Untracked (`??`) |
| `docs/paper_revision/stage_i/statistical_analysis_plan.md` | Added new §10 recording the three decisions and their rationale, pointing at the same wording now in the manuscript outline | Untracked (`??`) |
| `docs/paper_revision/stage_i/task14b_researcher_decision_register.md` | Added an addendum section (decisions 9–11) before "## Integrity record," and closed decision #7 as acted-on | Untracked (`??`) |
| `docs/paper_revision/stage_i/task22_final_statistical_protocol_freeze.md` | New (this file) | n/a |

No metric definition, test, threshold, comparison, prompt, configuration,
oracle, or dataset file was touched. `docs/evaluation_protocol.md` was not
further edited in this task (Task 21 already closed its D2/D4 scope; these
three ambiguities lived in the statistical plan and manuscript-planning
documents, not in the per-metric protocol document).

## 4. Verification

**P1–P3 unchanged.** Grepped both `task14_evaluation_protocol_finalization.md`
and `paper/draft/sections/09b_statistics.tex` directly — all three
definitions (P1 unsafe-decision rate FULL_COPILOT vs. BASELINE; P2 reference
agreement PERSONALIZED vs. PERSONALIZED_LITE; P3 abstention F1 vs. reference
policy FULL_COPILOT vs. BASELINE) read identically to Task 14/19/21's record,
character for character.

**Holm correction scope unchanged.** Every "Holm" occurrence across the
manuscript outline, the statistical plan (old and new §10), and
`09b_statistics.tex` still reads "within the confirmatory family" / "this
3-member confirmatory family" — the new §10 explicitly states it changes
neither the family's membership nor the correction's scope, and nothing
elsewhere was edited to contradict that.

**Integrity manifests:**

```
historical_frozen.sha256:        168/168 OK
stage_ad_and_support.sha256:      65/65 OK
```

**Approved prompt hashes** (recomputed from the files `src/agents/registry.py`
actually loads): BASELINE `9ca243b324e3...`, RAG `036b1d985eb6...`,
PERSONALIZED_LITE `067b3d464004...` — all unchanged from Task 15/20/21's
record.

**Regression suite:**

```
1132 passed, 1 skipped
```

Identical to Task 21's count — expected, since this task touched only
documentation, no test or production code.

## 5. Git status

`git status --short | wc -l` → **129**, unchanged (the three edited/added
files all land inside already wholly-untracked directories or are
themselves already untracked). No `git add`, commit, push, reset, or
checkout was run.

```
?? docs/paper_revision/revised_manuscript_outline.md
?? docs/paper_revision/stage_i/
```

## 6. Status of the final protocol

With this task, every item Task 20's go/no-go table listed as approved now
also has a fully specified statistical treatment, and every ambiguity Task
21 flagged has a recorded researcher decision. Nothing remains
undefined in the statistical plan that bears on the three confirmatory
comparisons, their secondary/exploratory companions, or how the five
configurations' differences may be characterized in prose.

**The main 5,000-scenario benchmark remains NOT AUTHORIZED.** Stop. Wait for
separate, explicit researcher authorization before any execution.
