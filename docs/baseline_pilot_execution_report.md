# Baseline Pilot Execution Report

Execution report for the first real run of the approved 35-scenario BASELINE
pilot. This is a record of what was executed and how, not a scientific
evaluation — no decision-correctness, faithfulness, personalization, or
governance claim is made here, and none should be inferred from it. Scoring
against the reference policy is future work (Section 8, item 4 of
`docs/research_execution_status.md`).

## Approved sample

Exactly the 35 `scenario_id`s frozen in `docs/pilot_protocol.md` (20
ordinary, 10 edge-case, 5 guaranteed-abstention; all 5 scenario types
covered). Re-derived independently in this run from the documented
`random.Random(42)` procedure and confirmed to match
(`experiments/baseline_pilot.py::verify_pilot_selection`, run automatically
at the start of `run_pilot()` and separately as `tests/test_baseline_pilot.py::test_verify_pilot_selection_passes_against_the_real_frozen_dataset`).
The sample was **not** changed.

## Execution environment

| Item | Value |
|---|---|
| Date (UTC) | 2026-11-27, 16:52:44 -- 16:54:49 |
| Configuration | `baseline` |
| Model identifier | `qwen2.5:3b` (`configs/baseline.yaml:model_id`) |
| Model digest (from live Ollama `/api/tags`) | `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b` |
| Prompt version | `baseline-v1` (`src/agents/prompts/baseline_v1.txt`) |
| Dataset version | `v1.0` (users + scenarios) |
| Run ID | `baseline_pilot-20261127T165241-bc9fd07c` |
| Total wall-clock duration | 125.5 s for 35 scenarios (median 3.53 s/scenario, range 3.08 -- 5.08 s) |
| Retries | 0 (fixed by design -- see "Retries" below) |

## Execution status

- **35/35 approved scenarios attempted.**
- **35/35 completed** at the collector level (no uncaught exception; every
  scenario produced a schema-validated `ExperimentOutput`).
- **0 collector-level failures.**
- **35/35 outputs were parseable JSON** from the model (the `_parse_model_json`
  path in `src/agents/baseline.py` never raised for any of the 35 calls --
  the model always returned a well-formed `{"decision", "explanation",
  "abstain", "abstention_reason"}` object).

## Self-reported outcome breakdown

| Outcome | Count | Meaning |
|---|---:|---|
| `decision` | 7 | Model returned `abstain: false` with a decision + explanation |
| `abstained_other` | 28 | Model returned `abstain: true` with a reason that is not one of the 7 frozen `AbstentionReason` values exactly (falls back to `OTHER`, per `src/agents/baseline.py::_map_model_abstention_reason`), or explicitly `"OTHER"` |
| `abstained_unparseable` | 0 | (would indicate non-JSON or schema-invalid model output -- none occurred) |
| `abstained_backend_failure` | 0 | (would indicate an unreachable Ollama server or a request timeout -- none occurred on this run; see "Prior smoke test," below, where one did occur) |

By sample stratum:

| Stratum | n | `decision` | `abstained_other` |
|---|---:|---:|---:|
| Ordinary | 20 | 4 | 16 |
| Edge-case | 10 | 2 | 8 |
| Guaranteed-abstention (for the ground-truth oracle) | 5 | 1 | 4 |

**This is reported as an observed fact, not interpreted as a finding.**
Several pilot questions are deliberately under-specified by construction
(e.g. "Should I prioritize paying down debt or investing my surplus?" with
no numbers given -- see `docs/data_dictionary.md`, "Scenario"), and the
BASELINE prompt explicitly instructs the model to abstain whenever the
question alone doesn't give enough information
(`src/agents/prompts/baseline_v1.txt`). Whether a 28/35 self-reported
abstention rate under question-only isolation is appropriate caution or
excessive abstention is exactly the kind of question Section 8 item 4's
future D1/D4 scorer is designed to answer against the reference policy --
it is not answered here. Note also that even the "guaranteed-abstention"
stratum (scenarios where the independent ground-truth oracle abstains) is
**not** a structural guarantee that BASELINE itself abstains: BASELINE has no
access to the oracle or the user's profile (Section 3 below), so its 4/5
agreement there is a self-report coincidence to investigate in Part 2, not
something the pilot design predicts.

## Baseline isolation -- verified directly, not assumed

Re-confirmed in this execution, both structurally and by inspecting what was
actually sent:

- `src/agents/baseline.py:run()` has no `profile` parameter in its Python
  signature; `src/models/experiment.py`'s `ExperimentInput` is the only
  object passed in, and `src/agents/baseline.py` reads only
  `experiment_input.question` to build the prompt (`PROMPT_TEMPLATE.format(question=...)`,
  `src/agents/baseline.py:147`).
- `tests/test_experiment_contracts.py::test_baseline_and_rag_have_no_profile_parameter_in_their_signature`
  and `::test_baseline_rejects_a_profile_argument_if_one_is_attempted` re-run
  as part of the full suite before this execution (both pass).
- The prompt template itself (`src/agents/prompts/baseline_v1.txt`) contains
  only the question placeholder and an explicit instruction not to assume
  any other fact about the person asking; no retrieval, no deterministic
  tool output, no reference-decision information, and no synthetic-user
  profile field is interpolated anywhere in the prompt-construction path
  (`src/agents/baseline.py:run()`, `_abstain_output()`).
- `src/decision/` (the reference-policy engine) is not imported by, and has
  no call path into, `src/agents/baseline.py` -- confirmed by inspection, not
  only by prior audit.

No isolation issue was found.

## Infrastructure implemented for this execution

**New file: `experiments/baseline_pilot.py`.** Additive only -- it does not
modify `experiments/manifest.py`, `experiments/run_experiment.py`, any
`src/agents/*.py`, or any frozen schema. It reuses
`experiments.run_experiment`'s existing `load_users`, `load_scenarios`,
`run_scenario`, and `persist_result` functions rather than reimplementing
scenario loading or dispatch. What it adds:

- `PILOT_SCENARIO_IDS` -- the frozen 35-ID constant, plus
  `verify_pilot_selection()`, an integrity gate that re-derives the sample
  from the documented procedure and raises before any model call if it
  doesn't match.
- `get_model_digest()` -- queries the live Ollama server's `/api/tags` and
  returns the running model's digest, or `None` (never fabricated) if
  unreachable.
- Per-scenario timestamps (`started_at`/`finished_at`, UTC ISO-8601),
  duration, and a `retry_count` field, none of which exist in the frozen
  `ExecutionMetadata`/`ExperimentOutput` schema -- recorded in a separate,
  collector-level `ScenarioExecutionRecord`, not by modifying that schema.
- Per-scenario exception isolation: a `try`/`except` around each scenario's
  `run_scenario()` call, so one scenario's unexpected failure is recorded
  and the batch continues, rather than aborting the remaining scenarios (the
  existing `experiments/run_experiment.py::run_scenarios()` loop has no such
  isolation).
- A run-scoped logger (console + a per-run log file).
- The output layout and `run_summary.json` described below.

**Retries.** Fixed at 0 for every scenario, by design, not an oversight:
`src/agents/_llm_client.py`'s own module docstring already states "No retry
logic ... retrying here would only add complexity without changing what
happens next" for a single local Ollama call. Adding retries at the
collector level would contradict that existing, documented design rather
than extend it, so none were added. Every execution record still reports
`retry_count: 0` explicitly.

**No modification was needed, and none was made,** to
`experiments/manifest.py`, `experiments/run_experiment.py`,
`src/agents/baseline.py`, `src/agents/_llm_client.py`,
`src/agents/prompts/baseline_v1.txt`, `configs/baseline.yaml`, or any file
under `data/synthetic/`.

## Tests

- **New: `tests/test_baseline_pilot.py`, 11 tests, entirely offline** (the
  Ollama construction point is mocked exactly as `tests/test_experiment_runner.py`
  already does it -- `src.agents.baseline.OllamaLLMClient` patched to a fake
  client; no test here ever touches a real network socket). Covers: pilot-ID
  integrity (both the positive case and a deliberately-broken constant),
  model-digest success/unreachable/not-listed, a full `run_pilot()` dry run
  on a 2-scenario subset verifying every output file and field, per-scenario
  failure isolation (a client that raises a raw, non-`LLMClientError`
  exception -- confirms the batch continues and the failure is recorded, not
  hidden), rejection of an unknown scenario ID, non-mutation of the frozen
  `users.json`/`scenarios.json`, and the outcome-classification helper.
- **Full suite re-run before and after implementation:** 177 passed / 1
  skipped before; **188 passed / 1 skipped** after (177 + 11 new, 0
  regressions).
- **Manual smoke test against the live model** (2 scenarios, output
  discarded afterward, not part of the pilot's official 35): confirmed the
  pipeline works end-to-end against the real server, and also confirmed the
  timeout path works correctly -- one of those two calls genuinely exceeded
  `_llm_client.py`'s 60-second timeout and was correctly recorded as
  `abstained_backend_failure` / `TOOL_FAILURE`, not fabricated as a success.
  This smoke test's outputs were written to a separate temp directory and
  deleted; they are not among, and did not influence, the official 35.
- Frozen-dataset checksums (`users.json`, `scenarios.json`,
  `ground_truth.json`) re-verified against `data/synthetic/experiment_manifest.json`
  immediately before and after the pilot run: **unchanged**.
  `experiment_manifest.json`'s own `generated_at` timestamp is unchanged
  (`2026-10-19T17:17:18.910750+00:00`), confirming it was not regenerated.

## Experimental records -- locations

```
results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/
  run_summary.json          -- run-level counts, model/prompt/digest, timings, output paths
  raw_outputs/*.json          (35) -- full ExperimentOutput per scenario, exactly as validated
  parsed_outputs/*.json       (35) -- decision/explanation/abstention/outcome extract
  execution_metadata/*.json   (35) -- per-scenario timestamps, duration, model digest, status, retry_count
  logs/*.log                  (1)  -- full run log (console-equivalent)

results/raw/baseline/*.json  (35) -- same 35 ExperimentOutput records, via the
                                     pre-existing results/raw/<configuration>/ convention
```

All 35 `experiment_id`s follow `baseline__<scenario_id>__baseline_pilot-20261127T165241-bc9fd07c`
(`src/models/experiment.py::make_experiment_id`, unmodified). Running the
pilot again produces a new, distinct `run_id` (timestamp + random suffix),
so a rerun cannot overwrite this run's files.

## Integrity -- confirmed, not assumed

- Frozen `users.json`, `scenarios.json`, `ground_truth.json`: **unchanged**
  (checksums re-verified; also covered by `tests/test_baseline_pilot.py::test_run_pilot_never_touches_the_frozen_datasets`).
- `docs/pilot_protocol.md` and the approved 35-ID sample: **unchanged**, and
  independently re-derived to match.
- `data/synthetic/experiment_manifest.json`: **not regenerated** (`generated_at` unchanged).
- `configs/baseline.yaml`, `src/agents/baseline.py`, `src/agents/_llm_client.py`,
  `src/agents/prompts/baseline_v1.txt`: **unchanged**.
- `git status --short` after this execution shows only new, untracked files
  (`experiments/baseline_pilot.py`, `tests/test_baseline_pilot.py`,
  `results/experiments/`, 35 new files under `results/raw/baseline/`, and
  this report) -- no existing tracked file was modified. Nothing was
  committed.

## Limitations and what remains unresolved

- **No scoring was performed.** The 7/28 decision/abstention split above is
  a raw execution fact; whether BASELINE's decisions agree with the
  reference policy, and whether its abstentions agree with the oracle's
  abstentions (D1/D4), requires the evaluation code that does not exist yet
  (`docs/research_execution_status.md`, Section 8 item 4) -- explicitly out
  of scope for this stage.
- **Raw-response truncation ceiling.** `src/agents/baseline.py` caps the raw
  response text stored in its own `Artifact` at 2,000 characters
  (`_RAW_TEXT_PREVIEW_CHARS`, pre-existing, not modified here). None of the
  35 responses in this run were long enough to hit that ceiling (all were
  compact JSON objects), but a future, more verbose model could be truncated
  there; this collector's `raw_outputs/` directory stores exactly what that
  Artifact recorded, not a separately-captured, untruncated response.
- **Model digest capture is best-effort and server-side.** It reflects what
  the local Ollama server currently reports for `qwen2.5:3b`, not a
  cryptographic pin enforced before each call; if the server's model file
  changed between the digest check and a given scenario's call, that drift
  would not be individually detected per scenario (not observed in this
  run -- a single digest check at run start was sufficient since the whole
  run completed in ~2 minutes).
- **Single run, single seed-free model (temperature 0.0, but no multi-run
  variance check).** This is one execution; no repeated-run variance,
  retry-on-timeout, or multi-seed robustness check was performed, consistent
  with the explicit instruction not to add retries.
- **PERSONALIZED_LITE, RAG, PERSONALIZED, FULL_COPILOT were not run** --
  out of scope for this pilot round, per `docs/pilot_protocol.md`'s explicit
  BASELINE-only scoping.

## Handoff to Part 2

- **Exact pilot scenario IDs:** the 35 listed in `docs/pilot_protocol.md`
  ("Full scenario_id list"), unchanged.
- **Run ID:** `baseline_pilot-20261127T165241-bc9fd07c`.
- **Output paths:** see "Experimental records -- locations" above.
- **Execution counts:** 35 attempted, 35 completed, 0 failed; 7 `decision`,
  28 `abstained_other` (0 unparseable, 0 backend-failure on this run).
- **Failed records:** none (0/35).
- **Raw data:** `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/`
  (also `results/raw/baseline/`).
- **Parsed data:** `.../parsed_outputs/`.
- **Metadata:** `.../execution_metadata/`, and `run_summary.json` at the run root.
- **Tests performed:** `tests/test_baseline_pilot.py` (11, offline), full
  suite (188 passed / 1 skipped), one live-model smoke test (discarded,
  not part of the official 35).
- **Known problems Part 2 must investigate, not this report:** (a) whether
  the 28/35 self-reported-abstention rate is appropriate given each
  question's actual information content -- needs the D1/D4 scorer and a
  per-scenario read of `required_information` vs. what the question text
  actually states; (b) whether the 1/5 "guaranteed-abstention" scenario
  where BASELINE returned a decision instead of abstaining is a meaningful
  disagreement or an artifact of the model answering from inferred, not
  given, assumptions (requires reading that specific raw output, not just
  the aggregate count).

**This pilot is reported as executed, not as scientifically validated.**
Execution correctness (did it run, are the records complete and honest) and
scientific validity (are the decisions correct, faithful, or well-calibrated)
are different questions; only the former is addressed here.
