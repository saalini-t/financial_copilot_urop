"""Stage C test: the retrieval subsystem must stay usable by future agents
without coupling retrieval to the oracle, baseline, decision engine, or any
other experiment-specific code (Stage C, section 2). Verified by AST, the
same pattern already used for the decision-engine/oracle isolation checks
in Stages A and B."""

from __future__ import annotations

import ast
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
FORBIDDEN_PREFIXES = ("src.decision", "src.decision_engine", "src.agents")


def test_retrieval_subsystem_imports_only_itself_and_third_party():
    retrieval_dir = REPO_ROOT / "src" / "retrieval"
    py_files = list(retrieval_dir.glob("*.py"))
    assert py_files, "expected at least one file directly under src/retrieval/"

    for path in py_files:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith(FORBIDDEN_PREFIXES), (
                        f"{path} imports {alias.name} -- src/retrieval/ must stay decoupled "
                        "from the oracle, baseline, and decision engine"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith(FORBIDDEN_PREFIXES), (
                    f"{path} imports from {node.module} -- src/retrieval/ must stay decoupled "
                    "from the oracle, baseline, and decision engine"
                )
