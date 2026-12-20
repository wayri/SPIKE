# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 wayri
"""Run live EMerge 3.0.10 + Optycal 0.2.0 structural interference of 2.45 GHz patch near PEC mast."""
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


def run_benchmark(
    *,
    acknowledge_phase_assumption: bool = False,
    spike_root: Path | None = None,
    python_executable: str | None = None,
    emerge_result: dict | None = None,
    mesh_size_mm: float = 30.0,
) -> dict:
    if not acknowledge_phase_assumption:
        raise ValueError("Explicit --acknowledge-phase-assumption is required for Optycal far-zone source studies.")
    root = (spike_root or _default_spike_root()).resolve()
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

    from extensions.optycal_suite.extension import execute
    from extensions.optycal_suite.source import PHASE_ASSUMPTION
    from python.spike_core.extension_analysis_results import admit_analysis_result

    here = Path(__file__).resolve().parent
    if emerge_result is None:
        patch_script_dir = here.parent / "balanis_245ghz_inset_patch"
        if str(patch_script_dir) not in sys.path:
            sys.path.insert(0, str(patch_script_dir))
        from run_balanis_patch_emerge import run_benchmark as run_patch
        patch_out = run_patch(
            spike_root=root,
            python_executable=python_executable,
            frequency_points=3,
            mesh_resolution_mm=4.5,
        )
        emerge_result = patch_out["analysis_result"]

    freqs = emerge_result["fields"]["radiation"]["frequencies_hz"]
    freq_hz = min(freqs, key=lambda f: abs(f - 2.45e9))
    binding = {
        "design_id": emerge_result["provenance"]["design_id"],
        "digest_sha256": emerge_result["provenance"]["design_digest_sha256"],
    }
    params = {
        "emerge_analysis_result": emerge_result,
        "frequency_hz": freq_hz,
        "step_path": str(here / "mast_reflector.step"),
        "structure_material": "PEC",
        "structure_translation_mm": [0.0, 0.0, 800.0],
        "structure_rotation_deg": [0.0, 0.0, 0.0],
        "antenna_translation_mm": [0.0, 0.0, 0.0],
        "antenna_rotation_deg": [0.0, 0.0, 0.0],
        "antenna_aperture_mm": 60.0,
        "source_phase_assumption": PHASE_ASSUMPTION,
        "mesh_size_mm": float(mesh_size_mm),
        "observation_radius_m": 100.0,
        "theta_step_deg": 30,
        "phi_step_deg": 30,
    }
    if python_executable:
        params["python_executable"] = python_executable

    preview = execute({
        "contract": "spike/extension/v1",
        "request_id": "patch-mast-preview",
        "contribution_id": "optycal-preview",
        "context": {"parameters": params, "design_binding": binding},
    })["data"]

    raw = execute({
        "contract": "spike/extension/v1",
        "request_id": "patch-mast-run",
        "contribution_id": "optycal-radiation",
        "context": {
            "parameters": {
                **params,
                "expected_generated_script_sha256": preview["script_sha256"],
                "expected_structure_source_sha256": preview["structure_source_sha256"],
            },
            "design_binding": binding,
        },
    })["data"]["analysis_result"]
    admitted = admit_analysis_result(raw, binding, extension_id="spike.optycal-suite")
    comp = admitted["fields"]["comparison"]
    deltas = comp["delta_db"]
    # Index 0 corresponds to theta=0 deg, phi=0 deg (boresight)
    boresight_delta_db = deltas[0]
    max_abs_delta_db = max(abs(v) for v in deltas)
    max_cross_term = max(abs(v) for v in comp["interference_cross_term"])
    return {
        "benchmark": "patch_on_mast_structural_interference",
        "solver": admitted["provenance"]["solver"],
        "frequency_hz": freq_hz,
        "bare_boresight_db": round(comp["bare_relative_db"][0], 4),
        "installed_boresight_db": round(comp["structure_relative_db"][0], 4),
        "boresight_delta_db": round(boresight_delta_db, 4),
        "max_abs_pattern_delta_db": round(max_abs_delta_db, 4),
        "max_abs_interference_cross_term": round(max_cross_term, 6),
        "sample_count": len(deltas),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--acknowledge-phase-assumption", action="store_true")
    parser.add_argument("--spike-root", type=Path, default=None)
    parser.add_argument("--python-executable", default=os.environ.get("SPIKE_OPTYCAL_PYTHON") or None)
    parser.add_argument("--mesh-size-mm", type=float, default=30.0)
    args = parser.parse_args()
    out = run_benchmark(
        acknowledge_phase_assumption=args.acknowledge_phase_assumption,
        spike_root=args.spike_root,
        python_executable=args.python_executable,
        mesh_size_mm=args.mesh_size_mm,
    )
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
