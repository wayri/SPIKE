# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
"""Original fixed Elmer SIF/mesh translator for admitted P1 thermal and multiphysics cases.

Uses the existing tetra thermal admission and weak-form geometry. No native
snippets, project paths, arbitrary equations or solver procedures are accepted.
"""
import hashlib
import itertools
import json
import math

from ..assembly_tetra_thermal_validation import validate_request
from .multiphysics_sif import (
    EXTENDED_MAX_CELLS,
    EXTENDED_MAX_REQUEST_BYTES,
    EXTENDED_MAX_VERTICES,
    SUPPORTED_PHYSICS,
    _PHYSICS_CATALOG,
    _TET10_FACES,
    _append_elastic_material_lines,
    _append_pressure_bc_line,
    _append_thermal_bc_lines,
    _append_traction_bc_lines,
    _build_multiphysics_sif,
    _finite_number,
    _finite_vec3,
    _positive_int,
    _resolve_angular_frequency,
    _solver_block,
    list_supported_physics,
)

__all__ = [
    'EXTENDED_MAX_CELLS',
    'EXTENDED_MAX_REQUEST_BYTES',
    'EXTENDED_MAX_VERTICES',
    'SUPPORTED_PHYSICS',
    '_PHYSICS_CATALOG',
    '_TET10_FACES',
    'admit',
    'compile_case',
    'compile_multiphysics_case',
    'digest',
    'list_supported_physics',
]


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    allow_nan=False).encode()).hexdigest()


def admit(request):
    # Bound before the existing, more general geometric audit allocates arrays.
    encoded = json.dumps(request, allow_nan=False).encode()
    if len(encoded) > 4 * 1024**2:
        raise ValueError('ELMER_INPUT_LIMIT: request exceeds 4 MiB.')
    mesh = request.get('mesh', {}) if isinstance(request, dict) else {}
    if (not isinstance(mesh, dict) or not isinstance(mesh.get('vertices'), list)
            or not isinstance(mesh.get('cells'), list)):
        raise ValueError('ELMER_INPUT: a solver mesh is required.')
    if len(mesh['vertices']) > 4096 or len(mesh['cells']) > 10000:
        raise ValueError('ELMER_INPUT_LIMIT: at most 4096 vertices and 10000 cells.')
    data = validate_request(request)
    materials = request['materials']
    if (len(materials) != 1 or type(materials[0]['thermal_conductivity_w_mk']) not in (int, float)
            or request.get('contacts') or request.get('heat_sources_w_m3')
            or 'radiation_exchange' in request
            or any(b['type'] not in ('temperature', 'adiabatic') for b in request['boundaries'])):
        raise ValueError('ELMER_TRANSLATION_UNSUPPORTED: homogeneous scalar k, temperature/adiabatic boundaries only.')
    if not data['fixed']:
        raise ValueError('ELMER_UNANCHORED: a fixed temperature is required.')
    # Each connected volume needs a temperature anchor; no implicit gauge.
    parent = list(range(len(data['xyz'])))
    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for cell in data['cells']:
        for i in cell['vertices'][1:]:
            parent[root(i)] = root(cell['vertices'][0])
    if {root(i) for i in range(len(parent))} - {root(i) for i in data['fixed']}:
        raise ValueError('ELMER_UNANCHORED: disconnected volume without temperature boundary.')
    return data


def compile_case(request):
    data = admit(request)
    xyz, cells = data['xyz'], data['cells']
    faces = {}
    for index, cell in enumerate(cells, 1):
        for face in itertools.combinations(cell['vertices'], 3):
            faces.setdefault(tuple(sorted(face)), []).append(index)
    labels = {tuple(sorted(b['vertices'])): i for i, b in enumerate(request['boundaries'], 1)}
    boundary = []
    for face, owners in sorted(faces.items()):
        if len(owners) == 1:
            boundary.append(f"{len(boundary)+1} {labels.get(face, len(labels)+1)} {owners[0]} 0 303 " + ' '.join(str(i+1) for i in face))
    files = {
        'mesh.header': f'{len(xyz)} {len(cells)} {len(boundary)}\n2\n504 {len(cells)}\n303 {len(boundary)}\n',
        'mesh.nodes': ''.join(f"{i} -1 " + ' '.join(format(float(v), '.17g') for v in p) + '\n' for i, p in enumerate(xyz, 1)),
        'mesh.elements': ''.join(f"{i} 1 504 " + ' '.join(str(n+1) for n in c['vertices']) + '\n' for i, c in enumerate(cells, 1)),
        'mesh.boundary': '\n'.join(boundary)+'\n',
    }
    k = float(request['materials'][0]['thermal_conductivity_w_mk'])
    sif = '''Header
  CHECK KEYWORDS Warn
  Mesh DB "." "."
End
Simulation
  Coordinate System = Cartesian 3D
  Simulation Type = Steady State
  Steady State Max Iterations = 1
  Output Intervals = 1
End
Body 1
  Target Bodies(1) = 1
  Equation = 1
  Material = 1
End
Equation 1
  Active Solvers(1) = 1
End
Solver 1
  Equation = Heat Equation
  Procedure = "HeatSolve" "HeatSolver"
  Variable = Temperature
  Variable DOFs = 1
  Linear System Solver = Iterative
  Linear System Iterative Method = CG
  Linear System Preconditioning = Diagonal
  Linear System Max Iterations = 10000
  Linear System Convergence Tolerance = 1.0e-12
  Linear System Abort Not Converged = True
  Steady State Convergence Tolerance = 1.0e-10
End
Solver 2
  Exec Solver = After Saving
  Equation = ResultOutput
  Procedure = "ResultOutputSolve" "ResultOutputSolver"
  Output File Name = "thermal"
  Vtu Format = Logical True
  Binary Output = Logical True
  Save Bulk Only = Logical True
  Single Precision = Logical False
  Scalar Field 1 = String Temperature
End
'''
    sif += f'Material 1\n  Heat Conductivity = {k:.17g}\nEnd\n'
    for i, b in enumerate(request['boundaries'], 1):
        if b['type'] == 'temperature':
            sif += f'Boundary Condition {i}\n  Target Boundaries(1) = {i}\n  Temperature = {float(b["temperature_k"]):.17g}\nEnd\n'
    files['case.sif'] = sif
    return {'contract': 'spike/elmer-thermal-case/v1', 'files': files,
            'request_sha256': digest(request), 'mesh_sha256': digest(request['mesh']),
            'files_sha256': {k: hashlib.sha256(v.encode('ascii')).hexdigest() for k, v in files.items()},
            'node_map': list(range(len(xyz))), 'cell_map': [c['id'] for c in cells],
            'object_map': request['mesh']['object_map'], 'coordinate_system': 'right_handed_xyz',
            'units': 'm', 'production_qualified': False}


def compile_multiphysics_case(request):
    """Translate multi-material thermal and multiphysics requests (11 physics modes, TET4/TET10) to Elmer mesh+SIF."""
    if not isinstance(request, dict):
        raise ValueError('ELMER_INPUT: request must be an object.')
    encoded = json.dumps(request, allow_nan=False).encode()
    if len(encoded) > EXTENDED_MAX_REQUEST_BYTES:
        raise ValueError('ELMER_INPUT_LIMIT: extended request exceeds 256 MiB.')
    physics = request.get('physics', 'thermal')
    if physics not in SUPPORTED_PHYSICS:
        raise ValueError(f'ELMER_PHYSICS_UNSUPPORTED: expected one of {SUPPORTED_PHYSICS}.')
    mesh = request.get('mesh')
    if not isinstance(mesh, dict) or not isinstance(mesh.get('vertices'), list) or not isinstance(mesh.get('cells'), list):
        raise ValueError('ELMER_INPUT: a solver mesh is required.')
    xyz = mesh['vertices']
    cells = mesh['cells']
    if not (4 <= len(xyz) <= EXTENDED_MAX_VERTICES and 1 <= len(cells) <= EXTENDED_MAX_CELLS):
        raise ValueError('ELMER_INPUT_LIMIT: mesh node/cell counts out of extended bounds.')
    if any(not isinstance(p, list) or len(p) != 3 or not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in p) for p in xyz):
        raise ValueError('ELMER_INPUT: vertices must be finite 3D coordinates.')
    units = mesh.get('units', 'm')
    if units not in ('m', 'mm'):
        raise ValueError('ELMER_INPUT: mesh units must be m or mm.')
    scale = 1.0 if units == 'm' else 1e-3

    materials = request.get('materials')
    if not isinstance(materials, list) or not materials:
        raise ValueError('ELMER_INPUT: materials list is required.')
    mat_by_id = {m['id']: idx for idx, m in enumerate(materials, 1) if isinstance(m, dict) and isinstance(m.get('id'), str)}
    if len(mat_by_id) != len(materials):
        raise ValueError('ELMER_INPUT: materials must have unique string IDs.')

    first_verts = cells[0].get('vertices') if isinstance(cells[0], dict) else None
    if not isinstance(first_verts, list) or len(first_verts) not in (4, 10):
        raise ValueError('ELMER_INPUT: linear TET4 (4-node) or quadratic TET10 (10-node) cells required.')
    cell_nverts = len(first_verts)
    is_tet10 = cell_nverts == 10
    vol_type = 510 if is_tet10 else 504
    bnd_type = 306 if is_tet10 else 303

    for cell in cells:
        verts = cell.get('vertices') if isinstance(cell, dict) else None
        if (not isinstance(verts, list) or len(verts) != cell_nverts
                or any(type(v) is not int or not 0 <= v < len(xyz) for v in verts)
                or len(set(verts)) != cell_nverts):
            raise ValueError(f'ELMER_INPUT: uniformly {cell_nverts}-node tetrahedral cells required.')
        if cell.get('material_id') not in mat_by_id:
            raise ValueError(f"ELMER_INPUT: unknown cell material_id {cell.get('material_id')!r}.")

    boundaries = request.get('boundaries', [])
    if not isinstance(boundaries, list) or not boundaries:
        raise ValueError('ELMER_INPUT: boundaries list is required.')

    faces = {}
    for index, cell in enumerate(cells, 1):
        verts = cell['vertices']
        if is_tet10:
            for local_face in _TET10_FACES:
                fverts = [verts[k] for k in local_face]
                key = tuple(sorted(fverts[:3]))
                faces.setdefault(key, []).append((index, fverts))
        else:
            for face in itertools.combinations(verts, 3):
                key = tuple(sorted(face))
                faces.setdefault(key, []).append((index, list(face)))

    labels3 = {}
    labels6 = {}
    for i, b in enumerate(boundaries, 1):
        if isinstance(b, dict) and isinstance(b.get('vertices'), list):
            bverts = b['vertices']
            key = tuple(sorted(bverts))
            if len(bverts) == 6:
                labels6[key] = i
            elif len(bverts) == 3:
                labels3[key] = i
    default_bnd_id = len(boundaries) + 1
    boundary_lines = []
    for key, owners in sorted(faces.items()):
        if len(owners) == 1:
            owner_idx, fverts = owners[0]
            if is_tet10:
                bid = labels6.get(tuple(sorted(fverts)), labels3.get(key, default_bnd_id))
            else:
                bid = labels3.get(key, default_bnd_id)
            boundary_lines.append(
                f"{len(boundary_lines)+1} {bid} {owner_idx} 0 {bnd_type} "
                + ' '.join(str(i + 1) for i in fverts)
            )

    files = {
        'mesh.header': f'{len(xyz)} {len(cells)} {len(boundary_lines)}\n2\n{vol_type} {len(cells)}\n{bnd_type} {len(boundary_lines)}\n',
        'mesh.nodes': ''.join(f"{i} -1 " + ' '.join(format(float(v) * scale, '.17g') for v in p) + '\n' for i, p in enumerate(xyz, 1)),
        'mesh.elements': ''.join(f"{i} {mat_by_id[c['material_id']]} {vol_type} " + ' '.join(str(n + 1) for n in c['vertices']) + '\n' for i, c in enumerate(cells, 1)),
        'mesh.boundary': '\n'.join(boundary_lines) + '\n',
    }

    heat_sources = request.get('heat_sources_w_m3', {})
    if not isinstance(heat_sources, dict):
        raise ValueError('ELMER_INPUT: heat_sources_w_m3 must be an object.')
    current_densities = request.get('current_density_a_m2', {})
    if not isinstance(current_densities, dict):
        raise ValueError('ELMER_INPUT: current_density_a_m2 must be an object.')

    files['case.sif'] = _build_multiphysics_sif(
        physics, request, materials, boundaries, heat_sources, current_densities,
    )
    return {
        'contract': 'spike/elmer-multiphysics-case/v1',
        'physics': physics,
        'files': files,
        'request_sha256': digest(request),
        'mesh_sha256': digest(mesh),
        'files_sha256': {k: hashlib.sha256(v.encode('ascii')).hexdigest() for k, v in files.items()},
        'node_map': list(range(len(xyz))),
        'cell_map': [c.get('id', f'c{i}') for i, c in enumerate(cells)],
        'object_map': mesh.get('object_map', {}),
        'element_order': 2 if is_tet10 else 1,
        'elmer_element_type': vol_type,
        'coordinate_system': 'right_handed_xyz',
        'units': 'm',
        'production_qualified': False,
    }
