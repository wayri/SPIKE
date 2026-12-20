# Balanis 2.45 GHz Inset-Fed Microstrip Patch Antenna

Clean-room Apache-2.0 benchmark derived from C. A. Balanis, *Antenna Theory: Analysis and Design*, 4th ed., Chapter 14.

- Substrate: FR-4 (`h = 1.6 mm`, `eps_r = 4.3`, `tan d = 0.02`)
- Cavity-model dimensions: `W = 37.58 mm`, `L = 29.14 mm`, inset depth `y0 = 10.69 mm`, 50 Ohm feed `W_f = 3.0 mm`
- Board: `balanis_245ghz_inset_patch.kicad_pcb` (`70 mm x 70 mm`)
- Run: `python -B run_balanis_patch_emerge.py` (with `PYTHONPATH=D:\SPIKE` and `SPIKE_EMERGE_PYTHON` pointed at the EMerge 3.0.10 venv)
