# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
"""Dual-profile Gmsh runtime discovery helper (external opt-in runtime only).

Preserves the pinned local Gmsh 4.15.2 development runtime and adds an opt-in
SHA-256-admitted Gmsh 5.0.0 profile (pdel3d, rtree3d hex-dominant/hybrid, OCC 8,
curvature-deviation sizing, MSH 4.2 binary export). Never auto-downloads Gmsh
and never links GPL Gmsh code into Apache-2.0 SPIKE host modules.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sys
from typing import Any

DEFAULT_GMSH5_MANIFEST = (
    Path(__file__).resolve().parents[2] / "runtime" / "external" / "gmsh" / "gmsh5-manifest.json"
)
GMSH_415_API = Path("C:/msys64/ucrt64/lib/gmsh.py")
GMSH_415_DLL = Path("C:/msys64/ucrt64/bin/libgmsh.dll")
GMSH_415_PINS = {
    GMSH_415_API: "f4b0935cebde899750293d87a643090e5ea33c9b18d249267f507db68a0e01c3",
    GMSH_415_DLL: "a43b4c96644b3c7dc57f79285cd68814ecb3995e582939378a27d238533ed599",
}

ALGORITHM_3D_MAP = {
    "delaunay": 1,
    "frontal": 4,
    "rtree3d": 9,   # Gmsh 5.0.0 hex-dominant / hybrid R-tree algorithm
    "hxt": 10,
    "pdel3d": 11,   # Gmsh 5.0.0 default parallel Delaunay (falls back if runtime < 5.0)
}

ALLOWED_MSH_VERSIONS = (2.2, 4.1, 4.2)


def normalize_msh_version(value: Any) -> float:
    """Validate and normalize a Gmsh MSH format version (2.2, 4.1, or 4.2)."""
    if isinstance(value, bool):
        raise ValueError("msh_version must be 2.2, 4.1, or 4.2")
    try:
        version = round(float(value), 1)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Unsupported MSH version: {value!r}") from exc
    if version not in ALLOWED_MSH_VERSIONS:
        raise ValueError(f"Unsupported MSH version: {value!r}; expected one of {ALLOWED_MSH_VERSIONS}")
    return version


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def probe_gmsh_profiles() -> dict[str, Any]:
    """Read-only probe of admitted Gmsh 4.15.2 and opt-in Gmsh 5.0.0 profiles."""
    profiles: dict[str, dict[str, Any]] = {}

    # 1. Existing pinned 4.15.2 profile
    ok_415 = True
    reason_415 = "ok"
    for p, expected in GMSH_415_PINS.items():
        if not p.is_file() or p.is_symlink():
            ok_415, reason_415 = False, f"missing_or_symlink:{p}"
            break
        if _sha256(p) != expected:
            ok_415, reason_415 = False, f"hash_mismatch:{p}"
            break
    profiles["4.15.2"] = {
        "available": ok_415,
        "reason": reason_415,
        "api_path": str(GMSH_415_API),
        "dll_path": str(GMSH_415_DLL),
        "features": ["occ_7", "delaunay", "hxt", "msh_4_1"],
        "approval": "local-development-only",
        "redistribution_approved": False,
    }

    # 2. SHA-256-admitted Gmsh 5.0.0 manifest (`SPIKE_GMSH5_MANIFEST` override or repo-local default)
    manifest_env = os.environ.get("SPIKE_GMSH5_MANIFEST")
    gmsh_home_env = os.environ.get("SPIKE_GMSH_HOME") or os.environ.get("SPIKE_RUNTIME_ROOT")
    manifest_path: Path | None = None
    manifest_source = "env"
    if manifest_env:
        manifest_path = Path(manifest_env)
    elif DEFAULT_GMSH5_MANIFEST.is_file() and not DEFAULT_GMSH5_MANIFEST.is_symlink():
        manifest_path = DEFAULT_GMSH5_MANIFEST
        manifest_source = "repo_local_default"

    if manifest_path is not None:
        mp = manifest_path
        try:
            if not mp.is_file() or mp.is_symlink():
                raise ValueError("manifest_missing_or_symlink")
            raw = json.loads(mp.read_text(encoding="utf-8"))
            api_p = Path(raw["api_path"])
            dll_p = Path(raw["dll_path"])
            if not api_p.is_file() or not dll_p.is_file() or api_p.is_symlink() or dll_p.is_symlink():
                raise ValueError("entry_artifact_missing_or_symlink")
            if _sha256(api_p) != raw["api_sha256"] or _sha256(dll_p) != raw["dll_sha256"]:
                raise ValueError("entry_artifact_sha256_mismatch")
            profiles["5.0.0"] = {
                "available": True,
                "reason": (
                    "admitted_by_repo_local_manifest"
                    if manifest_source == "repo_local_default"
                    else "admitted_by_manifest"
                ),
                "api_path": str(api_p),
                "dll_path": str(dll_p),
                "manifest_path": str(mp.resolve()),
                "manifest_source": manifest_source,
                "features": ["occ_8", "pdel3d", "rtree3d", "hxt", "msh_4_2", "curvature_deviation"],
                "approval": "explicit-manifest-admitted",
                "redistribution_approved": False,
            }
        except (KeyError, ValueError, OSError, json.JSONDecodeError) as exc:
            profiles["5.0.0"] = {"available": False, "reason": f"manifest_rejected:{exc}"}
    else:
        entry: dict[str, Any] = {
            "available": False,
            "reason": "not_configured_set_SPIKE_GMSH5_MANIFEST",
            "expected_features": ["occ_8", "pdel3d", "rtree3d", "hxt", "msh_4_2", "curvature_deviation"],
            "redistribution_approved": False,
        }
        if gmsh_home_env:
            entry["configured_runtime_root"] = gmsh_home_env
            entry["reason"] = "runtime_root_set_requires_sha256_manifest"
        profiles["5.0.0"] = entry

    preferred = "5.0.0" if profiles["5.0.0"]["available"] else ("4.15.2" if ok_415 else None)
    return {
        "contract": "spike/gmsh-profiles/v2",
        "platform": sys.platform,
        "python_version": ".".join(map(str, sys.version_info[:3])),
        "pluggable_mesher_role": "external_optional",
        "gpl_static_linkage": False,
        "profiles": profiles,
        "preferred_available": preferred,
        "default_algorithm_3d": "pdel3d" if preferred == "5.0.0" else "delaunay",
        "default_msh_version": 4.2 if preferred == "5.0.0" else 4.1,
        "supported_solver_domains": [
            "pi_pdn", "si_high_speed", "thermal_airflow_cht",
            "em_electrostatics_magnetodynamics", "optics_silicon_photonics", "mechanics",
        ],
    }


def build_gmsh5_options(
    *,
    algorithm_3d: str | None = None,
    element_order: int = 1,
    sagitta_tol_m: float | None = None,
    reference_curvature_inv_m: float | None = None,
    h_min_m: float = 1e-4,
    h_max_m: float = 1e-2,
    threads: int = 4,
    msh_version: float | str | None = None,
    binary: bool = True,
    hybrid_hex_dominant: bool = False,
    mesh_size_from_curvature: int | None = None,
) -> dict[str, Any]:
    """Build deterministic Gmsh options defaulting to pdel3d + MSH 4.2 when 5.0.0 is active."""
    if algorithm_3d is None or msh_version is None:
        probed = probe_gmsh_profiles()
        if algorithm_3d is None:
            algorithm_3d = str(probed["default_algorithm_3d"])
        if msh_version is None:
            msh_version = float(probed["default_msh_version"])
    if hybrid_hex_dominant:
        algorithm_3d = "rtree3d"
    if algorithm_3d not in ALGORITHM_3D_MAP:
        raise ValueError(f"Unsupported 3D algorithm: {algorithm_3d!r}")
    if isinstance(element_order, bool) or element_order not in (1, 2):
        raise ValueError("element_order must be 1 or 2")
    if isinstance(threads, bool) or threads < 1:
        raise ValueError("threads must be >= 1")
    normalized_msh = normalize_msh_version(msh_version)
    if float(h_min_m) <= 0 or float(h_max_m) < float(h_min_m):
        raise ValueError("Expected 0 < h_min_m <= h_max_m")

    h_curv = h_max_m
    if sagitta_tol_m is not None and reference_curvature_inv_m is not None:
        raise ValueError("curvature-deviation sizing requires an external sizing provider")

    options: dict[str, Any] = {
        "General.NumThreads": int(threads),
        "General.Terminal": 0,
        "Mesh.Algorithm3D": ALGORITHM_3D_MAP[algorithm_3d],
        "Mesh.ElementOrder": int(element_order),
        "Mesh.MeshSizeMin": float(h_min_m),
        "Mesh.MeshSizeMax": float(h_curv),
        "Mesh.MshFileVersion": normalized_msh,
        "Mesh.Binary": 1 if binary else 0,
        "Mesh.SaveAll": 0,
        "Mesh.SaveElementTagType": 1,
        "hybrid_hex_dominant": bool(hybrid_hex_dominant),
    }
    if mesh_size_from_curvature is not None:
        if isinstance(mesh_size_from_curvature, bool) or int(mesh_size_from_curvature) < 0:
            raise ValueError("mesh_size_from_curvature must be a non-negative integer")
        options["Mesh.MeshSizeFromCurvature"] = int(mesh_size_from_curvature)
    return options
