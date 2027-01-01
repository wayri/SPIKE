"""Discovery-only metadata for external engines without executable adapters."""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Any, Dict, Iterable, List

from .openfoam_runtime import detect_openfoam_runtime
from .runtime_locations import elmer_runtime_candidates, gmsh_runtime_candidates
from .solver_state import registered_solver_path
from .sparselizard_adapter import discover_sparselizard_adapter
from .sparselizard_runtime import detect_sparselizard_runtime
from .sparselizard_validation import evaluate_sparselizard_validation


def _app_root() -> Path:
    configured = os.environ.get("SPIKE_HOME", "").strip()
    if configured:
        return Path(configured).expanduser().resolve()
    return Path(__file__).resolve().parents[2]


def _find(names: Iterable[str], configured: str = "", extra_roots: Iterable[Path] = ()) -> str:
    roots: List[Path] = []
    if configured:
        candidate = Path(configured).expanduser()
        if candidate.is_file():
            return str(candidate.resolve())
        if candidate.is_dir():
            roots.append(candidate)
    roots.extend(Path(root) for root in extra_roots if str(root))
    for name in names:
        found = shutil.which(name)
        if found:
            return str(Path(found).resolve())
        for root in roots:
            for candidate in (root / name, root / "bin" / name):
                if candidate.is_file():
                    return str(candidate.resolve())
    return ""


def _registered(engine_id: str, environment_name: str = "") -> str:
    value = registered_solver_path(engine_id)
    if value:
        return value
    return os.environ.get(environment_name, "").strip() if environment_name else ""


def _sparselizard() -> Dict[str, Any]:
    configured = _registered("external.sparselizard", "SPIKE_SPARSELIZARD_ADAPTER")
    root = Path(configured).expanduser() if configured else None
    discovery = discover_sparselizard_adapter(executable=configured or None)
    runtime = detect_sparselizard_runtime()
    qualification = evaluate_sparselizard_validation()
    adapter = discovery.executable if discovery.available else ""
    library = "" if adapter else _find(("sparselizard.lib", "libsparselizard.a", "libsparselizard.so", "libsparselizard.dylib"), configured)
    source_ready = bool(
        root and root.is_dir() and (root / "CMakeLists.txt").is_file() and (root / "src").is_dir()
    )
    if adapter:
        interface = "spike_sparselizard_adapter_v1"
        location = adapter
        state = "adapter_ready_unvalidated"
        reason = "The bounded SPIKE adapter is runnable; imported results still require convergence, passivity, reciprocity, digest binding, and validation evidence."
    elif library:
        interface = "cxx_library"
        location = library
        state = "configured_library_adapter_pending"
        reason = "The sparseLizard library is detected; case preparation and strict result import exist, but the exact process adapter executable is missing."
    elif source_ready:
        interface = "cxx_source_tree"
        location = str(root.resolve())
        state = "configured_source_adapter_pending"
        reason = "A sparseLizard source tree is registered; case preparation and strict result import exist, but the exact process adapter build and validation remain required."
    elif runtime["available"]:
        interface = "spike_sparselizard_native_runtime_v1"
        location = runtime["executable"]
        state = "runtime_verified_adapter_pending"
        reason = (
            "The native Windows sparseLizard runtime passed its DC FEM integrity fixture. "
            "SpiDeR case translation and strict result import are implemented, but this runtime does not yet expose "
            "the fixed PCB run protocol; PETSc/MUMPS registration and PCB validation fixtures remain gated."
        )
    else:
        interface = "spike_external_process_v1"
        location = configured
        state = "unavailable"
        reason = "No exact spike-sparselizard-adapter executable is available. Case preparation remains available; managed download is intentionally disabled."
    return {
        "id": "external.sparselizard",
        "name": "sparseLizard FEM",
        "role": "Process-isolated multiphysics FEM comparison candidate",
        "license": "GPL-2.0-or-later; linked adapter must use GPL-compatible terms",
        "homepage": "https://www.sparselizard.org/",
        "executable": location,
        "state": state,
        "interface": interface,
        "capabilities": [],
        "candidate_capabilities": [
            "dc_conduction", "solid_electrothermal", "electrostatic_capacitance",
            "harmonic_magnetodynamics", "harmonic_maxwell_fields", "lumped_circuit_coupling",
        ],
        "actions": ["detect", "register", "forget_registration", "tune", "prepare", "import_results"] + (["run"] if adapter else []),
        "reason": reason,
        "result_contract": "spike/sparselizard-pcb-result/v1 or spike/pi-multiport-result/v1",
        "trust": "exact_named_process_digest_bound_case_strict_result_validation",
        "model_status": "unvalidated" if adapter else "unsupported",
        "runtime_validation": runtime.get("self_test", {}),
        "runtime_backend": runtime.get("manifest", {}).get("backend", {}),
        "qualification": qualification,
    }


def _flotherm() -> Dict[str, Any]:
    configured = _registered("external.flotherm", "SPIKE_FLOTHERM_HOME")
    location = ""
    if configured:
        candidate = Path(configured).expanduser()
        if candidate.exists():
            location = str(candidate.resolve())
    available = bool(location)
    return {
        "id": "external.flotherm",
        "name": "Simcenter FloTHERM",
        "role": "Customer-licensed electronics cooling and airflow connector candidate",
        "license": "Customer-supplied Siemens license required; no SPIKE connector implemented",
        "homepage": "https://plm.sw.siemens.com/en-US/simcenter/fluids-thermal-simulation/flotherm/",
        "executable": location,
        "state": "licensed_connector_pending" if available else "unavailable",
        "interface": "licensed_vendor_api_pending",
        "capabilities": [],
        "candidate_capabilities": [
            "conjugate_heat_transfer", "airflow", "fans", "enclosures",
            "electronics_cooling", "compact_thermal_models",
        ],
        "actions": ["detect", "register", "forget_registration"] if available else ["detect", "register"],
        "reason": (
            "A customer-provided FloTHERM installation is registered, but the licensed vendor API connector, "
            "case translation, and result validation are not implemented."
            if available else
            "FloTHERM is proprietary and is never bundled or downloaded by SPIKE. Register a customer-licensed "
            "installation after confirming Siemens API and automation entitlements."
        ),
        "result_contract": "spike/external-result/v1 (future licensed connector)",
        "trust": "customer_entitlement_and_vendor_api_required",
        "model_status": "unsupported",
    }


def _elmer() -> Dict[str, Any]:
    """Describe a locally discoverable Elmer FEM runtime and opt-in adapter status.

    The real ``spike.elmer-suite`` opt-in adapter exists as an isolated external
    process. Discovered installations remain ``experimental``, ``opt_in_required``,
    and ``production_qualified: false`` pending explicit SHA-256 pinning and
    independent correlation evidence.
    """
    names = ("ElmerSolver", "ElmerSolver.exe", "elmersolver", "elmersolver.exe")
    grid_names = ("ElmerGrid", "ElmerGrid.exe", "elmergrid", "elmergrid.exe")
    configured = _registered("external.elmer", "SPIKE_ELMER_HOME")
    local_runtime = _app_root() / "runtime" / "external" / "elmer"
    if configured:
        configured_path = Path(configured).expanduser()
        if configured_path.is_file():
            executable = str(configured_path.resolve()) if configured_path.name.lower() in {name.lower() for name in names} else ""
        else:
            executable = _find(names, configured)
    else:
        executable = _find(names, "", (local_runtime,))
        if not executable:
            executable = next(
                (str(cand.resolve()) for cand in elmer_runtime_candidates() if cand.is_file() and not cand.is_symlink()),
                "",
            )
    elmer_grid = ""
    if executable:
        exe_dir = Path(executable).resolve().parent
        for grid_name in grid_names:
            candidate = exe_dir / grid_name
            if candidate.is_file() and not candidate.is_symlink():
                elmer_grid = str(candidate.resolve())
                break
    registered = bool(configured)
    return {
        "id": "external.elmer",
        "name": "Elmer FEM",
        "role": "Opt-in isolated FEM thermal and multiphysics solver via spike.elmer-suite",
        "license": "GPL-2.0-or-later / LGPL-2.1; SPIKE adapter Apache-2.0",
        "homepage": "https://www.elmerfem.org/",
        "executable": executable,
        "elmer_grid_executable": elmer_grid,
        "elmer_grid_available": bool(elmer_grid),
        "adapter": "spike.elmer-suite",
        "opt_in_required": True,
        "production_qualified": False,
        "state": "opt_in_adapter_available" if executable else "unavailable",
        "interface": "spike_elmer_suite_v1" if executable else "spike_external_process_v1",
        "capabilities": [
            "solid_thermal", "volumetric_heat_source", "robin_convection",
            "linear_elasticity", "thermoelastic", "electrostatics", "magnetostatics",
        ] if executable else [],
        "candidate_capabilities": [
            "solid_thermal", "transient_thermal", "linear_elasticity", "modal",
            "thermoelastic", "electrothermal", "electrostatics", "magnetostatics",
            "eddy_current", "navier_stokes_cht", "acoustics",
        ],
        "actions": ["detect", "register", "forget_registration", "prepare", "run"] if executable else ["detect", "register"],
        "reason": (
            "ElmerSolver is detected and wired to the opt-in spike.elmer-suite adapter "
            "(experimental; requires explicit opt_in=true and expected_executable_sha256 pinning). "
            f"ElmerGrid co-located: {'yes' if elmer_grid else 'no'}."
            if executable else
            (
                "An Elmer path is registered, but ElmerSolver was not found at that location."
                if registered else
                "Elmer is not registered or discoverable. Managed download is intentionally disabled."
            )
        ),
        "result_contract": "spike/extension-result/v1 (spike.elmer-suite; opt-in, experimental, production_qualified=false)",
        "trust": "signed_manifest_and_sha256_required",
        "model_status": "experimental" if executable else "unsupported",
    }


def _gmsh() -> Dict[str, Any]:
    from .gmsh_occ_runtime import verify_installation
    configured = _registered("external.gmsh", "SPIKE_GMSH_HOME")
    try:
        info = verify_installation()
        backend_meta: Dict[str, Any] = {
            "default_version": info.get("default_version", "5.0.0"),
            "source": info.get("source", ""),
            "redistribution_approved": bool(info.get("redistribution_approved", False)),
        }
        if info.get("manifest_path"):
            backend_meta["manifest_path"] = info["manifest_path"]
        return {
            "id": "external.gmsh",
            "name": "Gmsh OCC Mesher",
            "role": "Tetrahedral CAD/PCB volume mesher (Gmsh 5.0.0 default; 4.15.2 fallback)",
            "license": "AGPL-3.0-or-later (Gmsh 5.0.0) / GPL-2.0-or-later (4.15.2); SPIKE adapter Apache-2.0",
            "homepage": "https://gmsh.info/",
            "executable": next(iter(info["entry_artifacts"]), ""),
            "version": info["version"],
            "state": "available",
            "interface": "spike_gmsh_occ_runtime_v1",
            "capabilities": ["tetrahedral_pcb_mesh", "retained_assembly_mesh"],
            "candidate_capabilities": ["occ_boolean_fragmentation", "msh42_export", "curvature_sizing"],
            "actions": ["detect", "register", "forget_registration"],
            "trust": "sha256_entry_artifacts_pinned",
            "runtime_backend": backend_meta,
            "reason": f"Gmsh {info['version']} entry artifacts hash-verified via {info['source']}.",
            "model_status": "experimental",
        }
    except ValueError as exc:
        candidates = gmsh_runtime_candidates()
        return {
            "id": "external.gmsh",
            "name": "Gmsh OCC Mesher",
            "role": "Tetrahedral CAD/PCB volume mesher (Gmsh 5.0.0 default; 4.15.2 fallback)",
            "license": "AGPL-3.0-or-later (Gmsh 5.0.0) / GPL-2.0-or-later (4.15.2); SPIKE adapter Apache-2.0",
            "homepage": "https://gmsh.info/",
            "executable": configured,
            "version": "",
            "state": "unavailable",
            "interface": "spike_gmsh_occ_runtime_v1",
            "capabilities": [],
            "candidate_capabilities": ["occ_boolean_fragmentation", "msh42_export", "curvature_sizing"],
            "actions": ["detect", "register", "forget_registration"] if configured else ["detect", "register"],
            "trust": "sha256_entry_artifacts_pinned",
            "runtime_backend": {
                "default_version": "5.0.0",
                "redistribution_approved": False,
                "candidates": [c["path"] for c in candidates[:6]],
            },
            "reason": str(exc),
            "model_status": "unsupported",
        }


def _emerge() -> Dict[str, Any]:
    configured = _registered("external.emerge", "SPIKE_EMERGE_PYTHON")
    executable = _find(("python", "python.exe"), configured) if configured else ""
    return {
        "id": "external.emerge",
        "name": "EMerge FEM",
        "role": "Full-wave finite-element electromagnetic and S-parameter solver",
        "license": "GPL-2.0-or-later (EMerge); AGPL-3.0-or-later (Gmsh 5.0/SPARTA); Intel Simplified Software License (MKL); SPIKE adapter Apache-2.0",
        "homepage": "https://pypi.org/project/emerge/",
        "executable": executable,
        "state": "experimental" if executable else "unavailable",
        "interface": "spike_emerge_extension_v1",
        "capabilities": ["em_fem", "s_parameters", "radiation"] if executable else [],
        "candidate_capabilities": ["em_fem", "s_parameters", "radiation", "si"],
        "actions": ["detect", "register", "forget_registration"] if executable else ["detect", "register"],
        "reason": "" if executable else "EMerge Python runtime is not registered (set SPIKE_EMERGE_PYTHON or register external.emerge).",
        "model_status": "experimental" if executable else "unsupported",
    }


def _optycal() -> Dict[str, Any]:
    configured = _registered("external.optycal", "SPIKE_OPTYCAL_PYTHON")
    executable = _find(("python", "python.exe"), configured) if configured else ""
    return {
        "id": "external.optycal",
        "name": "Optycal",
        "role": "Antenna array and optical/far-field radiation solver",
        "license": "MIT (Optycal 0.2.0); SPIKE adapter Apache-2.0",
        "homepage": "https://pypi.org/project/optycal/",
        "executable": executable,
        "state": "experimental" if executable else "unavailable",
        "interface": "spike_optycal_extension_v1",
        "capabilities": ["antenna_radiation", "far_field"] if executable else [],
        "candidate_capabilities": ["antenna_radiation", "far_field", "array_factor"],
        "actions": ["detect", "register", "forget_registration"] if executable else ["detect", "register"],
        "reason": "" if executable else "Optycal Python runtime is not registered (set SPIKE_OPTYCAL_PYTHON or register external.optycal).",
        "model_status": "experimental" if executable else "unsupported",
    }


def discover_adapter_pending_engines(*, refresh: bool = False) -> List[Dict[str, Any]]:
    openfoam_root = _registered("external.openfoam", "WM_PROJECT_DIR")
    ngspice_root = _registered("external.ngspice", "SPIKE_NGSPICE_HOME")
    fasthenry_root = _registered("external.fasthenry", "SPIKE_FASTHENRY_HOME")
    fastcap_root = _registered("external.fastcap", "SPIKE_FASTCAP_HOME")
    local_runtime = _app_root() / "runtime" / "external"
    openfoam = _find(
        ("foamRun", "foamRun.exe", "chtMultiRegionFoam", "buoyantSimpleFoam"),
        openfoam_root,
        (local_runtime / "openfoam",),
    )
    if refresh:
        detect_openfoam_runtime.cache_clear()
    openfoam_runtime = detect_openfoam_runtime()
    if openfoam:
        openfoam_runtime = {
            "available": True,
            "transport": "native_process",
            "executable": openfoam,
            "version": "",
            "distribution": "",
        }
    ngspice = _find(
        ("ngspice", "ngspice.exe", "ngspice_con.exe"),
        ngspice_root,
        (local_runtime / "Spice64", local_runtime / "ngspice"),
    )
    fasthenry = _find(("fasthenry", "fasthenry.exe", "FastHenry2.exe"), fasthenry_root)
    fastcap = _find(("fastcap", "fastcap.exe", "FastCap2.exe"), fastcap_root)
    return [
        _sparselizard(),
        _elmer(),
        _gmsh(),
        _emerge(),
        _optycal(),
        _flotherm(),
        {
            "id": "external.fasthenry", "name": "FastHenry",
            "role": "Independent quasistatic conductor R/L and impedance comparison",
            "license": "Engine retains its own terms; no SPIKE adapter implemented",
            "homepage": "https://www.fastfieldsolvers.com/", "executable": fasthenry,
            "state": "installed_adapter_pending" if fasthenry else "unavailable",
            "capabilities": [],
            "candidate_capabilities": ["rl_extraction", "skin_effect", "proximity_effect", "impedance_matrix"],
            "actions": ["detect", "export"] if fasthenry else ["detect", "register"],
            "reason": "The normalized result importer is not implemented." if fasthenry else "FastHenry is not installed or discoverable.",
        },
        {
            "id": "external.fastcap", "name": "FastCap",
            "role": "Independent capacitance and potential-coefficient matrix comparison",
            "license": "Engine retains its own terms; no SPIKE adapter implemented",
            "homepage": "https://www.fastfieldsolvers.com/", "executable": fastcap,
            "state": "installed_adapter_pending" if fastcap else "unavailable",
            "capabilities": [],
            "candidate_capabilities": ["capacitance_matrix", "potential_coefficients", "panel_refinement"],
            "actions": ["detect", "export"] if fastcap else ["detect", "register"],
            "reason": "The panel exporter and normalized result importer are not implemented." if fastcap else "FastCap is not installed or discoverable.",
        },
        {
            "id": "external.openfoam", "name": "OpenFOAM",
            "role": "Conjugate thermal and airflow execution/comparison",
            "license": "GPL-3.0-or-later; SPIKE adapter Apache-2.0", "homepage": "https://www.openfoam.com/",
            "executable": openfoam_runtime["executable"],
            "version": openfoam_runtime["version"],
            "state": "installed_case_generator_pending" if openfoam_runtime["available"] else "unavailable",
            "interface": openfoam_runtime["transport"],
            "capabilities": [],
            "candidate_capabilities": ["conjugate_heat_transfer", "airflow", "fans", "enclosures"],
            "actions": ["detect", "register", "tune"] if openfoam_runtime["available"] else ["detect", "register"],
            "reason": "The runtime is installed, but the validated multi-region case generator remains gated." if openfoam_runtime["available"] else "OpenFOAM is not installed or discoverable.",
        },
        {
            "id": "external.ngspice", "name": "ngspice",
            "role": "Circuit DC, AC, and transient co-simulation",
            "license": "Primarily BSD-3-Clause with component exceptions; SPIKE adapter Apache-2.0",
            "homepage": "https://ngspice.sourceforge.io/", "executable": ngspice,
            "state": "available" if ngspice else "unavailable",
            "capabilities": ["dc", "ac", "transient", "explicit_netlist"],
            "actions": ["detect", "run"] if ngspice else ["detect", "register"],
            "reason": "" if ngspice else "ngspice is not installed or discoverable.",
            "model_status": "solver_dependent" if ngspice else "unsupported",
            "validation": "Real RC transient execution is covered; PCB-extracted parasitic/device-model accuracy remains model dependent." if ngspice else "",
        },
    ]
