---
name: spike-multiboard-autolink
description: >-
  Use when discovering connector-to-connector board or harness links across a
  multi-board AssemblyIR v1 or .spike package (`multiboard_autolink`), reviewing
  matched pin/net proposals, and solving reduced multi-board PI/SI studies.
---

# SPIKE Multi-Board Auto-Link Workflow

## 1. Inspect the Multi-Board Assembly

- Inspect a multi-board `.spike` v3 package (e.g., `mezzanine_power_si.spike`, `harness_power_si.spike`) with `spike_package_inspect` or `spike_package_verify`.
- Confirm board occurrences, rigid transforms (mm), and declared connector pins.

## 2. Discover & Review Auto-Link Proposals

1. Call `spike_multiboard_autolink_discover(package_path=...)` or pass `assembly_ir` directly (optional `max_distance_mm`).
2. Review every proposed board-to-board or harness link (matched power rails, ground returns, differential pairs, bus families like CAN/SPI/I2C/UART/JTAG, and ASTM B258 AWG wire resistance estimates).
3. Never auto-accept unreviewed or ambiguous pin mappings.

## 3. Solve Reduced Multi-Board PI/SI

- Call `spike_multiboard_autolink_solve(assembly_ir=..., proposals=..., study_request=..., out_spike_path=...)` with explicit source, load, and contact resistance models.
- Reduced multi-board circuit/thermal/EM models do not establish coupled 3D full-wave assembly qualification; retain `production_qualified: false`.
