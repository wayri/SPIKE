# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 wayri
"""Run live SPIKE DC PI + SI + Compact Thermal + Gmsh 5.0.0 + Elmer 26.2 on USB-PD Buck PCB."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys


def _default_spike_root() -> Path:
    env = os.environ.get("SPIKE_HOME", "").strip()
    if env:
        return Path(env).resolve()
    return Path("D:/SPIKE")


def run_benchmark(*, spike_root: Path | None = None) -> dict:
    root = (spike_root or _default_spike_root()).resolve()
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

    from python.spike_core.elmer.thermal_runtime import probe_runtime as probe_elmer, run_elmer_multiphysics
    from python.spike_core.extension_analysis_results import design_binding
    from python.spike_core.gmsh_extension_api import execute as gmsh_execute
    from python.spike_core.gmsh_occ_runtime import verify_installation as verify_gmsh
    from python.spike_core.kicad_importer import import_kicad_design
    from python.spike_core.service import handle

    here = Path(__file__).resolve().parent
    pcb_path = here / "usb_pd_buck.kicad_pcb"
    design = json.loads(json.dumps(import_kicad_design(str(pcb_path)).to_dict()))
    binding = design_binding(design)

    # 1. Native DC PI (5 A load on VOUT_5V from U1 to J2 with explicit GND return)
    dc_spec = {
        "contract": "spike/v1",
        "analysis_id": "usb-pd-buck-dc-5a",
        "mode": "dc",
        "solver_id": "auto",
        "formulation": "auto",
        "net_names": ["VOUT_5V"],
        "sources": [
            {"id": "src-pos", "net": "VOUT_5V", "position_mm": [10.0, 20.0], "layer": "F.Cu", "voltage_v": 5.0, "terminal_role": "source_positive", "domain_id": "main"},
            {"id": "src-ret", "net": "GND", "position_mm": [10.0, 26.0], "layer": "B.Cu", "voltage_v": 0.0, "terminal_role": "source_return", "domain_id": "main"},
        ],
        "loads": [
            {"id": "load-pos", "net": "VOUT_5V", "position_mm": [52.0, 20.0], "layer": "F.Cu", "current_a": 5.0, "terminal_role": "load_positive", "domain_id": "main"},
            {"id": "load-ret", "net": "GND", "position_mm": [52.0, 26.0], "layer": "B.Cu", "current_a": 5.0, "terminal_role": "load_return", "domain_id": "main"},
        ],
        "options": {"return_net": "GND", "return_mode": "explicit", "ambient_temperature_c": 25.0},
    }
    dc_resp = handle({"method": "run_preflighted_analysis", "params": {"design": design, "spec": dc_spec}})
    if not dc_resp.get("ok"):
        raise RuntimeError(f"DC PI failed: {dc_resp}")
    dc_res = dc_resp["result"]

    # 2. Compact thermal estimate (spike/thermal/v1; U1=1.2 W, L1=0.6 W)
    therm_scenario = {
        "contract": "spike/thermal/v1",
        "scenario_id": "usb-pd-buck-thermal",
        "name": "USB-PD 5A Buck Board Thermal",
        "ambient_temperature_c": 25.0,
        "bounding_volume_mm": {"x": 60.0, "y": 40.0, "z": 15.0},
        "heat_sources": [
            {"id": "U1", "name": "Buck Converter IC", "power_w": 1.2, "area_mm2": 25.0, "theta_ja_c_per_w": 35.0},
            {"id": "L1", "name": "Power Inductor", "power_w": 0.6, "area_mm2": 36.0, "theta_ja_c_per_w": 45.0},
        ],
    }
    th_resp = handle({"method": "estimate_thermal", "params": {"scenario": therm_scenario}})
    if not th_resp.get("ok"):
        raise RuntimeError(f"Compact thermal failed: {th_resp}")
    th_res = th_resp["result"]

    # 3. Live Gmsh 5.0.0 volumetric PCB mesh (bounded copper bus + via + board stack)
    gmsh_info = verify_gmsh()
    pcb_vol_req = {
        "contract": "spike/pcb-volume-mesh-request/v1",
        "model": {
            "contract": "spike/pcb-volume-model/v1",
            "board": {"id": "usb_pd_board", "outer_mm": [[0, 0], [60, 0], [60, 40], [0, 40]], "holes_mm": []},
            "layers": [
                {"id": "top", "z_min_mm": 0.0, "z_max_mm": 0.1, "background_material_id": "fr4"},
                {"id": "core", "z_min_mm": 0.1, "z_max_mm": 1.6, "background_material_id": "fr4"},
            ],
            "copper": [
                {"id": "vout_bus", "net": "VOUT_5V", "layer_id": "top", "outer_mm": [[10, 18.5], [52, 18.5], [52, 21.5], [10, 21.5]], "holes_mm": []},
            ],
            "vias": [
                {"id": "gnd_via_1", "net": "GND", "center_mm": [10, 26], "z_min_mm": 0.0, "z_max_mm": 1.6, "outer_radius_mm": 0.5, "inner_radius_mm": 0.25},
            ],
            "copper_material_id": "copper",
            "drill_material_id": "air",
        },
        "sizing": {
            "contract": "spike/pcb-focus-sizing/v1",
            "net_names": ["VOUT_5V"],
            "source_ids": [],
            "fine_size_mm": 3.0,
            "coarse_size_mm": 8.0,
            "halo_mm": 2.0,
            "growth_rate": 0.5,
            "regions": [],
        },
        "resources": {"max_cells": 20000, "max_vertices": 20000},
    }
    gmsh_summary: dict = {"version": gmsh_info["version"], "source": gmsh_info["source"]}
    try:
        gmsh_out = gmsh_execute({
            "contract": "spike/extension/v1",
            "request_id": "usb-pd-gmsh5",
            "contribution_id": "gmsh-mesh-pcb",
            "context": {
                "design": design,
                "design_binding": binding,
                "parameters": {"request": pcb_vol_req, "expected_design_sha256": binding["digest_sha256"]},
            },
        })["data"]["mesh_result"]
        gmsh_summary.update({
            "passed": True,
            "tetrahedra": len(gmsh_out["solver_mesh"]["cells"]),
            "vertices": len(gmsh_out["solver_mesh"]["vertices"]),
            "cad_volume_mm3": gmsh_out["metrics"]["cad_volume_mm3"],
        })
    except Exception as exc:
        gmsh_summary.update({"passed": False, "error": f"{type(exc).__name__}: {exc}"})

    # 4. Live Elmer FEM 26.2 3D steady thermal solve on a 60x40x1.6 mm homogeneous FR-4 slab (U1/L1 heat dissipation)
    elmer_info = probe_elmer()
    if not elmer_info.get("available"):
        raise RuntimeError(f"Elmer runtime unavailable: {elmer_info}")
    # 60x40x1.6 mm box split into 6 tetrahedra (Kuhn cube decomposition scaled to board)
    verts_mm = [
        [0.0, 0.0, 0.0], [60.0, 0.0, 0.0], [0.0, 40.0, 0.0], [60.0, 40.0, 0.0],
        [0.0, 0.0, 1.6], [60.0, 0.0, 1.6], [0.0, 40.0, 1.6], [60.0, 40.0, 1.6],
    ]
    kuhn_tets = [
        [0, 1, 3, 7], [0, 1, 7, 5], [0, 5, 7, 4],
        [0, 2, 3, 7], [0, 2, 7, 6], [0, 6, 7, 4],
    ]
    # Enforce positive orientation (right-handed)
    import numpy as np
    pts = np.asarray(verts_mm, dtype=float)
    cells = []
    for i, tet in enumerate(kuhn_tets):
        a, b, c, d = tet
        det = float(np.linalg.det(np.vstack([pts[b] - pts[a], pts[c] - pts[a], pts[d] - pts[a]])))
        if det < 0:
            tet = [a, c, b, d]
        cells.append({"id": f"c{i}", "material_id": "fr4_eff", "vertices": tet})
    # Bottom face fixed at 298.15 K (25 C heatsink mount); top face heated with 1.8 W / (0.06*0.04 m^2) = 750 W/m^2
    # Exact 1D Fourier analytical rise: dT = q * h / k = 750 * 0.0016 / 2.0 = 0.6000 K -> T_max = 25.6000 C
    elmer_req = {
        "physics": "thermal",
        "mesh": {"units": "mm", "vertices": verts_mm, "cells": cells},
        "materials": [{"id": "fr4_eff", "thermal_conductivity_w_mk": 2.0}],
        "boundaries": [
            {"vertices": [0, 1, 3], "type": "temperature", "temperature_k": 298.15},
            {"vertices": [0, 2, 3], "type": "temperature", "temperature_k": 298.15},
            {"vertices": [4, 5, 7], "type": "heat_flux", "heat_flux_w_m2": 750.0},
            {"vertices": [4, 6, 7], "type": "heat_flux", "heat_flux_w_m2": 750.0},
        ],
    }
    elmer_res = run_elmer_multiphysics(
        elmer_req,
        opt_in=True,
        expected_executable_sha256=elmer_info["executable_sha256"],
        timeout_seconds=60,
    )
    temps_k = elmer_res.get("fields", {}).get("temperature_k") or elmer_res.get("node_temperatures_k") or []
    t_summary = (elmer_res.get("field_summary") or {}).get("temperature_k") or {}
    t_min_k = min(temps_k) if temps_k else t_summary.get("min")
    t_max_k = max(temps_k) if temps_k else t_summary.get("max")
    dc_summary = dc_res.get("summary") or (dc_res.get("analysis") or {}).get("summary") or (dc_res.get("result") or {}).get("summary")
    return {
        "benchmark": "opensource_usb_pd_buck_pcb",
        "dc_pi": dc_summary,
        "compact_thermal": th_res.get("summary") or {k: th_res.get(k) for k in ("max_temperature_c", "board_max_c", "status") if k in th_res},
        "gmsh": gmsh_summary,
        "elmer": {
            "executable": elmer_info["executable"],
            "status": elmer_res.get("status"),
            "min_temperature_c": round(float(t_min_k) - 273.15, 6) if t_min_k is not None else None,
            "max_temperature_c": round(float(t_max_k) - 273.15, 6) if t_max_k is not None else None,
            "analytical_max_temperature_c": 25.6,
            "vtu_sha256": (elmer_res.get("bulk_artifact") or {}).get("sha256"),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spike-root", type=Path, default=None)
    args = parser.parse_args()
    print(json.dumps(run_benchmark(spike_root=args.spike_root), indent=2))


if __name__ == "__main__":
    main()
