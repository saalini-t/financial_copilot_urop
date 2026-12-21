# Task 16 — BASELINE Configuration Decouple (Resolving the Task 15 Blocker)

Status: **COMPLETE.** All three LLM-based production configurations
(BASELINE, RAG, PERSONALIZED_LITE) now resolve to the approved Qwen2.5:7B /
Prompt v2.2 candidate by default. Task 15's one incomplete item is now
closed. Implements **Option A**, as approved: "Create a versioned
production configuration; preserve historical `baseline.yaml`; wire the
active registry to resolve BASELINE to the new configuration."

No model inference, benchmark execution, or commit/push occurred.

---

## 1. What was implemented

### Preserved: the historical snapshot

`configs/baseline.yaml` was **not edited**. It is still byte-identical to
its `historical_frozen.sha256`-recorded hash
(`2e555281f089922f9446bc21ccb813378510415214327a59c1718c62bffeb30b`) —
`qwen2.5:3b` / `baseline-v1`. Nothing about this task touches it, and
nothing in the resolution mechanism below is capable of touching it: the
override is additive, keyed by configuration name, and the frozen file is
never read, written, or referenced by the new code path.

### New: the active production candidate

Created `configs/baseline_v2/` (a new directory, not a new file inside the
existing `configs/` root — see §4 for why), containing:

- `configs/baseline_v2/baseline.yaml` — `qwen2.5:7b-instruct` /
  `baseline-v2-2`, otherwise identical module toggles to the historical
  file (no retrieval, no tools, no personalization, no constraints, no
  candidate catalogue — the same question-only isolation).
- `configs/baseline_v2/base.yaml` — byte-identical copy of
  `configs/base.yaml` (same convention already used by `configs/prompt_v2/`,
  `configs/prompt_v2_1c/`, `configs/prompt_v2_2_run/`, and
  `configs/prompt_v2_2_mistral_run/`).

This directory is deliberately distinct from `configs/prompt_v2_2_run/`
(the archived 40-call Qwen2.5:7B dev-round evaluation, which happens to
have identical `baseline.yaml` content) — per Task 15's own instruction to
"keep draft prompt files separate from wired production prompt
definitions," the same separation now applies to configs: an archive
should not double as the live production pointer, even when their content
currently matches.

### New: the registry-level redirect

`src/agents/registry.py`:

```python
_ACTIVE_CONFIGS_DIR: dict[ConfigurationName, Path] = {
    ConfigurationName.BASELINE: CONFIGS_DIR / "baseline_v2",
}

def load_definition(configuration, configs_dir: Path = CONFIGS_DIR) -> ExperimentConfig:
    name, definition = _definition(configuration)
    if Path(configs_dir) == CONFIGS_DIR:
        configs_dir = _ACTIVE_CONFIGS_DIR.get(name, configs_dir)
    path = Path(configs_dir) / f"{name.value}.yaml"
    ...
```

Any call to `load_definition`/`execute` with the literal production
`CONFIGS_DIR` (the default, or explicitly passed) now transparently
resolves BASELINE to `configs/baseline_v2/baseline.yaml` instead of
`configs/baseline.yaml`. RAG and PERSONALIZED_LITE are unaffected — they
have no entry in `_ACTIVE_CONFIGS_DIR` because their production files
(`configs/rag.yaml`, `configs/personalized_lite.yaml`) were already
directly wired in Task 15 and are not manifest-covered.

---

## 2. Why this doesn't touch the historical pilot

Traced before implementing, not assumed:

- `experiments/baseline_pilot.py` (frozen, used only for the already-
  completed 35-scenario historical pilot) calls `src.config.load_config`
  **directly** on `configs_dir / "baseline.yaml"` — it never calls
  `registry.load_definition` or `registry.execute`. The redirect lives
  entirely inside `registry.py`, so this path is structurally unreachable
  from it, not merely untested.
- `experiments/run_experiment.py::run_scenario` (the legacy persistence
  path `baseline_pilot.py` uses) also never calls `load_definition`/
  `execute` — it dispatches straight to `definition.agent.run(...)` using
  the config object the caller already loaded. Also unreachable.
- `experiments/run_experiment.py::run_record` (the richer, researcher-
  approved path — Task 15 decision #3) **does** call `execute()`, with its
  own `configs_dir: Path = CONFIGS_DIR` default — this is exactly the path
  the redirect needs to reach, and does.

This is confirmed by a new test (§3), not just code reading.

---

## 3. Tests added/fixed

One **new** test, directly satisfying the approved requirement ("add tests
proving that historical replay and new production execution use the
correct respective configurations"):

```python
def test_historical_replay_and_active_production_resolve_to_different_baseline_configs():
    historical = load_config(CONFIGS_DIR / "baseline.yaml", base_path=CONFIGS_DIR / "base.yaml")
    assert (historical.prompt_version, historical.model_id) == ("baseline-v1", "qwen2.5:3b")
    active = load_definition(C.BASELINE, CONFIGS_DIR)
    assert (active.prompt_version, active.model_id) == ("baseline-v2-2", "qwen2.5:7b-instruct")
```

(`tests/test_prompt_versions.py`.) This directly exercises
`experiments/baseline_pilot.py`'s own loading mechanism
(`src.config.load_config` on the literal frozen file) side-by-side with the
registry's new default resolution, proving they diverge exactly as
intended — not merely asserting it from code reading.

Four **existing** tests needed adjustment, because they encoded "BASELINE's
default resolution is v1" as a universal assumption — true before this
task, intentionally false afterward for the *default* path specifically
(not for v1 itself, which still works correctly when explicitly selected):

1. `tests/test_configurations.py::test_model_configurations_keep_raw_output_and_have_no_audit_record`
   — now expects `qwen2.5:7b-instruct` uniformly across all three
   `MODEL`-parametrized configs (previously had a BASELINE carve-out
   pending this task).
2. `tests/test_configurations.py::test_baseline_through_the_registry_matches_the_historical_agent`
   — previously relied on `execute(BASELINE)`'s default resolving to v1 to
   verify the registry's dispatch glue matches the frozen agent's direct
   output byte-for-byte. Fixed by constructing an explicit v1 `configs_dir`
   (`tmp_path`, populated with byte copies of the real frozen
   `baseline.yaml`/`base.yaml`) and passing it explicitly — the invariant
   being tested (`baseline-v1` dispatches identically to `baseline.run`) is
   unchanged and still verified; only *how* v1 is reached changed.
3. `tests/test_prompt_versions.py::test_v1_is_the_default_and_v2_is_explicit`
   — same root cause; now asserts all three configurations' default
   resolution ends in `-v2-2`, with the `sent_v1 != sent_v2` check (added in
   Task 15) continuing to confirm the two `configs_dir` values genuinely
   produce different prompt text.
4. `tests/test_prompt_versions.py::test_baseline_v1_still_runs_the_historical_agent_and_v2_does_not`
   — same fix pattern as #2: builds an explicit v1 `configs_dir` via
   `tmp_path` rather than relying on `CONFIGS_DIR` to mean v1, then
   confirms `baseline.run` fires for that explicit v1 directory and not for
   the `V2` dev-round directory — the real invariant (only literal v1
   dispatches to the frozen agent) is unchanged.

One test's expectation (`test_v2_config_differs_only_in_prompt_version`,
already touched in Task 15) needed its BASELINE entry **reverted** to
`set()` in its `_EXTRA_DIFF` mapping — I had initially miscorrected it to
`{"model_id"}` during this task, then caught that this specific test reads
`configs/baseline.yaml` directly via `yaml.safe_load`, bypassing the
registry redirect entirely, so it still compares the untouched frozen v1
file against the round-1 archive exactly as it did before Task 16 — no
real change for BASELINE in this one test, documented inline.

Full suite: **1124 passed, 1 skipped** (one more than Task 15's 1123, from
the one new test). Zero regressions.

---

## 4. Why a new directory, not a bare `configs/baseline_v2.yaml` file

The user's message offered `baseline_v2.yaml` as an illustrative example.
The actual mechanism implemented differs slightly for a concrete reason:
`load_definition`'s file lookup is hardcoded to `f"{name.value}.yaml"`
(i.e., always literally `baseline.yaml`) relative to whatever `configs_dir`
it's given — it has no notion of an alternate filename within the same
directory. Every existing "alternate candidate" in this codebase
(`configs/prompt_v2/`, `configs/prompt_v2_1c/`, `configs/prompt_v2_2_run/`,
`configs/prompt_v2_2_mistral_run/`) already uses the directory-swap
convention, each containing its own `baseline.yaml`/`base.yaml` pair. This
task follows that same, already-established convention rather than adding
a second, inconsistent mechanism (per-configuration filename overrides)
alongside it — fewer moving parts, one pattern throughout the repository.

---

## 5. Integrity verification

Before this task: `git status --short | wc -l` → 123; both manifests
168/168 and 65/65 (Task 15's end state).

After this task:

```
historical_frozen.sha256:        168/168 OK
stage_ad_and_support.sha256:      65/65 OK
```

`git status --short | wc -l` → **124** — the one new line is
`configs/baseline_v2/` (a new, previously-nonexistent, untracked
directory). `src/agents/registry.py` was already untracked before this
session's edits (confirmed via `git ls-files`/`git log` — it has no commit
history at all; this repository has only one commit total, and nearly
everything in `src/`/`tests/`/`docs/` is pre-existing untracked work from
this long-running session, not something this task introduced). No
manifest-covered file was touched; no manifest was edited, regenerated, or
silently re-hashed.

---

## 6. Experimental isolation preserved

Confirmed by direct inspection of `configs/baseline_v2/baseline.yaml`,
unchanged from the historical file except `model_id` and `prompt_version`:
`use_rag: false`, `use_tools: false`, `use_personalization: false`,
`use_constraints: false`, `use_candidate_catalogue: false`,
`retrieval.enabled: false`, `tool_config.enabled: false`. Question-only
input, no profile, no retrieval, no personalization, no deterministic
tools — exactly as required.

---

## 7. Remaining state

- All three LLM-based production configurations (BASELINE, RAG,
  PERSONALIZED_LITE) now resolve to `qwen2.5:7b-instruct` + their
  respective Prompt v2.2 by default — **Task 15's completion criterion is
  now fully satisfied.**
- The historical 35-scenario pilot's artifacts, its frozen config file, and
  its manifest entry are all untouched and remain reproducible exactly as
  before.
- Labelling is unchanged from Task 15: Qwen2.5:7B/v2.2 remains recorded as
  a selected experimental candidate that achieved **6/8** on the original
  development bar, never as having passed it.
- D1–D5 applicability, the D3 threshold, the repetition policy, the
  PERSONALIZED D2 gap, and the manuscript's non-ablation disclosure are all
  unchanged from Task 15 — nothing about those was revisited here.
- No model inference, benchmark execution, repetition-variance pilot, or
  five-configuration integration pilot occurred.

**Stopping here.** Not beginning the repetition-variance pilot or any
further task without a separate review and explicit authorization.
