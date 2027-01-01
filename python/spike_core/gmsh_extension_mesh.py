# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
"""Owned complete tetrahedral extension result, independent of solver choice."""
import copy
import json
import itertools

from extension_sdk.python.spike_extension_sdk import read_bulk_artifact, write_bulk_artifact
from .assembly_field_handoff import digest
from .multiboard_identity import canonical_json_digest
from .runtime_locations import spike_scratch_root
from .tetra_mesh_refinement import _validate

CONTRACT = 'spike/gmsh-mesh/v1'
STEP_CONTRACT = 'spike/gmsh-step-mesh/v1'
MAX_BYTES = 8 * 1024**2
MAX_BULK_BYTES = 512 * 1024**2
MAX_BULK_CELLS = 2_000_000
MAX_BULK_VERTICES = 1_000_000

_REQUIRED_QUALITY_KEYS = (
    'num_nodes',
    'num_tets',
    'element_order',
    'num_inverted',
    'minimum_mean_ratio_quality',
    'mean_ratio_p05',
    'aspect_ratio_max',
    'min_dihedral_deg',
    'max_dihedral_deg',
    'cad_volume_m3',
    'mesh_volume_m3',
    'volume_rel_error',
)


def step_mesh_result(generated, *, runtime_provenance=None):
    """Wrap a multi-solid STEP CAD mesh result with strict honest status flags."""
    if not isinstance(generated, dict) or generated.get('status') != 'completed':
        raise ValueError('GMSH_STEP_MESH_STATE: expected completed STEP mesh generation output')
    metrics = generated.get('metrics')
    if not isinstance(metrics, dict) or any(key not in metrics for key in _REQUIRED_QUALITY_KEYS):
        missing = [key for key in _REQUIRED_QUALITY_KEYS if not isinstance(metrics, dict) or key not in metrics]
        raise ValueError(f'GMSH_STEP_MESH_METRICS: missing quality diagnostics: {missing}')
    result = copy.deepcopy(generated)
    result['contract'] = STEP_CONTRACT
    result['status'] = 'completed'
    result['solved'] = False
    result['model_status'] = 'experimental'
    result['production_qualified'] = False
    result['units'] = 'm'
    if runtime_provenance is not None:
        result['runtime_provenance'] = copy.deepcopy(runtime_provenance)
    return result


def admit_gmsh_mesh(raw, binding, *, extension_id='spike.gmsh-suite'):
    if not isinstance(raw, dict) or raw.get('contract') != CONTRACT:
        raise ValueError('GMSH_MESH_CONTRACT: expected typed Gmsh volume result')
    fields = {'contract','status','solved','model_status','production_qualified','units','coordinate_frame',
              'solver_mesh','nodes_mm','tetrahedra','triangles','boundary_faces','interface_faces','metrics',
              'fragment_ownership','geometry_evidence','provenance','compatibility'}
    optional_fields = {'admission', 'bulk_artifact'}
    if not (fields - {'solver_mesh', 'nodes_mm', 'tetrahedra', 'triangles', 'boundary_faces', 'interface_faces'}) <= set(raw):
        raise ValueError('GMSH_MESH_FIELDS: unexpected or missing result fields')
    if 'bulk_artifact' not in raw and (not fields <= set(raw) or set(raw)-fields-optional_fields):
        raise ValueError('GMSH_MESH_FIELDS: unexpected or missing result fields')
    if set(raw) - fields - optional_fields:
        raise ValueError('GMSH_MESH_FIELDS: unexpected or missing result fields')
    if (raw.get('status') != 'completed' or raw.get('solved') is not False or
            raw.get('model_status') != 'experimental' or raw.get('units') != 'mm' or
            raw.get('coordinate_frame') != 'normalized_board_local_mm' or raw.get('production_qualified') is not False):
        raise ValueError('GMSH_MESH_STATE: geometry result cannot claim a solved or qualified field')
    if len(json.dumps(raw, allow_nan=False).encode()) > MAX_BYTES:
        raise ValueError('GMSH_MESH_BUDGET: complete result exceeds 8 MiB; use coarser sizing or bulk_artifact')
    provenance = raw.get('provenance', {})
    if (provenance.get('design_id') != binding['design_id'] or
            provenance.get('design_digest_sha256') != binding['digest_sha256'] or
            provenance.get('extension_id') != extension_id):
        raise ValueError('GMSH_MESH_BINDING: result does not belong to the current design/extension')
    for key in ('request_sha256', 'job_sha256', 'mesh_sha256'):
        digest(provenance.get(key))

    if 'bulk_artifact' in raw:
        artifact = raw['bulk_artifact']
        read_bulk_artifact(artifact, allowed_roots=(spike_scratch_root(),), max_bytes=MAX_BULK_BYTES)
        counts = artifact.get('counts', {})
        if not isinstance(counts, dict) or not (0 < int(counts.get('cells', 0)) <= MAX_BULK_CELLS and 4 <= int(counts.get('vertices', 0)) <= MAX_BULK_VERTICES):
            raise ValueError('GMSH_MESH_BUDGET: bulk mesh cell/vertex counts exceed bounded admission limits')
        result = copy.deepcopy(raw)
        result['admission'] = {'contract': 'spike/extension-mesh-admission/v1', 'design_bound': True,
                               'complete_connectivity': True, 'physics_validated': False, 'cross_engine_reuse': False,
                               'bulk_backed': True}
        return result

    mesh = raw['solver_mesh']
    boundary = raw['boundary_faces']
    _validate(mesh, [{'vertices': f['vertices'], 'label': str(i)} for i,f in enumerate(boundary)], 100000, 100000)
    if mesh['units'] != 'mm' or canonical_json_digest(mesh) != provenance['mesh_sha256']:
        raise ValueError('GMSH_MESH_DIGEST: mesh content or units changed')
    if (raw.get('nodes_mm') != mesh['vertices'] or
            raw.get('tetrahedra') != [c['vertices'] for c in mesh['cells']] or
            raw.get('triangles') != [f['vertices'] for f in boundary]):
        raise ValueError('GMSH_MESH_TOPOLOGY: display arrays must equal the complete solver topology')
    if {s for cell in mesh['cells'] for s in cell['source_object_ids']} != set(mesh['object_map']):
        raise ValueError('GMSH_MESH_SOURCE: source ownership is incomplete')
    adjacent = {}
    for cell in mesh['cells']:
        for vertices in itertools.combinations(cell['vertices'], 3):
            adjacent.setdefault(tuple(sorted(vertices)), []).append(cell)
    interfaces = set()
    for records, expected_count in ((boundary, 1), (raw['interface_faces'], 2)):
        for face in records:
            vertices = tuple(sorted(face['vertices']))
            owners = adjacent.get(vertices, [])
            by_id = {c['id']: c for c in owners}
            if (len(owners) != expected_count or set(face['cell_ids']) != set(by_id) or
                    len(face['cell_ids']) != expected_count or
                    face['material_ids'] != [by_id[c]['material_id'] for c in face['cell_ids']] or
                    face['source_object_ids'] != sorted({s for c in owners for s in c['source_object_ids']})):
                raise ValueError('GMSH_MESH_FACE: CAD face ownership does not match its volume cells')
            if expected_count == 2:
                if vertices in interfaces:
                    raise ValueError('GMSH_MESH_FACE: duplicate material interface')
                interfaces.add(vertices)
    if any(len(cells) == 2 and cells[0]['material_id'] != cells[1]['material_id'] and face not in interfaces
           for face,cells in adjacent.items()):
        raise ValueError('GMSH_MESH_FACE: material interface coverage is incomplete')
    result = copy.deepcopy(raw)
    result['admission'] = {'contract': 'spike/extension-mesh-admission/v1', 'design_bound': True,
                           'complete_connectivity': True, 'physics_validated': False, 'cross_engine_reuse': False}
    return result


def mesh_result(generated, prepared, binding, *, artifact_dir=None):
    mesh = generated['mesh']
    mesh_sha = canonical_json_digest(mesh)
    provenance = {
        'extension_id': 'spike.gmsh-suite',
        'design_id': binding['design_id'],
        'design_digest_sha256': binding['digest_sha256'],
        'request_sha256': prepared['request_sha256'],
        'job_sha256': prepared['job_sha256'],
        'mesh_sha256': mesh_sha,
        'runtime': {**generated['runtime_provenance'],
                    'isolated_environment': generated.get('runtime_environment')},
        'operation': 'mesh_only',
        'geometry_source': 'explicit_normalized_complete_pcb_volume_model',
    }
    compatibility = {
        'thermal': 'Explicit physical materials and boundary/contact bindings required.',
        'em': 'Geometry only; no Maxwell ports, air region or absorbing boundaries created.',
        'si': 'Geometry only; no conductor terminals or S-parameter solver translator created.',
    }
    result = {
        'contract': CONTRACT, 'status': 'completed', 'solved': False, 'model_status': 'experimental',
        'production_qualified': False, 'units': 'mm', 'coordinate_frame': 'normalized_board_local_mm',
        'solver_mesh': mesh, 'nodes_mm': mesh['vertices'], 'tetrahedra': [c['vertices'] for c in mesh['cells']],
        'triangles': generated['boundary_triangles'], 'boundary_faces': generated['boundary_faces'],
        'interface_faces': generated['interface_faces'], 'metrics': generated['metrics'],
        'fragment_ownership': generated['fragment_ownership'],
        'geometry_evidence': prepared['geometry_evidence'],
        'provenance': provenance,
        'compatibility': compatibility,
    }
    encoded = json.dumps(result, allow_nan=False).encode()
    if len(encoded) > MAX_BYTES:
        import numpy as np
        target_dir = artifact_dir or (spike_scratch_root() / 'artifacts' / prepared['job_sha256'])
        arrays = {
            'vertices_mm': np.asarray(mesh['vertices'], dtype=np.float64),
            'tetrahedra': np.asarray([c['vertices'] for c in mesh['cells']], dtype=np.int32),
            'triangles': np.asarray(generated['boundary_triangles'], dtype=np.int32),
        }
        bulk_ref = write_bulk_artifact(
            target_dir,
            'gmsh-mesh.npz',
            arrays,
            fmt='npz',
            counts={
                'vertices': len(mesh['vertices']),
                'cells': len(mesh['cells']),
                'triangles': len(generated['boundary_triangles']),
                'boundary_faces': len(generated['boundary_faces']),
                'interface_faces': len(generated['interface_faces']),
            },
            summary={'metrics': generated['metrics'], 'mesh_sha256': mesh_sha},
            solved=False,
            mesh_kind='tetrahedral',
        )
        result = {
            'contract': CONTRACT, 'status': 'completed', 'solved': False, 'model_status': 'experimental',
            'production_qualified': False, 'units': 'mm', 'coordinate_frame': 'normalized_board_local_mm',
            'bulk_artifact': bulk_ref,
            'metrics': generated['metrics'],
            'fragment_ownership': generated['fragment_ownership'],
            'geometry_evidence': prepared['geometry_evidence'],
            'provenance': provenance,
            'compatibility': compatibility,
        }
    return admit_gmsh_mesh(result, binding)
