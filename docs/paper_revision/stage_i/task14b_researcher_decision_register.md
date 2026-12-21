# Task 14B — Researcher Decision Register

Stage I. Decision-preparation only — no decision below is made on the
researcher's behalf. No prompt, oracle, dataset, configuration, metric
definition, statistical plan, or manuscript change is made by this task.
No model inference, no benchmark, no commit.

## 1. Executive summary

`docs/paper_revision/stage_i/task14_evaluation_protocol_finalization.md`
§10 recorded eight items that could not be resolved from existing approved
research decisions. This document expands each into a full options
analysis (A/recommended, B/alternative, C/defer where sensible), states a
reasoned recommendation, maps dependencies between them, and determines
the minimum set that must be resolved before Task 15. **Every
recommendation below is advisory.** None has been acted on. The Task 14
**CONDITIONALLY READY** verdict is unchanged by writing this document —
preparing recommendations is not the same as resolving them (§9).

Headline dependency finding: decisions (a) and (b) are a single coupled
decision in practice (you cannot wire the production configs without
first choosing what to wire them to), and together they gate everything
downstream — the five-configuration pilot, main benchmark execution, and
the statistical analysis's three primary comparisons all require at least
one non-BASELINE configuration's executed data, which cannot exist until
(a)/(b) are settled. Decisions (c)–(h) are each independently resolvable
and do not block (a)/(b), but (c) must be settled before whatever decision
(a)/(b) produces is actually executed, or the benchmark will silently lose
D1/D2's RAG/free-text coverage.

## 2–3. Eight-decision register: options, trade-offs, recommendations

### Decision (a) — Which model/prompt the main benchmark runs

**Original question** (Task 14 §10a, quoted): "Which model/prompt the main
benchmark will actually run — production `qwen2.5:3b`/v1, or
Qwen2.5:7B-instruct/v2.2 despite its recorded 6/8
`DEVELOPMENT_EVALUATION_FAILED` status, or a materially different
candidate not yet evaluated."

**Why it matters**: every downstream artifact — the production configs,
the benchmark records, every D1–D4 metric computed on them, every
manuscript results table — is keyed to this choice. Getting it wrong means
re-running the entire benchmark.

**Affected**: `configs/{baseline,rag,personalized_lite}.yaml`
(`model_id`/`prompt_version` fields); `docs/evaluation_protocol.md`
(no methodology text depends on the choice, but the eventual results
section does); the manuscript's results/discussion sections (not yet
written, so nothing to retroactively fix); the recorded
`DEVELOPMENT_EVALUATION_FAILED` status itself (Task 11/12/13), which must
not be silently reinterpreted as a pass.

**Already implemented**: both candidates are fully characterized. Qwen2.5:3B's
40-call dev-round result (26/40, Prompt v2.1c) and Qwen2.5:7B's two dev
rounds (30/40 on v2.1c's comparison round; 6/8-example / 24/40-call on the
final v2.2 round, with E6 and E7b failing all 5/5 repetitions each) are
archived, hashed, and reported (`docs/paper_revision/stage_i/
qwen7b_results_and_phi4_go_no_go.md`,
`prompt_v2_2_qwen7b_final_round_results.md`). Mistral-7B-Instruct-v0.3 was
attempted and found runtime-incompatible (`BoundedOllamaClient`'s
ChatML/Qwen2-tokenizer gate). Phi-4-mini was preflight-checked and found
incompatible without downloading it.

**Remaining incomplete**: no candidate has passed the pre-registered 8/8
all-or-nothing acceptance bar. No model has been evaluated beyond the four
already tried (Qwen2.5:3B, Qwen2.5:7B, Mistral-7B-v0.3, Phi-4-mini-preflight).

**Historical or future results?** Future only — no historical result
changes regardless of which option is chosen.

**Dependencies**: gates (b) directly (you wire configs to whatever this
decides); indirectly gates (c), (d), and the entire benchmark-execution
contract (Task 14 §8).

| | Option A — Proceed with Qwen2.5:7B/v2.2, explicitly disclosed as a failed-acceptance candidate | Option B — Return to Qwen2.5:3B/v1 (the only candidate that has ever been run as "production") | Option C — Defer: evaluate one more candidate (e.g. a different 7B-class ChatML-compatible model) before deciding |
|---|---|---|---|
| Scientific advantages | 7B improved E4/E5 over 3B (Task 8/9 finding); using it lets the benchmark reflect the strongest tested candidate | 3B is the only candidate with zero disclosed acceptance failures at the development stage; avoids running a pre-registered-bar failure into the main result | Avoids committing to either disclosed-imperfect option; could surface a genuinely passing candidate |
| Scientific limitations | E6 (contradiction-handling) and E7b (missing-vs-empty) are now *known, reproducible* failure modes that would propagate into every benchmark record this model produces — not a hypothetical risk, an observed one | 3B's own dev-round result (26/40) is also well below what a passing bar would require; "no disclosed failure" is not the same as "passed a bar" — 3B was never run against the 8/8 all-or-nothing rule at all | Unbounded: there is no guarantee a passing ChatML-compatible 7B-class model exists within the hardware ceiling (RTX 3050 6GB) already surveyed in Stage I's model-evaluation-preparation report |
| Implementation effort | Low — model and prompts already exist, hashed and archived; only the production config wiring (b) is new work | Low — same, but reverting rather than advancing | Medium-high — a new pull, a new 40-call dev round, a new go/no-go review, before (a) is even settled |
| Reproducibility impact | None beyond normal model-digest recording (already the established practice) | None | Delays reproducibility of anything until the new round is archived |
| Benchmark-validity impact | Must be reported as "run on a documented development-failed candidate" — this is a disclosure obligation, not a validity-destroying one, provided E6/E7b-shaped failures are tracked via the now-implemented D4 missed-abstention rate | Avoids the disclosure obligation but reintroduces the weaker-model performance ceiling Stage I originally tried to escape by testing 7B at all | Unknown until executed |
| Manuscript-claims impact | Must explicitly state Qwen2.5:7B/v2.2 did not meet the pre-registered 8/8 bar; must not claim contradiction-handling or missing-information handling was validated | Must explain why 3B was retained despite Stage I's explicit motivation to test stronger models | Depends on outcome |
| Requires changing the frozen protocol? | No | No | No — but would require a new, otherwise-identical dev-round under the existing (frozen) 40-call protocol |

**Recommendation**: **Option A**, with the disclosure Task 11 already
specified (prerequisite 1's "protocol-amendment/disclosure decision") made
explicit in whatever document first reports a benchmark number. This is a
recommendation only — existing approved research decisions establish the
8/8 bar and its consequences (Task 9/11), and this task does not waive
that bar; it only observes that between two already-tried,
already-disclosed options, 7B's measured E4/E5 improvement is a real,
verified technical fact (not invented evidence) that argues for A over B,
while Option C defers a decision this register was asked to help resolve,
not postpone again. **Requires explicit researcher approval before
acting.**

### Decision (b) — Whether/when to wire the production configs

**Original question** (§10b): "Whether to wire
`configs/{baseline,rag,personalized_lite}.yaml` to whatever model/prompt
(a) decides, and when."

**Why it matters**: the production configs are the only thing an eventual
benchmark runner would actually read. Every prior dev-round evaluation
(Qwen2.5:3B, 7B, Mistral) ran in a separate, parallel config directory
(`configs/prompt_v2_2_run/`, etc.) that the production experiment runner
never touches — confirmed in Task 11's Part C. Nothing executes against
the real benchmark dataset until this wiring happens.

**Affected**: `configs/baseline.yaml`, `configs/rag.yaml`,
`configs/personalized_lite.yaml` (currently `model_id: "qwen2.5:3b"`,
`prompt_version: "baseline-v1"`/`"rag-v1"`/`"personalized-lite-v1"`).

**Already implemented**: the exact wiring pattern already exists and is
proven, in the dev-round config directories — this is a config-value
change, not new code.

**Remaining incomplete**: the change itself has not been made to the
production files, and explicitly may not be made by any Stage I task
unilaterally (every task through Task 13 restricted this).

**Historical or future?** Future only.

**Dependencies**: strictly depends on (a) being resolved first (there is
nothing to wire to otherwise); gates every benchmark-execution
prerequisite in Task 14 §8.

| | Option A — Wire immediately once (a) is decided | Option B — Wire only after a sixth dev-round confirms the chosen candidate on a slightly revised prompt | Option C — Defer wiring indefinitely; keep running dev-rounds in parallel config directories |
|---|---|---|---|
| Scientific advantages | Fastest path to an actual benchmark-ready state; matches how every other Stage I prerequisite has been resolved (small, disclosed, reversible config edits) | Would let the researcher see one more data point before committing production config | Keeps every option open |
| Scientific limitations | Locks in whatever (a) chose, including its known failure modes, without further validation | Stage I's prompt-revision budget is explicitly exhausted — "this is our final prompt-development round" was already stated and honored (v2.2's final round). A sixth round would reopen a closed decision outside this task's authority | Never actually produces a benchmark; defeats the purpose of Stage I |
| Implementation effort | Minimal — three YAML value edits | Requires a new dev-round first (same effort as (a) Option C) | None, but also no progress |
| Reproducibility impact | None — config changes are versioned the same way prompt/model changes already are | None beyond option B's own round | None |
| Benchmark-validity impact | None by itself; validity rests on (a)'s choice | Marginally improves confidence in (a)'s choice, at the cost of reopening a closed prompt-revision decision | N/A — no benchmark ever runs |
| Manuscript-claims impact | None by itself | None by itself | The manuscript's "not yet executed" limitation becomes permanent |
| Requires changing the frozen protocol? | No | Would require explicitly re-opening the "final prompt-revision round" decision — a protocol change, not merely a config change | No |

**Recommendation**: **Option A**, immediately contingent on (a)'s
resolution — a mechanical, low-risk, already-rehearsed change once the
prior question is settled. **Requires explicit researcher approval**
before any file in `configs/` is edited; this register does not perform
that edit.

### Decision (c) — Which persistence path the benchmark runner uses

**Original question** (§10c): "Which persistence path the eventual
benchmark runner is built on — `run_record` (richer, Task-13-complete) or
the legacy `run_scenario`/`persist_result` path."

**Why it matters**: this determines whether D1's evidence-grounding
consistency and D2's free-text citation support can ever be computed for
the main benchmark at all. The legacy path structurally has no field for
`grounding`/`retrieval`/`model_call` (Task 13 §1) — choosing it would
silently foreclose two metrics this session's work just finished
building.

**Affected**: whichever script eventually plays the role
`experiments/baseline_pilot.py` played for the historical pilot — no such
main-benchmark runner script exists yet. `experiments/run_experiment.py`
already contains both paths side by side.

**Already implemented**: both paths exist and are tested
(`run_scenario`/`persist_result`: legacy, used only by
`baseline_pilot.py`; `run_record`/`build_record`/`persist_record`: richer,
used by `prompt_dev_round.py`, `smoke_test.py`, tested in
`test_runtime_and_records.py` and this session's
`test_experiment_persistence_closure.py`).

**Remaining incomplete**: no main-benchmark runner script exists yet to
make this choice concrete — it is currently a property of a script that
has not been written.

**Historical or future?** Future only — the historical BASELINE pilot
already used the legacy path and is frozen; this decision cannot and does
not touch it.

**Dependencies**: independent of (a)/(b) in principle (either path could
in theory be used with either model choice), but must be settled *before*
whoever builds the benchmark runner writes it, or the choice gets made by
default/omission rather than deliberately.

| | Option A — Build the main-benchmark runner on `run_record` | Option B — Build it on the legacy `run_scenario`/`persist_result` path, matching `baseline_pilot.py`'s existing convention | Option C — Defer until the runner is actually built |
|---|---|---|---|
| Scientific advantages | Preserves D1 evidence-grounding and D2 citation-support coverage for RAG, for the first time at benchmark scale | Exactly matches the historical BASELINE pilot's own persistence shape, simplifying any direct historical-vs-new comparison at the raw-record level | Avoids a premature commitment if runner requirements change |
| Scientific limitations | Slightly larger persisted records (full retrieval text, model-call metadata) — already judged non-sensitive in Task 13 §5, not a new risk | Permanently forecloses the two newer D1/D2 RAG/free-text metrics for the main benchmark, for no scientific reason — this would be a regression relative to what Task 12/13 already built, not a conservative choice | N/A |
| Implementation effort | None beyond ordinary runner-writing work — the path already exists and is tested | None beyond ordinary runner-writing work | Zero now, but pushes the decision onto whoever writes the runner without this analysis in front of them |
| Reproducibility impact | None — both paths are equally deterministic and already tested | None | None |
| Benchmark-validity impact | Expands what can be validly reported (more metrics computable); no validity cost | Shrinks what can be validly reported, with no compensating benefit identified | Unknown |
| Manuscript-claims impact | Enables, rather than forecloses, the D1/D2 claims Task 12/13 built; still requires "not yet exercised on a real run" caveats until data exists | Would force the manuscript to keep stating D1 grounding/D2 citation support as permanently inapplicable to the benchmark, which is avoidable | None yet |
| Requires changing the frozen protocol? | No | No | No |

**Recommendation**: **Option A** — there is no identified scientific
reason to choose the legacy path over the already-tested richer one for
new work; Option B would be a pure regression. This is a low-stakes
technical-implementation recommendation, not a methodology change, but is
still listed as researcher-approval-required because it shapes what the
main benchmark can and cannot measure.

### Decision (d) — Main benchmark's repetition policy

**Original question** (§10d): "How many of the roughly 5,000 scenarios get
how many repetitions each, a scenarios-vs-repetitions trade-off not yet
pre-registered anywhere."

**Why it matters**: this is a statistical-power and compute-budget
trade-off that must be pre-registered *before* execution to avoid the
exact post-hoc-threshold-picking problem the information-sufficiency
stratification (Task 5B) was designed to avoid for a different parameter.
`docs/paper_revision/stage_i/statistical_analysis_plan.md`'s
`repeat_variability_summary` already assumes *some* repeated-run structure
exists to summarize — it does not itself fix what that structure is.

**Affected**: `src/evaluation/statistics.py`'s `scenario_level_summary`/
`repeat_variability_summary` (consumers, not definers, of the policy);
the eventual benchmark runner's scenario-selection logic (not yet
written); compute/time budget for the main run.

**Already implemented**: the dev-round precedent (5 repetitions × 8
examples = 40 calls) and the statistical machinery to summarize repeated
runs once they exist. Nothing about the *main benchmark's* repetition
count has been fixed anywhere.

**Remaining incomplete**: no pre-registered number for the main benchmark.

**Historical or future?** Future only.

**Dependencies**: independent of (a)/(b)/(c); must be resolved before
Task 14 §8's benchmark-execution-contract prerequisite 7 is satisfied, and
before statistical analysis of the main run can honestly report confidence
intervals (CIs for a single-repetition design mean something different
than for a 5-repetition one).

| | Option A — Single pass over all ~5,000 scenarios (no repetition), temperature already fixed at 0.0 | Option B — Repeated runs (e.g. 3–5×) over a stratified subset, matching the dev-round's own 5-repetition precedent | Option C — Defer to a pilot-scale run first, then decide based on observed repeat-run variance |
|---|---|---|---|
| Scientific advantages | Maximizes scenario coverage per unit compute; simplest to analyze; defensible given temperature=0.0 already removes most sampling variance | Captures any residual non-determinism (backend/runtime variance) the dev rounds revealed is non-zero even at temperature 0.0 (e.g. `done_reason`/timing variance already recorded in `model_call`); lets `repeat_variability_summary` actually run on main-benchmark data, not just dev-round data | Evidence-based: lets the actual, measured variance (not an assumption) decide the trade-off |
| Scientific limitations | If temperature=0.0 does not fully eliminate variance (plausible, given backend-level nondeterminism is already visible in the existing runtime metadata), single-pass CIs would understate true uncertainty | Costs compute proportional to the repetition count, reducing total scenario coverage unless the subset is also reduced | Adds a sequencing step and a second pre-registration decision before the main run, delaying execution further |
| Implementation effort | Low | Low-medium (runner needs a repetition loop, already demonstrated by `prompt_dev_round.py`) | Medium — requires defining the pilot's own scope and a second decision point |
| Reproducibility impact | High — single deterministic record per scenario is simplest to reproduce exactly | High — `persist_record` already guarantees no overwrite; reproducibility unaffected either way | Adds one more artifact (the pilot) to keep track of |
| Benchmark-validity impact | Valid but statistically thinner per-scenario uncertainty estimate | Valid and more statistically defensible per scenario, at the cost of fewer distinct scenarios covered within a fixed budget | Depends on what the pilot shows |
| Manuscript-claims impact | Must not claim per-scenario stability was measured if it wasn't | Supports a stronger methods-section claim about measured model-output stability | Strongest evidentiary basis, if time permits |
| Requires changing the frozen protocol? | No — the statistical plan already supports either | No | No |

**Recommendation**: **Option C**, if time/compute budget allows a small
pilot; **Option A** otherwise, since temperature is already fixed at 0.0
and no existing measurement shows the dev-round's observed timing/metadata
variance translates into decision-level instability. This is a new
recommendation, not an existing approved decision, and requires explicit
researcher approval — it has direct consequences for the statistical
analysis plan's effective sample size.

### Decision (e) — The suitability-violation threshold (0.5)

**Original question** (§10e): "Whether the suitability-violation threshold
(0.5) should be externally validated, kept as the implementation's own
documented midpoint-choice, or something in between."

**Why it matters**: this threshold determines what counts as a D3
suitability violation for PERSONALIZED/PERSONALIZED_LITE/FULL_COPILOT.
It is currently a defensible but self-declared choice, not derived from
any external specification — the D3 spec document says so itself.

**Affected**: `src/evaluation/personalization.py`'s
`SUITABILITY_VIOLATION_THRESHOLD = 0.5`; `docs/paper_revision/stage_i/
d3_personalization_spec.md`; D3's reported violation rate for any future
benchmark run.

**Already implemented**: the threshold is implemented, documented, and
explicitly self-flagged as a judgment call in the spec's own text
(quoted in Task 14 §4: "the one point in this task genuinely requiring a
judgment call beyond what the repository already states; it is reported,
not hidden").

**Remaining incomplete**: no external validation of 0.5 against any
financial-domain standard or expert input exists.

**Historical or future?** Future only — D3 has never been computed on an
executed benchmark scenario (Task 14 §4), so no historical number is
affected either way.

**Dependencies**: independent of (a)–(d); could be resolved at any time
before the first D3 number is reported.

| | Option A — Keep 0.5 (the scale's documented midpoint), disclosed as a self-declared choice | Option B — Seek expert input on an appropriate threshold before the main benchmark | Option C — Defer: report D3 results at multiple thresholds (e.g. sensitivity curve) rather than committing to one |
|---|---|---|---|
| Scientific advantages | No implementation work; already disclosed honestly | Would ground the threshold in domain expertise rather than a scale midpoint | Avoids over-committing to an arbitrary point; shows robustness (or lack of it) across thresholds |
| Scientific limitations | A midpoint-of-scale choice has no inherent claim to being the financially "correct" violation boundary | No expert channel currently exists for this specific, narrow question — would need its own small outreach effort, distinct from the broader five-constant expert-review question in (h) | Multiple-threshold reporting adds complexity to the main results section and is a form of post-hoc flexibility if not pre-registered carefully |
| Implementation effort | None | Low-medium (one targeted expert conversation, not a full review) | Low (the suitability score is already continuous; reporting at several cutoffs is a reporting-layer change only) |
| Reproducibility impact | None | None, once resolved | None |
| Benchmark-validity impact | Acceptable if disclosed, per the spec's own existing framing | Strongest, if achievable before the benchmark | Arguably the most scientifically conservative of the three |
| Manuscript-claims impact | Must state the threshold is a documented implementation choice, not a validated standard | Could claim light domain grounding if pursued | Avoids a single-point claim entirely |
| Requires changing the frozen protocol? | No | No (an input to an existing, unchanged formula) | Minor reporting-layer addition, not a metric-definition change |

**Recommendation**: **Option A** for the near term (no action required,
already honestly disclosed), with **Option C** as a low-cost addition at
reporting time if the researcher wants more robustness without pursuing
expert input specifically for this one threshold. Option B could be
folded into decision (h)'s broader expert-review effort rather than
pursued separately. This is a new recommendation; the existing approved
fact is only that 0.5 is implemented and self-disclosed as a choice — the
two options for what to do about it are both this task's suggestions, not
prior approved decisions. **Requires researcher approval** only if B or a
protocol-level C is pursued; A requires no action at all.

### Decision (f) — Whether PERSONALIZED should gain a D2 mechanism

**Original question** (§10f): "Whether PERSONALIZED should gain a D2
mechanism — it currently has an audit record but is scored by neither
`faithfulness.py`... nor `free_text_faithfulness.py`... This is a real
coverage gap identified fresh by [Task 14], not previously written down."

**Why it matters**: PERSONALIZED is the only one of the five
configurations with zero D2 coverage despite having structured data
(`CopilotAuditRecord`) available to check against. This is a genuine,
newly-identified gap, not a previously-accepted design decision — it was
not chosen deliberately by any prior task; it is a side effect of
`_engine.py` only calling `explain()` for FULL_COPILOT.

**Affected**: `src/agents/_engine.py` (`explanation = explain(record) if
configuration == FULL_COPILOT else None`); `src/evaluation/faithfulness.py`
(would need to accept PERSONALIZED, or a new module would be needed);
`docs/evaluation_protocol.md`'s D2 eligibility note ("at present
FULL_COPILOT").

**Already implemented**: nothing toward closing this gap — it was only
just identified (Task 14 §3), not scoped or designed.

**Remaining incomplete**: everything — no design, no spec, no code.

**Historical or future?** Future only — no PERSONALIZED data has ever
been executed on a benchmark.

**Dependencies**: independent of (a)–(e); would need its own scoping task
(a "Task 15-adjacent" item) before any code is written, consistent with
how Task 12 scoped D1/D2/D4 closure before implementing it.

| | Option A — Extend `explain()`/`faithfulness.py` to also cover PERSONALIZED | Option B — Leave PERSONALIZED's D2 gap as a disclosed limitation | Option C — Defer: scope this properly as its own task before deciding |
|---|---|---|---|
| Scientific advantages | Closes the only configuration with zero D2 coverage despite having the data to support it | No implementation risk; matches the existing, already-careful "don't manufacture a score" discipline from Tasks 2/4/12 | Avoids a rushed design decision inside a decision-register task |
| Scientific limitations | `_engine.py`'s choice to skip `explain()` for PERSONALIZED may be deliberate for a reason not yet investigated (e.g., PERSONALIZED's `_summary(record)` may be intentionally unstructured) — this needs investigation, not assumption, before implementing | PERSONALIZED remains the one configuration where a real, available audit record goes unchecked — a known and avoidable gap left unaddressed | Delays closing a real gap by at least one more task cycle |
| Implementation effort | Unknown until scoped — likely non-trivial (touches `_engine.py`, a shared module across PERSONALIZED and FULL_COPILOT) | None | Low (just the scoping work) |
| Reproducibility impact | None, if implemented correctly and tested like Task 12's additions | None | None |
| Benchmark-validity impact | Expands valid D2 claims for PERSONALIZED | No change (current state) | No change until resolved |
| Manuscript-claims impact | Could add a defensible D2 claim for PERSONALIZED | Must keep stating PERSONALIZED has no D2 coverage | Unchanged until resolved |
| Requires changing the frozen protocol? | Yes — would add PERSONALIZED to D2's eligibility list, a documented protocol change | No | No, not yet |

**Recommendation**: **Option C** — this gap was identified, not designed;
given this session's established discipline (Task 12's own "do not
manufacture a score" principle), the right next step is a scoped
investigation of *why* `_engine.py` excludes PERSONALIZED from
`explain()` before deciding whether to extend it, exactly the same
pattern Task 12 followed for D1/D2/D4 before implementing anything. **Not
a decision this register makes** — it is explicitly new information, not
an existing approved decision, and the recommendation is to investigate
before choosing A or B.

### Decision (g) — The "not a clean ablation" manuscript sentence

**Original question** (§10g): "Whether to add the literal 'not a clean
isolated-feature ablation' sentence to the manuscript — the underlying
fact is already established and uncontested; only the explicit sentence
is missing."

**Why it matters**: without this explicit framing, a reader could
mistakenly interpret the five-configuration comparison as isolating one
capability at a time, when in fact BASELINE/RAG differ from
PERSONALIZED/PERSONALIZED_LITE/FULL_COPILOT in profile access, retrieval
role, hard constraints, and mechanism simultaneously (Task 14 §3/§6).

**Affected**: `paper/draft/sections/09_evaluation.tex` and/or
`12_limitations.tex` (prose only — no table or metric changes).

**Already implemented**: the underlying fact is fully established and
quantified (Task 5B's information-asymmetry work, Task 14 §6); only the
exact sentence is missing from the manuscript text.

**Remaining incomplete**: the sentence itself.

**Historical or future?** Neither, strictly — it's a clarity addition to
existing, already-accurate prose; it does not change any historical or
future result's computation.

**Dependencies**: none — can be resolved independently of every other item
here, at any time, including before (a)/(b) are decided.

| | Option A — Add the sentence to `09_evaluation.tex`'s or `12_limitations.tex`'s prose | Option B — Leave as-is; rely on the existing, less explicit framing already present | Option C — (not applicable; there is no meaningful "defer" for a one-sentence, zero-dependency, zero-risk addition) |
|---|---|---|---|
| Scientific advantages | Removes a plausible reader misinterpretation at essentially zero cost | None beyond "no edit needed" | — |
| Scientific limitations | None identified | A careful reader might still misread the five-way comparison as a clean ablation without the explicit caveat | — |
| Implementation effort | Minimal — one sentence | None | — |
| Reproducibility impact | None | None | — |
| Benchmark-validity impact | None (clarifies interpretation, doesn't change validity) | None | — |
| Manuscript-claims impact | Strictly improves accuracy of self-description | Unchanged (already accurate, just less explicit) | — |
| Requires changing the frozen protocol? | No — manuscript prose, not protocol | No | — |

**Recommendation**: **Option A**. This is the lowest-risk item in the
entire register — a wording addition with no dependencies and no
downside identified. **Still requires explicit researcher approval**
before any manuscript file is edited, per this task's own restriction
("Do not... change the manuscript") — this register proposes the edit, it
does not make it.

### Decision (h) — Five reference-policy constants without external justification

**Original question** (§10h): "Five reference-policy constants without
external justification — whether/how to pursue expert review before or
alongside the main benchmark, or disclose them as a permanent limitation
instead."

**Why it matters**: these five constants (20% healthy-savings-rate, 25%
APR high-interest cutoff, flat 3/6/9-month emergency-fund tiers, the
risk-tolerance→equity-% mapping, 4/7/10% nominal retirement-return
assumptions — Task 6 §5, Task 14 §7) underlie the oracle's own
correctness, which every D1 "reference agreement" number is measured
against. Unvalidated constants mean "agreement with the oracle" is not
the same claim as "financially correct."

**Affected**: `src/decision_engine/candidate_evaluator.py` (the oracle);
every D1 reference-agreement number past, present, and future;
`12_limitations.tex` (already partially discloses this, per Task 14 §7's
"checked and found consistent" finding).

**Already implemented**: the five constants are named, located, and their
sensitivity has been measured where tractable (e.g., the literacy
adjustment's 6.9%/23.4% sensitivity, Task 14 §7). No expert has been
contacted for any of them (Task 6 §6, verbatim: "No expert review has
occurred. No expert has been contacted.").

**Remaining incomplete**: all external validation.

**Historical or future?** Both — it affects the interpretation of the
already-existing historical BASELINE pilot's reference-agreement numbers
retroactively (not their computation, which is unchanged, but their
correct interpretation), and every future configuration's numbers too.

**Dependencies**: independent of (a)–(g); does not block any of them, but
its resolution timeline (before vs. after the main benchmark) interacts
with how confidently the benchmark's results can be interpreted once
published.

| | Option A — Pursue expert review before the main benchmark | Option B — Pursue expert review in parallel with (or after) the main benchmark, reporting it as a planned follow-up | Option C — Disclose as a permanent limitation, pursue no expert review |
|---|---|---|---|
| Scientific advantages | Strongest: benchmark results would be interpretable against a validated reference policy from the start | Does not block benchmark timeline; still eventually strengthens interpretation | Zero delay, zero external-coordination risk |
| Scientific limitations | Requires external coordination (an expert's time) that is outside this project's direct control and could delay the main benchmark indefinitely | Results published before validation completes would still need the "reference agreement ≠ financial correctness" caveat for that period | Permanently leaves this as an acknowledged weakness, which several reviewers/readers may consider significant for a decision-support system |
| Implementation effort | Medium-high (external outreach, not code) | Medium-high, same effort, different sequencing | None |
| Reproducibility impact | None | None | None |
| Benchmark-validity impact | Highest once complete | Same ceiling, delayed | Unchanged (current state) |
| Manuscript-claims impact | Could eventually claim external validation occurred | Could describe validation as "in progress" / "planned," never as complete prematurely | Must keep stating no expert review occurred, indefinitely |
| Requires changing the frozen protocol? | No | No | No |

**Recommendation**: **Option B** — matches `recommended_execution_roadmap.md`'s
own Phase 9 placement of external/expert validation as independent of,
and not a dependency of, benchmark execution (Task 14's five-config-matrix
fork confirmed this framing already exists in that document). This avoids
indefinitely blocking the benchmark on external coordination while still
treating the validation as a real, tracked commitment rather than a
permanent shrug. **Requires explicit researcher approval** — this is a
genuinely new recommendation about sequencing, not an existing approved
decision; Task 6 only established *that* no review has occurred, not
*when* one should.

## 4. Dependency map and decision order

```
(a) model/prompt choice
   └── (b) production-config wiring  [strictly depends on (a)]
          └── (c) persistence path   [must be settled before the runner is written,
                                        independent of (a)/(b)'s *value* but must not
                                        be decided by default/omission]
                 └── (d) repetition policy [independent of (a)-(c), but must be
                                              pre-registered before execution]
                        └── MAIN BENCHMARK EXECUTION
                               └── statistical analysis (needs (d) settled to
                                     interpret CIs correctly)

(e) suitability threshold      -- independent, resolvable any time before first D3 report
(f) PERSONALIZED D2 gap        -- independent, needs its own scoping task first
(g) manuscript ablation sentence -- independent, zero-dependency, lowest risk
(h) expert review sequencing   -- independent, does not block (a)-(d) per Option B
```

**Minimum set required before each milestone**:

- **Production configuration wiring**: (a) only (strictly required); (c)
  should be settled in the same breath, since whoever wires the configs
  is also implicitly choosing which runner script will read them.
- **Five-configuration integration pilot**: (a), (b), (c) — the pilot is
  the first real exercise of whichever persistence path (c) chooses.
- **Main benchmark execution**: (a), (b), (c), (d) — all four; (d) is the
  last one not yet addressed by this register's dependency chain.
- **Statistical analysis** (of main-benchmark results): (d) must be
  settled before analysis begins, or repeat-run variance will be
  interpreted against an un-pre-registered design.
- **Manuscript finalization**: (g) at minimum (zero-cost); (h) should be
  at least sequenced (Option B) before claims about reference-policy
  validity are finalized; (e) and (f) should be resolved or explicitly
  listed as limitations before any D3/PERSONALIZED-D2 claim is made.

(e), (f), (g), (h) do not block (a)–(d) or benchmark execution — they can
be resolved in parallel, at any point before their respective first
reported result.

## 5. Decisions requiring explicit researcher approval

All eight require explicit researcher approval before any corresponding
action is taken — none is authorized by this register. Distinguishing
what is already-settled fact from what is newly recommended here:

| # | Existing approved fact (not changed by this task) | New recommendation (this task, advisory only) |
|---|---|---|
| (a) | 8/8 all-or-nothing bar exists and was missed (6/8); Qwen2.5:3B/7B dev-round results are archived and hashed | Proceed with 7B anyway, disclosed, over 3B or a further search |
| (b) | Production configs currently point at `qwen2.5:3b`/v1; wiring pattern is proven in dev-round directories | Wire immediately once (a) resolves |
| (c) | Both persistence paths exist and are tested; legacy path structurally cannot carry the new D1/D2 fields | Build the eventual runner on `run_record`, not the legacy path |
| (d) | Dev-round precedent is 5 repetitions; temperature is fixed at 0.0; no main-benchmark number is pre-registered | Run a small pilot to measure residual variance before committing to single-pass vs. repeated |
| (e) | 0.5 threshold is implemented and self-disclosed as a judgment call | Keep 0.5, optionally report a sensitivity curve at reporting time |
| (f) | PERSONALIZED has an audit record but no D2 coverage (newly observed fact, Task 14) | Scope *why* before deciding to extend `explain()` to it |
| (g) | The underlying "not a clean ablation" fact is already established (Task 5B) | Add the explicit sentence to the manuscript |
| (h) | No expert review has occurred or been initiated (Task 6) | Sequence it as a parallel/follow-up effort (Option B), not a blocking prerequisite |

## 6. Consequences of deferring each decision

- **(a) deferred**: no production configuration can be meaningfully wired;
  every downstream milestone stalls. This is the single highest-cost
  deferral in the register.
- **(b) deferred** (with (a) resolved): the chosen model/prompt sits
  validated but unused; no benchmark data accrues.
- **(c) deferred**: if a runner is written without this decision made
  explicitly, it will default to whichever path its author happens to
  import first — an accidental, undocumented methodology choice, which is
  worse than any of the three options above being chosen deliberately.
- **(d) deferred**: the benchmark could be run anyway, but its CIs would
  need to be interpreted provisionally, and re-analysis (not re-execution)
  might be needed once a repetition policy is retroactively declared —
  wasteful but not catastrophic, since `persist_record` never overwrites
  and the underlying records would remain valid.
- **(e) deferred**: zero cost — D3 has no reported number yet; the
  threshold can be finalized any time before the first one is.
- **(f) deferred**: PERSONALIZED's D2 gap remains, visibly disclosed; no
  benchmark data is blocked, since PERSONALIZED's D1/D3/D4 coverage is
  unaffected.
- **(g) deferred**: a readability/interpretation risk persists in the
  manuscript at zero functional cost; cheapest possible deferral to leave
  open, but also cheapest to resolve, so deferring it has no upside.
- **(h) deferred** indefinitely (as opposed to sequenced per Option B):
  the reference-policy's financial defensibility remains permanently
  unvalidated — acceptable only if explicitly chosen (Option C) rather
  than left ambiguous.

## 7. Minimum requirements before Task 15

Based on §4's dependency map: **Task 15 should not begin production
configuration wiring, the five-configuration pilot, or main benchmark
execution until decisions (a), (b), and (c) are explicitly resolved by the
researcher.** Decision (d) must be resolved before execution begins (not
necessarily before Task 15 starts, if Task 15's own scope is limited to
wiring/pilot work that precedes execution). Decisions (e)–(h) are not
blocking for Task 15 and may proceed in parallel or be addressed later,
provided they are not silently resolved by omission.

## 8. Updated readiness assessment

**Unchanged: CONDITIONALLY READY.** Per this task's own instruction ("Do
not change the existing CONDITIONALLY READY assessment merely because a
recommendation has been written"), writing recommendations for all eight
items does not itself resolve any of them — the verdict stays
CONDITIONALLY READY until (a)–(d) are actually decided and, where
applicable, acted on. D5 (governance) remains explicitly NOT IMPLEMENTED
— no new evidence in this task establishes otherwise; this register did
not re-verify `src/evaluation/` and relies on Task 14 §4's confirmed
finding. D1–D4 remain implemented-and-tested only; nothing in this task
constitutes or claims empirical benchmark validation for any of them —
no benchmark was run, and none of the eight recommendations above change
that fact.

---

## Researcher decision sheet

A concise, numbered sheet for direct response. Each decision names its
alternatives; none has been acted on.

1. **Benchmark model/prompt.** (A) Qwen2.5:7B-instruct / Prompt v2.2,
   disclosed as not meeting the 8/8 bar [recommended] · (B) Revert to
   Qwen2.5:3B / v1 · (C) Evaluate a further candidate first.

2. **Production config wiring.** (A) Wire immediately once #1 is decided
   [recommended] · (B) Wire only after one more confirmatory dev-round ·
   (C) Defer indefinitely.

3. **Benchmark persistence path.** (A) `run_record` (richer, keeps D1/D2
   RAG/free-text coverage) [recommended] · (B) Legacy
   `run_scenario`/`persist_result` (matches the historical pilot's own
   shape, forecloses two metrics) · (C) Defer until the runner is written.

4. **Repetition policy.** (A) Single pass, no repetition (temperature=0.0
   already fixed) · (B) Repeated runs (3–5×) over a stratified subset,
   matching the dev-round precedent · (C) Small pilot first, then decide
   from measured variance [recommended if budget allows, else (A)].

5. **D3 suitability threshold (0.5).** (A) Keep as-is, self-disclosed
   [recommended] · (B) Pursue targeted expert input on this one value ·
   (C) Report a sensitivity curve across several thresholds instead of
   committing to one.

6. **PERSONALIZED's D2 coverage gap.** (A) Extend `explain()`/
   `faithfulness.py` to cover PERSONALIZED · (B) Leave disclosed as a
   limitation · (C) Scope a dedicated investigation first
   [recommended — not yet an A/B choice].

7. **Manuscript "not a clean ablation" sentence.** (A) Add it to
   `09_evaluation.tex` or `12_limitations.tex` [recommended] · (B) Leave
   the existing, less explicit framing as-is.

8. **Reference-policy expert review (5 unjustified constants).**
   (A) Pursue before the main benchmark · (B) Pursue in parallel with or
   after the benchmark, reported as a tracked follow-up
   [recommended] · (C) Disclose as a permanent limitation, no review
   pursued.

No action has been taken on any of the above. Waiting for explicit
researcher approval before Task 15 begins.

---

## Addendum (Stage I, Task 22) — three further decisions, approved

These are a separate, later batch from the eight above: they close the
three statistical ambiguities Task 21 flagged (not resolved from any
existing approved decision) rather than revisit any of items 1–8. The
researcher approved all three as stated, not as an options menu:

9. **Category-wise (five scenario-category) results.** Descriptive/
   exploratory only. They do not form a second confirmatory family
   alongside P1–P3, and receive no multiple-comparison correction.
10. **D5 decision reproducibility.** Reported with a Wilson 95% CI, as a
    secondary/descriptive metric — not part of the confirmatory family,
    not a between-configuration comparison.
11. **Information-sufficiency stratified analysis test-selection.**
    Within each stratum, reuses the same primary test-selection rules as
    the unstratified comparison (paired binary outcomes: exact McNemar;
    composite metrics: paired bootstrap, 10,000 resamples) — not a new or
    different method. Remains secondary/exploratory, unadjusted, as
    already specified.

Recorded in `docs/paper_revision/revised_manuscript_outline.md` §15
(statistical analysis) and `docs/paper_revision/stage_i/
statistical_analysis_plan.md` (new §10). Supersedes Task 21 §5's "flagged,
not resolved" status for these three items. Decision 7 above ("not a
clean ablation" sentence) is also now acted on — see Task 22's addition to
the manuscript outline §13 — closing that item as (A), not merely
recommended.

## Addendum (Stage I, Task 27) — the Holm correction family is P1 and P2 only

Task 25 found that `bootstrap_metric_over_scenarios` (P3's method) returns
a percentile confidence interval, not a p-value, so P3 cannot literally
enter `holm_correction`, which operates on p-values. Task 26 presented
three options (A: add a bootstrap p-value and restore a 3-member Holm
family; B: formally narrow Holm to {P1, P2}, which the implementation had
already been doing ad hoc since Task 24; C: demote P3 to descriptive-only)
without implementing any of them.

12. **Option B is approved.** The confirmatory Holm correction family
    contains exactly P1 and P2. P3 retains its existing paired bootstrap
    point estimate and 95% CI and is reported alongside P1/P2 as part of
    the confirmatory results, but it is explicitly not Holm-adjusted and
    must never be described as a Holm-adjusted confirmatory finding. No
    new bootstrap hypothesis test was introduced for P3 (Option A is not
    adopted). This was already the implementation's de facto behavior; the
    decision makes it an approved, disclosed protocol choice rather than
    an undocumented implementation detail.

Recorded in `docs/paper_revision/revised_manuscript_outline.md` §15 and
`docs/paper_revision/stage_i/statistical_analysis_plan.md` §§2, 7, 10.
Closes Task 26 §7's one outstanding approval item; nothing else from
Task 26 required approval.

## Integrity record

Git status before this task: 123 pre-existing working-tree changes
(unrelated to this task, preserved). After: unchanged at 123 (this task's
only output, `task14b_researcher_decision_register.md`, lives inside the
already-untracked `docs/paper_revision/stage_i/` directory, so it does not
add a new top-level status line). Integrity manifests, verified both
before and after this task: `historical_frozen.sha256` 168/168,
`stage_ad_and_support.sha256` 65/65 — both unchanged, since this task
touched no manifest-covered file. No code, prompt, oracle, dataset,
configuration, statistical-plan, or manuscript file was modified. The
Task 14 report itself was not modified or rewritten.
