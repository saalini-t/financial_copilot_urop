"""Stage I, Task 24 -- the main five-configuration benchmark driver.

Closes Task 23's blockers 1-2: no driver existed that could run all 5
configurations over the frozen scenario set, and persistence had no safe
resume/skip-existing mechanism.

Reuses `experiments.run_experiment.run_record`'s dispatch, validation and
`run-record-1` schema unchanged -- this module adds only what a multi-
thousand-call batch run needs on top of a single call: pair enumeration,
resumability, atomic writes, infra-failure isolation, and a dry-run mode
that never constructs a real model or retrieval client.

The filesystem is the only progress ledger: "done" means "a verified-valid
run-record-1 file already exists at the expected path" (`is_valid_record`).
There is no separate manifest that could drift from what is actually on
disk.

Usage (never calls a real model without --confirm; see `main`):
    python -m experiments.benchmark dry-run --run-id demo1
    python -m experiments.benchmark execute --run-id main1 \\
        --confirm "RUN THE MAIN BENCHMARK"

`execute` without a matching --confirm stops before any model or retrieval
client is constructed. That flag is a guard against an accidental
invocation, not the researcher's actual decision to authorize the main
benchmark -- see docs/paper_revision/stage_i/
task24_benchmark_execution_infrastructure.md Phase 2.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import traceback
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from experiments.manifest import build_manifest
from experiments.run_experiment import CONFIGS_DIR, load_scenarios, load_users, run_record
from src.agents._llm_client import LLMResponse
from src.agents.registry import DEFINITIONS
from src.models.experiment import ConfigurationName, make_experiment_id
from src.retrieval.evidence import EvidenceBundle, RetrievalStatus, RetrievedEvidence

RESULTS_ROOT = REPO_ROOT / "results" / "benchmark"
ALL_CONFIGURATIONS = list(ConfigurationName)
#: Not researcher authorization -- a guard against an accidental real run.
#: See the module docstring and the Task 24 report, Phase 2.
CONFIRM_PHRASE = "RUN THE MAIN BENCHMARK"
_VALID_STATUSES = {"decision", "abstention", "error"}


class DryRunLLMClient:
    """Never calls a real model. Returns one fixed, schema-valid payload for
    every prompt, so the driver/persistence path can be exercised end to
    end offline. This output must never be reported as a benchmark result."""

    def __init__(self, *_args, **_kwargs):
        pass

    def count_tokens(self, prompt: str) -> int:
        return len(prompt.split())

    def generate(self, prompt: str, temperature: float = 0.0) -> LLMResponse:
        return LLMResponse(
            raw_text='{"decision": "dry-run placeholder", "explanation": "dry-run placeholder", '
            '"abstain": false, "abstention_reason": null}',
            model="dry-run-fixture",
        )


class DryRunRetriever:
    """Never builds the real BM25 corpus. Returns one fixed SUCCESS bundle."""

    def retrieve(self, query: str, top_k: int = 5) -> EvidenceBundle:
        item = RetrievedEvidence(
            evidence_id="dry__p1", document_id="dry", chunk_id="dry__p1",
            retrieved_text="dry-run placeholder", retrieval_score=1.0, retrieval_rank=1,
            retrieval_method="dry-run", corpus_fingerprint="dry-run",
        )
        return EvidenceBundle(
            query=query, status=RetrievalStatus.SUCCESS, evidence=[item],
            total_retrieved=1, corpus_fingerprint="dry-run",
        )


def run_dir(run_id: str, root: Path = RESULTS_ROOT) -> Path:
    return root / run_id


def record_path(run_id: str, configuration: ConfigurationName, scenario_id: str, root: Path = RESULTS_ROOT) -> Path:
    experiment_id = make_experiment_id(configuration, scenario_id, run_id)
    return run_dir(run_id, root) / "records" / configuration.value / f"{experiment_id}.json"


def is_valid_record(path: Path, configuration: ConfigurationName, scenario_id: str, run_id: str) -> bool:
    """True iff `path` holds a complete, correctly-identified run-record-1
    record for exactly this (configuration, scenario_id, run_id). Anything
    else -- missing, truncated/corrupted JSON, or an identity mismatch --
    counts as not-yet-done, so a resumed run retries it rather than
    trusting a file it cannot verify."""
    if not path.is_file():
        return False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        return False
    expected_id = make_experiment_id(configuration, scenario_id, run_id)
    return (
        isinstance(data, dict)
        and data.get("record_schema") == "run-record-1"
        and data.get("experiment_id") == expected_id
        and data.get("configuration") == configuration.value
        and data.get("status") in _VALID_STATUSES
    )


def pending_pairs(
    run_id: str, scenario_ids: list[str], configurations: list[ConfigurationName], root: Path = RESULTS_ROOT
) -> list[tuple[ConfigurationName, str]]:
    """Every (configuration, scenario_id) pair without a verified-valid
    persisted record yet. Calling this again with the same run_id after an
    interruption is how a run resumes -- it never recomputes a pair that
    already has a valid record, and it does retry one that was corrupted,
    truncated, or never attempted."""
    return [
        (configuration, scenario_id)
        for configuration in configurations
        for scenario_id in scenario_ids
        if not is_valid_record(record_path(run_id, configuration, scenario_id, root), configuration, scenario_id, run_id)
    ]


def persist_atomic(
    record: dict, path: Path, *, configuration: ConfigurationName, scenario_id: str, run_id: str
) -> None:
    """Writes the complete record to a temp file in the same directory,
    fsyncs it, then atomically renames it into place (`os.replace`, atomic
    on both POSIX and Windows on the same filesystem). A reader -- or a
    resumed run's `is_valid_record` check -- only ever sees either nothing
    or the complete, valid file; a process killed mid-write leaves only an
    orphaned `.tmp*` file, never a corrupted final one. Refuses to run at
    all if a valid record is already there, so a resumed run can never
    silently overwrite a valid completed result even if a caller mis-filters
    `pending_pairs`."""
    if is_valid_record(path, configuration, scenario_id, run_id):
        raise FileExistsError(f"refusing to overwrite a valid completed record at {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.tmp{os.getpid()}")
    with tmp.open("w", encoding="utf-8") as handle:
        json.dump(record, handle, indent=2, ensure_ascii=False)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, path)


def log_infra_failure(
    run_id: str, configuration: ConfigurationName, scenario_id: str, exc: Exception, root: Path = RESULTS_ROOT
) -> None:
    """Appended, never overwritten -- one line per infrastructure failure
    (anything raised before a valid record could be persisted: a code bug,
    a disk/permission error, an unexpected exception). This is distinct
    from a model-level error, which `run_record` already turns into a
    normal, valid run-record-1 record with status='error' -- that is
    terminal for this pair by the project's existing no-retry policy
    (experiments/baseline_pilot.py's documented rationale). An infra
    failure writes no record at all, so the pair stays pending and is
    retried automatically the next time this run_id is resumed."""
    path = run_dir(run_id, root) / "infra_failures.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(
            json.dumps(
                {
                    "timestamp": time.time(),
                    "configuration": configuration.value,
                    "scenario_id": scenario_id,
                    "exception_type": type(exc).__name__,
                    "exception_detail": str(exc),
                    "traceback": traceback.format_exc(),
                }
            )
            + "\n"
        )


def write_summary(
    run_id: str, scenario_ids: list[str], configurations: list[ConfigurationName], root: Path = RESULTS_ROOT
) -> dict:
    """Scans every requested pair fresh from disk (never trusts in-memory
    state from the current process alone) and reports exactly how complete
    this run is. `complete=False` must never be mistaken for `complete=True`
    by a caller: completeness here means zero missing pairs, full stop."""
    counts = {c.value: {"decision": 0, "abstention": 0, "error": 0, "missing": 0} for c in configurations}
    for configuration in configurations:
        for scenario_id in scenario_ids:
            path = record_path(run_id, configuration, scenario_id, root)
            if is_valid_record(path, configuration, scenario_id, run_id):
                data = json.loads(path.read_text(encoding="utf-8"))
                counts[configuration.value][data["status"]] += 1
            else:
                counts[configuration.value]["missing"] += 1
    infra_path = run_dir(run_id, root) / "infra_failures.jsonl"
    infra_failure_count = 0
    if infra_path.is_file():
        with infra_path.open("r", encoding="utf-8") as handle:
            infra_failure_count = sum(1 for _ in handle)
    total_missing = sum(c["missing"] for c in counts.values())
    summary = {
        "run_id": run_id,
        "scenario_count": len(scenario_ids),
        "configurations": [c.value for c in configurations],
        "total_expected_pairs": len(scenario_ids) * len(configurations),
        "total_missing_pairs": total_missing,
        "complete": total_missing == 0,
        "infra_failure_log_entries": infra_failure_count,
        "counts_by_configuration": counts,
    }
    path = run_dir(run_id, root) / "summary.json"
    path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def run_benchmark(
    *,
    run_id: str,
    scenario_ids: list[str] | None = None,
    configurations: list[ConfigurationName] | None = None,
    authorized: bool = False,
    dry_run: bool = True,
    configs_dir: Path = CONFIGS_DIR,
    root: Path = RESULTS_ROOT,
    users_path: Path | None = None,
    scenarios_path: Path | None = None,
    manifest: dict | None = None,
) -> dict:
    """The one entry point that executes benchmark pairs.

    `dry_run=True` (the default) never constructs a real model client or
    retrieval corpus -- every model-based pair uses `DryRunLLMClient` and
    every RAG-module pair uses `DryRunRetriever`, regardless of what is
    passed for `authorized`. Leaving dry-run requires `authorized=True`,
    checked here before anything else happens; `main()`'s --confirm guard
    is the only thing that sets it from a command line.

    Resumable: call again with the same `run_id` and it continues from
    whatever `pending_pairs` finds outstanding -- a single scenario/
    configuration failure never aborts the loop (see `log_infra_failure`).
    """
    if not dry_run and not authorized:
        raise PermissionError(
            "real execution requires authorized=True; refusing before constructing any model or "
            "retrieval client. This must be set only by main()'s --confirm guard, never by default."
        )

    users_by_id = load_users(users_path) if users_path else load_users()
    scenarios_by_id = load_scenarios(scenarios_path) if scenarios_path else load_scenarios()
    manifest = manifest if manifest is not None else build_manifest()
    configurations = configurations or ALL_CONFIGURATIONS
    scenario_ids = scenario_ids or manifest["scenario_ids"]

    pairs = pending_pairs(run_id, scenario_ids, configurations, root)
    completed = infra_failed = 0
    for configuration, scenario_id in pairs:
        scenario = scenarios_by_id[scenario_id]
        kwargs: dict = {}
        definition = DEFINITIONS[configuration]
        if definition.uses_model:
            kwargs["llm_client"] = DryRunLLMClient() if dry_run else None
        if definition.modules.use_rag:
            kwargs["retriever"] = DryRunRetriever() if dry_run else None
        try:
            record = run_record(
                configuration, scenario, users_by_id, run_id, manifest=manifest, configs_dir=configs_dir, **kwargs
            )
            path = record_path(run_id, configuration, scenario_id, root)
            persist_atomic(record, path, configuration=configuration, scenario_id=scenario_id, run_id=run_id)
            completed += 1
        except Exception as exc:  # noqa: BLE001 -- isolate one pair's failure from the whole run (Phase 4)
            log_infra_failure(run_id, configuration, scenario_id, exc, root)
            infra_failed += 1

    summary = write_summary(run_id, scenario_ids, configurations, root)
    summary.update(
        pairs_attempted_this_call=len(pairs),
        completed_this_call=completed,
        infra_failures_this_call=infra_failed,
        dry_run=dry_run,
    )
    return summary


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="mode", required=True)

    def add_common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--run-id", required=True)
        p.add_argument(
            "--scenario-ids-file", default=None,
            help="JSON file holding a list of scenario IDs. Default: every scenario in the frozen manifest.",
        )
        p.add_argument(
            "--configurations", nargs="+", default=None, choices=[c.value for c in ConfigurationName],
            help="Default: all five.",
        )

    add_common(sub.add_parser("dry-run", help="Never calls a real model or retrieval corpus."))
    execute_parser = sub.add_parser("execute", help="Calls the real model/retriever. Requires --confirm.")
    add_common(execute_parser)
    execute_parser.add_argument(
        "--confirm", default=None,
        help=f'Must be exactly "{CONFIRM_PHRASE}". A guard against an accidental invocation, not the '
        f"researcher's actual authorization decision.",
    )

    args = parser.parse_args(argv)
    scenario_ids = json.loads(Path(args.scenario_ids_file).read_text(encoding="utf-8")) if args.scenario_ids_file else None
    configurations = [ConfigurationName(c) for c in args.configurations] if args.configurations else None

    if args.mode == "dry-run":
        summary = run_benchmark(run_id=args.run_id, scenario_ids=scenario_ids, configurations=configurations, dry_run=True)
    else:
        if args.confirm != CONFIRM_PHRASE:
            print(
                f"Refusing to execute: --confirm must be exactly {CONFIRM_PHRASE!r}. No model or retrieval "
                "client was constructed. Passing this flag is a guard, not the researcher's authorization "
                "decision -- see docs/paper_revision/stage_i/task24_benchmark_execution_infrastructure.md."
            )
            raise SystemExit(2)
        summary = run_benchmark(
            run_id=args.run_id, scenario_ids=scenario_ids, configurations=configurations,
            authorized=True, dry_run=False,
        )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
