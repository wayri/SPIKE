---
name: spike-elmer-gmsh
description: >-
  Use when probing or running opt-in Gmsh 5.0.0 (legacy 4.15.2 fallback) PCB/assembly
  volume meshing or Elmer FEM steady thermal and multiphysics studies in public SPIKE.
---

# SPIKE Gmsh 5.0.0 & Elmer FEM Workflow

**Gmsh 5.0.0** (GPL-2.0-or-later standalone SDK / AGPL-3.0-or-later PyPI wheel) and **Elmer FEM** (GPL-2.0-or-later / LGPL-2.1) execute strictly as **opt-in isolated external processes** with zero static/dynamic copyleft linkage into Apache-2.0 SPIKE core.

## 1. Probe Runtimes

- Call `spike_gmsh_probe` and `spike_elmer_probe` (or `spike_engine_probe`).
- Gmsh `5.0.0` (`pdel3d`, `rtree3d`, `MSH 4.2`) is the preferred external mesher profile; `4.15.2` is the legacy fallback. Never bypass SHA-256 admission pins.

## 2. Prepare Before Solve

- **Gmsh (`spike_gmsh_mesh_pcb`)**: run `operation="gmsh-prepare-pcb"` first to obtain the canonical `expected_design_sha256` binding, then `"gmsh-mesh-pcb"` or `"gmsh-mesh-assembly"`. Geometry generation always reports `solved: false`.
- **Elmer (`spike_elmer_thermal`)**: run `operation="elmer-thermal-prepare"` (or `"elmer-multiphysics-prepare"`) to validate materials, heat sources, and boundary conditions before `"elmer-thermal-run"`.
- Pass optional `out_spike_path` to persist a verified v3 `.spike` package.

## 3. Honesty Gates

- Mesh generation never validates a solver field or establishes mesh convergence.
- Preserve `experimental` and `production_qualified: false` on all external-engine results.
