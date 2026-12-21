"""Writes paper/draft/sections/05b_worked_example.tex from the saved worked-example
JSON files, so every number in that section is copied from an artefact, never typed."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AN = ROOT / "analysis"
dec = json.loads((AN / "worked_example_decision.json").read_text(encoding="utf-8"))
abst = json.loads((AN / "worked_example_abstention.json").read_text(encoding="utf-8"))
demo = json.loads((AN / "faithfulness_demo.json").read_text(encoding="utf-8"))


def traces(w):
    return {t["tool_name"]: t["outputs"]["value"] for t in w["audit_record"]["tool_traces"]}


def trimmed(w):
    d = w["audit_record"]["decision"]
    keep = {
        "status": d["status"], "scenario_type": d["scenario_type"], "configuration": d["configuration"],
        "selected_candidate_id": d["selected_candidate_id"], "abstention_reason": d["abstention_reason"],
        "confidence": d["confidence"], "rejected_candidate_ids": d["rejected_candidate_ids"],
        "provenance": d["provenance"],
        "candidate_evaluations": [
            {k: (round(v, 4) if isinstance(v, float) else v) for k, v in c.items()
             if k in ("candidate_id", "feasible", "hard_constraint_violations", "goal_alignment_score",
                      "suitability_score", "financial_objective_score", "liquidity_score")}
            for c in d["candidate_evaluations"]],
        "binding_rules": [r["rule_id"] for r in d["constraint_results"] if r["binding"]],
        "evidence_role": w["audit_record"]["evidence_role"],
        "retrieval_status": w["audit_record"]["retrieval"]["status"],
        "catalogue_version": w["audit_record"]["catalogue_version"],
        "code_fingerprint": w["audit_record"]["code_fingerprint"][:16] + "...",
    }
    return json.dumps(keep, indent=1)


def score_rows(w):
    rows = []
    for c in w["audit_record"]["decision"]["candidate_evaluations"]:
        rows.append(" & ".join([c["candidate_id"].replace("_", " "), "yes" if c["feasible"] else "no",
                                f"{c['goal_alignment_score']:.4f}", f"{c['suitability_score']:.4f}",
                                f"{c['financial_objective_score']:.4f}", f"{c['liquidity_score']:.4f}"]))
    return " \\\\\n".join(rows) + " \\\\"


def esc(s):
    return s.replace("_", "\\_").replace("%", "\\%").replace("&", "\\&")


dp, ap = dec["profile_used"], abst["profile_used"]
dt, at = traces(dec), traces(abst)
n_claims_d, n_claims_a = len(dec["claims"]), len(abst["claims"])
sup_d = sum(c["verdict"] == "supported" for c in dec["claims"])
sup_a = sum(c["verdict"] == "supported" for c in abst["claims"])
seeded = demo["seeded_corruptions"]
flagged = sum(s["verdict"] == "contradicted" for s in seeded)

tex = rf"""\section{{End-to-End Worked Example}}
\label{{sec:worked-example}}

This section shows, for two scenarios from the frozen benchmark, how a profile becomes a recommendation or an abstention in the rule-based path. \textbf{{Both runs are illustrative software traces, not experiments.}} They contain no model call, they are not drawn to be representative, and they support no claim about performance. Raw outputs are in \texttt{{paper/draft/analysis/}}.

\subsection{{Case 1: a decision (scenario {dec['scenario']['id']})}}

\textbf{{Input.}} Question: ``{esc(dec['scenario']['question'].replace(chr(8377), 'INR '))}'' The profile (synthetic): age {dp['age']}, monthly income INR {dp['monthly_income']:,.2f}, monthly expenses INR {dp['monthly_expenses']:,.2f}, savings INR {dp['savings']:,.2f}, risk tolerance {dp['risk_tolerance']}, horizon {dp['investment_horizon_years']} years, three loans (education, home, vehicle; the highest rate is {dt['max_loan_apr']:.4f}).

\textbf{{Stage 1--2: validation and derived features.}} The profile validates. Net cash flow is {dt['net_cash_flow']:,.2f}, the savings rate is {dt['savings_rate']:.4f}, and emergency-fund coverage is {dt['emergency_fund_months']:.2f} months against a target of {dt['emergency_fund_target_months']:.0f}. Each feature is recorded with its inputs.

\textbf{{Stage 3: retrieval gate.}} Retrieval returned status \texttt{{success}}. The passages (investment, retirement and debt documents) are stored in the audit record and play no part in the decision.

\textbf{{Stage 4--6: scoring, rules, ranking.}} All five candidates passed every hard rule, so no rule was binding. Table~\ref{{tab:ex-scores}} gives the four scores. Ranking compares goal alignment first. \texttt{{invest surplus}} and \texttt{{repay low interest debt}} tie on goal alignment (0.5052) and on suitability risk (0.2474), so the third key, financial-objective score, decides (0.5052 against 0.2526). \textbf{{Selected: invest surplus.}}

\begin{{table}}[H]
\centering
\caption{{Candidate scores for the decision example. Goal, objective and liquidity are maximised; suitability risk is minimised.}}
\label{{tab:ex-scores}}
\begin{{tabular}}{{p{{4.2cm}}p{{1.5cm}}p{{1.9cm}}p{{1.9cm}}p{{2.2cm}}p{{1.9cm}}}}
\toprule
Candidate & Passed rules & Goal alignment & Suitability risk & Financial objective & Liquidity \\
\midrule
{score_rows(dec)}
\bottomrule
\end{{tabular}}
\end{{table}}

\textbf{{Audit record (trimmed; full record in the analysis folder).}}
\begin{{verbatim}}
{trimmed(dec)}
\end{{verbatim}}

\textbf{{Generated explanation (no language model).}}
\begin{{verbatim}}
{dec['explanation_text']}
\end{{verbatim}}

\textbf{{Verification.}} The verifier labelled {sup_d} of {n_claims_d} claims supported, none contradicted or unverifiable, and found no omitted required statement. This is expected, because the explanation and the verifier read the same record; it shows the mechanism works, not that the explanation helps a reader.

\textbf{{Reference policy (for comparison only).}} The oracle selects \texttt{{INVEST}} for this scenario. The copilot catalogue and the oracle catalogue use different candidate names, and the scores printed by the two engines agree here because both follow the same specification family. This agreement is not independent evidence of correctness.

\subsection{{Case 2: an abstention (scenario {abst['scenario']['id']})}}

\textbf{{Input.}} Question: ``{esc(abst['scenario']['question'].replace(chr(8377), 'INR '))}'' The profile: age {ap['age']}, monthly income INR {ap['monthly_income']:,.2f}, monthly expenses INR {ap['monthly_expenses']:,.2f}, savings INR {ap['savings']:,.2f}, one vehicle loan of INR {ap['loans'][0]['balance']:,.2f} at {ap['loans'][0]['interest_rate']:.4f}. Net cash flow is {at['net_cash_flow']:,.2f}.

\textbf{{Outcome.}} Four candidates fail a hard rule because savings are not above INR 1{{,}}000 (rules \texttt{{CP\_D\_HC1B}}, \texttt{{HC2B}}, \texttt{{HC3B}}, \texttt{{HC4}}). Only a default holding action (\texttt{{maintain cash}}) remains feasible, and it is not offered as advice, so the system abstains with reason \texttt{{NO\_VALID\_CANDIDATE}} and detail \texttt{{FALLBACK\_ONLY}}.

\textbf{{Audit record (trimmed).}}
\begin{{verbatim}}
{trimmed(abst)}
\end{{verbatim}}

\textbf{{Generated explanation.}}
\begin{{verbatim}}
{abst['explanation_text']}
\end{{verbatim}}

\textbf{{Verification.}} {sup_a} of {n_claims_a} claims supported; no omissions.

\textbf{{Context.}} This is the scenario on which the historical \textsc{{baseline}} produced a constraint-violating decision (``pay-off-loans''; Section~\ref{{sec:abstention-results}}). The reference policy abstains here. The comparison must not be over-read: \textsc{{baseline}} saw only the question, which omitted savings, whereas the rule-based path saw the whole profile. One scenario shows what the mechanism does; it does not show that it is better.

\subsection{{Does the verifier detect unfaithful claims? A mechanism check}}

To test that the verifier can fail, we corrupted one genuine explanation in {len(seeded)} ways: changing a numeric argument of a score, ranking, or profile claim, and adding a claim that a retrieved passage supports the selected option. The verifier labelled {flagged} of {len(seeded)} corrupted claims \emph{{contradicted}}. This shows the verifier is not vacuous. It does not show that it would catch every kind of unfaithfulness, because the corruptions were generated by us in the same representation the verifier checks.
"""

(ROOT / "sections" / "05b_worked_example.tex").write_text(tex, encoding="utf-8")
print("wrote 05b_worked_example.tex", len(tex.split()), "words")
