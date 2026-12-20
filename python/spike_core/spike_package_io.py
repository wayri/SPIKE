# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 wayri
"""High-level v3 .spike package I/O helpers for CLI, MCP, and public examples.

Wraps ``project_package.py`` (``spike-project-package/v3``) cleanly for single-board
PCBs, multi-board auto-linked assemblies, EMerge/Optycal RF & structural studies,
and thermal/airflow simulations with zero proprietary dependencies.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

from .assembly_designs import ASSEMBLY_DESIGNS_V1
from .contracts import SpiDeR
from .model_index import MODEL_INDEX_CONTRACT_V1
from .project_package import (
    PROJECT_FORMAT_V3,
    PROJECT_PROFILES,
    ProjectPackageError,
    read_project,
    read_spike_package,
    write_spike_package,
)
from .spider_v2 import AssemblyIRV1, SpiDeRV2, canonical_uuid, content_digest
from .spider_v2_schema import ASSEMBLY_IR_V1_CONTRACT, SPIDER_V2_CONTRACT

_SAFE_ARTIFACT = re.compile(r"[^A-Za-z0-9._+-]")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_artifact_name(name: str) -> str:
    cleaned = _SAFE_ARTIFACT.sub("-", Path(name).name).lstrip(".")
    return cleaned or "artifact.bin"


def _source_member_suffix(filename: str) -> str:
    suffixes = "".join(Path(filename).suffixes[-2:])
    return _SAFE_ARTIFACT.sub("", suffixes)[:32]


def _json_safe(value: Any) -> Any:
    return json.loads(json.dumps(value, allow_nan=False))


def design_from_kicad_pcb(
    pcb_path: str | Path,
    *,
    embed_source: bool = True,
    design_id: str | None = None,
    name: str | None = None,
) -> tuple[dict[str, Any], dict[str, bytes]]:
    """Import a KiCad PCB into canonical SpiDeR v2 and optionally embed source bytes."""
    from .kicad_importer import import_kicad_design

    source_path = Path(pcb_path).resolve()
    if not source_path.is_file():
        raise ProjectPackageError(f"KiCad PCB file does not exist: {source_path}")
    raw_bytes = source_path.read_bytes()
    digest = _sha256_bytes(raw_bytes)
    design_v1 = import_kicad_design(str(source_path))
    if name:
        design_v1.name = str(name)
    design_v2 = SpiDeRV2.from_v1(design_v1, source_digest=digest).to_dict()
    if design_id:
        design_v2["design_id"] = str(design_id)
    source_artifacts: dict[str, bytes] = {}
    if embed_source:
        suffix = _source_member_suffix(source_path.name)
        design_v2["source"]["source_digest"] = digest
        design_v2["source"]["artifact_path"] = f"package:sources/{digest}{suffix}"
        design_v2["source"]["source_format"] = "kicad_pcb"
        source_artifacts[source_path.name] = raw_bytes
    return design_v2, source_artifacts


def coerce_spider_v2(
    design: Mapping[str, Any] | SpiDeRV2 | SpiDeR,
    *,
    design_id: str | None = None,
    name: str | None = None,
) -> dict[str, Any]:
    """Convert a SpiDeR v2, SpiDeR v1, or lightweight multiboard dict to canonical SpiDeR v2."""
    if isinstance(design, SpiDeRV2):
        out = design.to_dict()
    elif isinstance(design, SpiDeR):
        out = SpiDeRV2.from_v1(design).to_dict()
    elif isinstance(design, Mapping):
        contract = design.get("contract")
        if contract == SPIDER_V2_CONTRACT:
            out = SpiDeRV2.from_dict(design).to_dict()
        elif contract == "spike/v1":
            v1_fields = set(SpiDeR.__dataclass_fields__)
            candidate = {k: v for k, v in design.items() if k in v1_fields and k != "issues"}
            out = SpiDeRV2.from_v1(SpiDeR(**candidate)).to_dict()
        else:
            out = _lightweight_board_to_spider_v2(design)
    else:
        raise ProjectPackageError(f"Unsupported design payload type: {type(design).__name__}")
    if design_id:
        out["design_id"] = str(design_id)
    if name:
        out["name"] = str(name)
    validated = SpiDeRV2.from_dict(out).to_dict()
    # Keep design_ir.models backward-compatible with public SPIKE v0.5.x ModelReference readers
    # by omitting empty optional visual_model_id fields.
    for model_ref in validated.get("models", []):
        if isinstance(model_ref, dict) and not model_ref.get("visual_model_id"):
            model_ref.pop("visual_model_id", None)
    return validated


def _lightweight_board_to_spider_v2(raw: Mapping[str, Any]) -> dict[str, Any]:
    """Promote a lightweight multiboard fixture dict (id/name/nets/components/pins/pads) to SpiDeR v2."""
    did = str(raw.get("design_id") or raw.get("id") or canonical_uuid("spike", content_digest(raw), "design"))
    dname = str(raw.get("name") or did)
    digest = content_digest(raw)
    nets = [
        {"id": str(item.get("id") or f"net-{idx}"), "source_id": str(item.get("id") or f"net-{idx}"), "name": str(item.get("name", ""))}
        for idx, item in enumerate(raw.get("nets", []), start=1)
        if isinstance(item, Mapping)
    ]
    components = []
    for idx, comp in enumerate(raw.get("components", []), start=1):
        if not isinstance(comp, Mapping):
            continue
        cid = str(comp.get("id") or f"comp-{idx}")
        xy = list(comp.get("position_mm") or [0.0, 0.0])
        components.append({
            "id": cid,
            "source_id": cid,
            "name": str(comp.get("reference") or cid),
            "reference": str(comp.get("reference") or cid),
            "footprint": str(comp.get("footprint") or "Connector"),
            "value": str(comp.get("value") or "Connector"),
            "side": str(comp.get("side") or "top"),
            "position_mm": [float(xy[0]), float(xy[1])] if len(xy) >= 2 else [0.0, 0.0],
        })
    pins = []
    for idx, pin in enumerate(raw.get("pins", []), start=1):
        if not isinstance(pin, Mapping):
            continue
        pid = str(pin.get("id") or f"pin-{idx}")
        pins.append({
            "id": pid,
            "source_id": pid,
            "name": str(pin.get("number") or pid),
            "number": str(pin.get("number") or idx),
        })
    pads = []
    for idx, pad in enumerate(raw.get("pads", []), start=1):
        if not isinstance(pad, Mapping):
            continue
        pad_id = str(pad.get("id") or f"pad-{idx}")
        xy = list(pad.get("center_mm") or pad.get("position_mm") or [0.0, 0.0])
        sz = list(pad.get("size_mm") or [1.0, 1.0])
        pads.append({
            "id": pad_id,
            "source_id": pad_id,
            "name": str(pad.get("name") or pad_id),
            "component_id": str(pad.get("component_id", "")),
            "pin_id": str(pad.get("pin_id", "")),
            "net_id": str(pad.get("net_id", "")),
            "layer_ids": ["layer-fcu"],
            "center_mm": [float(xy[0]), float(xy[1])] if len(xy) >= 2 else [0.0, 0.0],
            "size_mm": [float(sz[0]), float(sz[1])] if len(sz) >= 2 else [1.0, 1.0],
        })
    candidate = {
        "contract": SPIDER_V2_CONTRACT,
        "design_id": did,
        "name": dname,
        "source": {
            "source_format": "spike_multiboard_fixture",
            "source_digest": digest,
            "native_id": did,
        },
        "layers": [
            {"id": "layer-fcu", "source_id": "F.Cu", "name": "F.Cu", "layer_type": "signal", "order": 0},
            {"id": "layer-bcu", "source_id": "B.Cu", "name": "B.Cu", "layer_type": "signal", "order": 1},
        ],
        "nets": nets,
        "components": components,
        "pins": pins,
        "pads": pads,
        "metadata": {"source_fixture_id": did},
    }
    return SpiDeRV2.from_dict(candidate).to_dict()


def build_step_model_entry(
    step_path: str | Path,
    *,
    model_id: str | None = None,
    name: str | None = None,
    transform: Sequence[float] | None = None,
) -> tuple[dict[str, Any], dict[str, bytes]]:
    """Package a STEP model into a validated spike/model-index/v1 entry + raw bytes."""
    path = Path(step_path).resolve()
    if not path.is_file():
        raise ProjectPackageError(f"STEP model file does not exist: {path}")
    raw = path.read_bytes()
    digest = _sha256_bytes(raw)
    safe_name = _safe_artifact_name(path.name)
    if Path(safe_name).suffix.lower() not in {".step", ".stp"}:
        safe_name = f"{safe_name}.step"
    mid = model_id or f"model-{digest[:12]}"
    entry: dict[str, Any] = {
        "id": mid,
        "source_id": path.name,
        "name": name or path.stem,
        "model_type": "step",
        "uri": f"package:models/artifacts/{safe_name}",
        "digest": digest,
        "transform": [float(v) for v in transform] if transform is not None else [],
    }
    return entry, {safe_name: raw}


def build_spike_payload(
    *,
    name: str,
    design: Mapping[str, Any] | SpiDeRV2 | SpiDeR,
    description: str = "",
    project_id: str | None = None,
    workspace: Mapping[str, Any] | None = None,
    assembly_ir: Mapping[str, Any] | AssemblyIRV1 | None = None,
    assembly_designs: Sequence[Mapping[str, Any] | SpiDeRV2 | SpiDeR] | None = None,
    analyses: Mapping[str, Any] | None = None,
    results: Mapping[str, Any] | None = None,
    reports: Mapping[str, Any] | None = None,
    models: Sequence[Mapping[str, Any]] | None = None,
    extensions: Mapping[str, Any] | None = None,
    audit_events: Sequence[Mapping[str, Any]] | None = None,
    tags: Sequence[str] = (),
) -> dict[str, Any]:
    """Build a canonical spike-project-package/v3 payload ready for write_spike_package."""
    design_v2 = coerce_spider_v2(design)
    active_id = design_v2["design_id"]
    now = _utc_now()
    pid = str(project_id or canonical_uuid("spike", content_digest({"name": name, "design_id": active_id}), "project", name))

    assembly_dict: dict[str, Any] | None = None
    if assembly_ir is not None:
        raw_asm = assembly_ir.to_dict() if isinstance(assembly_ir, AssemblyIRV1) else dict(assembly_ir)
        raw_asm.setdefault("contract", ASSEMBLY_IR_V1_CONTRACT)
        assembly_dict = AssemblyIRV1.from_dict(raw_asm).to_dict()

    assembly_designs_dict: dict[str, Any] = {}
    if assembly_designs:
        coerced = [design_v2]
        seen_ids = {active_id}
        for item in assembly_designs:
            rec = coerce_spider_v2(item)
            if rec["design_id"] not in seen_ids:
                coerced.append(rec)
                seen_ids.add(rec["design_id"])
        assembly_designs_dict = {
            "contract": ASSEMBLY_DESIGNS_V1,
            "active_design_id": active_id,
            "designs": coerced,
        }

    model_index: dict[str, Any] = {}
    if models:
        model_index = {
            "contract": MODEL_INDEX_CONTRACT_V1,
            "models": [_json_safe(dict(item)) for item in models],
        }

    ws = dict(workspace or {})
    ws.setdefault("contract", "spike/workspace-state/v1")
    ws.setdefault("display_units", "mm")
    ws.setdefault("active_view", "assembly_3d" if assembly_dict else "pcb_2d")

    audit = [_json_safe(dict(ev)) for ev in (audit_events or ())]
    if not audit:
        audit = [{"event": "spike_package_created", "timestamp": now, "design_id": active_id, "project_name": name}]

    payload: dict[str, Any] = {
        "saved_at": now,
        "project": {
            "id": pid,
            "name": name,
            "description": description,
            "license": "Apache-2.0",
            "tags": [str(tag) for tag in tags],
            "created_at": now,
        },
        "workspace": _json_safe(ws),
        "design_ir": design_v2,
        "analyses": _json_safe(dict(analyses or {"contract": "spike/analyses-index/v1", "runs": []})),
        "results": _json_safe(dict(results or {})),
        "reports": _json_safe(dict(reports or {})),
        "models": model_index,
        "extensions": _json_safe(dict(extensions or {})),
        "audit": audit,
    }
    if assembly_dict is not None:
        payload["assembly_ir"] = assembly_dict
    if assembly_designs_dict:
        payload["assembly_designs"] = assembly_designs_dict
    return payload


def _package_receipt(destination: Path, manifest: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "path": str(destination.resolve()),
        "format": manifest["format"],
        "contract": manifest["contract"],
        "profile": manifest["profile"],
        "package_id": manifest["package_id"],
        "manifest_payload_sha256": manifest["manifest_payload_sha256"],
        "member_count": len(manifest.get("members", [])),
        "size_bytes": destination.stat().st_size,
        "file_sha256": _sha256_file(destination),
    }


def write_spike_project(
    path: str | Path,
    *,
    name: str,
    design: Mapping[str, Any] | SpiDeRV2 | SpiDeR,
    description: str = "",
    project_id: str | None = None,
    workspace: Mapping[str, Any] | None = None,
    assembly_ir: Mapping[str, Any] | AssemblyIRV1 | None = None,
    assembly_designs: Sequence[Mapping[str, Any] | SpiDeRV2 | SpiDeR] | None = None,
    analyses: Mapping[str, Any] | None = None,
    results: Mapping[str, Any] | None = None,
    reports: Mapping[str, Any] | None = None,
    models: Sequence[Mapping[str, Any]] | None = None,
    extensions: Mapping[str, Any] | None = None,
    audit_events: Sequence[Mapping[str, Any]] | None = None,
    tags: Sequence[str] = (),
    source_artifacts: Mapping[str, bytes] | None = None,
    model_artifacts: Mapping[str, bytes] | None = None,
    report_artifacts: Mapping[str, bytes] | None = None,
    generate_geometry_tables: bool = False,
) -> dict[str, Any]:
    """Write a directly desktop-openable ``portable_project`` v3 ``.spike`` archive."""
    destination = Path(path)
    payload = build_spike_payload(
        name=name,
        design=design,
        description=description,
        project_id=project_id,
        workspace=workspace,
        assembly_ir=assembly_ir,
        assembly_designs=assembly_designs,
        analyses=analyses,
        results=results,
        reports=reports,
        models=models,
        extensions=extensions,
        audit_events=audit_events,
        tags=tags,
    )
    manifest = write_spike_package(
        destination,
        payload,
        profile="portable_project",
        source_artifacts=source_artifacts,
        model_artifacts=model_artifacts,
        report_artifacts=report_artifacts,
        generate_geometry_tables=generate_geometry_tables,
    )
    return _package_receipt(destination, manifest)


def write_spike_result_bundle(
    path: str | Path,
    *,
    name: str,
    design: Mapping[str, Any] | SpiDeRV2 | SpiDeR,
    results: Mapping[str, Any],
    description: str = "",
    project_id: str | None = None,
    workspace: Mapping[str, Any] | None = None,
    assembly_ir: Mapping[str, Any] | AssemblyIRV1 | None = None,
    assembly_designs: Sequence[Mapping[str, Any] | SpiDeRV2 | SpiDeR] | None = None,
    analyses: Mapping[str, Any] | None = None,
    reports: Mapping[str, Any] | None = None,
    models: Sequence[Mapping[str, Any]] | None = None,
    extensions: Mapping[str, Any] | None = None,
    audit_events: Sequence[Mapping[str, Any]] | None = None,
    tags: Sequence[str] = (),
    source_artifacts: Mapping[str, bytes] | None = None,
    model_artifacts: Mapping[str, bytes] | None = None,
    report_artifacts: Mapping[str, bytes] | None = None,
    generate_geometry_tables: bool = False,
) -> dict[str, Any]:
    """Write a ``result_bundle`` v3 ``.spike`` archive with mandatory results and audit."""
    if not results:
        raise ProjectPackageError("write_spike_result_bundle requires non-empty results.")
    destination = Path(path)
    payload = build_spike_payload(
        name=name,
        design=design,
        description=description,
        project_id=project_id,
        workspace=workspace,
        assembly_ir=assembly_ir,
        assembly_designs=assembly_designs,
        analyses=analyses,
        results=results,
        reports=reports,
        models=models,
        extensions=extensions,
        audit_events=audit_events,
        tags=tags,
    )
    manifest = write_spike_package(
        destination,
        payload,
        profile="result_bundle",
        source_artifacts=source_artifacts,
        model_artifacts=model_artifacts,
        report_artifacts=report_artifacts,
        generate_geometry_tables=generate_geometry_tables,
    )
    return _package_receipt(destination, manifest)


def verify_spike_package(path: str | Path, *, require_results: bool = False) -> dict[str, Any]:
    """Round-trip verify a v3 ``.spike`` archive via ``project_package.read_spike_package``."""
    target = Path(path).resolve()
    opened = read_spike_package(target, include_members=False)
    manifest = opened.manifest
    payload = opened.payload
    if manifest.get("format") != PROJECT_FORMAT_V3:
        raise ProjectPackageError(f"Expected {PROJECT_FORMAT_V3}, got {manifest.get('format')!r}")
    results = payload.get("results") or {}
    has_results = bool(
        isinstance(results, Mapping)
        and any(k not in {"contract", "schema", "version"} and bool(v) for k, v in results.items())
    )
    if require_results and not has_results:
        raise ProjectPackageError(f"{target.name} has an empty results/index.json.")
    assembly = payload.get("assembly_ir")
    boards = assembly.get("boards", []) if isinstance(assembly, Mapping) else []
    models = (payload.get("models") or {}).get("models", []) if isinstance(payload.get("models"), Mapping) else []
    member_paths = [m["path"] for m in manifest.get("members", [])]
    return {
        "ok": True,
        "path": str(target),
        "format": manifest["format"],
        "profile": manifest["profile"],
        "package_id": manifest["package_id"],
        "size_bytes": target.stat().st_size,
        "file_sha256": _sha256_file(target),
        "manifest_payload_sha256": manifest["manifest_payload_sha256"],
        "member_count": len(member_paths),
        "members": member_paths,
        "design_id": payload["design_ir"]["design_id"],
        "has_results": has_results,
        "has_assembly": assembly is not None,
        "board_count": len(boards),
        "model_count": len(models),
        "audit_event_count": len(payload.get("audit") or []),
    }


def add_out_spike_argument(
    parser: argparse.ArgumentParser,
    *,
    default_profile: str = "portable_project",
) -> None:
    """Register standard ``--out-spike`` and ``--spike-profile`` flags on a CLI parser."""
    if default_profile not in PROJECT_PROFILES:
        raise ProjectPackageError(f"Unsupported default profile: {default_profile}")
    parser.add_argument(
        "--out-spike",
        type=Path,
        default=None,
        help="Optional output path for a native v3 .spike project archive.",
    )
    parser.add_argument(
        "--spike-profile",
        choices=("portable_project", "result_bundle"),
        default=default_profile,
        help="SPIKE v3 archive profile when --out-spike is supplied.",
    )


def maybe_write_cli_spike_package(
    args: argparse.Namespace,
    *,
    name: str,
    design: Mapping[str, Any] | SpiDeRV2 | SpiDeR,
    results: Mapping[str, Any],
    analyses: Mapping[str, Any] | None = None,
    assembly_ir: Mapping[str, Any] | AssemblyIRV1 | None = None,
    assembly_designs: Sequence[Mapping[str, Any] | SpiDeRV2 | SpiDeR] | None = None,
    models: Sequence[Mapping[str, Any]] | None = None,
    source_artifacts: Mapping[str, bytes] | None = None,
    model_artifacts: Mapping[str, bytes] | None = None,
    report_artifacts: Mapping[str, bytes] | None = None,
    extensions: Mapping[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Write a v3 .spike package when ``args.out_spike`` is provided."""
    out_path = getattr(args, "out_spike", None)
    if not out_path:
        return None
    profile = str(getattr(args, "spike_profile", "portable_project") or "portable_project")
    writer = write_spike_result_bundle if profile == "result_bundle" else write_spike_project
    return writer(
        out_path,
        name=name,
        design=design,
        results=results,
        analyses=analyses,
        assembly_ir=assembly_ir,
        assembly_designs=assembly_designs,
        models=models,
        source_artifacts=source_artifacts,
        model_artifacts=model_artifacts,
        report_artifacts=report_artifacts,
        extensions=extensions,
    )


def maybe_write_mcp_spike_package(
    arguments: Mapping[str, Any],
    *,
    name: str,
    design: Mapping[str, Any] | SpiDeRV2 | SpiDeR,
    results: Mapping[str, Any],
    analyses: Mapping[str, Any] | None = None,
    assembly_ir: Mapping[str, Any] | AssemblyIRV1 | None = None,
    assembly_designs: Sequence[Mapping[str, Any] | SpiDeRV2 | SpiDeR] | None = None,
    models: Sequence[Mapping[str, Any]] | None = None,
    source_artifacts: Mapping[str, bytes] | None = None,
    model_artifacts: Mapping[str, bytes] | None = None,
    report_artifacts: Mapping[str, bytes] | None = None,
    extensions: Mapping[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Write a v3 .spike package when an MCP tool call passes ``out_spike_path``."""
    raw_path = arguments.get("out_spike_path")
    if raw_path is None or str(raw_path).strip() == "":
        return None
    out_path = Path(str(raw_path)).expanduser()
    if out_path.suffix.lower() != ".spike":
        raise ProjectPackageError("out_spike_path must end with .spike.")
    profile = str(arguments.get("spike_profile", "portable_project") or "portable_project")
    if profile not in {"portable_project", "result_bundle"}:
        raise ProjectPackageError(f"Unsupported spike_profile for MCP output: {profile!r}")
    writer = write_spike_result_bundle if profile == "result_bundle" else write_spike_project
    return writer(
        out_path,
        name=name,
        design=design,
        results=results,
        analyses=analyses,
        assembly_ir=assembly_ir,
        assembly_designs=assembly_designs,
        models=models,
        source_artifacts=source_artifacts,
        model_artifacts=model_artifacts,
        report_artifacts=report_artifacts,
        extensions=extensions,
    )


__all__ = [
    "PROJECT_FORMAT_V3",
    "add_out_spike_argument",
    "build_spike_payload",
    "build_step_model_entry",
    "coerce_spider_v2",
    "design_from_kicad_pcb",
    "maybe_write_cli_spike_package",
    "maybe_write_mcp_spike_package",
    "read_project",
    "verify_spike_package",
    "write_spike_project",
    "write_spike_result_bundle",
]
