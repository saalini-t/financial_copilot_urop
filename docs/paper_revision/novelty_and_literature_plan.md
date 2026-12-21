# Novelty and Literature Plan

> **Status update (2026-12-11).** Stages E, F, F2 and G are **implemented and
> software-tested**. All five configurations are wired (`docs/configuration_spec.md`);
> only BASELINE has ever been run on benchmark scenarios (the historical pilot).
> PERSONALIZED retrieval is resolved as on. Retrieval is an availability safeguard,
> not decision grounding (in RAG it is model input, with unmeasured effect).
> Explanation faithfulness is **not empirically validated**; free-text outputs need
> a separately validated evaluation method. Software tests are not financial
> validation. Text below that predates this note is kept as the historical record.


> **Stage naming (2026-12-11):** Stage F is end-to-end integration (implemented, see `docs/end_to_end_integration_spec.md`). Explanation and explanation-faithfulness work is **Stage F2**. Stage G onward is unchanged. Retrieval is an evidence-availability check only; it does not ground the recommendation.

**Prepared:** 2026-12-11. Planning document. Reference status labels: **V-now** = bibliographic details checked against a primary or publisher page during this audit (2026-12-11). **V-prior** = verified in `docs/paper_reference_verification_report.md` (2026-11-27), not re-checked today. **C** = candidate; not verified; must be checked before citing. "Supports" states the specific claim a reference may be used for. No reference may be cited for anything beyond that.

---

## 1. Diagnosis of the original novelty argument

The original paper distinguishes itself mainly by **domain** (household decisions vs. trading/market analysis) and by **architecture** (five layers). Reviewer Comment 1 is right that this is weak:

- Layered LLM systems with retrieval and tools are standard (e.g. FinRobot is itself layered).
- "Deterministic rules + LLM" is an established design pattern, discussed explicitly as LLM-Modulo by Kambhampati et al. (2024).
- Personalised LLM financial advice has been studied directly (Takayanagi et al., SIGIR 2025; Lo & Ross, HDSR 2024). The original paper did not cite either.

**The combination of components is not the contribution.** The defensible contribution must be a set of *mechanisms and evaluation designs* that the code demonstrates and the experiments measure.

## 2. Candidate contributions, ranked by evidence available now

| # | Candidate contribution | Technical content beyond integration | Evidence today | Evidence needed | Defensibility |
|---|---|---|---|---|---|
| K1 | **Typed responsibility boundary with structural enforcement.** The LLM never selects from, scores or filters the candidate set. Oracle and copilot are import-isolated. Decision/abstention/error cannot be conflated. | Enforced by types and AST tests, not by prompt instructions. This makes "what did the LLM decide?" answerable from the artefact. | `contracts.py` validator; AST isolation tests; signature isolation tests | Stage G integration; an end-to-end trace | High (once G is done) |
| K2 | **Claim-to-audit-field explanation validation.** Every explanation claim carries a pointer into the decision artefact and is mechanically checked. Faithfulness is decomposed into support, provenance, causal (perturbation) and readability. | Turns "faithful explanation" from model self-report into a checkable property, with mutation tests for seven failure classes. | Schema only (`NumericalClaim.source_field`) | Stage F2 + D2 measurements | High *if* Stage F2 lands. This is the main explainability claim. |
| K3 | **Controlled one-block-at-a-time ablation ladder** over identical frozen inputs (BASELINE → RAG → P_LITE → PERSONALIZED → FULL), with metric validity defined per configuration. | Isolates the effect of each layer under the same model and inputs, and reports undefined metrics as "not applicable", not 0. | Contracts/isolation tests; BASELINE pilot | Stages G–K | Medium–high. Needs D-1 resolved so each step adds exactly one block. |
| K4 | **Benchmark-relative abstention evaluation with two reference standards** (oracle-information vs question-disclosure) and a typed abstention taxonomy. | Separates "the model lacked information" from "no safe action exists". Addresses the information asymmetry that makes naive abstention P/R misleading. The S003062 case motivates it. | Pilot analysis; template audit (F-7) | Stage E + K | Medium–high. Relatively under-explored for household-finance LLMs, but this must be phrased as "we did not find", not "none exists" (abstention survey: Wen et al. 2025). |
| K5 | **Reproducible synthetic household-finance benchmark with an independent, inspectable reference policy and documented reachability audit.** | Full generator parameters; checksums; a reachability/bias audit (the literacy-gate finding) published as part of the benchmark card. | Frozen data + manifest; this audit's profile | Sensitivity study (Stage L.1–L.2) | Medium. Value is transparency, not realism. Cannot claim representativeness. |
| K6 | **Evidence provenance linked into decision records** (corpus fingerprint, document licence status, chunk IDs carried into the audit). | Provenance is a first-class field, not a citation string. | Stage C | Stage F/G linkage; Stage I evaluation | Medium. Weaker as a standalone claim; supports K2. |

> **Effect of Stages F2 and G on these claims (2026-12-11).** K2: the mechanism exists for
> FULL_COPILOT; no faithfulness has been measured, and no comparison with free-text
> configurations is possible yet. **K3 as worded is not supported by the implementation:**
> only BASELINE→RAG, BASELINE→PERSONALIZED_LITE and PERSONALIZED→FULL_COPILOT change one
> block; PERSONALIZED_LITE→PERSONALIZED also replaces the model with rules
> (`docs/configuration_spec.md` section 2). Reword to "three controlled pairwise
> comparisons" or add a configuration. No claim of retrieval grounding is available.
> **Decided (Stage H):** use "three controlled pairwise comparisons", with the
> qualifications in `docs/experiment_protocol_v2.md` section 2. The third does not
> isolate hard constraints alone.

**Recommended framing (one sentence):** *We contribute an auditable decision-support design in which generative components are confined to language tasks and every user-facing claim is mechanically checked against a typed decision record. We evaluate it with a controlled ablation and benchmark-relative abstention analysis on a transparent synthetic benchmark.*

**Do not claim:** novelty of LLM + RAG + rules; superiority over FinGPT/FinRobot/FinMem/TradingAgents (these solve different tasks, so no head-to-head comparison is possible or meaningful); financial correctness; regulatory compliance; representativeness of Indian households.

## 3. Research-gap table (draft; every cell must keep a citation when moved into the paper)

| Existing approach | Main capability | Limitation relevant to this research (phrased as reported focus) | Our distinction | Supporting citation |
|---|---|---|---|---|
| FinGPT; BloombergGPT | Finance-domain LLMs (open-source pipeline; domain pre-training) | Reported focus is model training/adaptation and financial NLP tasks, not constraint-filtered decisions for an individual profile | Model-agnostic decision layer; LLM excluded from candidate selection | Yang et al. 2023 (V-prior); Wu et al. 2023 (V-prior) |
| FinRobot | Layered open agent platform for financial applications | Reported focus is analyst/market workflows; we do not know of a reported claim-level audit of explanations | Typed decision artefact + claim validation (K1, K2) | Yang et al. 2024 (V-prior) |
| FinMem; TradingAgents | Trading agents with memory / multi-agent roles | Trading-performance evaluation, not household suitability or abstention | Household decision catalogue; abstention as a first-class outcome | Yu et al. 2024 (V-prior); Xiao et al. 2024 (V-prior) |
| LLM personalised financial advisors (user study) | Studies LLM advisor agents with real users across preference elicitation and advice | Human-subject effectiveness study; not a deterministic constraint layer or artefact-grounded explanations | Deterministic constraint filtering + artefact-checked explanations; synthetic, reproducible ablation | Takayanagi et al. 2025 (V-now) |
| Generative AI and financial advice (analysis) | Discusses requirements for LLM financial advice (e.g. domain knowledge, personalisation, ethics/fiduciary considerations) | Conceptual/analytic; no benchmark | Operationalises some requirements as testable properties | Lo & Ross 2024 (V-now). Confirm the exact claims from the full text before citing them. |
| Robo-advising | Algorithmic portfolio advice; documented benefits and pitfalls for investors | Pre-LLM; no generative explanation | LLM-mediated explanation constrained by a deterministic engine | D'Acunto, Prabhala & Rossi 2019 (V-now) |
| LLM-Modulo frameworks | LLMs paired with external model-based verifiers | General planning position paper, not finance | A domain instantiation with financial verifiers + abstention | Kambhampati et al. 2024 (V-now) |
| ReAct / tool use | Interleaved reasoning and acting | Tool calls are chosen by the LLM | Deterministic steps are never LLM-selected | Yao et al. 2023 (V-prior) |
| RAG; citation generation (ALCE); RAGAS | Retrieval conditioning; citation quality metrics; reference-free RAG evaluation | Evaluate textual support, not decision-record consistency | Evidence-support plus claim-to-audit checks (two separate measurements) | Lewis et al. 2020 (V-prior); Gao et al. 2023 (V-now); Es et al. 2024 (V-now) |
| Faithfulness of explanations | Plausibility vs faithfulness; unfaithful CoT; CoT intervention tests | Model-internal faithfulness of rationales | Faithfulness to an external, inspectable artefact; perturbation Tests A–D | Jacovi & Goldberg 2020; Turpin et al. 2023; Lanham et al. 2023 (all V-prior) |
| Abstention in LLMs | Taxonomy and methods for abstention; multi-LLM knowledge-gap detection | General QA; information-asymmetry (question vs profile) not the reported focus | Two-reference abstention evaluation; typed reasons | Wen et al. 2025 (V-prior); Feng et al. 2024 (V-now) |
| Financial LLM surveys | Map of LLM finance applications | Survey | Positions the work within "decision support" | Nie et al. 2024 (V-now) |
| Trustworthy-AI governance | Risk-management functions (govern/map/measure/manage) | Framework, not a system | Audit artefact as an implementation of record-keeping | NIST AI RMF 1.0, 2023 (V-now) |
| Indian financial-sector AI governance | Principles and recommendations for regulated entities | Advisory framework | Discussed as context only; no compliance claim | RBI FREE-AI Committee Report, 2025 (V-now) |

## 4. Verified sources (this audit, 2026-12-11)

| Key | Full reference | Identifier | Supports (only) |
|---|---|---|---|
| takayanagi2025 | T. Takayanagi et al., "Are Generative AI Agents Effective Personalized Financial Advisors?", Proc. SIGIR 2025 | arXiv:2504.05862; doi:10.1145/3726302.3729897 | Prior work studying LLM agents as personalised financial advisors with users. **Author list to be copied from the ACM record.** |
| lo2024 | A. W. Lo and J. Ross, "Can ChatGPT Plan Your Retirement?: Generative AI and Financial Advice", Harvard Data Science Review, 2024 (published 6 Aug 2024) | doi:10.1162/99608f92.ec74a002 | A discussion of generative AI's suitability for financial advice. Specific claims need full-text confirmation. |
| dacunto2019 | F. D'Acunto, N. Prabhala and A. G. Rossi, "The Promises and Pitfalls of Robo-Advising", Review of Financial Studies 32(5):1983–2020, 2019 | RFS 32(5) | Robo-advising has documented benefits and pitfalls (pre-LLM algorithmic advice) |
| kambhampati2024 | S. Kambhampati et al., "Position: LLMs Can't Plan, But Can Help Planning in LLM-Modulo Frameworks", ICML 2024, PMLR 235:22895–22907 | arXiv:2402.01817 | Rationale for pairing LLMs with external verifiers |
| feng2024 | S. Feng, W. Shi, Y. Wang, W. Ding, V. Balachandran and Y. Tsvetkov, "Don't Hallucinate, Abstain: Identifying LLM Knowledge Gaps via Multi-LLM Collaboration", ACL 2024, pp. 14664–14690 | doi:10.18653/v1/2024.acl-long.786; arXiv:2402.00367 | LLM abstention methods; self-reflection limitations |
| gao2023 | T. Gao, H. Yen, J. Yu and D. Chen, "Enabling Large Language Models to Generate Text with Citations", EMNLP 2023, pp. 6465–6488 | doi:10.18653/v1/2023.emnlp-main.398 | Citation precision/recall evaluation (ALCE) |
| es2024 | S. Es, J. James, L. Espinosa-Anke and S. Schockaert, "RAGAs: Automated Evaluation of Retrieval Augmented Generation", EACL 2024 System Demonstrations, pp. 150–158 | doi:10.18653/v1/2024.eacl-demo.16 | Reference-free RAG evaluation dimensions |
| nie2024 | Y. Nie, Y. Kong, X. Dong, J. M. Mulvey, H. V. Poor, Q. Wen and S. Zohren, "A Survey of Large Language Models for Financial Applications: Progress, Prospects and Challenges", 2024 | arXiv:2406.11903 | Survey of LLM finance applications |
| dror2018 | R. Dror, G. Baumer, S. Shlomov and R. Reichart, "The Hitchhiker's Guide to Testing Statistical Significance in Natural Language Processing", ACL 2018, pp. 1383–1392 | doi:10.18653/v1/P18-1128 | Choice of significance tests for paired system comparisons |
| jarvelin2002 | K. Järvelin and J. Kekäläinen, "Cumulated Gain-Based Evaluation of IR Techniques", ACM TOIS 20(4):422–446, 2002 | doi:10.1145/582415.582418 | nDCG definition |
| nist2023 | NIST, "Artificial Intelligence Risk Management Framework (AI RMF 1.0)", NIST AI 100-1, Jan 2023 | doi:10.6028/NIST.AI.100-1 | Trustworthy-AI governance framing |
| rbi2025 | Reserve Bank of India, "Framework for Responsible and Ethical Enablement of Artificial Intelligence (FREE-AI) Committee Report", 13 Aug 2025 | rbidocs.rbi.org.in (FREEAIR13082025) | Indian financial-sector AI governance context (advisory, non-binding) |
| sebi_ia | SEBI (Investment Advisers) Regulations, 2013, as last amended 10 Feb 2025 | sebi.gov.in legal/regulations feb-2025 | The regulatory definition of "investment advice". **The exact definition and exemptions must be quoted from the current text before use.** |
| aidis2019 | NSO/MoSPI, "All India Debt & Investment Survey (NSS 77th Round), 2019", press note and report | mospi.gov.in press note 2021-09 (AIDIS-240821) | Descriptive household asset/debt statistics (household units) |
| ncfe_flis2019 | NCFE, "Financial Literacy and Inclusion in India: Final Report" (NCFE-FLIS 2019) | ncfe.org.in/wp-content/uploads/2023/12/NCFE-2019_Final_Report.pdf | Indian financial-literacy survey context. The headline "27%" figure appears in **secondary** sources only; take any figure from the primary report. |

Existing manuscript references [1]–[19] are V-prior, except [11] LIME (flagged in the prior report as not re-confirmed) and [17]–[19], which were added later. **Re-verify [11], [17], [18] and [19] before submission.**

## 5. Candidate literature: searches still required (C)

| Area | What to search for | Why needed |
|---|---|---|
| Personalized financial decision support / recommender systems | Financial product recommendation surveys; suitability-aware recommenders; "know-your-customer" constraint modelling | Section-wise comment on related work |
| Explainable AI in finance | Systematic reviews of XAI in credit/finance (2022–2025) | Positions the explainability claim within finance |
| Constrained / verified LLM outputs | Grammar/JSON-constrained decoding; verifier-guided generation; neuro-symbolic finance | Supports K1 |
| Selective prediction / calibration | Geifman & El-Yaniv 2017 (selective classification); Kamath et al. 2020 (selective QA) | Supports the confidence threshold design (Stage E) |
| Synthetic data in finance | Synthetic financial data generation: opportunities and pitfalls (e.g. Assefa et al., ICAIF 2020) | Justifies a synthetic benchmark with limitations |
| LLM evaluation reliability | LLM-as-judge reliability; human annotation agreement | If any automatic judge is used |
| Indian household finance | RBI Household Finance Committee report (2017); PLFS earnings tables; NCFE National Strategy for Financial Education 2020–25 | Descriptive comparison and context (Comment 3, 10) |
| Statistics | McNemar (1947); Wilson (1927); Clopper–Pearson (1934); Efron & Tibshirani bootstrap; Holm (1979) | SAP references |
| Benchmarks with an abstention/answerability component | Answerability datasets (e.g. SQuAD 2.0 style); "unanswerable question" benchmarks in finance if any | K4 positioning |

**Search protocol:** Semantic Scholar / ACL Anthology / arXiv / publisher pages. Record query, date, inclusion reason and verified metadata (authors, exact title, year, venue, DOI/arXiv) in `docs/paper_revision/literature_log.md` (to be created when the search is executed). Cite only after reading at least the abstract and the section that supports the claim.

## 6. Literature-gap matrix (capability × prior work)

Legend: ● reported as a focus · ◐ partially/indirectly · ○ not reported (by our reading; **not** a claim that it is impossible) · ? unverified.

| Capability | FinGPT | FinRobot | FinMem / TradingAgents | Takayanagi 2025 | Robo-advice (D'Acunto 2019) | ALCE / RAGAS | This work (target) |
|---|---|---|---|---|---|---|---|
| Household-level personal decisions | ○ | ? | ○ | ● | ● | ○ | ● |
| Deterministic hard-constraint filtering outside the LLM | ○ | ? | ○ | ? | ◐ | ○ | ● (implemented, not integrated) |
| Typed abstention as an evaluated outcome | ○ | ? | ○ | ? | ○ | ○ | ◐ (Stage E pending) |
| Explanation claims checked against a decision record | ○ | ? | ○ | ? | ○ | ◐ (against passages) | Implemented, not empirically evaluated (Stage F2) |
| Controlled layer ablation on identical inputs | ? | ? | ? | ? | ○ | ○ | Planned (Stage K) |
| Real-user / expert validation | ? | ? | ◐ (market backtests) | ● | ● | ◐ | ○ (planned, external) |

Every "?" must be resolved by reading the paper before the matrix is published. Our row must use the evidence-status words, not ●, for anything not yet integrated and evaluated.

## 7. Risks to the novelty claim

1. **Stage F2 not completed:** K2 collapses and the paper's "explainable" claim is unsupported. Fallback: retitle (see outline).
2. **Circularity (F-3):** reviewers may read high FULL_COPILOT agreement as trivial. Pre-empt by reporting it as fidelity and using perturbation and expert evidence for quality.
3. **Takayanagi et al. 2025 and others** occupy part of the personalised-LLM-advisor space with real users. Our distinction must be mechanism and evaluation design, not "personalisation".
4. **Unverified "?" cells** in the gap matrix risk misrepresenting competitors. Every cell is checked before publication.
