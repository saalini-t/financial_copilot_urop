# Task 23 — Final Benchmark Execution Readiness Audit

Read-only. No model inference, no benchmark/pilot execution, no dataset,
oracle, prompt, configuration or historical-artifact modification, no
`git add`/commit/push/reset/checkout. All commands run this task were
read-only filesystem/shell inspections (`ollama list`, `nvidia-smi`, `df`,
`git status`, `sha256sum -c`, Python file reads) — no `ollama run`/generate
call and no experiment script invocation occurred.

## 1. Executive verdict: **NOT READY**

One material blocker (§3 below) requires new code before the main
five-configuration, 5,000-scenario benchmark can be executed as a single
controlled run. It is a scope gap, not a correctness defect: everything
that exists is correctly built and tested: there is simply no script yet
that *is* the main benchmark driver. Per this task's own restriction, that
gap is documented here, not implemented.

Two further findings are non-blocking but must be disclosed in the
benchmark report regardless of outcome (§4, §7.6).

## 2. Audit methodology

Static inspection only: read source files and their tests, re-ran existing
read-only verification commands (hash checks, `git status`, `ollama list`,
hardware queries), and cross-referenced current code against Tasks
14/17/20/21/22's frozen decisions. No pipeline, pilot or experiment script
was executed. No dry run was performed. Where a claim rests on prior tasks'
own executed results (e.g., Task 17's 180-call pilot) rather than something
re-verified this task, that is stated explicitly.

## 3. Findings by audit area

### 3.1 Five-configuration execution path — PARTIALLY READY (the blocker)

Inspected: `src/agents/registry.py` (`DEFINITIONS`, `load_definition`,
`execute`), `experiments/run_experiment.py` (`run_record`, `run_scenarios`,
`persist_record`, `main`), `src/pipeline/copilot.py` (`run_pipeline`,
FULL_COPILOT/PERSONALIZED), `src/agents/_llm_agent.py` (`call_model`,
`RecordingClient`, `classify`).

Per-configuration dispatch is correct and version-pinned (re-verified
against Task 20's wiring table, unchanged):
- BASELINE/RAG/PERSONALIZED_LITE: `uses_model=True`, dispatch to
  `qwen2.5:7b-instruct` via `BoundedOllamaClient`, prompt versions
  `baseline-v2-2`/`rag-v2-2`/`personalized-lite-v2-2`.
- PERSONALIZED/FULL_COPILOT: `uses_model=False`, dispatch to
  `src/pipeline/copilot.py`'s deterministic `run_pipeline`, no model call.
- `load_definition` refuses to execute any configuration whose YAML
  disagrees with `DEFINITIONS` (module toggles, `retrieval.enabled`,
  `tool_config.enabled`, prompt version, `model_id`, `temperature == 0.0`)
  — a configuration cannot silently run with the wrong settings.

**The blocker:** `experiments/run_experiment.py --scenario-id` requires one
or more explicit scenario IDs and its own docstring states "There is no
flag to run all 5000 in this phase." No script in the repository loops
over all 5,000 scenario IDs × 5 configurations. The only existing
batch-style scripts are `experiments/baseline_pilot.py` (the frozen,
historical 35-scenario v1 BASELINE pilot — a different, legacy
`ExperimentOutput`-only persistence path, not reusable for the new
`run_record`/`build_record` path) and `experiments/repetition_pilot.py`
(Task 17's 20-scenario, 3-configuration pilot, hard-coded to that sample).
**There is currently no runnable driver for the main benchmark.** Writing
one is in scope for a future implementation task, not for this read-only
audit, and is not something this report may do under its own restrictions.

Confirmed by direct inspection, not inference: `results/raw/rag/`,
`results/raw/personalized/` and `results/raw/full_copilot/` are empty (0
JSON files each); `results/raw/baseline/` holds exactly 35 files, which are
the frozen, legacy `baseline_pilot-20261127T165241-...` historical v1
pilot records (`record_schema: null`, confirming the old schema, not
`run-record-1`), already covered by `historical_frozen.sha256`. **RAG,
PERSONALIZED and FULL_COPILOT have never been executed against the real,
frozen 5,000-scenario dataset through the current persistence path at any
scale** — only through unit/integration tests using small fixture
datasets under `tmp_path` (see §3.3).

### 3.2 Frozen input isolation — READY

`experiments/run_experiment.py:load_users`/`load_scenarios` read only
`data/synthetic/{users,scenarios}.json` (the frozen 5,000/1,000-record
files; re-confirmed this task: 5000 scenarios, 1000 users). There is no
alternate "dev" or "pilot" dataset path reachable from the default
arguments — `DEFAULT_USERS_PATH`/`DEFAULT_SCENARIOS_PATH` are the only
defaults, and every pilot script this task inspected (`repetition_pilot.py`)
points at the same two files, merely subsetting `scenario_ids`, never
substituting a different dataset.

`src/models/experiment.py:build_experiment_input` copies out exactly
`user_id, scenario_id, scenario_type, question, relevant_user_attributes,
required_information` from a `Scenario` and holds no reference back to the
source object (confirmed by test
`test_running_every_configuration_leaves_the_frozen_datasets_byte_identical`
in `tests/test_experiment_runner.py`, covering all 5 configurations). No
`ground_truth.json` field, oracle decision, or evaluation-only label is
part of `ExperimentInput` or reachable from it — the oracle is architecturally
decoupled from model/pipeline input, matching Task 6's circularity audit.
`run_scenarios` raises `ValueError` rather than silently skipping an unknown
scenario ID, so a malformed ID list cannot be absorbed unnoticed.

### 3.3 Output persistence and auditability — READY (code); UNEXERCISED AT SCALE

`build_record` (`experiments/run_experiment.py:138-176`) persists, per
call: `run_id`, `experiment_id`, `configuration`/`configuration_version`,
the response-schema version+hash (model-based configs only), the full
input and its SHA-256, `status`, structured `error` (stage/category/detail)
when failed, `raw_model_output`, `parsed_output`, the full
`experiment_output`, `evidence_role`, `retrieval`, `grounding`,
`audit_record_ref`/`audit_record`, `explanation_claims`,
`execution_metadata` (model id, prompt version, dataset/seed versions),
`model_call` (prompt + prompt hash + backend metadata), and
`duration_seconds`. This is the richer path Task 15 selected over the
legacy `ExperimentOutput`-only path, and Task 13 specifically closed the
gap that previously dropped retrieval/grounding/model-call fields. Nothing
here is fabricated when absent: a deterministic configuration's `model_call`
is `None`, not a placeholder.

Coverage is verified only at the unit/integration-test level
(`tests/test_experiment_runner.py`, e.g.
`test_personalized_and_full_copilot_results_carry_the_correct_profile_provenance`,
`test_execution_metadata_is_complete_for_every_configuration`), which
exercises all 5 configurations through this exact persistence path —
correctly, but against small fixture data under `tmp_path`, never against
`results/raw/` or the real dataset. Software correctness of the schema is
established; auditability *at the scale and on the data the main benchmark
will actually use* is not yet demonstrated, because the benchmark has
never run (consistent with §3.1).

### 3.4 Failure recovery and resumability — NOT READY, follows directly from §3.1

Inspected: `persist_record` (`experiments/run_experiment.py:203-209`),
`call_model`/`RecordingClient` (`src/agents/_llm_agent.py`),
`run_pipeline`'s exception handling (`src/pipeline/copilot.py:249-250`).

- **Per-scenario failures do not crash a run.** A model backend error
  (timeout, connection failure, malformed response) is caught in
  `call_model`/`classify` and recorded as a `DecisionStatus.ERROR` record,
  not raised. `run_pipeline` wraps its entire body in `except Exception` and
  returns an ERROR-status audit record. A single bad scenario cannot abort
  an in-progress loop.
- **No resumability exists for a crashed *process*.** `persist_record`
  opens its output file with mode `"x"` (exclusive create) and raises
  `FileExistsError` if a record for that `(configuration, experiment_id)`
  already exists — by design, "never overwrites" (its own docstring).
  There is no code anywhere that catches this to mean "already done, skip
  it." If the whole process is killed (OOM, power loss, Ctrl-C) partway
  through a would-be 25,000-call run and is simply restarted with the same
  `run_id`, it will raise on the very first scenario that already
  completed — it does not resume. Resuming currently requires a human to
  diff `results/raw/<config>/*.json` against the full scenario-ID list and
  pass only the remainder to `--scenario-id` (or an equivalent one-off
  script) — a manual, undocumented procedure, not a tested capability of
  the codebase today.
- **No retry policy.** Confirmed in `experiments/baseline_pilot.py`'s own
  docstring and `retry_policy` field: "fixed at 0 by design." A transient
  Ollama failure is recorded as a permanent ERROR for that call, not
  retried. This is a disclosed design decision carried over from the
  historical pilot, not a new gap — consistent with that document, not a
  blocker, but it means transient failures inflate the ERROR count unless
  a human-run retry pass is added deliberately, outside this codebase's
  current tooling.
- **Partial vs. complete cannot be distinguished by the codebase itself.**
  Nothing computes "expected 25,000 records, found N, therefore M
  remaining" — that accounting would have to live in the still-missing
  driver script (§3.1).

### 3.5 Resource and runtime feasibility — CONDITIONALLY READY, estimates only

Hardware actually queried this task (not from memory or prior reports):

| Resource | Measured value | Source |
|---|---|---|
| GPU | NVIDIA GeForce RTX 3050 Laptop, 6144 MiB VRAM, 0 MiB in use at time of check | `nvidia-smi --query-gpu` |
| System RAM | 16,478,072 KB total (~15.7 GB); 2,863,824 KB free (~2.7 GB) at time of check | `Get-CimInstance Win32_OperatingSystem` |
| Disk | 475 GB total, 32 GB free (94% used) on `C:` | `df -h` |
| Model | `qwen2.5:7b-instruct`, digest `845dbda0ea48`, 4.7 GB on disk | `ollama list` |

Free RAM (~2.7 GB) at the moment of this check is low relative to a 7B
model's typical working-set needs; this is an instantaneous reading, not a
guarantee of what will be free when a benchmark actually starts, and is
reported as a snapshot, not a verdict. It is worth re-checking immediately
before any authorized run.

**Output storage is not a concern.** Measured against Task 17's actual 180
pilot records (BASELINE/RAG/PERSONALIZED_LITE only): ~3.2 MB / 180 records
≈ 18 KB/record average. Scaling to the full 25,000-record main benchmark
(5 configs × 5,000 scenarios) gives a rough estimate of ≈450 MB, well
within the 32 GB free — labeled an estimate because it extrapolates from
three LLM-based configurations' record sizes only; PERSONALIZED and
FULL_COPILOT records carry additional audit-record/tool-trace/constraint
fields and have never been persisted at scale to measure directly (§3.1),
so their true per-record size is not yet known and could push the total
estimate up without materially threatening the 32 GB headroom.

**Runtime: no new measurement was taken** (none was authorized — this
audit performed no inference). Per this task's own restriction against
presenting the carried-forward figure as measured: Task 19/20's "~30+
hours" remains what it always was — a rough extrapolation from the Task 17
180-call sample, not a benchmark-scale measurement, and still not an
authorization to run it.

### 3.6 Statistical protocol implementation — READY (toolkit); UNWIRED (analysis)

Inspected `src/evaluation/statistics.py` (459 lines) and
`tests/test_statistics.py` against Task 22's frozen protocol.

All required methods exist, are implemented as specified, and are unit
tested:
- `wilson_interval`/`proportion_ci` — Wilson 95% CI for any proportion
  (D1 rates, D4, D5's now-required CI per Task 22 decision 2).
- `clopper_pearson_interval` — the documented sensitivity check.
- `mcnemar_exact` — exact McNemar on discordant pairs (P1/P2, and the
  stratified reuse Task 22 decision 3 calls for).
- `discordant_pair_odds_ratio` — paired effect size, disclosed
  limitation: no CI (unchanged from Task 14/21's record).
- `paired_risk_difference_bootstrap`, `paired_wilcoxon`,
  `paired_bootstrap_mean_difference`, `bootstrap_metric_over_scenarios` —
  all take an explicit `seed` and default to `n_resamples=10_000`,
  matching Task 22's stratified-analysis and composite-metric requirements
  exactly.
- `cochrans_q` — multi-configuration precursor to pairwise McNemar.
- `holm_correction` — step-down Holm procedure; its own docstring names
  "the confirmatory family" as its intended scope; unit-tested for correct
  step-down behavior (including the out-of-order and single-hypothesis
  edge cases).

**Grep-verified this task:** `holm_correction` is called *nowhere* outside
`tests/test_statistics.py`. No analysis/reporting script in the repository
currently applies it — or any of the other methods above — to real P1/P2/P3
comparisons computed from benchmark results, because no such results exist
yet (§3.1). The statistical *toolkit* is complete, correct, and tested in
isolation; the *analysis pipeline* that will consume 25,000 persisted
records and emit the P1–P3 confirmatory table with Holm-corrected p-values
does not yet exist as runnable code. This is a smaller, downstream gap of
the same kind as §3.1 — expected, since there is nothing yet to analyze —
and is noted here so it is not mistaken for "the stats are wired and
waiting," which they are not.

No mismatch was found between the frozen protocol and the toolkit's actual
behavior. Category-wise descriptive-only treatment, D5's new Wilson CI,
and the stratified analysis reusing primary test-selection rules (Task 22
decisions 1–3) require no new statistics functions — `wilson_interval`,
`mcnemar_exact` and `bootstrap_metric_over_scenarios` already cover them;
only the not-yet-written analysis script needs to call them correctly.

### 3.7 Integrity and repository state — READY

Re-verified fresh this task (not reused from a prior report's numbers):

```
historical_frozen.sha256:        168/168 OK
stage_ad_and_support.sha256:      65/65 OK
git status --short | wc -l  →     129   (unchanged throughout this task)
```

Approved/wired prompt hashes (recomputed from the files
`src/agents/registry.py` actually loads): `baseline_v2_2.txt` →
`9ca243b324e3…`, `rag_v2_2.txt` → `036b1d985eb6…`,
`personalized_lite_v2_2.txt` → `067b3d464004…` — all unchanged from
Task 15/20/21/22's record. Frozen dataset sizes re-confirmed: 5,000
scenarios, 1,000 users. No file was staged, committed, pushed, reset or
checked out.

## 4. Non-blocking disclosure items (must appear in the benchmark report regardless of outcome)

1. RAG, PERSONALIZED and FULL_COPILOT have zero execution history against
   the real frozen dataset (§3.1, §3.3). Their only empirical evidence to
   date is Task 17's pilot (RAG only, 20 scenarios, 3 reps) and unit/
   integration tests on fixture data. PERSONALIZED and FULL_COPILOT have
   *no* empirical evidence at any scale yet — not even a pilot.
2. The compute/runtime estimate is not a measurement (§3.5) and must keep
   its non-authoritative caveat verbatim wherever cited, per Task 20/21/22.
3. Qwen2.5:7B/Prompt v2.2 remains disclosed as a 6/8 development-round
   result, not an 8/8 pass (unchanged from Task 11 onward).

## 5. Blockers table

| # | Blocker | Area | Severity | Required action |
|---|---|---|---|---|
| 1 | No script exists that runs all 5 configurations over all 5,000 scenarios | §3.1 | **Critical — blocks benchmark execution** | Implement a main-benchmark driver (new code, separate authorization) |
| 2 | No resume/skip-existing logic; a crashed run cannot restart without manual ID-diffing | §3.4 | **Critical — blocks safe unattended execution of blocker 1's driver** | Add existing-record detection to the new driver before any multi-hour run is attempted |
| 3 | No retry policy for transient model-backend failures | §3.4 | Medium (disclosed design choice, not a new defect) | Decide whether a human-run retry pass is needed after the main run; document either way |
| 4 | Free RAM measured low (~2.7 GB) at check time | §3.5 | Low–Medium (snapshot, not a guarantee) | Re-check immediately before any authorized run |
| 5 | No analysis script wires `statistics.py` to real benchmark output | §3.6 | Medium (expected at this stage, but still unbuilt) | Implement the P1–P3/secondary analysis pipeline before results can be reported, likely alongside blocker 1 |

## 6. Confirmation: no inference or benchmark execution occurred

No `ollama run`/`generate` call, no invocation of `run_experiment.py`,
`repetition_pilot.py`, `baseline_pilot.py`, `prompt_dev_round.py`, or any
other experiment script occurred during this audit. Every command run was
read-only (file reads, `grep`/`find`, `git status`, `sha256sum -c`,
`ollama list`, `nvidia-smi`, `df -h`, a Windows RAM query, and small
read-only Python snippets that only opened and parsed existing JSON files).

## 7. Confirmation: no frozen artifacts were modified

Both integrity manifests verify clean (168/168, 65/65) before and after
this audit. `git status --short | wc -l` stayed at 129 throughout. No file
was created, edited, staged, committed, pushed, reset or checked out by
this task — this report is the only new file, and it was written after
all verification commands completed.

## 8. Final statement on benchmark authorization

**Benchmark authorization should not yet be considered**, not because any
approved decision, metric, or statistical method is wrong or incomplete,
but because the executable path to run it does not exist (blockers 1–2).
Everything upstream of execution — the frozen protocol, the statistical
toolkit, the five configurations' definitions, the dataset, the oracle,
the integrity manifests, the approved prompts — is genuinely ready. What
remains is an implementation task (a benchmark driver with resume
support, plus the downstream analysis pipeline), not a further round of
researcher decisions. Once that driver exists and is itself tested (ideally
on a small resumability drill — kill it mid-run, restart, confirm no
duplicate or lost record — before the real 25,000-call run), a fresh,
narrow readiness check of just that new code would be the appropriate
next step, followed by separate, explicit benchmark-execution
authorization as every prior task has required.

**The main 5,000-scenario benchmark remains NOT AUTHORIZED.**
