# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 wayri
"""Modular Public SPIKE MCP tools, resources, and guided workflow prompts.

Designed to wire into ``D:\\SPIKE\\python\\spike_core\\mcp_server.py`` via a
tiny 10-line hook (keeping ``mcp_server.py`` well under the 800-line guard) and
also imported directly by the Public SPIKE Antigravity plugin server.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys
from typing import Any, Mapping
from urllib.parse import unquote

from .cli_refined import EXTERNAL_ENGINES, ENGINE_BY_ID, probe_external_engines

PACKAGE_URI_PREFIX = "spike://package/"
ENGINES_URI = "spike://engines"
EXAMPLES_URI = "spike://examples"

GUIDED_PROMPTS: tuple[dict[str, Any], ...] = (
    {
        "name": "pi-ir-audit",
        "title": "PI IR-Drop & Power-Rail Audit",
        "description": "Inspect a PCB or .spike package, verify nets/stackup, preflight DC Power Integrity, and audit IR drop and power loss with honest approximate flags.",
        "arguments": [
            {"name": "design_path", "description": "Path to a .kicad_pcb or .spike file.", "required": True},
            {"name": "net_name", "description": "Target power net name (e.g. VCC_3V3).", "required": False},
        ],
        "template": (
            "Audit DC Power Integrity on `{design_path}` (net `{net_name}` if specified): "
            "1) Inspect the package or load/validate the design (`spike_package_inspect` or `spike_load_design` + `spike_validate_design`). "
            "2) Confirm actual net names, pads, and stackup without inventing parameters. "
            "3) Run `spike_preflight_analysis` before `spike_run_preflighted_analysis`. "
            "4) Report IR drop (mV), branch current (A), and power loss (W) while preserving `model_status: approximate` and `production_qualified: false`."
        ),
    },
    {
        "name": "antenna-structural-interference",
        "title": "Antenna & Structural Interference Study (EMerge + Optycal)",
        "description": "Probe opt-in EMerge 3.0.10 and Optycal 0.2.0 engines, inspect an antenna/mast .spike package, and evaluate S11 and physical-optics blockage/scattering.",
        "arguments": [
            {"name": "package_path", "description": "Path to an antenna/mast .spike package.", "required": False},
        ],
        "template": (
            "Run an antenna and structural interference workflow on `{package_path}`: "
            "1) Call `spike_engine_probe` for `emerge` and `optycal` to confirm availability and GPL external-process status. "
            "2) Inspect the `.spike` archive (`spike_package_inspect`) for embedded STEP/mesh models and port/frequency specs. "
            "3) Prepare/run `spike_emerge_antenna` (S11/radiation) and `spike_optycal_radiation` (physical-optics scattering) with explicit inputs and optional `out_spike_path`. "
            "4) Preserve `experimental` and `production_qualified: false` status."
        ),
    },
    {
        "name": "multiboard-autolink-power-si",
        "title": "Multi-Board Auto-Link Power & SI Study",
        "description": "Discover connector-to-connector board/harness links across a multi-board AssemblyIR and run reduced PI/SI circuit analysis.",
        "arguments": [
            {"name": "package_path", "description": "Path to a multi-board .spike package.", "required": False},
        ],
        "template": (
            "Execute a multi-board Auto-Link power and SI study on `{package_path}`: "
            "1) Inspect the multi-board `.spike` package (`spike_package_inspect`) and confirm board occurrences and connectors. "
            "2) Call `spike_multiboard_autolink_discover` to propose matched connector/net links. "
            "3) Review proposed links and call `spike_multiboard_autolink_solve` with explicit source/load/termination models (optionally writing a v3 archive via `out_spike_path`). "
            "4) State reduced-model limits explicitly."
        ),
    },
    {
        "name": "thermal-airflow-study",
        "title": "Thermal & Airflow Study (Native + Elmer/Gmsh)",
        "description": "Probe Gmsh 5.0.0 and Elmer FEM, inspect a thermal/airflow .spike package, and run preflighted thermal or bounded CHT analysis.",
        "arguments": [
            {"name": "package_path", "description": "Path to a thermal/airflow .spike package.", "required": False},
        ],
        "template": (
            "Run a thermal and airflow engineering review on `{package_path}`: "
            "1) Call `spike_engine_probe` (`gmsh`, `elmer`) and `spike_thermal_capabilities` / `spike_cfd_capabilities`. "
            "2) Inspect `{package_path}` (`spike_package_inspect`) for retained geometry, power dissipations, and boundary conditions. "
            "3) Run preflighted native thermal/airflow or `spike_elmer_thermal` without inventing missing convection/material values. "
            "4) Report temperatures (K/C), heat balance (W), and `production_qualified: false`."
        ),
    },
)


def _load_package_io() -> Any:
    try:
        from python.spike_core import spike_package_io  # type: ignore[import-not-found]
        return spike_package_io
    except ImportError:
        pass
    candidate = Path(__file__).resolve().parents[2] / "spike_format" / "spike_package_io.py"
    spec = importlib.util.spec_from_file_location("python.spike_core.spike_package_io", candidate)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load spike_package_io from {candidate}")
    module = importlib.util.module_from_spec(spec)
    sys.modules["python.spike_core.spike_package_io"] = module
    spec.loader.exec_module(module)
    return module


def _ext_registry(repo_root: Path) -> Any:
    from python.spike_core.extensions import ExtensionRegistry

    ext_root = repo_root / "extensions"
    reg = ExtensionRegistry()
    if ext_root.is_dir():
        reg.discover([ext_root], trusted_roots=[ext_root])
    return reg


def _guard_read_path(path_str: str, allowed_roots: tuple[Path, ...]) -> Path:
    candidate = Path(path_str).expanduser().resolve()
    if not any(candidate == root or candidate.is_relative_to(root) for root in allowed_roots):
        raise PermissionError(f"Path is outside allowed roots: {candidate}")
    if candidate.is_symlink() or not candidate.is_file():
        raise FileNotFoundError(f"File not found: {candidate}")
    return candidate


def _guard_out_spike(arguments: Mapping[str, Any], allowed_roots: tuple[Path, ...]) -> None:
    raw = arguments.get("out_spike_path")
    if not raw:
        return
    target = Path(str(raw)).expanduser().resolve()
    if not any(target == root or target.is_relative_to(root) for root in allowed_roots):
        raise PermissionError(f"out_spike_path is outside allowed workspace roots: {target}")
    if target.suffix.lower() != ".spike":
        raise ValueError("out_spike_path must end with .spike")


def refined_tool_descriptors() -> list[dict[str, Any]]:
    """Return deterministic MCP tool descriptors for all 15 refined public tools."""
    out_spike_props = {
        "out_spike_path": {"type": "string", "description": "Optional output .spike v3 archive path."},
        "spike_profile": {"type": "string", "enum": ["portable_project", "result_bundle"]},
    }
    return [
        {
            "name": "spike_package_inspect",
            "title": "SPIKE Inspect .spike Package",
            "description": "Inspect manifest, members, boards, models, and embedded results of a native v3 .spike archive.",
            "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"], "additionalProperties": False},
            "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
        },
        {
            "name": "spike_package_verify",
            "title": "SPIKE Verify .spike Package",
            "description": "Round-trip verify ZIP64 bounds, manifest/member SHA-256 digests, and SpiDeR v2/AssemblyIR consistency.",
            "inputSchema": {
                "type": "object",
                "properties": {"path": {"type": "string"}, "require_results": {"type": "boolean", "default": False}},
                "required": ["path"],
                "additionalProperties": False,
            },
            "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
        },
        {
            "name": "spike_package_create",
            "title": "SPIKE Create .spike Package",
            "description": "Create a native v3 .spike archive from a KiCad PCB path or SpiDeR object plus optional results.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "pcb_path": {"type": "string"},
                    "design": {"type": "object"},
                    "results": {"type": "object"},
                    **out_spike_props,
                },
                "required": ["name", "out_spike_path"],
                "additionalProperties": False,
            },
            "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False},
        },
        {
            "name": "spike_engine_catalog",
            "title": "SPIKE External Engine Catalog",
            "description": "List all 4 opt-in external engines (Gmsh 5.0.0, Elmer FEM, EMerge 3.0.10, Optycal 0.2.0), their contributions, and GPL external-process boundaries.",
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
            "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
        },
        {
            "name": "spike_engine_probe",
            "title": "SPIKE Probe External Engines",
            "description": "Probe availability and trust status of one or all 4 opt-in external engines without running a solve.",
            "inputSchema": {
                "type": "object",
                "properties": {"engine": {"type": "string", "enum": ["all", "gmsh", "elmer", "emerge", "optycal"], "default": "all"}},
                "additionalProperties": False,
            },
            "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
        },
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
                    **out_spike_props,
                },
                "required": ["parameters"],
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
                    **out_spike_props,
                },
                "required": ["parameters"],
                "additionalProperties": False,
            },
            "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False},
        },
        {
            "name": "spike_emerge_probe",
            "title": "SPIKE Probe EMerge 3.0.10 Runtime",
            "description": "Probe the opt-in EMerge 3.0.10 full-wave FEM extension availability.",
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
            "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
        },
        {
            "name": "spike_emerge_antenna",
            "title": "SPIKE EMerge Antenna & SI Study",
            "description": "Invoke spike.emerge-suite (`emerge-preview`, `emerge-mesh`, `emerge-radiation`, `emerge-si`) with optional .spike v3 output.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "operation": {"type": "string", "enum": ["emerge-preview", "emerge-mesh-preview", "emerge-mesh", "emerge-radiation", "emerge-si"], "default": "emerge-preview"},
                    "parameters": {"type": "object"},
                    **out_spike_props,
                },
                "required": ["parameters"],
                "additionalProperties": False,
            },
            "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False},
        },
        {
            "name": "spike_optycal_probe",
            "title": "SPIKE Probe Optycal 0.2.0 Runtime",
            "description": "Probe the opt-in Optycal 0.2.0 physical-optics extension availability.",
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
            "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
        },
        {
            "name": "spike_optycal_radiation",
            "title": "SPIKE Optycal Physical-Optics Study",
            "description": "Invoke spike.optycal-suite (`optycal-preview` or `optycal-radiation`) for antenna/structure scattering with optional .spike v3 output.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "operation": {"type": "string", "enum": ["optycal-preview", "optycal-radiation"], "default": "optycal-preview"},
                    "parameters": {"type": "object"},
                    **out_spike_props,
                },
                "required": ["parameters"],
                "additionalProperties": False,
            },
            "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False},
        },
        {
            "name": "spike_multiboard_autolink_discover",
            "title": "SPIKE Multi-Board Auto-Link Discovery",
            "description": "Discover proposed connector-to-connector board and harness links from an AssemblyIR v1 object or a multi-board .spike package.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "assembly_ir": {"type": "object"},
                    "package_path": {"type": "string"},
                    "max_distance_mm": {"type": "number", "minimum": 0.0},
                },
                "additionalProperties": False,
            },
            "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
        },
        {
            "name": "spike_multiboard_autolink_solve",
            "title": "SPIKE Multi-Board Auto-Link PI/SI Solve",
            "description": "Apply approved multi-board Auto-Link proposals and run reduced multi-board PI/SI analysis, optionally saving a v3 .spike archive.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "assembly_ir": {"type": "object"},
                    "proposals": {"type": "array"},
                    "study_request": {"type": "object"},
                    **out_spike_props,
                },
                "required": ["assembly_ir", "study_request"],
                "additionalProperties": False,
            },
            "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False},
        },
        {
            "name": "spike_quick_pi",
            "title": "SPIKE Quick PI",
            "description": "WayriCAD Quick PI parity entrypoint (capabilities, preflight, dc, return_path, cap_eval, smps, pwm_electrothermal).",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "mode": {"type": "string", "enum": ["capabilities", "preflight", "dc", "return_path", "cap_eval", "smps", "pwm_electrothermal"], "default": "capabilities"},
                    "params": {"type": "object"},
                },
                "additionalProperties": False,
            },
            "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False},
        },
        {
            "name": "spike_quick_therm",
            "title": "SPIKE Quick Therm",
            "description": "WayriCAD Quick Therm parity entrypoint (capabilities, validate, estimate, assembly_links, elmer_probe).",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "mode": {"type": "string", "enum": ["capabilities", "validate", "estimate", "assembly_links", "elmer_probe"], "default": "capabilities"},
                    "params": {"type": "object"},
                },
                "additionalProperties": False,
            },
            "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False},
        },
        {
            "name": "spike_quick_emerge",
            "title": "SPIKE Quick EMerge & Optycal",
            "description": "WayriCAD Quick EMerge parity entrypoint (probe, preview, mesh, radiation, si, optycal_probe, optycal_radiation).",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "mode": {"type": "string", "enum": ["probe", "preview", "mesh", "radiation", "si", "optycal_probe", "optycal_radiation"], "default": "probe"},
                    "params": {"type": "object"},
                },
                "additionalProperties": False,
            },
            "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False},
        },
        {
            "name": "spike_quick_si",
            "title": "SPIKE Quick SI & Protocol Profiles",
            "description": "WayriCAD Quick SI parity entrypoint (catalog, workflow, harness_si, harness_mtl, protocol_profiles).",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "mode": {"type": "string", "enum": ["catalog", "workflow", "harness_si", "harness_mtl", "protocol_profiles"], "default": "protocol_profiles"},
                    "params": {"type": "object"},
                },
                "additionalProperties": False,
            },
            "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False},
        },
        {
            "name": "spike_quick_trace_z0",
            "title": "SPIKE Quick Trace Z0 Calculator",
            "description": "Quasi-static cross-section Z0 calculator (microstrip, stripline, cpw, cpwg, coupled_stripline); honestly rejects unsupported differential/asymmetric geometries.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "topology": {"type": "string"},
                    "width_mm": {"type": "number"},
                    "er": {"type": "number"},
                    "thickness_mm": {"type": "number"},
                    "height_mm": {"type": "number"},
                    "plane_spacing_mm": {"type": "number"},
                    "slot_mm": {"type": "number"},
                    "gap_mm": {"type": "number"},
                },
                "required": ["topology", "width_mm", "er"],
                "additionalProperties": False,
            },
            "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
        },
        {
            "name": "spike_quick_multiboard",
            "title": "SPIKE Quick Multi-Board Auto-Link",
            "description": "WayriCAD Harness/Multi-Board parity entrypoint (discover, solve) wrapping multiboard_autolink.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "mode": {"type": "string", "enum": ["discover", "solve"], "default": "discover"},
                    "params": {"type": "object"},
                },
                "additionalProperties": False,
            },
            "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False},
        },
    ]


REFINED_TOOL_NAMES = frozenset(t["name"] for t in refined_tool_descriptors())


def handle_refined_tool(
    name: str,
    arguments: Mapping[str, Any],
    *,
    repo_root: Path,
    allowed_roots: tuple[Path, ...],
) -> dict[str, Any] | None:
    """Execute one refined tool; returns ``None`` if ``name`` is not a refined tool."""
    if name not in REFINED_TOOL_NAMES:
        return None
    pkg_io = _load_package_io()
    args = dict(arguments)
    _guard_out_spike(args, allowed_roots)

    if name == "spike_package_inspect":
        target = _guard_read_path(str(args["path"]), allowed_roots)
        return pkg_io.verify_spike_package(target, require_results=False)

    if name == "spike_package_verify":
        target = _guard_read_path(str(args["path"]), allowed_roots)
        return pkg_io.verify_spike_package(target, require_results=bool(args.get("require_results", False)))

    if name == "spike_package_create":
        src_artifacts: dict[str, bytes] = {}
        if args.get("pcb_path"):
            pcb = _guard_read_path(str(args["pcb_path"]), allowed_roots)
            design, src_artifacts = pkg_io.design_from_kicad_pcb(pcb, name=str(args["name"]))
        elif isinstance(args.get("design"), Mapping):
            design = pkg_io.coerce_spider_v2(args["design"], name=str(args["name"]))
        else:
            raise ValueError("Provide either 'pcb_path' or 'design'.")
        receipt = pkg_io.maybe_write_mcp_spike_package(
            args,
            name=str(args["name"]),
            design=design,
            results=dict(args.get("results") or {"contract": "spike/results-index/v1"}),
            source_artifacts=src_artifacts or None,
        )
        return {"ok": True, "spike_package": receipt}

    if name == "spike_engine_catalog":
        return {"contract": "spike/engine-catalog/v1", "engines": list(EXTERNAL_ENGINES), "production_qualified": False}

    if name == "spike_engine_probe":
        return probe_external_engines(str(args.get("engine", "all")), repo_root=repo_root)

    probe_map = {
        "spike_gmsh_probe": "gmsh",
        "spike_elmer_probe": "elmer",
        "spike_emerge_probe": "emerge",
        "spike_optycal_probe": "optycal",
    }
    if name in probe_map:
        return probe_external_engines(probe_map[name], repo_root=repo_root)

    ext_dispatch = {
        "spike_gmsh_mesh_pcb": ("spike.gmsh-suite", "gmsh-prepare-pcb"),
        "spike_elmer_thermal": ("spike.elmer-suite", "elmer-thermal-prepare"),
        "spike_emerge_antenna": ("spike.emerge-suite", "emerge-preview"),
        "spike_optycal_radiation": ("spike.optycal-suite", "optycal-preview"),
    }
    if name in ext_dispatch:
        ext_id, default_op = ext_dispatch[name]
        op = str(args.get("operation", default_op))
        reg = _ext_registry(repo_root)
        envelope = reg.invoke(ext_id, op, {"parameters": dict(args.get("parameters") or {})})
        out: dict[str, Any] = {"extension_id": ext_id, "operation": op, "envelope": envelope, "production_qualified": False}
        params = args.get("parameters") or {}
        if args.get("out_spike_path") and isinstance(params, Mapping) and isinstance(params.get("design"), Mapping):
            out["spike_package"] = pkg_io.maybe_write_mcp_spike_package(
                args,
                name=f"{ext_id}-{op}",
                design=params["design"],
                results={"contract": "spike/results-index/v1", "latest_result": out},
            )
        return out

    if name == "spike_multiboard_autolink_discover":
        from python.spike_core.multiboard_autolink import discover_multiboard_links
        from python.spike_core.spider_v2 import AssemblyIRV1

        assembly_raw = args.get("assembly_ir")
        if assembly_raw is None and args.get("package_path"):
            pkg_path = _guard_read_path(str(args["package_path"]), allowed_roots)
            opened = pkg_io.read_project(pkg_path) if hasattr(pkg_io, "read_project") else None
            assembly_raw = opened.get("assembly_ir") if isinstance(opened, Mapping) else None
            if assembly_raw is None:
                from python.spike_core.project_package import read_spike_package
                assembly_raw = read_spike_package(pkg_path, include_members=False).payload.get("assembly_ir")
        if not isinstance(assembly_raw, Mapping):
            raise ValueError("No AssemblyIR v1 found in 'assembly_ir' or 'package_path'.")
        assembly = AssemblyIRV1.from_dict(assembly_raw)
        kwargs: dict[str, Any] = {}
        if "max_distance_mm" in args:
            kwargs["max_distance_mm"] = float(args["max_distance_mm"])
        proposals = discover_multiboard_links(assembly, **kwargs)
        return proposals if isinstance(proposals, dict) else {"proposals": proposals, "production_qualified": False}

    if name == "spike_multiboard_autolink_solve":
        from python.spike_core.multiboard_autolink import apply_autolink_proposals, solve_multiboard_pi_si
        from python.spike_core.spider_v2 import AssemblyIRV1

        assembly = AssemblyIRV1.from_dict(args["assembly_ir"])
        if args.get("proposals"):
            assembly = apply_autolink_proposals(assembly, args["proposals"])
        solved = solve_multiboard_pi_si(assembly, args["study_request"])
        out = solved if isinstance(solved, dict) else {"result": solved}
        out.setdefault("production_qualified", False)
        return out

    quick_map = {
        "spike_quick_pi": ("quick-pi", "capabilities"),
        "spike_quick_therm": ("quick-therm", "capabilities"),
        "spike_quick_emerge": ("quick-emerge", "probe"),
        "spike_quick_si": ("quick-si", "protocol_profiles"),
        "spike_quick_trace_z0": ("quick-trace-z0", "compute"),
        "spike_quick_multiboard": ("quick-multiboard", "discover"),
    }
    if name in quick_map:
        from .quick_suite_bridge import dispatch_quick_suite

        suite, default_mode = quick_map[name]
        if suite == "quick-trace-z0":
            return dispatch_quick_suite(suite, "compute", args, repo_root=repo_root, allowed_roots=allowed_roots)
        return dispatch_quick_suite(
            suite,
            str(args.get("mode", default_mode)),
            dict(args.get("params") or {}),
            repo_root=repo_root,
            allowed_roots=allowed_roots,
        )

    return None


def refined_resources_list(repo_root: Path, package_dirs: Sequence[Path] = ()) -> list[dict[str, Any]]:
    """Return dynamic public MCP resources (engines, examples, discovered .spike packages)."""
    items: list[dict[str, Any]] = [
        {
            "uri": ENGINES_URI,
            "name": "SPIKE External Engines",
            "description": "Catalog and license boundaries for opt-in Gmsh 5.0.0, Elmer FEM, EMerge 3.0.10, and Optycal 0.2.0.",
            "mimeType": "application/json",
        },
        {
            "uri": EXAMPLES_URI,
            "name": "SPIKE Public Examples",
            "description": "Index of public SPIKE examples and v3 .spike showcase packages.",
            "mimeType": "application/json",
        },
    ]
    seen: set[str] = set()
    for pdir in package_dirs:
        if not pdir.is_dir():
            continue
        for sp in sorted(pdir.glob("*.spike")):
            resolved = str(sp.resolve()).replace("\\", "/")
            if resolved in seen:
                continue
            seen.add(resolved)
            items.append({
                "uri": f"{PACKAGE_URI_PREFIX}{resolved}",
                "name": sp.name,
                "description": f"Native SPIKE v3 package ({sp.stat().st_size} bytes).",
                "mimeType": "application/json",
            })
    return items


def refined_resources_read(
    uri: str,
    *,
    repo_root: Path,
    allowed_roots: tuple[Path, ...],
    package_dirs: Sequence[Path] = (),
) -> dict[str, Any] | None:
    """Read a refined MCP resource URI; returns ``None`` if URI is not owned here."""
    if uri == ENGINES_URI:
        payload = {"contract": "spike/engine-catalog/v1", "engines": list(EXTERNAL_ENGINES), "production_qualified": False}
        return {"contents": [{"uri": uri, "mimeType": "application/json", "text": json.dumps(payload, separators=(",", ":"))}]}
    if uri == EXAMPLES_URI:
        examples_dir = repo_root / "examples"
        folders = sorted(p.name for p in examples_dir.iterdir() if p.is_dir()) if examples_dir.is_dir() else []
        pkgs = [
            {"name": sp.name, "path": str(sp.resolve()), "size_bytes": sp.stat().st_size}
            for pdir in package_dirs if pdir.is_dir()
            for sp in sorted(pdir.glob("*.spike"))
        ]
        payload = {"contract": "spike/examples-index/v1", "example_folders": folders, "spike_packages": pkgs}
        return {"contents": [{"uri": uri, "mimeType": "application/json", "text": json.dumps(payload, separators=(",", ":"))}]}
    if uri.startswith(PACKAGE_URI_PREFIX):
        raw_path = unquote(uri[len(PACKAGE_URI_PREFIX):])
        target = _guard_read_path(raw_path, allowed_roots)
        info = _load_package_io().verify_spike_package(target, require_results=False)
        return {"contents": [{"uri": uri, "mimeType": "application/json", "text": json.dumps(info, separators=(",", ":"))}]}
    return None


def refined_prompts_list() -> dict[str, Any]:
    return {
        "prompts": [
            {
                "name": p["name"],
                "title": p["title"],
                "description": p["description"],
                "arguments": p["arguments"],
            }
            for p in GUIDED_PROMPTS
        ]
    }


def refined_prompts_get(name: str, arguments: Mapping[str, Any] | None = None) -> dict[str, Any]:
    prompt = next((p for p in GUIDED_PROMPTS if p["name"] == name), None)
    if prompt is None:
        raise ValueError(f"Unknown prompt: {name}")
    supplied = dict(arguments or {})
    values = {arg["name"]: str(supplied.get(arg["name"]) or "<provide path>") for arg in prompt["arguments"]}
    text = prompt["template"].format(**values)
    return {
        "description": prompt["description"],
        "messages": [{"role": "user", "content": {"type": "text", "text": text}}],
    }
