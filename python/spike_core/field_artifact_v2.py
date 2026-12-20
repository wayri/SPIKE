# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
"""Unified closed-loop error-estimator and multiphysics field-artifact contract (v2).

Envelopes existing v1 result shapes (field-volume-view/v1, spatial-complex-result/v1,
surface-mom-fields/v1, thermal-field-result/v1, OpenFOAM steady vortex exports, and
Elmer thermal results) without altering their equations, tolerances, or files.

Large numerical arrays are stored exclusively in SHA-256-bound `.npz` sidecars on
caller-chosen storage (never unbounded JSON). All adapters fail closed on missing
bindings, nonfinite values, steady-pseudotime misuse, or flow-audit violations.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
import io
import json
import math
from pathlib import Path
import re
from typing import Any, Mapping, Sequence

import numpy as np

CONTRACT_V2 = "spike/multiphysics-field-artifact/v2"
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_SAFE_KEY = re.compile(r"^[A-Za-z][A-Za-z0-9_.:-]{0,127}$")

MAX_MANIFEST_BYTES = 8 * 1024 * 1024
MAX_NPZ_BYTES = 256 * 1024 * 1024
MAX_ARRAY_ELEMENTS = 16_000_000

VALID_SOLUTION_KINDS = frozenset({"steady", "harmonic", "transient", "eigenmode"})
VALID_LABEL_ROLES = frozenset({"steady_pseudotime", "physical_time", "frequency", "mode_index"})
VALID_EXECUTION = frozenset({"completed", "failed_to_converge", "blocked", "cancelled"})
VALID_ADMISSION = frozenset({"admitted", "failed_numerical_checks", "rejected_input"})
VALID_COVERAGE = frozenset({"complete", "partial", "screened", "unresolved"})
VALID_MODEL_STATUS = frozenset(
    {"experimental", "approximate", "reference_validated", "solver_dependent", "unsupported"}
)
VALID_TOPOLOGY_KINDS = frozenset(
    {
        "unstructured_tet",
        "prism_hex",
        "structured_cartesian",
        "surface_tri_rwg",
        "line_network",
        "spectral_tensor",
        "layered_stack",
        "particle_trajectory",
    }
)
VALID_FLOW_DOMAINS = frozenset(
    {
        "complete-cartesian-fluid",
        "obstacle-cut-fluid",
        "solid-only",
        "mixed",
        "vacuum-or-optics",
        "acoustics-upml",
        "acoustics-solid-fsi",
        "none",
    }
)
VALID_LOCATIONS = frozenset(
    {"node", "cell", "face", "edge_rwg", "port", "curve_point", "layer", "trajectory_point"}
)
VALID_REPRESENTATIONS = frozenset(
    {"real", "complex_phasor", "symmetric_voigt6", "vector3", "matrix", "int_index", "bool_mask"}
)
VALID_DISPLAY_ROLES = frozenset({"raw_solver_sample", "derived_integral", "display_only_interpolation"})
VALID_CURVES_ORIGIN = frozenset({"solver_native_vtp", "tracer_rk32_fluid_only", "particle_boris_rk", "none"})


class FieldArtifactError(ValueError):
    """Raised when a multiphysics field artifact v2 fails schema or integrity admission."""


def canonical_digest(payload: Mapping[str, Any]) -> str:
    """Return lowercase 64-hex SHA-256 over canonical JSON (no NaN/Inf)."""
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _check_hex64(value: str, label: str) -> str:
    if not isinstance(value, str) or not _HEX64.fullmatch(value):
        raise FieldArtifactError(f"{label} must be a lowercase 64-hex SHA-256 digest")
    return value


def _check_key(value: str, label: str) -> str:
    if not isinstance(value, str) or not _SAFE_KEY.fullmatch(value):
        raise FieldArtifactError(f"{label} must match {_SAFE_KEY.pattern}")
    return value


def _check_finite(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float, np.floating, np.integer)):
        raise FieldArtifactError(f"{label} must be a finite real scalar")
    fval = float(value)
    if not math.isfinite(fval):
        raise FieldArtifactError(f"{label} must be finite")
    return fval


@dataclass(frozen=True)
class FieldDescriptor:
    quantity_id: str
    si_unit: str
    location: str
    representation: str
    array_key: str
    display_role: str = "raw_solver_sample"
    range_locked_across_frames: bool = True
    notes: str = ""

    def validate(self) -> None:
        _check_key(self.quantity_id, "quantity_id")
        if not isinstance(self.si_unit, str) or not self.si_unit.strip():
            raise FieldArtifactError(f"Field {self.quantity_id!r} requires a non-empty si_unit")
        if self.location not in VALID_LOCATIONS:
            raise FieldArtifactError(f"Invalid location {self.location!r}")
        if self.representation not in VALID_REPRESENTATIONS:
            raise FieldArtifactError(f"Invalid representation {self.representation!r}")
        if self.display_role not in VALID_DISPLAY_ROLES:
            raise FieldArtifactError(f"Invalid display_role {self.display_role!r}")
        _check_key(self.array_key, "array_key")


@dataclass(frozen=True)
class FlowAuditGuards:
    """Negative-control guards distilled from meshing-paper/flow-audit/."""

    transport_velocity_separate_from_momentum: bool = True
    viscous_dissipation_uses_momentum_velocity: bool = True
    stabilization_excluded_from_heat_source: bool = True
    swept_volume_gcl_defect: float = 0.0
    viscous_dissipation_defect_rel: float = 0.0
    flow_active: bool = False

    def validate(self) -> None:
        _check_finite(self.swept_volume_gcl_defect, "swept_volume_gcl_defect")
        _check_finite(self.viscous_dissipation_defect_rel, "viscous_dissipation_defect_rel")
        if self.swept_volume_gcl_defect < 0.0 or self.viscous_dissipation_defect_rel < 0.0:
            raise FieldArtifactError("Flow-audit defects must be nonnegative")
        if self.flow_active:
            if not self.transport_velocity_separate_from_momentum:
                raise FieldArtifactError(
                    "FLOW_AUDIT_VIOLATION: divergence-corrected velocity must remain separate from momentum strain"
                )
            if not self.viscous_dissipation_uses_momentum_velocity:
                raise FieldArtifactError(
                    "FLOW_AUDIT_VIOLATION: viscous dissipation must use momentum velocity, not broken corrected strain"
                )
            if not self.stabilization_excluded_from_heat_source:
                raise FieldArtifactError(
                    "FLOW_AUDIT_VIOLATION: numerical stabilization must not be deposited into the physical heat source"
                )


@dataclass(frozen=True)
class FeedbackBlock:
    """Error-estimator and anisotropic-metric outputs feeding adaptation and refinement."""

    cell_error_indicators_key: str | None = None
    leaf_error_indicators_key: str | None = None
    anisotropic_metric_sym6_key: str | None = None
    dorfler_refine_mask_key: str | None = None
    dorfler_coarsen_mask_key: str | None = None
    total_estimator: float | None = None
    interior_fraction: float = 0.0
    flux_jump_fraction: float = 0.0
    bem_mismatch_fraction: float = 0.0
    momentum_defect_rel: float = 0.0
    dwr_active: bool = False
    target_rel_estimator: float = 1.0e-3
    continuum_certified: bool = False

    def validate(self) -> None:
        for opt_key in (
            self.cell_error_indicators_key,
            self.leaf_error_indicators_key,
            self.anisotropic_metric_sym6_key,
            self.dorfler_refine_mask_key,
            self.dorfler_coarsen_mask_key,
        ):
            if opt_key is not None:
                _check_key(opt_key, "feedback array key")
        if self.total_estimator is not None:
            if _check_finite(self.total_estimator, "total_estimator") < 0.0:
                raise FieldArtifactError("total_estimator must be nonnegative")
        for name, val in (
            ("interior_fraction", self.interior_fraction),
            ("flux_jump_fraction", self.flux_jump_fraction),
            ("bem_mismatch_fraction", self.bem_mismatch_fraction),
            ("momentum_defect_rel", self.momentum_defect_rel),
            ("target_rel_estimator", self.target_rel_estimator),
        ):
            if _check_finite(val, name) < 0.0:
                raise FieldArtifactError(f"{name} must be nonnegative")
        if self.target_rel_estimator <= 0.0:
            raise FieldArtifactError("target_rel_estimator must be positive")
        if self.continuum_certified:
            raise FieldArtifactError(
                "continuum_certified cannot be asserted true by solver artifact emitters without independent proof"
            )


@dataclass(frozen=True)
class FieldArtifactV2:
    """Unified immutable manifest for solver outputs, adaptive feedback, and 3D rendering."""

    study_id: str
    request_sha256: str
    geometry_sha256: str
    mesh_sha256: str
    merkle_root: str
    solver_id: str
    solver_backend: str
    solution_kind: str
    native_label_role: str
    physical_time_s: float | None
    execution: str
    admission: str
    coverage: str
    model_status: str
    topology_kind: str
    flow_domain: str
    fields: tuple[FieldDescriptor, ...]
    global_residuals: dict[str, float]
    arrays_npz_sha256: str
    length_unit: str = "m"
    frame_invariant: bool = True
    production_qualified: bool = False
    unresolved_entities: tuple[dict[str, str], ...] = ()
    curves_origin: str = "none"
    streamlines_ref: str | None = None
    ports_sparam_ref: str | None = None
    condition_estimate: float | None = None
    passivity_reciprocity: dict[str, Any] = field(default_factory=dict)
    flow_audit_guards: FlowAuditGuards = field(default_factory=FlowAuditGuards)
    feedback: FeedbackBlock = field(default_factory=FeedbackBlock)
    media_ids: tuple[str, ...] = ()
    domains_active: tuple[str, ...] = ()
    hpc_metadata: dict[str, Any] = field(default_factory=dict)
    notes: str = ""
    contract: str = CONTRACT_V2

    def validate(self, available_array_keys: set[str] | None = None) -> None:
        if self.contract != CONTRACT_V2:
            raise FieldArtifactError(f"Unsupported contract {self.contract!r}")
        _check_key(self.study_id, "study_id")
        _check_key(self.solver_id, "solver_id")
        _check_key(self.solver_backend, "solver_backend")
        for label, digest in (
            ("request_sha256", self.request_sha256),
            ("geometry_sha256", self.geometry_sha256),
            ("mesh_sha256", self.mesh_sha256),
            ("merkle_root", self.merkle_root),
            ("arrays_npz_sha256", self.arrays_npz_sha256),
        ):
            _check_hex64(digest, label)
        if self.solution_kind not in VALID_SOLUTION_KINDS:
            raise FieldArtifactError(f"Invalid solution_kind {self.solution_kind!r}")
        if self.native_label_role not in VALID_LABEL_ROLES:
            raise FieldArtifactError(f"Invalid native_label_role {self.native_label_role!r}")
        if self.native_label_role == "steady_pseudotime" and self.physical_time_s is not None:
            raise FieldArtifactError(
                "STEADY_PSEUDOTIME_MISUSE: steady_pseudotime exports must set physical_time_s=None"
            )
        if self.physical_time_s is not None:
            if _check_finite(self.physical_time_s, "physical_time_s") < 0.0:
                raise FieldArtifactError("physical_time_s must be nonnegative")
        if self.execution not in VALID_EXECUTION:
            raise FieldArtifactError(f"Invalid execution status {self.execution!r}")
        if self.admission not in VALID_ADMISSION:
            raise FieldArtifactError(f"Invalid admission status {self.admission!r}")
        if self.coverage not in VALID_COVERAGE:
            raise FieldArtifactError(f"Invalid coverage status {self.coverage!r}")
        if self.model_status not in VALID_MODEL_STATUS:
            raise FieldArtifactError(f"Invalid model_status {self.model_status!r}")
        if self.production_qualified is not False:
            raise FieldArtifactError("production_qualified must remain false until formal release review")
        if self.topology_kind not in VALID_TOPOLOGY_KINDS:
            raise FieldArtifactError(f"Invalid topology_kind {self.topology_kind!r}")
        if self.flow_domain not in VALID_FLOW_DOMAINS:
            raise FieldArtifactError(f"Invalid flow_domain {self.flow_domain!r}")
        if self.curves_origin not in VALID_CURVES_ORIGIN:
            raise FieldArtifactError(f"Invalid curves_origin {self.curves_origin!r}")
        if self.length_unit != "m":
            raise FieldArtifactError("Canonical field-artifact/v2 length_unit must be 'm' (SI)")
        if self.condition_estimate is not None:
            if _check_finite(self.condition_estimate, "condition_estimate") < 0.0:
                raise FieldArtifactError("condition_estimate must be nonnegative")
        seen_keys: set[tuple[str, str]] = set()
        for fdesc in self.fields:
            fdesc.validate()
            pair = (fdesc.quantity_id, fdesc.array_key)
            if pair in seen_keys:
                raise FieldArtifactError(f"Duplicate field descriptor {pair!r}")
            seen_keys.add(pair)
            if available_array_keys is not None and fdesc.array_key not in available_array_keys:
                raise FieldArtifactError(f"Missing array {fdesc.array_key!r} for field {fdesc.quantity_id!r}")
        for rname, rval in self.global_residuals.items():
            _check_key(rname, "residual key")
            if _check_finite(rval, f"residual.{rname}") < 0.0:
                raise FieldArtifactError(f"Residual {rname!r} must be nonnegative")
        self.flow_audit_guards.validate()
        self.feedback.validate()
        if available_array_keys is not None:
            for opt_key in (
                self.streamlines_ref,
                self.ports_sparam_ref,
                self.feedback.cell_error_indicators_key,
                self.feedback.leaf_error_indicators_key,
                self.feedback.anisotropic_metric_sym6_key,
                self.feedback.dorfler_refine_mask_key,
                self.feedback.dorfler_coarsen_mask_key,
            ):
                if opt_key is not None and opt_key not in available_array_keys:
                    raise FieldArtifactError(f"Missing referenced array {opt_key!r}")

    def to_manifest_dict(self) -> dict[str, Any]:
        return {
            "contract": self.contract,
            "identity": {
                "study_id": self.study_id,
                "request_sha256": self.request_sha256,
                "geometry_sha256": self.geometry_sha256,
                "mesh_sha256": self.mesh_sha256,
                "merkle_root": self.merkle_root,
                "solver_id": self.solver_id,
                "solver_backend": self.solver_backend,
                "solution_kind": self.solution_kind,
                "native_label_role": self.native_label_role,
                "physical_time_s": self.physical_time_s,
            },
            "status_axes": {
                "execution": self.execution,
                "admission": self.admission,
                "coverage": self.coverage,
                "model_status": self.model_status,
                "production_qualified": self.production_qualified,
                "unresolved_entities": [dict(x) for x in self.unresolved_entities],
            },
            "topology": {
                "kind": self.topology_kind,
                "length_unit": self.length_unit,
                "flow_domain": self.flow_domain,
                "frame_invariant": self.frame_invariant,
                "arrays_npz_sha256": self.arrays_npz_sha256,
            },
            "domains_active": list(self.domains_active),
            "media_ids": list(self.media_ids),
            "fields": [asdict(f) for f in self.fields],
            "streamlines_and_networks": {
                "curves_origin": self.curves_origin,
                "streamlines_ref": self.streamlines_ref,
                "ports_sparam_ref": self.ports_sparam_ref,
            },
            "conservation_and_audits": {
                "global_residuals": dict(self.global_residuals),
                "flow_audit_guards": asdict(self.flow_audit_guards),
                "condition_estimate": self.condition_estimate,
                "passivity_reciprocity": dict(self.passivity_reciprocity),
            },
            "feedback": asdict(self.feedback),
            "hpc_metadata": dict(self.hpc_metadata),
            "notes": self.notes,
        }


def _serialize_npz_deterministic(arrays: Mapping[str, np.ndarray]) -> tuple[bytes, dict[str, np.ndarray]]:
    """Validate finite numeric arrays and serialize canonically without pickle."""
    clean: dict[str, np.ndarray] = {}
    total_elems = 0
    for key in sorted(arrays):
        _check_key(key, "npz array key")
        arr = np.asarray(arrays[key])
        if arr.dtype == object or arr.dtype.kind not in ("f", "c", "i", "u", "b"):
            raise FieldArtifactError(f"Array {key!r} must be numeric or boolean, got {arr.dtype}")
        if arr.size > MAX_ARRAY_ELEMENTS or total_elems + arr.size > MAX_ARRAY_ELEMENTS:
            raise FieldArtifactError(f"Array payload exceeds {MAX_ARRAY_ELEMENTS} element budget")
        if arr.dtype.kind in ("f", "c") and not np.all(np.isfinite(arr)):
            raise FieldArtifactError(f"Array {key!r} contains nonfinite values")
        total_elems += int(arr.size)
        clean[key] = np.ascontiguousarray(arr)
    buf = io.BytesIO()
    np.savez_compressed(buf, **clean)
    data = buf.getvalue()
    if len(data) > MAX_NPZ_BYTES:
        raise FieldArtifactError(f"Compressed NPZ exceeds {MAX_NPZ_BYTES} bytes")
    return data, clean


def save_field_artifact_v2(
    out_dir: str | Path,
    artifact: FieldArtifactV2,
    arrays: Mapping[str, np.ndarray],
) -> tuple[Path, Path]:
    """Write manifest.json + arrays.npz after strict integrity and flow-audit checks."""
    npz_bytes, clean_arrays = _serialize_npz_deterministic(arrays)
    digest = hashlib.sha256(npz_bytes).hexdigest()
    bound = FieldArtifactV2(
        **{
            **artifact.__dict__,
            "arrays_npz_sha256": digest,
        }
    )
    bound.validate(set(clean_arrays))
    manifest_bytes = json.dumps(
        bound.to_manifest_dict(), sort_keys=True, indent=2, allow_nan=False
    ).encode("utf-8")
    if len(manifest_bytes) > MAX_MANIFEST_BYTES:
        raise FieldArtifactError(f"Manifest exceeds {MAX_MANIFEST_BYTES} bytes")
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    npz_path = target / "arrays.npz"
    manifest_path = target / "manifest.json"
    npz_path.write_bytes(npz_bytes)
    manifest_path.write_bytes(manifest_bytes)
    return manifest_path, npz_path


def load_field_artifact_v2(artifact_dir: str | Path) -> tuple[dict[str, Any], dict[str, np.ndarray]]:
    """Load and hash-verify manifest.json + arrays.npz without pickle."""
    root = Path(artifact_dir)
    manifest_path = root / "manifest.json"
    npz_path = root / "arrays.npz"
    if manifest_path.is_symlink() or npz_path.is_symlink():
        raise FieldArtifactError("Symlinked artifact files are rejected")
    if manifest_path.stat().st_size > MAX_MANIFEST_BYTES or npz_path.stat().st_size > MAX_NPZ_BYTES:
        raise FieldArtifactError("Artifact file exceeds size budget")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("contract") != CONTRACT_V2:
        raise FieldArtifactError(f"Unexpected contract {manifest.get('contract')!r}")
    npz_bytes = npz_path.read_bytes()
    actual_sha = hashlib.sha256(npz_bytes).hexdigest()
    expected_sha = manifest["topology"]["arrays_npz_sha256"]
    if actual_sha != expected_sha:
        raise FieldArtifactError(f"NPZ integrity mismatch: expected {expected_sha}, got {actual_sha}")
    with np.load(io.BytesIO(npz_bytes), allow_pickle=False) as loaded:
        arrays = {k: np.array(loaded[k], copy=True) for k in loaded.files}
    for k, arr in arrays.items():
        if arr.dtype.kind in ("f", "c") and not np.all(np.isfinite(arr)):
            raise FieldArtifactError(f"Loaded array {k!r} contains nonfinite values")
    ident = manifest["identity"]
    axes = manifest["status_axes"]
    topo = manifest["topology"]
    aud = manifest["conservation_and_audits"]
    fb = manifest["feedback"]
    sn = manifest["streamlines_and_networks"]
    parsed = FieldArtifactV2(
        study_id=ident["study_id"],
        request_sha256=ident["request_sha256"],
        geometry_sha256=ident["geometry_sha256"],
        mesh_sha256=ident["mesh_sha256"],
        merkle_root=ident["merkle_root"],
        solver_id=ident["solver_id"],
        solver_backend=ident["solver_backend"],
        solution_kind=ident["solution_kind"],
        native_label_role=ident["native_label_role"],
        physical_time_s=ident["physical_time_s"],
        execution=axes["execution"],
        admission=axes["admission"],
        coverage=axes["coverage"],
        model_status=axes["model_status"],
        production_qualified=axes["production_qualified"],
        unresolved_entities=tuple(axes.get("unresolved_entities", ())),
        topology_kind=topo["kind"],
        length_unit=topo["length_unit"],
        flow_domain=topo["flow_domain"],
        frame_invariant=topo["frame_invariant"],
        arrays_npz_sha256=topo["arrays_npz_sha256"],
        domains_active=tuple(manifest.get("domains_active", ())),
        media_ids=tuple(manifest.get("media_ids", ())),
        fields=tuple(FieldDescriptor(**fd) for fd in manifest["fields"]),
        curves_origin=sn["curves_origin"],
        streamlines_ref=sn["streamlines_ref"],
        ports_sparam_ref=sn["ports_sparam_ref"],
        global_residuals=dict(aud["global_residuals"]),
        flow_audit_guards=FlowAuditGuards(**aud["flow_audit_guards"]),
        condition_estimate=aud.get("condition_estimate"),
        passivity_reciprocity=dict(aud.get("passivity_reciprocity", {})),
        feedback=FeedbackBlock(**fb),
        hpc_metadata=dict(manifest.get("hpc_metadata", {})),
        notes=manifest.get("notes", ""),
    )
    parsed.validate(set(arrays))
    return manifest, arrays


def build_artifact_v2(
    *,
    study_id: str,
    request_sha256: str,
    geometry_sha256: str,
    mesh_sha256: str,
    merkle_root: str,
    solver_id: str,
    solver_backend: str,
    solution_kind: str,
    native_label_role: str,
    physical_time_s: float | None,
    topology_kind: str,
    flow_domain: str,
    arrays: Mapping[str, np.ndarray],
    fields: Sequence[FieldDescriptor],
    global_residuals: Mapping[str, float],
    execution: str = "completed",
    admission: str = "admitted",
    coverage: str = "complete",
    model_status: str = "experimental",
    unresolved_entities: Sequence[dict[str, str]] = (),
    curves_origin: str = "none",
    streamlines_ref: str | None = None,
    ports_sparam_ref: str | None = None,
    condition_estimate: float | None = None,
    passivity_reciprocity: Mapping[str, Any] | None = None,
    flow_audit_guards: FlowAuditGuards | None = None,
    feedback: FeedbackBlock | None = None,
    media_ids: Sequence[str] = (),
    domains_active: Sequence[str] = (),
    hpc_metadata: Mapping[str, Any] | None = None,
    notes: str = "",
) -> tuple[FieldArtifactV2, dict[str, np.ndarray]]:
    """Construct, hash-bind, and validate an in-memory FieldArtifactV2 + array payload."""
    npz_bytes, clean_arrays = _serialize_npz_deterministic(arrays)
    digest = hashlib.sha256(npz_bytes).hexdigest()
    art = FieldArtifactV2(
        study_id=study_id,
        request_sha256=request_sha256,
        geometry_sha256=geometry_sha256,
        mesh_sha256=mesh_sha256,
        merkle_root=merkle_root,
        solver_id=solver_id,
        solver_backend=solver_backend,
        solution_kind=solution_kind,
        native_label_role=native_label_role,
        physical_time_s=physical_time_s,
        execution=execution,
        admission=admission,
        coverage=coverage,
        model_status=model_status,
        topology_kind=topology_kind,
        flow_domain=flow_domain,
        fields=tuple(fields),
        global_residuals={k: float(v) for k, v in global_residuals.items()},
        arrays_npz_sha256=digest,
        unresolved_entities=tuple(dict(x) for x in unresolved_entities),
        curves_origin=curves_origin,
        streamlines_ref=streamlines_ref,
        ports_sparam_ref=ports_sparam_ref,
        condition_estimate=condition_estimate,
        passivity_reciprocity=dict(passivity_reciprocity or {}),
        flow_audit_guards=flow_audit_guards or FlowAuditGuards(),
        feedback=feedback or FeedbackBlock(),
        media_ids=tuple(media_ids),
        domains_active=tuple(domains_active),
        hpc_metadata=dict(hpc_metadata or {}),
        notes=notes,
    )
    art.validate(set(clean_arrays))
    return art, clean_arrays
