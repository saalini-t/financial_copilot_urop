# Prompt v2.2 Mistral 7B Instruct v0.3 (Q4_K_M) Evaluation — Result

**NON-EXPERIMENTAL PROMPT DEVELOPMENT ARTIFACT — not a research result.**

TASK 9 authorized pulling `mistral:7b-instruct-v0.3-q4_K_M` and running the
exact 40-call v2.2 prompt-development protocol (8 examples x 5 repetitions)
against it, for direct comparison with the Qwen2.5:7B-instruct v2.2 round
(6/8, documented in `prompt_v2_2_qwen7b_final_round_results.md`).

**Result: 0 of 40 calls executed. Every call failed before any prompt reached
the model, with an identical infrastructure error. No Mistral response of any
kind exists for any example. No P1–P6 scoring, no E6/E7/E7b analysis, and no
comparison against Qwen2.5:7B is possible from this round.**

This is reported as a hard stop, per TASK 9's own instruction ("If any
verification fails, stop and report... do not substitute another model or
quantization") extended to this later-discovered failure, which only became
visible once inference was attempted.

---

## 1. Step 1 — model installation and verification (PASSED)

| Check | Required | Observed | Result |
|---|---|---|---|
| Tag | `mistral:7b-instruct-v0.3-q4_K_M` | same | PASS |
| Digest prefix | begins `6577803aa9a0` | `6577803aa9a0` (exact) | PASS |
| Quantization | Q4_K_M | Q4_K_M | PASS |
| Parameters | ~7B | 7.2B | PASS |
| Context length (upstream) | 32,768 | 32,768 | PASS |
| Download size | ~4.4 GB | 4.4 GB | PASS |
| Ollama loads/runs it | yes | smoke test replied "OK" in ~50 s (cold load) | PASS |

The pull itself needed three attempts: the first two failed with transient
network errors unrelated to the model (`no such host` DNS lookup failure at
36% progress; a TCP `connectex` timeout at 0% on immediate retry). A direct
connectivity check to the same Cloudflare R2 host in between confirmed the
host was reachable, and the third attempt completed cleanly. This is recorded
for completeness; it has no bearing on the result below.

GPU/CPU allocation when loaded (`ollama ps`): 17% CPU / 83% GPU, 5.1 GB
resident, runtime context window 4096 (Ollama's own default partial-offload
figure for this card at load time — distinct from the harness's own
`num_ctx=8192` request discussed below). Hardware: RTX 3050 6 GB Laptop GPU,
driver 581.86, Ollama 0.40.22 — unchanged from all earlier rounds.

## 2. Step 2 — experiment preparation (COMPLETED)

- `configs/prompt_v2_2_mistral_run/{base,baseline,rag,personalized_lite}.yaml`
  created, mirroring `configs/prompt_v2_2_run/` exactly except
  `model_id: "mistral:7b-instruct-v0.3-q4_K_M"` in the three prompt-bearing
  configs.
- `experiments/prompt_dev_round.py`: added `--prompts v2_2_mistral`, pointing
  `CONFIGS_V2` at the new directory while reusing `APPROVED_SHA256_V2_2`
  (same `SUFFIX = "-2"`, since the prompts are unchanged — only `model_id`
  differs from the Qwen run).
- `check_approved_inputs()` run standalone before any inference: passed
  cleanly for all three v2.2-mistral configurations. All three wired prompt
  files reverified byte-identical to the approved v2.2 drafts
  (`9ca243b3...`, `036b1d98...`, `067b3d46...` — unchanged from the Qwen
  round).
- Full regression suite: 1085 passed, 1 skipped (both before and after the
  run). Both frozen manifests reverified clean (168/168, 65/65) both before
  and after the run.

## 3. Step 3 — execution: all 40 calls failed identically

Command run: `experiments.prompt_dev_round.main(["--out", ...,
"--prompts", "v2_2_mistral"], client=BoundedOllamaClient(model=
"mistral:7b-instruct-v0.3-q4_K_M"))`. Output archived at
`C:\Saalu_Data\Urop\prompt_dev_round1_v2_2_mistral7b\` (new directory, never
reused; `ALL_CALLS.jsonl` plus per-configuration subdirectories, same
structure as every prior round).

Independently verified from the raw archive (not from the run log alone):

- 40 records total. 8 examples × 5 repetitions each, no gaps or duplicates.
- Configuration split: baseline 10, rag 10, personalized_lite 20 — correct
  (E1/E4 → baseline; E5/E6 → rag; E2/E3/E7/E7b → personalized_lite).
- `status`: **`error` on all 40/40**.
- `error.category`: **`context_unverifiable` on all 40/40**.
- `error.detail`: `"no token counter for model mistral:7b-instruct-v0.3-q4_K_M"`
  (two near-identical wordings depending on which of two call paths in the
  harness raised it — `registry.execute()` for E1/E4/E5/E6, and the direct
  `call_model()` path for the profile-bearing E2/E3/E7/E7b — same underlying
  cause).
- `execution_metadata.model_identifier`: `"mistral:7b-instruct-v0.3-q4_K_M"`
  on every record (correct, matches the exact approved tag).
- `prompt_template_sha256`: all three expected v2.2 hashes present across the
  40 records, each matching its approved value exactly.
- `raw_model_output`: `null` on all 40 — **the model was never actually
  invoked**. The failure occurs at the `prompt_construction` stage, before
  any HTTP generate call is sent to Ollama.

No call was discarded, retried, or rerun. All 40 raw error records are
preserved exactly as produced.

## 4. Root cause

`src/agents/_runtime.py` (`BoundedOllamaClient._load_tokenizer`, line ~108)
deliberately restricts token counting — and therefore every model call, since
`count_tokens()` is required before any prompt is sent — to models that are
served with Ollama's ChatML template and a Qwen2-style BPE tokenizer:

```python
if info.get("tokenizer.ggml.pre") != "qwen2" or "<|im_start|>" not in shown.get("template", ""):
    raise ModelCallError("context_unverifiable", f"no token counter for model {self.model}")
```

The module's own docstring states the reasoning explicitly: *"Tokens are
counted with a tokenizer built from the served model's own vocabulary (ChatML
models with a Qwen2 BPE only). Anything else is an error, not a guess."* This
is a deliberate safety design, not an oversight: the harness refuses to
estimate a token budget for a tokenizer family it cannot faithfully
reconstruct, rather than risk silently truncating or overflowing the model's
real context window.

Confirmed directly against the pulled model (`ollama show --verbose`):

| Field | Qwen2.5:7B-instruct (works) | Mistral 7B Instruct v0.3-Q4_K_M (fails) |
|---|---|---|
| `general.architecture` | qwen2 | **llama** |
| `tokenizer.ggml.pre` | qwen2 | **default** |
| `tokenizer.ggml.model` | (BPE) | **llama** (SentencePiece-derived) |
| Chat template | ChatML (`<|im_start|>...`) | **`[INST] ... [/INST]`** |

Mistral 7B Instruct v0.3 is architecturally a Llama-family model with its own
native `[INST]`/`[/INST]` instruction format and a SentencePiece-derived
vocabulary — not ChatML, not a Qwen2 BPE. This is a property of the Mistral
model family itself, not of the `q4_K_M` quantization specifically: **no
Mistral-tag substitution would resolve this.** Any Mistral Instruct variant
served by Ollama will fail the same check for the same reason.

## 5. What this means for TASK 9's acceptance criteria

| Requirement | Outcome |
|---|---|
| 40/40 schema-valid | **0/40** — never reached JSON parsing |
| 40/40 structurally consistent | **0/40** |
| 5/5 expected outcome per example | **0/40**, all 8 examples |
| P1–P6 criteria | Not evaluable — P1 (no error) fails on every call; all downstream criteria are consequently undefined |
| 8/8 examples pass | **0/8** |
| E6 / E7 / E7b specific checks | **Not observable** — no response text exists to inspect |
| Direct comparison vs. Qwen2.5:7B | **Not possible** on substance. The only comparable fact is infrastructure compatibility: Qwen2.5:7B-instruct is compatible with the existing safety harness; this specific Mistral build is not. |

This round does not supply any evidence about Mistral's financial reasoning,
instruction-following, abstention behavior, or anything else substantive. It
is purely a tooling-compatibility result.

## 6. Integrity confirmation

- No prompt file modified. All three v2.2 prompt files verified byte-identical
  to their approved hashes before and after this run.
- No oracle, dataset, or existing configuration-definition file modified.
- `src/agents/_runtime.py` was **not** modified — the incompatibility was
  diagnosed, not patched.
- Qwen2.5:7B v2.1c and v2.2 archives untouched; this round's archive is a new,
  separate directory (`prompt_dev_round1_v2_2_mistral7b/`), never overwriting
  anything.
- No call discarded or rerun to "improve" the result; all 40 raw error
  records preserved as produced.
- Both frozen integrity manifests reverified clean (168/168, 65/65) after
  the run.
- Full regression suite: 1085 passed, 1 skipped (unchanged).
- No benchmark execution. No commit or push.

## 7. Options for next step (not decided here — awaiting direction)

A. **Extend `BoundedOllamaClient` to support Llama/SentencePiece models and
   `[INST]` templates**, then rerun the identical 40-call Mistral protocol.
   This is a real, non-trivial change to the shared safety harness (a new
   tokenizer-construction path plus a new prompt-template renderer and
   re-derivation of the token budget math) — out of TASK 9's own scope
   ("avoid unrelated refactoring"), and it touches code every other
   configuration also depends on, so it would need its own review before
   being trusted for any model's token-safety guarantee.

B. **Try a different alternative model that is already ChatML/Qwen2-BPE
   compatible** with the existing harness — e.g. Phi-4 Mini, which was the
   session's earlier second candidate, has not yet been checked for template
   family and would need the same verification Step 1 performed here before
   any inference is attempted.

C. **Treat the Qwen2.5:7B-instruct v2.2 round (6/8, E6 and E7b failing) as
   the final prompt-development result** and decide on freezing v2.2 from
   that evidence alone, setting aside the cross-family comparison.

No option has been acted on. Stopping here per TASK 9's instruction to stop
after reporting and wait for review.
