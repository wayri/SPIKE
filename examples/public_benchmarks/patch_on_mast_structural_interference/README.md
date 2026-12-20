# 2.45 GHz Patch Antenna Near Conductive Structural Mast / Plate

Clean-room Apache-2.0 structural-interference benchmark coupling:
1. Live **EMerge 3.0.10** bare 2.45 GHz Balanis patch radiation solve (`balanis_245ghz_inset_patch.kicad_pcb`)
2. Live **Optycal 0.2.0** one-way PEC physical optics scattering off `mast_reflector.step` (`240 x 240 x 8 mm` conductive plate at `z = 800 mm`, well beyond the `58.8 mm` Fraunhofer bound)

Run: `python -B run_patch_on_mast_interference.py --acknowledge-phase-assumption`
