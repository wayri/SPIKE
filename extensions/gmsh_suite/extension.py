# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
"""Typed geometry-only Gmsh extension entrypoint (4.15.2 pinned + 5.0.0 opt-in v2)."""
import argparse
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from extension_sdk.python.spike_extension_sdk import read_request, write_result
from python.spike_core.gmsh_extension_runtime import dispatch


def _run_gmsh_step_mesh(parameters):
    """Run multi-solid STEP CAD meshing using the SHA-256-admitted external Gmsh runtime."""
    import ctypes.util
    import importlib.util
    import os

    from python.spike_core.gmsh_extension_mesh import step_mesh_result
    from python.spike_core.gmsh_occ_mesher import mesh_step_cad, validate_step_mesh_request
    from python.spike_core.gmsh_occ_runtime import _provenance_from_resolved, resolve_gmsh_artifacts

    validate_step_mesh_request(parameters)
    resolved = resolve_gmsh_artifacts()
    api_path = resolved["api_path"]
    dll_path = resolved["dll_path"]
    provenance = _provenance_from_resolved(resolved)

    with os.add_dll_directory(str(dll_path.parent)):
        previous = ctypes.util.find_library
        previous_path = os.environ.get("PATH", "")
        filtered_path = os.pathsep.join(
            entry for entry in previous_path.split(os.pathsep)
            if entry and "freefem" not in entry.lower()
        )
        os.environ["PATH"] = (
            f"{dll_path.parent}{os.pathsep}{filtered_path}" if filtered_path else str(dll_path.parent)
        )
        try:
            ctypes.util.find_library = (
                lambda name: str(dll_path) if name and name.startswith("gmsh") else previous(name)
            )
            spec = importlib.util.spec_from_file_location("gmsh", api_path)
            gmsh = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(gmsh)
        finally:
            ctypes.util.find_library = previous
            os.environ["PATH"] = previous_path

        gmsh.initialize(["gmsh", "-nopopup"], readConfigFiles=False)
        try:
            raw = mesh_step_cad(gmsh, parameters)
        finally:
            gmsh.finalize()

    return {
        "contract": "spike/extension-result/v1",
        "status": "completed",
        "title": "Multi-solid STEP CAD tetrahedral mesh; no field solve",
        "data": step_mesh_result(raw, runtime_provenance=provenance),
    }


def execute_v2(request):
    contribution = request.get("contribution_id")
    params = request.get("context", {}).get("parameters", {})
    if contribution == "gmsh-probe-v2":
        from extensions.gmsh_suite.profile_v2 import probe_gmsh_profiles
        return {
            "contract": "spike/extension-result/v1",
            "status": "completed",
            "title": "Gmsh dual-profile runtime probe",
            "data": {**probe_gmsh_profiles(), "solved": False, "production_qualified": False},
        }
    if contribution == "gmsh-mesh-step":
        return _run_gmsh_step_mesh(params)
    return dispatch(request)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--request', required=True)
    parser.add_argument('--result', required=True)
    args = parser.parse_args()
    write_result(args.result, execute_v2(read_request(args.request)))


if __name__ == '__main__':
    main()
