# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
"""Fixed Elmer FEM process extension entrypoint."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from extension_sdk.python.spike_extension_sdk import read_request, write_result
from python.spike_core.elmer.thermal_case import (
    SUPPORTED_PHYSICS,
    compile_case,
    compile_multiphysics_case,
    list_supported_physics,
)
from python.spike_core.elmer.thermal_runtime import (
    convert_gmsh_msh_to_elmer_mesh,
    probe_elmer_grid,
    probe_runtime,
    run_elmer_multiphysics,
    run_elmer_thermal,
)

__all__ = ["SUPPORTED_PHYSICS", "list_supported_physics", "execute", "main"]


def execute(request: dict) -> dict:
    if not isinstance(request, dict) or request.get("contract") != "spike/extension/v1":
        raise ValueError("ELMER_EXTENSION: unsupported request contract.")
    contribution = request.get("contribution_id")
    context = request.get("context") or {}
    params = context.get("parameters") or {}
    if not isinstance(params, dict):
        raise ValueError("ELMER_EXTENSION: parameters must be an object.")

    if contribution == "elmer-probe":
        if params:
            raise ValueError("ELMER_EXTENSION: probe takes no parameters.")
        runtime = probe_runtime()
        elmer_grid = probe_elmer_grid()
        return {
            "contract": "spike/extension-result/v1",
            "status": "completed",
            "title": "Elmer FEM runtime",
            "data": {
                "engine": "elmer",
                "runtime": runtime,
                "elmer_grid": elmer_grid,
                "supported_physics": list(SUPPORTED_PHYSICS),
                "physics_catalog": list_supported_physics(),
                "solved": False,
                "production_qualified": False,
            },
        }

    if contribution == "elmer-grid-convert":
        result = convert_gmsh_msh_to_elmer_mesh(
            params["msh_path"],
            params["out_dir"],
            opt_in=bool(params.get("opt_in", False)),
            expected_executable_sha256=str(params.get("expected_executable_sha256", "")),
            timeout_seconds=int(params.get("timeout_seconds", 120)),
            memory_limit_mb=int(params.get("memory_limit_mb", 2048)),
        )
        return {
            "contract": "spike/extension-result/v1",
            "status": "completed" if result.get("status") != "unsupported" else "completed_with_warnings",
            "title": "ElmerGrid Gmsh mesh conversion",
            "data": {
                "engine": "elmer",
                "operation": "grid_convert",
                "solved": False,
                "result": result,
                "production_qualified": False,
            },
        }

    if contribution == "elmer-thermal-prepare":
        case = compile_case(params["request"])
        return {
            "contract": "spike/extension-result/v1",
            "status": "completed",
            "title": "Elmer thermal case prepared",
            "data": {
                "engine": "elmer",
                "operation": "prepare",
                "case": {k: v for k, v in case.items() if k != "files"},
                "file_digests": case["files_sha256"],
                "solved": False,
                "production_qualified": False,
            },
        }

    if contribution == "elmer-thermal-run":
        result = run_elmer_thermal(
            params["request"],
            opt_in=bool(params.get("opt_in", False)),
            expected_executable_sha256=str(params.get("expected_executable_sha256", "")),
            timeout_seconds=int(params.get("timeout_seconds", 60)),
        )
        return {
            "contract": "spike/extension-result/v1",
            "status": "completed" if result.get("status") != "unsupported" else "completed_with_warnings",
            "title": "Elmer thermal result (experimental)",
            "data": {
                "engine": "elmer",
                "operation": "run",
                "solved": result.get("status") == "experimental",
                "result": result,
                "production_qualified": False,
            },
        }

    if contribution == "elmer-multiphysics-prepare":
        case = compile_multiphysics_case(params["request"])
        return {
            "contract": "spike/extension-result/v1",
            "status": "completed",
            "title": "Elmer multiphysics case prepared",
            "data": {
                "engine": "elmer",
                "operation": "prepare",
                "physics": case["physics"],
                "case": {k: v for k, v in case.items() if k != "files"},
                "file_digests": case["files_sha256"],
                "solved": False,
                "production_qualified": False,
            },
        }

    if contribution == "elmer-multiphysics-run":
        result = run_elmer_multiphysics(
            params["request"],
            opt_in=bool(params.get("opt_in", False)),
            expected_executable_sha256=str(params.get("expected_executable_sha256", "")),
            timeout_seconds=int(params.get("timeout_seconds", 300)),
            memory_limit_mb=int(params.get("memory_limit_mb", 2048)),
        )
        bulk = result.get("bulk_artifact")
        data = {
            "engine": "elmer",
            "operation": "run",
            "physics": result.get("physics"),
            "solved": result.get("status") == "experimental",
            "result": result,
            "production_qualified": False,
        }
        if isinstance(bulk, dict):
            data["bulk_artifacts"] = [bulk]
        return {
            "contract": "spike/extension-result/v1",
            "status": "completed" if result.get("status") != "unsupported" else "completed_with_warnings",
            "title": "Elmer multiphysics result (experimental)",
            "data": data,
        }

    raise ValueError(f"ELMER_EXTENSION: unknown contribution {contribution!r}.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", required=True)
    parser.add_argument("--result", required=True)
    args = parser.parse_args()
    write_result(args.result, execute(read_request(args.request)))


if __name__ == "__main__":
    main()
