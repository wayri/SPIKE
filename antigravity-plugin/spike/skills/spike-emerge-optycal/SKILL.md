---
name: spike-emerge-optycal
description: >-
  Use when probing or invoking opt-in EMerge 3.0.10 full-wave FEM (patch antennas,
  S11, radiation, Gerber EM, SI) or Optycal 0.2.0 physical-optics scattering and
  antenna structural-interference studies.
---

# SPIKE EMerge 3.0.10 & Optycal 0.2.0 Workflow

**EMerge 3.0.10** (GPL-2.0-or-later; runtime may pull AGPL-3.0-or-later / Intel MKL) and **Optycal 0.2.0** (MIT beta) are **opt-in isolated external processes** — never bundled inside Apache-2.0 SPIKE core.

## 1. Probe Availability First

- Call `spike_emerge_probe` and `spike_optycal_probe` (or `spike_engine_probe`).
- If an engine is not installed on the host, report it honestly as unavailable; never fabricate S11 or far-field patterns.

## 2. Run Preview / Mesh / Radiation

- **EMerge (`spike_emerge_antenna`)**: start with `operation="emerge-preview"` or `"emerge-mesh-preview"` to review generated geometry/script provenance before `"emerge-mesh"`, `"emerge-radiation"`, or `"emerge-si"`.
- **Optycal (`spike_optycal_radiation`)**: start with `operation="optycal-preview"` before `"optycal-radiation"` for one-way physical-optics scattering / structural blockage (e.g., `patch_on_mast_structural_interference.spike`).
- Pass optional `out_spike_path` to bundle verified results into a v3 `.spike` archive.

## 3. Qualification Boundaries

- Optycal physical optics is a one-way bounded approximation, not an arbitrary 3D full-wave Maxwell qualification.
- Retain `experimental` and `production_qualified: false` flags on all outputs.
