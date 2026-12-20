---
name: spike-quick-suite
description: >-
  Use when running WayriCAD Quick-Suite-parity workflows in Public SPIKE:
  Quick PI (`spike_quick_pi`), Quick Therm (`spike_quick_therm`), Quick EMerge /
  Optycal (`spike_quick_emerge`), Quick SI & Protocol Profiles (`spike_quick_si`),
  quasi-static Trace Z0 (`spike_quick_trace_z0`), and Multi-Board Auto-Link
  (`spike_quick_multiboard`).
---

# SPIKE Quick Suite Parity Workflow

Retains the complete **WayriCAD Quick Suite** capability matrix inside Public SPIKE (`Apache-2.0`, zero third-party GPL code copied). See [WAYRICAD_QUICK_SUITE_CAPABILITY_MATRIX.md](./references/WAYRICAD_QUICK_SUITE_CAPABILITY_MATRIX.md) for the full suite-by-suite mapping.

## Quick Entrypoints (CLI & MCP)

| Quick Suite | CLI Subcommand | MCP Tool | Key Modes |
| --- | --- | --- | --- |
| **Quick PI** | `quick-pi` | `spike_quick_pi` | `capabilities`, `preflight`, `dc`, `return_path`, `cap_eval`, `smps`, `pwm_electrothermal` |
| **Quick Therm** | `quick-therm` | `spike_quick_therm` | `capabilities`, `validate`, `estimate`, `assembly_links`, `elmer_probe` |
| **Quick EMerge / Optycal** | `quick-emerge` | `spike_quick_emerge` | `probe`, `preview`, `mesh`, `radiation`, `si`, `optycal_probe`, `optycal_radiation` |
| **Quick SI & Protocols** | `quick-si` | `spike_quick_si` | `catalog`, `workflow`, `harness_si`, `harness_mtl`, `protocol_profiles` (32 profiles) |
| **Trace Impedance ($Z_0$)** | `quick-trace-z0` | `spike_quick_trace_z0` | `microstrip`, `stripline`, `cpw`, `cpwg`, `coupled_stripline` (honestly rejects unsupported differential/asymmetric geometries) |
| **Multi-Board Auto-Link** | `quick-multiboard` | `spike_quick_multiboard` | `discover`, `solve` |

## Guardrails

- Quasi-static $Z_0$ estimates and protocol profile screens are engineering screening aids, never standards compliance or fabricated board measurements.
- Always preserve `approximate`, `experimental`, `quasi_static_estimate`, `unsupported`, and `production_qualified: false`.
