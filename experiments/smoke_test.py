"""NON-EXPERIMENTAL smoke test: does each configuration invoke, parse and save,
does a saved record tell a decision, an abstention and an error apart, does the
model follow the response schema, and do identical calls give identical output?

Real-model cases are repeated `--repeat` times in rounds, with the model unloaded
halfway through. Controlled cases (rules, mocks, refused prompts) run once.

Uses made-up inputs defined here, never the benchmark. Writes outside the
repository. Computes no metric and says nothing about answer quality.

    python -m experiments.smoke_test --out <directory outside the repository>
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from experiments.run_experiment import persist_record, run_record
from src.agents._llm_client import DEFAULT_BASE_URL, LLMResponse
from src.agents._response_schema import SCHEMA_SHA256, SCHEMA_VERSION, parse_response, semantic_problem
from src.agents._runtime import BoundedOllamaClient, ModelCallError
from src.agents.registry import load_definition
from src.models.experiment import ConfigurationName as C
from src.models.scenario import Scenario
from src.models.user import User
from src.retrieval.adapter import RetrievalAdapter

LABEL = "NON-EXPERIMENTAL SMOKE TEST ARTIFACT -- not a research result"
RUN_ID = "smoke-h2"

USER = User(
    user_id="U999901", age=30, monthly_income=80000, monthly_expenses=50000, savings=120000,
    assets=120000, liabilities=200000,
    loans=[{"loan_type": "personal", "balance": 200000, "interest_rate": 0.14}],
    risk_tolerance="moderate", investment_horizon_years=10, emergency_fund_target=300000,
    financial_goals=[{"goal_type": "emergency_fund", "target_amount": 300000}],
    liquidity_requirements=100000, financial_literacy="medium",
)
EMERGENCY = "How should I build up my emergency fund from my monthly surplus?"
VAGUE = "Should I do it?"


class _Padded:
    """Real retrieval with each passage repeated, to force passage exclusion."""

    def retrieve(self, query, top_k=5):
        bundle = RetrievalAdapter().retrieve(query, top_k=top_k)
        evidence = [e.model_copy(update={"retrieved_text": " ".join([e.retrieved_text] * 15)}) for e in bundle.evidence]
        return bundle.model_copy(update={"evidence": evidence})


class _Mock:
    def __init__(self, raw=None, failure=None):
        self.raw, self.failure = raw, failure

    def count_tokens(self, prompt):
        return len(prompt.split())

    def generate(self, prompt, *, temperature=0.0):
        if self.failure:
            raise self.failure
        return LLMResponse(raw_text=self.raw, model="mock")


ABSTAIN = '{"decision": "", "explanation": "Mock abstention.", "abstain": true, "abstention_reason": "mock"}'
ANY = ("decision", "abstention")  # a real model chooses; either proves the path works

# (case id, configuration, question, expected statuses, extra arguments, model: real/none/mock)
CASES = [
    ("S01", C.BASELINE, EMERGENCY, ANY, {}, "real"),
    ("S02", C.BASELINE, VAGUE, ANY, {}, "real"),
    ("S03", C.RAG, EMERGENCY, ANY, {}, "real"),
    ("S04", C.PERSONALIZED_LITE, EMERGENCY, ANY, {}, "real"),
    ("S05", C.PERSONALIZED, EMERGENCY, ANY, {}, "none"),
    ("S06", C.FULL_COPILOT, EMERGENCY, ANY, {}, "none"),
    ("S07", C.FULL_COPILOT, EMERGENCY, ("abstention",),
     {"retriever": RetrievalAdapter(raw_dir=REPO_ROOT / "no-such-corpus")}, "none"),
    ("S08", C.RAG, EMERGENCY, ANY, {"retriever": _Padded()}, "real"),
    ("S09", C.BASELINE, "budget " * 8000, ("error",), {}, "real (refused before sending)"),
    ("S10", C.RAG, EMERGENCY, ("error",),
     {"llm_client": _Mock(failure=ModelCallError("timeout", "mock timeout"))}, "mock"),
    ("S11", C.BASELINE, EMERGENCY, ("error",), {"llm_client": _Mock(raw="Sure! You should save.")}, "mock"),
    ("S12", C.BASELINE, EMERGENCY, ("abstention",), {"llm_client": _Mock(raw=ABSTAIN)}, "mock"),
]


def _agreement(values: list) -> dict:
    """How many repetitions gave the most common value, and how many distinct values."""
    counts = Counter(json.dumps(v, sort_keys=True) for v in values)
    return {"most_common": counts.most_common(1)[0][1], "of": len(values), "distinct": len(counts)}


def _assess(record: dict) -> dict:
    """Shape and meaning of one raw response, judged separately."""
    raw = record["raw_model_output"]
    try:
        payload = parse_response(raw or "")
    except ValueError:
        return {"schema_ok": False, "semantic_ok": False, "payload": None}
    return {"schema_ok": True, "semantic_ok": semantic_problem(payload) is None, "payload": payload}


def _case_summary(records: list[dict]) -> dict:
    assessed = [_assess(r) for r in records]
    calls = [r["model_call"] for r in records]
    categories = Counter(r["error"]["category"] for r in records if r["error"])
    statuses = [r["status"] for r in records]
    fit = calls[0].get("context_fit") or {}
    return {
        "calls": len(records),
        "schema_compliant": sum(a["schema_ok"] for a in assessed),
        "semantically_valid": sum(a["semantic_ok"] for a in assessed),
        "valid_decisions": statuses.count("decision"),
        "valid_abstentions": statuses.count("abstention"),
        "empty_decision_errors": categories["empty_decision"],
        "other_invalid_response_errors": categories["invalid_response"],
        "malformed_errors": categories["malformed_response"],
        "runtime_or_context_errors": sum(
            1 for r in records if r["error"] and r["error"]["stage"] in ("model_call", "prompt_construction")
        ),
        "error_details": sorted({r["error"]["detail"][:160] for r in records if r["error"]}),
        "distinct_prompts": len({c["prompt_sha256"] for c in calls}),
        "raw_output_agreement": _agreement([r["raw_model_output"] for r in records]),
        "parsed_output_agreement": _agreement([a["payload"] for a in assessed]),
        "format_outcome_agreement": _agreement([(a["schema_ok"], a["semantic_ok"]) for a in assessed]),
        "status_agreement": _agreement(statuses),
        "decision_agreement": _agreement(
            [(r["status"], (a["payload"] or {}).get("decision")) for r, a in zip(records, assessed)]
        ),
        "raw_output_same_before_and_after_reload":
            {r["raw_model_output"] for r in records[: len(records) // 2]}
            == {r["raw_model_output"] for r in records[len(records) // 2 :]},
        "prompt_tokens": sorted({c.get("prompt_tokens_counted") for c in calls}),
        "runtime_prompt_tokens": sorted({c.get("prompt_tokens_runtime") for c in calls}),
        "response_tokens_min_max": [
            min(c.get("response_tokens") or 0 for c in calls), max(c.get("response_tokens") or 0 for c in calls)
        ],
        "original_prompt_tokens": fit.get("original_prompt_tokens"),
        "passages_excluded": len(fit.get("passage_ids_excluded", [])) if fit else None,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--repeat", type=int, default=10)
    args = parser.parse_args(argv)
    out = args.out.resolve()
    if out.is_relative_to(REPO_ROOT):
        parser.error("--out must be outside the repository")
    if not 2 <= args.repeat <= 20:
        parser.error("--repeat must be between 2 and 20: this is a smoke test")
    out.mkdir(parents=True)  # a fresh directory per run

    model = load_definition(C.BASELINE).model_id
    client = BoundedOllamaClient(model=model)  # shared, so the tokenizer is built once
    retriever = RetrievalAdapter()
    repeated, once, failed = {}, {}, []

    def run(case, configuration, question, extra, kind, repetition):
        scenario = Scenario(
            scenario_id=f"SMOKE-{case}", scenario_type="EMERGENCY_FUND", user_id=USER.user_id,
            question=question, expected_decision_type="EMERGENCY_FUND",
        )
        extra = dict(extra)
        if kind.startswith("real"):
            extra["llm_client"] = client
            if configuration == C.RAG:
                extra.setdefault("retriever", retriever)
        record = run_record(
            configuration, scenario, {USER.user_id: USER}, f"{RUN_ID}-r{repetition:02d}", manifest={}, **extra
        )
        record = {"artifact_label": LABEL, "smoke_case": case, "model_used": kind, "repetition": repetition, **record}
        saved = json.loads(persist_record(record, out).read_text(encoding="utf-8"))
        if (saved["error"] is not None) != (saved["status"] == "error"):
            failed.append(f"{case} r{repetition}: error block does not match status")
        call = saved["model_call"] or {}
        if call.get("prompt_tokens_runtime") not in (None, call.get("prompt_tokens_counted")):
            failed.append(f"{case} r{repetition}: token count differs from runtime")
        if case == "S08" and not call.get("context_fit", {}).get("passage_ids_excluded"):
            failed.append(f"{case} r{repetition}: no passage exclusion recorded")
        print(case, repetition, saved["status"], saved["error"] and saved["error"]["category"], flush=True)
        return saved

    for repetition in range(1, args.repeat + 1):
        if repetition == args.repeat // 2 + 1:
            requests.post(f"{DEFAULT_BASE_URL}/api/generate", json={"model": model, "keep_alive": 0}, timeout=60)
            print("-- model unloaded --", flush=True)
        for case, configuration, question, _, extra, kind in CASES:
            if kind == "real":
                repeated.setdefault(case, []).append(run(case, configuration, question, extra, kind, repetition))

    for case, configuration, question, expected, extra, kind in CASES:
        if kind != "real":
            saved = run(case, configuration, question, extra, kind, 1)
            if saved["status"] not in expected:
                failed.append(f"{case}: status {saved['status']}, expected {expected}")
            once[case] = {
                "configuration": configuration.value, "model": kind, "status": saved["status"],
                "error": saved["error"] and f"{saved['error']['stage']}/{saved['error']['category']}",
            }

    first = next(iter(repeated.values()))[0]["model_call"]
    summary = {
        "artifact_label": LABEL,
        "note": "Output format and repeatability only. Not a measure of financial decision quality.",
        "model_identifier": model,
        "model_digest": first.get("model_digest"),
        "runtime": first.get("runtime"),
        "runtime_settings": first.get("runtime_settings"),
        "response_schema": {"version": SCHEMA_VERSION, "sha256": SCHEMA_SHA256},
        "repetitions": args.repeat,
        "real_model_cases": {
            case: {"configuration": records[0]["configuration"], **_case_summary(records)}
            for case, records in repeated.items()
        },
        "single_run_cases": once,
        "failed_checks": failed,
    }
    (out / "SUMMARY.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("failed checks:", failed or "none")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
