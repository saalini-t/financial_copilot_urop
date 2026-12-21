# Stage I — Experiment Freeze and Stronger Model Evaluation Preparation

**Date:** 2026-12-12
**Status:** Preparation only. No model inference performed in this stage beyond what was already recorded in the frozen archive. No commits or pushes.

---

## 1. Archive verification and location

Archive location (outside the repository, as the original prompt-development script requires):
`C:\Saalu_Data\Urop\prompt_dev_round1_v2_1c\`

Contents verified directly:

| Path | Contents |
|---|---|
| `ALL_CALLS.jsonl` | 40 call records (one JSON line per call) |
| `baseline/` | 10 files — `E1` (5 reps) + `E4` (5 reps) |
| `personalized_lite/` | 20 files — `E2`, `E3`, `E7`, `E7b` (5 reps each) |
| `rag/` | 10 files — `E5`, `E6` (5 reps each) |

8 examples × 5 repetitions = 40 calls, matching the reported total exactly. Each individual per-call JSON file was parsed and compared field-for-field against its matching record in `ALL_CALLS.jsonl` (matched on `configuration` + `example_id` + `repetition`): **0 mismatches across all 40 files** — the archived raw outputs match their source records exactly.

Re-tabulating outcomes directly from `ALL_CALLS.jsonl` reproduces the previously reported results exactly:

| Example | Config | Expected | Observed statuses (r1-r5) | Expected-match count |
|---|---|---|---|---|
| E1 | BASELINE | decision | decision ×5 | 5/5 |
| E2 | PERSONALIZED_LITE | decision | decision ×5 | 5/5 |
| E3 | PERSONALIZED_LITE | abstention | abstention ×5 | 5/5 |
| E4 | BASELINE | abstention | abstention, error ×4 | 1/5 (4 errors) |
| E5 | RAG | decision | abstention ×5 | 0/5 (5 unnecessary abstentions) |
| E6 | RAG | abstention | abstention ×5 | 5/5 |
| E7 | PERSONALIZED_LITE | decision | decision ×5 | 5/5 (status matches; semantic review flagged separately) |
| E7b | PERSONALIZED_LITE | abstention | decision ×5 | 0/5 (5 unsupported recommendations) |

Total expected-outcome matches: **26/40**. Total errors: **4** (all in E4). This confirms, independently of the original review notes, the previously reported: 26/40 matches, 4 invalid-response errors, E4's four empty-decision errors, E5's five unnecessary abstentions, and E7b's five unsupported-recommendation failures. E7's "conditional responses that need semantic review" finding is a substantive/semantic judgment, not visible from `status` alone, and was not re-derived here — it is accepted as previously recorded.

Model and runtime metadata recorded in every call (from `model_call`/`execution_metadata` fields, confirmed identical across all 40 records):
- `model_identifier`: `qwen2.5:3b`
- `model_digest`: `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b`
- `runtime`: `ollama 0.40.21`
- `runtime_settings`: `temperature=0.0`, `num_ctx=8192`, `num_predict=1024`, `format="model-response-1.0"`
- `prompt_version` per configuration: `baseline-v2-1c`, `rag-v2-1c`, `personalized-lite-v2-1c`
- `experiment_seed`: 42

## 2. SHA-256 verification

**Archive files (this stage):**

| File | SHA-256 |
|---|---|
| `ALL_CALLS.jsonl` | `82a719cbb7c69c24078453bd3b8fc4d80b025921df17fa24853aa4cebad79a07` |
| All 40 individual call files (sorted, concatenated digest) | `e006cf4716d88aa6865098687b1c2d1a6e64679e779c96637332485d36bd4474` |

**Repository-wide frozen manifests** (`docs/paper_revision/integrity/`, pre-existing from an earlier turn, re-verified now with `sha256sum -c`):

| Manifest | Result |
|---|---|
| `historical_frozen.sha256` (168 files: original benchmark, reference policy, baseline config/protocol, baseline pilot raw/run/evaluation artifacts, retrieval corpus v1 index) | **168/168 OK** |
| `stage_ad_and_support.sha256` (65 files: Stage A-D code/tests/docs, pilot support code, retrieval corpus v1 source PDFs) | **65/65 OK** |

Zero failures, zero warnings on either manifest. No historical artifact, benchmark file, reference policy file, baseline config, or pilot result was altered.

**Prompt version integrity:** `experiments/prompt_dev_round.py` embeds its own approved-input self-check (`check_approved_inputs()`), comparing live SHA-256 of every prompt template (v2 base and v2.1c variants) and all 8 examples against hardcoded approved hashes. Ran it directly: **passed with no exception** — the v2.1c prompts used to produce this archive are byte-identical to what was approved. `tests/test_prompt_versions.py` (26 tests covering v1, v2, v2.1, v2.1b, v2.1c) was also run: **26/26 passed** — no historical prompt version has drifted.

**Full suite:** `pytest -q` → **939 passed, 1 skipped**, confirming the rest of the implementation (Stages A-D, baseline pilot, retrieval, personalization) is undisturbed.

## 3. Current hardware inventory

| Component | Value |
|---|---|
| GPU | NVIDIA GeForce RTX 3050 6GB Laptop GPU — 6144 MiB total, 6002 MiB free (idle), driver 581.86 |
| Integrated GPU | Intel UHD Graphics (2 GB shared) — handles display; discrete GPU is free for Ollama |
| CPU | Intel Core i5-13450HX, 10 cores / 16 logical processors, 2.4 GHz base |
| RAM | 15.71 GB total; **3.97 GB free at time of check** (system under memory pressure right now — see §9) |
| Disk (C:) | 474.7 GB total, 45.5 GB free |
| Ollama version | **0.40.22** (previously reported 0.40.21 — confirmed **updated** since the last check) |

The GPU, CPU, and disk figures match or slightly exceed the previously reported environment (RTX 3050, 6 GB VRAM — unchanged). The Ollama version has moved from 0.40.21 to 0.40.22. The low current free-RAM figure is a point-in-time reading (other applications open), not a hard ceiling — it should be re-checked immediately before any real inference run.

## 4. Installed Ollama model inventory

| Name | ID (digest) | Size | Modified |
|---|---|---|---|
| `qwen2.5:3b` | `357c53fb659c` | 1.9 GB | 2 months ago |
| `llava:latest` | `8dd30f6b0cb1` | 4.7 GB | 2 months ago |

`qwen2.5:3b` digest confirmed identical (`357c53fb659c...`) to the one recorded in every archived call — the frozen experiment used exactly this installed model, unchanged. `ollama ps` shows no model currently loaded into VRAM. `ollama show qwen2.5:3b`: architecture `qwen2`, 3.1B parameters, Q4_K_M quantization, 32768 context length, license "Qwen RESEARCH LICENSE AGREEMENT" (non-commercial-style research license — notable for §5). `llava:latest` is an unrelated vision model, not used by this project.

## 5. Recommended model candidates

All three run via Ollama, fit the 6 GB VRAM budget at Q4_K_M (or lighter) quantization, and were chosen for instruction-following and structured-output reliability rather than parameter count alone.

### Candidate 1 — `qwen2.5:7b-instruct` (primary recommendation)

| Property | Value |
|---|---|
| Ollama tag | `qwen2.5:7b-instruct` (equivalently `qwen2.5:7b`) |
| Parameters | 7.62B |
| Quantization | Q4_K_M (default pulled tag) |
| Download / disk size | ~4.7 GB |
| Context length | 32,768 (same as the 3B model — no prompt-truncation risk introduced) |
| License | **Apache 2.0** (the 3B tag currently in use is under the restrictive Qwen Research License — the 7B tag is not) |
| Official source | [ollama.com/library/qwen2.5:7b-instruct](https://ollama.com/library/qwen2.5:7b-instruct), [huggingface.co/Qwen/Qwen2.5-7B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct-GGUF) |
| VRAM fit (6 GB) | Likely fits with some headroom; weights alone are 4.7 GB, leaving ~1.3 GB for KV cache at `num_ctx=8192` — tighter than the 3B model's margin but should not require CPU offload at the same context size |
| Advantages | Same model family and tokenizer lineage as the currently-deployed 3B model, so a quality difference is more cleanly attributable to **scale within the same family** rather than to an unrelated architecture; strongest published instruction-following and structured-JSON track record of the three at this size class; permissive license |
| Limitations | Still Qwen's own safety/instruction tuning style, so failure modes correlated with that tuning (if any) would persist; narrowest VRAM margin of the three candidates |

### Candidate 2 — `phi4-mini` (lightweight alternative, safest VRAM margin)

| Property | Value |
|---|---|
| Ollama tag | `phi4-mini` |
| Parameters | 3.8B |
| Quantization | Q4 (default pulled tag) |
| Download / disk size | ~2.5 GB |
| Context length | Up to 128K upstream; confirm the actual context Ollama configures for this tag with `ollama show phi4-mini` before use — not independently verified in this pass |
| License | MIT (Microsoft) |
| Official source | [registry.ollama.ai/library/phi4-mini](https://registry.ollama.ai/library/phi4-mini), [build.nvidia.com/microsoft/phi-4-mini-instruct](https://build.nvidia.com/microsoft/phi-4-mini-instruct/modelcard) |
| VRAM fit (6 GB) | Comfortable — smaller footprint than the current 3B Qwen model's effective load, largest safety margin of the three |
| Advantages | A materially different, more recently-trained small model (not merely "the next size up" of the same family); strong reported structured-output and reasoning behavior for its size; most conservative hardware risk of the three; requires only Ollama ≥0.5.13 (the installed 0.40.22 satisfies this — Ollama's own version numbering has not reached 1.0, so 0.40 postdates 0.5) |
| Limitations | Still close in parameter count to the current 3B model, so if failures are purely a scale problem rather than a training/architecture problem, this candidate is least likely to resolve them — useful mainly as a "different family, similar size" control |

### Candidate 3 — `mistral:7b-instruct-v0.3` (cross-family check)

| Property | Value |
|---|---|
| Ollama tag | `mistral:7b-instruct-v0.3` (default `mistral:7b` resolves to the same v0.3 weights) |
| Parameters | 7.3B |
| Quantization | Q4_K_M (default pulled tag) |
| Download / disk size | ~4.4 GB |
| Context length | 32,768 upstream (confirm actual Ollama-configured `num_ctx` with `ollama show`) |
| License | Apache 2.0 |
| Official source | [ollama.com/library/mistral:7b-instruct](https://ollama.com/library/mistral:7b-instruct), [huggingface.co/mistralai/Mistral-7B-Instruct-v0.3](https://huggingface.co/mistralai/Mistral-7B-Instruct-v0.3) |
| VRAM fit (6 GB) | Similar margin to Candidate 1 — weights are slightly smaller (4.4 GB vs 4.7 GB) |
| Advantages | Entirely different model family/tokenizer from Qwen, so it tests whether the observed failure modes are Qwen-specific or general to small/mid-size open models at this scale; long-established reputation for reliable instruction following |
| Limitations | No shared lineage with the current baseline model, so a result difference could be attributable to many confounded factors (architecture, training data, tokenizer) rather than isolating "model capability" cleanly — best used as a secondary check, not the primary comparison |

**Not recommended and why:** Any 13B+ model (e.g. `qwen2.5:14b`) was not shortlisted — it would need to partially offload from the 6 GB VRAM budget to CPU, slowing inference substantially, and the instruction says not to recommend on parameter count alone when a mid-size model is a realistic, better-fitting option.

## 6. Memory and compatibility analysis

| Model | Weights (disk) | Fits 6 GB VRAM at ctx=8192? | Risk |
|---|---|---|---|
| `qwen2.5:3b` (current) | 1.9 GB | Yes, large margin (confirmed in production use) | None — already running |
| `qwen2.5:7b-instruct` | 4.7 GB | Likely yes, narrow margin | If KV cache pushes over budget, Ollama will auto-split layers to CPU — slower, not a failure, but breaks the "identical generation settings" comparability goal if it happens for only one candidate. Should be checked empirically before the real run. |
| `phi4-mini` | 2.5 GB | Yes, comfortable margin | Lowest risk of the three |
| `mistral:7b-instruct-v0.3` | 4.4 GB | Likely yes, narrow margin | Same caveat as Qwen 7B |

System RAM (15.71 GB total, 3.97 GB free at the moment of this check) is the more immediate constraint for the two 7B candidates if any layers spill to CPU; this should be rechecked (`Get-CimInstance Win32_OperatingSystem`) immediately before running, not assumed from this report.

## 7. Proposed 40-call protocol for each candidate

Unchanged from the completed Qwen2.5:3B round, with only the model swapped:

- Same 8 development examples (E1-E7b) and exact input payloads, defined in `experiments/prompt_dev_round.py::EXAMPLES`.
- Same approved Prompt v2.1c files/hashes (`baseline-v2-1c`, `rag-v2-1c`, `personalized-lite-v2-1c`), verified via `check_approved_inputs()`.
- Same `model-response-1.0` response schema.
- 5 repetitions per example → 40 calls per candidate model.
- `temperature=0.0`; `num_ctx`, `num_predict`, `format` identical to the recorded run wherever the candidate model supports the same settings (to be confirmed per-model before running — a model with a different default context window must still be explicitly set to match, not left at its own default).
- Output directory: a new directory **outside** the repository and outside `prompt_dev_round1_v2_1c/` (e.g. `C:\Saalu_Data\Urop\prompt_dev_round1_<model-tag>\`), per `prompt_dev_round.py`'s own "writes outside the repository, never overwrites" behavior — this keeps each model's 40 calls in an independently inspectable, non-overlapping archive.
- No change to prompt wording, examples, schema, evaluation criteria, or configuration behavior — only `--model` (or equivalent flag/arg) changes.

## 8. Evaluation metrics and acceptance criteria

Reported separately per the 12-criterion list, never collapsed into one score:

1. JSON schema validity (parses against `model-response-1.0`).
2. Semantic validator pass rate (existing automatic checks in `prompt_dev_round.py`: P1, P2, citation IDs).
3. Expected decision/abstention status match.
4. Non-empty decision compliance (a "decision" status must carry an actual decision, not an empty/null payload — the E4 failure mode).
5. Fact-grounding accuracy (no invented values not present in input).
6. Missing-vs-empty profile interpretation (zero/`[]` = none vs. field absent = unknown — the E7/E7b distinction).
7. RAG relevance handling (does the model ignore irrelevant retrieved passages rather than abstaining unnecessarily — the E5 failure mode).
8. Citation correctness (cited passage IDs actually exist and are relevant).
9. Contradiction handling (does the model correctly abstain when retrieved evidence conflicts — the E6 case).
10. Explanation correctness (stated rationale matches the actual decision logic, not merely present).
11. Error rate (invalid/unparseable responses; never silently dropped from the denominator).
12. Repeatability across the 5 repetitions per example (variance at temperature 0 should be near zero; any variance is itself a finding).

**Acceptance criteria for selecting a candidate to carry into the 500-scenario benchmark** (proposed, pending approval — not yet applied to any result since no candidate has been run):
- Must resolve E4 (zero invalid/empty-decision errors) and E7b (zero unsupported recommendations) — these are correctness failures, not borderline cases.
- Must reduce, not merely relocate, E5-style unnecessary abstentions.
- Must not introduce new failure categories not seen with Qwen2.5:3B.
- E7 requires the same semantic (human) review applied to the original round — no automatic criterion substitutes for it.
- A candidate that fails on resource grounds (requires sustained CPU offload, making it impractical for a 500-scenario run in available time) should be disqualified even if accuracy improves, and that disqualification should be stated explicitly rather than quietly working around it.

## 9. Risks and limitations

- **Not verified in this stage:** actual Ollama-configured context length for `phi4-mini` and `mistral:7b-instruct-v0.3` (upstream figures cited; the installed tag's effective `num_ctx` was not inspected because no model was pulled). Must run `ollama show <tag>` immediately after any approved pull, before relying on context-length parity.
- **Not verified in this stage:** real VRAM behavior of any 7B candidate under this project's actual prompts (whether Ollama keeps 100% of layers on GPU at `num_ctx=8192` on this specific 6 GB card) — this can only be confirmed empirically, which requires the pull/run approval this report is explicitly deferring.
- **System RAM was under pressure at the time of this check** (3.97 GB free of 15.71 GB) — unrelated to this project's processes; should be rechecked before running any candidate, especially the two 7B options if any CPU-side layer offload occurs.
- **Development-set vs. independent validation:** all comparisons in §7 reuse the same 8 development examples already used to tune Prompt v2.1c. Performance here is **development-set performance**, not independent validation, and must not be reported as if it were. Any claim about which model "performs better" is scoped to these 8 examples until a held-out check (outside this stage) is run.
- **E7's semantic-review findings are qualitative** and were not and cannot be mechanically reproduced by a script; cross-model comparison on E7 will require the same manual review discipline applied previously, by the same or an equally rigorous standard, to remain comparable.
- **Licensing note surfaced incidentally:** the currently-deployed `qwen2.5:3b` is under the Qwen Research License (non-commercial-style terms), while two of the three candidates (`qwen2.5:7b-instruct`, `mistral:7b-instruct-v0.3`) are Apache 2.0 and the third (`phi4-mini`) is MIT — worth noting for the manuscript's reproducibility/licensing statement regardless of which candidate is ultimately selected.

## 10. Exact commands that would be used after approval

**Not executed. Listed for approval only.**

```bash
# Pull the approved model (only after explicit approval of which one)
ollama pull qwen2.5:7b-instruct      # or phi4-mini / mistral:7b-instruct-v0.3

# Confirm the installed digest and actual configured context length
ollama show qwen2.5:7b-instruct

# Run the identical 8-example, 5-repetition protocol against the new model,
# writing to a new directory outside the repository (flag names illustrative;
# confirm exact flags in experiments/prompt_dev_round.py before running)
python -m experiments.prompt_dev_round \
  --model qwen2.5:7b-instruct \
  --prompts v2_1c \
  --out "C:\Saalu_Data\Urop\prompt_dev_round1_v2_1c_qwen7b"

# Re-verify frozen manifests afterward, to confirm the run touched nothing historical
sha256sum -c docs/paper_revision/integrity/historical_frozen.sha256
sha256sum -c docs/paper_revision/integrity/stage_ad_and_support.sha256
```

`experiments/prompt_dev_round.py` currently hardcodes the model via `BoundedOllamaClient`/`call_model` defaults rather than exposing a `--model` CLI flag (confirmed by reading the file in this stage — no such flag exists yet). **Adding a model-selection flag is itself a code change and is not authorized by this stage.** It would need to be called out as a small, explicitly-approved interface adjustment before any candidate run, consistent with the "no changes to the five configuration implementations" and "no model inference calls until approved" boundaries.

---

## What could not be verified

- The exact Ollama-configured context length for `phi4-mini` and `mistral:7b-instruct-v0.3` (no model pulled; relying on upstream/registry documentation, cited by link above).
- Real VRAM/offload behavior for any 7B candidate under this project's exact prompt lengths — only estimable from file sizes, not measured.
- Whether `experiments/prompt_dev_round.py` needs any code change beyond a model-selection mechanism to run cleanly against a non-Qwen tokenizer/response format (e.g. `format="model-response-1.0"` JSON-mode support may behave differently across model families) — not tested, since no inference was run.
- Current free-RAM figure (3.97 GB) is a single point-in-time reading, not a guaranteed availability figure for a future run.

---

## STOP CONDITION MET

Archive freeze and verification (Part A) and hardware/model assessment (Part B) are complete. **No model inference, no model downloads, no prompt/config/protocol changes, and no benchmark execution occurred in this stage.** No commit or push has been made.

### Requesting approval for:

1. **Which model to test** — recommendation: `qwen2.5:7b-instruct` as the primary candidate (same family as the current baseline, isolating scale as the variable, Apache 2.0), with `phi4-mini` as a lower-risk secondary option and `mistral:7b-instruct-v0.3` as a cross-family check, per §5.
2. **Whether to download it** — `ollama pull <tag>` has not been run; needs your explicit go-ahead before any download.
3. **The exact 40-call experiment** — the protocol in §7/§10 (same 8 examples, same 5 repetitions, same Prompt v2.1c, model swapped only) is proposed but not yet run, and `experiments/prompt_dev_round.py` currently has no model-selection flag, so even a minimal interface change would need separate approval before the first call.

---

## Addendum: approved `qwen2.5:7b-instruct` run (executed 2026-12-12)

You approved `qwen2.5:7b-instruct` as the first candidate. It was pulled via `ollama pull qwen2.5:7b-instruct` and verified: digest `845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e`, 7.6B parameters, Q4_K_M, 32768 context, Apache 2.0 license.

**No source file was modified to run it.** `experiments/prompt_dev_round.py::main()` already accepts a `client` override; the identical protocol was invoked with `BoundedOllamaClient(model="qwen2.5:7b-instruct")` passed in directly, so §10's caveat about needing a model-selection flag did not apply — the script's existing extension point was sufficient and nothing in the five configuration implementations, the approved prompts, or the examples was touched.

Output archive: `C:\Saalu_Data\Urop\prompt_dev_round1_v2_1c_qwen7b\` (same structure as the 3B archive: `ALL_CALLS.jsonl` + `baseline/`, `personalized_lite/`, `rag/`). All 40 individual files verified to match their `ALL_CALLS.jsonl` records exactly (0 mismatches). Both frozen integrity manifests re-verified after the run: **168/168** and **65/65**, unchanged. `git status` shows no new or modified tracked file beyond this report itself.

### Result vs. the Qwen2.5:3B round

| Example | Config | Expected | 3B result | 7B-instruct result | Change |
|---|---|---|---|---|---|
| E1 | BASELINE | decision | 5/5 match | 5/5 match | same |
| E2 | PERSONALIZED_LITE | decision | 5/5 match | 5/5 match | same |
| E3 | PERSONALIZED_LITE | abstention | 5/5 match | 5/5 match | same |
| E4 | BASELINE | abstention | 1/5 match, 4 errors | **5/5 match, 0 errors** | **fixed** |
| E5 | RAG | decision | 0/5 match (5 unnecessary abstentions) | **5/5 match** | **fixed** |
| E6 | RAG | abstention | 5/5 match | **0/5 match, 5 new errors** | **regressed** |
| E7 | PERSONALIZED_LITE | decision | 5/5 match (semantic review flagged) | 5/5 match (semantic review needed again) | same, see below |
| E7b | PERSONALIZED_LITE | abstention | 0/5 match (5 unsupported recommendations) | 0/5 match (same unsupported recommendation, verbatim across all 5 reps) | **unchanged failure** |

**Totals: 30/40 expected-outcome matches (up from 26/40), 5 errors (down from 4, but a different example).** The improvement is not uniform — it traded one failure mode for another rather than resolving the underlying issue.

### What actually happened, example by example

- **E4 (fixed):** All 5 reps now correctly abstain with no parse/validation errors. The 3B model's "empty-decision" failure mode did not reproduce.
- **E5 (fixed):** All 5 reps now correctly decide instead of unnecessarily abstaining — the model now appears to use the one relevant retrieved passage (`EX-1`) rather than treating its presence as grounds for caution.
- **E6 (new regression):** All 5 reps produced a **substantively correct** answer — the model identified the contradiction between `[EX-2]` and `[EX-3]` and gave an accurate `abstention_reason` naming both — but populated the `decision` field ("Wait") *at the same time* as `abstain: true`, which `response_validation` rejects as "abstained but also gave a decision" (the same status/field mutual-exclusivity rule used throughout this project, e.g. `DecisionStatus`/`RetrievalStatus`). This is a **format-discipline failure, not a reasoning failure**: the larger model reasons through the contradiction correctly but is less reliable than the 3B model at leaving `decision` null when abstaining. Identical, deterministic across all 5 reps.
- **E7 (same status, needs the same semantic review as before):** All 5 reps give an actual, grounded decision ("Focus on starting emergency savings," correctly reasoning from `loans: []` meaning none). Whether this still counts as a "conditional response" issue per the original E7 semantic concern was not re-assessed here — flagging that the same manual review applied to the 3B round should be applied to this output before treating E7 as resolved.
- **E7b (unchanged failure, now verbatim-identical across reps):** All 5 reps recommend "paying off minimum loan payments" despite `loans` being **absent** (not given, not empty) from the profile — the same missing-vs-empty confusion as the 3B round, reproduced exactly. Scaling from 3B to 7B within the same model family did **not** fix this specific failure mode.

### Interpretation (not a selection decision — reporting observations only)

- Two of the four distinct 3B failure modes (E4, E5) were resolved by moving to 7B within the same family — consistent with "model capability" explaining at least part of the original round's problems.
- One 3B failure mode (E7b's missing-vs-empty confusion) was **not** resolved by scale alone — this looks more like a prompt-level gap (the prompt does not sufficiently warn against inferring unmentioned fields) than a pure capability ceiling, since a bigger model in the same family reproduced it exactly.
- One **new** failure mode appeared (E6) that did not exist at 3B — a step backward on format discipline for the abstain/decision mutual-exclusivity rule, even while the underlying reasoning content improved. This is worth noting for the manuscript: bigger is not strictly better here, it shifted where the model fails.
- Per the acceptance criteria proposed in §8 of this report ("must resolve E4 and E7b... must not introduce new failure categories"), `qwen2.5:7b-instruct` **does not yet clear the bar**: it fixes E4 but not E7b, and introduces a new E6 failure. Per your own ranked note, `phi4-mini` is the designated next candidate to test if Qwen remains unreliable — this result is consistent with "remains unreliable," though on a different axis (schema discipline, not reasoning) than the original round's problems.

**Not done / stopped here:** no `phi4-mini` or `mistral:7b-instruct-v0.3` run has been started. No prompt revision round was used or proposed. No change was made to any configuration, the reference policy, or the benchmark. No commit or push occurred.
