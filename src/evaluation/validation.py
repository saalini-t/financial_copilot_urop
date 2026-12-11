"""Phase 2 (independent output validation) for the baseline pilot.

Validates the official run's records against the approved 35-scenario
sample and the frozen ExperimentOutput contract. Never repairs, overwrites,
or rewrites a raw output -- a record found invalid is reported as invalid,
not corrected.
"""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, field
from pathlib import Path

from pydantic import ValidationError

from src.evaluation.pilot_loader import ALL_PILOT_SCENARIO_IDS, PilotRecord
from src.models.response import ExperimentOutput


@dataclass
class ScenarioValidation:
    scenario_id: str
    is_approved: bool
    has_raw_output: bool
    has_parsed_output: bool
    has_execution_metadata: bool
    raw_output_sha256: str | None
    experiment_id_consistent: bool  # raw/parsed/metadata all agree on experiment_id, when present
    schema_valid: bool
    schema_error: str | None
    decision_status: str  # "decision" | "abstention" | "invalid" | "missing"
    notes: list[str] = field(default_factory=list)


def _sha256_of_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def validate_scenario(scenario_id: str, record: PilotRecord | None, raw_path: Path | None) -> ScenarioValidation:
    notes: list[str] = []
    is_approved = scenario_id in ALL_PILOT_SCENARIO_IDS
    if not is_approved:
        notes.append("scenario_id is not in the approved 35-scenario sample")

    if record is None:
        return ScenarioValidation(
            scenario_id=scenario_id,
            is_approved=is_approved,
            has_raw_output=False,
            has_parsed_output=False,
            has_execution_metadata=False,
            raw_output_sha256=None,
            experiment_id_consistent=False,
            schema_valid=False,
            schema_error="no record found in raw_outputs/, parsed_outputs/, or execution_metadata/",
            decision_status="missing",
            notes=notes,
        )

    has_raw = record.raw_output is not None
    has_parsed = record.parsed_output is not None
    has_meta = record.execution_metadata is not None
    if not has_raw:
        notes.append("missing raw_outputs/ record")
    if not has_parsed:
        notes.append("missing parsed_outputs/ record")
    if not has_meta:
        notes.append("missing execution_metadata/ record")

    raw_sha256 = None
    if raw_path is not None and raw_path.exists():
        raw_sha256 = _sha256_of_text(raw_path.read_text(encoding="utf-8"))

    experiment_ids = {
        x.get("experiment_id")
        for x in (record.raw_output, record.execution_metadata)
        if x is not None and x.get("experiment_id") is not None
    }
    if record.parsed_output is not None and record.parsed_output.get("experiment_id") is not None:
        experiment_ids.add(record.parsed_output["experiment_id"])
    experiment_id_consistent = len(experiment_ids) <= 1
    if not experiment_id_consistent:
        notes.append(f"experiment_id disagrees across records: {sorted(experiment_ids)}")

    schema_valid = False
    schema_error = None
    decision_status = "invalid"
    if has_raw:
        try:
            output = ExperimentOutput.model_validate(record.raw_output)
            schema_valid = True
            decision_status = "abstention" if output.abstention else "decision"
        except ValidationError as exc:
            schema_error = str(exc)
            decision_status = "invalid"
    else:
        schema_error = "no raw_output to validate"
        decision_status = "missing"

    return ScenarioValidation(
        scenario_id=scenario_id,
        is_approved=is_approved,
        has_raw_output=has_raw,
        has_parsed_output=has_parsed,
        has_execution_metadata=has_meta,
        raw_output_sha256=raw_sha256,
        experiment_id_consistent=experiment_id_consistent,
        schema_valid=schema_valid,
        schema_error=schema_error,
        decision_status=decision_status,
        notes=notes,
    )


@dataclass
class CoverageReport:
    approved_count: int
    present_count: int
    missing_scenario_ids: list[str]
    unauthorized_scenario_ids: list[str]
    duplicate_scenario_ids: list[str]
    all_covered: bool


def check_coverage(records: dict[str, PilotRecord]) -> CoverageReport:
    """records is keyed by scenario_id already (src.evaluation.pilot_loader.load_pilot_records),
    so "duplicate" means a raw_outputs/ directory containing two files whose
    scenario_id field is the same -- checked by the caller via raw file count
    vs. unique scenario_id count, not detectable from this dict alone."""
    approved = set(ALL_PILOT_SCENARIO_IDS)
    present = set(records.keys())
    missing = sorted(approved - present)
    unauthorized = sorted(present - approved)
    return CoverageReport(
        approved_count=len(approved),
        present_count=len(present & approved),
        missing_scenario_ids=missing,
        unauthorized_scenario_ids=unauthorized,
        duplicate_scenario_ids=[],
        all_covered=(len(missing) == 0 and len(unauthorized) == 0),
    )


def find_duplicate_scenario_ids(raw_dir: Path) -> list[str]:
    """Detects two or more raw_outputs/ files reporting the same scenario_id
    (a true duplicate, distinct from two files simply existing -- file names
    are experiment_id-based, not scenario_id-based, so this can't be caught
    by filename alone)."""
    from collections import Counter

    from src.utils import load_json

    counts = Counter(load_json(f)["scenario_id"] for f in raw_dir.glob("*.json"))
    return sorted(sid for sid, n in counts.items() if n > 1)


def validate_all(run_dir: Path, records: dict[str, PilotRecord]) -> list[ScenarioValidation]:
    raw_dir = run_dir / "raw_outputs"
    raw_path_by_scenario = {}
    for f in raw_dir.glob("*.json"):
        from src.utils import load_json

        sid = load_json(f)["scenario_id"]
        raw_path_by_scenario[sid] = f

    results = []
    for sid in sorted(set(ALL_PILOT_SCENARIO_IDS) | set(records.keys())):
        record = records.get(sid)
        results.append(validate_scenario(sid, record, raw_path_by_scenario.get(sid)))
    return results


def validation_summary(results: list[ScenarioValidation]) -> dict:
    total = len(results)
    return {
        "total_scenarios_checked": total,
        "approved": sum(1 for r in results if r.is_approved),
        "schema_valid": sum(1 for r in results if r.schema_valid),
        "decision_status_counts": {
            status: sum(1 for r in results if r.decision_status == status)
            for status in ("decision", "abstention", "invalid", "missing")
        },
        "experiment_id_inconsistencies": [r.scenario_id for r in results if not r.experiment_id_consistent],
        "scenarios_with_notes": {r.scenario_id: r.notes for r in results if r.notes},
    }


def to_jsonable(results: list[ScenarioValidation]) -> list[dict]:
    return [asdict(r) for r in results]
