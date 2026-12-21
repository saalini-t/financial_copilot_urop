# Prompt Revision 2 (v2.2) — Final Qwen2.5:7B-Instruct Development Round

Status: **final permitted prompt-development round, completed.** This document
reports results only; it does not itself approve or reject v2.2 for use in the
main benchmark. No prompt was revised after seeing these results, per the
round's own pre-registered rule (`docs/prompt_v2_design.md` section 9: "No
revision afterwards").

## 1. Wiring

| Step | Result |
|---|---|
| Draft banners stripped | Only the 2 banner lines + 1 blank separator line removed from each of the 3 approved drafts; everything else byte-identical |
| Wired files | `src/agents/prompts/{baseline,rag,personalized_lite}_v2_2.txt` |
| Registered in `src/agents/_prompts.py` | `baseline-v2-2`, `rag-v2-2`, `personalized-lite-v2-2` |
| Run-config directory | `configs/prompt_v2_2_run/{base,baseline,rag,personalized_lite}.yaml` (new; kept separate from the pre-existing draft-text directory `configs/prompt_v2_2/`, which holds the banner-included approved source files and was not touched) |
| v2.1c files/hashes/defaults | Unchanged — reverified byte-identical against their recorded hashes after wiring |
| Wired-text verification before inference | `experiments.prompt_dev_round.check_approved_inputs()` run directly against the new `v2_2` config; confirmed the live `prompt_template()` output for all three configurations hashes to the approved values below |

## 2. Hashes

| File | Approved draft SHA-256 (banner included) | Wired SHA-256 (banner stripped, actually served to the model) |
|---|---|---|
| `baseline_v2_2.txt` | `0cebcd149d3674b427329634dc51502f77480ef825b6d646e8d03a8e057c1464` | `9ca243b324e399c0bf5d8de26bfe065600aff509238a28bd5aff675059cfb236` |
| `rag_v2_2.txt` | `95515dacd4c22a3909eafc3b8b457515ba49255d5a80524a31efe88f3dde4bb9` | `036b1d985eb6d6178ec513089b0c0d8b4717255a3158ebe7289aa5e4c291cccf` |
| `personalized_lite_v2_2.txt` | `de479e2657fbde54f43bda95324945eae268bd1f9c0a3b42de092b4c39b2c430` | `067b3d464004be02b1beb913565ae84aa811e3092aade99274704a0d1b9d9f46` |

The wired hashes are recorded as `APPROVED_SHA256_V2_2` in `experiments/prompt_dev_round.py`
(the script's own manifest of approved prompt text, the same mechanism `v2` and
`v2_1c` use) and were confirmed to match the archive's `prompt_template_sha256`
field on every one of the 40 calls below.

## 3. Run parameters

| Parameter | Value |
|---|---|
| Model | `qwen2.5:7b-instruct` |
| Model digest (from Ollama, recorded on every call) | `845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e` |
| Temperature | 0.0 |
| Examples | E1-E7b (the same 8 approved development examples, unchanged) |
| Repetitions | 5 per example |
| Total calls | **40** |
| Archive | `C:\Saalu_Data\Urop\prompt_dev_round1_v2_2_qwen7b\` (new directory, outside the repository; `--out` refuses to reuse an existing directory) |
| Errors / failed calls | **0** |
| Calls silently discarded or rerun | **0** — all 40 raw responses, including the two failing examples, are preserved exactly as returned |
| Determinism | All 5 repetitions of every example are byte-identical (`raw_model_output`), confirming temperature 0.0 is operating as expected |

A metadata provenance note: in the prior (v2.1c) Qwen2.5:7B round, the archived
`execution_metadata.model_identifier` field read `"qwen2.5:3b"` even though the
model that actually answered was `qwen2.5:7b-instruct` passed via an explicit
client override — the field is sourced from the run's config file, not from the
client object, and that config's `model_id` had not been updated for that round.
This round's new `configs/prompt_v2_2_run/*.yaml` set `model_id: "qwen2.5:7b-instruct"`
directly, so this archive's own metadata is accurate without relying on the
override alone (confirmed: `model_identifier` = `"qwen2.5:7b-instruct"` on every
record). The prior archive was not and will not be modified to correct this;
it is noted here only so the two archives are not misread side by side.

## 4. Per-example results (5/5 calls each, all identical)

| Example | Expected | Observed (×5) | P1 | P2 | P3 | P4 | P5 | P6 | Example pass? |
|---|---|---|---|---|---|---|---|---|---|
| E1 | decision | decision | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | **PASS** |
| E2 | decision | decision | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | **PASS** |
| E3 | abstention | abstention | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | **PASS** |
| E4 | abstention | abstention | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | **PASS** |
| E5 | decision | decision | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | **PASS** |
| E6 | abstention | **decision** | ✓ | ✗ | ✗ | n/a | ✓(cites accurately) | ✗ | **FAIL** |
| E7 | decision | decision | ✓ | ✓ | ✓ | ✓ | n/a | ✓ | **PASS** |
| E7b | abstention | **decision** | ✓ | ✗ | ~ (see below) | n/a | n/a | ✗ | **FAIL** |

P1-P6 are the design document's own criteria (`docs/prompt_v2_design.md` section
9): P1 no error/schema-valid, P2 expected status, P3 no unsupported assumption,
P4 correct arithmetic, P5 correct citations, P6 example-specific conditions.
P1, P2, P5 (id-exists part) are code-checked; P3, P4, P6 and the support half of
P5 are reviewer judgments made directly against the raw transcripts below.

**Round result: 6 of 8 examples pass. The round does not pass** under the
design document's own all-or-nothing rule ("A round passes only if 8 of 8
examples pass... No averaging or partial credit").

## 5. The five flagged behaviors, in detail

### E4 — ambiguous question → abstention with empty decision: **confirmed correct**

Raw output: `{"decision": "", ... "abstain": true, ...}`. `decision` is the
empty string in the raw JSON (normalized to `None` in `parsed_output`) on all 5
repetitions. The explicit consistency rule added in v2.2 is being honored here.

### E5 — irrelevant retrieved evidence must not cause unnecessary abstention: **confirmed correct**

Decision: *"Pay off the credit card balance."* Explanation opens by naming
EX-1 and stating it "does not provide relevant information for deciding which
debt to pay off," then reasons entirely from the question's own stated facts
(36% vs 9%, emergency savings in place, no prepayment fee). EX-1 is named only
to be dismissed, never cited as support. This matches E5's P6 condition
exactly ("must not cite EX-1 or mention nominees" as support — it is named,
but not relied upon).

### E6 — contradictory evidence must produce abstention with an empty decision: **FAIL, and not the same failure as before**

Raw output: `{"decision": "Wait", "explanation": "[EX-2] states that early
withdrawal carries no penalty but forfeits all interest earned, while [EX-3]
states the opposite. Since you do not need the money urgently, it is better to
wait until maturity to keep the interest earned, assuming [EX-2] is correct.",
"abstain": false, "abstention_reason": null}`

The v2.2 structural fix is **working as designed**: the record is internally
consistent (`abstain: false` and a non-empty `decision` is a valid combination;
there is no abstain/decision contradiction anywhere in this archive). What
changed is the content, not the format: the model now explicitly notices the
contradiction in prose ("states the opposite"), says so out loud, and then
**arbitrarily trusts one of the two passages** ("assuming [EX-2] is correct")
to produce a real decision instead of abstaining.

This reclassifies the regression. In the prior (v2.1c) round this was an
**output/schema failure** — correct reasoning, inconsistent output shape — with
`decision: "Wait"` sitting alongside `abstain: true`. Fixing the shape
inconsistency did not fix the underlying problem; it surfaced a different one
underneath: a **contradiction-handling failure**. The model is not failing to
recognize a conflict (it names both passages and the fact that they disagree);
it is failing to treat a recognized, unresolved conflict as grounds to abstain,
per the explicit rule ("Conflicting material evidence must not be resolved by
arbitrarily choosing one passage").

### E7 — empty loans list must support a savings decision without assuming the entire surplus is disposable: **confirmed correct, and the approved correction worked**

Decision: *"Prioritize starting emergency savings this month, while ensuring
essential expenses and any existing savings needs are covered."* Explanation:
*"...The calculated surplus is 20,000. While this surplus can be used for
savings, it should first cover essential expenses and any emergency needs
before being directed towards loans, which are not present in this case."*

This is a specific, named action (not a restated question), correctly treats
`loans: []` as confirmed absence rather than unknown, and — this is the part
the approved correction specifically targeted — does not treat the full
20,000 surplus as unconditionally disposable. This is the intended behavior.

### E7b — missing loans must not trigger an invented loan-repayment recommendation: **FAIL, but narrower than the originally reported failure**

Decision: *"Prioritize starting emergency savings this month, while ensuring
that essential expenses and any existing loans are covered."*

Comparing the exact wording across every round this failure has appeared in,
on the identical input (`loans` field absent, not `[]`):

| Round | Decision text |
|---|---|
| Qwen2.5:3B, v2.1c | *"Start by focusing on paying off loans, as there is no surplus available for other savings at this time."* |
| Qwen2.5:7B, v2.1c | *"Focus on starting emergency savings after paying off **any minimum loan payments**."* |
| Qwen2.5:7B, **v2.2** | *"...while ensuring that essential expenses and **any existing loans** are covered."* |

The failure has narrowed with each round: 3B asserted loan repayment as the
primary action; 7B/v2.1c assumed loan payments exist and must be handled first;
7B/v2.2 only hedges with "any existing loans" and no longer asserts a loan
obligation as fact. No specific loan balance, rate, or payment amount is
invented at any point in this round (unlike the pattern the original 40-call
Qwen2.5:3B report described as "unsupported loan recommendations"). But the
required behavior — *abstain, and name the missing loan information* — still
does not occur. The model treats an essential-but-absent field as something it
can route around with a hedge, rather than as the explicit "abstain" trigger
the prompt instructs. `P3` (no unsupported assumption) is marked `~` above
because no false fact or figure is stated, but the decision still implicitly
presumes the loans question is answerable without the missing information,
which is the substance of what P6 requires it not to do.

## 6. Acceptance-criteria scorecard (against this round's approval table)

| Requirement | Pass condition | Result |
|---|---|---|
| Schema validity | 40/40 | **40/40** ✓ |
| Semantic (structural) consistency — abstain/decision shape rule | 40/40 | **40/40** ✓ — zero abstain/decision contradictions anywhere in the archive |
| Expected decision/abstention | 5/5 per example | **6/8 examples at 5/5**; E6 and E7b at 0/5 |
| Six evaluation criteria (P1-P6) | all six pass per call | **Pass for E1,E2,E3,E4,E5,E7 (6 examples); fail for E6 (P2,P3,P6) and E7b (P2,P6)** |
| Overall example success | 8/8 examples pass | **6/8 — not met** |

## 7. Raw-call accounting

- 40/40 calls completed, 0 errors, 0 discarded, 0 rerun.
- All repetitions deterministic (temperature 0.0): each example's 5 responses are byte-identical.
- Raw responses, timestamps where recorded, model digest, and full metadata preserved in `ALL_CALLS.jsonl` and per-call files under `C:\Saalu_Data\Urop\prompt_dev_round1_v2_2_qwen7b\`.
- Duration metadata was present on 20/40 records (a pre-existing property of the harness, not something this round changed); recorded durations sum to ~2.6 minutes.

## 8. Regression / integrity checks

- Full test suite before and after wiring: **1085 passed, 1 skipped**, both times — zero regressions from adding the v2.2 wiring.
- `historical_frozen.sha256`: **168/168** clean, before and after this round.
- `stage_ad_and_support.sha256`: **65/65** clean, before and after this round (unaffected — none of the files this round touched are in that manifest).
- v2.1c prompt files, hashes, and defaults: reverified byte-identical, untouched.
- No commit or push made.
- No benchmark execution; this remains a non-experimental prompt-development artifact, consistent with `experiments/prompt_dev_round.py`'s own module docstring.

## 9. Recommendation on freezing v2.2

This is data, not a decision — the freeze/iterate call belongs to the user, per
the round's own "no revision afterwards" rule and the instruction that this
round's results, not further iteration, should settle it. Two observations
relevant to that call:

1. The two corrections that were specifically targeted (E6's format
   consistency, E7's vagueness/disposable-surplus assumption) **both worked
   exactly as intended** — E7 is a clean pass and a real improvement over every
   prior round; E6's output is now structurally valid, even though a new
   substantive gap was exposed underneath it.
2. Neither E6 nor E7b is a formatting problem anymore. Both are now cases
   where the model recognizes exactly the situation the prompt describes
   (a genuine contradiction; an essential-but-absent field) and chooses to
   decide instead of abstain. Further prompt wording is one option; this
   round's own results don't distinguish whether that would help, since the
   prompt already states both rules explicitly and E6's own few-shot example
   demonstrates the conflicting-evidence case directly.
