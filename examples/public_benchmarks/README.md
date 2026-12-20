# SPIKE Public Research-Paper & Open-Source Benchmarks

Self-contained, Apache-2.0 clean-room benchmark cases designed for SPIKE v0.5.0
headless CLI and MCP end-to-end verification:

| Benchmark | Physics / Toolchain | Reference Basis |
| --- | --- | --- |
| `balanis_245ghz_inset_patch/` | 2.45 GHz inset-fed microstrip patch (`EMerge 3.0.10` + KiCad) | Balanis Ch. 14 cavity/transmission-line model |
| `patch_on_mast_structural_interference/` | 2.45 GHz patch + PEC structural mast/reflector (`EMerge 3.0.10` + `Optycal 0.2.0` + STEP) | Balanis Ch. 4/15 image theory + PO scattering |
| `opensource_usb_pd_buck_pcb/` | 20 V -> 5 V / 5 A power delivery + USB diff-pair (SPIKE DC PI + SI + Thermal + `Gmsh 5.0.0` + `Elmer 26.2`) | Clean-room USB-PD buck PCB + Ohm/Fourier thermal bounds |

See [LICENSE.md](LICENSE.md) for full licensing and scholarly citations.
