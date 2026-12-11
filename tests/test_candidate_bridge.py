"""Stage A tests: the evaluation-only candidate bridge. Verifies mapped and
unmapped lookups, determinism, catalogue-accurate coverage counts, and the
isolation guarantee that no inference-path module (src/agents/, src/decision_engine/)
ever imports this evaluation-side module.
"""

from __future__ import annotations

import ast
from pathlib import Path

from src.evaluation.candidate_bridge import (
    CANDIDATE_BRIDGE,
    BridgeMappingStatus,
    bridge,
    coverage_summary,
)
from src.models.candidate import CANDIDATE_CATALOGUE
from src.models.scenario import ScenarioType

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_known_mapped_candidate():
    result = bridge(ScenarioType.EMERGENCY_FUND, "build_to_3_months")
    assert result.status == BridgeMappingStatus.MAPPED
    assert result.oracle_candidate_id == "BUILD_TO_3_MONTHS"


def test_known_unmapped_candidate_is_explicit_not_a_guess():
    result = bridge(ScenarioType.INVESTMENT_ALLOCATION, "preserve_liquidity")
    assert result.status == BridgeMappingStatus.UNMAPPED
    assert result.oracle_candidate_id is None


def test_unknown_candidate_id_is_unmapped_not_an_exception():
    result = bridge(ScenarioType.BUDGETING, "not_a_real_candidate_id")
    assert result.status == BridgeMappingStatus.UNMAPPED
    assert result.oracle_candidate_id is None


def test_bridge_is_deterministic_across_repeated_calls():
    results = [bridge(ScenarioType.RETIREMENT, "delay_retirement") for _ in range(5)]
    assert all(r.oracle_candidate_id == "EXTEND_RETIREMENT_HORIZON" for r in results)
    assert len({r.status for r in results}) == 1


def test_every_mapping_table_entry_is_a_real_catalogue_id():
    # Catches typos/stale entries if src/models/candidate.py's catalogue changes.
    for scenario_type, mapping in CANDIDATE_BRIDGE.items():
        real_ids = set(CANDIDATE_CATALOGUE[scenario_type])
        for copilot_id in mapping:
            assert copilot_id in real_ids, f"{copilot_id} is not in CANDIDATE_CATALOGUE[{scenario_type}]"


def test_coverage_summary_matches_catalogue_counts_exactly():
    summary = coverage_summary()
    for scenario_type, candidate_ids in CANDIDATE_CATALOGUE.items():
        entry = summary[scenario_type.value]
        assert entry["total"] == len(candidate_ids)
        assert entry["mapped"] + entry["unmapped"] == entry["total"]
        assert set(entry["unmapped_ids"]) == set(candidate_ids) - set(CANDIDATE_BRIDGE.get(scenario_type, {}))


def test_coverage_summary_reports_six_total_unmapped_candidates():
    # Fixes the known current state (17 mapped / 6 unmapped of 23) so a
    # silent, undocumented change to CANDIDATE_BRIDGE is caught by CI.
    summary = coverage_summary()
    total_unmapped = sum(entry["unmapped"] for entry in summary.values())
    total_mapped = sum(entry["mapped"] for entry in summary.values())
    assert total_unmapped == 6
    assert total_mapped == 17


def test_no_inference_path_module_imports_the_bridge():
    forbidden_dirs = [REPO_ROOT / "src" / "agents", REPO_ROOT / "src" / "decision_engine"]
    for directory in forbidden_dirs:
        for path in directory.rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module:
                    assert "evaluation.candidate_bridge" not in node.module, (
                        f"{path} imports {node.module} -- the evaluation-only bridge "
                        "must never be reachable from the inference path"
                    )
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        assert "evaluation.candidate_bridge" not in alias.name, (
                            f"{path} imports {alias.name} -- the evaluation-only bridge "
                            "must never be reachable from the inference path"
                        )
