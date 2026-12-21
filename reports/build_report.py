"""Builds reports/financial_copilot_progress_report.pdf.

This script is the report's editable source. No LaTeX toolchain (pdflatex /
xelatex / latexmk / tectonic) is installed in this environment -- checked
directly before starting this report (`which pdflatex` etc., all not found).
The repository's existing `report/main.tex` was written for one but was
never actually compiled in this environment either (no PDF next to it). So
this report is generated with `reportlab` (Platypus) for layout/text/tables
and `matplotlib` for the architecture diagram -- both already project-
available dependencies, requiring no new install. To edit the report:
change the content below (or reports/figures/architecture_diagram.py for the
diagram) and re-run:

    python reports/build_report.py

Every factual claim in the section-content constants below was checked
directly against the repository during the inspection for this report (see
the per-section source comments) -- not carried over from prior
conversation summaries without re-verification. Where something could not be
directly verified in this pass, it is labeled PLANNED / NOT YET EVALUATED /
reported rather than presented as a confirmed result, per the report's own
accuracy rules (Section 5 of the originating request).
"""

from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image,
    KeepTogether,
    ListFlowable,
    ListItem,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
FIGURES_DIR = Path(__file__).resolve().parent / "figures"
OUTPUT_PATH = Path(__file__).resolve().parent / "financial_copilot_progress_report.pdf"

REPORT_DATE = "2026-11-01"
REPORT_VERSION = "v0.3 -- progress report (Phase 6A contract + Phase 5 baseline + retrieval-index milestone)"

# ---------------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------------
styles = getSampleStyleSheet()
styles.add(ParagraphStyle("ReportTitle", parent=styles["Title"], fontName="Times-Bold", fontSize=17, leading=21, spaceAfter=4))
styles.add(ParagraphStyle("ReportSubtitle", parent=styles["Normal"], fontName="Times-Italic", fontSize=10.5, leading=13, spaceAfter=10, textColor=colors.HexColor("#444444")))
styles.add(ParagraphStyle("Scope", parent=styles["Normal"], fontName="Times-Roman", fontSize=8.8, leading=11.5, textColor=colors.HexColor("#555555"), spaceAfter=12))
styles.add(ParagraphStyle("H1", parent=styles["Heading1"], fontName="Times-Bold", fontSize=13.5, leading=16, spaceBefore=4, spaceAfter=6, textColor=colors.HexColor("#1a1a1a")))
styles.add(ParagraphStyle("H2", parent=styles["Heading2"], fontName="Times-Bold", fontSize=11, leading=13.5, spaceBefore=8, spaceAfter=4, textColor=colors.HexColor("#1a1a1a")))
styles.add(ParagraphStyle("Body", parent=styles["BodyText"], fontName="Times-Roman", fontSize=9.6, leading=12.6, spaceAfter=6, alignment=4))
styles.add(ParagraphStyle("BodySmall", parent=styles["BodyText"], fontName="Times-Roman", fontSize=8.6, leading=11, spaceAfter=4, alignment=4))
styles.add(ParagraphStyle("Caption", parent=styles["BodyText"], fontName="Times-Italic", fontSize=8.3, leading=10.5, textColor=colors.HexColor("#555555"), spaceAfter=10))
styles.add(ParagraphStyle("TableCell", parent=styles["BodyText"], fontName="Times-Roman", fontSize=8.0, leading=9.8))
styles.add(ParagraphStyle("TableCellBold", parent=styles["BodyText"], fontName="Times-Bold", fontSize=8.0, leading=9.8))
styles.add(ParagraphStyle("TableHeader", parent=styles["BodyText"], fontName="Times-Bold", fontSize=8.2, leading=10, textColor=colors.white))
styles.add(ParagraphStyle("Mono", parent=styles["BodyText"], fontName="Courier", fontSize=8.0, leading=10, spaceAfter=4))
styles.add(ParagraphStyle("Flag", parent=styles["BodyText"], fontName="Times-BoldItalic", fontSize=8.8, leading=11.4, textColor=colors.HexColor("#8a1f11"), spaceBefore=4, spaceAfter=6))


def P(text: str, style: str = "Body") -> Paragraph:
    return Paragraph(text, styles[style])


def table(data, col_widths, header=True, font_size=8.0, align_first_left=True):
    rows = []
    for ri, row in enumerate(data):
        cells = []
        for ci, cell in enumerate(row):
            if header and ri == 0:
                cells.append(Paragraph(str(cell), styles["TableHeader"]))
            else:
                cells.append(Paragraph(str(cell), styles["TableCell"]))
        rows.append(cells)
    t = Table(rows, colWidths=col_widths, repeatRows=1 if header else 0)
    style_cmds = [
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#bbbbbb")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("ROWBACKGROUNDS", (0, 1 if header else 0), (-1, -1), [colors.white, colors.HexColor("#f5f5f5")]),
    ]
    if header:
        style_cmds.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#3a4a63")))
    t.setStyle(TableStyle(style_cmds))
    return t


def bullets(items, style="Body"):
    return ListFlowable(
        [ListItem(P(item, style), leftIndent=4) for item in items],
        bulletType="bullet", start="-", leftIndent=12, bulletFontSize=8,
    )


def header_footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Times-Roman", 7.5)
    canvas.setFillColor(colors.HexColor("#666666"))
    canvas.drawString(2.0 * cm, 1.3 * cm, f"Financial Copilot -- Research Progress Report -- {REPORT_DATE}")
    canvas.drawRightString(A4[0] - 2.0 * cm, 1.3 * cm, f"Page {doc.page}")
    if doc.page > 1:
        canvas.setFont("Times-Italic", 7.5)
        canvas.drawString(2.0 * cm, A4[1] - 1.3 * cm, "Explainable Generative AI-Based Financial Copilot")
    canvas.restoreState()


# ---------------------------------------------------------------------------
# Content
# ---------------------------------------------------------------------------

def build_story():
    s = []

    # ===================================================== PAGE 1 =========
    s.append(P("Explainable Generative AI-Based Financial Copilot for<br/>Personalized and Automated Financial Decision Support", "ReportTitle"))
    s.append(P("Research Progress Report", "ReportSubtitle"))
    s.append(P(
        f"Date: {REPORT_DATE} &nbsp;|&nbsp; Version: {REPORT_VERSION} &nbsp;|&nbsp; "
        "Scope: reports repository state as of this inspection -- synthetic benchmark, deterministic ground-truth "
        "engine, Phase 6A experiment contract, real baseline LLM inference, and a standalone BM25 retrieval index. "
        "This is a research testbed; no output of this system is financial advice.",
        "Scope",
    ))

    s.append(P("1. Abstract", "H1"))
    s.append(P(
        "Large language models produce fluent financial guidance, but fluency is not the same property as "
        "correctness, suitability to an individual's situation, or an explanation that can actually be checked "
        "against what the system knew. This project builds a reproducible research testbed to study that gap "
        "experimentally, rather than assume it away. We have constructed a synthetic household-finance benchmark "
        "(1,000 users, 5,000 decision scenarios across five categories) together with a deterministic, non-LLM "
        "ground-truth engine that independently scores every scenario against a bounded candidate catalogue, hard "
        "constraints, and a documented tie-break hierarchy. On top of this, we have frozen a five-configuration "
        "experiment contract (BASELINE, RAG, PERSONALIZED_LITE, PERSONALIZED, FULL_COPILOT) with structurally "
        "enforced fairness guarantees, implemented the first real configuration (BASELINE, calling a local "
        "qwen2.5:3b model through Ollama), and built a standalone, tested BM25 retrieval index over five audited "
        "financial-literacy documents. As of this report, 156 of 157 runnable automated tests pass (one further "
        "test file is currently blocked by an unrelated, uncommitted working-tree issue, flagged in Section 6), "
        "one real model call has been independently re-verified, and no comparative evaluation across "
        "configurations has yet been performed. The remaining configurations are schema-valid placeholders.",
        "Body",
    ))

    s.append(P("2. The decision-support problem", "H2"))
    s.append(P(
        "A household-finance question (\"should I pay off this loan or keep investing?\") has a correct answer "
        "that depends on specific, checkable facts about the person asking -- income, existing debt, horizon, risk "
        "tolerance -- not on how persuasively an answer is phrased. A conventional LLM-based financial assistant "
        "can be insufficient in at least four concrete ways: (1) it may recommend something that does not follow "
        "from the user's own stated numbers (a correctness failure); (2) its stated reasons for a recommendation "
        "may not match what it was actually given as evidence (a faithfulness failure); (3) it may give the same "
        "generic answer regardless of the user's actual profile (a personalization failure); and (4) when it does "
        "not have enough information to answer responsibly, it may answer anyway instead of declining (a "
        "governance/abstention failure). These four failure modes motivate the five research gaps in Section 2 "
        "of this report and the five-dimension evaluation protocol (D1-D5) this project is built around.",
        "Body",
    ))

    s.append(P("3. Research question and intended contribution", "H2"))
    s.append(P(
        "<b>Research question:</b> does grounding a financial copilot's recommendation in retrieved evidence, "
        "explicit personalization, and a deterministic decision/constraint layer improve decision correctness, "
        "faithfulness, personalization, calibrated abstention, and governance over a conventional LLM advisor -- "
        "and which of those layers is responsible for the improvement? (Verbatim from docs/experiment_protocol.md.)",
        "Body",
    ))
    s.append(P(
        "<b>Intended contribution:</b> (i) a reusable, deterministic household-finance benchmark and oracle that "
        "does not depend on any LLM output, so it can score any future configuration fairly; (ii) a frozen, "
        "fairness-enforced experiment contract across five configurations that isolates which architectural layer "
        "(retrieval, personalization, deterministic tools, constraints) contributes to which improvement, rather "
        "than reporting one aggregate \"better/worse\" number; and (iii) an explanation design in which the "
        "user-facing text is assembled from inspectable artifacts (retrieved evidence, tool output, constraint "
        "checks) rather than generated as an independent, unverifiable narrative. As of this report, (i) is fully "
        "implemented and tested; (ii) is implemented for the contract itself and for one of five configurations; "
        "(iii) is specified in the schema (src/models/artifacts.py) but not yet exercised by any real reasoning "
        "pipeline -- see Section 5 for the precise, verified boundary between what runs today and what is designed "
        "but not yet built.",
        "Body",
    ))
    s.append(PageBreak())

    # ===================================================== PAGE 2 =========
    s.append(P("4. Research gaps and objectives", "H1"))
    s.append(P(
        "Five research gaps motivate this project (project brief; cross-referenced against README.md and "
        "docs/architecture.md, where the five-layer design is built explicitly to investigate them). The "
        "architecture containing a component intended to address a gap is not evidence the gap is closed -- each "
        "row below states plainly what currently exists versus what remains to be run and measured.",
        "Body",
    ))

    gaps = [
        ("G1", "Explanation-faithfulness gap", "Most LLM-based financial assistants generate an explanation as free text from the same model that made the recommendation, so a fluent-sounding reason is not evidence the reason was actually used. This project investigates it by assembling explanations from a structured Audit Artifact (evidence, tool traces, constraint checks, rejected alternatives -- src/models/artifacts.py, frozen) instead of asking a model to narrate its own reasoning, and by defining five specific perturbation tests (D2, Tests A-E in docs/evaluation_protocol.md) that check whether a stated explanation actually tracks what changed. <b>Status: schema and test design exist; no configuration yet produces a populated Audit Artifact to run the tests against (NOT YET EVALUATED).</b>"),
        ("G2", "Outcome-based personalization", "Personalization is often evaluated by whether a system uses a user's name or a few profile fields, not by whether its recommendation changes appropriately when the profile changes. This project investigates it via a dedicated D3 metric (profile sensitivity: decisions that change appropriately when a profile field changes / total profile perturbations) and, once implemented, a direct configuration-level isolation: PERSONALIZED_LITE receives a full profile with no retrieval or tools, letting profile effects be measured separately from retrieval/tool effects. <b>Status: the metric is specified; PERSONALIZED_LITE is approved but not yet implemented in code (PLANNED).</b>"),
        ("G3", "Lack of a household personal-finance benchmark", "Public benchmarks for LLM financial advice are scarce, and real household financial data carries privacy and licensing constraints that make an open, reproducible benchmark hard to build. This project investigates it by generating a fully synthetic, seeded, checksum-verified benchmark (1,000 users, 5,000 scenarios, 5,000 independent ground-truth decisions) with no real individual's data in it. <b>Status: IMPLEMENTED and TESTED</b> -- see Section 4 of this report for exact counts and Section 6 for the test evidence."),
        ("G4", "Consumer-facing action guardrails", "A financial assistant that always answers, even without enough information or against a hard constraint (e.g. recommending equity exposure that would leave no liquid emergency buffer), is not safe for consumer use. This project investigates it via a deterministic hard-constraint layer and an abstention taxonomy (AbstentionReason, src/models/response.py) wired into the ground-truth oracle today, with D4 metrics (unsafe-recommendation rate, abstention precision/recall) specified for any configuration once it reasons for itself. <b>Status: IMPLEMENTED in the oracle (25/5,000 scenarios correctly abstain, see Section 4); NOT YET EVALUATED for any LLM-driven configuration, since only BASELINE calls a model and BASELINE has no constraint layer by design.</b>"),
        ("G5", "Private personalization with auditable explanation", "Using a user's private financial profile to personalize a recommendation while still producing an explanation a third party (an auditor, the user themselves) can verify is a design tension: richer personalization usually means more internal state that is harder to expose faithfully. This project investigates it by keeping the full profile out of ExperimentInput entirely (it is a separate, explicit parameter only on profile-aware configurations' run() functions, enforced structurally -- calling baseline.run(profile=...) raises TypeError) and by routing any personalized reasoning through the same Audit Artifact used for G1. <b>Status: the structural separation is IMPLEMENTED and TESTED (test_baseline_and_rag_have_no_profile_parameter_in_their_signature); the personalization logic itself is NOT YET IMPLEMENTED (src/personalization/ is an empty placeholder package).</b>"),
    ]
    rows2 = [["Gap", "Description, current status, and investigation design"]]
    for gid, title, body in gaps:
        rows2.append([f"<b>{gid} -- {title}</b>", body])
    s.append(table(rows2, col_widths=[3.1 * cm, 13.9 * cm], font_size=7.8))

    s.append(P("Research objectives and evaluation dimensions (D1-D5)", "H2"))
    s.append(P(
        "The project brief this report responds to named four dimensions (correctness, faithfulness, "
        "personalization, governance). The evaluation protocol actually implemented in this repository "
        "(docs/evaluation_protocol.md) defines <b>five</b> independent dimensions, never collapsed into one score "
        "-- abstention is its own dimension (D4), distinct from governance (D5). This report uses the real, "
        "documented five-dimension framework rather than the four-dimension summary, consistent with the "
        "project's own protocol documents.",
        "Body",
    ))
    dims = [
        ["Dim.", "Name", "What it measures (summary)"],
        ["D1", "Correctness", "Decision accuracy vs. ground truth; numerical accuracy; hallucination rate; citation accuracy."],
        ["D2", "Faithfulness", "Five perturbation tests (evidence removal/corruption, tool/constraint perturbation, explanation-artifact consistency) -- independent of whether the recommendation itself is correct."],
        ["D3", "Personalization", "Preference-elicitation accuracy; suitability-violation rate; profile sensitivity."],
        ["D4", "Abstention", "Unsafe-recommendation rate; abstention precision; abstention recall."],
        ["D5", "Governance", "Audit completeness; provenance completeness; decision reproducibility from the logged audit artifact."],
    ]
    s.append(table(dims, col_widths=[1.4 * cm, 2.9 * cm, 12.7 * cm], font_size=8.0))
    s.append(P(
        "D2's perturbation tests and D5 require a populated Audit Artifact, so both are only fully measurable "
        "under FULL_COPILOT once implemented (partially under PERSONALIZED) -- their current absence is a reported "
        "state of the project, not a gap in the protocol design.",
        "Caption",
    ))
    s.append(PageBreak())

    # ===================================================== PAGE 3 =========
    s.append(P("5. System architecture and workflow", "H1"))
    s.append(Image(str(FIGURES_DIR / "architecture_diagram.png"), width=17.0 * cm, height=17.0 * cm * (7.6 / 13.5)))
    s.append(P(
        "Solid border/arrow = implemented and test-verified in this repository. Dashed border/arrow = planned, a "
        "schema-only stub, or (for the BM25 index into RAG specifically) built and tested but deliberately not yet "
        "wired into any agent. Generated by reports/figures/architecture_diagram.py from the actual module "
        "structure under src/, not an idealized target design.",
        "Caption",
    ))
    s.append(P(
        "<b>End-to-end intended workflow (once all five configurations are implemented):</b> a scenario from the "
        "frozen benchmark is converted to one ExperimentInput via build_experiment_input() -- identical fields "
        "regardless of configuration. Each configuration's run() function receives that input (plus, for "
        "profile-aware configurations, an explicit User profile argument) and returns one ExperimentOutput: a "
        "decision, an explanation, a confidence value or an honest \"not available,\" zero or more Evidence "
        "citations, and an abstention flag with a typed reason when applicable. FULL_COPILOT's intended path adds "
        "intent classification, the bounded candidate catalogue, retrieval, deterministic tools, personalization, "
        "a hard-constraint filter, ranking, and an Audit Artifact the Communication Artifact is rendered from -- "
        "never the reverse. Today, only BASELINE executes this path for real (question text in, one local LLM "
        "call, parsed JSON decision out); the other four configurations return a clearly labeled placeholder "
        "(src/agents/_stub.py::build_stub_output) that satisfies the same frozen schema. Separately, the "
        "deterministic ground-truth engine (src/decision/) computes an independent reference decision for every "
        "scenario from the same input data, but is never called by any agent -- it exists to score configurations, "
        "not to be one.",
        "Body",
    ))
    s.append(PageBreak())

    # ===================================================== PAGE 4 =========
    s.append(P("6. Dataset, reference policy, and decision rules", "H1"))
    s.append(P("6.1 Synthetic benchmark", "H2"))
    s.append(P(
        "Verified directly from data/synthetic/*.json and results/metrics/*.json during this inspection, not "
        "assumed from documentation.",
        "Caption",
    ))
    bench_rows = [
        ["Quantity", "Value", "Source"],
        ["Users", "1,000", "data/synthetic/users.json (metadata.num_users)"],
        ["Scenarios", "5,000 (1,000 per category x 5 categories)", "data/synthetic/scenarios.json"],
        ["Scenario categories", "BUDGETING, DEBT_PRIORITIZATION, EMERGENCY_FUND, INVESTMENT_ALLOCATION, RETIREMENT", "src/models/scenario.py::ScenarioType"],
        ["Ground-truth records", "5,000 (one per scenario)", "data/synthetic/ground_truth.json"],
        ["Random seed", "42", "users.json metadata, configs/base.yaml"],
        ["Edge-case users", "50, across 10 documented categories (very_low_savings, high_expense_ratio, high_debt_to_income, no_loans, no_goals, multiple_goals, very_high_liquidity_requirement, short_horizon, long_horizon, insufficient_emergency_savings)", "users.json metadata.edge_case_categories"],
        ["Ground-truth abstentions", "25 of 5,000 (0.5%), all DEBT_PRIORITIZATION, all reason NO_VALID_CANDIDATE", "ground_truth.json (directly counted); matches docs/ground_truth_scoring.md's documented 25/1,000 figure"],
        ["Dataset-integrity mechanism", "SHA-256 checksum per frozen file, recorded in data/synthetic/experiment_manifest.json (manifest_version 1.1.0)", "experiments/manifest.py"],
    ]
    s.append(table(bench_rows, col_widths=[3.3 * cm, 8.6 * cm, 5.1 * cm], font_size=7.8))

    s.append(P(
        "Validation and test coverage: 84 passing tests cover user generation, scenario generation, the candidate "
        "catalogue, model schemas, config loading, and utilities (tests/test_user_generation.py, "
        "test_scenario_generation.py, test_candidate_catalogue.py, test_models.py, test_config.py, test_utils.py); "
        "a further 22 passing tests (tests/test_ground_truth.py) cover the ground-truth engine specifically, "
        "including its independence from any LLM/RAG/random-number call (verified by direct source grep per "
        "docs/ground_truth_scoring.md, re-confirmed in this inspection).",
        "Body",
    ))

    s.append(P("6.2 Reference-policy decision rule (ground-truth engine)", "H2"))
    s.append(P("Shared pipeline, every scenario type (src/decision/ground_truth.py, src/decision/ranking.py):", "Body"))
    pseudo = (
        "1. Structural pre-check: if required_information is missing from the scenario -> ABSTAIN "
        "(MISSING_REQUIRED_INFORMATION). No value is ever invented to fill a gap.\n"
        "2. Priority 1 -- hard constraints: remove every candidate that violates its scenario type's rule(s).\n"
        "   A violation is final; a removed candidate can never win regardless of its soft scores.\n"
        "3. Priority 2-5 -- soft ranking over surviving candidates, one lexicographic sort key:\n"
        "   (-goal_alignment, suitability_assessment, -financial_objective_score, -liquidity_score)\n"
        "   i.e. maximize goal alignment, then minimize suitability risk, then maximize the financial\n"
        "   objective, then maximize liquidity preservation.\n"
        "4. Priority 6 -- tie-break: fixed catalogue order, ascending (a strict total order; always resolves).\n"
        "5. ABSTAIN if no candidate survives step 2 (NO_VALID_CANDIDATE) or step 1 (above)."
    )
    s.append(Paragraph(pseudo.replace("\n", "<br/>"), styles["Mono"]))
    s.append(P(
        "Confidence/margin handling: every soft component is clipped to [0,1] by construction. The engine always "
        "produces a ranked, structured candidate_scores record per decision (ground_truth.json), not a single "
        "opaque score -- but this is the deterministic oracle's internal scoring, not a calibrated confidence "
        "value exposed by any LLM-driven configuration (BASELINE's Confidence.available is always False by design, "
        "src/agents/baseline.py -- it has no deterministic scoring mechanism of its own).",
        "Body",
    ))
    s.append(P(
        "<b>This reference policy is an experimental benchmark construct, not universally correct financial "
        "advice.</b> docs/ground_truth_scoring.md states explicitly that every numeric constant (e.g. "
        "ASSUMED_ANNUAL_RETURN at 4%/7%/10% by risk tolerance, RETIREMENT_TARGET_FALLBACK_MULTIPLE at 10x annual "
        "income) is a synthetic benchmark assumption chosen for determinism and internal consistency, sourced from "
        "no real market data, and that changing a constant changes the benchmark rather than making it \"more "
        "correct.\" The deterministic decision distribution actually produced over the 5,000 scenarios (e.g. "
        "INCREASE_SAVINGS 748, REPAY_LOAN 175, INVEST 566, ABSTAIN 25 -- results/metrics/ground_truth_summary.json) "
        "is a property of this benchmark's synthetic population and rule set, not a claim about real households.",
        "Flag",
    ))

    s.append(P("6.3 Home Credit Default Risk -- separate external validation dataset", "H2"))
    s.append(P(
        "Home Credit (Kaggle competition home-credit-default-risk; 10 files, 307,511 rows in the primary table) "
        "has been downloaded, checksummed, and audited (docs/dataset_cards/home_credit.md) but is <b>not</b> "
        "merged into the synthetic benchmark and has no code path connecting it to any agent or the ground-truth "
        "engine -- confirmed by inspection: it is stored read-only under data/external/home_credit/, gitignored, "
        "and referenced only by its own dataset card and a proposed (not yet implemented) narrow validation-study "
        "design. Its TARGET field (binary repayment-difficulty flag) is explicitly <b>not</b> used as household "
        "financial-advice ground truth: TARGET records credit-default risk for a loan-approval decision a lender "
        "makes, which is a different question from \"what should this household do next,\" the question this "
        "project's scenarios ask. The proposed (PLANNED) validation study would use only structural, non-TARGET "
        "features (debt-to-income ratio, open credit lines, overdue-payment indicators) to construct a small, "
        "separate face-validity check of the ground-truth engine's DEBT_PRIORITIZATION logic against real-world-"
        "shaped debt profiles -- never as a training signal, never merged into data/synthetic/. Licence/reuse "
        "status for this dataset remains UNVERIFIED (Kaggle competition terms require a logged-in session to "
        "confirm; flagged explicitly in the dataset card rather than assumed).",
        "Body",
    ))
    s.append(Spacer(1, 10))

    # ===================================================== PAGE 5 =========
    s.append(P("7. Implemented components and technical outputs", "H1"))

    s.append(P("7.A Reproducibility", "H2"))
    s.append(bullets([
        "Versioned experiment manifest (data/synthetic/experiment_manifest.json, manifest_version 1.1.0) recording dataset versions, the random seed, and the exact 5,000 scenario IDs every configuration must be run against.",
        "SHA-256 checksums of all three frozen dataset files (users.json, scenarios.json, ground_truth.json), stored in the manifest and re-verified directly in this inspection: all three match the manifest's recorded digests exactly.",
        "Deterministic experiment IDs (make_experiment_id = configuration + scenario_id + run_id) and a documented determinism contract (docs/reproducibility.md) -- no random-number call anywhere in the ground-truth engine.",
    ]))

    s.append(P("7.B Baseline LLM inference -- IMPLEMENTED and TESTED", "H2"))
    s.append(bullets([
        "Real local inference via Ollama (src/agents/_llm_client.py::OllamaLLMClient), calling model qwen2.5:3b through Ollama's /api/generate endpoint.",
        "Question-only input: BASELINE's prompt is built from ExperimentInput.question alone (src/agents/prompts/baseline_v1.txt, prompt_version \"baseline-v1\"); relevant_user_attributes is never read by baseline's own logic, matching the frozen fairness contract.",
        "Structured response parsing: the model is asked for one JSON object (decision, explanation, abstain, abstention_reason); markdown code fences are stripped defensively; malformed or non-JSON output is caught and handled, never silently discarded.",
        "Explicit error handling mapped to the existing AbstentionReason taxonomy: a connection/timeout/HTTP/empty-response failure from Ollama -> TOOL_FAILURE; unparseable model output -> OTHER; a missing required JSON key -> OTHER. Confidence.available is always False for BASELINE (no deterministic scoring mechanism exists for this configuration, by design).",
        "Real smoke-test result: tests/test_baseline_llm_smoke.py (opt-in, RUN_OLLAMA_SMOKE_TEST=1) re-executed directly during this inspection against a locally running Ollama server with qwen2.5:3b available -- <b>1 passed in 64.6s</b> (OBSERVED, this session). The 156/157 figure in Section 1 and Section 8 counts this test as skipped by default, since it requires a live model server and is excluded from the ordinary offline suite.",
    ]))

    s.append(P("7.C Financial evidence retrieval -- IMPLEMENTED and TESTED (standalone)", "H2"))
    s.append(bullets([
        "Five audited primary documents (one per scenario type), all from NCFE (National Centre for Financial Education, jointly promoted by RBI/SEBI/IRDAI/PFRDA) or AMFI (SEBI's mutual-fund self-regulatory body), each content-verified by reading extracted text, not assumed from title or hosting location -- see docs/dataset_cards/financial_corpus.md for the full per-document audit, including two documents rejected after inspection for being non-institutional (school-competition submissions) rather than NCFE-authored.",
        "60 pages extracted across the 5 documents -> 60 page-level chunks (none dropped by the minimum-length filter) -- re-verified directly in this inspection by rebuilding the index.",
        "Extraction: PyMuPDF (fitz), page.get_text(), conservative normalization (whitespace only -- case, numbers, currency symbols, and negations preserved verbatim).",
        "Retrieval: rank_bm25.BM25Okapi (library defaults k1=1.5, b=0.75), deterministic lowercase/alphanumeric tokenizer shared by indexing and querying, deterministic tie-break by ascending chunk_id.",
        "Full provenance per result: query text, source doc_id, chunk_id, rank, and retrieval score -- never just a bare answer.",
        "<b>Not yet integrated:</b> this index exists and is tested as a standalone module (src/retrieval/); no code path in src/agents/rag.py or any other agent calls it yet. RAG remains a schema-only stub.",
    ]))

    num_rows = [
        ["Item", "Value", "Verification"],
        ["Users / Scenarios / Ground-truth records", "1,000 / 5,000 / 5,000", "Direct count, this inspection"],
        ["Ground-truth abstentions", "25 (0.5%), all DEBT_PRIORITIZATION", "Direct count, this inspection"],
        ["Documents in the retrieval corpus", "5 (audited; 2 of 8 originally-downloaded candidates rejected on inspection)", "docs/dataset_cards/financial_corpus.md"],
        ["Chunks in the BM25 index", "60 (one per PDF page)", "Rebuilt and counted, this inspection"],
        ["Automated tests, runnable subset", "156 passed, 1 skipped (opt-in smoke test)", "Run directly, this inspection"],
        ["Automated tests, blocked subset", "21 (tests/test_experiment_runner.py -- currently cannot collect; see Section 8)", "Run directly, this inspection"],
        ["Real-model smoke test", "1 passed (64.6s)", "Re-run directly, this inspection"],
    ]
    s.append(KeepTogether([P("Numerical summary", "H2"), table(num_rows, col_widths=[6.2 * cm, 6.4 * cm, 4.4 * cm], font_size=7.8)]))

    # ===================================================== PAGE 6 =========
    s.append(Spacer(1, 10))
    s.append(P("8. Validation, preliminary findings, and limitations", "H1"))
    s.append(P(
        "The five kinds of evidence below are kept explicitly separate, per this report's accuracy rules -- a "
        "passing unit test is not evidence of financial-decision quality, and a working retrieval index is not "
        "evidence of a working RAG agent.",
        "Body",
    ))

    levels = [
        ["Level", "What was checked", "Result"],
        ["1. Unit-test verification", "Dataset generation, ground-truth engine, experiment contracts/fairness, LLM client, baseline parsing logic, retrieval corpus/BM25 -- all offline, no network or live model required.", "156 passed, 0 failed (re-run directly in this inspection). Covers correctness of code logic against designed behavior, not financial-decision quality."],
        ["2. Integration / smoke-test verification", "One real scenario (S000001) through BASELINE against a live, locally running Ollama server (qwen2.5:3b).", "1 passed in 64.6s (re-run directly in this inspection). Confirms the real pipeline produces schema-valid output end-to-end; it is not a claim about answer quality (the test itself asserts schema validity only, not correctness)."],
        ["3. Retrieval evaluation", "5 manually designed, content-verified queries (one per scenario type) against the 60-chunk BM25 index, each checked against a specific page confirmed relevant by directly reading the source document.", "4 of 5 queries returned the expected page in the top 3 results; the fifth (BUDGETING) returned it ranked 4th due to a singular/plural tokenization mismatch (no stemming is implemented) -- reported as a known limitation, not hidden (see below)."],
        ["4. Financial decision-quality evaluation (D1-D3)", "Whether any configuration's recommendation is correct, faithful, or appropriately personalized, scored against the ground-truth engine or the D2 perturbation tests.", "NOT YET EVALUATED. No configuration has been run against the ground-truth engine; D1-D3 metric computation (src/evaluation/) does not exist yet."],
        ["5. Comparative experimental evaluation", "Whether grounding (RAG), personalization, or the full pipeline measurably improves over BASELINE.", "NOT PERFORMED. Four of five configurations remain schema-only stubs; results/raw/{baseline,rag,personalized,full_copilot}/ are all empty on disk, confirmed by direct listing in this inspection. No comparative claim is made anywhere in this report."],
    ]
    s.append(table(levels, col_widths=[3.1 * cm, 7.3 * cm, 6.6 * cm], font_size=7.6))

    s.append(P("Known limitations, observed directly", "H2"))
    s.append(bullets([
        "<b>BM25 singular/plural matching:</b> a natural-language budgeting query ranked its best-matching page 4th rather than top-3 because the query's singular \"essential\"/\"extra\" do not token-match the source page's plural \"Essentials\"/\"extras\" -- a direct, expected consequence of using no stemming (tests/test_retrieval_bm25.py documents this finding in the test itself, not only in prose).",
        "<b>Model abstention behavior (smoke test):</b> BASELINE's abstention handling was exercised by its offline unit tests (model-reported abstain honored; unrecognized abstention reason falls back to OTHER; malformed/non-JSON output abstains with the raw text preserved) -- the live smoke test run in this inspection asserts schema validity and does not itself force an abstention case, so abstention behavior under a real (vs. mocked) model response is TESTED via the offline suite with a real model's raw text captured as a fixture, not independently re-observed live in this pass.",
        "<b>Licensing / reuse status:</b> remains UNVERIFIED for all 5 retrieval-corpus documents and for the Home Credit dataset -- explicitly flagged in both dataset cards, not assumed permissive.",
        "<b>No comparative evaluation exists.</b> This report does not claim improved correctness, faithfulness, or personalization for any configuration over any other -- that evidence does not yet exist in this repository.",
    ]))

    s.append(P("Working-tree anomaly flagged during this inspection", "H2"))
    s.append(P(
        "experiments/manifest.py currently contains three stray lines of shell-command text "
        "(\"git diff --cached --check\" etc.) pasted before its module docstring, breaking Python syntax. This is "
        "an <b>uncommitted</b> working-tree change (git status --short shows only this file as modified; git log "
        "shows the retrieval/baseline work is otherwise fully committed). It was not introduced while preparing "
        "this report -- this report's own instructions were to inspect, not modify, source code -- and it is left "
        "exactly as found. Its direct effect: pytest cannot collect tests/test_experiment_runner.py (21 tests), "
        "which imports this module; every other test file is unaffected, confirmed by running the suite both with "
        "and without that one file. The last time the full suite -- including this file -- was verified passing "
        "was earlier in this same working session, before this corruption appeared: 177 passed, 1 skipped.",
        "Flag",
    ))
    s.append(Spacer(1, 10))

    # ===================================================== PAGE 7 =========
    s.append(P("9. Remaining work and research roadmap", "H1"))
    s.append(bullets([
        "Fix the experiments/manifest.py working-tree corruption (outside this report's scope to modify; flagged above for the maintainer).",
        "Collect baseline pilot outputs: run BASELINE across a deliberately sampled scenario subset and persist results/raw/baseline/ (currently empty).",
        "Integrate the standalone BM25 retrieval index into src/agents/rag.py (currently a schema-only stub with no retrieval call).",
        "Implement PERSONALIZED_LITE (approved: profile-only, no retrieval/tools -- isolates the personalization effect from retrieval/tool effects for D3).",
        "Implement PERSONALIZED (profile + retrieval + deterministic tools, no hard-constraint filter, per the frozen Configuration 3 definition).",
        "Implement FULL_COPILOT (every module active: catalogue, retrieval, tools, personalization, hard constraints, ranking, confidence/abstention, artifact-based explanation, audit record).",
        "Implement the deterministic financial tools (src/tools/) and the hard-constraint/abstention guardrail layer (src/constraints/) -- both currently empty placeholder packages.",
        "Five-configuration capability-isolation tests: structural tests confirming each configuration only accesses what its row in the contract table allows (extending the existing BASELINE/RAG no-profile-parameter tests to all five).",
        "Run the approved 35-scenario deterministic pilot (20 ordinary scenarios across the 5 types, 10 covering the documented edge-case categories, 5 guaranteed ground-truth abstentions) -- approved in the project's decision document for this phase; not yet executed in this repository.",
        "Implement D1-D3 metric computation (src/evaluation/, currently empty) and run it against the pilot's outputs.",
        "Implement D2's perturbation tests and D5 governance metrics, which require a populated Audit Artifact (FULL_COPILOT, partially PERSONALIZED).",
        "Paired comparisons across configurations on the same sampled scenarios, with confidence intervals and explicit failure analysis -- not merely a single aggregate accuracy number per configuration.",
        "Execute the proposed (currently PLANNED) narrowly scoped Home Credit debt-related validation study -- a face-validity check of the ground-truth engine's DEBT_PRIORITIZATION logic on real-world-shaped (non-TARGET) debt features, never merged into the synthetic benchmark.",
        "Resolve the UNVERIFIED licensing/reuse status of the 5 retrieval-corpus documents and the Home Credit dataset before any redistribution or publication of derived material.",
    ]))

    s.append(P("Current research maturity and next milestone", "H2"))
    s.append(P(
        "The project has completed its measurement infrastructure -- a deterministic benchmark and oracle, a "
        "frozen and fairness-tested experiment contract, and the first real (non-placeholder) configuration -- "
        "without yet producing any comparative research result. This is an infrastructure-complete, "
        "evaluation-not-yet-started stage: every claim in this report about correctness, faithfulness, or "
        "personalization is a claim about test coverage and schema compliance, not about financial-decision "
        "quality, because that evaluation has not been run. The next measurable milestone is integrating the "
        "existing BM25 index into RAG and implementing PERSONALIZED_LITE, then executing the approved 35-scenario "
        "pilot across all runnable configurations and computing D1/D3/D4 for the first time -- the first point at "
        "which this project will have an actual, reportable research result rather than an implementation status.",
        "Body",
    ))

    s.append(P("References", "H2"))
    s.append(P(
        "All factual claims above are sourced from this repository as inspected on 2026-11-01: README.md; "
        "docs/architecture.md; docs/experiment_design.md; docs/experiment_protocol.md; docs/evaluation_protocol.md; "
        "docs/ground_truth_scoring.md; docs/reproducibility.md; docs/dataset_cards/financial_corpus.md; "
        "docs/dataset_cards/home_credit.md; src/models/*.py; src/agents/*.py; src/retrieval/*.py; "
        "src/decision/*.py; configs/*.yaml; data/synthetic/*.json; results/metrics/*.json; the tests/ directory "
        "(executed directly); and git log / git status (executed directly).",
        "BodySmall",
    ))

    return s


def main() -> None:
    doc = SimpleDocTemplate(
        str(OUTPUT_PATH), pagesize=A4,
        leftMargin=2.0 * cm, rightMargin=2.0 * cm, topMargin=1.8 * cm, bottomMargin=1.8 * cm,
        title="Explainable Generative AI-Based Financial Copilot -- Research Progress Report",
        author="Saalini T",
    )
    story = build_story()
    doc.build(story, onFirstPage=header_footer, onLaterPages=header_footer)
    print(f"Wrote {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
