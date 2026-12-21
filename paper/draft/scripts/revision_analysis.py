"""Revision-stage analyses for the paper (reviewer comments 2, 4, 6, 7, 9).

Everything here is deterministic and calls NO language model. It reads frozen
data (data/synthetic/*, results/evaluation/baseline_pilot/*) and writes only to
paper/draft/analysis/. Frozen code and data are never edited: the sensitivity
runs patch module constants IN MEMORY and restore them.

Outputs (paper/draft/analysis/):
  pilot_posthoc.json         Wilson CIs and abstention confusion matrix over all 35 pilot scenarios
  policy_sensitivity.json    reference-policy decision changes under one-at-a-time constant changes
  literacy_adjustment.json   the 0.07 financial-literacy adjustment: counterfactual and outcome by literacy
  worked_example_*.json      end-to-end FULL_COPILOT traces (audit record, explanation, verification)
  faithfulness_demo.json     validator on a genuine explanation and on seeded corruptions

Usage: python paper/draft/scripts/revision_analysis.py
"""

from __future__ import annotations

import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
OUT = REPO / "paper" / "draft" / "analysis"
OUT.mkdir(parents=True, exist_ok=True)


def wilson(k: int, n: int, z: float = 1.959964):
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 4), round(min(1.0, c + h), 4)]


def rate(k, n):
    return {"k": k, "n": n, "rate": (k / n if n else None), "wilson95": wilson(k, n)}


# ---------------------------------------------------------------- A. pilot
def pilot():
    rows = json.load(open(REPO / "results/evaluation/baseline_pilot/validated_dataset.json", encoding="utf-8"))
    n = len(rows)
    tp = sum(r["baseline_abstained"] and r["ground_truth_abstains"] for r in rows)
    fp = sum(r["baseline_abstained"] and not r["ground_truth_abstains"] for r in rows)
    fn = sum((not r["baseline_abstained"]) and r["ground_truth_abstains"] for r in rows)
    tn = sum((not r["baseline_abstained"]) and not r["ground_truth_abstains"] for r in rows)
    prec, rec = (tp / (tp + fp) if tp + fp else None), (tp / (tp + fn) if tp + fn else None)
    f1 = 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else None
    by_cat = defaultdict(Counter)
    for r in rows:
        by_cat[r["scenario_type"]]["n"] += 1
        by_cat[r["scenario_type"]]["abstained"] += r["baseline_abstained"]
    out = {
        "label": "POST HOC description of the historical 35-scenario BASELINE pilot; no new inference",
        "n": n,
        "decision_rate": rate(sum(not r["baseline_abstained"] for r in rows), n),
        "abstention_rate": rate(sum(r["baseline_abstained"] for r in rows), n),
        "reference_agreement": rate(2, 4),
        "constraint_violation_of_mapped": rate(1, 5),
        "guaranteed_abstention_compliance": rate(4, 5),
        "abstention_confusion_all_35": {
            "positive_class": "reference policy abstains",
            "TP": tp, "FP": fp, "FN": fn, "TN": tn,
            "precision": rate(tp, tp + fp), "recall": rate(tp, tp + fn),
            "f1": f1,
            "note": "FP are model abstentions where the reference policy decides. They are NOT necessarily wrong: "
                    "a question-only model cannot see the profile the reference policy used.",
        },
        "false_abstention_by_category": {k: {"n": v["n"], "model_abstained": v["abstained"]} for k, v in by_cat.items()},
    }
    json.dump(out, open(OUT / "pilot_posthoc.json", "w", encoding="utf-8"), indent=2)
    return out


# ------------------------------------------------- B. reference-policy sensitivity
def policy_sensitivity():
    from src.decision import candidate_evaluator as ce
    from src.decision.ground_truth import evaluate_scenario, load_scenarios, load_users

    users = {u.user_id: u for u in load_users()}
    scenarios = load_scenarios()

    def run():
        out = {}
        for s in scenarios:
            rec = evaluate_scenario(users[s.user_id], s)
            out[s.scenario_id] = (s.scenario_type.value, rec.decision if hasattr(rec, "decision") else None, rec)
        return out

    def key(rec):
        d = rec.model_dump()
        for k in ("ground_truth_decision", "decision", "selected_candidate", "decision_id"):
            if k in d and d[k] is not None:
                return str(d[k])
        return json.dumps({k: v for k, v in d.items() if "abstain" in k.lower()}, sort_keys=True, default=str)

    base = {sid: key(r[2]) for sid, r in run().items()}
    types = {s.scenario_id: s.scenario_type.value for s in scenarios}
    report = {"label": "Reference-policy sensitivity; constants patched in memory, files untouched",
              "baseline_decisions": dict(Counter(base.values())), "n": len(base), "runs": []}

    grid = [
        ("MIN_ACTIONABLE_AMOUNT", 500.0), ("MIN_ACTIONABLE_AMOUNT", 2000.0),
        ("HEALTHY_SAVINGS_RATE", 0.15), ("HEALTHY_SAVINGS_RATE", 0.25),
        ("EXPENSE_RATIO_CONCERN_THRESHOLD", 0.60), ("EXPENSE_RATIO_CONCERN_THRESHOLD", 0.80),
        ("MAX_PLAUSIBLE_SAVINGS_RATE", 0.20), ("MAX_PLAUSIBLE_SAVINGS_RATE", 0.40),
        ("RETIREMENT_TARGET_FALLBACK_MULTIPLE", 8), ("RETIREMENT_TARGET_FALLBACK_MULTIPLE", 12),
        ("HIGH_APR_CEILING", 0.20), ("HIGH_APR_CEILING", 0.30),
    ]
    for name, value in grid:
        orig = getattr(ce, name)
        setattr(ce, name, value)
        try:
            new = {sid: key(r[2]) for sid, r in run().items()}
        finally:
            setattr(ce, name, orig)
        changed = [sid for sid in base if base[sid] != new[sid]]
        per_type = Counter(types[s] for s in changed)
        report["runs"].append({"constant": name, "original": orig, "tested": value,
                               "changed": len(changed), "of": len(base),
                               "changed_by_type": dict(per_type)})
    # restore check
    assert {sid: key(r[2]) for sid, r in run().items()} == base, "constants not restored"
    json.dump(report, open(OUT / "policy_sensitivity.json", "w", encoding="utf-8"), indent=2)

    # ----- literacy adjustment
    from src.models.user import FinancialLiteracy
    orig = dict(ce.LITERACY_EQUITY_ADJUSTMENT)
    inv = [s for s in scenarios if s.scenario_type.value == "INVESTMENT_ALLOCATION"]
    lit = {u: users[u].financial_literacy.value for u in users}
    by_lit = defaultdict(Counter)
    for s in inv:
        by_lit[lit[s.user_id]][base[s.scenario_id]] += 1
    out = {"label": "Counterfactual: set the literacy adjustment to 0 (in memory)", "n_investment": len(inv)}
    for adj_name, adj in (("zero", 0.0), ("half(0.035)", 0.035), ("double(0.14)", 0.14)):
        for k in ce.LITERACY_EQUITY_ADJUSTMENT:
            ce.LITERACY_EQUITY_ADJUSTMENT[k] = {FinancialLiteracy.LOW: -adj, FinancialLiteracy.MEDIUM: 0.0, FinancialLiteracy.HIGH: adj}[k]
        try:
            new = {s.scenario_id: key(evaluate_scenario(users[s.user_id], s)) for s in inv}
        finally:
            ce.LITERACY_EQUITY_ADJUSTMENT.update(orig)
        chg = [s for s in new if new[s] != base[s]]
        chg_lit = Counter(lit[next(x.user_id for x in inv if x.scenario_id == s)] for s in chg)
        out[adj_name] = {"changed": len(chg), "of": len(inv), "changed_by_literacy": dict(chg_lit),
                         "decision_counts": dict(Counter(new.values()))}
    out["current_decision_by_literacy"] = {k: dict(v) for k, v in by_lit.items()}
    out["literacy_group_sizes"] = dict(Counter(lit[s.user_id] for s in inv))
    json.dump(out, open(OUT / "literacy_adjustment.json", "w", encoding="utf-8"), indent=2)
    return report, out


# ---------------------------------------------------- C. end-to-end examples
def worked_examples():
    from src.decision.ground_truth import load_scenarios, load_users
    from src.evaluation.faithfulness import metrics, omissions, verify
    from src.explanation.claims import Claim, render
    from src.explanation.generate import explain
    from src.models.experiment import ConfigurationName, ExecutionMetadata, build_experiment_input
    from src.pipeline.copilot import run_pipeline
    from src.retrieval.adapter import RetrievalAdapter

    users = {u.user_id: u for u in load_users()}
    scen = {s.scenario_id: s for s in load_scenarios()}
    retriever = RetrievalAdapter()
    gt = {r["scenario_id"]: r for r in json.load(open(REPO / "data/synthetic/ground_truth.json", encoding="utf-8"))["ground_truth"]}
    results = {}
    pairs = []
    for sid, tag in (("S001272", "decision"), ("S003062", "abstention")):
        s = scen[sid]
        profile = users[s.user_id]
        meta = ExecutionMetadata(configuration=ConfigurationName.FULL_COPILOT)
        rec = run_pipeline(build_experiment_input(s), profile, f"paper-example-{tag}", meta, retriever)
        exp = explain(rec)
        verdicts = verify(exp, rec)
        pairs.append((exp, rec))
        doc = {
            "label": "ILLUSTRATIVE software trace on one frozen synthetic scenario; not an experiment and not a result",
            "scenario": {"id": sid, "type": s.scenario_type.value, "question": s.question},
            "profile_used": profile.model_dump(mode="json"),
            "reference_policy_record_for_comparison": {k: gt[sid].get(k) for k in list(gt[sid])[:8]},
            "audit_record": json.loads(rec.model_dump_json()),
            "explanation_text": exp.text,
            "claims": [{"predicate": c.predicate, "args": c.args, "text": c.text, "verdict": v.value}
                       for c, v in zip(exp.claims, verdicts)],
            "omissions": omissions(exp, rec),
        }
        json.dump(doc, open(OUT / f"worked_example_{tag}.json", "w", encoding="utf-8"), indent=2, default=str)
        results[tag] = doc

    # ----- faithfulness demo: genuine vs seeded corruptions (validator behaviour only)
    exp, rec = pairs[0]
    demo = {"label": "Validator behaviour on seeded corruptions of ONE explanation; shows the checker can detect "
                     "contradictions in the audit record, not that explanations are good or that this generalises",
            "genuine": metrics([(exp, rec)])}
    corrupted = []
    for i, c in enumerate(exp.claims):
        if c.predicate in ("candidate_score", "profile_value", "outranks", "selected"):
            args = dict(c.args)
            for k, v in args.items():
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    args[k] = v + 1.0
                    break
            else:
                continue
            bad = Claim(predicate=c.predicate, args=args, text=render(c.predicate, args))
            claims = list(exp.claims)
            claims[i] = bad
            e2 = exp.model_copy(update={"claims": claims})
            corrupted.append({"mutated_predicate": c.predicate, "verdict": verify(e2, rec)[i].value})
    attributed = exp.model_copy(update={"claims": list(exp.claims) + [
        Claim(predicate="evidence_supports", args={"evidence_id": "x", "candidate_id": rec.decision.selected_candidate_id or "x"},
              text=render("evidence_supports", {"evidence_id": "x", "candidate_id": rec.decision.selected_candidate_id or "x"}))]})
    corrupted.append({"mutated_predicate": "evidence_supports (added)", "verdict": verify(attributed, rec)[-1].value})
    demo["seeded_corruptions"] = corrupted
    json.dump(demo, open(OUT / "faithfulness_demo.json", "w", encoding="utf-8"), indent=2, default=str)
    return results, demo


if __name__ == "__main__":
    p = pilot()
    print("pilot abstention confusion:", p["abstention_confusion_all_35"]["TP"], p["abstention_confusion_all_35"]["FP"],
          p["abstention_confusion_all_35"]["FN"], p["abstention_confusion_all_35"]["TN"])
    rep, lit = policy_sensitivity()
    for r in rep["runs"]:
        print(r["constant"], r["tested"], r["changed"], "/", r["of"])
    print({k: v for k, v in lit.items() if k in ("zero", "half(0.035)", "double(0.14)")})
    res, demo = worked_examples()
    print(res["decision"]["explanation_text"][:600])
    print(res["abstention"]["explanation_text"][:600])
    print(demo["seeded_corruptions"])
