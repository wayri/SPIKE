---
name: spike-elmer-gmsh
description: >-
  Use when probing or running opt-in Gmsh 5.0.0 (legacy 4.15.2 fallback) PCB/assembly
  volume meshing or Elmer FEM steady thermal and multiphysics studies in public SPIKE.
---

# SPIKE Gmsh 5.0.0 & Elmer FEM Workflow

**Gmsh 5.0.0** (GPL-2.0-or-later standalone SDK / AGPL-3.0-or-later PyPI wheel) and **Elmer FEM** (GPL-2.0-or-later / LGPL-2.1) execute strictly as **opt-in isolated external processes** with zero static/dynamic copyleft linkage into Apache-2.0 SPIKE core.

## 1. Runtime Discovery & Probe

- Call `spike_gmsh_probe` and `spike_elmer_probe` (or `spike_engine_probe`).
- Discovery priority: registered engine path -> explicit env vars (`SPIKE_GMSH_HOME`, `SPIKE_ELMER_HOME`) -> `<repo>/runtime/external/` -> `SPIKE_EXTERNAL_SOLVERS_ROOT` -> Windows fallback `D:\external-solvers\{ElmerFEM,gmsh-5.0.0}` -> `PATH`.
- Elmer discovery reports co-located `ElmerGrid(.exe)` alongside `ElmerSolver(.exe)` and preserves `opt_in_required: true`, `model_status: "experimental"`, and `production_qualified: false`.
- Gmsh `5.0.0` (`pdel3d`, `rtree3d`, `MSH 4.2`) is preferred; `4.15.2` is the legacy fallback. Never bypass SHA-256 admission pins.

## 2. Gmsh 5.0.0 CLI & MCP Workflows

- **CLI**: `spike gmsh --action {probe, prepare-pcb, mesh-pcb, mesh-step, mesh-assembly} --input <json|step> [--order 1|2] [--algo delaunay|hxt|pdel3d] [--export-msh <path>]`
  - Supports P1 TET4 (`--order 1`) and P2 TET10 (`--order 2`), `delaunay` / `hxt` / `pdel3d`, boundary-layer options, and `.msh` export.
- **MCP**:
  - `spike_gmsh_mesh_pcb` (`gmsh-prepare-pcb`, `gmsh-mesh-pcb`, `gmsh-mesh-assembly`)
  - `spike_gmsh_mesh_step` (routes to `gmsh-mesh-step` with bounded `< 1 MiB` result summary; reports `status: "unsupported"` if not yet registered in `spike.gmsh-suite`)
- Geometry generation always reports `solved: false`.

## 3. Elmer FEM CLI & MCP Workflows (11 Physics Modes)

- **CLI**: `spike elmer --action {probe, list-physics, thermal-prepare, thermal-run, multiphysics-prepare, multiphysics-run} --input <json>` (legacy `spike thermal-elmer` alias remains intact).
- **MCP**:
  - `spike_elmer_thermal` (backward-compatible thermal & multiphysics wrapper)
  - `spike_elmer_multiphysics` (`elmer-list-physics`, `elmer-multiphysics-prepare`, `elmer-multiphysics-run`)
- **11 catalog modes** (dynamically checked against `SUPPORTED_PHYSICS` in `spike.elmer-suite`): `thermal`, `transient_thermal`, `elasticity`, `modal`, `thermoelastic`, `electrothermal`, `electrostatics`, `magnetostatics`, `eddy_current`, `navier_stokes_cht`, `acoustics`.
- Run actions require explicit `opt_in: true` and `expected_executable_sha256` pinning. Pass optional `out_spike_path` to persist a verified v3 `.spike` package.

## 4. Honesty Gates

- Mesh generation never validates a solver field or establishes mesh convergence.
- Keep all MCP `CallToolResult` payloads strictly under **1 MiB**.
- Preserve `experimental` and `production_qualified: false` on all external-engine results.
