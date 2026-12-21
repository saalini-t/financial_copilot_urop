# Paper Reference Verification Report

All 16 entries in `paper/draft/references.bib` were checked against live
sources (arXiv, ACL Anthology, NeurIPS/NIPS proceedings, ICLR/KDD/IJCAI
venue pages, publisher/Kaggle pages) via web search in this session. 15/16
were independently confirmed; 1 (LIME) returned a search-engine rate-limit
error and is reported from training knowledge only, flagged below rather
than silently treated as verified.

## Verified references

| Key | Title (as verified) | Authors | Venue / year | Status |
|---|---|---|---|---|
| `wu2023bloomberg` | BloombergGPT: A Large Language Model for Finance | S. Wu + 8 co-authors | arXiv:2303.17564, 2023 | **Confirmed** — exact |
| `yang2023fingpt` | FinGPT: Open-Source Financial Large Language Models | H. Yang, X.-Y. Liu, C. D. Wang | FinLLM Symposium @ IJCAI 2023 (arXiv:2306.06031) | **Confirmed** — exact |
| `yu2024finmem` | FinMem: A Performance-Enhanced LLM Trading Agent with Layered Memory and Character Design | Y. Yu + co-authors | **AAAI Spring Symposium Series, 2024** (preprint arXiv:2311.13743, Nov. 2023) | **Corrected** — see "Correction" below |
| `yang2024finrobot` | FinRobot: An Open-Source AI Agent Platform for Financial Applications using Large Language Models | H. Yang + 10 co-authors | arXiv:2405.14767, 2024 | **Confirmed** — exact |
| `xiao2024tradingagents` | TradingAgents: Multi-Agents LLM Financial Trading Framework | Y. Xiao, E. Sun, D. Luo, W. Wang | arXiv:2412.20138, 2024 (AAAI 2025 workshop oral) | **Confirmed** — exact |
| `ribeiro2016lime` | "Why Should I Trust You?": Explaining the Predictions of Any Classifier | M. T. Ribeiro, S. Singh, C. Guestrin | KDD 2016 | **Unverified live — search rate-limited.** Reported from training knowledge only; details match the citation already in `references.bib`, but no independent live source was reachable in this session. Re-check before submission. |
| `lundberg2017shap` | A Unified Approach to Interpreting Model Predictions | S. M. Lundberg, S.-I. Lee | NeurIPS (NIPS) 2017, pp. 4765--4774 (arXiv:1705.07874) | **Confirmed** — page numbers added (were missing) |
| `jacovi2020faithfulness` | Towards Faithfully Interpretable NLP Systems: How Should We Define and Evaluate Faithfulness? | A. Jacovi, Y. Goldberg | ACL 2020, pp. 4198--4205 (arXiv:2004.03685) | **Confirmed** — exact |
| `turpin2023unfaithful` | Language Models Don't Always Say What They Think: Unfaithful Explanations in Chain-of-Thought Prompting | M. Turpin, J. Michael, E. Perez, S. R. Bowman | NeurIPS 2023 (arXiv:2305.04388) | **Confirmed** — exact |
| `lanham2023faithfulness` | Measuring Faithfulness in Chain-of-Thought Reasoning | T. Lanham + 29 co-authors | arXiv:2307.13702, 2023 (Anthropic) | **Confirmed** — exact |
| `chen2021finqa` | FinQA: A Dataset of Numerical Reasoning over Financial Data | Z. Chen + 10 co-authors | EMNLP 2021, pp. 3697--3711 (arXiv:2109.00122) | **Confirmed** — exact |
| `islam2023financebench` | FinanceBench: A New Benchmark for Financial Question Answering | P. Islam + 5 co-authors | arXiv:2311.11944, 2023 | **Confirmed** — exact |
| `xie2024finben` | FinBen: A Holistic Financial Benchmark for Large Language Models | Q. Xie, J. Huang + co-authors | NeurIPS 2024 (arXiv:2402.12659) | **Confirmed** — venue year correct; some external listings alternately render the title as "The FinBen: An Holistic..." — the NeurIPS poster page itself uses "FinBen: A Holistic...", kept as-is |
| `yao2023react` | ReAct: Synergizing Reasoning and Acting in Language Models | S. Yao, J. Zhao, D. Yu, N. Du, I. Shafran, K. Narasimhan, Y. Cao | ICLR 2023 (arXiv:2210.03629) | **Confirmed** — exact. Was unused in the manuscript body; now cited in the architecture section (Section 5) where it is actually relevant (the three LLM call sites' reason-then-act pattern). |
| `lewis2020rag` | Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks | P. Lewis + 11 co-authors | NeurIPS 2020, vol. 33 (arXiv:2005.11401) | **Confirmed** — exact |
| `homecredit2018kaggle` | Home Credit Default Risk | Home Credit Group | Kaggle competition | **Confirmed** — competition exists and matches; exact launch year not independently re-confirmed by the search (no explicit date in the sources found), kept as previously recorded |

## Correction made

**`yu2025finmem` → `yu2024finmem` (FinMem).** The entry inherited from the
pre-existing `report/main.tex` incorrectly listed this paper's venue as
"IEEE Transactions on Big Data, 2025." Live verification found no such
publication; the actual venue is the **AAAI Spring Symposium Series
(2024)**, with an arXiv preprint (2311.13743) first posted November 2023.
The `.bib` entry and its citation key were corrected; the one `\cite{}` use
in `paper/draft/sections/02_related_work.tex` was updated to match. This is
reported as a genuine error caught by verification, not a stylistic change.

## Newly added references

None added in this pass — the existing 16-entry bibliography, once
corrected, adequately covers the literature areas currently cited. Two
literature gaps remain genuinely open (not filled with a loosely-fitting
citation, per the drafting instructions carried over from the original
manuscript task): personalization specifically in AI-based decision-support
systems, and abstention/selective-prediction specifically for generative
financial-advice systems. A further targeted search for these was not run
in this pass to keep scope bounded; flagged again in `paper/draft/NOTES.md`.

## Removed references

None. `yao2023react` was flagged as unused rather than removed, then wired
into an actual citation instead (see table above) — removing a correct,
relevant reference to avoid "unused" status would have been the wrong fix.

## Citation-integrity check

Every `\cite{}` in the manuscript was checked against the claim it
supports (not just against its existence in the `.bib` file):

- BloombergGPT/FinGPT/FinMem/FinRobot/TradingAgents are cited only for
  "LLMs have been adapted to and orchestrated around financial tasks" —
  not for any claim about their accuracy or suitability for personal
  decision support, which none of them addresses.
- FinQA/FinanceBench/FinBen are cited only for "institutional financial
  document QA benchmarks exist" — not conflated with the household-finance
  benchmark this project constructs.
- LIME/SHAP are cited only as classical post-hoc attribution methods for
  discriminative models, explicitly contrasted with (not claimed to solve)
  the faithfulness problem for a multi-step generative pipeline.
- Jacovi & Goldberg / Turpin et al. / Lanham et al. are cited only for the
  specific claim that generated rationales need not be faithful to a
  model's actual computation — accurately reflects each paper's actual
  finding.
- Lewis et al. (RAG) is cited only for the original RAG grounding
  principle, with an explicit note that this project's own retrieval choice
  (sparse BM25, not a learned dense retriever) is a distinct design
  decision, not attributed to this paper.
- ReAct is cited for the reasoning-then-acting pattern relevant to the
  architecture's LLM call sites, not for any claim this project reproduces
  or benchmarks against ReAct.
- Home Credit Default Risk (Kaggle) is cited only as the source of the
  external dataset used for the narrow debt-threshold sanity check
  (`docs/dataset_cards/home_credit.md`), never as ground truth.

No citation was found to support a claim it does not actually establish.
No reference was cited merely to inflate count.

## Unresolved

- `ribeiro2016lime`'s details were not independently re-confirmed by a live
  source in this session (search tool returned a rate-limit error once;
  not retried, to avoid further rate-limiting the session's other work).
  The citation is very likely correct (it is one of the most widely cited,
  unambiguous papers in the field), but "very likely correct from training
  knowledge" is recorded here as distinct from "independently re-verified,"
  consistent with this project's stated discipline.
- `homecredit2018kaggle`'s exact competition launch year was not
  independently re-confirmed.
- The two literature gaps noted above (personalization-specific,
  abstention-specific prior work) remain open.
