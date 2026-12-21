"""Generates reports/figures/architecture_diagram.pdf -- the system
architecture figure for the progress report (report structure Section 3 /
Page 3). Built from matplotlib (already a project dependency) rather than
LaTeX/TikZ, since no LaTeX toolchain is installed in this environment; see
reports/build_report.py's module docstring for the full tooling note.

Every box and arrow here reflects a component actually found in the
repository during the inspection for this report (src/, docs/, configs/,
tests/) -- not an idealized target architecture. Solid border/arrow =
implemented and test-verified. Dashed border/arrow = planned, stubbed, or
not yet connected. Re-run this script directly to regenerate the figure:

    python reports/figures/architecture_diagram.py

Layout, top to bottom: frozen benchmark -> ExperimentInput -> the five
configuration boxes -> four columns of supporting components (one column per
configuration that currently has something real wired under it: BASELINE/L1,
RAG/L2, the two profile-aware configs/L3, FULL_COPILOT/L4) -> L5 explanation/
governance and the evaluation engine at the bottom, fed by a single labeled
arrow rather than one line per configuration, to keep the figure readable.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle

IMPLEMENTED = {"facecolor": "#e8f3ec", "edgecolor": "#1b7a43", "linestyle": "solid", "linewidth": 1.6}
PLANNED = {"facecolor": "#f5f5f5", "edgecolor": "#555555", "linestyle": "dashed", "linewidth": 1.3}
ORACLE = {"facecolor": "#eaf0fb", "edgecolor": "#2f4f8f", "linestyle": "solid", "linewidth": 1.6}

ARROW_DONE = {"color": "#1b7a43", "linestyle": "solid", "linewidth": 1.6}
ARROW_PLANNED = {"color": "#888888", "linestyle": "dashed", "linewidth": 1.2}


def box(ax, xy, w, h, text, style, fontsize=7.6, weight="normal"):
    x, y = xy
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.02,rounding_size=0.07",
        facecolor=style["facecolor"], edgecolor=style["edgecolor"],
        linestyle=style["linestyle"], linewidth=style["linewidth"],
        zorder=2,
    )
    ax.add_patch(patch)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fontsize, weight=weight, zorder=3)
    return (x, y, w, h)


def _center(b):
    x, y, w, h = b
    return x + w / 2, y + h / 2


def arrow(ax, b_from, b_to, style, label=None, label_dx=0.0, label_dy=0.0):
    x1, y1, w1, h1 = b_from
    x2, y2, w2, h2 = b_to
    cx1, cy1 = _center(b_from)
    cx2, cy2 = _center(b_to)
    dx, dy = cx2 - cx1, cy2 - cy1
    horizontal_gap = abs(dx) - (w1 + w2) / 2
    vertical_gap = abs(dy) - (h1 + h2) / 2

    if vertical_gap >= horizontal_gap:
        start, end = ((cx1, y1 + h1), (cx2, y2)) if dy >= 0 else ((cx1, y1), (cx2, y2 + h2))
    else:
        start, end = ((x1 + w1, cy1), (x2, cy2)) if dx >= 0 else ((x1, cy1), (x2 + w2, cy2))

    a = FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=11, zorder=1,
                         color=style["color"], linestyle=style["linestyle"], linewidth=style["linewidth"])
    ax.add_patch(a)
    if label:
        mx, my = (start[0] + end[0]) / 2 + label_dx, (start[1] + end[1]) / 2 + label_dy
        ax.text(mx, my, label, ha="center", va="center", fontsize=6.2, color=style["color"], style="italic",
                 bbox=dict(boxstyle="round,pad=0.12", facecolor="white", edgecolor="none", alpha=0.9), zorder=4)


def build_figure(output_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(13.5, 7.6))
    ax.set_xlim(0, 13.5)
    ax.set_ylim(0, 7.6)
    ax.axis("off")
    ax.set_title(
        "Explainable Financial Copilot -- Implemented vs. Planned Architecture (as of this inspection)",
        fontsize=12, weight="bold", pad=10,
    )

    # ---------------------------------------------------------------- Row 1
    b_benchmark = box(ax, (0.3, 6.65), 3.9, 0.75,
                       "Synthetic benchmark (frozen)\n1,000 users / 5,000 scenarios /\n5,000 ground-truth records -- seed 42",
                       IMPLEMENTED, fontsize=7.3)
    b_input = box(ax, (4.5, 6.65), 3.9, 0.75,
                   "build_experiment_input()\n-> ExperimentInput\n(one frozen schema, same for all 5 configs)",
                   IMPLEMENTED, fontsize=7.0)
    b_oracle = box(ax, (8.7, 6.65), 4.4, 0.75,
                    "Deterministic ground-truth engine\n(src/decision/) -- independent oracle,\nnot called by any agent configuration",
                    ORACLE, fontsize=6.9)
    arrow(ax, b_benchmark, b_input, ARROW_DONE)
    arrow(ax, b_benchmark, b_oracle, ARROW_DONE)

    # ---------------------------------------------------------------- Row 3: five configurations
    config_y, config_h, config_w, gap = 5.15, 1.15, 2.42, 0.17
    x0 = 0.4
    configs = [
        ("BASELINE\nIMPLEMENTED + TESTED\nreal qwen2.5:3b call", IMPLEMENTED),
        ("RAG\nSTUB (contract only)", PLANNED),
        ("PERSONALIZED_LITE\nAPPROVED -- NOT IN CODE", PLANNED),
        ("PERSONALIZED\nSTUB (contract only)", PLANNED),
        ("FULL_COPILOT\nSTUB (contract only)", PLANNED),
    ]
    config_boxes = []
    for i, (label, style) in enumerate(configs):
        bx = x0 + i * (config_w + gap)
        b = box(ax, (bx, config_y), config_w, config_h, label, style, fontsize=7.4, weight="bold")
        config_boxes.append(b)
        arrow(ax, b_input, b, ARROW_DONE if i == 0 else ARROW_PLANNED)

    # ---------------------------------------------------------------- Row 4: supporting components, one column per configuration
    col_y, col_h = 2.95, 1.75
    # Column 1 (under BASELINE) -- L1 Generative Substrate
    b_ollama = box(ax, (0.4, col_y + 0.95), config_w, 0.72, "L1: Ollama (local)\nqwen2.5:3b\nsrc/agents/_llm_client.py", IMPLEMENTED, fontsize=6.9)
    b_prompt = box(ax, (0.4, col_y), config_w, 0.72, "Versioned prompt\nbaseline_v1.txt (question-only)", IMPLEMENTED, fontsize=6.9)
    arrow(ax, b_ollama, b_prompt, ARROW_DONE)
    arrow(ax, b_ollama, config_boxes[0], ARROW_DONE, label="real inference", label_dx=0.65)

    # Column 2 (under RAG) -- L2 Grounding
    bx2 = x0 + (config_w + gap)
    b_corpus = box(ax, (bx2, col_y + 0.95), config_w, 0.72, "L2: Financial corpus\n5 audited NCFE/AMFI docs", IMPLEMENTED, fontsize=6.9)
    b_bm25 = box(ax, (bx2, col_y), config_w, 0.72, "PyMuPDF + per-page chunking\n-> BM25Okapi index (60 chunks)\nsrc/retrieval/ -- standalone, tested", IMPLEMENTED, fontsize=6.5)
    arrow(ax, b_corpus, b_bm25, ARROW_DONE)
    arrow(ax, b_bm25, config_boxes[1], ARROW_PLANNED, label="NOT YET INTEGRATED", label_dx=0.75)

    # Column 3+4 (under PERSONALIZED_LITE / PERSONALIZED) -- L3 Personalization
    bx3 = x0 + 2 * (config_w + gap)
    bx4 = x0 + 3 * (config_w + gap)
    b_profile = box(ax, (bx3, col_y + 0.95), config_w, 0.72, "L3: User profile schema\n(src/models/user.py)\n1,000 synthetic profiles", IMPLEMENTED, fontsize=6.7)
    b_pers_engine = box(ax, (bx3, col_y), config_w, 0.72, "Personalization engine\n(src/personalization/) -- empty", PLANNED, fontsize=6.7)
    arrow(ax, b_profile, b_pers_engine, ARROW_PLANNED)
    arrow(ax, b_pers_engine, config_boxes[2], ARROW_PLANNED)
    arrow(ax, b_pers_engine, config_boxes[3], ARROW_PLANNED)

    # Column 5 (under FULL_COPILOT) -- L4 Reasoning & Action extras
    bx5 = x0 + 4 * (config_w + gap)
    b_tools = box(ax, (bx5, col_y + 0.95), config_w, 0.72, "L4: Deterministic financial\ntools (src/tools/) -- empty", PLANNED, fontsize=6.7)
    b_constraints = box(ax, (bx5, col_y), config_w, 0.72, "Hard constraints / abstention\n(src/constraints/) -- empty", PLANNED, fontsize=6.7)
    arrow(ax, b_tools, config_boxes[4], ARROW_PLANNED)
    arrow(ax, b_constraints, config_boxes[4], ARROW_PLANNED)

    # ---------------------------------------------------------------- Row 5: L5 + evaluation (fed by one summary arrow, not five)
    b_artifact = box(ax, (1.2, 0.95), 3.4, 0.75, "L5: Artifact / Evidence schema\n(src/models/artifacts.py) -- frozen,\nimplemented (every ExperimentOutput)", IMPLEMENTED, fontsize=6.9)
    b_explain = box(ax, (5.1, 0.95), 3.3, 0.75, "Explanation engine + audit logger\n(src/explanation/, src/audit/) -- empty", PLANNED, fontsize=6.9)
    b_eval = box(ax, (8.9, 0.95), 4.1, 0.75, "Evaluation engine -- D1 Correctness, D2 Faithfulness,\nD3 Personalization, D4 Abstention, D5 Governance\n(src/evaluation/) -- empty, no metric computed yet", PLANNED, fontsize=6.6)
    arrow(ax, b_artifact, b_explain, ARROW_PLANNED)

    # One summary arrow from the configuration row down to Artifact, instead of five crossing lines.
    mid_config_x = x0 + 2 * (config_w + gap) + config_w / 2
    b_midpoint_source = (mid_config_x - 0.8, col_y - 0.05, 1.6, 0.02)
    arrow(ax, b_midpoint_source, b_artifact, ARROW_PLANNED,
          label="every configuration's ExperimentOutput carries Artifacts (schema only --\nreal retrieval/tool/constraint traces exist only where the component above is implemented)",
          label_dx=1.2, label_dy=0.0)
    arrow(ax, b_oracle, b_eval, ARROW_PLANNED, label="scores decisions against\n(not yet run)", label_dx=0.0, label_dy=-0.55)

    # ---------------------------------------------------------------- Legend
    box(ax, (0.4, 0.3), 0.45, 0.32, "", IMPLEMENTED, fontsize=1)
    ax.text(1.0, 0.46, "implemented & tested", fontsize=8.2, va="center")
    box(ax, (3.6, 0.3), 0.45, 0.32, "", PLANNED, fontsize=1)
    ax.text(4.2, 0.46, "planned / stub / not connected", fontsize=8.2, va="center")
    box(ax, (7.8, 0.3), 0.45, 0.32, "", ORACLE, fontsize=1)
    ax.text(8.4, 0.46, "independent oracle (frozen reference)", fontsize=8.2, va="center")

    fig.tight_layout()
    dpi = 220 if output_path.suffix.lower() == ".png" else None
    fig.savefig(output_path, bbox_inches="tight", dpi=dpi)
    plt.close(fig)


if __name__ == "__main__":
    out_dir = Path(__file__).resolve().parent
    pdf_path = out_dir / "architecture_diagram.pdf"
    png_path = out_dir / "architecture_diagram.png"
    build_figure(pdf_path)
    build_figure(png_path)  # raster copy for embedding into the report (reportlab's Image flowable needs a raster)
    print(f"Wrote {pdf_path}")
    print(f"Wrote {png_path}")
