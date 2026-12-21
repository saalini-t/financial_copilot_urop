# Research Integrity and Claims Checklist

> **Status update (2026-12-11).** Stages E, F, F2 and G are **implemented and
> software-tested**. All five configurations are wired (`docs/configuration_spec.md`);
> only BASELINE has ever been run on benchmark scenarios (the historical pilot).
> PERSONALIZED retrieval is resolved as on. Retrieval is an availability safeguard,
> not decision grounding (in RAG it is model input, with unmeasured effect).
> Explanation faithfulness is **not empirically validated**; free-text outputs need
> a separately validated evaluation method. Software tests are not financial
> validation. Text below that predates this note is kept as the historical record.


> **Stage naming (2026-12-11):** Stage F is end-to-end integration (implemented, see `docs/end_to_end_integration_spec.md`). Explanation and explanation-faithfulness work is **Stage F2**. Stage G onward is unchanged. Retrieval is an evidence-availability check only; it does not ground the recommendation.

**Prepared:** 2026-12-11. Run this checklist at the end of every implementation/experiment stage and before submission. Each item is a yes/no gate. Any "no" blocks the corresponding claim.

## 1. Frozen historical artefacts (must never change)

| Path | Contents | Protection now | Required check |
|---|---|---|---|
| `data/synthetic/users.json`, `scenarios.json`, `ground_truth.json`, `experiment_manifest.json` | Benchmark v1.0 | Committed in git; SHA-256 in manifest | SHA-256 equals manifest (users `55005b8f…1e01`, scenarios `a8af3964…a7417`, ground truth `336d3980…a055`) |
| `src/decision/` | Reference policy | Committed | `git diff --quiet -- src/decision` |
| `src/agents/baseline.py`, `src/agents/prompts/baseline_v1.txt`, `configs/baseline.yaml`, `configs/personalized.yaml` | BASELINE definition; frozen PERSONALIZED config | Committed | `git diff --quiet` on each |
| `docs/experiment_protocol.md` | Original protocol | Committed | `git diff --quiet` |
| `docs/pilot_protocol.md` | 35 scenario IDs | **Untracked** | Checksum in the manifest below |
| `results/raw/baseline/*.json` (35) | Historical raw outputs | **Untracked** | Checksum manifest |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/` | Raw, parsed, metadata, logs | **Untracked** | Checksum manifest |
| `results/evaluation/baseline_pilot/` | Historical evaluation | **Untracked** | Checksum manifest |
| `data/external/financial_corpus/` (v1) | 5 PDFs, chunks, manifest | Gitignored | SHA-256 per PDF equals `corpus_manifest.json` |

**Action required by the user (not done in this task):** the untracked historical outputs have no version-control protection (finding F-8). Before Stage G, either commit them or write `results/frozen_artifacts.sha256` and keep a read-only copy elsewhere. A checksum snapshot of 168 frozen files was taken at the start of this audit (scratchpad, not in the repository) and re-verified at the end (see `docs/research_execution_status.md`, revision-planning entry).

## 2. New-work isolation rules

- [ ] Every new run has a new run ID (`<study>-<UTC timestamp>-<8 hex>`) and a new output root. Nothing is written under `results/raw/baseline/`, `results/experiments/baseline_pilot/` or `results/evaluation/baseline_pilot/`.
- [ ] Any benchmark variant lives under a new versioned path with its own manifest and seed.
- [ ] Any reference-policy sensitivity run uses a parameterised **copy** or an in-memory override. It writes only to `results/sensitivity/`, and the `src/decision` diff is empty afterwards.
- [ ] Corpus v2 lives under a new path. The default retrieval behaviour still reproduces the v1 fingerprint.
- [ ] Prompt changes create a new prompt file and version string. `baseline_v1.txt` is never edited.
- [ ] The comparative protocol and SAP are committed before the first non-smoke inference. Deviations are logged as amendments.
- [ ] Smoke-test outputs are excluded from every results table.

## 3. Pre/post stage verification commands

```
python -m pytest -q                                   # record pass/skip counts
git diff --stat -- src/decision src/agents/baseline.py configs/baseline.yaml configs/personalized.yaml docs/experiment_protocol.md data/synthetic
sha256sum -c results/frozen_artifacts.sha256          # once created
python -c "<verify experiment_manifest.json checksums>"   # as in experiments/baseline_pilot.py integrity gate
```

## 4. Claim gates (manuscript language)

| Claim | Allowed only if | Otherwise write |
|---|---|---|
| "implemented" | Code exists in the repository | "designed" / "specified" |
| "tested" | Tests exist and pass at the cited commit | "implemented, untested" |
| "integrated" | Called from an agent `run()` on the code path used in experiments | "implemented as a standalone component" |
| "executed" | Run on benchmark scenarios under a recorded run ID | — |
| "evaluated" | A metric was computed against a pre-declared reference | "executed, not evaluated" |
| "explainable" / "faithful" | Stage F2 validator measured on real outputs; D2 tests run | "explanations are derived from…" (design) or omit |
| "personalised" (effect) | D3 sensitivity measured | "profile-conditioned" (mechanism) |
| "retrieval is effective" | IR metrics on the relevance set | "BM25 retrieval was implemented" |
| "recommendations are supported by evidence" | Evidence-support labels | omit |
| "significant" / "improves" | A pre-specified test in the SAP, reported with an effect size and CI | "was higher in this sample (descriptive)" |
| "expert-validated" | Independent experts actually reviewed it; details reported | "expert review is planned and has not been conducted" |
| "representative of Indian households" | **Never** for this generator | "synthetic, India-context (INR) profiles; descriptively compared with AIDIS 2019" |
| "safe", "compliant", "ready for consumers" | **Never** in this paper | "not evaluated for real-world safety or regulatory compliance" |
| "correct" (decision) | **Never** for agreement with the oracle | "agrees with the benchmark reference policy" |
| "novel" / "first" | Never a universal negative | "we did not find … in our search of …" |

## 5. Known corrections to carry into the revision

- [ ] F-1: Table 2 "confidence = weighted sum 0.4/0.3/0.2/0.1" → the oracle computes no confidence. Ranking is lexicographic.
- [ ] F-2: The retirement document is a competition-style template (provenance record). The Section 7 exclusion statement is inconsistent with it.
- [ ] F-3: Copilot–oracle rule overlap disclosed wherever D1 is reported for PERSONALIZED/FULL.
- [ ] F-4: FULL_COPILOT cannot reach NO_VALID_CANDIDATE. The evaluation rule (decision D-2) is stated.
- [ ] F-5: "Suitability" is defined as a risk score that is minimised.
- [ ] F-6: Full candidate reachability reported (SPLIT_DEBT_AND_INVESTMENT 1/1,000; MAINTAIN_CURRENT_SAVINGS 6/1,000; MODERATE 39; GROWTH 31).
- [ ] F-9: The Home Credit "sanity check" was not built (dataset card); `tie_epsilon` is unused.
- [ ] Literacy adjustment: 68/70 MODERATE/GROWTH decisions go to non-medium-literacy users. Reported, not hidden.
- [ ] Reviewer-file substitution noted (the `.txt` named in the task was not found; the `.docx` comments file was used).

## 6. Historical-result protection (verbatim values)

These values appear unchanged in every revised version and are labelled historical:
run `baseline_pilot-20261127T165241-bc9fd07c`; qwen2.5:3b; 35/35 completed; 35/35 schema-valid; 7/35 decisions; 28/35 abstentions (all OTHER); classifier mapped/ambiguous/unmapped 5/1/1; D1 2/4; constraint violation 1/5 (S003062); guaranteed-abstention compliance 4/5; 125.5 s total, median 3.53 s.
Post-hoc additions (intervals; abstention TP/FP/FN/TN = 4/24/1/6) are labelled "post hoc, computed from the frozen evaluation artefacts", never merged into the historical tables without that label.

## 7. Unfavourable findings that must be preserved

- BASELINE's 80% abstention and 1/5 constraint violation.
- Any configuration's ERROR rate, unsafe decisions and false abstentions.
- FULL_COPILOT's inability to abstain on constraint grounds (unless redesigned, and then the change is versioned and reported).
- The literacy near-gating effect.
- Circularity (F-3).
- Unverified licences.
- If expert review disagrees with the oracle, the disagreement is reported.

## 8. Literature integrity

- [ ] Every reference has verified authors, exact title, year, venue and DOI/arXiv ID, recorded in `literature_log.md`.
- [ ] Each citation supports only the claim recorded in `novelty_and_literature_plan.md` §4.
- [ ] No "C" (candidate) item is cited.
- [ ] Every "?" cell in the gap matrix is resolved by reading the source.

## 9. Human participants

- [ ] Ethics/institutional determination obtained before contacting experts or annotators, if required by the institution.
- [ ] Informed consent; no collection of participants' personal financial data.
- [ ] Annotator and expert identities kept out of the repository.
