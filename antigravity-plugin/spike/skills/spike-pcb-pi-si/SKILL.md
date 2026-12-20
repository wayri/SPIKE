---
name: spike-pcb-pi-si
description: >-
  Use when running public SPIKE headless PCB Power Integrity (DC/AC/transient),
  Signal Integrity workflows, SpiDeR design validation, or Touchstone S-parameter
  checks with explicit net/source/load/termination inputs.
---

# SPIKE PCB PI & SI Workflow

## 1. Load, Validate & Discover Capabilities

1. Call `spike_capabilities`, `spike_list_solvers`, and `spike_si_workflow_catalog`.
2. Load a KiCad board (`spike_load_design`) or inspect a native `.spike` archive (`spike_package_inspect`), then run `spike_validate_design` or `spike_validate_spider`.
3. Inspect actual net names, pads, and stackup layers — never invent missing geometry or electrical parameters.

## 2. Preflight Before Solve

- **PI (`pi.dc_conduction` / `spike.routed_dc`, `implemented_approximate`)**: call `spike_preflight_analysis(design=..., spec=...)` before `spike_run_preflighted_analysis`.
- **SI (`experimental`)**: supply explicit reference geometry, frequency grid, port orientation, and terminations to `spike_run_si_workflow`. Do not substitute catalog demo defaults for real board properties.
- **Harness PI/SI/MTL**: use `spike_run_harness_pi`, `spike_run_harness_si`, or `spike_run_harness_mtl` with explicit RLGC/wire specs.

## 3. Honesty & Packaging

- Preserve `approximate`, `experimental`, and `production_qualified: false` flags.
- Use `spike_package_create` (or CLI `--out-spike <path.spike>`) to persist verified `v3` archives for desktop inspection.
