"""Figures for the revised manuscript. Reads only paper/draft/analysis/*.json
(produced by revision_analysis.py) and frozen pilot summaries; no model, no
experiment. Writes PNG + PDF into paper/draft/figures/ with a `r_` prefix so the
earlier figures are kept untouched.

Usage: python paper/draft/scripts/generate_revision_figures.py
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "figures"
AN = ROOT / "analysis"

# Okabe-Ito based, colour-blind safe. Status is ALSO encoded by border style and a text tag.
C_TESTED = "#CFE8D5"   # implemented + software-tested
C_EVAL = "#BFD7EA"     # implemented, evaluated on benchmark
C_PLAN = "#EEEEEE"     # proposed / not built
C_ORACLE = "#E4D5EE"   # evaluation oracle
C_LLM = "#FBE3B5"      # model-based
INK = "#222222"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False})


def save(fig, name):
    fig.savefig(FIG / f"{name}.png", dpi=200, bbox_inches="tight")
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight")
    plt.close(fig)


def box(ax, x, y, w, h, text, fc, ls="-", fs=9, bold=False, tag=None):
    p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec=INK, lw=1.2, ls=ls)
    ax.add_patch(p)
    ax.text(x + w / 2, y + h / 2 + (0.08 if tag else 0), text, ha="center", va="center", fontsize=fs,
            fontweight="bold" if bold else "normal", color=INK, wrap=True)
    if tag:
        ax.text(x + w / 2, y + 0.13, tag, ha="center", va="center", fontsize=fs - 1.5, style="italic", color="#444444")


def arrow(ax, x1, y1, x2, y2, ls="-"):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.2, ls=ls))


# ---------------------------------------------------------------- Figure 1
def fig1():
    fig, ax = plt.subplots(figsize=(10, 7.4))
    ax.set_xlim(0, 10); ax.set_ylim(0, 7.4); ax.axis("off")
    layers = [
        ("L5  Explanation and governance", [("Structured explanation\n(claims from audit record)", C_TESTED, "-", "implemented, software-tested"),
                                            ("Faithfulness verifier\n(claim vs audit record)", C_TESTED, "-", "implemented, software-tested"),
                                            ("Audit record per decision", C_TESTED, "-", "implemented, software-tested")]),
        ("L4  Reasoning and action", [("Candidate scoring\n(4 components)", C_TESTED, "-", "implemented, software-tested"),
                                      ("Hard constraints\n(feasibility filter)", C_TESTED, "-", "implemented, software-tested"),
                                      ("Lexicographic ranking\nand typed abstention", C_TESTED, "-", "implemented, software-tested")]),
        ("L3  Personalisation", [("Profile validation\nand context", C_TESTED, "-", "implemented, software-tested"),
                                 ("Derived features\n(tool traces)", C_TESTED, "-", "implemented, software-tested"),
                                 ("Profile in LLM prompt\n(PERSONALIZED_LITE)", C_TESTED, "-", "implemented, software-tested")]),
        ("L2  Grounding", [("BM25 index\n(5 documents, 60 chunks)", C_TESTED, "-", "implemented, software-tested"),
                           ("Passages in LLM prompt\n(RAG)", C_TESTED, "-", "implemented, software-tested"),
                           ("Availability gate\n(copilot paths)", C_TESTED, "-", "implemented; does not ground decisions")]),
        ("L1  Generative substrate", [("qwen2.5:3b via Ollama\nJSON-schema output", C_EVAL, "-", "executed: BASELINE pilot (35 scenarios)"),
                                      ("Semantic validation\nof model output", C_TESTED, "-", "implemented, software-tested"),
                                      ("Context-window control", C_TESTED, "-", "implemented, software-tested")]),
    ]
    y = 6.2
    for name, comps in layers:
        ax.text(0.1, y + 0.62, name, fontsize=10.5, fontweight="bold", va="center", color=INK)
        for i, (t, fc, ls, tag) in enumerate(comps):
            box(ax, 0.1 + i * 2.85, y - 0.45, 2.65, 0.85, t, fc, ls, fs=8.5, tag=tag)
        y -= 1.25
    box(ax, 8.75, 0.55, 1.15, 5.75, "Reference\npolicy\n(oracle)\n\nsrc/decision\n\nEvaluation\nonly.\nNever called\nby any\nconfiguration.", C_ORACLE, "-", fs=8, bold=False)
    # legend
    for lx, fc, lab in ((0.1, C_EVAL, "Executed on benchmark"), (2.6, C_TESTED, "Software-tested, NOT run on benchmark"),
                        (6.2, C_ORACLE, "Evaluation oracle")):
        ax.add_patch(plt.Rectangle((lx, 0.12), 0.22, 0.22, fc=fc, ec=INK)); ax.text(lx + 0.3, 0.23, lab, fontsize=8.5, va="center")
    ax.text(0.1, -0.15, "Nothing in this figure is validated as financial advice. 'Software-tested' means automated tests pass.",
            fontsize=8.5, style="italic")
    save(fig, "r_fig1_architecture")


# ---------------------------------------------------------------- Figure 2
def fig2():
    fig, ax = plt.subplots(figsize=(10, 6.6))
    ax.set_xlim(0, 10); ax.set_ylim(0, 6.6); ax.axis("off")
    ax.text(0.05, 6.35, "A. Rule-based copilot path (PERSONALIZED, FULL_COPILOT): no language model", fontweight="bold", fontsize=10)
    steps = ["Question +\nprofile\n(raw)", "1 Input\nvalidation\n(typed errors)", "2 Profile\ncontext +\nderived features",
             "3 Retrieval\navailability\ngate", "4 Candidate\nscoring\n(4 scores)", "5 Hard\nconstraints\n(FULL only)", "6 Rank +\nabstain\n(typed reason)"]
    w = 1.25
    for i, s in enumerate(steps):
        box(ax, 0.05 + i * 1.4, 4.7, w, 1.2, s, C_TESTED, fs=8.5)
        if i:
            arrow(ax, 0.05 + (i - 1) * 1.4 + w, 5.3, 0.05 + i * 1.4, 5.3)
    box(ax, 0.6, 3.1, 2.6, 0.95, "Audit record\n(inputs, scores, rules, retrieval,\ncode fingerprint)", C_TESTED, fs=8.5)
    box(ax, 3.7, 3.1, 2.5, 0.95, "Explanation\n(structured claims,\nno language model)", C_TESTED, fs=8.5)
    box(ax, 6.7, 3.1, 2.6, 0.95, "Faithfulness verifier\nsupported / contradicted /\nnot verifiable per claim", C_TESTED, fs=8.5)
    arrow(ax, 9.07, 4.7, 2.2, 4.05); arrow(ax, 3.2, 3.58, 3.7, 3.58); arrow(ax, 6.2, 3.58, 6.7, 3.58)
    ax.text(0.05, 2.45, "B. Model-based path (BASELINE, RAG, PERSONALIZED_LITE)", fontweight="bold", fontsize=10)
    box(ax, 0.05, 1.15, 2.4, 1.0, "Prompt\nquestion | + passages (RAG)\n| + profile (LITE)", C_LLM, fs=8.5)
    box(ax, 2.95, 1.15, 2.1, 1.0, "qwen2.5:3b\ntemperature 0\nJSON schema", C_LLM, fs=8.5)
    box(ax, 5.55, 1.15, 2.1, 1.0, "Schema + semantic\nvalidation\n(error categories)", C_TESTED, fs=8.5)
    box(ax, 8.05, 1.15, 1.85, 1.0, "Decision,\nabstention or\nERROR record", C_TESTED, fs=8.5)
    for a, b in ((2.45, 2.95), (5.05, 5.55), (7.65, 8.05)):
        arrow(ax, a, 1.65, b, 1.65)
    box(ax, 0.05, -0.15, 9.85, 0.75, "Evaluation only (never called by either path):\nfrozen reference policy, free-text decision classifier, faithfulness metrics, abstention analysis", C_ORACLE, ls="--", fs=8.5)
    ax.text(0.05, -0.45, "Retrieval in path A is an availability check only: passages never reach scoring, constraints or ranking. "
            "In path B (RAG) passages are model input with unmeasured effect.", fontsize=8, style="italic")
    save(fig, "r_fig2_pipeline")


# ---------------------------------------------------------------- Figure 3
def fig3():
    cols = ["Decision-\nmaker", "Profile", "Retrieval", "Tools /\ncatalogue", "Hard\nconstraints", "Explan-\nation", "Audit\nrecord", "Imple-\nmented", "Run on\nbenchmark"]
    rows = {
        "BASELINE": ["model", "no", "no", "no", "no", "model text", "no", "yes", "YES\n(35 scenarios)"],
        "RAG": ["model", "no", "passages\nin prompt", "no", "no", "model text", "no", "yes", "no"],
        "PERSONALIZED_LITE": ["model", "in prompt", "no", "no", "no", "model text", "no", "yes", "no"],
        "PERSONALIZED": ["rules", "drives\nscoring", "availability\ngate", "yes", "no", "one sentence", "yes", "yes", "no"],
        "FULL_COPILOT": ["rules", "drives scoring\nand rules", "availability\ngate", "yes", "yes", "structured\nclaims", "yes", "yes", "no"],
    }
    fig, ax = plt.subplots(figsize=(12, 4.4))
    ax.axis("off"); ax.set_xlim(0, len(cols) + 1.7); ax.set_ylim(0, len(rows) + 1)
    ax.text(0.8, len(rows) + 0.5, "Configuration", fontweight="bold", ha="center", va="center", fontsize=9.5)
    for j, c in enumerate(cols):
        ax.text(1.7 + j + 0.5, len(rows) + 0.5, c, fontweight="bold", ha="center", va="center", fontsize=9)
    for i, (name, vals) in enumerate(rows.items()):
        y = len(rows) - 1 - i
        ax.text(0.8, y + 0.5, name.replace("_", "_\n") if len(name) > 14 else name, ha="center", va="center", fontweight="bold", fontsize=8.5)
        ax.add_patch(plt.Rectangle((0, y), 1.6, 1, fc="white", ec=INK, lw=0.8))
        for j, v in enumerate(vals):
            fc = C_EVAL if v.startswith("YES") else (C_LLM if (j == 0 and v == "model") else (C_TESTED if v not in ("no",) else C_PLAN))
            if j == 8 and not v.startswith("YES"):
                fc = C_PLAN
            ax.add_patch(plt.Rectangle((1.7 + j, y), 1, 1, fc=fc, ec=INK, lw=0.8))
            ax.text(1.7 + j + 0.5, y + 0.5, v, ha="center", va="center", fontsize=8.2)
    ax.text(0, -0.35, "All five are implemented and software-tested. Only BASELINE has been run on benchmark scenarios. "
            "The set is NOT a one-factor ladder: PERSONALIZED_LITE to PERSONALIZED changes the decision-maker.", fontsize=8.5, style="italic")
    save(fig, "r_fig3_configuration_matrix")


# ---------------------------------------------------------------- Results
def ci_plot():
    d = json.load(open(AN / "pilot_posthoc.json"))
    items = [("Decision rate (n=35)", d["decision_rate"]), ("Abstention rate (n=35)", d["abstention_rate"]),
             ("Reference agreement (eligible n=4)", d["reference_agreement"]),
             ("Constraint violation (mapped n=5)", d["constraint_violation_of_mapped"]),
             ("Guaranteed-abstention compliance (n=5)", d["guaranteed_abstention_compliance"]),
             ("Abstention precision vs reference (n=28)", d["abstention_confusion_all_35"]["precision"]),
             ("Abstention recall vs reference (n=5)", d["abstention_confusion_all_35"]["recall"])]
    fig, ax = plt.subplots(figsize=(8.5, 4.4))
    for i, (lab, r) in enumerate(items[::-1]):
        lo, hi = r["wilson95"]
        ax.plot([lo, hi], [i, i], color="#0072B2", lw=2.4)
        ax.plot([r["rate"]], [i], "o", color="#D55E00", ms=7)
        ax.text(1.02, i, f"{r['k']}/{r['n']}  [{lo:.2f}, {hi:.2f}]", va="center", fontsize=9)
    ax.set_yticks(range(len(items))); ax.set_yticklabels([x[0] for x in items[::-1]], fontsize=9.5)
    ax.set_xlim(0, 1); ax.set_xlabel("Proportion (point estimate with 95% Wilson interval)", fontsize=10)
    ax.axvline(0, color="#999999", lw=0.5)
    ax.set_title("BASELINE pilot (historical, one run, one model): descriptive only", fontsize=10.5, loc="left")
    ax.text(0, -1.5, "Intervals are wide because n is small. No comparison with any other configuration is available.",
            fontsize=8.5, style="italic", transform=ax.transData)
    save(fig, "r_fig5_pilot_ci")


def confusion():
    d = json.load(open(AN / "pilot_posthoc.json"))["abstention_confusion_all_35"]
    import numpy as np
    m = np.array([[d["TP"], d["FN"]], [d["FP"], d["TN"]]])
    fig, ax = plt.subplots(figsize=(5.2, 4.0))
    ax.imshow(m, cmap="Blues", vmin=0, vmax=30)
    for (i, j), v in np.ndenumerate(m):
        ax.text(j, i, str(v), ha="center", va="center", fontsize=16, color="white" if v > 15 else INK, fontweight="bold")
    ax.set_xticks([0, 1]); ax.set_xticklabels(["Reference\nabstains", "Reference\ndecides"], fontsize=9.5)
    ax.set_yticks([0, 1]); ax.set_yticklabels(["Model\nabstained", "Model\ndecided"], fontsize=9.5)
    ax.set_title("Abstention vs reference policy, all 35 pilot scenarios\nprecision 4/28, recall 4/5, F1 0.24", fontsize=9.5)
    for s in ax.spines.values():
        s.set_visible(False)
    save(fig, "r_fig6_abstention_confusion")


def category():
    d = json.load(open(AN / "pilot_posthoc.json"))["false_abstention_by_category"]
    cats = list(d)
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    dec = [d[c]["n"] - d[c]["model_abstained"] for c in cats]
    ab = [d[c]["model_abstained"] for c in cats]
    ax.bar(cats, dec, color="#009E73", label="Decision")
    ax.bar(cats, ab, bottom=dec, color="#CC79A7", label="Abstention", hatch="//", edgecolor="white")
    for i, c in enumerate(cats):
        ax.text(i, d[c]["n"] + 0.2, f"n={d[c]['n']}", ha="center", fontsize=9)
    ax.set_ylabel("Scenarios", fontsize=10); ax.set_ylim(0, 13)
    ax.set_xticks(range(len(cats))); ax.set_xticklabels([c.replace("_", "\n") for c in cats], fontsize=8.5)
    ax.legend(frameon=False, fontsize=9); ax.set_title("BASELINE pilot by scenario type (descriptive; small n)", fontsize=10, loc="left")
    save(fig, "r_fig7_category")


def sensitivity():
    s = json.load(open(AN / "policy_sensitivity.json"))
    labels = [f"{r['constant'].replace('_', ' ').lower()}\n{r['original']} → {r['tested']}" for r in s["runs"]]
    vals = [r["changed"] for r in s["runs"]]
    fig, ax = plt.subplots(figsize=(8.5, 5.2))
    y = range(len(vals))
    ax.barh(list(y), vals, color="#0072B2")
    for i, v in enumerate(vals):
        ax.text(v + 2, i, f"{v} ({v / 50:.1f}%)", va="center", fontsize=8.5)
    ax.set_yticks(list(y)); ax.set_yticklabels(labels, fontsize=7.8); ax.invert_yaxis()
    ax.set_xlabel("Reference decisions that change (of 5,000)", fontsize=10); ax.set_xlim(0, max(vals) * 1.25)
    ax.set_title("One-at-a-time sensitivity of the reference policy to its documented constants", fontsize=10, loc="left")
    save(fig, "r_fig9_policy_sensitivity")


def literacy():
    l = json.load(open(AN / "literacy_adjustment.json"))
    cur = {}
    for lit, dd in l["current_decision_by_literacy"].items():
        for k, v in dd.items():
            cur[k] = cur.get(k, 0) + v
    cols = {"0.00 (none)": l["zero"]["decision_counts"], "0.035": l["half(0.035)"]["decision_counts"],
            "0.07 (used)": cur, "0.14": l["double(0.14)"]["decision_counts"]}
    order = ["CONSERVATIVE", "MODERATE", "BALANCED", "GROWTH", "AGGRESSIVE"]
    colors = ["#56B4E9", "#E69F00", "#009E73", "#CC79A7", "#D55E00"]
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    bottoms = [0] * len(cols)
    for o, c in zip(order, colors):
        vals = [cols[k].get(o, 0) for k in cols]
        ax.bar(list(cols), vals, bottom=bottoms, color=c, label=o.title(), edgecolor="white")
        for i, v in enumerate(vals):
            if v >= 40:
                ax.text(i, bottoms[i] + v / 2, str(v), ha="center", va="center", fontsize=8.5)
        bottoms = [b + v for b, v in zip(bottoms, vals)]
    ax.set_xlabel("Financial-literacy adjustment to ideal equity share", fontsize=10)
    ax.set_ylabel("Investment scenarios (n=1,000)", fontsize=10)
    ax.legend(frameon=False, fontsize=8.5, ncol=5, loc="upper center", bbox_to_anchor=(0.5, -0.2))
    ax.set_title("Allocation outcomes as the literacy adjustment varies", fontsize=10, loc="left")
    save(fig, "r_fig10_literacy_adjustment")


if __name__ == "__main__":
    for f in (fig1, fig2, fig3, ci_plot, confusion, category, sensitivity, literacy):
        f()
    print("figures written to", FIG)
