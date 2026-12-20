"""Small, dependency-free helpers for SPIKE process extensions.

Extensions remain separate trusted programs. This module only formats the
versioned JSON exchange; the SPIKE host validates returned analysis results.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path
from typing import Any, Mapping


BULK_ARTIFACT_CONTRACT = "spike/bulk-artifact/v1"
BULK_FORMATS = {"json", "npz", "msh42", "vtu", "raw_f64_i32"}
_FORMAT_MEDIA_TYPES = {
    "json": "application/json",
    "npz": "application/x-npz",
    "msh42": "model/x-gmsh-msh42",
    "vtu": "application/x-vtu",
    "raw_f64_i32": "application/octet-stream",
}


def read_request(path: str | Path) -> dict[str, Any]:
    request = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(request, dict) or request.get("contract") != "spike/extension/v1":
        raise ValueError("Expected a spike/extension/v1 request.")
    context = request.get("context")
    if not isinstance(context, dict):
        raise ValueError("Extension request context must be an object.")
    return request


def mesh_exchange(request: Mapping[str, Any]) -> dict[str, Any]:
    """Return host-generated solver geometry and complete admitted mesh.

    ``mesh_preview`` is for display and may be sampled. Solvers must use the
    complete ``mesh`` topology or generate their own mesh from solver_geometry.
    """
    context = request.get("context")
    if not isinstance(context, Mapping):
        raise ValueError("Extension request context must be an object.")
    mesh = context.get("mesh")
    preview = context.get("mesh_preview")
    binding = context.get("mesh_binding")
    geometry = context.get("solver_geometry")
    if (not isinstance(mesh, dict) or mesh.get("contract") != "spike/hybrid-mesh-exchange/v1"
            or mesh.get("truncated") is not False or not isinstance(preview, dict)
            or not isinstance(binding, dict) or not isinstance(geometry, dict)):
        raise ValueError("The host did not supply a complete mesh exchange; declare mesh.read.")
    return {"mesh": mesh, "mesh_preview": preview, "mesh_binding": binding,
            "solver_geometry": geometry, "analysis_spec": context.get("analysis_spec")}


def analysis_result(
    request: Mapping[str, Any],
    *,
    analysis_id: str,
    mode: str,
    model_status: str,
    solver: str,
    summary: Mapping[str, Any],
    visualization: Mapping[str, Any] | None = None,
    fields: Mapping[str, Any] | None = None,
    networks: Mapping[str, Any] | None = None,
    probes: list[Mapping[str, Any]] | None = None,
    issues: list[Mapping[str, Any]] | None = None,
    provenance: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build an AnalysisResult bound to the exact board given by the host.

    The caller supplies the actual computed quantities, units, assumptions,
    and model status. No samples or qualification evidence are invented here.
    """
    context = request.get("context")
    binding = context.get("design_binding") if isinstance(context, Mapping) else None
    if not isinstance(binding, Mapping) or not binding.get("design_id") or not binding.get("digest_sha256"):
        raise ValueError("The host did not supply a DesignIR binding.")
    if not analysis_id or not mode or not model_status or not solver:
        raise ValueError("Analysis ID, mode, model status, and solver are required.")
    result_fields = dict(fields or {})
    if visualization is not None:
        result_fields["visualization"] = {**dict(visualization), "schema": "spike/result-visualization/v1"}
    result = {
        "contract": "spike/v1",
        "analysis_id": analysis_id,
        "status": "completed",
        "mode": mode,
        "model_status": model_status,
        "summary": dict(summary),
        "fields": result_fields,
        "networks": dict(networks or {}),
        "probes": [dict(item) for item in probes or []],
        "issues": [dict(item) for item in issues or []],
        "provenance": {**dict(provenance or {}), "design_id": binding["design_id"],
                       "design_digest_sha256": binding["digest_sha256"], "solver": solver,
                       **({"input_mesh_sha256": context["mesh_binding"]["mesh_digest_sha256"]}
                          if isinstance(context.get("mesh_binding"), Mapping) else {}),
                       **({"input_analysis_spec_sha256": context["mesh_binding"]["analysis_spec_digest_sha256"]}
                          if isinstance(context.get("mesh_binding"), Mapping) else {})},
    }
    json.dumps(result, allow_nan=False)
    return result


def analysis_envelope(result: Mapping[str, Any], *, title: str) -> dict[str, Any]:
    if not title or result.get("contract") != "spike/v1":
        raise ValueError("A title and spike/v1 AnalysisResult are required.")
    return {"contract": "spike/extension-result/v1", "status": "completed",
            "title": title, "data": {"analysis_result": dict(result)}}


def _sha256_file(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def write_bulk_artifact(
    artifact_dir: str | Path,
    filename: str,
    payload: bytes | Mapping[str, Any],
    *,
    fmt: str = "npz",
    media_type: str | None = None,
    counts: Mapping[str, Any] | None = None,
    summary: Mapping[str, Any] | None = None,
    solved: bool = False,
    mesh_kind: str | None = None,
    non_simple_polytope_count: int | None = None,
) -> dict[str, Any]:
    """Write a file-backed bulk artifact atomically and return a spike/bulk-artifact/v1 descriptor."""
    if fmt not in BULK_FORMATS:
        raise ValueError(f"Unsupported file-backed bulk artifact format: {fmt}")
    if not filename or "/" in filename or "\\" in filename or ".." in filename or "\x00" in filename:
        raise ValueError("Bulk artifact filename must be a plain relative file name.")
    root = Path(artifact_dir).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    target = (root / filename).resolve()
    if target.parent != root:
        raise ValueError("Bulk artifact path escaped its target directory.")
    if isinstance(payload, Mapping):
        if fmt == "npz":
            import numpy as np

            buffer = io.BytesIO()
            np.savez_compressed(buffer, **{str(k): np.asarray(v) for k, v in payload.items()})
            raw_bytes = buffer.getvalue()
        elif fmt == "json":
            raw_bytes = json.dumps(dict(payload), allow_nan=False, separators=(",", ":")).encode("utf-8")
        else:
            raise ValueError(f"Mapping payload requires fmt='npz' or 'json', got {fmt}.")
    elif isinstance(payload, (bytes, bytearray, memoryview)):
        raw_bytes = bytes(payload)
    else:
        raise TypeError("Bulk artifact payload must be bytes or a mapping of arrays/JSON data.")
    temporary = target.with_name(target.name + ".tmp")
    temporary.write_bytes(raw_bytes)
    os.replace(temporary, target)
    digest, size_bytes = _sha256_file(target)
    descriptor: dict[str, Any] = {
        "contract": BULK_ARTIFACT_CONTRACT,
        "format": fmt,
        "path": str(target),
        "sha256": digest,
        "size_bytes": size_bytes,
        "media_type": media_type or _FORMAT_MEDIA_TYPES[fmt],
        "summary": dict(summary or {}),
        "solved": bool(solved),
        "production_qualified": False,
    }
    if counts is not None:
        descriptor["counts"] = dict(counts)
    if mesh_kind is not None:
        descriptor["mesh_kind"] = str(mesh_kind)
    if non_simple_polytope_count is not None:
        descriptor["non_simple_polytope_count"] = int(non_simple_polytope_count)
    return descriptor


def read_bulk_artifact(
    descriptor: Mapping[str, Any],
    *,
    allowed_roots: tuple[Path, ...] | list[Path] | None = None,
    max_bytes: int = 512 * 1024 * 1024,
) -> bytes | dict[str, Any]:
    """Verify containment, size, and SHA-256 of a file-backed spike/bulk-artifact/v1 descriptor before reading."""
    if not isinstance(descriptor, Mapping) or descriptor.get("contract") != BULK_ARTIFACT_CONTRACT:
        raise ValueError("Expected a spike/bulk-artifact/v1 descriptor.")
    fmt = descriptor.get("format")
    if fmt not in BULK_FORMATS:
        raise ValueError("Unsupported bulk artifact format.")
    expected_sha = str(descriptor.get("sha256", ""))
    if len(expected_sha) != 64 or any(c not in "0123456789abcdef" for c in expected_sha):
        raise ValueError("Bulk artifact descriptor requires a 64-char hex sha256.")
    path = Path(str(descriptor.get("path", ""))).expanduser()
    for part in (path, *path.parents):
        if part.is_symlink():
            raise ValueError("Bulk artifact path cannot traverse symbolic links.")
    resolved = path.resolve(strict=True)
    if allowed_roots:
        roots = [Path(root).expanduser().resolve() for root in allowed_roots]
        if not any(resolved.is_relative_to(root) for root in roots):
            raise ValueError("Bulk artifact path is outside allowed artifact roots.")
    if not resolved.is_file():
        raise ValueError("Bulk artifact target is not a regular file.")
    actual_size = resolved.stat().st_size
    if actual_size <= 0 or actual_size > max_bytes:
        raise ValueError("Bulk artifact exceeds bounded size limit.")
    declared_size = descriptor.get("size_bytes")
    if declared_size is not None and int(declared_size) != actual_size:
        raise ValueError("Bulk artifact byte length does not match descriptor.")
    actual_sha, _ = _sha256_file(resolved)
    if actual_sha != expected_sha:
        raise ValueError("Bulk artifact SHA-256 mismatch.")
    if fmt == "npz":
        import numpy as np

        with np.load(resolved, allow_pickle=False) as archive:
            return {key: archive[key] for key in archive.files}
    if fmt == "json":
        return json.loads(resolved.read_text(encoding="utf-8"))
    return resolved.read_bytes()


def write_result(path: str | Path, envelope: Mapping[str, Any]) -> None:
    """Write strict JSON atomically inside the host-provided job directory."""
    target = Path(path)
    if envelope.get("contract") != "spike/extension-result/v1":
        raise ValueError("Expected a spike/extension-result/v1 envelope.")
    payload = json.dumps(dict(envelope), ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    temporary = target.with_name(target.name + ".tmp")
    temporary.write_text(payload, encoding="utf-8")
    os.replace(temporary, target)


__all__ = [
    "BULK_ARTIFACT_CONTRACT",
    "BULK_FORMATS",
    "read_request",
    "mesh_exchange",
    "write_bulk_artifact",
    "read_bulk_artifact",
    "analysis_result",
    "analysis_envelope",
    "write_result",
]
