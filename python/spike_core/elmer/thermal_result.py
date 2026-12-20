# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
"""Fail-closed ASCII and appended raw VTU admission and P1 Fourier flux reconstruction."""
import hashlib
import re
import xml.etree.ElementTree as ET

import numpy as np

from .thermal_case import admit, digest

MULTIPHYSICS_MAX_VTU_BYTES = 256 * 1024**2
_MULTIPHYSICS_FIELD_SPECS = {
    'temperature': ('temperature_k', 1, 'K'),
    'displacement': ('displacement_m', 3, 'm'),
    'potential': ('potential_v', 1, 'V'),
    'av': ('av', 1, 'Wb/m'),
}


def _vtu_document(payload, *, max_bytes=16 * 1024**2, min_data_arrays=5, exact_data_arrays=True):
    """Separate Elmer's uncompressed little-endian raw tail before parsing XML."""
    if not isinstance(payload, bytes) or len(payload) > max_bytes:
        raise ValueError('ELMER_OUTPUT: invalid payload size.')
    header, marker, tail = payload.partition(b'<AppendedData encoding="raw">')
    raw = None
    if marker:
        block, end, footer = tail.rpartition(b'</AppendedData>')
        block = block.lstrip()
        if not end or not block.startswith(b'_') or footer.strip() != b'</VTKFile>':
            raise ValueError('ELMER_OUTPUT: malformed raw data envelope.')
        raw = memoryview(block)[1:]
        header += footer
    # Accept ordinary metadata comments. Reject DTDs, entities and non-ASCII
    # markup encodings before passing any content to the XML parser.
    if not header.isascii() or b'\0' in header or re.search(br'<!(?!--)', header):
        raise ValueError('ELMER_OUTPUT: declarative XML unsupported.')
    try:
        tree = ET.fromstring(header)
    except ET.ParseError as error:
        raise ValueError('ELMER_OUTPUT: malformed VTU header.') from error
    arrays = tree.findall('.//DataArray')
    count_bad = len(arrays) != min_data_arrays if exact_data_arrays else len(arrays) < min_data_arrays
    header_type = tree.get('header_type', 'UInt32')
    if raw is not None and (tree.get('byte_order') != 'LittleEndian' or 'compressor' in tree.attrib
                            or header_type not in ('UInt32', 'UInt64')
                            or tree.get('type') != 'UnstructuredGrid' or count_bad):
        raise ValueError('ELMER_OUTPUT: unsupported appended VTU layout.')
    return tree, raw, (8 if header_type == 'UInt64' else 4)


def _read_vtu_array(piece, path, count, components, raw, blocks, *, integer=False, header_bytes=4):
    arrays = piece.findall(path)
    if len(arrays) != 1:
        raise ValueError('ELMER_OUTPUT: absent/duplicate array.')
    return _decode_vtu_element(arrays[0], count, components, raw, blocks, integer=integer, header_bytes=header_bytes)


def _decode_vtu_element(a, count, components, raw, blocks, *, integer=False, header_bytes=4):
    if a.get('NumberOfComponents', '1') != str(components):
        raise ValueError('ELMER_OUTPUT: incorrect array dimensions.')
    if raw is None:
        if a.get('format', '').lower() != 'ascii':
            raise ValueError('ELMER_OUTPUT: explicit ASCII format required.')
        fields = (a.text or '').split()
        if len(fields) != count:
            raise ValueError('ELMER_OUTPUT: incomplete array.')
        values = np.array([int(x) if integer else float(x) for x in fields])
    else:
        if (a.get('format') != 'appended' or a.get('type') != ('Int32' if integer else 'Float64')
                or not re.fullmatch('[0-9]{1,10}', a.get('offset', '')) or (a.text or '').strip()):
            raise ValueError('ELMER_OUTPUT: unsupported appended array.')
        offset = int(a.get('offset'))
        size = count * (4 if integer else 8)
        end = offset + header_bytes + size
        if end > len(raw) or int.from_bytes(raw[offset:offset + header_bytes], 'little') != size:
            raise ValueError('ELMER_OUTPUT: invalid array byte count.')
        blocks.append((offset, end))
        values = np.frombuffer(raw, dtype='<i4' if integer else '<f8', offset=offset + header_bytes, count=count)
    if not np.isfinite(values).all():
        raise ValueError('ELMER_OUTPUT: nonfinite array.')
    return values


def _verify_appended_blocks(raw, blocks):
    if raw is None:
        return
    cursor = 0
    for start, end in sorted(blocks):
        if start != cursor:
            raise ValueError('ELMER_OUTPUT: missing or overlapping appended data.')
        cursor = end
    if bytes(raw[cursor:]) not in (b'', b'\n', b'\r\n'):
        raise ValueError('ELMER_OUTPUT: unexpected trailing raw data.')


def _validate_piece_geometry(tree, expected_xyz, expected_cells):
    pieces = tree.findall('./UnstructuredGrid/Piece')
    if tree.tag != 'VTKFile' or len(pieces) != 1:
        raise ValueError('ELMER_OUTPUT: one unstructured piece required.')
    piece = pieces[0]
    n = int(piece.get('NumberOfPoints', '-1'))
    m = int(piece.get('NumberOfCells', '-1'))
    if n <= 0 or m <= 0:
        raise ValueError('ELMER_OUTPUT: invalid piece point or cell count.')
    if expected_xyz is not None and n != len(expected_xyz):
        raise ValueError('ELMER_OUTPUT: node/cell coverage differs.')
    if expected_cells is not None and m != len(expected_cells):
        raise ValueError('ELMER_OUTPUT: node/cell coverage differs.')
    return piece, n, m


def read_temperatures(payload, data):
    tree, raw, header_bytes = _vtu_document(payload)
    blocks = []
    piece, n, m = _validate_piece_geometry(tree, data['xyz'], data['cells'])
    xyz = _read_vtu_array(piece, './Points/DataArray', n * 3, 3, raw, blocks, header_bytes=header_bytes).reshape(n, 3)
    if not np.allclose(xyz, data['xyz'], rtol=0, atol=1e-12):
        raise ValueError('ELMER_OUTPUT: coordinates or node order changed.')
    connectivity = _read_vtu_array(piece, './Cells/DataArray[@Name="connectivity"]', m * 4, 1, raw, blocks, integer=True, header_bytes=header_bytes).reshape(m, 4)
    expected = np.array([c['vertices'] for c in data['cells']])
    if not np.array_equal(np.sort(connectivity, axis=1), np.sort(expected, axis=1)):
        raise ValueError('ELMER_OUTPUT: cell topology/order changed.')
    if (not np.array_equal(_read_vtu_array(piece, './Cells/DataArray[@Name="offsets"]', m, 1, raw, blocks, integer=True, header_bytes=header_bytes), np.arange(1, m + 1) * 4)
            or not np.all(_read_vtu_array(piece, './Cells/DataArray[@Name="types"]', m, 1, raw, blocks, integer=True, header_bytes=header_bytes) == 10)):
        raise ValueError('ELMER_OUTPUT: only linear tetrahedra admitted.')
    # Elmer's field name is case-insensitive, but ambiguity is rejected.
    temps = [a for a in piece.findall('./PointData/DataArray') if a.get('Name', '').lower() == 'temperature']
    if len(temps) != 1:
        raise ValueError('ELMER_OUTPUT: exactly one nodal temperature field required.')
    name = temps[0].get('Name')
    if name not in ('temperature', 'Temperature'):
        raise ValueError('ELMER_OUTPUT: unsupported temperature spelling.')
    temperatures = _read_vtu_array(piece, f'./PointData/DataArray[@Name="{name}"]', n, 1, raw, blocks, header_bytes=header_bytes)
    _verify_appended_blocks(raw, blocks)
    if np.any(temperatures < 0):
        raise ValueError('ELMER_OUTPUT: temperature below absolute zero.')
    return temperatures


def read_multiphysics_vtu(payload, *, expected_xyz=None, expected_cells=None, expected_fields=()):
    """Decode Temperature, Displacement (3-comp), Potential, and AV from an Elmer VTU payload."""
    tree, raw, header_bytes = _vtu_document(
        payload,
        max_bytes=MULTIPHYSICS_MAX_VTU_BYTES,
        min_data_arrays=5,
        exact_data_arrays=False,
    )
    blocks = []
    piece, n, m = _validate_piece_geometry(tree, expected_xyz, expected_cells)
    xyz = _read_vtu_array(piece, './Points/DataArray', n * 3, 3, raw, blocks, header_bytes=header_bytes).reshape(n, 3)
    if expected_xyz is not None and not np.allclose(xyz, expected_xyz, rtol=0, atol=1e-12):
        raise ValueError('ELMER_OUTPUT: coordinates or node order changed.')
    connectivity = _read_vtu_array(piece, './Cells/DataArray[@Name="connectivity"]', m * 4, 1, raw, blocks, integer=True, header_bytes=header_bytes).reshape(m, 4)
    if expected_cells is not None:
        expected_conn = np.array([c['vertices'] for c in expected_cells])
        if not np.array_equal(np.sort(connectivity, axis=1), np.sort(expected_conn, axis=1)):
            raise ValueError('ELMER_OUTPUT: cell topology/order changed.')
    if (not np.array_equal(_read_vtu_array(piece, './Cells/DataArray[@Name="offsets"]', m, 1, raw, blocks, integer=True, header_bytes=header_bytes), np.arange(1, m + 1) * 4)
            or not np.all(_read_vtu_array(piece, './Cells/DataArray[@Name="types"]', m, 1, raw, blocks, integer=True, header_bytes=header_bytes) == 10)):
        raise ValueError('ELMER_OUTPUT: only linear tetrahedra admitted.')

    decoded_fields = {}
    units = {}
    seen_canonical = set()
    for elem in piece.findall('./PointData/DataArray'):
        raw_name = elem.get('Name', '')
        lowered = raw_name.lower()
        if lowered not in _MULTIPHYSICS_FIELD_SPECS:
            continue
        canonical_key, components, unit = _MULTIPHYSICS_FIELD_SPECS[lowered]
        if canonical_key in seen_canonical:
            raise ValueError(f'ELMER_OUTPUT: duplicate multiphysics field {raw_name!r}.')
        seen_canonical.add(canonical_key)
        values = _decode_vtu_element(elem, n * components, components, raw, blocks, header_bytes=header_bytes)
        if components > 1:
            values = values.reshape(n, components)
        if canonical_key == 'temperature_k' and np.any(values < 0):
            raise ValueError('ELMER_OUTPUT: temperature below absolute zero.')
        decoded_fields[canonical_key] = values
        units[canonical_key] = unit

    _verify_appended_blocks(raw, blocks)
    if not decoded_fields:
        raise ValueError('ELMER_OUTPUT: no supported PointData fields decoded from VTU.')
    for required in expected_fields:
        if required not in decoded_fields:
            raise ValueError(f'ELMER_OUTPUT: missing expected field {required!r}.')

    summary = {}
    for key, arr in decoded_fields.items():
        if arr.ndim == 2:
            mags = np.linalg.norm(arr, axis=1)
            summary[key] = {'min_norm': float(np.min(mags)), 'max_norm': float(np.max(mags)), 'unit': units[key]}
        else:
            summary[key] = {'min': float(np.min(arr)), 'max': float(np.max(arr)), 'unit': units[key]}

    return {
        'contract': 'spike/elmer-vtu-fields/v1',
        'node_count': n,
        'cell_count': m,
        'present_fields': sorted(decoded_fields),
        'fields': decoded_fields,
        'field_summary': summary,
        'output_sha256': hashlib.sha256(payload).hexdigest(),
    }


def normalize_result(request, payload, provenance):
    data = admit(request)
    temperatures = read_temperatures(payload, data)
    for node, value in data['fixed'].items():
        if abs(temperatures[node] - value) > 1e-7:
            raise ValueError('ELMER_OUTPUT: prescribed temperature mismatch.')
    reactions = np.zeros(len(temperatures))
    fluxes = []
    for cell, (volume, gradients) in zip(data['cells'], data['geometry']):
        nodes = cell['vertices']
        gradient = gradients.T @ temperatures[nodes]
        flux = -data['tensors'][cell['material_id']] @ gradient
        reactions[nodes] += -volume * gradients @ flux
        fluxes.append({'cell_id': cell['id'], 'heat_flux_w_m2': flux.tolist(), 'volume_m3': volume})
    fixed = sorted(data['fixed'])
    free = sorted(set(range(len(temperatures))) - set(fixed))
    scale = max(float(np.sum(np.abs(reactions[fixed]))), 1.0)
    residual = float(np.max(np.abs(reactions[free]))) if free else 0.0
    balance = float(np.sum(reactions[fixed]))
    if (not np.isfinite(reactions).all() or not all(np.isfinite(x['heat_flux_w_m2']).all() for x in fluxes)
            or residual > 1e-7 * scale or abs(balance) > 1e-7 * scale):
        raise ValueError('ELMER_OUTPUT: free-node residual or conservation gate failed.')
    return {'contract': 'spike/assembly-tetra-thermal-result/v1', 'status': 'experimental',
            'model_status': 'experimental', 'production_qualified': False, 'mode': 'steady_state',
            'temperature_units': 'K', 'node_temperatures_k': temperatures.tolist(),
            'cell_heat_flux_w_m2': fluxes, 'contacts': [],
            'reactions_w': {str(i): float(reactions[i]) for i in fixed},
            'heat_balance': {'source_w': 0., 'prescribed_flux_inward_w': 0.,
                             'temperature_reaction_inward_w': balance, 'imbalance_w': balance,
                             'convection_outward_w': 0., 'radiation_outward_w': 0.,
                             'acceptance_tolerance_w': 1e-7 * scale},
            'diagnostics': {'free_max_residual_w': residual, 'native_iteration_count': None},
            'boundary_evidence': {'omitted_faces_are_adiabatic': True,
                                  'omitted_adiabatic_faces': [list(f) for f in data['omitted']],
                                  'heat_flux_sign': 'positive_inward; vector flux follows Fourier law'},
            'provenance': {**provenance, 'solver_id': 'external.elmer', 'adapter_version': '0.1',
                           'request_sha256': digest(request), 'mesh_sha256': digest(request['mesh']),
                           'output_sha256': hashlib.sha256(payload).hexdigest(),
                           'object_map': request['mesh']['object_map'], 'coordinate_system': 'right_handed_xyz',
                           'length_units': 'm', 'flux_origin': 'P1 Fourier reconstruction from returned temperatures'},
            'limitations': ['Homogeneous steady P1 conduction only; unspecified faces adiabatic.',
                            'Experimental adapter; native correlation and human numerical review remain required.']}
