# SPIKE Roadmap

This document tracks open optimization, qualification, and research work that is **not** part of the current stable desktop or CLI/MCP surface. For the authoritative status of implemented solvers, see [docs/SOLVER_STATUS.md](docs/SOLVER_STATUS.md).

## Active Engineering Tracks

1. **Dense Multi-Layer Filled-GND-Plane Scaling (10–12+ Layers)**
   - Current filled-region cell aggregation (`filled_cell_regions.py`), spatial-indexed active-edge clipping, and coalesced track-endpoint splits verify on ZSWatch and ESP32-ETH-IND reference boards.
   - Very dense 10–12 layer planes (`67k+` polygon points) remain an active performance and memory optimization target.

2. **Full-Board Finite-Contact DC/AC/SI Qualification (`PI01-S02`)**
   - Offline analytical finite-contact (`PI01-S02A`), rectangular land transition, and annular contact references pass scoped unit and refinement checks.
   - General source-backed board contact compilation, full-volume current-density mapping, and full EBrake/Marble DC/AC/SI acceptance remain open.

3. **Human Numerical & Firmware Review**
   - Release `v0.5.7` is an experimental engineering preview (`production_qualified: false`).
   - Independent domain-expert numerical review, hardware correlation against measured boards, and firmware/safety qualification remain pending.

## Research & Experimental Solver Tracks

- **3D Enclosure CHT & Airflow:** Rectilinear inertial laminar CHT v2 and tetrahedral CAD Stokes/energy prototypes are isolated research APIs. Engineering turbulence (RANS), rotating fans/propellers, arbitrary CAD aerodynamics, and general enclosure qualification are unsupported.
- **RLGC Coupled Lines:** Resistive source/load termination checks exist for symmetric coupled pairs; reactive/ideal endpoints, causal/transient coupling, and full-board SI qualification remain open.
- **External Engine Adapters:** Maintaining clean subprocess admission, SHA-256 verification, and schema contracts for separately user-installed external engines (**Gmsh 5.0.0 / 4.15.2**, **Elmer FEM**, **EMerge 3.0.10**, **Optycal 0.2.0**, **ngspice**, **OpenFOAM**, **FreeCAD**) without bundling copyleft or proprietary runtimes.
