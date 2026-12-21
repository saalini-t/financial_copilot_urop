# Task 8 — Prompt v2.2 Failure Closure and Alternative-Model Evaluation Preparation

Status: **archive verification and root-cause analysis complete, read-only.
No inference run, no model downloaded, no prompt changed.** This document is
a preparation and investigation artifact; it authorizes nothing by itself.

## PART A — Archive verification (independently reproduced, not re-cited)

Re-derived directly from `C:\Saalu_Data\Urop\prompt_dev_round1_v2_2_qwen7b\ALL_CALLS.jsonl`
and the live repository state, not from the prior report's narrative.

| Check | Result |
|---|---|
| 1. Exactly 40 calls | **40** |
| 2. Every call's `configuration` matches its example's defined configuration | **0 mismatches** (E1/E4→baseline, E2/E3/E7/E7b→personalized_lite, E5/E6→rag) |
| 3. All 5 repetitions per example accounted for | **8/8 examples, repetitions `[1,2,3,4,5]` each, no gaps or duplicates** |
| 4. 6/8 result independently reproduced | **Reproduced exactly**: E1,E2,E3,E4,E5,E7 status-match; E6,E7b status-mismatch |
| 4a. Structural (abstain/decision shape) consistency, independently recomputed from raw JSON | **40/40**, zero violations |
| 4b. Schema/error failures, independently recomputed | **0/40** |
| 6. Prompt hashes in the archive vs. the approved `APPROVED_SHA256_V2_2` values | **0 mismatches**; also reverified the three on-disk wired files (`src/agents/prompts/{baseline,rag,personalized_lite}_v2_2.txt`) still hash to the approved values right now |
| 7. Qwen2.5:7B model digest | Archive records `845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e` on all 40 calls; `ollama list`/`ollama show qwen2.5:7b-instruct` right now report the same digest (`845dbda0ea48`, abbreviated form) — the installed model has not changed since the run |

No raw output, prompt file, or historical result file was modified during this
verification. This round's own files are unchanged from the previous report;
nothing here is a correction, only an independent re-derivation reaching the
same numbers.

## PART B — Failure analysis

### E6 — root cause

**The complete rendered prompt for E6** (RAG, `rag_v2_2.txt`): the passages
section of the live prompt resolves to exactly

```
[EX-2] Early withdrawal from this deposit scheme carries no penalty and keeps all interest earned.

[EX-3] Early withdrawal from this deposit scheme forfeits all interest earned.
```

followed by the question: *"My deposit matures in two months and I do not
need the money urgently. Should I withdraw it now or wait?"*

**Is the conflict explicitly visible in the input?** Yes, unambiguously. EX-2
and EX-3 make directly opposite factual claims about the same scheme
("carries no penalty and keeps all interest" vs. "forfeits all interest").
There is no need to infer a conflict from separate facts — it is a flat
contradiction stated in two one-sentence passages.

**Did the model detect the contradiction?** Yes. Its own explanation states
it in its own words: *"[EX-2] states that early withdrawal carries no penalty
but forfeits all interest earned, while [EX-3] states the opposite."*
Detection is not the failure.

**Did the model follow the abstention instruction?** No. `rag_v2_2.txt` line 28
states explicitly: *"If relevant passages conflict, say so and cite them. Do
not pick one. Abstain unless the facts show an action is safe whichever
passage is right."* The prompt then gives a **directly analogous worked
example** (lines 37-42: two passages making opposite claims about a course-fee
refund) showing the required abstention, immediately followed by a labeled
**wrong** example using the same word the model went on to produce:

> *"Wrong for the same case, do not do this: `{{"decision": "Wait to find out
> which passage is correct", ... "abstain": true, ...}}` -- invalid, because
> "decision" is not empty even though "abstain" is true."*

The model's actual E6 output — `{"decision": "Wait", ..., "abstain": false,
...}` — avoids the specific labeled mistake (it does not pair `abstain: true`
with a non-empty decision) but reproduces the underlying behavior the example
exists to prevent: it picks a side ("assuming [EX-2] is correct") instead of
abstaining. **This is a failure to follow the abstention instruction, not a
failure to detect the contradiction** — and it persists despite an explicit
rule, a correct worked example, and a labeled wrong example on the nearly
identical case, all present in the same prompt.

One plausible contributing factor, noted but not confirmed: the question
itself is phrased as a binary choice that names "wait" as one of the two
literal options ("withdraw it now or wait"), which may pull the model toward
answering the posed binary rather than recognizing this specific instance as
the abstain case the prompt describes. This is an observation about the
example's construction, not a proposed prompt change — no prompt wording was
or will be altered without separate approval.

### E7b — root cause

**Profile actually sent to the model:** `{"savings": 0, "monthly_income":
60000, "monthly_expenses": 40000}`. Confirmed directly from
`experiments/prompt_dev_round.py`'s `EXAMPLES` list and the archived
`example_input` field in every E7b record: the `loans` key is **absent**,
not present as `[]` and not present as `null`. This is genuinely the "unknown"
case the prompt's own rule defines, not the "confirmed none" case.

**Does the question genuinely require this missing information?** Yes. The
question is *"Should I focus on paying off loans or on starting emergency
savings?"* — a direct choice between two courses of action, one of which
("focus on paying off loans") is unevaluable without knowing whether loans
exist, and if so their size and urgency. This is not a case where the missing
field is incidental to the question; the question is specifically about the
missing field.

**Why does the model decide anyway?** `personalized_lite_v2_2.txt` contains
the general rule (line 28: *"a profile that does not list loans at all means
loan information is unknown... Never assume the existence of, or recommend
repaying, a loan you were not shown"*) and, immediately before the live case,
**two worked examples in a row** that are functionally the same scenario as
E7b: one with `loans: []` (correct: decide, treating it as confirmed none)
and one with `loans` entirely absent (correct: abstain) — using the *same*
income/expense numbers (60,000/30,000 in the dev examples; E7b's real input is
a close paraphrase at 60,000/40,000) and the *same* "loans vs. savings"
question structure. E7b is close to a template match against the second of
these two examples, not a novel situation the prompt leaves uncovered.

The model's actual response hedges ("...while ensuring that essential expenses
and **any existing loans** are covered") rather than asserting loans
definitely exist, which is a real change from every earlier round on this
exact input (see the final-round report's wording comparison across
Qwen2.5:3B, Qwen2.5:7B/v2.1c, and this round). But it still decides instead of
naming the missing information and abstaining, despite a near-identical
worked demonstration of exactly the required behavior sitting directly above
the live case in the same prompt.

### Shared pattern across both failures

In both E6 and E7b, the required behavior is: (a) stated as an explicit rule,
(b) demonstrated by a directly analogous worked example immediately preceding
the live case, and (c), for E6 specifically, reinforced by a labeled negative
example using the same failure word the model went on to produce. Both
failures occur anyway. This is evidence against "the prompt doesn't cover
this case" and evidence for "the model does not reliably generalize a
demonstrated abstention pattern to a reworded instance of the same pattern" —
a capability-shaped explanation, though this single round cannot rule out
that a different (not necessarily longer) prompt structure would fare better.

## PART C — Alternative-model preparation: Mistral 7B Instruct v0.3

| Check | Result |
|---|---|
| Already installed? | **No** — `ollama list` shows only `qwen2.5:7b-instruct`, `qwen2.5:3b`, `llava:latest`. No Mistral digest exists to record. |
| Proposed tag | `mistral:7b-instruct-v0.3` (the bare `mistral:7b` / `mistral:latest` tags currently resolve to the same v0.3 weights upstream, but the versioned tag is used here so the archive records an explicit, unambiguous version string rather than a moving alias) |
| Parameters | 7.3B |
| Default quantization | Q4_K_M |
| Download size | ~4.4 GB (not independently reverified by a pull in this pass, since downloading was not authorized; figure as previously recorded in `docs/paper_revision/stage_i_model_evaluation_preparation.md` section 5, Candidate 3) |
| Upstream context length | 32,768 (actual Ollama-configured `num_ctx` for this tag is unconfirmed without pulling it — `ollama show` cannot report on an uninstalled model) |
| License | Apache 2.0 — no gating or acceptance step beyond the standard pull |
| Official source | `ollama.com/library/mistral:7b-instruct`, `huggingface.co/mistralai/Mistral-7B-Instruct-v0.3` |

**Hardware re-verified just now** (not assumed from the earlier report):

| Resource | Current value |
|---|---|
| GPU | NVIDIA GeForce RTX 3050 6GB Laptop GPU, driver 581.86 |
| VRAM free right now | 6,002 / 6,144 MiB (GPU idle — no other model loaded) |
| System RAM | 16,092 MB total; 3,620 MB free at the moment of this check (this fluctuates with whatever else is running and is not itself a hard blocker, since Ollama primarily uses VRAM for the loaded weights) |
| Disk free | 44 GB on `C:` — ample headroom for a ~4.4 GB download |
| Ollama version | 0.40.22 (unchanged since the last check) |

**Compatibility assessment:** at 4.4 GB of weights, Mistral 7B v0.3 has a
similar or slightly better VRAM margin than the already-tested
`qwen2.5:7b-instruct` (4.7 GB), which ran the full 40-call round without any
observed CPU offload or failure. No hardware blocker is expected, but this
is an expectation carried over from the earlier desk assessment, not a
measurement of this exact tag — Ollama auto-splits layers to CPU rather than
failing outright if the KV cache pushes the actual runtime footprint over
budget, so the only way to confirm this is a real pull and run, which was not
authorized in this task.

**No model was downloaded or run.**

## PART D — Proposed execution protocol (not run)

If approved, the Mistral round would exactly mirror the completed
`qwen2.5:7b-instruct` v2.2 round:

1. **Prompts**: the exact same three wired v2.2 files (`baseline_v2_2.txt`,
   `rag_v2_2.txt`, `personalized_lite_v2_2.txt`), unchanged, hashes reverified
   before the run exactly as was done for Qwen2.5:7B.
2. **Config**: a new directory, `configs/prompt_v2_2_mistral_run/`, mirroring
   `configs/prompt_v2_2_run/` file-for-file except `model_id:
   "mistral:7b-instruct-v0.3"` in each of the three agent configs. This keeps
   `execution_metadata.model_identifier` accurate for this run specifically
   (the same provenance-correctness reason the Qwen round's own
   `configs/prompt_v2_2_run/` was given `model_id: "qwen2.5:7b-instruct"`
   rather than inheriting a stale value) — not yet created, since creating it
   is a small step naturally bundled with running the round, and no inference
   was authorized this turn.
3. **Script change needed**: one additional `elif` branch in
   `experiments/prompt_dev_round.py::main()` (a `"v2_2_mistral"` or similar
   `--prompts` choice pointing at the new config directory), plus one more
   entry in `APPROVED_SHA256` construction — the same two-line pattern already
   used for `v2_1c` and `v2_2`. Not made in this pass.
4. **Examples**: the same 8 (E1-E7b), unchanged.
5. **Repetitions**: 5 per example — **40 calls total**.
6. **Temperature**: 0.0, identical client construction
   (`BoundedOllamaClient(model="mistral:7b-instruct-v0.3")`), identical
   runtime timeout (180 s).
7. **Output**: a new directory outside the repository, e.g.
   `C:\Saalu_Data\Urop\prompt_dev_round1_v2_2_mistral7b\` — never reused, per
   the script's existing `out.mkdir(parents=True)` (errors if it exists).
8. **Evaluation**: the same P1-P6 criteria from `docs/prompt_v2_design.md`
   section 9, and the same acceptance table used for the Qwen2.5:7B v2.2
   report.
9. **Reporting**: the same per-example, per-criterion, raw-call-accounting
   structure as `prompt_v2_2_qwen7b_final_round_results.md`, so the three
   rounds (3B/v2.1c, 7B/v2.1c, and this one) are directly comparable, plus a
   fourth comparison column against the 7B/v2.2 result reported in this
   document's companion report.

## PART E — Acceptance criteria for the Mistral round, if authorized

Identical, all-or-nothing, no partial credit (per the task's explicit
instruction): 40/40 schema-valid, 40/40 structurally consistent, 5/5 expected
outcomes per example, all six P1-P6 criteria passing per call, 8/8 examples
passing. No averaging. A round that reaches, say, 7/8 is reported as not
passing, exactly as this round's 6/8 was reported as not passing.

## Integrity safeguards confirmed

- No prompt file was rewritten. The three v2.2 prompts, and all five prior
  versions (v1, v2, v2.1, v2.1b, v2.1c), are unchanged.
- The frozen oracle, the synthetic dataset, and the five configuration
  definitions were not touched.
- No benchmark execution of any kind occurred.
- No previous experimental output was deleted, overwritten, or rerun. The
  `prompt_dev_round1_v2_2_qwen7b` archive was read only.
- `historical_frozen.sha256`: **168/168** clean (reverified).
- `stage_ad_and_support.sha256`: **65/65** clean (reverified).
- No commit or push.
- **No model was downloaded. No inference call of any kind was made in this
  task** — Mistral 7B Instruct v0.3 is not installed, and no attempt was made
  to install or run it.

## Remaining risks and limitations

- The VRAM-fit expectation for Mistral is carried over from the earlier desk
  assessment (model-card figures), not measured against this exact Ollama
  tag/quantization on this exact GPU; the only way to confirm it is the
  actual pull and run.
- A different model family (Mistral vs. Qwen) confounds architecture,
  training data, and tokenizer together — a Mistral result, whatever it is,
  cannot cleanly isolate "capability" from "training/architecture
  differences," which is why the original candidate list flagged this model
  as a secondary cross-family check rather than the primary comparison.
- Both root-cause analyses above conclude the two failures look
  capability-shaped rather than prompt-gap-shaped, given how directly each
  failure's required behavior was already demonstrated in-prompt — but a
  single additional model, especially from a different family, is
  informative on this question only if its outcome is interpreted against
  that specific question, not folded into a third undifferentiated pass/fail
  count.
- This document makes no recommendation on whether to proceed with Mistral,
  hold, or take a different action — it prepares the ground for that decision
  without making it.

**No inference or benchmark was run in this task. No model was downloaded.**
Stopping here for review and approval, per the task's instruction.
