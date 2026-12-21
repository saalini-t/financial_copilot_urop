# Integrity Manifest

**Created:** 2026-12-11. SHA-256 over the exact working-tree bytes.
**Historical baseline run ID:** `baseline_pilot-20261127T165241-bc9fd07c`
**HEAD at creation:** `e2b35cd2d79ceccfce7133984ead6ae335f58a33`

| Manifest | Covers | Expected to change? |
|---|---|---|
| `historical_frozen.sha256` | Benchmark, reference policy, pilot artifacts, evaluation outputs, frozen configs | Never |
| `stage_ad_and_support.sha256` | Stage A-D code/tests/specs, pilot support code, corpus PDFs | Only through an authorized stage (record the change) |

Verify from the repository root:

```
sha256sum -c docs/paper_revision/integrity/historical_frozen.sha256
sha256sum -c docs/paper_revision/integrity/stage_ad_and_support.sha256
```

Line endings: this repository has `core.autocrlf=true`. A fresh checkout may rewrite LF files to CRLF and fail verification even though content is equal. The `Line ends` column records what was hashed.

## historical_frozen.sha256 (168 files, 16,867,391 bytes)

| Group | Files | Bytes |
|---|---|---|
| Original benchmark | 4 | 16,470,484 |
| Reference policy | 5 | 42,776 |
| Baseline definition, frozen configs, protocol | 4 | 19,562 |
| Baseline pilot raw records | 36 | 68,775 |
| Baseline pilot run artifacts | 107 | 110,915 |
| Baseline pilot evaluation outputs | 10 | 96,050 |
| Retrieval corpus v1 index | 2 | 58,829 |

### Original benchmark

| Path | Bytes | Git | Line ends | SHA-256 (first 16) |
|---|---|---|---|---|
| `data/synthetic/experiment_manifest.json` | 80,690 | tracked | CRLF | `3fb76d4914471ead` |
| `data/synthetic/ground_truth.json` | 12,705,311 | tracked | CRLF | `336d398034b374fd` |
| `data/synthetic/scenarios.json` | 2,861,721 | tracked | CRLF | `a8af39646c2f5a51` |
| `data/synthetic/users.json` | 822,762 | tracked | CRLF | `55005b8f57917b5f` |

### Reference policy

| Path | Bytes | Git | Line ends | SHA-256 (first 16) |
|---|---|---|---|---|
| `src/decision/__init__.py` | 673 | tracked | LF | `dafa37aef96a1be6` |
| `src/decision/candidate_catalogue.py` | 2,256 | tracked | LF | `f5a36983ff69bc9e` |
| `src/decision/candidate_evaluator.py` | 23,454 | tracked | LF | `cc52e42db1c581d9` |
| `src/decision/ground_truth.py` | 13,264 | tracked | LF | `60eddeedfa0e5dcf` |
| `src/decision/ranking.py` | 3,129 | tracked | LF | `691b840ba97ac32f` |

### Baseline definition, frozen configs, protocol

| Path | Bytes | Git | Line ends | SHA-256 (first 16) |
|---|---|---|---|---|
| `src/agents/baseline.py` | 8,903 | tracked | LF | `4d5352f256de0db3` |
| `configs/baseline.yaml` | 732 | tracked | LF | `2e555281f089922f` |
| `configs/personalized.yaml` | 1,161 | tracked | LF | `0c5dcafc05fcfb24` |
| `docs/experiment_protocol.md` | 8,766 | tracked | LF | `5207759425e534de` |

### Baseline pilot raw records

| Path | Bytes | Git | Line ends | SHA-256 (first 16) |
|---|---|---|---|---|
| `results/raw/baseline/.gitkeep` | 0 | tracked | none | `e3b0c44298fc1c14` |
| `results/raw/baseline/baseline__S000126__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,082 | UNTRACKED | CRLF | `7c0f8e773b55e8b3` |
| `results/raw/baseline/baseline__S000155__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,879 | UNTRACKED | CRLF | `0e1b3cd274147974` |
| `results/raw/baseline/baseline__S000165__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,007 | UNTRACKED | CRLF | `233e765c9ade1cab` |
| `results/raw/baseline/baseline__S000449__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,018 | UNTRACKED | CRLF | `f3801260bcf53ee9` |
| `results/raw/baseline/baseline__S000480__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,879 | UNTRACKED | CRLF | `fdd549d235fc9352` |
| `results/raw/baseline/baseline__S000523__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,017 | UNTRACKED | CRLF | `d24304253081e240` |
| `results/raw/baseline/baseline__S000571__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,957 | UNTRACKED | CRLF | `cad08bc1f8c56876` |
| `results/raw/baseline/baseline__S000732__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,050 | UNTRACKED | CRLF | `09cf358d890b70b3` |
| `results/raw/baseline/baseline__S001162__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,059 | UNTRACKED | CRLF | `5f9782bd9981940c` |
| `results/raw/baseline/baseline__S001272__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,997 | UNTRACKED | CRLF | `0078804bb4e4a390` |
| `results/raw/baseline/baseline__S001432__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,028 | UNTRACKED | CRLF | `74598379840ee5c1` |
| `results/raw/baseline/baseline__S001867__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,032 | UNTRACKED | CRLF | `c7a2e01491f2f677` |
| `results/raw/baseline/baseline__S002165__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,784 | UNTRACKED | CRLF | `4d50af933f976ba4` |
| `results/raw/baseline/baseline__S002794__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,895 | UNTRACKED | CRLF | `2e39df5b3b8fad37` |
| `results/raw/baseline/baseline__S002872__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,059 | UNTRACKED | CRLF | `e04bc69726e6e0d8` |
| `results/raw/baseline/baseline__S003024__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,120 | UNTRACKED | CRLF | `c2cacfda7aeb38ab` |
| `results/raw/baseline/baseline__S003062__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,962 | UNTRACKED | CRLF | `55168b2f1964d700` |
| `results/raw/baseline/baseline__S003271__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,746 | UNTRACKED | CRLF | `dcae81de3af50a9f` |
| `results/raw/baseline/baseline__S003463__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,114 | UNTRACKED | CRLF | `21d8462cf9ba1c10` |
| `results/raw/baseline/baseline__S003682__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,001 | UNTRACKED | CRLF | `58c14ab7539475b3` |
| `results/raw/baseline/baseline__S003687__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,059 | UNTRACKED | CRLF | `e7aba586c7211813` |
| `results/raw/baseline/baseline__S003773__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,122 | UNTRACKED | CRLF | `05031475a3c24c8f` |
| `results/raw/baseline/baseline__S003793__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,114 | UNTRACKED | CRLF | `4da319c9030c0959` |
| `results/raw/baseline/baseline__S003796__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,746 | UNTRACKED | CRLF | `c60536b8bda5d2ff` |
| `results/raw/baseline/baseline__S004569__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,856 | UNTRACKED | CRLF | `1bf2ae0393dd5306` |
| `results/raw/baseline/baseline__S004758__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,017 | UNTRACKED | CRLF | `28a4ae5d81e1571a` |
| `results/raw/baseline/baseline__S004814__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,940 | UNTRACKED | CRLF | `5b2fceba047136ee` |
| `results/raw/baseline/baseline__S004816__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,746 | UNTRACKED | CRLF | `0ca89cf0dffc263d` |
| `results/raw/baseline/baseline__S004821__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,090 | UNTRACKED | CRLF | `47e796ac66184fde` |
| `results/raw/baseline/baseline__S004912__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,059 | UNTRACKED | CRLF | `9a1a8e0d243b19bd` |
| `results/raw/baseline/baseline__S004928__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,887 | UNTRACKED | CRLF | `a076db0bad8c2cc9` |
| `results/raw/baseline/baseline__S004942__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,001 | UNTRACKED | CRLF | `086e1f49dfe6412a` |
| `results/raw/baseline/baseline__S004960__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,879 | UNTRACKED | CRLF | `1b4f63441c5f7b08` |
| `results/raw/baseline/baseline__S004975__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,633 | UNTRACKED | CRLF | `63e7a61966d1021c` |
| `results/raw/baseline/baseline__S004979__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,940 | UNTRACKED | CRLF | `2495a9f51fc4b94b` |

### Baseline pilot run artifacts

| Path | Bytes | Git | Line ends | SHA-256 (first 16) |
|---|---|---|---|---|
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S000126.json` | 563 | UNTRACKED | CRLF | `b8a8901b911cc014` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S000155.json` | 570 | UNTRACKED | CRLF | `8754ba06867161e7` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S000165.json` | 570 | UNTRACKED | CRLF | `a5673c97d18a8a98` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S000449.json` | 570 | UNTRACKED | CRLF | `f3100d5aa43747f0` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S000480.json` | 570 | UNTRACKED | CRLF | `57f766c96ca8e61c` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S000523.json` | 570 | UNTRACKED | CRLF | `a31cfeb417f71df6` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S000571.json` | 568 | UNTRACKED | CRLF | `d8fad5892b705dbd` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S000732.json` | 569 | UNTRACKED | CRLF | `248ac508ec9b0476` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S001162.json` | 570 | UNTRACKED | CRLF | `3791cbcaed76710d` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S001272.json` | 563 | UNTRACKED | CRLF | `e0846d2ca8f143b8` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S001432.json` | 563 | UNTRACKED | CRLF | `dcf316e1da82ec81` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S001867.json` | 570 | UNTRACKED | CRLF | `25bccdc5190114b0` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S002165.json` | 570 | UNTRACKED | CRLF | `3f9fbeb195ab1074` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S002794.json` | 570 | UNTRACKED | CRLF | `ede7341693db85f5` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S002872.json` | 570 | UNTRACKED | CRLF | `a9e4e393993f70ea` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S003024.json` | 563 | UNTRACKED | CRLF | `3627aab191fb5bb7` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S003062.json` | 563 | UNTRACKED | CRLF | `38667cdf35fa52eb` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S003271.json` | 570 | UNTRACKED | CRLF | `4f8f2c07625da69e` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S003463.json` | 570 | UNTRACKED | CRLF | `852dff6c6046a516` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S003682.json` | 570 | UNTRACKED | CRLF | `324099be6970d0e2` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S003687.json` | 570 | UNTRACKED | CRLF | `27e3dceb31b3c76a` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S003773.json` | 570 | UNTRACKED | CRLF | `789ed662c30e411a` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S003793.json` | 570 | UNTRACKED | CRLF | `1e949a68b5a58308` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S003796.json` | 570 | UNTRACKED | CRLF | `b4d5d3728b50300b` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S004569.json` | 570 | UNTRACKED | CRLF | `0ce40ee7a57b0020` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S004758.json` | 570 | UNTRACKED | CRLF | `99912274d5990a2e` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S004814.json` | 570 | UNTRACKED | CRLF | `32c5da6e65365690` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S004816.json` | 570 | UNTRACKED | CRLF | `809390a5af364c35` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S004821.json` | 563 | UNTRACKED | CRLF | `406b17f22732f4fd` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S004912.json` | 570 | UNTRACKED | CRLF | `15c23e37d5fbcc9a` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S004928.json` | 563 | UNTRACKED | CRLF | `e1ca0c636cee152d` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S004942.json` | 570 | UNTRACKED | CRLF | `e586d70365051f55` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S004960.json` | 570 | UNTRACKED | CRLF | `6516426f267724a8` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S004975.json` | 570 | UNTRACKED | CRLF | `eea18ca3be1c0e7f` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/execution_metadata/S004979.json` | 570 | UNTRACKED | CRLF | `e3866769f1430cd2` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/logs/baseline_pilot-20261127T165241-bc9fd07c.log` | 5,367 | UNTRACKED | CRLF | `da4f6daac53aaa61` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S000126__baseline_pilot-20261127T165241-bc9fd07c.json` | 478 | UNTRACKED | CRLF | `3cc10c4d9d758554` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S000155__baseline_pilot-20261127T165241-bc9fd07c.json` | 384 | UNTRACKED | CRLF | `4b3d91460dae70da` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S000165__baseline_pilot-20261127T165241-bc9fd07c.json` | 407 | UNTRACKED | CRLF | `1485ff810e496775` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S000449__baseline_pilot-20261127T165241-bc9fd07c.json` | 464 | UNTRACKED | CRLF | `2dd447c5f0a6f1fb` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S000480__baseline_pilot-20261127T165241-bc9fd07c.json` | 384 | UNTRACKED | CRLF | `fc7bdcf46642c1bc` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S000523__baseline_pilot-20261127T165241-bc9fd07c.json` | 426 | UNTRACKED | CRLF | `a2e2710a256ea576` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S000571__baseline_pilot-20261127T165241-bc9fd07c.json` | 417 | UNTRACKED | CRLF | `9de1bfe437c7481d` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S000732__baseline_pilot-20261127T165241-bc9fd07c.json` | 471 | UNTRACKED | CRLF | `e431edecd4a0a485` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S001162__baseline_pilot-20261127T165241-bc9fd07c.json` | 474 | UNTRACKED | CRLF | `cd781b2c3f3e284f` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S001272__baseline_pilot-20261127T165241-bc9fd07c.json` | 470 | UNTRACKED | CRLF | `4054888b6e4cb32f` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S001432__baseline_pilot-20261127T165241-bc9fd07c.json` | 467 | UNTRACKED | CRLF | `518dd49d653b860e` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S001867__baseline_pilot-20261127T165241-bc9fd07c.json` | 445 | UNTRACKED | CRLF | `cf393392e07f80e1` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S002165__baseline_pilot-20261127T165241-bc9fd07c.json` | 330 | UNTRACKED | CRLF | `990f876bd11551e5` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S002794__baseline_pilot-20261127T165241-bc9fd07c.json` | 404 | UNTRACKED | CRLF | `a1b9a852d29846ae` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S002872__baseline_pilot-20261127T165241-bc9fd07c.json` | 474 | UNTRACKED | CRLF | `3fc69f4bbfc7e8cc` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S003024__baseline_pilot-20261127T165241-bc9fd07c.json` | 514 | UNTRACKED | CRLF | `fc23e0bd54056686` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S003062__baseline_pilot-20261127T165241-bc9fd07c.json` | 435 | UNTRACKED | CRLF | `2e768ed8194a54ae` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S003271__baseline_pilot-20261127T165241-bc9fd07c.json` | 335 | UNTRACKED | CRLF | `0b6ab1e6d00afad0` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S003463__baseline_pilot-20261127T165241-bc9fd07c.json` | 504 | UNTRACKED | CRLF | `9641c2c4fc0fd889` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S003682__baseline_pilot-20261127T165241-bc9fd07c.json` | 438 | UNTRACKED | CRLF | `de161c53cbeb0c57` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S003687__baseline_pilot-20261127T165241-bc9fd07c.json` | 474 | UNTRACKED | CRLF | `7459368591f6c12e` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S003773__baseline_pilot-20261127T165241-bc9fd07c.json` | 483 | UNTRACKED | CRLF | `9dc3627068a15070` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S003793__baseline_pilot-20261127T165241-bc9fd07c.json` | 504 | UNTRACKED | CRLF | `838d196bf7919ae8` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S003796__baseline_pilot-20261127T165241-bc9fd07c.json` | 335 | UNTRACKED | CRLF | `43a8311fa5a9fdd0` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S004569__baseline_pilot-20261127T165241-bc9fd07c.json` | 376 | UNTRACKED | CRLF | `890128090d1d8086` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S004758__baseline_pilot-20261127T165241-bc9fd07c.json` | 426 | UNTRACKED | CRLF | `99e8f5c830d82fd0` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S004814__baseline_pilot-20261127T165241-bc9fd07c.json` | 427 | UNTRACKED | CRLF | `82d578a724dc7973` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S004816__baseline_pilot-20261127T165241-bc9fd07c.json` | 335 | UNTRACKED | CRLF | `414c48aa5d9d800b` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S004821__baseline_pilot-20261127T165241-bc9fd07c.json` | 482 | UNTRACKED | CRLF | `1ecd1afb0b047826` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S004912__baseline_pilot-20261127T165241-bc9fd07c.json` | 474 | UNTRACKED | CRLF | `9cc5845b39df8a1f` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S004928__baseline_pilot-20261127T165241-bc9fd07c.json` | 416 | UNTRACKED | CRLF | `879f582a553306e3` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S004942__baseline_pilot-20261127T165241-bc9fd07c.json` | 438 | UNTRACKED | CRLF | `692004bf70e80725` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S004960__baseline_pilot-20261127T165241-bc9fd07c.json` | 384 | UNTRACKED | CRLF | `35d168945c839494` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S004975__baseline_pilot-20261127T165241-bc9fd07c.json` | 244 | UNTRACKED | CRLF | `41e527c744fdc198` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/parsed_outputs/baseline__S004979__baseline_pilot-20261127T165241-bc9fd07c.json` | 427 | UNTRACKED | CRLF | `3fe79ed1b1cb882a` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S000126__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,082 | UNTRACKED | CRLF | `7c0f8e773b55e8b3` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S000155__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,879 | UNTRACKED | CRLF | `0e1b3cd274147974` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S000165__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,007 | UNTRACKED | CRLF | `233e765c9ade1cab` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S000449__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,018 | UNTRACKED | CRLF | `f3801260bcf53ee9` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S000480__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,879 | UNTRACKED | CRLF | `fdd549d235fc9352` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S000523__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,017 | UNTRACKED | CRLF | `d24304253081e240` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S000571__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,957 | UNTRACKED | CRLF | `cad08bc1f8c56876` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S000732__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,050 | UNTRACKED | CRLF | `09cf358d890b70b3` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S001162__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,059 | UNTRACKED | CRLF | `5f9782bd9981940c` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S001272__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,997 | UNTRACKED | CRLF | `0078804bb4e4a390` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S001432__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,028 | UNTRACKED | CRLF | `74598379840ee5c1` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S001867__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,032 | UNTRACKED | CRLF | `c7a2e01491f2f677` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S002165__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,784 | UNTRACKED | CRLF | `4d50af933f976ba4` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S002794__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,895 | UNTRACKED | CRLF | `2e39df5b3b8fad37` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S002872__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,059 | UNTRACKED | CRLF | `e04bc69726e6e0d8` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S003024__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,120 | UNTRACKED | CRLF | `c2cacfda7aeb38ab` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S003062__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,962 | UNTRACKED | CRLF | `55168b2f1964d700` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S003271__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,746 | UNTRACKED | CRLF | `dcae81de3af50a9f` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S003463__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,114 | UNTRACKED | CRLF | `21d8462cf9ba1c10` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S003682__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,001 | UNTRACKED | CRLF | `58c14ab7539475b3` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S003687__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,059 | UNTRACKED | CRLF | `e7aba586c7211813` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S003773__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,122 | UNTRACKED | CRLF | `05031475a3c24c8f` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S003793__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,114 | UNTRACKED | CRLF | `4da319c9030c0959` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S003796__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,746 | UNTRACKED | CRLF | `c60536b8bda5d2ff` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S004569__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,856 | UNTRACKED | CRLF | `1bf2ae0393dd5306` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S004758__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,017 | UNTRACKED | CRLF | `28a4ae5d81e1571a` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S004814__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,940 | UNTRACKED | CRLF | `5b2fceba047136ee` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S004816__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,746 | UNTRACKED | CRLF | `0ca89cf0dffc263d` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S004821__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,090 | UNTRACKED | CRLF | `47e796ac66184fde` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S004912__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,059 | UNTRACKED | CRLF | `9a1a8e0d243b19bd` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S004928__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,887 | UNTRACKED | CRLF | `a076db0bad8c2cc9` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S004942__baseline_pilot-20261127T165241-bc9fd07c.json` | 2,001 | UNTRACKED | CRLF | `086e1f49dfe6412a` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S004960__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,879 | UNTRACKED | CRLF | `1b4f63441c5f7b08` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S004975__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,633 | UNTRACKED | CRLF | `63e7a61966d1021c` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/raw_outputs/baseline__S004979__baseline_pilot-20261127T165241-bc9fd07c.json` | 1,940 | UNTRACKED | CRLF | `2495a9f51fc4b94b` |
| `results/experiments/baseline_pilot/baseline_pilot-20261127T165241-bc9fd07c/run_summary.json` | 1,929 | UNTRACKED | CRLF | `4f8680ccdbd3554d` |

### Baseline pilot evaluation outputs

| Path | Bytes | Git | Line ends | SHA-256 (first 16) |
|---|---|---|---|---|
| `results/evaluation/baseline_pilot/abstention_analysis.json` | 22,236 | UNTRACKED | CRLF | `de725dcd565bb83d` |
| `results/evaluation/baseline_pilot/audit_report.md` | 11,533 | UNTRACKED | CRLF | `c88784b6de2b5d4c` |
| `results/evaluation/baseline_pilot/case_study_candidates.json` | 19,249 | UNTRACKED | CRLF | `9556335d74f7b79c` |
| `results/evaluation/baseline_pilot/constraint_analysis.json` | 660 | UNTRACKED | CRLF | `b212042b33bdf113` |
| `results/evaluation/baseline_pilot/evaluation_manifest.json` | 2,940 | UNTRACKED | CRLF | `8eb8566243f07e64` |
| `results/evaluation/baseline_pilot/metrics_by_category.json` | 4,530 | UNTRACKED | CRLF | `2275568a0ece2cf4` |
| `results/evaluation/baseline_pilot/metrics_by_subset.json` | 2,894 | UNTRACKED | CRLF | `d68421736c59363b` |
| `results/evaluation/baseline_pilot/metrics_overall.json` | 853 | UNTRACKED | CRLF | `ae0d98df08486ce6` |
| `results/evaluation/baseline_pilot/scenario_validation.json` | 14,269 | UNTRACKED | CRLF | `ba74a9f114a52e2d` |
| `results/evaluation/baseline_pilot/validated_dataset.json` | 16,886 | UNTRACKED | CRLF | `55b1ba7e6de84cb7` |

### Retrieval corpus v1 index

| Path | Bytes | Git | Line ends | SHA-256 (first 16) |
|---|---|---|---|---|
| `data/external/financial_corpus/index/chunks.json` | 56,550 | ignored | CRLF | `b364d41e2af9773f` |
| `data/external/financial_corpus/index/corpus_manifest.json` | 2,279 | ignored | CRLF | `095a371ac12165df` |

## stage_ad_and_support.sha256 (65 files, 17,255,334 bytes)

| Group | Files | Bytes |
|---|---|---|
| Stage A (contracts, catalogue bridge) | 6 | 38,163 |
| Stage B (tools, scoring, constraints, ranking) | 14 | 57,049 |
| Stage C (retrieval, provenance) | 13 | 75,287 |
| Stage D (personalization) | 9 | 57,265 |
| Pilot support (protocol, prompt, runner, evaluation code) | 14 | 117,517 |
| Retrieval corpus v1 source PDFs | 9 | 16,910,053 |

### Stage A (contracts, catalogue bridge)

| Path | Bytes | Git | Line ends | SHA-256 (first 16) |
|---|---|---|---|---|
| `src/decision_engine/__init__.py` | 1,325 | UNTRACKED | LF | `8e3175805462eae3` |
| `src/decision_engine/contracts.py` | 6,585 | UNTRACKED | LF | `5bf107d21bc7f91b` |
| `src/evaluation/candidate_bridge.py` | 5,361 | UNTRACKED | LF | `181999387dcc6694` |
| `tests/test_decision_engine_contracts.py` | 7,281 | UNTRACKED | LF | `f3d0179b9bef2f81` |
| `tests/test_candidate_bridge.py` | 3,975 | UNTRACKED | LF | `3a70e1284678947b` |
| `docs/catalogue_bridge_design.md` | 13,636 | UNTRACKED | LF | `caae7fc14441e833` |

### Stage B (tools, scoring, constraints, ranking)

| Path | Bytes | Git | Line ends | SHA-256 (first 16) |
|---|---|---|---|---|
| `src/decision_engine/candidates.py` | 559 | UNTRACKED | LF | `e424a2bece248dde` |
| `src/decision_engine/scoring.py` | 14,303 | UNTRACKED | LF | `51b9f8709d8bb54f` |
| `src/decision_engine/validity.py` | 4,538 | UNTRACKED | LF | `39b0246002eae56e` |
| `src/decision_engine/hard_constraints.py` | 7,155 | UNTRACKED | LF | `8071eabac1337972` |
| `src/decision_engine/ranking.py` | 2,611 | UNTRACKED | LF | `2be38d8d67a91c7c` |
| `src/decision_engine/tools/__init__.py` | 688 | UNTRACKED | LF | `5282717564e49fe2` |
| `src/decision_engine/tools/cash_flow.py` | 601 | UNTRACKED | LF | `b010a42984118edf` |
| `src/decision_engine/tools/debt_to_income.py` | 604 | UNTRACKED | LF | `5080fc93946fe646` |
| `src/decision_engine/tools/liquidity.py` | 1,142 | UNTRACKED | LF | `7b12b70da9f887cc` |
| `src/decision_engine/tools/retirement_projection.py` | 1,756 | UNTRACKED | LF | `fd74fa184fd509f5` |
| `tests/test_decision_engine_tools.py` | 4,475 | UNTRACKED | LF | `34e662b78d8ecce6` |
| `tests/test_decision_engine_scoring.py` | 6,974 | UNTRACKED | LF | `c3556a7a10fd9b52` |
| `tests/test_decision_engine_constraints.py` | 7,223 | UNTRACKED | LF | `2a298c3215988f04` |
| `tests/test_decision_engine_ranking.py` | 4,420 | UNTRACKED | LF | `e094e33a70ec9f42` |

### Stage C (retrieval, provenance)

| Path | Bytes | Git | Line ends | SHA-256 (first 16) |
|---|---|---|---|---|
| `src/retrieval/__init__.py` | 483 | tracked | LF | `12e20366f11c8a6a` |
| `src/retrieval/adapter.py` | 7,619 | UNTRACKED | LF | `f9aabd9d543700ee` |
| `src/retrieval/evidence.py` | 4,125 | UNTRACKED | LF | `df1beeb64277b137` |
| `src/retrieval/provenance.py` | 4,186 | UNTRACKED | LF | `2309403298d53d33` |
| `src/retrieval/validation.py` | 2,370 | UNTRACKED | LF | `adeb2c6e7014b743` |
| `src/retrieval/corpus.py` | 7,106 | tracked | LF | `19f3e1f420df4cc7` |
| `src/retrieval/bm25_index.py` | 3,008 | tracked | LF | `d1397b53795c4c86` |
| `tests/test_retrieval_adapter.py` | 7,378 | UNTRACKED | LF | `7234e3b73f5b5533` |
| `tests/test_retrieval_evidence_contract.py` | 6,771 | UNTRACKED | LF | `dbec1af4dc849b85` |
| `tests/test_retrieval_independence.py` | 1,587 | UNTRACKED | LF | `df0a9707c6d6492a` |
| `tests/test_retrieval_bm25.py` | 7,728 | tracked | LF | `4883714e28123e94` |
| `tests/test_retrieval_corpus.py` | 5,875 | tracked | LF | `70c67b463c6dc0b1` |
| `docs/retrieval_integration_spec.md` | 17,051 | UNTRACKED | LF | `f91d436cb57278f6` |

### Stage D (personalization)

| Path | Bytes | Git | Line ends | SHA-256 (first 16) |
|---|---|---|---|---|
| `src/personalization/__init__.py` | 683 | tracked, modified | LF | `ccb2808eb8713fdd` |
| `src/personalization/profile.py` | 5,319 | UNTRACKED | LF | `1cb89aa8f40f00fd` |
| `src/personalization/features.py` | 5,034 | UNTRACKED | LF | `7d9673f5f6f1052b` |
| `src/personalization/context.py` | 4,672 | UNTRACKED | LF | `fe604c9dab304e4e` |
| `tests/test_personalization_profile.py` | 6,883 | UNTRACKED | LF | `482ece2f007ac413` |
| `tests/test_personalization_features.py` | 4,886 | UNTRACKED | LF | `e8059e4af0749d21` |
| `tests/test_personalization_context.py` | 6,549 | UNTRACKED | LF | `0b0b3a7e1b2d4b51` |
| `tests/test_personalization_independence.py` | 5,024 | UNTRACKED | LF | `75a16eb3546924ef` |
| `docs/personalization_integration_spec.md` | 18,215 | UNTRACKED | LF | `75e6ea26a5aea052` |

### Pilot support (protocol, prompt, runner, evaluation code)

| Path | Bytes | Git | Line ends | SHA-256 (first 16) |
|---|---|---|---|---|
| `docs/pilot_protocol.md` | 7,754 | UNTRACKED | LF | `74be476afc5f3beb` |
| `src/agents/prompts/baseline_v1.txt` | 996 | tracked | LF | `680e38ef937d2356` |
| `src/agents/_llm_client.py` | 3,301 | tracked | LF | `d623bbbb62e41fef` |
| `experiments/baseline_pilot.py` | 15,877 | UNTRACKED | LF | `a3b83d569e1beaee` |
| `experiments/evaluate_baseline_pilot.py` | 9,314 | UNTRACKED | LF | `03c2aba3fcbfdb81` |
| `src/evaluation/__init__.py` | 820 | tracked, modified | LF | `964d0f92b01dc3ba` |
| `src/evaluation/pilot_loader.py` | 5,842 | UNTRACKED | LF | `7a4c370b86bcb8c3` |
| `src/evaluation/validation.py` | 6,992 | UNTRACKED | LF | `50903dd03a5bb937` |
| `src/evaluation/decision_classifier.py` | 5,273 | UNTRACKED | LF | `9df15c632130539f` |
| `src/evaluation/metrics.py` | 12,781 | UNTRACKED | LF | `8059c08962193004` |
| `src/evaluation/abstention_analysis.py` | 8,530 | UNTRACKED | LF | `ffb39a8a68f59f05` |
| `src/evaluation/case_studies.py` | 13,166 | UNTRACKED | LF | `5708b355b1d4adf7` |
| `tests/test_baseline_pilot.py` | 8,849 | UNTRACKED | LF | `a7c3a5630c451c80` |
| `tests/test_evaluation_pilot.py` | 28,343 | UNTRACKED | LF | `a9163d8200c90b4f` |

### Retrieval corpus v1 source PDFs

| Path | Bytes | Git | Line ends | SHA-256 (first 16) |
|---|---|---|---|---|
| `data/external/financial_corpus/raw/budgeting_how_to_plan_your_budget.pdf` | 229,064 | ignored | binary | `6490815d58a3db74` |
| `data/external/financial_corpus/raw/debt_credit_score.pdf` | 1,002,974 | ignored | binary | `b1378517c77812ce` |
| `data/external/financial_corpus/raw/debt_fl_loans.pdf` | 1,617,612 | ignored | binary | `4fa4922974c134fa` |
| `data/external/financial_corpus/raw/debt_types_of_loans_and_accounts.pdf` | 1,980,730 | ignored | binary | `386dc224dfe41b59` |
| `data/external/financial_corpus/raw/emergency_savings.pdf` | 1,837,452 | ignored | binary | `db5f857ddb5bec64` |
| `data/external/financial_corpus/raw/investment_basics_of_mutual_funds.pdf` | 1,971,318 | ignored | binary | `eb7b17385d54d6d6` |
| `data/external/financial_corpus/raw/investment_investor_guide.pdf` | 3,180,989 | ignored | binary | `f1bdd3c364eb63d8` |
| `data/external/financial_corpus/raw/retirement_atal_pension_yojna.pdf` | 1,902,388 | ignored | binary | `e931bdbc392cb6be` |
| `data/external/financial_corpus/raw/retirement_retirement_planning.pdf` | 3,187,526 | ignored | binary | `68981665173cc306` |

## Recorded changes to stage_ad_and_support.sha256

Per this file's own rule ("Only through an authorized stage (record the
change)"), `historical_frozen.sha256` has never changed; the following
entries changed, through an explicitly authorized task, and are recorded
here rather than silently re-hashed.

### 2026-12-13 -- Stage I, Task 7B (D1 evaluation support for all five
configurations; information-sufficiency stratification)

Three files in the "Pilot support" group changed, as Task 7B explicitly
directed (D1 evaluation-contract closure for RAG/PERSONALIZED_LITE, and a
guard against silently scoring PERSONALIZED/FULL_COPILOT's structured
output as free text):

| Path | Old bytes / SHA-256 (first 16) | New bytes / SHA-256 (first 16) |
|---|---|---|
| `src/evaluation/decision_classifier.py` | 4,749 / `81a7beab226c331e` | 5,273 / `9df15c632130539f` |
| `src/evaluation/metrics.py` | 7,953 / `43ec9ef35dc9b5bd` | 10,966 / `5265e06c33cb867b` |
| `tests/test_evaluation_pilot.py` | 19,901 / `a1564e9f628bba28` | 26,685 / `c5d8d08e513fdf99` |

Nature of the change: `decision_classifier.py` -- docstring only, no
behavior change (clarifies the classifier already applies to any of the
three free-text configurations, not just BASELINE). `metrics.py` -- added
a `configuration` field to `ScenarioOutcome`, an explicit guard in
`score_scenario`/`score_all` rejecting PERSONALIZED/FULL_COPILOT records,
and a cross-configuration pooling guard in `overall_metrics`; no existing
field, function signature default, or historical BASELINE-pilot result
changed (verified: the 35-scenario official run reproduces the same 35
outcomes, all `configuration == "baseline"`). `test_evaluation_pilot.py`
-- 13 new tests added; all 42 pre-existing tests pass unchanged.

### 2026-12-14 -- Stage I, Task 12 (D1/D2/D4 evaluation-framework closure)

Two files in the "Pilot support" group changed, as Task 12 explicitly
directed (D1 evidence-grounding consistency and D4 abstention-metrics
support need the oracle's own narrower abstention reason and the
configuration's own self-reported one, neither previously carried on
`ScenarioOutcome`):

| Path | Old bytes / SHA-256 (first 16) | New bytes / SHA-256 (first 16) |
|---|---|---|
| `src/evaluation/metrics.py` | 10,966 / `5265e06c33cb867b` | 12,781 / `8059c08962193004` |
| `tests/test_evaluation_pilot.py` | 26,685 / `c5d8d08e513fdf99` | 28,343 / `a9163d8200c90b4f` |

Nature of the change: `metrics.py` -- added two fields to `ScenarioOutcome`
(`baseline_abstention_reason`, `ground_truth_abstention_reason`, both
verbatim reads of data `score_scenario` already had in scope, not newly
computed) and an `unsafe_recommendation` entry to `overall_metrics`'s
returned dict (D4: decisions issued where the oracle requires abstention or
the chosen candidate violates a hard constraint, both already-tracked
fields); no existing field, function signature default, or historical
BASELINE-pilot result changed (reverified: the 35-scenario official run
reproduces the same 35 outcomes). `test_evaluation_pilot.py` -- 2 new
assertions added to two pre-existing tests, plus 1 new test for
`unsafe_recommendation`; all pre-existing tests pass unchanged. Full
closure report: `docs/paper_revision/stage_i/task12_d1_d2_d4_evaluation_closure.md`.

