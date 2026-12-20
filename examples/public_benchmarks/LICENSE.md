# License & Provenance — SPIKE Public Benchmarks Pack

Copyright (c) 2026 wayri and SPIKE contributors.

All original KiCad PCB layouts, CAD STEP geometries, analytical reference JSON files,
and Python automation scripts in this directory are licensed under the
**Apache License, Version 2.0** (`SPDX-License-Identifier: Apache-2.0`).

## Scholarly & Open-Formula Provenance
1. `balanis_245ghz_inset_patch/`: Clean-room implementation of standard rectangular
   inset-fed microstrip patch antenna design equations from:
   - C. A. Balanis, *Antenna Theory: Analysis and Design*, 4th ed., Wiley, 2016, Ch. 14
     (Sec. 14.2, Eqs. 14-1 to 14-7, 14-20a).
   - D. M. Pozar, *Microwave Engineering*, 4th ed., Wiley, 2012, Ch. 3 & Ch. 14.
2. `patch_on_mast_structural_interference/`: Clean-room 3D STEP conductive mast/plate
   reflector generated via Gmsh 5.0.0 OpenCASCADE API, paired with analytical image-theory
   bounds from:
   - C. A. Balanis, *Antenna Theory: Analysis and Design*, 4th ed., Ch. 4 & Ch. 15.
   - R. F. Harrington, *Time-Harmonic Electromagnetic Fields*, IEEE Press, 2001.
3. `opensource_usb_pd_buck_pcb/`: Clean-room 20 V -> 5 V / 5 A synchronous buck power-delivery
   and USB differential-pair KiCad PCB fixture authored directly for SPIKE PI/SI/Thermal
   validation, complementing the existing MIT/CERN-OHL `examples/esp32/` board in SPIKE.

## External Optional Engines (Separate Processes, Not Redistributed Here)
- **Gmsh 5.0.0** (AGPL-3.0-or-later) — CAD/PCB tetrahedral meshing
- **Elmer FEM 26.2** (GPL-2.0-or-later) — 3D FEM thermal / multiphysics
- **EMerge 3.0.10** (GPL-2.0-or-later; depends on AGPL-3.0-or-later Gmsh/SPARTA) — 3D FEM RF/EM
- **Optycal 0.2.0** (MIT) — One-way physical optics structural scattering
