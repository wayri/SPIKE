# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 wayri
"""Refined modular CLI subcommand groups for Public SPIKE.

Provides first-class subcommand groups designed to wire into
``python/spike_core/cli.py`` via a minimal 10-line hook:

  - ``package {inspect, verify, create}`` (native ``spike-project-package/v3``)
  - ``engine {list, probe}`` (Gmsh 5.0.0, Elmer FEM, EMerge 3.0.10, Optycal 0.2.0)
  - ``antenna {emerge, optycal}``
  - ``thermal-elmer``
  - ``batch`` (sequential JSON workflow with optional ``--out-spike``)

Flat-layout compatible with public ``wayri/SPIKE`` and zero proprietary imports.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import sys
from typing import Any, Mapping, Sequence

EXTERNAL_ENGINES: tuple[dict[str, Any], ...] = (
    {
        "id": "gmsh",
        "extension_id": "spike.gmsh-suite",
        "name": "Gmsh Volume Mesher",
        "preferred_version": "5.0.0",
        "legacy_fallback": "4.15.2",
        "license": "GPL-2.0-or-later standalone SDK; AGPL-3.0-or-later PyPI wheel (isolated external process)",
        "probe_contribution": "gmsh-probe",
        "contributions": ["gmsh-probe", "gmsh-probe-v2", "gmsh-prepare-pcb", "gmsh-mesh-pcb", "gmsh-mesh-assembly"],
        "capabilities": ["pcb_volume_mesh", "assembly_thermal_mesh", "pdel3d", "rtree3d", "msh_4_2"],
    },
    {
        "id": "elmer",
        "extension_id": "spike.elmer-suite",
        "name": "Elmer FEM Suite",
        "preferred_version": "26.2",
        "license": "GPL-2.0-or-later / LGPL-2.1 (isolated external process)",
        "probe_contribution": "elmer-probe",
        "contributions": ["elmer-probe", "elmer-thermal-prepare", "elmer-thermal-run", "elmer-multiphysics-prepare", "elmer-multiphysics-run"],
        "capabilities": ["steady_thermal_fem", "multiphysics_thermal_structural"],
    },
    {
        "id": "emerge",
        "extension_id": "spike.emerge-suite",
        "name": "EMerge Full-Wave FEM",
        "preferred_version": "3.0.10",
        "license": "GPL-2.0-or-later (runtime may pull AGPL-3.0-or-later / Intel MKL; isolated external process)",
        "probe_contribution": "emerge-probe",
        "contributions": ["emerge-probe", "emerge-gerber-import", "emerge-preview", "emerge-mesh-preview", "emerge-mesh", "emerge-gerber-design", "emerge-radiation", "emerge-si"],
        "capabilities": ["s_parameters", "patch_antenna_radiation", "gerber_em_mesh", "high_speed_si"],
    },
    {
        "id": "optycal",
        "extension_id": "spike.optycal-suite",
        "name": "Optycal Physical Optics",
        "preferred_version": "0.2.0",
        "license": "MIT (beta; isolated external process)",
        "probe_contribution": "optycal-probe",
        "contributions": ["optycal-probe", "optycal-preview", "optycal-radiation"],
        "capabilities": ["physical_optics_scattering", "antenna_structural_interference", "far_field_pattern"],
    },
)

ENGINE_BY_ID: dict[str, dict[str, Any]] = {entry["id"]: entry for entry in EXTERNAL_ENGINES}
ELMER_PHYSICS_MODES: tuple[str, ...] = (
    "thermal",
    "transient_thermal",
    "elasticity",
    "modal",
    "thermoelastic",
    "electrothermal",
    "electrostatics",
    "magnetostatics",
    "eddy_current",
    "navier_stokes_cht",
    "acoustics",
)
ELMER_PHYSICS_DESCRIPTIONS: dict[str, str] = {
    "thermal": "Steady-state heat conduction with volumetric sources and Robin convection.",
    "transient_thermal": "Time-dependent heat conduction (requires extended transient SIF compiler).",
    "elasticity": "Linear static structural mechanics.",
    "modal": "Eigenmode / natural frequency structural analysis (requires extended modal SIF compiler).",
    "thermoelastic": "One-way or coupled thermal-stress structural analysis.",
    "electrothermal": "Coupled Joule heating and thermal conduction (requires extended electrothermal SIF compiler).",
    "electrostatics": "Electrostatic scalar potential and electric field analysis.",
    "magnetostatics": "Magnetostatic vector/scalar potential and magnetic flux analysis.",
    "eddy_current": "Harmonic eddy-current / induction heating analysis (requires extended eddy-current SIF compiler).",
    "navier_stokes_cht": "Conjugate heat transfer / Navier-Stokes flow coupling (requires extended CHT SIF compiler).",
    "acoustics": "Helmholtz / acoustic wave analysis (requires extended acoustics SIF compiler).",
}
QUICK_COMMANDS = frozenset({"quick-pi", "quick-therm", "quick-emerge", "quick-si", "quick-trace-z0", "quick-multiboard"})
REFINED_COMMANDS = frozenset({"package", "engine", "antenna", "gmsh", "elmer", "thermal-elmer", "batch"}) | QUICK_COMMANDS


def elmer_physics_catalog() -> dict[str, Any]:
    """Return all 11 ElmerFEM physics modes annotated with live adapter compilation support."""
    try:
        from python.spike_core.elmer.thermal_case import SUPPORTED_PHYSICS as adapter_supported
    except ImportError:
        adapter_supported = ("thermal", "elasticity", "electrostatics", "magnetostatics", "thermoelastic")
    supported_set = frozenset(adapter_supported)
    modes = [
        {
            "physics": mode,
            "description": ELMER_PHYSICS_DESCRIPTIONS[mode],
            "adapter_implemented": mode in supported_set,
            "model_status": "experimental" if mode in supported_set else "unsupported",
            "production_qualified": False,
        }
        for mode in ELMER_PHYSICS_MODES
    ]
    return {
        "contract": "spike/elmer-physics-catalog/v1",
        "extension_id": "spike.elmer-suite",
        "mode_count": len(modes),
        "adapter_supported_physics": list(adapter_supported),
        "modes": modes,
        "opt_in_required": True,
        "model_status": "experimental",
        "production_qualified": False,
    }


def _load_package_io() -> Any:
    try:
        from python.spike_core import spike_package_io  # type: ignore[import-not-found]
        return spike_package_io
    except ImportError:
        pass
    candidate = Path(__file__).resolve().parents[2] / "spike_format" / "spike_package_io.py"
    if not candidate.is_file():
        raise RuntimeError(f"spike_package_io.py not found in python.spike_core or {candidate}")
    spec = importlib.util.spec_from_file_location("python.spike_core.spike_package_io", candidate)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load spike_package_io from {candidate}")
    module = importlib.util.module_from_spec(spec)
    sys.modules["python.spike_core.spike_package_io"] = module
    spec.loader.exec_module(module)
    return module


def _repo_root(override: Path | None = None) -> Path:
    if override is not None:
        return override.resolve()
    import python.spike_core as spike_core
    return Path(spike_core.__file__).resolve().parents[2]


def _extension_registry(repo_root: Path) -> Any:
    from python.spike_core.extensions import ExtensionRegistry

    ext_root = repo_root / "extensions"
    registry = ExtensionRegistry()
    if ext_root.is_dir():
        registry.discover([ext_root], trusted_roots=[ext_root])
    return registry


def _read_json_object(path: Path, max_bytes: int = 16 * 1024 * 1024) -> dict[str, Any]:
    resolved = path.resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"JSON file not found: {resolved}")
    if resolved.stat().st_size > max_bytes:
        raise ValueError(f"JSON file exceeds {max_bytes} bytes: {resolved}")
    data = json.loads(resolved.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object in {resolved}")
    return data


def probe_external_engines(engine_id: str = "all", *, repo_root: Path | None = None) -> dict[str, Any]:
    """Probe one or all 4 opt-in external engines without modifying host state."""
    root = _repo_root(repo_root)
    registry = _extension_registry(root)
    catalog_by_id = {entry["id"]: entry for entry in registry.catalog()}
    targets = list(EXTERNAL_ENGINES) if engine_id == "all" else [ENGINE_BY_ID[engine_id]]
    results: list[dict[str, Any]] = []
    for engine in targets:
        ext_id = engine["extension_id"]
        entry = catalog_by_id.get(ext_id)
        item: dict[str, Any] = {
            "id": engine["id"],
            "extension_id": ext_id,
            "name": engine["name"],
            "preferred_version": engine["preferred_version"],
            "license": engine["license"],
            "extension_installed": entry is not None,
            "extension_trusted": bool(entry and entry.get("trusted")),
            "extension_state": entry.get("state") if entry else "missing",
            "available": False,
            "probe": None,
            "error": None,
        }
        if entry and entry.get("trusted"):
            try:
                env = registry.invoke(ext_id, engine["probe_contribution"], {"parameters": {}})
                data = env.get("data") if isinstance(env, Mapping) else None
                item["probe"] = data
                item["available"] = bool(
                    isinstance(data, Mapping)
                    and (data.get("available") is True or (isinstance(data.get("runtime"), Mapping) and data["runtime"].get("available") is True))
                )
            except Exception as exc:
                item["error"] = f"{type(exc).__name__}: {exc}"
        results.append(item)
    return {
        "contract": "spike/engine-probe/v1",
        "repo_root": str(root),
        "engine_count": len(results),
        "engines": results,
        "production_qualified": False,
    }


def _invoke_engine_action(
    extension_id: str,
    contribution_id: str,
    request_payload: dict[str, Any] | None,
    *,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    root = _repo_root(repo_root)
    registry = _extension_registry(root)
    params = {} if request_payload is None else {"request": request_payload}
    envelope = registry.invoke(extension_id, contribution_id, {"parameters": params})
    return {
        "contract": "spike/cli-engine-result/v1",
        "extension_id": extension_id,
        "contribution_id": contribution_id,
        "envelope": envelope,
        "production_qualified": False,
    }


def register_refined_subparsers(subparsers: argparse._SubParsersAction[Any]) -> None:
    """Attach the refined public subcommand groups to a SPIKE CLI parser."""
    # 1. package {inspect, verify, create}
    pkg = subparsers.add_parser("package", help="Inspect, verify, or create native v3 .spike archives.")
    pkg_sub = pkg.add_subparsers(dest="package_action", required=True)

    p_insp = pkg_sub.add_parser("inspect", help="Inspect manifest, members, boards, and results of a .spike package.")
    p_insp.add_argument("path", type=Path)

    p_ver = pkg_sub.add_parser("verify", help="Verify manifest/member SHA-256 and schema contracts of a .spike package.")
    p_ver.add_argument("path", type=Path)
    p_ver.add_argument("--require-results", action="store_true")

    p_create = pkg_sub.add_parser("create", help="Create a native v3 .spike package from a KiCad PCB or SpiDeR JSON.")
    p_create.add_argument("--name", required=True)
    src_grp = p_create.add_mutually_exclusive_group(required=True)
    src_grp.add_argument("--pcb", type=Path)
    src_grp.add_argument("--design-json", type=Path)
    p_create.add_argument("--results-json", type=Path, default=None)
    p_create.add_argument("--out-spike", type=Path, required=True)
    p_create.add_argument("--spike-profile", choices=("portable_project", "result_bundle"), default="portable_project")

    # 2. engine {list, probe}
    eng = subparsers.add_parser("engine", help="List or probe opt-in external engines (Gmsh 5, Elmer, EMerge, Optycal).")
    eng_sub = eng.add_subparsers(dest="engine_action", required=True)
    eng_sub.add_parser("list", help="List supported opt-in external engines and their licenses.")
    e_probe = eng_sub.add_parser("probe", help="Probe installed external engine runtimes without solving.")
    e_probe.add_argument("--engine", choices=("all", "gmsh", "elmer", "emerge", "optycal"), default="all")

    # 3. antenna {emerge, optycal}
    ant = subparsers.add_parser("antenna", help="Run opt-in EMerge or Optycal antenna/scattering workflows.")
    ant_sub = ant.add_subparsers(dest="antenna_engine", required=True)
    for eng_name, choices in (("emerge", ("probe", "preview", "mesh", "radiation", "si")), ("optycal", ("probe", "preview", "radiation"))):
        ap = ant_sub.add_parser(eng_name, help=f"Invoke {eng_name} extension contribution.")
        ap.add_argument("--action", choices=choices, default="probe")
        ap.add_argument("--request", type=Path, default=None)
        ap.add_argument("--out-spike", type=Path, default=None)
        ap.add_argument("--spike-profile", choices=("portable_project", "result_bundle"), default="portable_project")

    # 4. gmsh
    gm = subparsers.add_parser("gmsh", help="Probe or run opt-in Gmsh 5.0.0 PCB, STEP, and assembly meshing workflows.")
    gm.add_argument("--action", choices=("probe", "prepare-pcb", "mesh-pcb", "mesh-step", "mesh-assembly"), default="probe")
    gm.add_argument("--input", type=Path, default=None, help="Input JSON request or STEP geometry path.")
    gm.add_argument("--order", type=int, choices=(1, 2), default=1, help="Tetrahedral element order (1=TET4, 2=TET10).")
    gm.add_argument("--algo", choices=("delaunay", "hxt", "pdel3d"), default="pdel3d", help="3D meshing algorithm.")
    gm.add_argument("--export-msh", type=Path, default=None, help="Optional .msh export path.")
    gm.add_argument("--out-spike", type=Path, default=None)
    gm.add_argument("--spike-profile", choices=("portable_project", "result_bundle"), default="portable_project")

    # 5. elmer (first-class) + legacy thermal-elmer alias
    el = subparsers.add_parser("elmer", help="Probe, list physics modes, prepare, or run opt-in Elmer FEM studies.")
    el.add_argument(
        "--action",
        choices=("probe", "list-physics", "thermal-prepare", "thermal-run", "multiphysics-prepare", "multiphysics-run"),
        default="probe",
    )
    el.add_argument("--input", type=Path, default=None, help="Input JSON case/study request.")
    el.add_argument("--opt-in", action="store_true", help="Explicitly opt in to executing external ElmerSolver.")
    el.add_argument("--expected-executable-sha256", default="", help="Required 64-hex SHA-256 pin for run actions.")
    el.add_argument("--timeout-seconds", type=int, default=60)
    el.add_argument("--out-spike", type=Path, default=None)
    el.add_argument("--spike-profile", choices=("portable_project", "result_bundle"), default="portable_project")

    # 5b. thermal-elmer (legacy alias kept intact)
    te = subparsers.add_parser("thermal-elmer", help="Probe, prepare, or run opt-in Elmer FEM thermal studies.")
    te.add_argument("--action", choices=("probe", "prepare", "run"), default="probe")
    te.add_argument("--request", type=Path, default=None)
    te.add_argument("--out-spike", type=Path, default=None)
    te.add_argument("--spike-profile", choices=("portable_project", "result_bundle"), default="portable_project")

    # 5. batch
    bt = subparsers.add_parser("batch", help="Validate or run a sequential spike/headless-workflow/v1 batch manifest.")
    bt.add_argument("--manifest", type=Path, required=True)
    bt.add_argument("--dry-run", action="store_true")
    bt.add_argument("--timeout-seconds", type=float, default=120.0)
    bt.add_argument("--out-spike", type=Path, default=None)
    bt.add_argument("--spike-profile", choices=("portable_project", "result_bundle"), default="portable_project")

    # 6. WayriCAD Quick Suite parity commands
    for qcmd, modes, default_mode in (
        ("quick-pi", ("capabilities", "preflight", "dc", "return_path", "cap_eval", "smps", "pwm_electrothermal"), "capabilities"),
        ("quick-therm", ("capabilities", "validate", "estimate", "assembly_links", "elmer_probe"), "capabilities"),
        ("quick-emerge", ("probe", "preview", "mesh", "radiation", "si", "optycal_probe", "optycal_radiation"), "probe"),
        ("quick-si", ("catalog", "workflow", "harness_si", "harness_mtl", "protocol_profiles"), "protocol_profiles"),
        ("quick-multiboard", ("discover", "solve"), "discover"),
    ):
        qp = subparsers.add_parser(qcmd, help=f"WayriCAD Quick Suite parity entrypoint: {qcmd}.")
        qp.add_argument("--mode", choices=modes, default=default_mode)
        qp.add_argument("--request", type=Path, default=None)
        qp.add_argument("--out-spike", type=Path, default=None)
        qp.add_argument("--spike-profile", choices=("portable_project", "result_bundle"), default="portable_project")

    qz = subparsers.add_parser("quick-trace-z0", help="Quasi-static cross-section Z0 calculator (microstrip/stripline/cpw/cpwg/coupled_stripline).")
    qz.add_argument("--topology", required=True)
    qz.add_argument("--width-mm", type=float, required=True)
    qz.add_argument("--er", type=float, required=True)
    qz.add_argument("--thickness-mm", type=float, default=0.035)
    qz.add_argument("--height-mm", type=float, default=None)
    qz.add_argument("--plane-spacing-mm", type=float, default=None)
    qz.add_argument("--slot-mm", type=float, default=None)
    qz.add_argument("--gap-mm", type=float, default=None)


def dispatch_refined(args: argparse.Namespace, *, repo_root: Path | None = None) -> tuple[dict[str, Any], int] | None:
    """Dispatch refined commands. Returns ``None`` when ``args.command`` is not owned here."""
    cmd = getattr(args, "command", None)
    if cmd not in REFINED_COMMANDS:
        return None
    pkg_io = _load_package_io()

    if cmd == "package":
        if args.package_action == "inspect":
            return pkg_io.verify_spike_package(args.path, require_results=False), 0
        if args.package_action == "verify":
            return pkg_io.verify_spike_package(args.path, require_results=bool(args.require_results)), 0
        if args.package_action == "create":
            source_artifacts: dict[str, bytes] = {}
            if args.pcb is not None:
                design, source_artifacts = pkg_io.design_from_kicad_pcb(args.pcb, name=args.name)
            else:
                design = pkg_io.coerce_spider_v2(_read_json_object(args.design_json), name=args.name)
            results = _read_json_object(args.results_json) if args.results_json else {"contract": "spike/results-index/v1"}
            receipt = pkg_io.maybe_write_cli_spike_package(
                args,
                name=args.name,
                design=design,
                results=results,
                source_artifacts=source_artifacts or None,
            )
            return {"ok": True, "spike_package": receipt}, 0

    if cmd == "engine":
        if args.engine_action == "list":
            return {"contract": "spike/engine-catalog/v1", "engines": list(EXTERNAL_ENGINES), "production_qualified": False}, 0
        return probe_external_engines(args.engine, repo_root=repo_root), 0

    if cmd == "antenna":
        req = _read_json_object(args.request) if args.request else None
        ext_id = "spike.emerge-suite" if args.antenna_engine == "emerge" else "spike.optycal-suite"
        contrib = f"{args.antenna_engine}-{args.action}"
        out = _invoke_engine_action(ext_id, contrib, None if args.action == "probe" else req, repo_root=repo_root)
        if getattr(args, "out_spike", None) and isinstance(req, dict) and isinstance(req.get("design"), dict):
            out["spike_package"] = pkg_io.maybe_write_cli_spike_package(
                args,
                name=f"{args.antenna_engine}-{args.action}",
                design=req["design"],
                results={"contract": "spike/results-index/v1", "latest_result": out},
            )
        return out, 0

    if cmd == "gmsh":
        action = args.action
        if action == "probe":
            return _invoke_engine_action("spike.gmsh-suite", "gmsh-probe", None, repo_root=repo_root), 0
        if args.input is None:
            raise ValueError(f"gmsh --action {action} requires --input <json|step>.")
        if action == "mesh-step":
            input_path = args.input.resolve()
            if input_path.suffix.lower() == ".json":
                req = _read_json_object(input_path)
            else:
                req = {"step_path": str(input_path)}
            mesh_opts = dict(req.get("mesh_options") or {})
            mesh_opts.setdefault("order", int(args.order))
            mesh_opts.setdefault("algo", str(args.algo))
            if args.export_msh is not None:
                mesh_opts["export_msh_path"] = str(args.export_msh.resolve())
            req["mesh_options"] = mesh_opts
            root = _repo_root(repo_root)
            registry = _extension_registry(root)
            try:
                envelope = registry.invoke("spike.gmsh-suite", "gmsh-mesh-step", {"parameters": {"request": req}})
                return {
                    "contract": "spike/cli-engine-result/v1",
                    "extension_id": "spike.gmsh-suite",
                    "contribution_id": "gmsh-mesh-step",
                    "envelope": envelope,
                    "solved": False,
                    "model_status": "experimental",
                    "production_qualified": False,
                }, 0
            except Exception as exc:
                return {
                    "contract": "spike/cli-engine-result/v1",
                    "extension_id": "spike.gmsh-suite",
                    "contribution_id": "gmsh-mesh-step",
                    "status": "unsupported",
                    "model_status": "unsupported",
                    "solved": False,
                    "production_qualified": False,
                    "request_summary": {
                        "order": mesh_opts["order"],
                        "algo": mesh_opts["algo"],
                        "export_msh_path": mesh_opts.get("export_msh_path", ""),
                    },
                    "reason": f"gmsh-mesh-step is not yet registered in spike.gmsh-suite: {exc}",
                }, 0
        req = _read_json_object(args.input)
        mesh_opts = dict(req.get("mesh_options") or {})
        mesh_opts.setdefault("order", int(args.order))
        mesh_opts.setdefault("algo", str(args.algo))
        if args.export_msh is not None:
            mesh_opts["export_msh_path"] = str(args.export_msh.resolve())
        req["mesh_options"] = mesh_opts
        contrib = f"gmsh-{action}"
        out = _invoke_engine_action("spike.gmsh-suite", contrib, req, repo_root=repo_root)
        if getattr(args, "out_spike", None) and isinstance(req.get("design"), dict):
            out["spike_package"] = pkg_io.maybe_write_cli_spike_package(
                args,
                name=f"gmsh-{action}",
                design=req["design"],
                results={"contract": "spike/results-index/v1", "latest_result": out},
            )
        return out, 0

    if cmd == "elmer":
        action = args.action
        if action == "list-physics":
            return elmer_physics_catalog(), 0
        if action == "probe":
            return _invoke_engine_action("spike.elmer-suite", "elmer-probe", None, repo_root=repo_root), 0
        if args.input is None:
            raise ValueError(f"elmer --action {action} requires --input <json>.")
        req = _read_json_object(args.input)
        contrib = f"elmer-{action}"
        params: dict[str, Any] = {"request": req}
        if action.endswith("-run"):
            params["opt_in"] = bool(args.opt_in)
            params["expected_executable_sha256"] = str(args.expected_executable_sha256 or "")
            params["timeout_seconds"] = int(args.timeout_seconds)
        root = _repo_root(repo_root)
        registry = _extension_registry(root)
        envelope = registry.invoke("spike.elmer-suite", contrib, {"parameters": params})
        out = {
            "contract": "spike/cli-engine-result/v1",
            "extension_id": "spike.elmer-suite",
            "contribution_id": contrib,
            "envelope": envelope,
            "model_status": "experimental",
            "production_qualified": False,
        }
        if getattr(args, "out_spike", None) and isinstance(req.get("design"), dict):
            out["spike_package"] = pkg_io.maybe_write_cli_spike_package(
                args,
                name=f"elmer-{action}",
                design=req["design"],
                results={"contract": "spike/results-index/v1", "latest_result": out},
            )
        return out, 0

    if cmd == "thermal-elmer":
        req = _read_json_object(args.request) if args.request else None
        contrib = "elmer-probe" if args.action == "probe" else f"elmer-thermal-{args.action}"
        out = _invoke_engine_action("spike.elmer-suite", contrib, None if args.action == "probe" else req, repo_root=repo_root)
        if getattr(args, "out_spike", None) and isinstance(req, dict) and isinstance(req.get("design"), dict):
            out["spike_package"] = pkg_io.maybe_write_cli_spike_package(
                args,
                name=f"elmer-{args.action}",
                design=req["design"],
                results={"contract": "spike/results-index/v1", "latest_result": out},
            )
        return out, 0

    if cmd == "batch":
        manifest = _read_json_object(args.manifest)
        if manifest.get("contract") != "spike/headless-workflow/v1":
            raise ValueError("Batch manifest must declare contract 'spike/headless-workflow/v1'.")
        steps = manifest.get("steps")
        if not isinstance(steps, list) or not steps or len(steps) > 64:
            raise ValueError("Batch manifest steps must contain 1..64 entries.")
        if args.dry_run:
            return {
                "contract": "spike/headless-workflow/v1",
                "mode": "dry_run",
                "step_count": len(steps),
                "step_methods": [s.get("method") for s in steps if isinstance(s, dict)],
                "executed": False,
            }, 0
        from python.spike_core.headless import run_workflow

        result = run_workflow(manifest, float(args.timeout_seconds))
        return result, 0 if result.get("ok") else 2

    if cmd in QUICK_COMMANDS:
        try:
            from .quick_suite_bridge import dispatch_quick_suite
        except ImportError:
            if str(Path(__file__).resolve().parent) not in sys.path:
                sys.path.insert(0, str(Path(__file__).resolve().parent))
            from quick_suite_bridge import dispatch_quick_suite  # type: ignore[no-redef]

        root = _repo_root(repo_root)
        if cmd == "quick-trace-z0":
            params = {
                "topology": args.topology,
                "width_mm": args.width_mm,
                "er": args.er,
                "thickness_mm": args.thickness_mm,
            }
            for k in ("height_mm", "plane_spacing_mm", "slot_mm", "gap_mm"):
                v = getattr(args, k, None)
                if v is not None:
                    params[k] = v
            return dispatch_quick_suite(cmd, "compute", params, repo_root=root, allowed_roots=(root, Path.cwd().resolve())), 0
        req = _read_json_object(args.request) if getattr(args, "request", None) else {}
        return dispatch_quick_suite(cmd, args.mode, req, repo_root=root, allowed_roots=(root, Path.cwd().resolve())), 0

    return None


def format_summary(payload: Mapping[str, Any]) -> str:
    """Render a compact human-readable one-screen summary for ``--summary``."""
    lines: list[str] = []
    for key in ("contract", "ok", "format", "profile", "package_id", "size_bytes", "member_count", "board_count", "has_results", "engine_count"):
        if key in payload:
            lines.append(f"{key}: {payload[key]}")
    if isinstance(payload.get("engines"), list):
        for eng in payload["engines"]:
            if isinstance(eng, Mapping):
                status = eng.get("available", eng.get("preferred_version"))
                lines.append(f"  - {eng.get('id')}: {eng.get('name')} ({status})")
    if isinstance(payload.get("spike_package"), Mapping):
        sp = payload["spike_package"]
        lines.append(f"spike_package: {sp.get('path')} ({sp.get('size_bytes')} B)")
    return "\n".join(lines) if lines else json.dumps(payload, indent=2)


def build_standalone_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="spike-refined", description="Public SPIKE refined CLI commands")
    parser.add_argument("--repo-root", type=Path, default=None)
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit compact JSON (default).")
    parser.add_argument("--summary", action="store_true", help="Emit concise human-readable summary.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    register_refined_subparsers(subparsers)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_standalone_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    if args.repo_root is not None and str(args.repo_root.resolve()) not in sys.path:
        sys.path.insert(0, str(args.repo_root.resolve()))
    try:
        dispatched = dispatch_refined(args, repo_root=args.repo_root)
        if dispatched is None:
            raise ValueError(f"Unsupported command: {args.command}")
        result, code = dispatched
        if args.summary and not args.as_json:
            print(format_summary(result))
        else:
            print(json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(",", ":")))
        return code
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc), "type": type(exc).__name__}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
