# SPIKE Verification & Validation

This document records reproducible local verification runs and indexes SPIKE's existing solver-status and numerical-evidence corpus.

> **Qualification boundary:** Passing unit, analytical, and conservation tests provides **code and numerical-method verification evidence** only. It does **not** constitute independent physical measurement correlation, datasheet qualification, or production sign-off (`production_qualified: false`).

## Reproducible Local Verification Harness

Run the analytical thermal, PI validation-evidence, and hybrid DC terminal conservation suites from a source checkout:

```powershell
$env:PYTHONPATH = "python"
pytest tests/python/test_thermal_validation.py tests/python/test_pi_validation_evidence.py tests/python/test_hybrid_dc_terminal_validation.py -v --tb=short
```

### Recorded Execution (`v0.5.7`, commit `1977cf60`)

- **Environment:** Windows x64, `Python 3.14.2`, `pytest 9.0.3`
- **Result:** **14 passed, 11 subtests passed** in `15.44 s`

| Test suite | Checks covered | Outcome |
| --- | --- | --- |
| `tests/python/test_thermal_validation.py` | Electrothermal fixed-point exact reference & explicit residual; layered conduction with contact resistance & energy conservation; 3-level mesh-convergence refinement gate | **3 / 3 passed** |
| `tests/python/test_pi_validation_evidence.py` | Digest-bound profile evidence loading; fail-closed rejection on tampered digests, missing classes, or unsafe URIs | **2 / 2 passed** |
| `tests/python/test_hybrid_dc_terminal_validation.py` | Area-weighted voltage power conjugacy; conductor current invariance to absolute source offset; signed solved drop & KCL current balance; explicit return differentials; pad-area subdivision conservation; fail-closed missing/ambiguous anchors & zone boundary cell ownership | **9 / 9 passed** (`11` subtests) |

## Existing Validation & Evidence Corpus

SPIKE maintains detailed solver-level evidence, benchmarks, and explicit failure/limitation records across `docs/`:

| Document / Directory | Scope |
| --- | --- |
| [docs/SOLVER_STATUS.md](docs/SOLVER_STATUS.md) | Authoritative per-solver implementation status, known limits, and open gates |
| [docs/NUMERICAL_METHOD_EVIDENCE.md](docs/NUMERICAL_METHOD_EVIDENCE.md) | Numerical formulations, discretization contracts, and verification criteria |
| [docs/CORRELATION_EVIDENCE.md](docs/CORRELATION_EVIDENCE.md) | Reference correlation boundaries and evidence requirements |
| [docs/PI_FINITE_CONTACT_BENCHMARK.md](docs/PI_FINITE_CONTACT_BENCHMARK.md) | Finite-contact DC analytical benchmark ladder (`PI01-S02A`) |
| [docs/ODB_HARNESS_VALIDATION.md](docs/ODB_HARNESS_VALIDATION.md) | ODB++ import and harness model validation records |
| [docs/ANALYSIS_GALLERY.md](docs/ANALYSIS_GALLERY.md) | Reproducible scripts, hashes, units, and limits for the 8 README analysis figures |
| [docs/validation/](docs/validation/) | Dated verification records, retained solver JSONs, and benchmark baselines (PI, SI, thermal, electrothermal, CHT, SPICE) |
| [examples/packages/](examples/packages/) | Six manifest-verified `.spike` v3 benchmark archives (mezzanine PI/SI, harness, Balanis 2.45 GHz patch, patch-on-mast, USB-PD buck, ESP32 airflow/thermal) |
