# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 wayri
"""Modular ElmerFEM & Gmsh MCP tool descriptors, handlers, and payload bounding."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable, Mapping

from .cli_refined import (
    ELMER_PHYSICS_MODES,
    elmer_physics_catalog,
    probe_external_engines,
)

MAX_MCP_RESULT_BYTES = 1024 * 1024 - 4096


def _bound_mcp_payload(payload: dict[str, Any], *, max_bytes: int = MAX_MCP_RESULT_BYTES) -> dict[str, Any]:
    """Ensure every MCP CallToolResult payload stays strictly under 1 MiB."""
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(encoded) <= max_bytes:
        return payload
    summary: dict[str, Any] = {
        "contract": payload.get("contract", "spike/bounded-result/v1"),
        "truncated": True,
        "original_bytes": len(encoded),
        "max_bytes": max_bytes,
        "extension_id": payload.get("extension_id"),
        "operation": payload.get("operation"),
        "model_status": payload.get("model_status", "experimental"),
        "solved": bool(payload.get("solved", False)),
        "production_qualified": False,
        "notice": "Full payload exceeded 1 MiB MCP limit; inspect exported .msh/.spike/bulk artifacts directly.",
    }
    for key in ("status", "physics", "reason", "spike_package"):
        if key in payload:
            summary[key] = payload[key]
    return summary


def elmer_gmsh_tool_descriptors(out_spike_props: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
    """Return MCP tool descriptors for opt-in Gmsh & ElmerFEM tools."""
    props = dict(out_spike_props) if out_spike_props is not None else {
        "out_spike_path": {"type": "string", "description": "Optional output .spike v3 archive path."},
        "spike_profile": {"type": "string", "enum": ["portable_project", "result_bundle"]},
    }
    return [
        {
            "name": "spike_gmsh_probe",
            "title": "SPIKE Probe Gmsh 5.0.0 Runtime",
            "description": "Probe the opt-in Gmsh 5.0.0 (or legacy 4.15.2) isolated mesher extension.",
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
            "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
        },
        {
            "name": "spike_gmsh_mesh_pcb",
            "title": "SPIKE Gmsh PCB Volume Mesh",
            "description": "Invoke spike.gmsh-suite (`gmsh-prepare-pcb`, `gmsh-mesh-pcb`, or `gmsh-mesh-assembly`). Geometry generation never marks a solve valid.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "operation": {"type": "string", "enum": ["gmsh-prepare-pcb", "gmsh-mesh-pcb", "gmsh-mesh-assembly"], "default": "gmsh-prepare-pcb"},
                    "parameters": {"type": "object"},
                    **props,
                },
                "required": ["parameters"],
                "additionalProperties": False,
            },
            "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False},
        },
        {
            "name": "spike_gmsh_mesh_step",
            "title": "SPIKE Gmsh STEP Volume Mesh",
            "description": "Route a STEP geometry mesh request to spike.gmsh-suite (`gmsh-mesh-step`) with P1/P2 TET10 order, delaunay/hxt/pdel3d algorithm, boundary-layer options, and optional .msh export. Returns a bounded < 1 MiB summary; never marks a solve valid.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "step_path": {"type": "string", "description": "Path to a .step or .stp solid model."},
                    "mesh_options": {
                        "type": "object",
                        "properties": {
                            "order": {"type": "integer", "enum": [1, 2], "default": 1},
                            "algo": {"type": "string", "enum": ["delaunay", "hxt", "pdel3d"], "default": "pdel3d"},
                            "min_size_mm": {"type": "number", "exclusiveMinimum": 0},
                            "max_size_mm": {"type": "number", "exclusiveMinimum": 0},
                            "boundary_layer": {"type": "object"},
                        },
                        "additionalProperties": True,
                    },
                    "export_msh_path": {"type": "string", "description": "Optional output .msh file path."},
                    **props,
                },
                "required": ["step_path"],
                "additionalProperties": False,
            },
            "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False},
        },
        {
            "name": "spike_elmer_probe",
            "title": "SPIKE Probe Elmer FEM Runtime",
            "description": "Probe the opt-in Elmer FEM extension availability.",
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
            "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
        },
        {
            "name": "spike_elmer_thermal",
            "title": "SPIKE Elmer FEM Thermal Study",
            "description": "Prepare or run an opt-in Elmer FEM steady thermal or multiphysics study via spike.elmer-suite.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "operation": {"type": "string", "enum": ["elmer-thermal-prepare", "elmer-thermal-run", "elmer-multiphysics-prepare", "elmer-multiphysics-run"], "default": "elmer-thermal-prepare"},
                    "parameters": {"type": "object"},
                    **props,
                },
                "required": ["parameters"],
                "additionalProperties": False,
            },
            "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False},
        },
        {
            "name": "spike_elmer_multiphysics",
            "title": "SPIKE Elmer FEM Multiphysics Suite",
            "description": "List, prepare, or run opt-in Elmer FEM multiphysics workflows across all 11 physics modes via spike.elmer-suite (`elmer-list-physics`, `elmer-multiphysics-prepare`, `elmer-multiphysics-run`). Preserves experimental and production_qualified: false.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "operation": {
                        "type": "string",
                        "enum": ["elmer-list-physics", "elmer-multiphysics-prepare", "elmer-multiphysics-run"],
                        "default": "elmer-list-physics",
                    },
                    "physics": {
                        "type": "string",
                        "enum": list(ELMER_PHYSICS_MODES),
                        "default": "thermal",
                    },
                    "parameters": {"type": "object"},
                    "opt_in": {"type": "boolean", "default": False},
                    "expected_executable_sha256": {"type": "string"},
                    "timeout_seconds": {"type": "integer", "minimum": 1, "maximum": 1800},
                    "memory_limit_mb": {"type": "integer", "minimum": 256, "maximum": 16384},
                    **props,
                },
                "additionalProperties": False,
            },
            "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False},
        },
    ]


ELMER_GMSH_TOOL_NAMES = frozenset(t["name"] for t in elmer_gmsh_tool_descriptors())


def handle_elmer_gmsh_tool(
    name: str,
    args: Mapping[str, Any],
    *,
    repo_root: Path,
    allowed_roots: tuple[Path, ...],
    pkg_io: Any,
    guard_read_path: Callable[[str, tuple[Path, ...]], Path],
    ext_registry: Callable[[Path], Any],
) -> dict[str, Any] | None:
    """Execute one Gmsh/ElmerFEM MCP tool; returns ``None`` if not owned here."""
    if name not in ELMER_GMSH_TOOL_NAMES:
        return None

    probe_map = {"spike_gmsh_probe": "gmsh", "spike_elmer_probe": "elmer"}
    if name in probe_map:
        return probe_external_engines(probe_map[name], repo_root=repo_root)

    if name == "spike_gmsh_mesh_step":
        step_path = guard_read_path(str(args["step_path"]), allowed_roots)
        mesh_options = dict(args.get("mesh_options") or {})
        mesh_options.setdefault("order", 1)
        mesh_options.setdefault("algo", "pdel3d")
        req: dict[str, Any] = {"step_path": str(step_path), "mesh_options": mesh_options}
        if args.get("export_msh_path"):
            req["export_msh_path"] = str(Path(str(args["export_msh_path"])).expanduser().resolve())
        reg = ext_registry(repo_root)
        try:
            envelope = reg.invoke("spike.gmsh-suite", "gmsh-mesh-step", {"parameters": {"request": req}})
            return _bound_mcp_payload({
                "extension_id": "spike.gmsh-suite",
                "operation": "gmsh-mesh-step",
                "envelope": envelope,
                "solved": False,
                "model_status": "experimental",
                "production_qualified": False,
            })
        except Exception as exc:
            return _bound_mcp_payload({
                "extension_id": "spike.gmsh-suite",
                "operation": "gmsh-mesh-step",
                "status": "unsupported",
                "model_status": "unsupported",
                "solved": False,
                "production_qualified": False,
                "request_summary": {
                    "step_path": str(step_path),
                    "order": mesh_options["order"],
                    "algo": mesh_options["algo"],
                    "export_msh_path": req.get("export_msh_path", ""),
                },
                "reason": f"gmsh-mesh-step is not yet registered in spike.gmsh-suite: {exc}",
            })

    if name == "spike_elmer_multiphysics":
        op = str(args.get("operation", "elmer-list-physics"))
        if op == "elmer-list-physics":
            return elmer_physics_catalog()
        physics = str(args.get("physics", "thermal"))
        catalog = elmer_physics_catalog()
        supported = set(catalog["adapter_supported_physics"])
        if physics not in supported:
            return _bound_mcp_payload({
                "extension_id": "spike.elmer-suite",
                "operation": op,
                "physics": physics,
                "status": "unsupported",
                "model_status": "unsupported",
                "solved": False,
                "production_qualified": False,
                "adapter_supported_physics": sorted(supported),
                "reason": f"Physics mode '{physics}' is declared in the 11-mode catalog but not yet implemented by the local spike.elmer-suite SIF compiler.",
            })
        params = dict(args.get("parameters") or {})
        req_obj = dict(params.get("request") if isinstance(params.get("request"), Mapping) else params)
        req_obj.setdefault("physics", physics)
        inv_params: dict[str, Any] = {"request": req_obj}
        if op == "elmer-multiphysics-run":
            inv_params["opt_in"] = bool(args.get("opt_in", False))
            inv_params["expected_executable_sha256"] = str(args.get("expected_executable_sha256", ""))
            if "timeout_seconds" in args:
                inv_params["timeout_seconds"] = int(args["timeout_seconds"])
            if "memory_limit_mb" in args:
                inv_params["memory_limit_mb"] = int(args["memory_limit_mb"])
        reg = ext_registry(repo_root)
        envelope = reg.invoke("spike.elmer-suite", op, {"parameters": inv_params})
        out: dict[str, Any] = {
            "extension_id": "spike.elmer-suite",
            "operation": op,
            "physics": physics,
            "envelope": envelope,
            "model_status": "experimental",
            "production_qualified": False,
        }
        if args.get("out_spike_path") and isinstance(req_obj.get("design"), Mapping):
            out["spike_package"] = pkg_io.maybe_write_mcp_spike_package(
                args,
                name=f"elmer-{physics}-{op}",
                design=req_obj["design"],
                results={"contract": "spike/results-index/v1", "latest_result": out},
            )
        return _bound_mcp_payload(out)

    ext_dispatch = {
        "spike_gmsh_mesh_pcb": ("spike.gmsh-suite", "gmsh-prepare-pcb"),
        "spike_elmer_thermal": ("spike.elmer-suite", "elmer-thermal-prepare"),
    }
    ext_id, default_op = ext_dispatch[name]
    op = str(args.get("operation", default_op))
    reg = ext_registry(repo_root)
    envelope = reg.invoke(ext_id, op, {"parameters": dict(args.get("parameters") or {})})
    out = {"extension_id": ext_id, "operation": op, "envelope": envelope, "production_qualified": False}
    params = args.get("parameters") or {}
    if args.get("out_spike_path") and isinstance(params, Mapping) and isinstance(params.get("design"), Mapping):
        out["spike_package"] = pkg_io.maybe_write_mcp_spike_package(
            args,
            name=f"{ext_id}-{op}",
            design=params["design"],
            results={"contract": "spike/results-index/v1", "latest_result": out},
        )
    return out
