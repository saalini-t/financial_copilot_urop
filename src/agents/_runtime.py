"""Explicit context-window management for the model-based configurations
(docs/experiment_protocol_v2.md section 6).

Ollama's default window depends on the machine's VRAM, and it silently drops the
start of a longer prompt. So every call states `num_ctx`, reserves room for the
answer, counts tokens before sending, and asks the runtime to refuse rather than
truncate.

Every call also sends the response schema (src/agents/_response_schema.py) as
Ollama's `format`.

Tokens are counted with a tokenizer built from the served model's own vocabulary
(ChatML models with a Qwen2 BPE only). Anything else is an error, not a guess.
"""

from __future__ import annotations

import hashlib

import requests

from src.agents._llm_client import DEFAULT_BASE_URL, LLMClientError, LLMResponse, OllamaLLMClient
from src.agents._response_schema import RESPONSE_SCHEMA, SCHEMA_VERSION

NUM_CTX = 8192
RESPONSE_RESERVE = 1024  # sent as num_predict
PROMPT_BUDGET = NUM_CTX - RESPONSE_RESERVE
TIMEOUT_SECONDS = 180.0  # a cold model load alone took about 50 s here

_QWEN2_SPLIT = (
    r"(?i:'s|'t|'re|'ve|'m|'ll|'d)|[^\r\n\p{L}\p{N}]?\p{L}+|\p{N}| ?[^\s\p{L}\p{N}]+[\r\n]*|\s*[\r\n]+|\s+(?!\S)|\s+"
)


class ModelCallError(LLMClientError):
    """A model call failure with a category. `raw` holds any text received."""

    def __init__(self, category: str, message: str, raw: str | None = None):
        super().__init__(message)
        self.category = category
        self.raw = raw


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _build_tokenizer(model_info: dict):
    from tokenizers import AddedToken, Regex, Tokenizer, normalizers, pre_tokenizers
    from tokenizers.models import BPE

    tokens = model_info["tokenizer.ggml.tokens"]
    tokenizer = Tokenizer(
        BPE(
            vocab={token: i for i, token in enumerate(tokens)},
            merges=[tuple(m.split(" ", 1)) for m in model_info["tokenizer.ggml.merges"]],
        )
    )
    tokenizer.normalizer = normalizers.NFC()
    tokenizer.pre_tokenizer = pre_tokenizers.Sequence(
        [
            pre_tokenizers.Split(Regex(_QWEN2_SPLIT), "isolated"),
            pre_tokenizers.ByteLevel(add_prefix_space=False, use_regex=False),
        ]
    )
    tokenizer.add_special_tokens(
        [
            AddedToken(token, special=True, normalized=False)
            for token, kind in zip(tokens, model_info["tokenizer.ggml.token_type"])
            if kind == 3
        ]
    )
    return tokenizer


class BoundedOllamaClient(OllamaLLMClient):
    """The historical client plus a fixed context window. `last_call` holds the
    metadata of the most recent `generate`, including failed ones."""

    def __init__(self, model: str, base_url: str = DEFAULT_BASE_URL, timeout: float = TIMEOUT_SECONDS):
        super().__init__(model=model, base_url=base_url, timeout=timeout)
        self.last_call: dict = {}
        self._tokenizer = None
        self._system = ""
        self._model_facts: dict = {}

    def _request(self, method: str, path: str, **kwargs) -> dict:
        try:
            response = requests.request(method, f"{self.base_url}{path}", timeout=self.timeout, **kwargs)
        except requests.exceptions.Timeout as exc:
            raise ModelCallError("timeout", f"Ollama request timed out after {self.timeout}s") from exc
        except requests.exceptions.RequestException as exc:
            raise ModelCallError("backend_unreachable", f"Could not reach Ollama at {self.base_url}: {exc}") from exc
        if response.status_code != 200:
            category = "context_overflow" if "context length" in response.text else "backend_http_error"
            raise ModelCallError(category, f"Ollama returned HTTP {response.status_code}: {response.text[:500]}")
        try:
            return response.json()
        except ValueError as exc:
            raise ModelCallError("backend_bad_response", "Ollama response was not valid JSON") from exc

    def _load_tokenizer(self) -> None:
        if self._tokenizer is not None:
            return
        shown = self._request("post", "/api/show", json={"model": self.model, "verbose": True})
        info = shown.get("model_info", {})
        limit = info.get(f"{info.get('general.architecture')}.context_length")
        if info.get("tokenizer.ggml.pre") != "qwen2" or "<|im_start|>" not in shown.get("template", ""):
            raise ModelCallError("context_unverifiable", f"no token counter for model {self.model}")
        if not limit or limit < NUM_CTX:
            raise ModelCallError("context_unverifiable", f"model context length {limit} is below {NUM_CTX}")
        try:
            self._tokenizer = _build_tokenizer(info)
        except Exception as exc:  # noqa: BLE001 -- no tokenizer means no safe limit
            raise ModelCallError("context_unverifiable", f"tokenizer build failed: {exc}") from exc
        self._system = shown.get("system", "")
        tags = self._request("get", "/api/tags").get("models", [])
        self._model_facts = {
            "model_digest": next((m.get("digest") for m in tags if m.get("name") == self.model), None),
            "model_context_length": limit,
            "runtime": "ollama " + str(self._request("get", "/api/version").get("version")),
        }

    def count_tokens(self, prompt: str) -> int:
        """Tokens the runtime will evaluate: the prompt inside the model's chat template."""
        self._load_tokenizer()
        system = f"<|im_start|>system\n{self._system}<|im_end|>\n" if self._system else ""
        rendered = f"{system}<|im_start|>user\n{prompt}<|im_end|>\n<|im_start|>assistant\n"
        return len(self._tokenizer.encode(rendered, add_special_tokens=False).ids)

    def generate(self, prompt: str, *, temperature: float = 0.0) -> LLMResponse:
        options = {"temperature": temperature, "num_ctx": NUM_CTX, "num_predict": RESPONSE_RESERVE}
        self.last_call = {
            "model_identifier": self.model,
            "runtime_settings": {**options, "truncate": False, "shift": False, "format": SCHEMA_VERSION},
        }
        tokens = self.count_tokens(prompt)
        self.last_call.update(self._model_facts, prompt_tokens_counted=tokens, prompt_token_budget=PROMPT_BUDGET)
        if tokens > PROMPT_BUDGET:
            raise ModelCallError(
                "context_overflow", f"prompt is {tokens} tokens; the budget is {PROMPT_BUDGET}. Not sent."
            )
        payload = self._request(
            "post", "/api/generate",
            json={"model": self.model, "prompt": prompt, "stream": False, "truncate": False, "shift": False,
                  "format": RESPONSE_SCHEMA, "options": options},
        )
        self.last_call.update(
            prompt_tokens_runtime=payload.get("prompt_eval_count"),
            response_tokens=payload.get("eval_count"),
            done_reason=payload.get("done_reason"),
            runtime_total_seconds=(payload.get("total_duration") or 0) / 1e9,
        )
        text = payload.get("response", "")
        if payload.get("done_reason") == "length":
            raise ModelCallError("response_truncated", f"response hit the {RESPONSE_RESERVE}-token limit", raw=text)
        if not text.strip():
            raise ModelCallError("empty_response", "Ollama returned an empty response")
        return LLMResponse(raw_text=text, model=payload.get("model", self.model))


def fit_passages(evidence, render, count_tokens) -> tuple[str, list, dict]:
    """Drops whole passages, lowest rank first, until the prompt fits. A passage
    is never cut. Returns (prompt, included passages, record of what happened)."""
    ranked = sorted(evidence, key=lambda e: e.retrieval_rank)
    original = count_tokens(render(ranked))
    included, tokens = ranked, original
    while included and tokens > PROMPT_BUDGET:
        included = included[:-1]
        tokens = count_tokens(render(included))
    if not included:
        raise ModelCallError(
            "context_overflow",
            f"not even the top passage fits: {original} tokens retrieved, budget {PROMPT_BUDGET}",
        )
    excluded = ranked[len(included):]
    return (
        render(included),
        included,
        {
            "original_prompt_tokens": original,
            "final_prompt_tokens": tokens,
            "prompt_token_budget": PROMPT_BUDGET,
            "passages_retrieved": len(ranked),
            "passage_ids_included": [e.evidence_id for e in included],
            "passage_ids_excluded": [e.evidence_id for e in excluded],
            "passage_sha256": {e.evidence_id: sha256(e.retrieved_text) for e in included},
            "passages_excluded": bool(excluded),
            "text_truncated": False,
        },
    )
