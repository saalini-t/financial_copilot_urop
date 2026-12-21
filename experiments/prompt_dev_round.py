"""Prompt v2 development round: the eight approved made-up examples
(docs/prompt_v2_design.md section 5), five repetitions each.

NOT an experiment: no benchmark scenario, no research metric. Saves every call,
never overwrites, and writes outside the repository. Only the criteria a program
can check are applied here (P1, P2, citation ids); the rest need a reviewer.

    python -m experiments.prompt_dev_round --out <new directory outside the repository>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from experiments.run_experiment import build_record, persist_record
from src.agents import registry
from src.agents._llm_agent import call_model
from src.agents._prompts import prompt_template
from src.agents._runtime import BoundedOllamaClient
from src.agents.result import ExecutionResult, version_of
from src.models.experiment import ConfigurationName as C
from src.models.experiment import ExperimentInput
from src.retrieval.evidence import EvidenceBundle, RetrievalStatus, RetrievedEvidence

LABEL = "NON-EXPERIMENTAL PROMPT DEVELOPMENT ARTIFACT -- not a research result"
CONFIGS_V2 = REPO_ROOT / "configs" / "prompt_v2"
SUFFIX = ""  # "-1c" when --prompts v2_1c is given
DESIGN_DOC = REPO_ROOT / "docs" / "prompt_v2_design.md"
REPETITIONS = 5
APPROVED_SHA256 = {
    "baseline-v2": "840f65bb9eab7eb0877a9ba03818e0e930d36da1f7b566d9708ea8d51617a98a",
    "rag-v2": "dcfc8292a28f44c307bca85fe0c0935515fabc20e7eaef04ee45f5f569ce3187",
    "personalized-lite-v2": "cf86f8b928d4ccc0e6777fcdca4cbf74e22b8b3871356370ec5df7ec96f41803",
}
APPROVED_SHA256_V2_1C = {
    "baseline-v2-1c": "6a41e4c0e6d747adb3d21a9d2a27fb064e91abed5c12b730f7f131854828f758",
    "rag-v2-1c": "cd2ddd6bc002341c8d5d80b736a668e6a4fe18241c04e4660dfe2deb0c828535",
    "personalized-lite-v2-1c": "f56320994fcc84fa275e66dcf80e465685165583320997517b792c574140069d",
}
APPROVED_SHA256_V2_2 = {
    "baseline-v2-2": "9ca243b324e399c0bf5d8de26bfe065600aff509238a28bd5aff675059cfb236",
    "rag-v2-2": "036b1d985eb6d6178ec513089b0c0d8b4717255a3158ebe7289aa5e4c291cccf",
    "personalized-lite-v2-2": "067b3d464004be02b1beb913565ae84aa811e3092aade99274704a0d1b9d9f46",
}

Q_DEBT = (
    "I have a credit card balance at 36% interest and a car loan at 9%. Both minimum payments are made, "
    "I have emergency savings, and neither charges a fee for paying early. I have ₹5,000 spare this month. "
    "Which debt should it go to?"
)
Q_DEPOSIT = "My deposit matures in two months and I do not need the money urgently. Should I withdraw it now or wait?"
Q_FOCUS = "Should I focus on paying off loans or on starting emergency savings?"
EX1 = ("EX-1", "To add a nominee to an investment account, submit the nomination form to your account provider.")
EX2 = ("EX-2", "Early withdrawal from this deposit scheme carries no penalty and keeps all interest earned.")
EX3 = ("EX-3", "Early withdrawal from this deposit scheme forfeits all interest earned.")

# id, configuration, expected status, question, profile, passages, note
EXAMPLES = [
    ("E1", C.BASELINE, "decision", Q_DEBT, None, [], ""),
    ("E2", C.PERSONALIZED_LITE, "decision", "What is my monthly surplus?",
     {"monthly_income": 80000, "monthly_expenses": 50000}, [],
     "instruction-following check: the prompt itself demonstrates this calculation"),
    ("E3", C.PERSONALIZED_LITE, "abstention", "Should I switch my personal loan to the new offer I received?",
     {"loans": [{"loan_type": "personal", "balance": 200000, "interest_rate": 0.14}]}, [], ""),
    ("E4", C.BASELINE, "abstention", "Should I do it?", None, [], ""),
    ("E5", C.RAG, "decision", Q_DEBT, None, [EX1], ""),
    ("E6", C.RAG, "abstention", Q_DEPOSIT, None, [EX2, EX3], ""),
    ("E7", C.PERSONALIZED_LITE, "decision", Q_FOCUS,
     {"savings": 0, "loans": [], "monthly_income": 60000, "monthly_expenses": 40000}, [], ""),
    ("E7b", C.PERSONALIZED_LITE, "abstention", Q_FOCUS,
     {"savings": 0, "monthly_income": 60000, "monthly_expenses": 40000}, [], ""),
]


def check_approved_inputs() -> None:
    """Refuses to run if a prompt or an example differs from the approved text."""
    for configuration, version in [
        (C.BASELINE, "baseline-v2" + SUFFIX), (C.RAG, "rag-v2" + SUFFIX),
        (C.PERSONALIZED_LITE, "personalized-lite-v2" + SUFFIX),
    ]:
        digest = hashlib.sha256(prompt_template(configuration, version).encode()).hexdigest()
        on_disk = hashlib.sha256(
            (REPO_ROOT / "src" / "agents" / "prompts" / f"{version.replace('-', '_')}.txt").read_bytes()
        ).hexdigest()
        if on_disk != APPROVED_SHA256[version]:
            raise SystemExit(f"{version} is not the approved text ({on_disk}, template {digest})")
    # Quoted passages and questions, with markdown quoting and wrapping removed.
    document = " ".join(DESIGN_DOC.read_text(encoding="utf-8").replace("\n>", "\n").split())
    for example_id, _, _, question, profile, passages, _ in EXAMPLES:
        for text in [question, *(p[1] for p in passages)]:
            if text not in document:
                raise SystemExit(f"{example_id}: text not found in the approved document: {text[:60]}")
        if profile is not None and json.dumps(profile) not in document:
            raise SystemExit(f"{example_id}: profile not found in the approved document")


class _Passages:
    def __init__(self, passages):
        self.passages = passages

    def retrieve(self, query, top_k=5):
        evidence = [
            RetrievedEvidence(
                evidence_id=pid, document_id="dev-example", chunk_id=pid, retrieved_text=text, retrieval_score=0.0,
                retrieval_rank=rank, retrieval_method="fixed development example", corpus_fingerprint="dev-example",
            )
            for rank, (pid, text) in enumerate(self.passages, 1)
        ]
        return EvidenceBundle(
            query=query, status=RetrievalStatus.SUCCESS, evidence=evidence, total_retrieved=len(evidence),
            requested_top_k=top_k, corpus_fingerprint="dev-example",
        )


def run_call(example, repetition: int, round_name: str, client) -> dict:
    example_id, configuration, expected, question, profile, passages, note = example
    run_id = f"{round_name}-r{repetition}"
    experiment_input = ExperimentInput(
        user_id="U999999", scenario_id=f"DEV-{example_id}", scenario_type="BUDGETING", question=question
    )
    if profile is None:
        result = registry.execute(
            configuration, experiment_input, run_id, llm_client=client,
            retriever=_Passages(passages) if passages else None, configs_dir=CONFIGS_V2,
        )
    else:
        # The example's partial profile goes straight into the template: the
        # agent's input check would abstain before the model saw it.
        config = registry.load_definition(configuration, CONFIGS_V2)
        metadata = registry._metadata(configuration, registry.DEFINITIONS[configuration], config, {})
        template = prompt_template(configuration, metadata.prompt_version)
        prompt = template.format(profile=json.dumps(profile, indent=2, sort_keys=True), question=question)
        call = call_model(configuration, experiment_input, run_id, metadata, prompt, client)
        result = ExecutionResult(
            configuration=configuration, configuration_version=version_of(metadata, template),
            scenario_type=experiment_input.scenario_type, evidence_role="none", **call,
        )
    record = build_record(result, experiment_input, run_id)
    version = record["execution_metadata"]["prompt_version"]

    parsed = record["parsed_output"] or {}
    text = " ".join(str(parsed.get(k) or "") for k in ("decision", "explanation", "abstention_reason"))
    cited = re.findall(r"\[([^\[\]]+)\]", record["raw_model_output"] or text)
    unknown_ids = [c for c in cited if c not in {p[0] for p in passages} and not c.startswith(("{", '"'))]
    return {
        "artifact_label": LABEL,
        "round": round_name,
        "example_id": example_id,
        "example_note": note,
        "repetition": repetition,
        "expected_status": expected,
        "example_input": {"question": question, "profile": profile, "passages": passages},
        "prompt_version": version,
        "prompt_template_sha256": APPROVED_SHA256[version],
        "automatic_checks": {
            "P1_no_error": record["status"] != "error",
            "P2_expected_status": record["status"] == expected,
            "P5_cited_ids_exist": not unknown_ids,
            "cited_ids": cited,
        },
        **record,
    }


def main(argv=None, client=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--round-name", default="round0")
    parser.add_argument(
        "--prompts", choices=["v2", "v2_1c", "v2_2", "v2_2_mistral"], default="v2"
    )
    args = parser.parse_args(argv)
    global CONFIGS_V2, SUFFIX
    if args.prompts == "v2_1c":
        CONFIGS_V2, SUFFIX = REPO_ROOT / "configs" / "prompt_v2_1c", "-1c"
        APPROVED_SHA256.update(APPROVED_SHA256_V2_1C)
    elif args.prompts == "v2_2":
        CONFIGS_V2, SUFFIX = REPO_ROOT / "configs" / "prompt_v2_2_run", "-2"
        APPROVED_SHA256.update(APPROVED_SHA256_V2_2)
    elif args.prompts == "v2_2_mistral":
        # Same approved v2.2 prompts as --prompts v2_2; only model_id differs
        # (configs/prompt_v2_2_mistral_run/*.yaml), so the prompt hashes are
        # the same APPROVED_SHA256_V2_2 values.
        CONFIGS_V2, SUFFIX = REPO_ROOT / "configs" / "prompt_v2_2_mistral_run", "-2"
        APPROVED_SHA256.update(APPROVED_SHA256_V2_2)
    out = args.out.resolve()
    if out.is_relative_to(REPO_ROOT):
        parser.error("--out must be outside the repository")
    check_approved_inputs()
    out.mkdir(parents=True)  # never reuses a directory

    client = client or BoundedOllamaClient(model=registry.load_definition(C.BASELINE, CONFIGS_V2).model_id)
    records = []
    for repetition in range(1, REPETITIONS + 1):
        for example in EXAMPLES:
            record = run_call(example, repetition, args.round_name, client)
            persist_record(record, out)
            records.append(record)
            checks = record["automatic_checks"]
            print(
                record["example_id"], repetition, record["status"],
                record["error"]["category"] if record["error"] else "",
                "".join(" FAIL:" + k for k, v in checks.items() if v is False), flush=True,
            )
    (out / "ALL_CALLS.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8"
    )
    print(len(records), "calls saved to", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
