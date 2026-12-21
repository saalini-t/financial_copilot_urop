# Task 15 — Production Configuration Wiring for the Five-Configuration Financial Copilot

Status: **COMPLETE WITH ONE BLOCKED ITEM REQUIRING A RESEARCHER DECISION.**
RAG and PERSONALIZED_LITE are wired as approved. BASELINE is **not** wired,
because doing so would violate an integrity manifest with a documented
"Never" change policy and zero prior amendment precedent in this project —
discovered during this task, not before it. See §12 for the decision needed.

No model inference, benchmark execution, repetition-variance pilot, or
commit/push occurred. All work is config, test, and documentation changes.

---

## 1. Researcher decisions implemented

| # | Decision | Status |
|---|----------|--------|
| 1 | Model/prompt candidate: Qwen2.5:7B + Prompt v2.2, disclosed as 6/8 (failed the original 8/8 bar) | Implemented — labelled `DEVELOPMENT_EVALUATION_FAILED` wherever referenced (§4) |
| 2 | Production configuration wiring: proceed | Implemented for RAG, PERSONALIZED_LITE. **Blocked for BASELINE** (§3, §12) |
| 3 | Persistence path: richer `run_record`/`build_record` | Verified already the default path; no runner change needed (§6) |
| 4 | Repetition policy: unresolved, pilot required first | Untouched — no repetition-policy code or config changed |
| 5 | D3 suitability threshold: retain 0.5 | Untouched — not touched by this task |
| 6 | PERSONALIZED D2 gap: scope separately | Untouched — not implemented here |
| 7 | Manuscript: disclose non-ablation comparison | Implemented — one sentence added (§8) |
| 8 | Expert review: parallel with/after benchmark | Untouched — no action required by this task |

---

## 2. Model identity and verified digest

```
$ ollama show qwen2.5:7b-instruct
  architecture        qwen2
  parameters          7.6B
  quantization        Q4_K_M
  context length       32768
  digest              845dbda0ea48...
```

Digest prefix matches the task's expected `845dbda0ea48` exactly. No
download, pull, or substitution occurred — the model was already installed
from the Task 11/14 evaluation rounds. `src/agents/_runtime.py`'s
`NUM_CTX = 8192` is unaffected: 32768 ≥ 8192, so no runtime-constant change
was needed or made.

---

## 3. Prompt source and wired hashes

All three approved v2.2 drafts (`configs/prompt_v2_2/*.txt`) and all three
already-wired production files (`src/agents/prompts/*_v2_2.txt`) were
re-hashed and compared byte-for-byte against the task's stated values.

| Prompt | Draft hash (with banner) | Matches task | Wired hash (banner stripped) | Matches task |
|---|---|---|---|---|
| BASELINE | `0cebcd14...057c1464` | ✓ | `9ca243b3...fb236` | ✓ |
| RAG | `95515dac...3dde4bb9` | ✓ | `036b1d98...cccf` | ✓ |
| PERSONALIZED_LITE | `de479e26...4c39b2c430` | ✓ | `067b3d46...9d9f46` | ✓ |

`diff <(tail -n +4 draft) wired` exits 0 for all three pairs — the wired
files differ from the approved drafts by exactly the banner lines, nothing
else. `src/agents/_prompts.py` already registers `"baseline-v2-2"`,
`"rag-v2-2"`, `"personalized-lite-v2-2"` (wired in an earlier session step,
before Task 11 began) — no change needed there. v2.1c files and hashes are
untouched; `configs/prompt_v2_2/`, `configs/prompt_v2_2_run/`,
`configs/prompt_v2_2_mistral_run/` (the 40-call dev-round archives) are
untouched.

No discrepancy was found. Nothing needed to be "silently repaired."

---

## 4. Production configuration changes

### RAG (`configs/rag.yaml`) — wired

```diff
- prompt_version: "rag-v1"
+ prompt_version: "rag-v2-2"
- model_id: "qwen2.5:3b"
+ model_id: "qwen2.5:7b-instruct"
```

`modules.use_rag: true`, `retrieval.enabled: true, top_k: 5` left untouched
— confirmed via dry-load (`load_definition`) that retrieval stays enabled
and the profile is still not exposed (RAG has no `takes_profile`).

### PERSONALIZED_LITE (`configs/personalized_lite.yaml`) — wired

```diff
- prompt_version: "personalized-lite-v1"
+ prompt_version: "personalized-lite-v2-2"
- model_id: "qwen2.5:3b"
+ model_id: "qwen2.5:7b-instruct"
```

`modules.use_personalization: true`, `retrieval.enabled: false` left
untouched — confirmed via dry-load that profile context is still supplied
and retrieval stays disabled.

### BASELINE (`configs/baseline.yaml`) — **not wired, reverted**

`configs/baseline.yaml` was edited identically to the two configs above,
then **reverted via `git checkout -- configs/baseline.yaml`** after
discovering a blocking integrity conflict (§12). Its content, and its
hash (`2e555281f089...bffeb30b`), are byte-identical to the pre-task state
and to `docs/paper_revision/integrity/historical_frozen.sha256`'s recorded
value. **This is the one piece of the task's completion criterion not
satisfied, and it is not satisfied on purpose, pending your decision.**

Labelling, per the researcher's own instruction: Qwen2.5:7B + Prompt v2.2
is recorded everywhere in this repository as a **selected experimental
candidate whose prompt-development evaluation achieved 6/8**, never as
having passed the original 8/8 acceptance criterion.

---

## 5. Five-configuration behavior verification

- **PERSONALIZED, FULL_COPILOT**: `src/agents/registry.py::DEFINITIONS`
  confirms `uses_model=False` for both, unchanged by this task. `configs/
  personalized.yaml` and `configs/full_copilot.yaml` both inherit
  `model_id` from `configs/base.yaml` (`"mock-llm"`) and never override it
  — confirmed by reading both files; neither was edited. Their existing
  tests pass unchanged (full suite, §9).
- **BASELINE**: `registry.py::execute()` dispatches
  `_execute_baseline` only when `prompt_version == "baseline-v1"`, else
  `_execute_baseline_revised` (the shared model-call path RAG and
  PERSONALIZED_LITE use). Since BASELINE's production config is reverted
  to `baseline-v1`, it continues to run through the frozen, untouched
  `src/agents/baseline.py` agent exactly as before this task.
- **RAG**: now resolves to Qwen2.5:7B / `rag-v2-2`, still retrieves via
  `retrieval.enabled: true`, still never receives the user profile.
- **PERSONALIZED_LITE**: now resolves to Qwen2.5:7B / `personalized-
  lite-v2-2`, still receives the profile (`takes_profile=True` in the
  registry definition, unchanged), still does no retrieval.
- No automatic fallback to Qwen2.5:3B exists anywhere in `registry.py` or
  `_runtime.py` — confirmed by reading both; none was added.

---

## 6. Persistence contract

Decision #3 requires no new runner code. `experiments/run_experiment.py`'s
own CLI (`main()` → `run_scenarios` → `run_record` → `build_record` →
`persist_record`) is already the default execution path and was already
confirmed (Task 13) to persist `retrieval`, `model_call`, and (after Task
13's one-line fix) `grounding` from the real `ExecutionResult`. Only
`experiments/baseline_pilot.py` — frozen, untouched, used solely for the
already-completed 35-scenario historical pilot — uses the legacy
`run_scenario`/`persist_result` path, which itself contains an explicit
guard (`raise ValueError` if BASELINE's `prompt_version != "baseline-v1"`)
that fails loud rather than silently mis-describing a non-v1 BASELINE run.
Nothing was changed in either file for this task.

The richer path's compatibility with the now-wired RAG/PERSONALIZED_LITE
configs is structural, not config-dependent: `build_record` reads fields
off the real `ExecutionResult` regardless of which `model_id`/
`prompt_version` string produced it. This was exercised indirectly by the
full test suite (§9), which includes `tests/test_experiment_persistence_
closure.py`'s fixture-based round-trip tests — unaffected by, and not
updated for, this task, since persistence behavior does not depend on
prompt or model identity.

---

## 7. Evaluation compatibility

- **D1**: unaffected by this task; the wired configs' outputs still route
  through the same decision/grounding evaluators built in Task 12/13.
  Direction-level recommendation/evidence-contradiction detection remains
  unimplemented, as before.
- **D2**: structured audit-based faithfulness remains scoped to
  PERSONALIZED/FULL_COPILOT (unchanged, deterministic, untouched by this
  task). Free-text faithfulness (`free_text_faithfulness.py`, Task 12)
  remains available for BASELINE/RAG/PERSONALIZED_LITE regardless of which
  model or prompt version produced the text. The PERSONALIZED D2 coverage
  gap identified in Task 14B remains open and unimplemented, as instructed.
- **D3**: threshold unchanged at 0.5; not touched.
- **D4**: `abstention_metrics.py` (Task 12) is config-agnostic — it reads
  `DecisionStatus`/`ExecutionResult` shapes, not model identity, so it
  remains applicable to all five configurations without modification.
- **D5**: remains not implemented. No claim to the contrary is made here.

No metric definition, threshold, or evaluator code was changed by this task.

---

## 8. Manuscript clarification

Added one sentence to `paper/draft/sections/12_limitations.tex`, in the
existing "Lack of completed comparative configurations" paragraph (the
paragraph Task 14 identified as the natural home, since both
`09_evaluation.tex` and `12_limitations.tex` previously lacked this
disclosure entirely):

> When they are, the five-configuration comparison will not be a clean,
> isolated-feature ablation: the configurations differ from one another in
> multiple dimensions at once, including model usage, profile access,
> retrieval, tool access, constraint enforcement, and explanation
> mechanism, so a difference between two configurations cannot be
> attributed to a single factor in isolation.

No other sentence in the manuscript was changed. No benchmark results were
added. `paper/` is an untracked directory in this working tree (pre-
existing); it is not covered by either integrity manifest (confirmed by
grep).

---

## 9. Test results

Two genuine test regressions surfaced from legitimately wiring RAG and
PERSONALIZED_LITE (not from the reverted BASELINE edit, and not defects in
the wiring itself — both were old tests encoding assumptions that the
approved wiring intentionally changes). Both are in `tests/
test_configurations.py` and `tests/test_prompt_versions.py`, neither of
which is manifest-covered.

**`tests/test_configurations.py`** (2 fixes):
1. `test_lite_leaves_an_unsupplied_collection_out_of_the_prompt` checked a
   `'"loans"' not in model.prompts[0]` substring — broke because Prompt
   v2.2's own approved few-shot examples legitimately contain the text
   `"loans": []` (the E7 correction from the earlier prompt-review step).
   Fixed by checking the actual production-code provenance field
   (`result.output.artifacts[0].provenance["profile_fields_in_prompt"]`)
   instead of a whole-prompt substring search.
2. `test_model_configurations_keep_raw_output_and_have_no_audit_record`
   asserted a single hardcoded `model_identifier == "qwen2.5:3b"` across
   all three `MODEL`-parametrized configs — broke for RAG/PERSONALIZED_LITE
   once wired. Fixed with a per-configuration
   `_MODEL_CONFIG_IDENTIFIER` mapping, with a comment explaining BASELINE's
   different value is the manifest-conflict deferral, not an oversight.

**`tests/test_prompt_versions.py`** (2 fixes, same root cause — these tests
predate Task 15 entirely and encode "production defaults to v1" as a
universal assumption, which the approved wiring makes false for two of
three configs):
1. `test_v1_is_the_default_and_v2_is_explicit` asserted production's
   prompt_version always ends in `-v1` and that the "v1" prompt text never
   contains `"How to answer:"` — both false for RAG/PERSONALIZED_LITE now
   that production uses v2.2 (which legitimately contains that phrase).
   Fixed with a per-configuration expected-suffix mapping and scoping the
   `"How to answer:"` presence/absence check to BASELINE only (the one
   configuration where the original comparison still holds); a generic
   `sent_v1 != sent_v2` check preserves the core intent (the two configs_dir
   produce genuinely different prompt text) for all three.
2. `test_v2_config_differs_only_in_prompt_version` asserted production and
   the archived first-round `configs/prompt_v2/` directory differ only in
   `prompt_version` — now also differs in `model_id` for RAG/
   PERSONALIZED_LITE, since production moved to Qwen2.5:7B while the
   archived round-1 directory stays pinned to the `qwen2.5:3b` it was
   actually tested against (by design — it is a dev-round record, not kept
   in lockstep with production). Fixed with a per-configuration
   `_EXTRA_DIFF` set, documented with the same rationale.

The archived `configs/prompt_v2/` directory itself was **not** edited —
only the test's expectation of it, since re-pinning an archived dev-round
config to match current production would blur its own historical record,
which is out of this task's scope.

Full suite, before any of this task's changes: baseline state (1112 passed,
per Task 12/13). After wiring, before test fixes: **17 failed, 1106
passed, 1 skipped**. After reverting `configs/baseline.yaml` only: **7
failed, 1116 passed, 1 skipped** (all BASELINE-attributable failures
resolved automatically; the remaining 7 were exclusively RAG/
PERSONALIZED_LITE, listed above). After both sets of test fixes:

```
1123 passed, 1 skipped in 36.04s
```

Zero new regressions. Unit tests confirm wiring correctness and existing
behavior preservation only — they are not empirical model-performance
validation, and none of this ran any real inference.

---

## 10. Manifest verification

Before this task: `git status --short | wc -l` → 123 (pre-existing,
matches every prior window this session); `historical_frozen.sha256`
168/168; `stage_ad_and_support.sha256` 65/65.

During this task: a brief edit-then-revert of `configs/baseline.yaml`
(§12) — confirmed restored to its exact original byte content and hash
(`2e555281f089922f9446bc21ccb813378510415214327a59c1718c62bffeb30b`) via
`git checkout -- configs/baseline.yaml`, then both manifests reverified
clean immediately after.

After this task, final verification (`sha256sum -c` on both manifest
files directly, not a reimplementation):

```
historical_frozen.sha256:        168/168 OK
stage_ad_and_support.sha256:      65/65 OK
```

`git status --short | wc -l` → **123** — unchanged. No manifest-covered
file was altered; no manifest was edited, regenerated, or silently
re-hashed; no dated-changelog entry was needed because no manifest-covered
file's content changed (unlike Task 7B/Task 12, which did legitimately
amend `stage_ad_and_support.sha256`-covered files and followed that
process — not applicable here).

---

## 11. Files modified

- `configs/rag.yaml` — wired to Qwen2.5:7B / `rag-v2-2` (modified, tracked)
- `configs/personalized_lite.yaml` — wired to Qwen2.5:7B /
  `personalized-lite-v2-2` (modified, untracked/new file)
- `configs/baseline.yaml` — edited, then reverted to original (net: **no
  change**, confirmed by hash)
- `tests/test_configurations.py` — 2 fixes (untracked file, pre-existing
  from an earlier session step)
- `tests/test_prompt_versions.py` — 2 fixes (untracked file, pre-existing)
- `paper/draft/sections/12_limitations.tex` — 1 sentence added (untracked
  directory, pre-existing)
- `docs/paper_revision/stage_i/task15_production_configuration_wiring.md`
  — this report (new file)

No other file was touched. All 123 pre-existing working-tree modifications
from prior session work are preserved untouched.

---

## 12. Blocking finding requiring a researcher decision: BASELINE vs. `historical_frozen.sha256`

`configs/baseline.yaml` is one of the 168 files covered by
`docs/paper_revision/integrity/historical_frozen.sha256`. `MANIFEST.md`
(lines 9, 342-347) states this manifest's change policy as **"Never"** and
explicitly documents that, unlike the living `stage_ad_and_support.sha256`
(which has an established amend-and-document precedent from Task 7B and
Task 12), `historical_frozen.sha256` has never been amended by any task,
under any authorization, in this project's history.

This was not anticipated by Task 15's own text, which instructs wiring all
three LLM configurations including BASELINE, while separately instructing
not to "alter the frozen historical BASELINE pilot or its original
execution artifacts." I distinguished two separate things before acting:

- **The already-executed historical pilot artifacts** (raw outputs,
  `execution_metadata/*.json`, `run_summary.json`) are self-describing —
  confirmed by reading a real artifact
  (`results/experiments/baseline_pilot/.../execution_metadata/S000126.json`),
  which records its own `model_identifier: "qwen2.5:3b"`, `model_digest`,
  and `prompt_version: "baseline-v1"` per scenario, independent of
  whatever the live `configs/baseline.yaml` says in the future. **These
  are safe regardless of how `configs/baseline.yaml` is resolved.**
- **The live `configs/baseline.yaml` file itself** is, independently, one
  of the 168 files whose exact byte content is pinned by
  `historical_frozen.sha256` as part of the historical pilot's own
  provenance record. Wiring it to Qwen2.5:7B/v2.2 would change its hash
  and break this manifest for the first time ever in the project.

I judged this was not mine to resolve unilaterally in either direction —
neither "wire it anyway and leave a manifest violation unflagged" nor
"revert it and quietly drop BASELINE from the task's scope without
surfacing why." I reverted the edit (restoring the clean, documented
state) and completed everything else the task permits, so this is the one
concrete decision blocking full completion.

**Resolution options, none acted on:**

1. **Decouple**: split `configs/baseline.yaml`'s role — move the exact
   historical-pilot snapshot of this file into a separate,
   explicitly-named frozen artifact (e.g.
   `results/experiments/baseline_pilot/.../configs/baseline.yaml` or a
   dedicated frozen copy), update `historical_frozen.sha256` to point at
   that copy instead of the live production config, and then wire the
   live `configs/baseline.yaml` freely. This preserves the manifest's
   "Never" guarantee for the actual historical snapshot while unblocking
   production. Requires one documented manifest amendment (changing *what
   path* is tracked, not relaxing the policy).
2. **Explicit authorization to amend `historical_frozen.sha256` directly**
   for this one file, accepting that this would be the first exception to
   a policy this project's own documentation currently states has never
   had one. Simpler, but establishes a new precedent that should be a
   deliberate, explicit choice, not an incidental side effect of Task 15.
3. **Leave BASELINE unwired**, documented as a known, intentional
   asymmetry (BASELINE stays on `qwen2.5:3b`/`baseline-v1` while RAG and
   PERSONALIZED_LITE move to the selected candidate), pending a dedicated
   follow-up task if and when BASELINE needs to join the main comparative
   benchmark. This is the option already in effect in the repository right
   now, by default, since nothing was acted on without approval.

I have not chosen among these on your behalf. Please tell me which to
implement, or if you want a different approach.

---

## 13. Remaining limitations

- BASELINE is not wired to Qwen2.5:7B/v2.2 (§12) — the one incomplete item
  against this task's own completion criterion, held open pending your
  decision.
- The repetition-variance pilot, five-configuration integration pilot, and
  main benchmark remain unexecuted, per the task's explicit prohibition.
- D5 remains unimplemented; the PERSONALIZED D2 coverage gap remains open;
  direction-level evidence-contradiction detection remains unimplemented —
  all pre-existing, all untouched by this task.
- No model inference or benchmark execution of any kind occurred during
  this task. All verification was static (hash/digest comparison, config
  dry-loads via `load_definition`, code tracing) or via the existing
  fixture-based test suite (`FakeModel`/`FakeRetriever`, no live Ollama
  calls).

**Stopping here, per the task's instruction.** Not beginning the
repetition-variance pilot or Task 16 without separate review and
authorization.
