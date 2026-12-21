# Task 19 — Final Researcher Decisions and Main Benchmark Protocol Preparation

**Scope.** Decision preparation only. No model inference, no benchmark, no
oracle/dataset/prompt/config change, no commit. This document resolves
nothing on its own — every recommendation below is a proposal awaiting your
explicit approval, per Task 18 §14's six open items.

## 1. Executive summary

Six decisions are analyzed with options, trade-offs, and one recommendation
each (§3–§4). None has been acted on. The recommended package, if you
approve it wholesale, is:

1. Proceed with Qwen2.5:7B/v2.2, permanently disclosed as not meeting the
   pre-registered 8/8 development bar (6/8).
2. Single-pass inference as the primary design, with an optional small
   confirmatory repeated-inference sub-study run alongside it.
3. No change needed now — the question is moot under single-pass and only
   becomes live if repeated inference is adopted at scale.
4. Leave PERSONALIZED's D2 disclosed as unavailable, rather than reporting
   a metric with no real power to fail.
5. Implement neither D5 sub-metric as a tracked rate; replace "provenance
   completeness" with a regression test guarding the invariant it would
   otherwise vacuously confirm.
6. Retain RAG's passage-level-only contradiction detection as a disclosed
   limitation for this benchmark round; defer the broader mapping exercise.

A proposed main-benchmark protocol outline is in §5, with every detail
tagged as already-approved, your-decision, future-implementation, or
pending-experimental-validation. §9 is the final go/no-go checklist.

## 2. Current research readiness

Unchanged since Task 18: **CONDITIONALLY READY**, now with D5 decision
reproducibility implemented (Task 18) and one new unresolved item (the D4
denominator question) added to, not subtracted from, the open list. Nothing
in this task's analysis removes a blocker — it only organizes the six open
items into decidable form.

## 3–4. Six decision analyses, recommendations, and rationale

### Decision 1 — Model and prompt candidate

**Situation.** Qwen2.5:7B/v2.2 scored 6/8 on the pre-registered 40-call
development-acceptance protocol (Task 8/9), against an 8/8 requirement set
before that round ran. It remains classified `DEVELOPMENT_EVALUATION_FAILED`
throughout Tasks 11–18; nothing has waived or reinterpreted that result.
The realistic alternative-candidate search for this hardware (RTX 3050 6GB,
via Ollama) is not hypothetical — it was actually run: Qwen2.5:3B (the
original candidate, categorically worse — 26/40 raw matches with 4 E4 + 5
E5 + 5 E7b failures, never framed as passing any 8/8 bar either), Mistral
7B Instruct v0.3 (Task 9 — failed on tokenizer incompatibility before the
evaluation could even execute), Phi-4 Mini (Task 10 — preflight-classified
INCOMPATIBLE, never attempted).

| Option | Implications | Risks |
|---|---|---|
| A — Proceed with Qwen2.5:7B/v2.2, disclosed as 6/8 | Preserves all Task 15–18 wiring; zero additional work | Every D1/D2/D4 result for the 3 LLM configs must carry an explicit model/prompt-reliability caveat |
| B — Revert to Qwen2.5:3B/v1 | Reverts three tasks of wiring work | Reverts to a candidate with *worse* observed failure counts on the same examples; no plausible research benefit identified |
| C — Evaluate a further candidate | Keeps searching for a cleaner acceptance result | The realistic local pool is exhausted (3 of 3 alternatives tried either failed outright or scored worse); further search has no identified next candidate and would consume pilot budget against a thin prior |

**Recommendation: Option A.** This is a researcher's methodological
decision, not a technical implementation choice — I am not treating it as
pre-authorized. The manuscript's every claim about these three
configurations must state the candidate failed its own pre-registered
acceptance bar; this is a disclosed limitation, not a passed criterion.
**If approved**: no further implementation needed; proceed to protocol
execution once Decisions 2–6 are also resolved.

### Decision 2 — Repetition policy

**Situation.** Task 17's 180-call pilot (20 scenarios × 3 configs × 3 reps,
temperature 0.0) found 100% status-consistency and 95% decision-consistency
(the one exception traced to a classifier artifact, not a real
disagreement) — empirical, not assumed. This is a 20-scenario sample
(0.4% of the frozen 5,000), stratified across 5 categories but not
exhaustive.

| Option | Implications | Risks |
|---|---|---|
| A — Single-pass | 15,000 calls (3 configs × 5,000 scenarios) instead of 45,000+; simplest statistical design (no within-scenario clustering) | The 20-scenario pilot's near-perfect consistency might not generalize to the full, more heterogeneous 5,000-scenario population — unvalidated at scale |
| B — Repeated (e.g. 3×) for all scenarios | Measures variance at full scale directly; strengthens abstention-rate estimates | 3× the compute/wall-clock cost; reopens Decision 3 at a scale where it would actually matter statistically |
| C — Single-pass primary + a small confirmatory repeated sub-study on a fresh stratified sample | Keeps the main run's cost and statistical design as simple as A; adds a cheap, separately-reported check that A's premise holds beyond the 20 scenarios already used | Needs its own, explicitly-labeled "secondary/exploratory" reporting section so it is never conflated with the primary result |

**Recommendation: Option C.** Reuse the Task 17 scenarios for the
confirmatory sub-study only if explicitly intended as a direct
extension — otherwise draw a fresh stratified sample (same seeded
procedure, different seed) so the sub-study is not validating consistency
on scenarios the model has already been "tuned" against by the researcher's
own prior observation of them. **If approved**: `experiments/
repetition_pilot.py` (Task 17) is already a working template for the
sub-study; no new code is required to run it, only a researcher-approved
sample and an explicit go-ahead to execute — not done here.

### Decision 3 — D4 denominator (call-level vs. scenario-level)

**Situation.** `src/evaluation/abstention_metrics.py::confusion()` is
deliberately agnostic to what a "case" is — it computes rates over whatever
list of `AbstentionCase` it receives. Task 17 fed it one case per call, so
with 3 repeats, scenarios were implicitly 3×-weighted in every rate; this
was invisible only because every repeat happened to agree.

| Option | Implications | Risks |
|---|---|---|
| A — Keep call-level (status quo, no code change) | Simplest; correct by construction whenever each scenario is called exactly once | Silently re-weights a scenario by however many of its repeats disagree, the moment any do |
| B — Deduplicate to scenario-level | One classification per scenario regardless of repeat count | Requires picking an aggregation rule (majority? unanimous? first-call?) — itself an undecided sub-choice, not free |
| C — Report both, with a pre-registered scenario-level aggregation rule, only if repeated inference is adopted | Transparent; avoids silently picking one view | Adds a small amount of reporting surface |

**Recommendation: this decision is moot if Decision 2 resolves to
single-pass as primary** — with exactly one call per scenario, call-level
and scenario-level denominators are identical by construction, and no code
change is needed. It becomes live only for Decision 2's repeated sub-study
(or a future repeated main run), at which point **Option C** (report both;
pre-register a majority-vote rule, ties broken toward "decided" as the
stricter choice for abstention-quality claims) is recommended over
resolving it in the abstract now. **If approved**: a small additive
aggregation helper in `src/evaluation/abstention_metrics.py` would be
needed only once repeated inference is actually run — not implemented in
this task.

### Decision 4 — PERSONALIZED's D2 gap

**Situation**, per Task 18 §5: `explain()` is a pure function of
`CopilotAuditRecord`, gated to FULL_COPILOT only by one line in
`_engine.py`. PERSONALIZED's actual displayed explanation is `_summary()`,
one fixed, un-structured sentence per decision status.

| Option | What it measures | Risk |
|---|---|---|
| A — Make `explain()` PERSONALIZED's real displayed explanation | Genuinely closes the gap at the research-definition level | Changes deployed output wording — ruled out by this decision's own instruction and by Task 18's restriction; not a software change this task will make |
| B — Research-only `explain()` call, evaluated but never displayed | A real, non-trivial faithfulness check — but of an explanation nobody ever sees | Risks a reader conflating "PERSONALIZED's explanations are faithful" with a result about an explanation that isn't PERSONALIZED's actual output |
| C — Bespoke check of `_summary()`'s 3 fixed templates | Evaluates what is actually shown | Near-tautological: `_summary()` is pure string interpolation from the same fields being checked, with no generation step capable of diverging — a "pass" proves little |
| D — Disclose D2 as unavailable for PERSONALIZED, no new metric | Honest; matches the project's established preference (seen throughout Tasks 1–18) for disclosed absence over a vacuous presence | A blank cell in the configuration-comparison table where FULL_COPILOT has a real number |

**Recommendation: Option D.** Between B (measures the wrong artifact) and
C (measures the right artifact but can't meaningfully fail), neither adds
real information, and both risk being misread in a results table as "D2
score: X" on equal footing with FULL_COPILOT's genuine, non-trivial check.
A has already been excluded by this decision's own framing. If you want a
non-blank placeholder for table symmetry rather than "N/A," Option C can be
added as a clearly-labeled supplementary line with the triviality caveat
stated inline — offered, not recommended as a stand-in for a real D2 score.
**If approved (D)**: no implementation required; update
`docs/evaluation_protocol.md`'s D2 eligibility line to state this
explicitly for PERSONALIZED rather than leaving it implied.

### Decision 5 — D5's audit completeness and provenance completeness

**Audit completeness.** Pydantic already enforces every non-`Optional`
field's presence at construction time, so treating "every typed field" as
"required" (Task 18 Option A) would mostly restate a type-validity check
that already can't fail. A curated subset of genuinely-sometimes-absent
fields (`retrieval`, `grounding`, `premise_assessment`) would measure
something real, but only once a separate rule is written for *when* each
such field "should" be populated per configuration/scenario type —
`src.evaluation.evidence_grounding_consistency`/Task 13's reader functions
already partially encode exactly this distinction for `grounding`
specifically, so a new "audit completeness" metric risks duplicating logic
that already exists in a more precise form.
**Recommendation: do not implement as a tracked rate** (Task 18 Option C);
disclose completeness as schema-guaranteed by construction, and point to
the existing grounding-presence distinction (Task 13) as the place a
genuinely informative version of this idea already lives.

**Provenance completeness.** Confirmed trivially 1.0 for every record
`explain()` processes, given `src.explanation.generate`'s "reads only the
record" architectural guarantee (Task 18 §4). A metric that cannot vary
under the current architecture is not informative as a *rate*.
**Recommendation: do not implement as a metric.** Instead, convert the
underlying guarantee into a **regression test** (not a result) that would
catch a future code change breaking the "reads only the record" invariant
— e.g., a property/fuzz test asserting every emitted `Claim`'s cited values
trace back to fields actually present in the record it was built from. This
is a code-correctness guardrail, not an empirical finding, and should be
labeled as such if added. **If approved**: this is a small, well-scoped,
future implementation item (not performed in this decision-preparation
task).

### Decision 6 — RAG direction-level contradiction detection

**Situation.** Confirmed in Task 18 §6: only RETIREMENT has a
decision-premise mapping (Task 3C); every other scenario type has only
passage-level contradiction detection. Task 17's own 54-case RAG sample
found **zero** contradictions at the passage level — not yet empirical
pressure demonstrating the narrower scope is inadequate in practice, though
a 54-case sample cannot rule that out either.

| Option | Implications | Risks |
|---|---|---|
| Commission the mapping exercise now | Would close the gap for more scenario types before the main run | Repeats Task 3C's careful, independently-authored design process 4 more times; delays the benchmark for a gap with no observed real-world trigger yet in 54 cases |
| Retain as disclosed limitation, defer | No further delay; consistent with every prior task's treatment of this exact gap | If direction-level contradictions turn out to matter materially at 5,000-scenario scale, this round's RAG results won't have caught them |

**Recommendation: retain as a disclosed limitation for this benchmark
round.** The absence of any observed passage-level contradiction in Task
17's sample is weak evidence the gap is not currently binding, not proof it
never will be; defer the mapping exercise to a possible future revision
round informed by what the main benchmark's actual RAG grounding data shows
at scale, rather than building it speculatively now. **If approved**: no
implementation; the limitation stays exactly as already disclosed in Tasks
3C/11/12/14/18.

## 5. Proposed main benchmark protocol outline

Tagged per item: **[Approved]** = already decided in a prior task and
unchanged by this one; **[Your decision]** = this task's six items,
pending your sign-off; **[Future implementation]** = code not yet written;
**[Pending validation]** = exists but has never run against real executed
data at this scale.

**Configurations** — **[Approved]** BASELINE, RAG, PERSONALIZED_LITE
(Qwen2.5:7B/v2.2, wired Task 15/16, model digest `845dbda0ea48`, prompt
hashes `0cebcd14...`/`95515dac...`/`de479e26...`), PERSONALIZED,
FULL_COPILOT (deterministic, `uses_model=False`, unchanged).

**Dataset** — **[Approved]** the existing frozen 1,000-user/5,000-scenario
synthetic population and its checksummed manifest; no regeneration.

**Model and prompt versioning** — **[Your decision #1]** Qwen2.5:7B/v2.2
disclosed as 6/8, pending your approval to proceed on that basis.

**Reference policy / oracle** — **[Approved]** frozen, unchanged, with its
existing circularity and unjustified-constants disclosures (Task 6)
carried forward unmodified.

**Repetition policy** — **[Your decision #2]** single-pass primary +
optional confirmatory sub-study, pending approval; **[Future
implementation]** the sub-study's fresh sample selection, if approved.

**D1–D5 evaluation metrics** — **[Approved, implemented, pending
validation at scale]** D1 (reference agreement + stratification +
RAG grounding-consistency), D2 (structured for FULL_COPILOT; free-text for
BASELINE/RAG/PERSONALIZED_LITE; **[Your decision #4]** PERSONALIZED left
unavailable), D3 (personalization, Task 7B), D4 (abstention confusion
matrix, Task 12; **[Your decision #3]** denominator granularity moot under
single-pass), D5 (decision reproducibility only, Task 18; **[Your decision
#5]** the other two sub-metrics intentionally not implemented, with a
future regression test proposed in their place). None of D1–D5 has ever
been computed on real, main-benchmark-scale data — the 180-call pilot is
the largest real-data run to date.

**Scenario-category-wise reporting** — **[Approved]** the five-category
breakdown already used throughout Tasks 5B/7B/17.

**Error and exclusion handling** — **[Approved, tested]** `ERROR` status
excluded from every D4 denominator (Task 12); the two Task 17 contract
failures are the concrete, verified instance of this rule firing correctly
(Task 18 §3).

**Statistical comparisons and CIs** — **[Approved]** Task 14's statistical
plan (Wilson/Clopper-Pearson, exact McNemar, paired Wilcoxon, seeded
bootstrap, Holm correction, primary/exploratory separation), unchanged.
**[Your decision #2's consequence]** if the confirmatory repeated sub-study
is approved, its results are explicitly exploratory, never pooled into the
primary confidence intervals.

**Reproducibility and audit logging** — **[Approved, implemented]** the
`run_record`/`build_record` persistence path (Task 13), including
`grounding` and evidence-prompt provenance; **[Pending validation]** never
exercised at 5,000-scenario volume.

**Compute and execution requirements** — **[Pending estimate]** 15,000
LLM calls at single-pass (3 configs × 5,000 scenarios) plus 2×5,000
deterministic runs (PERSONALIZED/FULL_COPILOT, no LLM cost); at Task 17's
observed average latency (~8s/call, up to ~110s cold-start outliers), the
15,000 LLM calls alone project to roughly 30+ hours of sequential wall-clock
time on this hardware — a rough extrapolation from a 180-call sample, not a
measured figure at scale, and not an authorization to run it.

## 6. Remaining implementation tasks

- Decision 2's confirmatory sub-study sample selection, if approved (small;
  template already exists).
- Decision 3's scenario-level aggregation helper, only if/when repeated
  inference is adopted anywhere (not needed for single-pass).
- Decision 5's regression test for `generate.py`'s "reads only the record"
  invariant, if approved (small, additive, no metric attached).
- `docs/evaluation_protocol.md`'s D2/D4 eligibility language needs a small
  wording update regardless of which options are chosen, since it currently
  reads as if RAG/PERSONALIZED_LITE abstention data has never been computed
  at all (line ~233) — now superseded by Task 17's real pilot data. Not
  done in this task; flagged for whoever next touches that file under an
  authorized stage.

## 7. Remaining experimental validation

- The main benchmark itself has not run; nothing in D1–D5 has empirical
  validation beyond the 180-call Task 17 pilot and the earlier 40-call
  development rounds.
- Decision 2's premise (single-pass defensibility) is validated only at
  n=20/5,000 scenarios; the confirmatory sub-study, if approved, is the
  mechanism to extend that validation, not a substitute for it.
- D5's decision-reproducibility implementation has unit-test validation
  only; it has never run against a real, persisted `CopilotDecisionArtifact`
  because none exists outside synthetic fixtures yet.
- Reference-policy expert review (Task 6) and the other independent
  validation studies named in the original Stage I pasted brief (financial
  expert panel, user study, consumer-safeguard/regulatory review) remain
  entirely unstarted, as already disclosed since Task 6.

## 8. Risks and limitations

- Proceeding under Decision 1's Option A means every main-benchmark result
  for the three LLM configurations is generated by a model/prompt pair that
  failed its own pre-registered acceptance test — a genuine, not cosmetic,
  limitation that must appear in the manuscript's limitations section, not
  only in internal task reports.
- The five-configuration comparison remains, as already disclosed, not a
  clean isolated-feature ablation (Task 15's manuscript sentence) —
  nothing in this task changes that.
- Agreement with the internal oracle is not financial correctness (Task 6);
  this applies to every D1 result the main benchmark will produce.
- The compute estimate in §5 is a rough extrapolation, not a tested figure;
  actual wall-clock time at 5,000-scenario scale could differ materially,
  including from cold-start effects Task 17 already observed as outliers.

## 9. Final pre-benchmark go/no-go checklist

| Item | Status |
|---|---|
| Five configurations wired and verified | Done (Task 15/16) |
| Model digest and prompt hashes verified | Done, re-verified repeatedly through Task 17/18 |
| D1–D5 metrics implemented (to the extent decided) | Done (Tasks 1, 12, 18); D5's two remaining sub-metrics intentionally not implemented pending Decision 5 |
| Repetition pilot completed | Done (Task 17) |
| Pre-benchmark gap audit completed | Done (Task 18) |
| Decision 1 (model/prompt disposition) | **Awaiting your approval** |
| Decision 2 (repetition policy) | **Awaiting your approval** |
| Decision 3 (D4 denominator) | **Awaiting your approval** (moot if Decision 2 → single-pass) |
| Decision 4 (PERSONALIZED D2) | **Awaiting your approval** |
| Decision 5 (D5 sub-metrics) | **Awaiting your approval** |
| Decision 6 (RAG contradiction scope) | **Awaiting your approval** |
| Main benchmark execution | **Not authorized** |

No model inference, benchmark execution, prompt/oracle/dataset change, or
commit occurred in this task. Waiting for your review and decisions before
any Task 20 begins.
