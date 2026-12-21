# Unresolved Research-Design Decisions

**Created:** 2026-12-11. #3 is **RESOLVED** (approved 2026-12-11, documentation only, not yet implemented). The other five are **OPEN** and nothing has been changed to resolve them. Options are listed for the authors to choose from. Finding IDs (F-n) and decision IDs (D-n) refer to `reviewer_comment_evidence_matrix.md` and `implementation_and_experiment_roadmap.md`.

| # | Issue | Decide before | Status |
|---|---|---|---|
| 1 | Manuscript describes a confidence the reference policy does not compute | Manuscript revision | OPEN |
| 2 | Retirement document provenance contradicts the stated exclusion rule | Corpus v2 / manuscript revision | OPEN |
| 3 | FULL_COPILOT cannot abstain on constraint grounds | **Stage E** | **RESOLVED** 2026-12-11 (not yet implemented) |
| 4 | PERSONALIZED retrieval on or off | Stage G | RESOLVED 2026-12-11: on (availability gate only) |
| 5 | Financial-literacy adjustment drives two allocation outcomes | Stage J protocol | OPEN |
| 6 | Debt questions often omit savings | Stage J protocol | OPEN |

## 1. Confidence description in manuscript Table 2 (F-1)

- **Manuscript says:** "Confidence: weighted sum, weights 0.4 / 0.3 / 0.2 / 0.1; used for reporting only, never for ranking" (reference-policy summary).
- **Code does:** `src/decision/` computes no confidence. The weights exist only in `src/config.py` (`ScoringWeights`) and `configs/base.yaml`. Records in `ground_truth.json` have no confidence field. Ranking is lexicographic (`src/decision/ranking.py`).
- **Related:** `tie_epsilon` is documented as the tie rule but is never read (F-9).
- **Options:** (a) delete the confidence row and describe lexicographic ranking; (b) keep the row, relabelled as a configured but unused parameter. Changing the oracle to compute confidence is not an option: it is frozen.

## 2. Retirement corpus provenance (F-2)

- **Manuscript says:** student-competition submissions hosted on the NCFE site were excluded; retirement document authorship is "unconfirmed; content general".
- **Repository says:** `retirement_retirement_planning.pdf` uses "The Palace School" narrative template with a school-project authority caveat (`docs/dataset_cards/financial_corpus.md`, documents 7 and 8). `src/retrieval/provenance.py` records it as "narrative/competition template; non-institutional". The card records that it was kept on the author's instruction.
- **Options:** (a) keep it in v1 and state its non-institutional origin plainly; (b) also replace it with an official source in a separately versioned corpus v2. v1 stays unchanged either way.

## 3. FULL_COPILOT abstention reachability and fallbacks (F-4, D-2)

- Every scenario type has at least one candidate with no hard constraint: `maintain_cash`, `preserve_liquidity`, `conservative_allocation`, `reduce_discretionary_spending`, `reduce_savings_target`, `increase_monthly_contribution`, `reduce_retirement_target`.
- In-memory software check: 0 abstentions in 5,000 cases with constraints enabled. The reference policy abstains in 25.
- `maintain_cash` has no reference-policy equivalent in `src/evaluation/candidate_bridge.py`, so those cases cannot be scored for agreement.
- **Options:** (a) count fallbacks as decisions and report them as unscoreable; (b) pre-register that fallback-only outcomes count as abstention-equivalent in evaluation, and let Stage E abstain when every substantive candidate is infeasible; (c) remove fallbacks in a versioned copilot catalogue v1.1.
- **Roadmap suggestion:** (b), with (a) reported as a sensitivity view.

### Resolution (approved by the author, 2026-12-11)

**Option (b) is the primary approach. Option (a) is kept as a sensitivity-analysis view. Option (c) is not adopted.**

1. Stage E must support abstention when every substantive candidate is infeasible under the configured hard constraints.
2. A fallback-only outcome is classified as abstention-equivalent in the primary evaluation.
3. A separate sensitivity view reports the same fallback-only outcome as a decision, explicitly marked unscoreable against the frozen reference policy where no equivalent candidate exists.
4. The frozen reference policy, historical ground-truth records, historical scenarios and archived pilot results are not modified.
5. Existing fallback candidates are not silently removed or modified.

**Rationale:**
- Under (a) alone, FULL_COPILOT cannot abstain on constraint grounds, so its abstention behaviour cannot be evaluated.
- (b) restores that ability without changing the catalogue, constraint rules, scoring or any frozen artefact.
- Keeping (a) as a second view shows how much the reported results depend on this classification choice, instead of hiding it.
- (c) would change the copilot catalogue and require a new version of it; that is not needed to get (b).

**Operational definitions, implementation plan and acceptance criteria:** `docs/full_copilot_implementation_spec.md` section 8. The fallback/substantive split defined there is a proposal awaiting review (section 8.8, Q1).

## 4. PERSONALIZED retrieval configuration conflict (D-1)

- `configs/personalized.yaml` (frozen): `use_rag: true`, `retrieval.enabled: true`.
- `docs/full_copilot_implementation_spec.md` section 6: `use_rag` false, footnoted as unresolved.
- **Options:** (a) follow the frozen YAML (PERSONALIZED includes retrieval, so FULL_COPILOT differs from it by constraints, abstention and explanation); (b) add a new `personalized_v2.yaml` without retrieval so each ladder step adds one block. The frozen YAML is not edited in either case.
- **Roadmap suggestion:** (b).
- **Resolution (2026-12-11, Stage G):** (a). The frozen YAML and the frozen experiment protocol both include retrieval, and the Stage A instruction excluded it only "unless the existing configuration design explicitly requires otherwise". Retrieval is an availability gate here, so it cannot change which candidate is chosen. Details: `docs/configuration_spec.md` section 3.

## 5. Financial-literacy adjustment sensitivity

- `src/decision/candidate_evaluator.py`: `LITERACY_EQUITY_ADJUSTMENT` = -0.07 / 0 / +0.07, added to the ideal equity share. It changes goal alignment, not feasibility, and goal alignment is the first ranking key.
- In-memory counterfactual: setting it to 0 changes 69 of 1,000 investment decisions; MODERATE falls from 39 to 2 and GROWTH from 31 to 3.
- In the frozen ground truth, 68 of 70 MODERATE/GROWTH decisions go to low- or high-literacy users.
- **Options:** (a) report it as a limitation with the counterfactual table; (b) also run the pre-declared sensitivity grid (Stage L.1) and report agreement with and without the affected scenarios; (c) add it to expert review. These can be combined. The frozen value is not changed.
- **Note:** these numbers need a committed script and saved output before they are published.

## 6. Missing savings information in debt question templates (F-7)

- About 766 of 1,000 DEBT_PRIORITIZATION questions do not state a savings figure (keyword heuristic, not hand-checked). 574 of them list `savings` in `required_information`; 192 do not, although the reference policy's constraints depend on savings.
- S003062, the one historical constraint violation, is an instance. One case does not establish cause.
- **Options:** (a) keep templates and add disclosure as an analysis covariate; (b) also run a paired savings-disclosed input variant under new run IDs; (c) create a separately versioned scenario set with corrected templates. `scenarios.json` is not edited.
- **Roadmap suggestion:** (a) and (b). Not yet approved.
