# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 wayri
"""Run live EMerge 3.0.10 sweep & radiation pattern on the Balanis 2.45 GHz inset-fed patch."""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import sys


def _default_spike_root() -> Path:
    env = os.environ.get("SPIKE_HOME", "").strip()
    if env:
        return Path(env).resolve()
    return Path("D:/SPIKE")


def run_benchmark(
    *,
    spike_root: Path | None = None,
    python_executable: str | None = None,
    frequency_points: int = 7,
    mesh_resolution_mm: float = 4.0,
) -> dict:
    root = (spike_root or _default_spike_root()).resolve()
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

    from extensions.emerge_suite.extension import execute
    from python.spike_core.extension_analysis_results import admit_analysis_result, design_binding
    from python.spike_core.kicad_importer import import_kicad_design

    here = Path(__file__).resolve().parent
    ref = json.loads((here / "analytical_reference.json").read_text(encoding="utf-8"))
    design = json.loads(json.dumps(import_kicad_design(str(here / "balanis_245ghz_inset_patch.kicad_pcb")).to_dict()))
    binding = design_binding(design)
    params = {
        "signal_net": "RF",
        "return_net": "GND",
        "signal_pad_id": "61d0c420-4c7b-4da5-b9ec-002000000011",
        "return_pad_id": "61d0c420-4c7b-4da5-b9ec-002000000012",
        "frequency_start_hz": 2.1e9,
        "frequency_stop_hz": 2.8e9,
        "frequency_points": int(frequency_points),
        "mesh_resolution_mm": float(mesh_resolution_mm),
        "air_margin_mm": 15.0,
        "theta_step_deg": 30,
        "phi_step_deg": 30,
        "nearfield_grid_points": 4,
    }
    if python_executable:
        params["python_executable"] = python_executable

    preview = execute({
        "contract": "spike/extension/v1",
        "request_id": "balanis-patch-preview",
        "contribution_id": "emerge-preview",
        "context": {"design": design, "design_binding": binding, "parameters": {**params, "preview_radiation": True}},
    })["data"]

    raw_result = execute({
        "contract": "spike/extension/v1",
        "request_id": "balanis-patch-run",
        "contribution_id": "emerge-radiation",
        "context": {
            "design": design,
            "design_binding": binding,
            "parameters": {**params, "expected_generated_script_sha256": preview["script_sha256"]},
        },
    })["data"]["analysis_result"]
    result = admit_analysis_result(raw_result, binding, extension_id="spike.emerge-suite")

    s_net = result["networks"]["s_parameters"]
    freqs = s_net["frequencies_hz"]
    s11_db = []
    for mat in s_net["values"]:
        re_v, im_v = mat[0][0]
        mag = math.hypot(re_v, im_v)
        s11_db.append(20.0 * math.log10(max(mag, 1e-15)))
    min_idx = min(range(len(s11_db)), key=lambda i: s11_db[i])
    return {
        "benchmark": "balanis_245ghz_inset_patch",
        "solver": result["provenance"]["solver"],
        "analytical_target_hz": ref["target_frequency_hz"],
        "simulated_min_s11_hz": freqs[min_idx],
        "simulated_min_s11_db": round(s11_db[min_idx], 3),
        "frequencies_hz": freqs,
        "s11_db": [round(v, 3) for v in s11_db],
        "radiation_summary": result["summary"].get("radiation"),
        "analysis_result": result,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spike-root", type=Path, default=None)
    parser.add_argument("--python-executable", default=os.environ.get("SPIKE_EMERGE_PYTHON") or None)
    parser.add_argument("--frequency-points", type=int, default=7)
    parser.add_argument("--mesh-resolution-mm", type=float, default=4.0)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    out = run_benchmark(
        spike_root=args.spike_root,
        python_executable=args.python_executable,
        frequency_points=args.frequency_points,
        mesh_resolution_mm=args.mesh_resolution_mm,
    )
    summary = {k: v for k, v in out.items() if k != "analysis_result"}
    if args.output:
        args.output.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
