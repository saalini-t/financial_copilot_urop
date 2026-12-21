# Reviewer Comment → Evidence Matrix

> **Status update (2026-12-11).** Stages E, F, F2 and G are **implemented and
> software-tested**. All five configurations are wired (`docs/configuration_spec.md`);
> only BASELINE has ever been run on benchmark scenarios (the historical pilot).
> PERSONALIZED retrieval is resolved as on. Retrieval is an availability safeguard,
> not decision grounding (in RAG it is model input, with unmeasured effect).
> Explanation faithfulness is **not empirically validated**; free-text outputs need
> a separately validated evaluation method. Software tests are not financial
> validation. Text below that predates this note is kept as the historical record.


> **Stage naming (2026-12-11):** Stage F is end-to-end integration (implemented, see `docs/end_to_end_integration_spec.md`). Explanation and explanation-faithfulness work is **Stage F2**. Stage G onward is unchanged. Retrieval is an evidence-availability check only; it does not ground the recommendation.

**Prepared:** 2026-12-11. **Stage:** revision audit and planning only. No code, experiment, manuscript, configuration or frozen artefact was changed to produce this document.

**Inputs read in full**

| Input | Location used | Note |
|---|---|---|
| Original manuscript | `C:\Users\shalu\Downloads\Financial_Copilot_Research_Paper (1).docx` (extracted text: 13 sections, 12 tables, 8 embedded figures, 19 references) | Word-edited descendant of `paper/draft/main.docx` (see `docs/final_research_integrity_audit.md`) |
| Reviewer feedback | `C:\Users\shalu\Downloads\Urop paper_Comments_Saalini.docx` | The file named in the task (`Pasted text(20261211-053631).txt`) does not exist on this machine. This `.docx` contains 10 major comments, 14 section-wise comments and the figure/table comments. **Confirm it is the same feedback.** |
| Repository | `main` @ `e2b35cd`, plus untracked Stage A–D work | `python -m pytest -q` on 2026-12-11: **378 passed, 1 skipped** (the skip is the opt-in live-Ollama smoke test) |

**Status vocabulary:** RESOLVED BY IMPLEMENTATION · PARTIALLY RESOLVED · NOT IMPLEMENTED · REQUIRES EXPERIMENT · REQUIRES EXTERNAL VALIDATION · MANUSCRIPT-ONLY CORRECTION · NOT APPROPRIATE / NEEDS AUTHOR DECISION.

**Evidence vocabulary used throughout:** *implemented* (code exists) → *unit-tested* (tests pass) → *integrated* (called from an agent `run()`) → *executed* (run on benchmark scenarios under a run ID) → *evaluated* (metrics computed against a predefined reference). A component is placed at the lowest level for which evidence exists.

---

## 0. Summary

| # | Comment | Primary status | Also needs |
|---|---|---|---|
| 1 | Novelty | PARTIALLY RESOLVED | Additional literature; Stages F2–G before the strongest claim can be made |
| 2 | Complete five-layer system | PARTIALLY RESOLVED | NOT IMPLEMENTED: Stage E, F, G |
| 3 | Synthetic dataset | MANUSCRIPT-ONLY CORRECTION | REQUIRES EXPERIMENT (sensitivity); REQUIRES EXTERNAL VALIDATION (representativeness) |
| 4 | Reference policy | REQUIRES EXTERNAL VALIDATION | MANUSCRIPT-ONLY CORRECTION (formulation; one factual error); REQUIRES EXPERIMENT (sensitivity) |
| 5 | Experimental evaluation | REQUIRES EXPERIMENT | Blocked by Stages E–G and protocol freeze |
| 6 | Explainability | PARTIALLY RESOLVED (mechanism implemented 2026-12-11) | REQUIRES EXPERIMENT |
| 7 | Abstention and constraints | PARTIALLY RESOLVED | NOT IMPLEMENTED (Stage E); REQUIRES EXPERIMENT; NEEDS AUTHOR DECISION (fallback-candidate mapping) |
| 8 | Retrieval and evidence | PARTIALLY RESOLVED | REQUIRES EXPERIMENT; REQUIRES EXTERNAL VALIDATION (licensing) |
| 9 | Statistics | MANUSCRIPT-ONLY CORRECTION (pilot CIs) | NOT IMPLEMENTED (analysis plan); REQUIRES EXPERIMENT |
| 10 | Expert validation | REQUIRES EXTERNAL VALIDATION | Possibly ethics review |

No reviewer comment is **RESOLVED BY IMPLEMENTATION**. Stages A–D supplied tested components that make Comments 2, 7 and 8 partially addressable. None of them is integrated into an agent, executed or evaluated.

### Audit findings that the reviewers did not raise but the revision must handle

| ID | Finding | Evidence | Consequence |
|---|---|---|---|
| F-1 | **Manuscript factual error.** Table 2 says the reference policy computes confidence as a weighted sum 0.4/0.3/0.2/0.1. The oracle computes no confidence. The weights are defined only in `src/config.py:28-34` (`ScoringWeights`) and are read nowhere in `src/decision/`. `data/synthetic/ground_truth.json` records contain no confidence field. | `grep -rn "scoring_weights\|ScoringWeights" src` → only `src/config.py`; `src/decision/ground_truth.py:133-189` | Correct Table 2. Reviewer Comment 4 asks the authors to "justify the weights": in the oracle, ranking is **lexicographic** (`src/decision/ranking.py:29-41`), so these weights affect no decision. |
| F-2 | **Manuscript factual inconsistency.** Section 7 says student-competition submissions were excluded. The retained retirement document's own provenance record is "The Palace School (narrative/competition template; non-institutional)". | `src/retrieval/provenance.py` (`retirement_retirement_planning`) | Correct Section 7 / Table 5. Replace or caveat the document in a new corpus version (Comment 8). |
| F-3 | **Circularity risk.** The copilot's experimental hard constraints (`CP_*`) reproduce the oracle's thresholds: savings > ₹1,000; net cash flow > 0 or ≥ 0; emergency-fund 3/6-month cut-offs; age < 65. The copilot also ranks with the same lexicographic key pattern. | `src/decision_engine/hard_constraints.py:31-100` vs `src/decision/candidate_evaluator.py:150-435`; `src/decision_engine/ranking.py:22-32` vs `src/decision/ranking.py:29-41` | When FULL_COPILOT agrees with the oracle, that measures partly **re-implementation fidelity**, not independent decision quality. It must be reported as such, with separate evidence for quality (expert review, perturbation tests). |
| F-4 | **FULL_COPILOT can never abstain on constraint grounds.** Every scenario type has at least one candidate with no hard constraint. Verified in memory on 2026-12-11: 0/5,000 abstentions with constraints enabled. | `hard_constraints.py:113-119` ("always-available fallback by design"); fallbacks: `maintain_cash`, `preserve_liquidity`, `conservative_allocation`, `reduce_discretionary_spending`, `reduce_savings_target`, `increase_monthly_contribution`, `reduce_retirement_target` | On the 25 oracle-abstention scenarios, FULL_COPILOT will output a decision. `maintain_cash` is **unmapped** in the bridge (`src/evaluation/candidate_bridge.py:44`), so these cases are neither D1-scoreable nor counted as abstentions. Needs an author decision (Comment 7). |
| F-5 | **Semantic inversion in a frozen schema field.** `CandidateEvaluation.suitability_score` is documented as "1 = fully suitable / lowest risk" (`src/models/candidate.py`), but both engines treat the value as **risk** and minimise it. `scoring.py:63` uses `1 - suitability`. | `src/decision_engine/ranking.py:28`; `src/decision/ranking.py:36`; `tests/test_decision_engine_ranking.py:73-78` | The code is internally consistent, but the paper must define the component as a risk/unsuitability score. Do not edit the frozen schema; document the inversion. |
| F-6 | **Reachability is broader than reported.** Beyond MODERATE/GROWTH, the oracle selects SPLIT_DEBT_AND_INVESTMENT in 1/1,000 and MAINTAIN_CURRENT_SAVINGS in 6/1,000 scenarios. | Frozen `ground_truth.json` (counted 2026-12-11) | Report every candidate's selection frequency (Table: catalogue reachability). |
| F-7 | **The S003062 mechanism is structural.** By a keyword heuristic, about 766/1,000 DEBT_PRIORITIZATION questions do not state the savings figure that oracle constraint D_HC1 depends on. 574 of them list `savings` in `required_information`. | Scenario template audit (Comment 7, §7.4) | The S003062 hypothesis becomes testable at scale, without new inference, as a template-level disclosure covariate. |
| F-8 | **No version-control protection for frozen artefacts.** Every Stage A–D file and all 35 historical raw pilot outputs are **untracked** in git. Only two commits exist. | `git status` 2026-12-11 (87 entries) | Committing is a user action, outside this task's scope. Before any new experiment, record checksums of the historical pilot files in a manifest and/or commit them. See the integrity checklist. |
| F-9 | **Existing integrity-audit items are still open.** The Limitations section overstates the Home Credit "sanity check": the dataset card says it was never built. `tie_epsilon` is documented but never read. | `docs/final_research_integrity_audit.md` | Carry into the revised manuscript. |

---

## Comment 1 — Novelty and research contribution

| Field | Content |
|---|---|
| 1. Comment | 1 (Sections 1–2) |
| 2. Original claim | Contribution 1 is a "five-layer architecture with an explicit boundary between generative and deterministic responsibility". Related work separates FinGPT, BloombergGPT, FinMem, FinRobot and TradingAgents as market/trading-oriented. No research-gap table. The manuscript admits that personalisation literature was not searched. |
| 3. Why raised | Layered LLM + RAG + rules architectures are common. The manuscript positions itself mostly by domain (household vs trading), not by technical mechanism. It cites no work on LLM personalised financial advice, robo-advice or constrained LLM decision-making. |
| 4. Current implementation | Stages A–D implemented, as separable typed modules: an independent copilot catalogue and decision contract (`CopilotDecisionArtifact` with mutually exclusive DECISION/ABSTENTION/ERROR status), deterministic tools, scoring, config-gated hard constraints, ranking, retrieval with provenance, and a personalization context with explicit field scoping. AST tests prove the copilot cannot import the oracle. |
| 5. Evidence | `src/decision_engine/contracts.py:59-123`; `tests/test_candidate_bridge.py` (AST isolation tests); `tests/test_retrieval_independence.py`; `tests/test_personalization_independence.py`; `src/evaluation/candidate_bridge.py` |
| 6. Experimental evidence | None for the copilot. BASELINE pilot only. |
| 7. Incomplete | Explanation from artefacts (L5) is missing, and that is where the most distinctive claim lies (claim-to-audit-field faithfulness checking). No integrated configuration exists, so the ablation design is not yet demonstrated. The literature base is thin on personalisation, robo-advice, neuro-symbolic/LLM-modulo designs, citation faithfulness and abstention. |
| 8. Requires | Additional literature; manuscript clarification; code implementation (Stages F2–G) before the strongest claim |
| 9. Corrective action | (a) Restate the contribution as **mechanisms plus an evaluation design**, not as the combination of LLM + RAG + rules (see `novelty_and_literature_plan.md` §2). (b) Add the research-gap table, with each "limitation" phrased as "not the reported focus of" and supported by a citation. (c) Add the verified literature listed in the novelty plan. (d) Rank the contributions by evidence available at submission time. |
| 10. Acceptance criteria | Every contribution bullet maps to an implemented, tested and (where claimed) evaluated artefact. Every gap-table row cites a verified source. The manuscript contains no "no existing system does X" sentence. Reviewer question answered explicitly: *what is technically new beyond integration?* |
| 11. Frozen artefacts safe? | Yes. Manuscript and literature work only. |

**Status: PARTIALLY RESOLVED.** A sharper, mechanism-level contribution now has implementation support for L2–L4 components. The defining L5 claim does not, until Stage F2.

---

## Comment 2 — Complete five-layer implementation

| Field | Content |
|---|---|
| 1. Comment | 2 (Section 4) |
| 2. Original claim | L1 implemented and executed; L2 implemented, not integrated; L3 schema only; L4 proposed; L5 schema only. |
| 3. Why raised | The title implies a working copilot. The reviewers ask for integration and an end-to-end example, or else a retitled paper. |
| 4. Current implementation | See the function table below. |
| 5. Evidence | Paths in the table below |
| 6. Experimental evidence | BASELINE pilot only. The Stage B population run (5,000 cases through scoring, constraints and ranking) is a **software stress test**, not an experiment. |
| 7. Incomplete | Stage E (confidence/abstention composition), Stage F2 (explanation, claim validation, audit assembly and persistence), Stage G (agent wiring, PERSONALIZED_LITE config and enum member, prompts), LLM framing calls, end-to-end example. |
| 8. Requires | Code implementation; manuscript clarification; figure revision |
| 9. Corrective action | Implement Stages E–G (roadmap). Produce one **end-to-end trace** for a fixed scenario (proposal: S003062, whose historical BASELINE failure is documented), showing profile → features → candidates → tool outputs → constraint records → ranking → decision/abstention → evidence → audit artefact → explanation → claim-validation result. Persist it under a new run ID. |
| 10. Acceptance criteria | Each of the 12 functions below is at least *integrated* for the configurations that use it, with tests. The end-to-end trace is reproducible from its audit artefact. If Stages E–G are not completed before submission, the title and abstract say "architecture and preliminary evaluation" (the reviewers' fallback). |
| 11. Frozen artefacts safe? | Yes, provided agents are added as new modules or by replacing the stub bodies of `rag.py`/`personalized.py`/`full_copilot.py`. `baseline.py` is untouched. |

**Function-level status (verified 2026-12-11)**

| # | Function | Status | Evidence |
|---|---|---|---|
| 1 | LLM interaction | Implemented, executed (BASELINE only) | `src/agents/_llm_client.py`, `src/agents/baseline.py` |
| 2 | Retrieval and evidence injection | Retrieval implemented and unit-tested; **injection into a prompt not implemented** | `src/retrieval/adapter.py`, `evidence.py`; `rag.py:18-19` is a stub |
| 3 | Profile context integration | Context assembly implemented and unit-tested; **not integrated** | `src/personalization/{profile,features,context}.py` |
| 4 | Deterministic candidate generation | Implemented (fixed catalogue wrapper) | `src/decision_engine/candidates.py`, `src/models/candidate.py` |
| 5 | Financial calculations | Implemented, unit-tested | `src/decision_engine/tools/*.py` |
| 6 | Hard-constraint checking | Implemented, unit-tested (15 `CP_` rules) | `src/decision_engine/hard_constraints.py` |
| 7 | Candidate scoring and ranking | Implemented, unit-tested | `src/decision_engine/scoring.py:333`, `ranking.py` |
| 8 | Confidence/abstention | **Not implemented.** Only ranking-level NO_VALID_CANDIDATE/UNRESOLVED_TIE exists (F-4: unreachable in practice) | `src/decision_engine/ranking.py:17-19`; no `confidence`/`abstention` module in `src/decision_engine/` |
| 9 | Explanation generation | **Not implemented** (placeholder package) | `src/explanation/__init__.py` (6 lines) |
| 10 | Explanation validation | **Not implemented** | No `faithfulness` module; spec only (`docs/full_copilot_implementation_spec.md` §4.9) |
| 11 | Audit record construction | **Schema only.** `AuditArtifact`/`CommunicationArtifact` are never instantiated | `src/models/artifacts.py:47-71`; `src/audit/__init__.py` (6 lines) |
| 12 | End-to-end orchestration | Orchestrator exists for BASELINE. Copilot pipeline **not implemented** | `experiments/run_experiment.py`, `experiments/baseline_pilot.py` |

**Layer status:** L1 executed (BASELINE). L2 implemented and unit-tested, not integrated. L3 implemented and unit-tested, not integrated. L4 implemented and unit-tested **except confidence/abstention**, not integrated. L5 schema only.

**Configuration status:** BASELINE executed and evaluated (pilot). RAG, PERSONALIZED and FULL_COPILOT are stubs returning `decision="NOT_IMPLEMENTED"` (`src/agents/_stub.py`). PERSONALIZED_LITE is defined in `docs/full_copilot_implementation_spec.md` §6 (profile context, no retrieval, no tools, no catalogue, no constraints) but has **no enum member, config or module** (`src/models/experiment.py:28-32`).

**Status: PARTIALLY RESOLVED.**

---

## Comment 3 — Synthetic dataset quality

| Field | Content |
|---|---|
| 1. Comment | 3 (Section 5) |
| 2. Original claim | Income log-normal; expenses a noisy fraction of income; risk depends on horizon and age; literacy independent; two schema invariants; 50 edge-case users (10 × 5); byte-reproducible except a timestamp; checksums in the manifest. |
| 3. Why raised | No parameter values, no rationale, no comparison with Indian statistics, no account of employment or household types, no sensitivity analysis. |
| 4. Current implementation | Unchanged since the original paper (frozen). Generator parameters are explicit in code. |
| 5. Evidence | `simulations/generate_users.py:135-232` (all sampling parameters); `simulations/generate_scenarios.py`; `data/synthetic/experiment_manifest.json`; `tests/test_user_generation.py`, `tests/test_scenario_generation.py` |
| 6. Experimental evidence | None needed for the description. The empirical profile below was computed read-only from the frozen files on 2026-12-11. |
| 7. Incomplete | Rationale for each parameter, representativeness comparison, sensitivity analysis, multi-constraint scenarios. |
| 8. Requires | Manuscript clarification (exact parameters and empirical profile); experimental evaluation (sensitivity, on a separately versioned benchmark); external validation (descriptive comparison with public Indian statistics) |
| 9. Corrective action | See below. |
| 10. Acceptance criteria | Parameter table matches the code line for line. The empirical-distribution table is regenerated by a script from the frozen files. Missing dimensions are stated explicitly. Any sensitivity variant is stored under a new path with its own manifest and seed, and `data/synthetic/` checksums are unchanged. |
| 11. Frozen artefacts safe? | Yes, provided variants live under e.g. `data/synthetic_variants/<variant_id>/`. |

**3.1 Implemented generation parameters (from code)**

| Field | Rule | Code |
|---|---|---|
| Age | Normal(42, 13), clipped [18, 80]; `long_horizon` edge case → Uniform(18, 30) | `generate_users.py:135-139` |
| Monthly income | LogNormal(ln 45,000, σ = 0.6), clipped [8,000, 400,000] INR | `:143` |
| Expense ratio | Normal(0.75, 0.18), clipped [0.35, 1.30]; `high_expense_ratio` → Uniform(0.95, 1.2) | `:145-147` |
| Savings | max(0, net cash flow) × Uniform(0.5, 18) months + Uniform(0, 0.1 × income); `very_low_savings` → Uniform(0, 500) | `:153-156` |
| Non-liquid assets | income × 12 × 0.15 × (working years / 10) × LogNormal(0, 0.8) | `:161-163` |
| Investment horizon | (retirement age − age) × Uniform(0.6, 1.3), or Uniform(1, 8) if past retirement age; clipped [1, 45] | `:166-176` |
| Risk tolerance | propensity = 0.5·horizon score + 0.3·youth score + 0.2·U(0,1), thresholded | `:180-188` |
| Financial literacy | Categorical low/medium/high, p = 0.30/0.45/0.25, independent | `:192` |
| Loans | Count ∈ {0,1,2,3}, p = 0.35/0.35/0.20/0.10; type-specific Uniform balance and rate ranges | `:69-84`, `:195-206` |
| Emergency-fund target | {1, 3, 6, 9} × monthly expenses, p = 0.10/0.45/0.35/0.10 | `:212` |
| Goals | Count ∈ {0,1,2,3}, p = 0.10/0.40/0.35/0.15; type-specific Uniform amounts | `:87-110`, `:219` |

**3.2 Empirical profile of the frozen data (n = 1,000 users, 5,000 scenarios; computed 2026-12-11)**

| Quantity | Median [P5–P95] or counts |
|---|---|
| Age | 41.5 [19–64]; groups 18–25: 107, 26–35: 208, 36–45: 300, 46–55: 229, 56–60: 82, 61–80: 74 |
| Monthly income (INR) | 46,110 [16,970–116,762]; < 15,000: 36 users; ≥ 200,000: 4 |
| Monthly expenses (INR) | 33,510 [11,486–94,832]; expense ratio median 0.78, 9.5% have negative net cash flow |
| Savings (INR) | 78,669 [1,573–447,501]; emergency-fund coverage median 2.5 months, 549 users < 3 months |
| Assets (INR) | 293,119 [46,376–1,545,761] |
| Liabilities (INR) | 483,968 [2,238–4,599,432] |
| Loans | 0: 349, 1: 355, 2: 198, 3: 98 users. Balance median 691,039. Rate median 10.3% [7.1–21.2%] |
| Debt / annual income (borrowers) | median 2.6 [0.2–8.5] |
| Risk tolerance | low 265, moderate 375, high 360 |
| Financial literacy | low 291, medium 446, high 263. Correlation with income ≈ −0.005 |
| Horizon | median 16 years. Correlation with age −0.888 |
| Risk × horizon | high-risk: 360/360 have horizon ≥ 15; low-risk: 0/265 have horizon ≥ 15; moderate-risk: 1/375 has horizon < 5 |
| Goals | 0: 97, 1: 424, 2: 328, 3: 146, 4: 5 (six goal types roughly balanced) |
| Multi-constraint co-occurrence | negative cash flow ∧ loans: 70 users; all 70 also have < 3 months' coverage |
| Scenarios | 1,000 per type. Question templates per type: budgeting 4, debt 7, emergency fund 3, investment 5, retirement 4 (23 total) |

**3.3 Representation gaps (state explicitly in the paper)**

- **Absent from the schema:** employment type (salaried / self-employed / casual / retired), household size and dependants, region and urban/rural status, gender, income volatility, insurance, tax, inflation, and multi-earner households. The benchmark therefore **cannot** represent "salaried employees" or "self-employed individuals" as distinct groups. The reviewer's request can only be answered by saying so, or by a separately versioned schema extension.
- **Retired individuals:** proxied only by age (93 users aged ≥ 60). Their income is still sampled from the working-age income distribution, with no pension or annuity income model.
- **Low-income households:** 36 users earn under ₹15,000/month and 163 under ₹25,000/month (16.3%). Whether this is "adequate" needs a stated external reference.

**3.4 Representativeness: what is feasible**

- *Descriptive comparison only:* All India Debt and Investment Survey 2019 (NSS 77th round, MoSPI). Its press note reports, for example, an average debt of ₹5,36,861 per indebted urban household and a rural incidence of indebtedness of roughly 35% (17.8% institutional only + 10.2% non-institutional only + 7.0% both). The synthetic loan incidence is 65.1%. AIDIS units (households, assets including land and buildings) differ from the synthetic units (an individual profile with "assets" = savings + non-liquid assets). The comparison is therefore illustrative and must not be called validation. Literacy: the NCFE-FLIS 2019 report exists (`ncfe.org.in/wp-content/uploads/2023/12/NCFE-2019_Final_Report.pdf`), but its definitions are score-based and do not map onto the three-level synthetic variable. Income: AIDIS does not report income. A Periodic Labour Force Survey (PLFS) earnings table would be needed (not yet located or verified).
- *Statistical representativeness is not claimable:* the generator is parametric and not fitted to survey microdata.

**3.5 Sensitivity analysis (proposal; Stage L)**

Regenerate **separately versioned** variants (e.g. `v1.0-sens-income-sigma-0.4/0.8`, `v1.0-sens-expense-mean-0.65/0.85`, `v1.0-sens-risk-decorrelated`). Run the oracle on each copy and report (i) the oracle decision distribution per type, (ii) reachability of every candidate, (iii) abstention reachability. Do not run LLM inference on variants until the protocol is frozen. Add a "multi-constraint" scenario family (e.g. negative cash flow ∧ high-APR debt ∧ < 3 months' coverage) as a new versioned scenario set, not a modification of `scenarios.json`.

**Status: MANUSCRIPT-ONLY CORRECTION (documentation) + REQUIRES EXPERIMENT (sensitivity) + REQUIRES EXTERNAL VALIDATION (representativeness).**

---

## Comment 4 — Reference-policy validity

| Field | Content |
|---|---|
| 1. Comment | 4 (Section 5.2) |
| 2. Original claim | Five-step pipeline; soft components in [0, 1]; "confidence: weighted sum 0.4/0.3/0.2/0.1, reporting only"; epsilon tie handling; documented constants; 0.07 literacy adjustment restoring MODERATE/GROWTH reachability (2→39, 3→31). |
| 3. Why raised | No equations. The weights are unjustified. There is no expert validation and no sensitivity analysis. The 0.07 adjustment looks ad hoc and potentially biasing. |
| 4. Current implementation | Frozen oracle `src/decision/`. Unchanged. |
| 5. Evidence | `src/decision/candidate_evaluator.py:26-80` (constants), `:150-435` (per-type rules and scores), `src/decision/ranking.py:29-68`, `src/decision/ground_truth.py:133-189`; `tests/test_ground_truth.py` |
| 6. Experimental evidence | Oracle executed on all 5,000 scenarios (frozen `ground_truth.json`). No sensitivity analysis. No expert review. |
| 7. Incomplete | Mathematical formulation in the paper. Correction of F-1. Per-type constraint table. Selection/rejection worked examples. Bias analysis of the literacy term. Sensitivity analysis. Expert review. |
| 8. Requires | Manuscript clarification; statistical/sensitivity analysis; expert validation |
| 9. Corrective action | See below. |
| 10. Acceptance criteria | The paper states the lexicographic formulation (not a weighted sum) and Table 2's confidence row is corrected. Every constant is listed with a source or labelled "benchmark assumption". The literacy analysis reports the counterfactual and the outcome distribution by literacy. Sensitivity results come from a copied or parameterised environment, and the frozen-oracle checksums are unchanged. Expert-review results are reported only if they actually occur. |
| 11. Frozen artefacts safe? | Yes, if sensitivity runs import the oracle into a **separate parameterised module** or monkeypatch in memory, writing outputs only to a new `results/sensitivity/` path. |

**4.1 Formulation (as implemented)**

For scenario s with type τ, user u and oracle catalogue C_τ (ABSTAIN excluded):

1. If any field in R(s) is absent from the scenario snapshot A(s) → ABSTAIN (MISSING_REQUIRED_INFORMATION). Unreached in v1.0.
2. Feasible set F = { c ∈ C_τ : h_k(c, u) = 1 for all rules k attached to c }.
3. If F = ∅ → ABSTAIN (NO_VALID_CANDIDATE).
4. Otherwise ĉ = lexmin over c ∈ F of ( −g(c,u), r(c,u), −o(c,u), −ℓ(c,u), π_τ(c) ), where g = goal alignment, r = "suitability_assessment" (a **risk** score, minimised; F-5), o = financial objective, ℓ = liquidity, and π_τ = fixed catalogue position. Under lexicographic ordering, a later component matters only when all earlier components tie exactly. In practice g (a continuous score) decides almost every case, so the oracle is close to **argmax goal alignment over the feasible set**.
5. No confidence is computed (F-1). `tie_epsilon` is not read (F-9). Exact float ties fall through to π_τ.

**4.2 The 0.07 financial-literacy adjustment**

- *Location:* `src/decision/candidate_evaluator.py:76-80` (`LITERACY_EQUITY_ADJUSTMENT`), used at `:348-349`: `ideal_equity = clip01(risk_base + horizon_adj + literacy_adj)`.
- *What it modifies:* only the goal-alignment score g = 1 − |equity_pct − ideal_equity| for INVESTMENT_ALLOCATION. It does **not** affect feasibility: hard constraints I_HC1–I_HC3 depend only on risk tolerance and horizon (`:355-365`). Because ranking is lexicographic with g first, it is nevertheless **decision-determining**, not merely subordinate.
- *Why introduced:* risk tolerance and horizon are correlated by construction (risk propensity is 50% horizon-driven; `generate_users.py:180-182`). The equity zones for MODERATE and GROWTH were therefore near-empty (code comment `:62-75`).
- *Reachability, verified in memory on 2026-12-11 (frozen files not modified):*

| Literacy adjustment | CONSERVATIVE | MODERATE | BALANCED | GROWTH | AGGRESSIVE | Decisions changed vs frozen |
|---|---|---|---|---|---|---|
| ±0.07 (frozen) | 255 | 39 | 328 | 31 | 347 | — |
| 0 | 265 | 2 | 371 | 3 | 359 | 69 / 1,000 |
| ±0.035 | 263 | 9 | 362 | 6 | 360 | (not tabulated) |
| ±0.10 | 239 | 89 | 270 | 67 | 335 | (not tabulated) |

- *Bias evidence from the frozen ground truth:* MODERATE outcomes by literacy: low 28, medium 1, high 10. GROWTH: low 13, medium 1, high 17. **68 of 70 MODERATE/GROWTH decisions go to non-medium-literacy users.** Medium-literacy users (n = 446) receive either class in 2 cases. Literacy is therefore **close to a gate** for these two outcomes, and the magnitude (0.07) controls their frequency almost linearly. The direction (lower literacy → lower equity) matches investor-suitability practice in spirit. The magnitude and the near-gating effect are artefacts. Because literacy is generated independently of income (r ≈ −0.005), it does not proxy income *in this synthetic data*. That property would not hold in real populations.
- *Proposed treatment:* report the table above. Rename the effect "a literacy-conditioned equity adjustment that controls MODERATE/GROWTH reachability". Present D1 results for INVESTMENT_ALLOCATION both with and without these 70 scenarios. Add the adjustment to the expert-review questionnaire. **Do not** change the frozen value.

**4.3 Distinguishing validity claims**

| Claim type | Current evidence | Allowed wording |
|---|---|---|
| Software correctness | `tests/test_ground_truth.py` passes; deterministic and reproducible | "implemented and tested" |
| Internal benchmark consistency | Every scenario has exactly one outcome; reachability audited | "internally consistent benchmark policy" |
| Financial reasonableness | Rule-of-thumb constants, partly referenced in comments; no source citations | "rules of thumb chosen by the authors" |
| Expert validation | **None** | must not be claimed |
| Real-world effectiveness | **None** | must not be claimed |

**4.4 Sensitivity analysis (Stage L):** a parameterised copy (e.g. `src/sensitivity/oracle_params.py`) exposes every constant in `candidate_evaluator.py:28-80`. Vary one at a time across a pre-declared grid and report decision flip rates per type against the frozen ground truth, plus candidate reachability. Add the ordering itself as a factor (lexicographic vs normalised weighted sum) to answer the weights question directly.

**4.5 Expert review:** see Comment 10.

**Status: REQUIRES EXTERNAL VALIDATION + MANUSCRIPT-ONLY CORRECTION + REQUIRES EXPERIMENT.**

---

## Comment 5 — Experimental evaluation

| Field | Content |
|---|---|
| 1. Comment | 5 (Sections 6, 9) |
| 2. Original claim | One configuration, one model, one run, 35 scenarios, temperature 0. No comparative claim. |
| 3. Why raised | Insufficient to establish the contribution of the framework. |
| 4. Current implementation | Only BASELINE can run. The four other configurations cannot yet produce non-placeholder output. |
| 5. Evidence | `src/agents/{rag,personalized,full_copilot}.py` stubs; `src/models/experiment.py:28-32` (four enum members); `experiments/baseline_pilot.py` (pilot runner with selection-integrity gate, digest capture, exception isolation) |
| 6. Experimental evidence | BASELINE pilot `baseline_pilot-20261127T165241-bc9fd07c` (historical, frozen) |
| 7. Incomplete | Stages E–G; a protocol freeze for the comparative study (Stage J); a statistical analysis plan; per-configuration prompts; LLM-output-to-catalogue contracts. |
| 8. Requires | Code implementation; experimental evaluation; statistical analysis |
| 9. Corrective action | Staged plan in `implementation_and_experiment_roadmap.md` (Stages H, J, K): smoke tests → 35-scenario paired pilot of all five configurations under new run IDs → pre-specified stratified paired subset → full 5,000 if feasible → repeated runs (temperature > 0 or multiple seeds) for variance. |
| 10. Acceptance criteria | A comparative table with every metric's denominator and its validity per configuration (metric-validity matrix in the roadmap). Identical scenario IDs across configurations. Model name and digest recorded per record. Raw responses preserved. Protocol and analysis plan committed **before** inference. |
| 11. Frozen artefacts safe? | Yes, if new runs use new run IDs and new output roots (`results/experiments/comparative_*/`). |

**Metric validity by configuration (summary; full matrix in the roadmap §4)**

| Metric | BASELINE | RAG | P_LITE | PERSONALIZED | FULL_COPILOT |
|---|---|---|---|---|---|
| Reference agreement (D1) | via free-text classifier | via classifier | via classifier | via bridge | via bridge |
| Abstention P/R/F1 vs oracle | yes (information asymmetry caveat) | yes (same caveat) | yes | yes | yes (but F-4: cannot abstain on constraints) |
| Constraint-violation rate | via oracle candidate scores | same | same | same | same, plus copilot's own `CP_` trace |
| Retrieval P@K/R@K/MRR/nDCG | n/a | on the relevance set (Stage I), not per scenario | n/a | n/a, or yes if PERSONALIZED keeps retrieval (decision pending) | on the relevance set |
| Evidence support of claims | n/a | yes | n/a | depends | yes |
| Personalization sensitivity | n/a (no profile) | n/a | yes | yes | yes |
| Explanation faithfulness (claim vs audit) | not applicable (no audit artefact); report as such | partial (citations only) | not applicable | partial | yes |
| Audit completeness | n/a | n/a | n/a | partial | yes |
| Latency / tokens | yes | yes | yes | yes | yes |

**Status: REQUIRES EXPERIMENT** (blocked by NOT IMPLEMENTED Stages E–G).

---

## Comment 6 — Explainability and faithfulness

**Current evidence (2026-12-11), superseding rows 4–7 below:**

| Item | State | Evidence |
|---|---|---|
| Explanations built from the audit record | Implemented, FULL_COPILOT only, deterministic templates | `src/explanation/` |
| Claim-level verification | Implemented; supported / contradicted / unverifiable | `src/evaluation/faithfulness.py`; seeded errors detected in `tests/test_explanation.py` (software test) |
| Metric definitions | Specified, all-claims denominators | `docs/evaluation_protocol.md` D2 |
| Empirical faithfulness | **None** | Not measured. Generator/verifier agreement is by construction and must not be reported |
| Other configurations' explanations | **Not scorable** | Free text; needs a validated claim extractor |
| Causal faithfulness (D2 Tests A–D), readability | **Not measured** | — |


| Field | Content |
|---|---|
| 1. Comment | 6 (Sections 4, 8, 9) |
| 2. Original claim | D2 is designed (Tests A–E). Explanations are to be derived from the audit artefact. Not measured. |
| 3. Why raised | Explainability is in the title, but no explanation mechanism exists. |
| 4. Current implementation | Schemas only: `AuditArtifact`, `CommunicationArtifact`, `NumericalClaim` (with a `source_field` pointer), `ConstraintRecord`, `ToolTraceEntry`. The copilot's `CopilotDecisionArtifact` carries candidate evaluations, rejected IDs, constraint results, evidence references and confidence. No code populates `AuditArtifact` or generates/validates an explanation. |
| 5. Evidence | `src/models/artifacts.py:27-71`; `src/decision_engine/contracts.py:59-123`; `src/explanation/__init__.py`, `src/audit/__init__.py` (placeholders); spec `docs/full_copilot_implementation_spec.md` §4.8–4.10 |
| 6. Experimental evidence | None |
| 7. Incomplete | All of it: explanation contract, deterministic explanation assembly, optional LLM rendering, claim extraction, claim-to-audit validation, tests, evaluation. |
| 8. Requires | Code implementation; experimental evaluation; figure revision |
| 9. Corrective action | Stage F2 (roadmap): a structured explanation contract with ten mandatory sections (profile fields used, evidence used, tool outputs used, constraints evaluated, accepted candidates, rejected candidates with rule IDs, final decision or abstention, confidence metadata, assumptions, unavailable information). Each section is **generated deterministically from the audit artefact**. An optional LLM rendering step must emit claims with `source_field` pointers, and every claim is validated against the artefact. Mutation tests cover the seven failure modes (unsupported claim, fabricated evidence, wrong figure, missing constraint, misrepresented rejection, contradiction with decision, correct abstention explanation). |
| 10. Acceptance criteria | 100% of deterministic-section claims resolve to audit fields (structural property, tested). The validator detects each seeded mutation type (per-type detection rate reported). Faithfulness is reported separately as (a) factual support, (b) provenance completeness, (c) causal faithfulness via D2 Tests A–D perturbations, and (d) readability, which needs human raters and is otherwise reported as not measured. |
| 11. Frozen artefacts safe? | Yes. New modules, plus a new `results/audit/` root. |

**Status: PARTIALLY RESOLVED** (mechanism implemented) **+ REQUIRES EXPERIMENT.**

---

## Comment 7 — Abstention and constraint handling

| Field | Content |
|---|---|
| 1. Comment | 7 (Sections 9.4, 9.5) |
| 2. Original claim | 28/35 abstentions, all recorded as OTHER (a response-contract artefact; literal reasons recovered from the raw output). S003062 violated a hard constraint; the hypothesis is the template's omission of savings. Abstention precision and recall were not computed. |
| 3. Why raised | Abstention categories are not enforced. Abstention types are not separated. P/R/F1 were computable but not reported. False abstentions and unsafe decisions were not analysed. The missing-information intervention was not tested. |
| 4. Current implementation | `DecisionStatus` separates decision, abstention and error by construction (`contracts.py:51-123`). The copilot ranking can return NO_VALID_CANDIDATE/UNRESOLVED_TIE, but both are unreachable in practice (F-4). The retrieval adapter distinguishes SUCCESS/NO_RESULTS/UNAVAILABLE/FAILURE (`src/retrieval/evidence.py`). Profile validation reports missing/invalid/unknown fields (`src/personalization/profile.py`). **There is no Stage E module that composes these into a typed abstention reason.** |
| 5. Evidence | Paths above; `src/models/response.py:20` (`AbstentionReason`, 7 tokens); `src/evaluation/abstention_analysis.py` |
| 6. Experimental evidence | Historical pilot. **Post-hoc derivation from the frozen evaluation artefact** (`results/evaluation/baseline_pilot/validated_dataset.json`; no new inference): BASELINE-abstains vs oracle-abstains → TP 4, FP 24, FN 1, TN 6. Precision 4/28 = 0.143 (Wilson 95% CI 0.057–0.315), recall 4/5 = 0.80 (0.376–0.964), F1 ≈ 0.24. |
| 7. Incomplete | Stage E. Typed abstention taxonomy. A prompt variant enforcing tokens (as a **new** prompt version). P/R/F1 on full and stratified sets. Profile-completion intervention. |
| 8. Requires | Code implementation; experimental evaluation; statistical analysis; manuscript clarification |
| 9. Corrective action | See 7.1–7.5. |
| 10. Acceptance criteria | Abstention reasons in every new run are drawn from a closed taxonomy with an "unmapped" bucket that is counted, not hidden. P/R/F1 are reported against **two** references (7.2). The S003062 analysis is reported as a paired comparison of three conditions under new run IDs, with no causal generalisation from one scenario. The historical 28/35, OTHER and 1/5 values remain verbatim in the paper. |
| 11. Frozen artefacts safe? | Yes. `baseline_v1.txt` is untouched; a new `baseline_v2.txt` is created for the token-enforced variant. |

**7.1 Why abstention P/R was not computed (answer to the reviewer's direct question).** P/R against the oracle is arithmetically computable from the historical artefacts (above), but **not meaningfully interpretable** for BASELINE. The oracle decides with the full profile, while BASELINE sees only the question. 24 of the 28 "false" abstentions may be correct *given the information available* (Case C). Pilot prevalence of oracle abstention (5/35 = 14%) was also deliberately oversampled against the population rate (25/5,000 = 0.5%), so precision does not generalise. Report the numbers, with this explanation, as post-hoc and descriptive.

**7.2 Two reference standards for abstention (proposal).**
(a) *Oracle reference:* the oracle abstains (NO_VALID_CANDIDATE; information-complete).
(b) *Disclosure-conditioned reference:* abstention is warranted when the question text omits a field the oracle's binding constraints or required information depend on. This can be computed deterministically from the template and `relevant_user_attributes`. About 766/1,000 DEBT questions omit savings (heuristic count; to be computed exactly in Stage J).
BASELINE and RAG are evaluated against both. Profile-aware configurations are evaluated against (a).

**7.3 Abstention taxonomy (Stage E target):** MISSING_INFORMATION (profile field absent or invalid), NO_FEASIBLE_CANDIDATE, CONSTRAINT_BASED (a specific rule set blocks all substantive candidates), LOW_CONFIDENCE (margin below a pre-registered threshold), RETRIEVAL_INSUFFICIENT (configuration requires evidence; status ≠ SUCCESS), INVALID_INPUT, SYSTEM_ERROR (DecisionStatus.ERROR, **not** an abstention). These map to the existing frozen `AbstentionReason` tokens where possible. Any new token is added in a new enum, not by editing the frozen one.

**7.4 Author decision needed (F-4):** on the 25 oracle-abstention scenarios, should FULL_COPILOT's always-feasible fallback (e.g. `maintain_cash`) count as (i) a decision, unscoreable because unmapped; (ii) a "conservative non-action" equivalent to abstention; or (iii) be removed as a fallback so that NO_FEASIBLE_CANDIDATE becomes reachable? This must be decided and recorded **before** Stage J. Changing the copilot catalogue would be a copilot (not oracle) change and must be versioned.

**7.5 S003062 paired comparison (Stage K, new run IDs):** C1 = original question only (BASELINE, `baseline-v1`, new run). C2 = question + explicit savings sentence (BASELINE, a new versioned *input variant*; the scenario file is not edited). C3 = PERSONALIZED_LITE and FULL_COPILOT with profile. Repeat each k times at temperature > 0 to measure variability. Generalise across all guaranteed-abstention and DEBT scenarios via the disclosure covariate (7.2b), not from S003062 alone.

**Status: PARTIALLY RESOLVED** (contracts and status separation exist) **+ NOT IMPLEMENTED (Stage E) + REQUIRES EXPERIMENT + NEEDS AUTHOR DECISION (7.4).**

---

## Comment 8 — Retrieval quality and evidence

| Field | Content |
|---|---|
| 1. Comment | 8 (Section 7) |
| 2. Original claim | Five NCFE/AMFI documents, 60 page-chunks, BM25 (k1 = 1.5, b = 0.75), a five-query manual check, licensing unverified, 2008 AMFI statistics outdated. |
| 3. Why raised | Corpus too small, partly outdated and of uncertain authority. No IR metrics. Evidence support of recommendations not evaluated. |
| 4. Current implementation | Stage C added typed `RetrievedEvidence`/`EvidenceBundle` with four statuses, per-document provenance, a corpus fingerprint, cross-record validation and an adapter. Corpus files are unchanged. |
| 5. Evidence | `src/retrieval/{adapter,evidence,provenance,validation}.py`; `data/external/financial_corpus/index/corpus_manifest.json` (5 SHA-256s, 60 chunks); `tests/test_retrieval_{adapter,evidence_contract,independence,bm25,corpus}.py` |
| 6. Experimental evidence | The five-query manual check only. No IR metrics. |
| 7. Incomplete | Corpus v2; licence verification; a relevance-judgment set; IR metrics; an evidence-support evaluation. |
| 8. Requires | Experimental evaluation; external validation (licensing, publisher confirmation); manuscript clarification |
| 9. Corrective action | See below and roadmap Stage I. |
| 10. Acceptance criteria | Corpus v1 (frozen fingerprint) remains reproducible. Corpus v2 has its own manifest, fingerprint and per-document provenance (publisher, date, URL, retrieval date, licence status with evidence). The relevance set includes the query types listed below with ≥ 2 independent annotators and reported agreement. P@K, R@K, MRR and nDCG@K are reported with per-query bootstrap CIs for v1 and v2. Evidence support is reported separately from retrieval relevance. |
| 11. Frozen artefacts safe? | Yes, using `data/external/financial_corpus_v2/`. |

**8.1 Current corpus provenance (from `src/retrieval/provenance.py`)**

| doc_id | Publisher (confirmed?) | PDF creation date | Issue |
|---|---|---|---|
| budgeting_how_to_plan_your_budget | none recorded (not confirmed) | 2015-01-20 | No letterhead |
| debt_fl_loans | NCFE (confirmed) | 2017-01-12 | — |
| emergency_savings | NCFE (confirmed) | 2017-01-13 | — |
| investment_investor_guide | AMFI (confirmed), 3rd edition | 2008-07-07 | Statistics dated March 2008 |
| retirement_retirement_planning | "The Palace School (narrative/competition template; non-institutional)" (not confirmed) | 2022-12-19 | **Contradicts the manuscript's exclusion rule (F-2)** |

All five: `licence_status = "unverified"`. All are hosted at `ncfe.org.in/wp-content/uploads/...`.

**8.2 Relevance-judgment design (Stage I):** for each of 5 scenario types, ≥ 8 queries: 2 canonical, 2 paraphrases, 1 ambiguous/multi-topic, 1 context-dependent (requires profile facts), 1 terminology-mismatch (e.g. singular/plural, Hindi-English code-mixed), 1 no-relevant-evidence (expected empty). That gives ≥ 40 queries, judged by graded relevance (0/1/2) over the top-10 pooled results from BM25 v1/v2 (plus any comparator retriever), with two annotators, Cohen's κ, and an adjudication log. Queries are written before results are inspected and frozen with a checksum.

**8.3 Evidence-support evaluation (separate from retrieval):** for each recommendation claim in RAG/FULL_COPILOT outputs, label whether the cited passage *entails*, *is consistent with but does not entail*, or *contradicts / is irrelevant to* it. Use human labels (primary) and optionally an NLI model as a secondary, disclosed signal. Report citation precision and recall in the ALCE sense (Gao et al., EMNLP 2023).

**Status: PARTIALLY RESOLVED + REQUIRES EXPERIMENT + REQUIRES EXTERNAL VALIDATION.**

---

## Comment 9 — Statistical analysis

| Field | Content |
|---|---|
| 1. Comment | 9 (Sections 9.8, 12) |
| 2. Original claim | No CI or test; denominators too small; no comparator. |
| 3. Why raised | CIs are computable even for small n. Paired comparisons and an analysis plan are expected. |
| 4. Current implementation | No statistics code. |
| 5. Evidence | `src/evaluation/metrics.py` (counts and rates only) |
| 6. Experimental evidence | Pilot counts. **Post-hoc 95% intervals on the frozen counts** (computed 2026-12-11; descriptive only): decision rate 7/35 Wilson [0.100, 0.359]; abstention 28/35 [0.641, 0.900]; D1 2/4 [0.150, 0.850] (Clopper–Pearson [0.068, 0.932]); constraint violation 1/5 [0.036, 0.624]; guaranteed-abstention compliance 4/5 [0.376, 0.964]; schema-valid 35/35 [0.901, 1.000]. |
| 7. Incomplete | Statistical analysis plan (SAP); implementation; paired analysis. |
| 8. Requires | Statistical analysis; manuscript clarification |
| 9. Corrective action | (a) Add the intervals above to the historical tables, labelled post hoc, with an explicit statement that the 50% D1 interval spans almost the whole range. (b) Write and freeze a SAP (roadmap Stage J; outline in `revised_manuscript_outline.md` §15). |
| 10. Acceptance criteria | The SAP is committed before comparative inference, with primary/secondary outcomes, tests, multiplicity handling, missing-data rules and exploratory labelling. No significance claim appears without a test. No inference is drawn from CI overlap. |
| 11. Frozen artefacts safe? | Yes. |

**Status: MANUSCRIPT-ONLY CORRECTION (pilot intervals) + NOT IMPLEMENTED (SAP) + REQUIRES EXPERIMENT.**

---

## Comment 10 — Expert validation and real-world relevance

| Field | Content |
|---|---|
| 1. Comment | 10 (Sections 5, 9, 12) |
| 2. Original claim | Synthetic benchmark; benchmark policy is not financial truth; no real-world claims. |
| 3. Why raised | Practical relevance is unestablished. The distinction between education and advice is unclear. Consumer safeguards are not discussed. |
| 4. Current implementation | None. |
| 5. Evidence | — |
| 6. Experimental evidence | None |
| 7. Incomplete | Expert protocol, recruitment, ethics determination, data collection, analysis; regulatory discussion. |
| 8. Requires | Expert validation; possibly ethics/institutional approval; additional literature (regulatory) |
| 9. Corrective action | Expert-review protocol (roadmap Stage L; §L.3). Add an "Ethical and Regulatory Considerations" section that distinguishes educational decision support from "investment advice" under the SEBI (Investment Advisers) Regulations, 2013 (as amended; SEBI page dated 10 Feb 2025), and references the RBI FREE-AI Committee Report (13 Aug 2025) as a non-binding framework for regulated entities. The section must state that the authors make **no** compliance claim. |
| 10. Acceptance criteria | The expert section reports only reviews that actually occurred: number of experts, qualifications, items, agreement statistics and disagreements. If no review occurs, the paper says so and the comment is answered as a limitation with the protocol in an appendix. |
| 11. Frozen artefacts safe? | Yes. Expert judgments are stored as a new dataset and never overwrite `ground_truth.json`. |

**Status: REQUIRES EXTERNAL VALIDATION.**

---

## Section-wise comments

| Section | Reviewer request | Status | Action (pointer) |
|---|---|---|---|
| Abstract | Distinguish implemented from proposed; avoid "validated copilot" | MANUSCRIPT-ONLY | Outline §1; claims checklist |
| Introduction | Motivation, problem, objectives, novelty | MANUSCRIPT-ONLY + literature | Outline §2, §4; novelty plan |
| Related work | Personalised financial AI, explainable LLMs, recommender systems, trustworthy AI | Literature | Novelty plan §3 |
| Problem formulation | Equations for selection, constraints, decisions | MANUSCRIPT-ONLY | Comment 4 §4.1; outline §5 |
| Architecture | Demonstrate the complete workflow | NOT IMPLEMENTED | Stages E–H |
| Synthetic benchmark | Justify distributions, realism | MANUSCRIPT-ONLY + EXPERIMENT | Comment 3 |
| Reference policy | Equations, expert validation | MANUSCRIPT + EXTERNAL | Comment 4, 10 |
| Methodology | Multiple configurations; selection and representativeness of the 35 | EXPERIMENT + MANUSCRIPT | Comment 5. The 35 were stratified and **deliberately not representative** (edge-case and abstention oversampling, `docs/pilot_protocol.md`). State this and report population rates alongside. |
| Evidence corpus | Quality, coverage, retrieval evaluation | EXPERIMENT + EXTERNAL | Comment 8 |
| Evaluation framework | Measurable metrics for D1–D5 | NOT IMPLEMENTED (D2, D3, D5) | Roadmap §4 metric matrix |
| Results | Comparative results, statistics, failure analysis | EXPERIMENT | Stages J–K |
| Case studies | More diverse examples | EXPERIMENT | Figure/table plan item 13; select by pre-declared rule from new runs |
| Discussion | Practical implications | MANUSCRIPT | Outline §17 |
| Conclusion | Align with what was implemented and evaluated | MANUSCRIPT | Claims checklist |

## Figure and presentation comments

| Item | Request | Status | Action |
|---|---|---|---|
| Fig. 1 | Readability; implemented vs partial vs proposed | MANUSCRIPT (figure) | `figure_table_plan.md` item 1: six-level status legend |
| Fig. 2 | Actual data flow including profile, retrieval, constraints, decision, explanation | Depends on Stage G | Item 2: draw only integrated paths solid |
| Fig. 3 | Completed configuration comparison | Depends on Stage K | Item 3 |
| Figs. 5, 6, 8 | Fonts, axes, legends; comparative charts | MANUSCRIPT now; comparative after K | Items 10, 12 |
| Tables 8 and 12 split across pages | Fix | MANUSCRIPT | Keep-with-next and row no-split in Word; LaTeX `table` floats or `\begin{samepage}`; Table 12 is restructured as a status matrix (item T10) |
