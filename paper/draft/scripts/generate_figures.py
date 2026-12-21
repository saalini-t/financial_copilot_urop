"""Generates Figures 2-8 for paper/draft/ from the actual evaluation
artifacts under results/evaluation/baseline_pilot/ (Figures 5, 6, 8) or
from the documented, verified implementation/design state (Figures 2, 3,
4, 7 -- conceptual, no fabricated numbers). Figure 1 (five-layer
architecture) is NOT generated here -- it is reused as-is from
reports/figures/architecture_diagram.pdf (copied into paper/draft/figures/).

Re-run to regenerate every figure deterministically from the same source
files:

    python paper/draft/scripts/generate_figures.py

Style is deliberately consistent with reports/figures/architecture_diagram.py:
solid green = implemented and tested; dashed gray = proposed/not evaluated;
solid blue = the independent reference-policy oracle. No figure here
represents an unexecuted configuration's data with a zero bar or a fabricated
value -- where a metric is not applicable, it is rendered as "N/A" text, not
a bar.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
EVAL_DIR = REPO_ROOT / "results" / "evaluation" / "baseline_pilot"
FIG_DIR = Path(__file__).resolve().parent.parent / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

IMPLEMENTED = {"facecolor": "#e8f3ec", "edgecolor": "#1b7a43", "linestyle": "solid", "linewidth": 1.6}
PLANNED = {"facecolor": "#f5f5f5", "edgecolor": "#555555", "linestyle": "dashed", "linewidth": 1.3}
ORACLE = {"facecolor": "#eaf0fb", "edgecolor": "#2f4f8f", "linestyle": "solid", "linewidth": 1.6}
EXECUTED_COLOR = "#1b7a43"
NOT_EXECUTED_COLOR = "#999999"


def _box(ax, xy, w, h, text, style, fontsize=8.0, weight="normal"):
    x, y = xy
    patch = FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.06",
        facecolor=style["facecolor"], edgecolor=style["edgecolor"],
        linestyle=style["linestyle"], linewidth=style["linewidth"], zorder=2,
    )
    ax.add_patch(patch)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fontsize, weight=weight, zorder=3)
    return (x, y, w, h)


def _center(b):
    x, y, w, h = b
    return x + w / 2, y + h / 2


def _arrow(ax, b_from, b_to, color="#1b7a43", style="solid", label=None):
    x1, y1 = _center(b_from)
    x2, y2 = _center(b_to)
    # connect edge-to-edge along the dominant axis
    if abs(x2 - x1) > abs(y2 - y1):
        y1 = b_from[1] + b_from[3] / 2
        y2 = b_to[1] + b_to[3] / 2
        x1 = b_from[0] + b_from[2] if x2 > x1 else b_from[0]
        x2 = b_to[0] if x2 > x1 else b_to[0] + b_to[2]
    else:
        x1 = b_from[0] + b_from[2] / 2
        x2 = b_to[0] + b_to[2] / 2
        y1 = b_from[1] if y2 < y1 else b_from[1] + b_from[3]
        y2 = b_to[1] + b_to[3] if y2 < y1 else b_to[1]
    arrow = FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=12,
                             color=color, linestyle=style, linewidth=1.4, zorder=1)
    ax.add_patch(arrow)
    if label:
        ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 0.12, label, fontsize=6.6, color=color,
                 ha="center", style="italic")


def _new_axes(figsize):
    fig, ax = plt.subplots(figsize=figsize)
    ax.set_xlim(0, 10)
    ax.axis("off")
    return fig, ax


def _save(fig, name):
    fig.savefig(FIG_DIR / f"{name}.pdf", bbox_inches="tight")
    fig.savefig(FIG_DIR / f"{name}.png", bbox_inches="tight", dpi=220)
    plt.close(fig)
    print(f"wrote {name}.pdf / {name}.png")


def _load(name):
    return json.loads((EVAL_DIR / name).read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Figure 2 -- Constraint-aware decision and abstention workflow
# ---------------------------------------------------------------------------

def figure_2():
    fig, ax = _new_axes((11, 7.2))
    ax.set_ylim(0, 10)

    ax.text(0.1, 9.6, "Executed in this pilot -- BASELINE (question-only)", fontsize=9.5, weight="bold", color=EXECUTED_COLOR)
    b_q = _box(ax, (0.3, 8.3), 2.0, 0.9, "User question\n(text only)", IMPLEMENTED)
    b_llm = _box(ax, (2.8, 8.3), 2.0, 0.9, "LLM inference\nqwen2.5:3b, T=0", IMPLEMENTED)
    b_parse = _box(ax, (5.3, 8.3), 2.0, 0.9, "JSON parse +\nschema validation", IMPLEMENTED)
    b_selfabst = _box(ax, (7.8, 8.3), 2.0, 0.9, "Self-reported\ndecision / abstain", IMPLEMENTED)
    _arrow(ax, b_q, b_llm); _arrow(ax, b_llm, b_parse); _arrow(ax, b_parse, b_selfabst)

    ax.text(0.1, 7.3, "Proposed -- FULL_COPILOT (not executed in this pilot)", fontsize=9.5, weight="bold", color="#555555")
    b_qp = _box(ax, (0.1, 6.0), 1.6, 0.9, "Question\n+ profile", PLANNED)
    b_ret = _box(ax, (1.9, 6.0), 1.6, 0.9, "Retrieval\n(grounding)", PLANNED)
    b_cat = _box(ax, (3.7, 6.0), 1.6, 0.9, "Candidate\ncatalogue", PLANNED)
    b_hc = _box(ax, (5.5, 6.0), 1.8, 0.9, "Hard-constraint\nfilter", PLANNED)
    b_miss = _box(ax, (5.5, 4.7), 1.8, 0.9, "Missing-info\ncheck", PLANNED)
    b_rank = _box(ax, (7.5, 6.0), 1.6, 0.9, "Soft ranking +\nconfidence", PLANNED)
    b_abst = _box(ax, (5.5, 3.4), 1.8, 0.9, "ABSTAIN\npathway", PLANNED)
    b_rec = _box(ax, (7.5, 4.7), 1.6, 0.9, "Valid\nrecommendation", PLANNED)
    b_expl = _box(ax, (7.5, 3.4), 1.6, 0.9, "Explanation +\naudit trail (L5)", PLANNED)

    _arrow(ax, b_qp, b_ret, color="#888888", style="dashed")
    _arrow(ax, b_ret, b_cat, color="#888888", style="dashed")
    _arrow(ax, b_cat, b_hc, color="#888888", style="dashed")
    _arrow(ax, b_hc, b_miss, color="#888888", style="dashed")
    _arrow(ax, b_miss, b_abst, color="#888888", style="dashed", label="no valid candidate /\nmissing info")
    _arrow(ax, b_hc, b_rank, color="#888888", style="dashed")
    _arrow(ax, b_rank, b_rec, color="#888888", style="dashed")
    _arrow(ax, b_rec, b_expl, color="#888888", style="dashed")
    _arrow(ax, b_abst, b_expl, color="#888888", style="dashed")

    b_oracle = _box(ax, (0.3, 1.6), 3.6, 1.0, "Reference-policy oracle\n(src/decision/) -- evaluation only,\nnever in either pipeline above", ORACLE, fontsize=7.6)
    ax.annotate("", xy=(5.3, 2.1), xytext=(3.9, 2.1),
                arrowprops=dict(arrowstyle="-|>", color="#2f4f8f", linestyle="dotted", linewidth=1.2))
    ax.text(4.0, 2.4, "compared against,\npost hoc (D1/D4)", fontsize=6.6, color="#2f4f8f", style="italic")
    b_eval = _box(ax, (5.3, 1.6), 3.0, 1.0, "Evaluation\n(this project's\nsrc/evaluation/)", ORACLE, fontsize=7.6)
    _arrow(ax, b_selfabst, b_eval, color="#2f4f8f", style="dotted")

    ax.text(0.1, 0.5, "Solid green = implemented & executed in this pilot.  Dashed gray = proposed, not implemented/executed.  "
                      "Solid blue = independent oracle, evaluation-only.", fontsize=7.6)
    fig.suptitle("Figure 2. Constraint-Aware Decision and Abstention Workflow", fontsize=10.5, y=0.995)
    _save(fig, "fig2_decision_workflow")


# ---------------------------------------------------------------------------
# Figure 3 -- Experimental configuration matrix (visual)
# ---------------------------------------------------------------------------

def figure_3():
    configs = ["BASELINE", "RAG", "PERSONALIZED_LITE", "PERSONALIZED", "FULL_COPILOT"]
    dims = ["Profile\naccess", "Retrieval", "Tools", "Hard\nconstraints", "Pilot\nstatus"]
    # 0 = none/no, 1 = planned/stub, 2 = yes/implemented, 3 = unresolved, 4 = EXECUTED
    grid = np.array([
        [0, 0, 0, 0, 4],   # BASELINE
        [0, 1, 0, 0, 1],   # RAG
        [3, 3, 3, 3, 3],   # PERSONALIZED_LITE
        [2, 1, 1, 0, 1],   # PERSONALIZED
        [2, 1, 1, 1, 1],   # FULL_COPILOT
    ])
    cmap_colors = {0: "#ffffff", 1: "#f0f0f0", 2: "#cfe8d8", 3: "#fde9c8", 4: "#1b7a43"}
    labels = {0: "none", 1: "stub/planned", 2: "implemented\n(schema)", 3: "unresolved", 4: "EXECUTED\n(35/35)"}

    fig, ax = plt.subplots(figsize=(8.2, 4.2))
    for i in range(len(configs)):
        for j in range(len(dims)):
            v = grid[i, j]
            ax.add_patch(plt.Rectangle((j, len(configs) - 1 - i), 1, 1, facecolor=cmap_colors[v],
                                        edgecolor="#333333", linewidth=0.8))
            txtcolor = "white" if v == 4 else "#333333"
            ax.text(j + 0.5, len(configs) - 1 - i + 0.5, labels[v], ha="center", va="center",
                    fontsize=7.2, color=txtcolor)
    ax.set_xlim(0, len(dims)); ax.set_ylim(0, len(configs))
    ax.set_xticks(np.arange(len(dims)) + 0.5); ax.set_xticklabels(dims, fontsize=8.5)
    ax.set_yticks(np.arange(len(configs)) + 0.5)
    ax.set_yticklabels(list(reversed(configs)), fontsize=9)
    ax.tick_params(length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_title("Figure 3. Experimental Configuration Matrix\n"
                  "(only BASELINE has been executed; all others are design status, not results)", fontsize=10)
    _save(fig, "fig3_configuration_matrix")


# ---------------------------------------------------------------------------
# Figure 4 -- Benchmark and experimental pipeline (generation -> pilot -> evaluation)
# ---------------------------------------------------------------------------

def figure_4():
    fig, ax = _new_axes((12, 5.6))
    ax.set_ylim(0, 6)

    b_users = _box(ax, (0.1, 4.6), 1.7, 0.8, "1,000 synthetic\nusers (seed 42)", IMPLEMENTED, fontsize=7.4)
    b_scen = _box(ax, (2.0, 4.6), 1.7, 0.8, "5,000 scenarios\n(5 types)", IMPLEMENTED, fontsize=7.4)
    b_frozen = _box(ax, (3.9, 4.6), 1.9, 0.8, "Frozen benchmark\n+ checksums", IMPLEMENTED, fontsize=7.4)
    _arrow(ax, b_users, b_scen); _arrow(ax, b_scen, b_frozen)

    b_gt = _box(ax, (3.9, 3.2), 1.9, 0.8, "Reference-policy\nengine (oracle)", ORACLE, fontsize=7.4)
    _arrow(ax, b_frozen, b_gt)

    b_sel = _box(ax, (6.3, 4.6), 1.7, 0.8, "35-scenario pilot\nselection (frozen)", IMPLEMENTED, fontsize=7.4)
    b_inf = _box(ax, (8.2, 4.6), 1.7, 0.8, "BASELINE\ninference (Ollama)", IMPLEMENTED, fontsize=7.4)
    _arrow(ax, b_frozen, b_sel); _arrow(ax, b_sel, b_inf)

    b_raw = _box(ax, (8.2, 3.2), 1.7, 0.8, "Raw output\ncollection", IMPLEMENTED, fontsize=7.4)
    b_val = _box(ax, (8.2, 1.8), 1.7, 0.8, "Output\nvalidation", IMPLEMENTED, fontsize=7.4)
    _arrow(ax, b_inf, b_raw); _arrow(ax, b_raw, b_val)

    b_eval = _box(ax, (6.0, 0.4), 2.1, 0.8, "Evaluation\n(D1, abstention,\nconstraints)", IMPLEMENTED, fontsize=7.4)
    _arrow(ax, b_val, b_eval)
    _arrow(ax, b_gt, b_eval, label="reference\ncomparison")

    b_case = _box(ax, (3.6, 0.4), 2.0, 0.8, "Case-study\nselection\n(deterministic)", IMPLEMENTED, fontsize=7.4)
    _arrow(ax, b_eval, b_case)

    ax.text(0.1, 0.2, "Every box in this diagram is implemented and was exercised for the real 35-scenario pilot run "
                      "(solid green). The reference-policy oracle (blue) is independent and never in the inference path.",
            fontsize=7.4)
    fig.suptitle("Figure 4. Benchmark and Experimental Pipeline (as actually executed)", fontsize=10.5, y=0.99)
    _save(fig, "fig4_experimental_pipeline")


# ---------------------------------------------------------------------------
# Figure 5 -- Baseline performance summary (real data, single configuration)
# ---------------------------------------------------------------------------

def figure_5():
    overall = _load("metrics_overall.json")
    rows = [
        ("Decision rate", overall["decision_count"], overall["total_scenarios"]),
        ("Abstention rate", overall["abstention_count"], overall["total_scenarios"]),
        ("D1 reference\nagreement", overall["reference_agreement"]["agree_count"], overall["reference_agreement"]["eligible_denominator"]),
        ("Constraint\nviolation rate", overall["constraint_violation"]["violation_count"], overall["constraint_violation"]["checked_denominator"]),
        ("Output\nvalidity", 35, 35),
    ]
    labels = [r[0] for r in rows]
    rates = [r[1] / r[2] for r in rows]
    denom_text = [f"{r[1]}/{r[2]}" for r in rows]

    fig, ax = plt.subplots(figsize=(8.5, 4.6))
    y = np.arange(len(labels))
    ax.barh(y, rates, color=EXECUTED_COLOR, height=0.55)
    for i, (rate, dtxt) in enumerate(zip(rates, denom_text)):
        ax.text(rate + 0.02, i, dtxt, va="center", fontsize=9)
    ax.set_yticks(y); ax.set_yticklabels(labels, fontsize=9.5)
    ax.set_xlim(0, 1.15)
    ax.set_xlabel("Rate (denominator shown per bar -- denominators differ; see text)")
    ax.set_title("Figure 5. BASELINE Pilot -- Evaluated Metrics\n(sole executed configuration; n=35 scenarios)", fontsize=10.5)
    ax.text(0.0, -1.0, "RAG, PERSONALIZED, PERSONALIZED_LITE, FULL_COPILOT: not executed -- no data to plot.",
            fontsize=8.5, color="#a33", transform=ax.transData, clip_on=False)
    ax.set_ylim(-1.6, len(labels) - 0.3)
    fig.tight_layout()
    _save(fig, "fig5_baseline_performance_summary")


# ---------------------------------------------------------------------------
# Figure 6 -- Scenario-category performance (counts; N/A kept distinct from 0)
# ---------------------------------------------------------------------------

def figure_6():
    by_cat = _load("metrics_by_category.json")
    categories = list(by_cat.keys())
    decisions = [by_cat[c]["decision_count"] for c in categories]
    abstentions = [by_cat[c]["abstention_count"] for c in categories]
    eligible = [by_cat[c]["reference_agreement"]["eligible_denominator"] for c in categories]
    agree = [by_cat[c]["reference_agreement"]["agree_count"] for c in categories]

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6))

    ax = axes[0]
    x = np.arange(len(categories))
    width = 0.35
    ax.bar(x - width / 2, decisions, width, label="Decisions", color=EXECUTED_COLOR)
    ax.bar(x + width / 2, abstentions, width, label="Abstentions", color="#a3c9b0")
    for i in range(len(categories)):
        ax.text(x[i] - width / 2, decisions[i] + 0.1, str(decisions[i]), ha="center", fontsize=8)
        ax.text(x[i] + width / 2, abstentions[i] + 0.1, str(abstentions[i]), ha="center", fontsize=8)
    ax.set_xticks(x); ax.set_xticklabels([c.replace("_", "\n") for c in categories], fontsize=7.6)
    ax.set_ylabel("Count (n=6 per category)")
    ax.set_title("Decisions vs. abstentions, by category", fontsize=9.6)
    ax.legend(fontsize=8)

    ax2 = axes[1]
    rate_display = []
    for e, a in zip(eligible, agree):
        rate_display.append(a / e if e > 0 else np.nan)
    colors_for_bars = ["#cfe8d8" if not np.isnan(r) else "#eeeeee" for r in rate_display]
    bars = ax2.bar(x, [0 if np.isnan(r) else r for r in rate_display], color=colors_for_bars, edgecolor="#333333")
    for i, (e, a, r) in enumerate(zip(eligible, agree, rate_display)):
        label = "N/A\n(eligible=0)" if np.isnan(r) else f"{a}/{e}"
        ax2.text(i, (0 if np.isnan(r) else r) + 0.03, label, ha="center", fontsize=7.6)
    ax2.set_xticks(x); ax2.set_xticklabels([c.replace("_", "\n") for c in categories], fontsize=7.6)
    ax2.set_ylim(0, 1.25)
    ax2.set_title("D1 reference agreement, by category\n(N/A shown distinctly from 0 -- not computed, not zero)", fontsize=9.2)

    fig.suptitle("Figure 6. Scenario-Category Results (BASELINE pilot, n=6 per category)", fontsize=11)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    _save(fig, "fig6_category_heatmap")


# ---------------------------------------------------------------------------
# Figure 7 -- Grounding/retrieval/faithfulness framework (conceptual, proposed)
# ---------------------------------------------------------------------------

def figure_7():
    fig, ax = _new_axes((11, 4.6))
    ax.set_ylim(0, 5)
    ax.text(0.1, 4.6, "PROPOSED EVALUATION FRAMEWORK -- NOT EMPIRICALLY EVALUATED IN THE BASELINE PILOT",
             fontsize=9.5, weight="bold", color="#a33")

    b_corpus = _box(ax, (0.2, 3.0), 1.9, 0.9, "Evidence corpus\n5 docs, 60 chunks\n(TESTED)", IMPLEMENTED, fontsize=7.4)
    b_bm25 = _box(ax, (2.4, 3.0), 1.9, 0.9, "BM25 retrieval\nindex\n(TESTED, standalone)", IMPLEMENTED, fontsize=7.4)
    b_notwired = _box(ax, (4.6, 3.0), 1.9, 0.9, "NOT WIRED INTO\nsrc/agents/rag.py", PLANNED, fontsize=7.2)
    b_ragagent = _box(ax, (6.8, 3.0), 1.7, 0.9, "RAG agent\n(schema stub)", PLANNED, fontsize=7.4)
    _arrow(ax, b_corpus, b_bm25)
    _arrow(ax, b_bm25, b_notwired, color="#a33", style="dashed")
    _arrow(ax, b_notwired, b_ragagent, color="#888888", style="dashed")

    b_claims = _box(ax, (6.8, 1.6), 1.7, 0.9, "Claims in\nexplanation", PLANNED, fontsize=7.4)
    b_retq = _box(ax, (0.2, 1.6), 1.7, 0.9, "Retrieval quality\n(top-k correctness)", PLANNED, fontsize=7.2)
    b_relev = _box(ax, (2.1, 1.6), 1.7, 0.9, "Evidence\nrelevance", PLANNED, fontsize=7.4)
    b_cite = _box(ax, (4.0, 1.6), 1.7, 0.9, "Citation support /\nunsupported claims", PLANNED, fontsize=7.2)
    _arrow(ax, b_ragagent, b_claims, color="#888888", style="dashed")
    _arrow(ax, b_claims, b_cite, color="#888888", style="dashed")

    b_d2 = _box(ax, (2.4, 0.3), 3.0, 0.9, "D2 Faithfulness score\n(proposed metric, docs/evaluation_protocol.md)", PLANNED, fontsize=7.6)
    _arrow(ax, b_cite, b_d2, color="#888888", style="dashed")
    _arrow(ax, b_retq, b_d2, color="#888888", style="dashed")
    _arrow(ax, b_relev, b_d2, color="#888888", style="dashed")

    fig.suptitle("Figure 7. Grounding, Retrieval and Faithfulness Evaluation Framework (conceptual)", fontsize=10.5, y=0.99)
    _save(fig, "fig7_grounding_framework")


# ---------------------------------------------------------------------------
# Figure 8 -- Constraint, abstention and governance outcomes (real data, separate denominators)
# ---------------------------------------------------------------------------

def figure_8():
    overall = _load("metrics_overall.json")
    by_subset = _load("metrics_by_subset.json")
    ga = by_subset["guaranteed_abstention_compliance"]

    metrics = [
        ("Output validity", 35, 35),
        ("Abstention rate\n(overall)", overall["abstention_count"], overall["total_scenarios"]),
        ("Decision rate\n(overall)", overall["decision_count"], overall["total_scenarios"]),
        ("Constraint violation\n(of mapped decisions)", overall["constraint_violation"]["violation_count"], overall["constraint_violation"]["checked_denominator"]),
        ("Guaranteed-abstention\ncompliance", ga["compliant_count"], ga["denominator"]),
    ]

    fig, ax = plt.subplots(figsize=(9.5, 4.2))
    x = np.arange(len(metrics))
    rates = [m[1] / m[2] for m in metrics]
    colors = ["#1b7a43" if i != 3 else "#b0392f" for i in range(len(metrics))]
    ax.bar(x, rates, color=colors, width=0.55)
    for i, (label, num, den) in enumerate(metrics):
        ax.text(i, rates[i] + 0.03, f"{num}/{den}", ha="center", fontsize=9.5)
    ax.set_xticks(x); ax.set_xticklabels([m[0] for m in metrics], fontsize=8.3)
    ax.set_ylim(0, 1.2)
    ax.set_ylabel("Rate")
    ax.set_title("Figure 8. Constraint, Abstention and Governance Outcomes (BASELINE pilot)\n"
                  "Each bar has its own denominator -- never combined into one score", fontsize=10)
    fig.tight_layout()
    _save(fig, "fig8_governance_outcomes")


def pipeline_dataset():
    """Replaces the hand-written tikzpicture in sections/06_benchmark_dataset.tex
    (same content) with a pre-rendered image -- renders reliably in both the
    DOCX build and a LaTeX engine neither of which could be used to verify the
    original inline TikZ in this environment (no pdflatex/xelatex installed)."""
    fig, ax = _new_axes((11.5, 4.6))
    ax.set_ylim(0, 4.4)
    b_gu = _box(ax, (0.1, 3.2), 2.0, 0.8, "generate_users.py\nseed=42", IMPLEMENTED, fontsize=7.6)
    b_users = _box(ax, (2.4, 3.2), 2.0, 0.8, "users.json\n(1,000 profiles)", {"facecolor": "#f0f0f0", "edgecolor": "#333333", "linestyle": "solid", "linewidth": 1.2}, fontsize=7.6)
    b_gs = _box(ax, (4.7, 3.2), 2.0, 0.8, "generate_scenarios.py", IMPLEMENTED, fontsize=7.6)
    b_scn = _box(ax, (7.0, 3.2), 2.2, 0.8, "scenarios.json\n(5,000 scenarios)", {"facecolor": "#f0f0f0", "edgecolor": "#333333", "linestyle": "solid", "linewidth": 1.2}, fontsize=7.6)
    b_gt = _box(ax, (4.7, 1.8), 2.0, 0.8, "src.decision.\nground_truth", IMPLEMENTED, fontsize=7.6)
    b_gtj = _box(ax, (7.0, 1.8), 2.2, 0.8, "ground_truth.json\n(5,000 records)", {"facecolor": "#f0f0f0", "edgecolor": "#333333", "linestyle": "solid", "linewidth": 1.2}, fontsize=7.6)
    b_mf = _box(ax, (2.4, 1.8), 2.0, 0.8, "experiments.\nmanifest", IMPLEMENTED, fontsize=7.6)
    b_mfj = _box(ax, (0.1, 1.8), 2.0, 0.8, "experiment_manifest.json\n(SHA-256 x3)", {"facecolor": "#f0f0f0", "edgecolor": "#333333", "linestyle": "solid", "linewidth": 1.2}, fontsize=6.8)
    _arrow(ax, b_gu, b_users); _arrow(ax, b_users, b_gs); _arrow(ax, b_gs, b_scn)
    _arrow(ax, b_scn, b_gt); _arrow(ax, b_users, b_gt)
    _arrow(ax, b_gt, b_gtj); _arrow(ax, b_gt, b_mf); _arrow(ax, b_mf, b_mfj)
    ax.text(0.1, 0.6, "Every arrow is a read-only dependency: each stage reads the previous stage's\n"
                       "output file and never modifies it.", fontsize=7.6)
    fig.suptitle("Dataset Generation Pipeline", fontsize=11, y=0.98)
    _save(fig, "pipeline_dataset")


def pipeline_gt():
    fig, ax = _new_axes((11, 5.6))
    ax.set_ylim(0, 6)
    steps = [
        "1. Structural pre-check: required fields present in profile?\nNo -> abstain (MISSING_REQUIRED_INFORMATION)",
        "2. Hard-constraint filtering (per scenario-type rules)",
        "3-5. Soft ranking: maximize goal alignment, then minimize risk (suitability),\nthen maximize financial-objective score, then maximize liquidity score\n(liquidity-relevant types only)",
        "6. Tie-break: fixed catalogue order (ascending)",
        "Output: selected candidate, or abstain (NO_VALID_CANDIDATE)\nif no candidate survives step 2",
    ]
    boxes = []
    y = 5.0
    for s in steps:
        b = _box(ax, (1.0, y), 9.0, 0.85, s, IMPLEMENTED, fontsize=8.2)
        boxes.append(b)
        y -= 1.15
    for i in range(len(boxes) - 1):
        _arrow(ax, boxes[i], boxes[i + 1])
    fig.suptitle("Reference-Policy Decision Pipeline (applied identically to every scenario type)", fontsize=10.5, y=0.98)
    _save(fig, "pipeline_gt")


def pipeline_retrieval():
    fig, ax = _new_axes((11.5, 3.6))
    ax.set_ylim(0, 3.2)
    b_pdf = _box(ax, (0.1, 2.0), 1.9, 0.8, "5 PDFs\n(raw/, unmodified)", IMPLEMENTED, fontsize=7.4)
    b_ext = _box(ax, (2.2, 2.0), 1.9, 0.8, "PyMuPDF\npage.get_text()", IMPLEMENTED, fontsize=7.4)
    b_norm = _box(ax, (4.3, 2.0), 1.9, 0.8, "Conservative\nnormalization", IMPLEMENTED, fontsize=7.4)
    b_chunk = _box(ax, (6.4, 2.0), 1.9, 0.8, "Per-page chunk\n(60 chunks)", IMPLEMENTED, fontsize=7.4)
    b_tok = _box(ax, (6.4, 0.8), 1.9, 0.8, "Tokenize: lowercase\n+ [a-z0-9]+", IMPLEMENTED, fontsize=7.4)
    b_bm25 = _box(ax, (4.3, 0.8), 1.9, 0.8, "BM25Okapi\n(k1=1.5, b=0.75)", IMPLEMENTED, fontsize=7.4)
    b_query = _box(ax, (2.2, 0.8), 1.9, 0.8, "Query -> ranked\nRetrievalResults", IMPLEMENTED, fontsize=7.4)
    _arrow(ax, b_pdf, b_ext); _arrow(ax, b_ext, b_norm); _arrow(ax, b_norm, b_chunk)
    _arrow(ax, b_chunk, b_tok); _arrow(ax, b_tok, b_bm25); _arrow(ax, b_bm25, b_query)
    fig.suptitle("Retrieval Build and Query Pipeline", fontsize=10.5, y=0.97)
    _save(fig, "pipeline_retrieval")


def main():
    pipeline_dataset()
    pipeline_gt()
    pipeline_retrieval()
    figure_2()
    figure_3()
    figure_4()
    figure_5()
    figure_6()
    figure_7()
    figure_8()


if __name__ == "__main__":
    main()
