# Phi-4 Mini Runtime Compatibility Preflight

**NON-EXPERIMENTAL PREFLIGHT ARTIFACT — not a research result. No model was
downloaded. No inference was run.**

TASK 10 asked whether `phi4-mini` can run through the existing
`BoundedOllamaClient` without modifying shared runtime or safety code, before
spending another download on an alternative-model comparison (the same
preflight that was skipped for Mistral and only discovered the incompatibility
after a full 40-call run — see `v2_2_mistral7b_evaluation_result.md`).

**Classification: INCOMPATIBLE.** Phi-4 Mini fails both of the harness's two
independent, mandatory compatibility checks, on evidence gathered without
downloading the model.

---

## Step 1 — What `BoundedOllamaClient` actually requires

From `src/agents/_runtime.py:102-116` (`_load_tokenizer`), a model is only
ever invoked if **both** of these hold, checked against Ollama's own
`/api/show?verbose=true` response for that exact model tag:

1. **`model_info["tokenizer.ggml.pre"] == "qwen2"`** — Ollama/llama.cpp's own
   label for which pre-tokenization split rule the GGUF uses. The harness
   hard-codes a literal string match on `"qwen2"`; nothing else is accepted.
2. **`"<|im_start|>" in template`** — the served chat-template string
   (Ollama's Go template for the model) must contain the ChatML start token.

If either check fails, every call raises `ModelCallError("context_unverifiable",
...)` before any prompt is sent — this is what happened on all 40/40 Mistral
calls.

Even if both checks passed, `_build_tokenizer()` (`_runtime.py:48-73`) then
reconstructs a BPE tokenizer from `tokenizer.ggml.tokens` /
`tokenizer.ggml.merges` / `tokenizer.ggml.token_type`, and re-pretokenizes
using a regex (`_QWEN2_SPLIT`) that is specifically Qwen2's split rule. A
model with a different vocabulary and a different intended pre-tokenization
rule would get a *wrong* token count even if it slipped past the two gate
checks — i.e., the two checks aren't arbitrary gatekeeping, they're the
precondition for the rest of the function to be correct at all.

Also checked: the model's own reported context length
(`{architecture}.context_length`) must be `>= NUM_CTX` (8192). This is a
secondary check, moot if the tokenizer/template checks already fail.

## Step 2 — Phi-4 Mini, inspected without downloading

Gathered via a read-only web-fetch subagent against Ollama's library pages
and the Hugging Face model card/config/tokenizer_config (no model pulled,
no Ollama command run against a non-resident model).

**Ollama tags** (`ollama.com/library/phi4-mini/tags`):

| Tag | Digest | Size | Listed context |
|---|---|---|---|
| `phi4-mini:latest` / `phi4-mini:3.8b` / `phi4-mini:3.8b-q4_K_M` | `78fad5d182a7` | 2.5 GB | 128K |
| `phi4-mini:3.8b-q8_0` | `0be8e6979181` | 4.1 GB | 4K (page-listed; likely a listing artifact, not re-verified) |
| `phi4-mini:3.8b-fp16` | `bd71721a0e80` | 7.7 GB | 4K (same caveat) |

Ollama's own Details panel: **`arch phi3`**, `parameters 3.84B`,
`quantization Q4_K_M` (for the default 2.5 GB build). Page note: "this model
requires Ollama 0.5.13 or later" — the installed Ollama (0.40.22) is far newer,
so this is not a blocker on its own.

**Chat template** (fetched directly from the model's own template blob,
`ollama.com/library/phi4-mini:latest/blobs/813f53fdc6e5`): built from
`<|system|>`, `<|user|>`, `<|assistant|>`, `<|end|>`, `<|tool|>`, `<|/tool|>`,
`<|tool_call|>`, `<|/tool_call|>`. Matches the Hugging Face model card's
stated chat format exactly: `<|system|>Insert System Message<|end|><|user|>
Insert User Message<|end|><|assistant|>`. **No `<|im_start|>` or `<|im_end|>`
appears anywhere in either source.**

**Tokenizer** (Hugging Face `microsoft/Phi-4-mini-instruct`):
- `config.json`: `"architectures": ["Phi3ForCausalLM"]`, `"model_type": "phi3"`,
  `"vocab_size": 200064`.
- `tokenizer_config.json`: `"tokenizer_class": "GPT2Tokenizer"` — a GPT-2-style
  byte-level BPE, but with Phi-4's own 200,064-token vocabulary (the model
  card notes the increased vocabulary size and cites `AutoTokenizer:
  "Xenova/gpt-4o"` in `config.json`, consistent with an o200k/GPT-4o-family
  vocabulary, not Qwen2's).
- Special-token IDs are Phi's own: `<|endoftext|>`, `<|assistant|>`, `<|end|>`,
  `<|user|>`, `<|system|>`, `<|tool|>`, etc. — disjoint from Qwen2's
  `<|im_start|>`/`<|im_end|>` set.
- Context: Hugging Face states 128K (`max_position_embeddings: 131072`),
  consistent with Ollama's 128K listing for the default/q4_K_M tag.

Both GPT-2-style BPE and Qwen2's BPE are "byte-level BPE" at a high level, but
they use different vocabularies, different merge tables, and (per
`tokenizer.ggml.pre`) different named pre-tokenization presets in
llama.cpp/Ollama's own GGUF metadata — the harness's gate checks for the
specific named preset `"qwen2"`, not "any BPE." (The GGUF-level
`tokenizer.ggml.pre` value for this specific build was not fetched — Ollama's
web pages don't expose it, and fetching it would require pulling the model,
which TASK 10 prohibits. It is not needed: the template check alone already
fails, and that check is independently mandatory.)

**Hardware**: 3.84B params at Q4_K_M, 2.5 GB download — smaller than both
Qwen2.5:7B-instruct (4.7 GB) and Mistral 7B-v0.3-Q4_K_M (4.4 GB), both of
which already ran on the RTX 3050 6 GB. No VRAM concern if compatibility were
otherwise established.

## Step 3 — Compatibility decision

**INCOMPATIBLE** — not UNVERIFIED. Both of the harness's two independently
mandatory conditions fail on direct evidence, without needing to download
the model or inspect its exact GGUF metadata:

| Check | Required | Phi-4 Mini | Result |
|---|---|---|---|
| `tokenizer.ggml.pre == "qwen2"` equivalent (tokenizer family/vocab) | Qwen2 BPE | GPT2Tokenizer-class BPE, 200,064-token GPT-4o-family vocabulary ("phi3" architecture) | **FAIL** |
| `"<|im_start|>" in template` (ChatML) | ChatML | Phi-native `<|system|>/<|user|>/<|assistant|>/<|end|>` format, confirmed verbatim from both Ollama's served template blob and the HF chat template | **FAIL** |

This is the same failure class as Mistral 7B Instruct v0.3 (also INCOMPATIBLE,
discovered empirically after a full 40-call run): a model family that is not
Qwen2/ChatML will not run through `BoundedOllamaClient` as currently written,
regardless of size, quantization, or how well the model itself would perform
on the task.

## Recommendation

**No-go on phi4-mini with the current harness, without downloading it.**

The underlying constraint is now confirmed twice: the only models this
specific safety harness can run are ones that are both served with Ollama's
ChatML template and built on a Qwen2-style BPE tokenizer. That is a narrow
set by construction — effectively the Qwen2.5 family as packaged by Ollama,
and probably little else, until `_runtime.py`'s tokenizer/template detection
is generalized (a real engineering change to shared, trusted safety code,
out of scope for a preflight or for TASK 9/10's own restrictions).

Before spending another download on any further alternative-model candidate,
the same two-check preflight done here (fetch the model's served chat
template and tokenizer family from Ollama's library pages / Hugging Face,
without pulling it) should be run first. If no ChatML/Qwen2-BPE alternative
exists among realistic candidates for this hardware, the only paths forward
are: (A) generalize `BoundedOllamaClient`'s tokenizer/template detection — a
non-trivial, explicitly out-of-scope change requiring its own review; or (C)
treat the Qwen2.5:7B-instruct v2.2 result (6/8) as the final
prompt-development evidence, per `v2_2_mistral7b_evaluation_result.md`'s
option C.

## Strict-boundary confirmation

No model downloaded. No inference run. `src/agents/_runtime.py` not modified.
No prompt, configuration, oracle, or dataset file modified. No benchmark
execution. No commit or push.
