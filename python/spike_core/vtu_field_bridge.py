# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
"""Fail-closed VTK UnstructuredGrid (.vtu) -> NPZ array decoder bridge for field-artifact/v2.

Supports both ASCII and uncompressed LittleEndian raw-appended (UInt32 or UInt64 length
headers) DataArrays across PointData and CellData (e.g., Elmer Heat `Temperature`,
Elasticity `Displacement`, Electrostatics `Potential`, Magnetostatics `AV`).
Rejects DTDs/entities, compressors, symlinks, non-contiguous appended chunks, nonfinite
values, and count mismatches without touching `external_engines/elmer/`.
"""
from __future__ import annotations

import math
import re
from typing import Any
import xml.etree.ElementTree as ET

import numpy as np

from .field_artifact_v2 import FieldArtifactError, FieldDescriptor

_MAX_VTU_BYTES = 256 * 1024 * 1024
_MAX_ELEMENTS = 16_000_000

_NUMPY_DTYPE_MAP: dict[str, tuple[str, int]] = {
    "Float32": ("<f4", 4),
    "Float64": ("<f8", 8),
    "Int32": ("<i4", 4),
    "Int64": ("<i8", 8),
    "UInt8": ("<u1", 1),
    "UInt32": ("<u4", 4),
    "UInt64": ("<u8", 8),
}

# Known canonical SI mapping for Elmer/FEM point/cell quantities (aligned with P0-A thermal_result.py)
_KNOWN_FIELD_META: dict[str, tuple[str, str, str | None]] = {
    "temperature": ("temperature", "K", "temperature_k"),
    "displacement": ("displacement", "m", "displacement_m"),
    "potential": ("potential", "V", "potential_v"),
    "av": ("magnetic_vector_potential", "Wb/m", "av"),
    "electric field": ("e_field", "V/m", None),
    "magnetic flux density": ("b_flux", "T", None),
    "vonmises": ("stress_von_mises", "Pa", None),
    "velocity": ("velocity", "m/s", None),
    "pressure": ("pressure_gauge", "Pa", None),
}


def _safe_array_key(raw_name: str, prefix: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_.:-]+", "_", raw_name.strip()).strip("_").lower()
    if not slug or not slug[0].isalpha():
        slug = f"f_{slug or 'array'}"
    return f"{prefix}_{slug}"[:120]


def _split_vtu_envelope(payload: bytes) -> tuple[ET.Element, memoryview | None, int]:
    if not isinstance(payload, (bytes, bytearray)) or not payload or len(payload) > _MAX_VTU_BYTES:
        raise FieldArtifactError("VTU_BRIDGE: payload size outside (0, 256 MiB]")
    header, marker, tail = bytes(payload).partition(b'<AppendedData encoding="raw">')
    raw_view: memoryview | None = None
    if marker:
        block, end, footer = tail.rpartition(b"</AppendedData>")
        block = block.lstrip()
        if not end or not block.startswith(b"_") or footer.strip() != b"</VTKFile>":
            raise FieldArtifactError("VTU_BRIDGE: malformed raw AppendedData envelope")
        raw_view = memoryview(block)[1:]
        header = header + footer
    if not header.isascii() or b"\x00" in header or re.search(br"<!(?!--)", header):
        raise FieldArtifactError("VTU_BRIDGE: declarative XML (DTD/ENTITY) or non-ASCII header rejected")
    try:
        tree = ET.fromstring(header)
    except ET.ParseError as exc:
        raise FieldArtifactError(f"VTU_BRIDGE: malformed XML header: {exc}") from exc
    if tree.tag != "VTKFile" or tree.get("type") != "UnstructuredGrid":
        raise FieldArtifactError("VTU_BRIDGE: expected VTKFile type='UnstructuredGrid'")
    header_type = tree.get("header_type", "UInt32")
    if header_type not in ("UInt32", "UInt64"):
        raise FieldArtifactError(f"VTU_BRIDGE: unsupported header_type {header_type!r}")
    if raw_view is not None:
        if tree.get("byte_order") != "LittleEndian" or "compressor" in tree.attrib:
            raise FieldArtifactError("VTU_BRIDGE: raw appended VTU must be uncompressed LittleEndian")
    return tree, raw_view, (4 if header_type == "UInt32" else 8)


def _decode_data_array(
    elem: ET.Element,
    raw_view: memoryview | None,
    hdr_bytes: int,
    expected_tuples: int,
    blocks: list[tuple[int, int]],
) -> tuple[np.ndarray, int]:
    comp_raw = elem.get("NumberOfComponents", "1")
    if not re.fullmatch(r"[1-9][0-9]{0,2}", comp_raw):
        raise FieldArtifactError(f"VTU_BRIDGE: invalid NumberOfComponents {comp_raw!r}")
    n_comp = int(comp_raw)
    count = expected_tuples * n_comp
    if count < 0 or count > _MAX_ELEMENTS:
        raise FieldArtifactError(f"VTU_BRIDGE: array count {count} exceeds element budget")
    vtk_type = elem.get("type", "Float64")
    if vtk_type not in _NUMPY_DTYPE_MAP:
        raise FieldArtifactError(f"VTU_BRIDGE: unsupported VTK DataArray type {vtk_type!r}")
    np_dtype, item_bytes = _NUMPY_DTYPE_MAP[vtk_type]
    fmt = elem.get("format", "ascii").lower()
    if fmt == "ascii":
        tokens = (elem.text or "").split()
        if len(tokens) != count:
            raise FieldArtifactError(
                f"VTU_BRIDGE: ASCII array {elem.get('Name')!r} expected {count} values, got {len(tokens)}"
            )
        if np_dtype.startswith("<f"):
            vals = np.array([float(tok) for tok in tokens], dtype=np.float64)
        else:
            vals = np.array([int(tok) for tok in tokens], dtype=np.int64)
    elif fmt == "appended":
        if raw_view is None:
            raise FieldArtifactError("VTU_BRIDGE: appended DataArray missing AppendedData block")
        off_raw = elem.get("offset", "")
        if not re.fullmatch(r"[0-9]{1,12}", off_raw) or (elem.text or "").strip():
            raise FieldArtifactError(f"VTU_BRIDGE: invalid appended offset {off_raw!r}")
        offset = int(off_raw)
        byte_len = count * item_bytes
        end = offset + hdr_bytes + byte_len
        if end > len(raw_view):
            raise FieldArtifactError("VTU_BRIDGE: appended array exceeds raw payload bounds")
        stored_len = int.from_bytes(raw_view[offset : offset + hdr_bytes], "little")
        if stored_len != byte_len:
            raise FieldArtifactError(
                f"VTU_BRIDGE: appended length header {stored_len} != expected {byte_len}"
            )
        blocks.append((offset, end))
        vals = np.frombuffer(raw_view, dtype=np_dtype, offset=offset + hdr_bytes, count=count).copy()
        if vals.dtype == np.float32:
            vals = vals.astype(np.float64)
    else:
        raise FieldArtifactError(f"VTU_BRIDGE: unsupported format {fmt!r}")
    if vals.dtype.kind == "f" and not np.all(np.isfinite(vals)):
        raise FieldArtifactError(f"VTU_BRIDGE: nonfinite values in array {elem.get('Name')!r}")
    shaped = vals.reshape((expected_tuples, n_comp)) if n_comp > 1 else vals.reshape((expected_tuples,))
    return shaped, n_comp


def _representation(n_comp: int, dtype: np.dtype) -> str:
    if dtype.kind in ("i", "u"):
        return "int_index"
    if n_comp == 1:
        return "real"
    if n_comp == 3:
        return "vector3"
    if n_comp == 6:
        return "symmetric_voigt6"
    return "matrix"


def decode_vtu_to_arrays(payload: bytes) -> dict[str, Any]:
    """Decode single-piece VTU geometry + all PointData/CellData arrays into NPZ-ready dicts."""
    tree, raw_view, hdr_bytes = _split_vtu_envelope(payload)
    pieces = tree.findall("./UnstructuredGrid/Piece")
    if len(pieces) != 1:
        raise FieldArtifactError("VTU_BRIDGE: exactly one UnstructuredGrid/Piece required")
    piece = pieces[0]
    n_pts = int(piece.get("NumberOfPoints", "-1"))
    n_cells = int(piece.get("NumberOfCells", "-1"))
    if not (0 < n_pts <= _MAX_ELEMENTS and 0 < n_cells <= _MAX_ELEMENTS):
        raise FieldArtifactError("VTU_BRIDGE: invalid NumberOfPoints/NumberOfCells")

    blocks: list[tuple[int, int]] = []
    arrays: dict[str, np.ndarray] = {}
    descriptors: list[FieldDescriptor] = []

    pts_nodes = piece.findall("./Points/DataArray")
    if len(pts_nodes) != 1:
        raise FieldArtifactError("VTU_BRIDGE: expected exactly one Points/DataArray")
    pts_arr, pts_comp = _decode_data_array(pts_nodes[0], raw_view, hdr_bytes, n_pts, blocks)
    if pts_comp != 3:
        raise FieldArtifactError("VTU_BRIDGE: Points must have 3 components")
    arrays["mesh_points_m"] = pts_arr
    descriptors.append(FieldDescriptor("mesh_points", "m", "node", "vector3", "mesh_points_m"))

    for cell_name, expected_len in (("connectivity", None), ("offsets", n_cells), ("types", n_cells)):
        c_nodes = piece.findall(f'./Cells/DataArray[@Name="{cell_name}"]')
        if len(c_nodes) != 1:
            raise FieldArtifactError(f"VTU_BRIDGE: missing or duplicate Cells/{cell_name}")
        if cell_name == "connectivity":
            # Determine connectivity tuple length from offsets if already known, else decode offsets first.
            continue
        c_arr, _ = _decode_data_array(c_nodes[0], raw_view, hdr_bytes, expected_len or 0, blocks)
        arrays[f"mesh_cell_{cell_name}"] = c_arr

    conn_node = piece.findall('./Cells/DataArray[@Name="connectivity"]')[0]
    offsets_arr = arrays["mesh_cell_offsets"]
    if len(offsets_arr) != n_cells or int(offsets_arr[-1]) <= 0 or np.any(np.diff(offsets_arr) <= 0):
        raise FieldArtifactError("VTU_BRIDGE: invalid cell offsets array")
    conn_arr, _ = _decode_data_array(conn_node, raw_view, hdr_bytes, int(offsets_arr[-1]), blocks)
    if np.any(conn_arr < 0) or np.any(conn_arr >= n_pts):
        raise FieldArtifactError("VTU_BRIDGE: cell connectivity index out of bounds")
    arrays["mesh_cell_connectivity"] = conn_arr

    for section, location, count, prefix in (
        ("./PointData/DataArray", "node", n_pts, "pt"),
        ("./CellData/DataArray", "cell", n_cells, "cell"),
    ):
        seen_names: set[str] = set()
        for node in piece.findall(section):
            raw_name = node.get("Name", "")
            if not raw_name.strip():
                raise FieldArtifactError(f"VTU_BRIDGE: unnamed DataArray in {section}")
            lname = raw_name.strip().lower()
            if lname in seen_names:
                raise FieldArtifactError(f"VTU_BRIDGE: duplicate DataArray {raw_name!r} in {section}")
            seen_names.add(lname)
            arr, n_comp = _decode_data_array(node, raw_view, hdr_bytes, count, blocks)
            meta = _KNOWN_FIELD_META.get(lname)
            if meta is not None:
                qid, unit, canon_key = meta
                if lname == "temperature" and np.any(arr < 0.0):
                    raise FieldArtifactError("VTU_BRIDGE: Temperature below absolute zero (0 K)")
                if lname == "displacement" and n_comp != 3:
                    raise FieldArtifactError("VTU_BRIDGE: Displacement must have 3 components")
                if lname in ("temperature", "potential", "av") and n_comp != 1:
                    raise FieldArtifactError(f"VTU_BRIDGE: {raw_name} must be scalar (1 component)")
                key = canon_key if (location == "node" and canon_key) else _safe_array_key(raw_name, prefix)
            else:
                key = _safe_array_key(raw_name, prefix)
                qid, unit = key, "1"
            arrays[key] = arr
            descriptors.append(
                FieldDescriptor(qid, unit, location, _representation(n_comp, arr.dtype), key)
            )

    if raw_view is not None:
        # Ensure contiguous non-overlapping raw appended blocks (allow trailing newline).
        cursor = 0
        for start, end in sorted(blocks):
            if start != cursor:
                raise FieldArtifactError("VTU_BRIDGE: missing or overlapping appended data block")
            cursor = end
        if bytes(raw_view[cursor:]) not in (b"", b"\n", b"\r\n"):
            raise FieldArtifactError("VTU_BRIDGE: unexpected trailing bytes in raw AppendedData")

    # Sanity check against NaN/Inf on points already done; guard degenerate zero-extent NaN math.
    if not all(math.isfinite(float(x)) for x in (pts_arr.min(), pts_arr.max())):
        raise FieldArtifactError("VTU_BRIDGE: nonfinite mesh bounds")

    return {
        "num_points": n_pts,
        "num_cells": n_cells,
        "arrays": arrays,
        "descriptors": tuple(descriptors),
        "raw_mode": raw_view is not None,
    }
