# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
"""Original typed planar-PCB solid compiler using an injected Gmsh OCC API.

No caller scripts/CAD files are executed. The caller owns process isolation,
dependency admission and Gmsh initialization/finalization. Output limits are
checked after meshing: they are NOT OS memory limits or production qualification.
"""
from __future__ import annotations

import hashlib
import itertools
import math
from pathlib import Path

from extensions.gmsh_suite.profile_v2 import (
    ALGORITHM_3D_MAP,
    ALLOWED_MSH_VERSIONS,
    build_gmsh5_options,
    normalize_msh_version,
)

MAX_STEP_BYTES = 64 * 1024**2
_REQUIRED_MESH_KEYS = ('min_size_mm', 'max_size_mm', 'max_cells', 'max_vertices')
_OPTIONAL_MESH_KEYS = (
    'algorithm_3d',
    'element_order',
    'msh_version',
    'export_msh_path',
    'threads',
    'binary',
    'mesh_size_from_curvature',
)
_STEP_ALLOWED_KEYS = (
    'step_path',
    'min_size_m',
    'max_size_m',
    'element_order',
    'algorithm_3d',
    'msh_version',
    'export_msh_path',
    'mesh_size_from_curvature',
    'refinement_boxes',
    'distance_refinement',
    'boundary_layer',
    'threads',
    'binary',
    'max_cells',
    'max_vertices',
)

class OccMeshingError(ValueError):
    """Invalid geometry, ambiguous ownership, or failed mesh acceptance."""


def _require(test, message):
    if not test:
        raise OccMeshingError(message)


def _keys(value, keys):
    _require(isinstance(value, dict) and set(value) == set(keys), 'Unexpected contract fields.')


def _number(value):
    try:
        valid = type(value) in (int, float) and math.isfinite(value) and abs(value) <= 1e6
    except OverflowError:
        valid = False
    _require(valid, 'Expected a finite bounded number, not bool or text.')
    return float(value)


def _loop(value, max_points=2048):
    _require(isinstance(value, list) and 3 <= len(value) <= max_points, 'Invalid polygon vertex count.')
    for point in value:
        _require(isinstance(point, list) and len(point) == 2, 'Invalid planar point.')
        for coordinate in point:
            _number(coordinate)
    _require(len({tuple(p) for p in value}) == len(value), 'Repeated polygon vertex.')


def validate_request(request, *, max_cells=100000, max_vertices=100000):
    """Validate all geometry before calling the native kernel."""
    if isinstance(request, dict) and request.get('contract') == 'spike/gmsh-occ-assembly/v1':
        from .assembly_thermal_joint_mesh import validate_joint_job
        validate_joint_job(request)
        return
    if isinstance(request, dict) and request.get('contract') == 'spike/gmsh-occ-step/v1':
        from .assembly_thermal_cad import validate_step_job
        validate_step_job(request)
        return
    _require(isinstance(request, dict), 'Request must be an object.')
    focused = request.get('contract') == 'spike/gmsh-occ-mesh/v2'
    _keys(request, ('contract', 'solids', 'mesh', 'object_metadata', 'focus') if focused
          else ('contract', 'solids', 'mesh'))
    _require(request['contract'] in ('spike/gmsh-occ-mesh/v1', 'spike/gmsh-occ-mesh/v2'),
             'Unsupported contract.')
    solid_limit, point_limit = (10000, 131072) if focused else (64, 2048)
    solids = request['solids']
    _require(isinstance(solids, list) and 1 <= len(solids) <= solid_limit, 'Invalid solid budget.')
    names, total_points = set(), 0
    for solid in solids:
        _keys(solid, ('id', 'material_id', 'priority', 'shape'))
        for key in ('id', 'material_id'):
            _require(isinstance(solid[key], str) and 0 < len(solid[key]) <= 256, 'Invalid identity.')
        _require(solid['id'] not in names, 'Duplicate source identity.')
        names.add(solid['id'])
        _require(type(solid['priority']) is int and abs(solid['priority']) <= 1000000, 'Invalid priority.')
        shape = solid['shape']
        _require(isinstance(shape, dict), 'Invalid shape.')
        if shape.get('kind') == 'polygon_prism':
            _keys(shape, ('kind', 'outer_mm', 'holes_mm', 'z_min_mm', 'z_max_mm'))
            _require(isinstance(shape['holes_mm'], list) and len(shape['holes_mm']) <= 128, 'Invalid holes.')
            for loop in [shape['outer_mm'], *shape['holes_mm']]:
                _loop(loop, point_limit)
                total_points += len(loop)
            try:
                from shapely.geometry import Polygon
            except ImportError as error:
                raise OccMeshingError("GMSH_DEPENDENCY: polygon validation requires Shapely in the optional OCC runtime.") from error
            polygon = Polygon(shape['outer_mm'], shape['holes_mm'])
            _require(polygon.is_valid and not polygon.is_empty and polygon.area > 1e-12,
                     'Polygon must be simple with valid non-touching holes and positive area.')
        elif shape.get('kind') == 'tube':
            _keys(shape, ('kind', 'center_mm', 'outer_radius_mm', 'inner_radius_mm', 'z_min_mm', 'z_max_mm'))
            _require(isinstance(shape['center_mm'], list) and len(shape['center_mm']) == 2, 'Invalid center.')
            for coordinate in shape['center_mm']:
                _number(coordinate)
            outer, inner = _number(shape['outer_radius_mm']), _number(shape['inner_radius_mm'])
            _require(0 <= inner < outer and outer-inner >= 1e-6, 'Invalid tube radii.')
        else:
            raise OccMeshingError('Unsupported shape; only polygon prisms and analytic tubes are accepted.')
        _require(_number(shape['z_max_mm'])-_number(shape['z_min_mm']) >= 1e-6, 'Invalid solid thickness.')
    _require(total_points <= point_limit, 'Total polygon vertex budget exceeded.')
    options = request['mesh']
    _require(isinstance(options, dict), 'Unexpected contract fields.')
    _require(set(_REQUIRED_MESH_KEYS) <= set(options) and
             not (set(options) - set(_REQUIRED_MESH_KEYS) - set(_OPTIONAL_MESH_KEYS)),
             'Unexpected contract fields.')
    _require(1e-6 <= _number(options['min_size_mm']) <= _number(options['max_size_mm']), 'Invalid mesh size.')
    for key, ceiling in (('max_cells', max_cells), ('max_vertices', max_vertices)):
        _require(type(options[key]) is int and 4 <= options[key] <= ceiling, 'Invalid output budget.')
    _validate_optional_mesh_options(options)
    if focused:
        metadata = request['object_metadata']
        _require(isinstance(metadata, dict) and set(metadata) == names,
                 'Object metadata must cover every source solid exactly.')
        for value in metadata.values():
            _require(isinstance(value, dict) and 'kind' in value and
                     set(value) <= {'kind', 'net', 'layer'} and
                     all(isinstance(item, str) and 0 < len(item) <= 256 for item in value.values()),
                     'Invalid source metadata.')
        from .pcb_focus_sizing import plan_focus_regions
        plan = plan_focus_regions(solids, metadata, request['focus'], include_solids=False)
        _require(options['max_size_mm'] == request['focus']['coarse_size_mm'],
                 'Global maximum size must match the coarse background target.')
        _require(options['min_size_mm'] <= min(region['target_size_mm'] for region in plan['regions']),
                 'Global minimum size would clamp the focus target.')
        for region in plan['regions']:
            thickness = (options['max_size_mm']-region['target_size_mm'])/region['growth_rate']
            _require(math.isfinite(thickness) and thickness <= 1e6,
                     'Focus transition thickness exceeds the bounded CAD coordinate range.')


def _validate_optional_mesh_options(options):
    if 'algorithm_3d' in options:
        algo = options['algorithm_3d']
        _require(isinstance(algo, str) and algo in ALGORITHM_3D_MAP,
                 f'Unsupported algorithm_3d: {algo!r}')
    if 'element_order' in options:
        order = options['element_order']
        _require(type(order) is int and order in (1, 2), 'element_order must be 1 or 2.')
    if 'msh_version' in options and options['msh_version'] is not None:
        try:
            normalize_msh_version(options['msh_version'])
        except ValueError as error:
            raise OccMeshingError(str(error)) from error
    if 'export_msh_path' in options and options['export_msh_path'] is not None:
        export_path = options['export_msh_path']
        _require(isinstance(export_path, str) and 0 < len(export_path.strip()) <= 4096,
                 'export_msh_path must be a non-empty string path.')
        p = Path(export_path)
        _require(not p.is_symlink(), 'export_msh_path must not be a symlink.')
    if 'threads' in options:
        _require(type(options['threads']) is int and 1 <= options['threads'] <= 256,
                 'threads must be an integer between 1 and 256.')
    if 'binary' in options:
        _require(type(options['binary']) is bool, 'binary must be boolean.')
    if 'mesh_size_from_curvature' in options:
        _require(type(options['mesh_size_from_curvature']) is int and
                 0 <= options['mesh_size_from_curvature'] <= 1024,
                 'mesh_size_from_curvature must be an integer between 0 and 1024.')


def _vec_sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _vec_cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _vec_dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _vec_norm(a):
    return math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])


def _percentile(sorted_values, pct):
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return float(sorted_values[0])
    pos = (pct / 100.0) * (len(sorted_values) - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return float(sorted_values[lo])
    frac = pos - lo
    return float(sorted_values[lo] * (1.0 - frac) + sorted_values[hi] * frac)


def _swap_tet10_orientation(indices):
    """Swap corners 0 and 1 of a Gmsh TET10 while preserving mid-edge correspondence."""
    swapped = list(indices)
    swapped[0], swapped[1] = swapped[1], swapped[0]
    swapped[5], swapped[6] = swapped[6], swapped[5]
    swapped[7], swapped[9] = swapped[9], swapped[7]
    return swapped


def compute_tet_quality_metrics(
    points,
    tets,
    *,
    cad_volume_m3=None,
    element_order=1,
    volume_scale_to_m3=1.0,
    num_inverted_override=None,
):
    """Compute exact analytical quality diagnostics over corner tetrahedra.

    Args:
        points: Sequence of (x, y, z) coordinates.
        tets: Sequence of 4-index (or >=4-index corner-first) tetrahedra.
        cad_volume_m3: Reference CAD volume in m^3 (defaults to mesh volume if None).
        element_order: 1 (TET4) or 2 (TET10).
        volume_scale_to_m3: Conversion factor from coordinate volume^3 to m^3
            (1.0 for meters, 1e-9 for millimeters).
        num_inverted_override: Optional pre-flip inverted element count.
    """
    _require(element_order in (1, 2), 'element_order must be 1 or 2.')
    qualities = []
    aspect_ratios = []
    min_dihedral = math.inf
    max_dihedral = -math.inf
    mesh_volume_raw = 0.0
    num_inverted = 0

    for tet in tets:
        c0, c1, c2, c3 = (points[int(tet[k])] for k in range(4))
        u = _vec_sub(c1, c0)
        v = _vec_sub(c2, c0)
        w = _vec_sub(c3, c0)
        vw = _vec_cross(v, w)
        det = _vec_dot(u, vw)
        if det < 0.0:
            num_inverted += 1
        abs_det = abs(det)
        vol = abs_det / 6.0
        mesh_volume_raw += vol

        # Mean-ratio quality: 1.0 for regular tetrahedron, -> 0 for sliver.
        edge_sq_sum = (
            _vec_dot(u, u) + _vec_dot(v, v) + _vec_dot(w, w) +
            _vec_dot(_vec_sub(c2, c1), _vec_sub(c2, c1)) +
            _vec_dot(_vec_sub(c3, c1), _vec_sub(c3, c1)) +
            _vec_dot(_vec_sub(c3, c2), _vec_sub(c3, c2))
        )
        if abs_det > 0.0 and edge_sq_sum > 0.0:
            q = 12.0 * (abs_det / 2.0) ** (2.0 / 3.0) / edge_sq_sum
        else:
            q = 0.0
        qualities.append(q)

        # Face outward unit normals & total surface area.
        face_defs = (
            (c1, c2, c3, c0),
            (c0, c2, c3, c1),
            (c0, c1, c3, c2),
            (c0, c1, c2, c3),
        )
        unit_normals = []
        area_total = 0.0
        for fa, fb, fc, opp in face_defs:
            n = _vec_cross(_vec_sub(fb, fa), _vec_sub(fc, fa))
            n_len = _vec_norm(n)
            area_total += 0.5 * n_len
            if n_len > 0.0:
                # Orient outward (away from opposite vertex).
                if _vec_dot(n, _vec_sub(opp, fa)) > 0.0:
                    n = (-n[0], -n[1], -n[2])
                unit_normals.append((n[0] / n_len, n[1] / n_len, n[2] / n_len))

        # Circumradius-to-inradius aspect ratio R / (3r) = 1.0 for regular tet.
        if abs_det > 0.0 and area_total > 0.0:
            wu = _vec_cross(w, u)
            uv = _vec_cross(u, v)
            u2, v2, w2 = _vec_dot(u, u), _vec_dot(v, v), _vec_dot(w, w)
            num_vec = (
                u2 * vw[0] + v2 * wu[0] + w2 * uv[0],
                u2 * vw[1] + v2 * wu[1] + w2 * uv[1],
                u2 * vw[2] + v2 * wu[2] + w2 * uv[2],
            )
            circumradius = _vec_norm(num_vec) / (2.0 * abs_det)
            inradius = (3.0 * vol) / area_total
            ar = circumradius / (3.0 * inradius) if inradius > 0.0 else math.inf
        else:
            ar = math.inf
        aspect_ratios.append(ar)

        # Six interior dihedral angles between outward face normals.
        if len(unit_normals) == 4:
            for i in range(4):
                for j in range(i + 1, 4):
                    cos_angle = max(-1.0, min(1.0, -_vec_dot(unit_normals[i], unit_normals[j])))
                    deg = math.degrees(math.acos(cos_angle))
                    if deg < min_dihedral:
                        min_dihedral = deg
                    if deg > max_dihedral:
                        max_dihedral = deg

    if num_inverted_override is not None:
        num_inverted = int(num_inverted_override)
    sorted_q = sorted(qualities)
    mesh_volume_m3 = mesh_volume_raw * float(volume_scale_to_m3)
    ref_cad_m3 = mesh_volume_m3 if cad_volume_m3 is None else float(cad_volume_m3)
    volume_rel_error = (
        abs(mesh_volume_m3 - ref_cad_m3) / abs(ref_cad_m3)
        if ref_cad_m3 != 0.0 else 0.0
    )
    finite_ar = [a for a in aspect_ratios if math.isfinite(a)]
    aspect_ratio_max = (
        max(finite_ar) if len(finite_ar) == len(aspect_ratios) and finite_ar
        else (math.inf if aspect_ratios else 0.0)
    )
    return {
        'num_nodes': int(len(points)),
        'num_tets': int(len(tets)),
        'element_order': int(element_order),
        'num_inverted': int(num_inverted),
        'minimum_mean_ratio_quality': float(sorted_q[0]) if sorted_q else 0.0,
        'mean_ratio_p05': _percentile(sorted_q, 5.0),
        'aspect_ratio_max': float(aspect_ratio_max),
        'min_dihedral_deg': float(min_dihedral) if math.isfinite(min_dihedral) else 0.0,
        'max_dihedral_deg': float(max_dihedral) if math.isfinite(max_dihedral) else 0.0,
        'cad_volume_m3': ref_cad_m3,
        'mesh_volume_m3': mesh_volume_m3,
        'volume_rel_error': float(volume_rel_error),
    }


def _apply_profile_options(
    gmsh,
    *,
    algorithm_3d,
    element_order,
    h_min,
    h_max,
    threads,
    msh_version,
    binary,
    mesh_size_from_curvature,
    preserve_save_all=False,
):
    """Apply deterministic Gmsh options produced by profile_v2.build_gmsh5_options."""
    options = build_gmsh5_options(
        algorithm_3d=algorithm_3d,
        element_order=element_order,
        h_min_m=h_min,
        h_max_m=h_max,
        threads=threads,
        msh_version=msh_version,
        binary=binary,
        mesh_size_from_curvature=mesh_size_from_curvature,
    )
    for key, value in options.items():
        if key == 'hybrid_hex_dominant':
            continue
        if preserve_save_all and key == 'Mesh.SaveAll':
            continue
        gmsh.option.setNumber(key, value)
    return options


def _export_msh_file(gmsh, export_msh_path, *, msh_version, binary):
    """Write native Gmsh .msh file for ElmerGrid / OpenFOAM interoperability."""
    target = Path(export_msh_path)
    _require(not target.is_symlink(), 'export_msh_path must not be a symlink.')
    target.parent.mkdir(parents=True, exist_ok=True)
    gmsh.option.setNumber('Mesh.MshFileVersion', normalize_msh_version(msh_version))
    gmsh.option.setNumber('Mesh.Binary', 1 if binary else 0)
    gmsh.write(str(target))
    _require(target.is_file() and target.stat().st_size > 0,
             f'Gmsh failed to export non-empty mesh file: {target}')
    return str(target.resolve())


def _focus_fields(gmsh, plan, coarse_size):
    """Create fixed numeric fields only; no caller expressions or scripts."""
    fields = gmsh.model.mesh.field
    tags = []
    for region in plan['regions']:
        tag = fields.add('Box')
        tags.append(tag)
        low, high = region['bounds_mm']
        halo = region['halo_mm']
        values = {'VIn': region['target_size_mm'], 'VOut': coarse_size,
                  'Thickness': (coarse_size-region['target_size_mm'])/region['growth_rate']}
        for axis, name in enumerate(('X', 'Y', 'Z')):
            values[name+'Min'], values[name+'Max'] = low[axis]-halo, high[axis]+halo
        for name, value in values.items():
            fields.setNumber(tag, name, value)
    minimum = fields.add('Min')
    fields.setNumbers(minimum, 'FieldsList', tags)
    fields.setAsBackgroundMesh(minimum)
    # Small copper edges do not force their fine size across whole adjacent
    # board volumes. Geometric edge/curve constraints still remain mandatory.
    gmsh.option.setNumber('Mesh.MeshSizeExtendFromBoundary', 0)
    gmsh.option.setNumber('Mesh.MeshSizeFromPoints', 0)


def _solid(occ, shape, model=None, *, apply_transform=True):
    if shape['kind'] == 'step_solid':
        from .assembly_thermal_cad import import_step_solid
        return import_step_solid(occ, shape, model, apply_transform=apply_transform)
    z, height = shape['z_min_mm'], shape['z_max_mm']-shape['z_min_mm']
    if shape['kind'] == 'polygon_prism' and not shape['holes_mm']:
        ring = shape['outer_mm']
        xs, ys = sorted({p[0] for p in ring}), sorted({p[1] for p in ring})
        if len(ring) == 4 and len(xs) == len(ys) == 2 and all(
                a[0] == b[0] or a[1] == b[1] for a,b in zip(ring,ring[1:]+ring[:1])):
            return occ.addBox(xs[0],ys[0],z,xs[1]-xs[0],ys[1]-ys[0],height)
    if shape['kind'] == 'tube':
        x, y = shape['center_mm']
        outer = occ.addCylinder(x, y, z, 0, 0, height, shape['outer_radius_mm'])
        if shape['inner_radius_mm'] == 0:
            return outer
        inner = occ.addCylinder(x, y, z, 0, 0, height, shape['inner_radius_mm'])
        result, _ = occ.cut([(3, outer)], [(3, inner)])
    else:
        loops = []
        for ring in [shape['outer_mm'], *shape['holes_mm']]:
            points = [occ.addPoint(x, y, z) for x, y in ring]
            lines = [occ.addLine(a, b) for a, b in zip(points, points[1:]+points[:1])]
            loops.append(occ.addCurveLoop(lines))
        surface = occ.addPlaneSurface(loops)
        result = occ.extrude([(2, surface)], 0, 0, height)
    volumes = [tag for dim, tag in result if dim == 3]
    _require(len(volumes) == 1, 'Solid construction did not produce one connected volume.')
    return volumes[0]


def _det(points, indices):
    a = points[indices[0]]
    b, c, d = [[points[i][j]-a[j] for j in range(3)] for i in indices[1:]]
    return b[0]*(c[1]*d[2]-c[2]*d[1])-b[1]*(c[0]*d[2]-c[2]*d[0])+b[2]*(c[0]*d[1]-c[1]*d[0])


def build_occ_mesh(gmsh, request):
    """Generate tetrahedra with exact Boolean ancestry and shared interfaces."""
    validate_request(request)
    focused = request['contract'] == 'spike/gmsh-occ-mesh/v2'
    focus_plan = None
    if focused:
        from .pcb_focus_sizing import plan_focus_regions
        focus_plan = plan_focus_regions(request['solids'], request['object_metadata'], request['focus'],
                                        include_solids=False)
    gmsh.clear()
    gmsh.model.add('spike_typed_pcb')
    joint = request['contract'] == 'spike/gmsh-occ-assembly/v1'
    if request['contract'] == 'spike/gmsh-occ-step/v1' or joint:
        gmsh.option.setString('Geometry.OCCTargetUnit', 'MM')
    mesh_opts = request['mesh']
    algorithm_3d = mesh_opts.get('algorithm_3d', 'delaunay')
    element_order = int(mesh_opts.get('element_order', 1))
    msh_version = normalize_msh_version(mesh_opts.get('msh_version', 4.1))
    threads = int(mesh_opts.get('threads', 1))
    binary = bool(mesh_opts.get('binary', False))
    curvature = int(mesh_opts.get('mesh_size_from_curvature', 16))
    _apply_profile_options(
        gmsh,
        algorithm_3d=algorithm_3d,
        element_order=element_order,
        h_min=mesh_opts['min_size_mm'],
        h_max=mesh_opts['max_size_mm'],
        threads=threads,
        msh_version=msh_version,
        binary=binary,
        mesh_size_from_curvature=curvature,
        preserve_save_all=True,
    )
    solids, occ = request['solids'], gmsh.model.occ
    initial = [(3, _solid(occ, solid['shape'], gmsh.model, apply_transform=not joint)) for solid in solids]
    if joint:
        from .assembly_thermal_joint_geometry import capture_joint_source_boundaries, source_world_transform
        source_geometry = capture_joint_source_boundaries(gmsh, solids, initial)
        for solid, entity in zip(solids, initial):
            from .assembly_thermal_encapsulation_occ import rigid_place
            rigid_place(occ, entity, source_world_transform(solid))
    encapsulation_exports = []
    if joint and request.get('encapsulation'):
        from .assembly_thermal_encapsulation_occ import construct_encapsulation
        solids, initial, encapsulation_exports = construct_encapsulation(gmsh, request['encapsulation'], solids, initial, source_geometry)
    source_volumes = {solid['id']: occ.getMass(3, entity[1]) for solid, entity in zip(solids, initial)}
    if len(initial) > 1:
        fragments, mapping = occ.fragment(initial[:1], initial[1:])
    else:
        fragments, mapping = initial, [initial]
    occ.synchronize()
    ownership = {}
    for dim, tag in fragments:
        if dim != 3:
            continue
        ancestors = [s for s, descendants in zip(solids, mapping) if (3, tag) in descendants]
        _require(bool(ancestors), 'Fragment lacks source ancestry.')
        if joint:
            _require(len({s['occurrence_id'] for s in ancestors}) == 1,
                     'ASSEMBLY_JOINT_OVERLAP: retained occurrences have intersecting positive CAD volumes.')
        priority = max(s['priority'] for s in ancestors)
        materials = {s['material_id'] for s in ancestors if s['priority'] == priority}
        _require(len(materials) == 1, 'Overlapping equal-priority materials are ambiguous.')
        ownership[tag] = {'source_object_ids': sorted(s['id'] for s in ancestors),
                          'material_id': materials.pop(), 'cad_volume_mm3': occ.getMass(3, tag)}
    _require(ownership and len(ownership) <= 4096, 'Invalid fragment count.')
    covered = {name for own in ownership.values() for name in own['source_object_ids']}
    _require(covered == {s['id'] for s in solids}, 'A source was lost during fragmentation.')
    for source, original_volume in source_volumes.items():
        recovered = sum(own['cad_volume_mm3'] for own in ownership.values() if source in own['source_object_ids'])
        _require(math.isfinite(original_volume) and original_volume > 0 and
                 abs(recovered-original_volume) <= max(1e-12, 1e-7*original_volume),
                 'Boolean fragmentation did not conserve source solid volume.')
    if focus_plan is not None:
        _focus_fields(gmsh, focus_plan, request['mesh']['max_size_mm'])
    gmsh.model.mesh.generate(3)
    tags, coordinates, _ = gmsh.model.mesh.getNodes()
    _require(4 <= len(tags) <= request['mesh']['max_vertices'], 'Vertex output budget exceeded.')
    points = [list(map(float, coordinates[i:i+3])) for i in range(0, len(coordinates), 3)]
    node_map = {int(tag): index for index, tag in enumerate(tags)}
    _require(all(math.isfinite(x) for point in points for x in point), 'Nonfinite mesh coordinates.')
    expected_tet_kind = 11 if element_order == 2 else 4
    expected_tet_stride = 10 if element_order == 2 else 4
    expected_tri_kind = 9 if element_order == 2 else 2
    expected_tri_stride = 6 if element_order == 2 else 3
    cells, faces, volumes, raw_tets = [], {}, {}, []
    high_order_tets = []
    num_inverted = 0
    for tag, own in sorted(ownership.items()):
        types, element_tags, node_lists = gmsh.model.mesh.getElements(3, tag)
        volumes[tag] = 0.0
        for kind, ids, nodes in zip(types, element_tags, node_lists):
            _require(int(kind) == expected_tet_kind,
                     f'Expected element kind {expected_tet_kind} for order {element_order}, got {int(kind)}.')
            _require(len(cells)+len(ids) <= request['mesh']['max_cells'], 'Cell output budget exceeded.')
            for offset, element in enumerate(ids):
                full_indices = [node_map[int(n)] for n in nodes[expected_tet_stride*offset:expected_tet_stride*(offset+1)]]
                indices = full_indices[:4]
                determinant = _det(points, indices)
                if determinant < 0:
                    num_inverted += 1
                    indices[0], indices[1] = indices[1], indices[0]
                    if element_order == 2:
                        full_indices = _swap_tet10_orientation(full_indices)
                    determinant = -determinant
                _require(math.isfinite(determinant) and determinant > 0, 'Degenerate tetrahedron.')
                volume = determinant/6
                _require(volume > 0 and math.isfinite(volume), 'Unrepresentable tetrahedron volume.')
                volumes[tag] += volume
                raw_tets.append(indices)
                if element_order == 2:
                    high_order_tets.append(full_indices)
                cell = {'id': str(int(element)), 'kind': 'tetrahedron', 'vertices': indices,
                        'material_id': own['material_id'], 'source_object_ids': own['source_object_ids']}
                cell_index = len(cells)
                cells.append(cell)
                # Outward oriented faces for a positive tetrahedron.
                a, b, c, d = indices
                for face in ([b,c,d], [a,d,c], [a,b,d], [a,c,b]):
                    faces.setdefault(tuple(sorted(face)), []).append((cell_index, face, tag))
    _require(bool(cells), 'No tetrahedra generated.')
    _require(all(math.isfinite(value) and value > 0 for value in volumes.values()),
             'A CAD fragment is unmeshed or has no representable positive tetrahedron volume.')
    mesh_covered = {source for cell in cells for source in cell['source_object_ids']}
    _require(mesh_covered == covered, 'Source coverage was lost during tetrahedral meshing.')
    surface_tags = {}
    high_order_tris = []
    for _, surface in gmsh.model.getEntities(2):
        types, _, node_lists = gmsh.model.mesh.getElements(2, surface)
        for kind, nodes in zip(types, node_lists):
            _require(int(kind) == expected_tri_kind,
                     f'Expected boundary triangle kind {expected_tri_kind} for order {element_order}, got {int(kind)}.')
            for offset in range(0, len(nodes), expected_tri_stride):
                full_tri = [node_map[int(n)] for n in nodes[offset:offset+expected_tri_stride]]
                key = tuple(sorted(full_tri[:3]))
                _require(key not in surface_tags, 'Duplicate geometric interface triangle.')
                surface_tags[key] = surface
                if element_order == 2:
                    high_order_tris.append(full_tri)
    boundary, interfaces = [], []
    for key, adjacent in faces.items():
        _require(1 <= len(adjacent) <= 2, 'Nonmanifold tetrahedral face.')
        is_interface = len(adjacent) == 2 and adjacent[0][2] != adjacent[1][2]
        if len(adjacent) == 1 or is_interface:
            _require(key in surface_tags, 'Unrepresented exterior or interface face.')
            record = {'vertices': adjacent[0][1], 'cad_surface_tag': surface_tags[key],
                      'cell_ids': [cells[item[0]]['id'] for item in adjacent],
                      'material_ids': [cells[item[0]]['material_id'] for item in adjacent],
                      'source_object_ids': sorted({s for item in adjacent for s in cells[item[0]]['source_object_ids']})}
            (boundary if len(adjacent) == 1 else interfaces).append(record)
    _require(set(surface_tags) <= set(faces), 'Orphan geometric surface triangle.')
    if joint:
        from .assembly_thermal_joint_geometry import verify_joint_source_interfaces
        interface_admission = verify_joint_source_interfaces(source_geometry, interfaces, points)
    mesh = {'contract': 'spike/solver-mesh/v1', 'units': 'mm', 'coordinate_system': 'right_handed_xyz',
            'vertices': points, 'cells': cells, 'object_map': (
                {key: dict(value) for key, value in request['object_metadata'].items()} if focused
                else {s['id']: {'kind': s['shape']['kind']} for s in solids}),
            'counts': {'vertices': len(points), 'cells': len(cells)}}
    # Reuse the independent neutral-mesh admission (including opposite-side
    # face owners and finite positive per-cell volume/quality), not just Gmsh's
    # successful return code. This is still not global intersection detection.
    from .tetra_mesh_refinement import _validate
    _validate(mesh, [{'vertices': face['vertices'], 'label': 'surface_' + str(face['cad_surface_tag'])}
                     for face in boundary], request['mesh']['max_cells'], request['mesh']['max_vertices'])
    cad_volume_mm3 = sum(v['cad_volume_mm3'] for v in ownership.values())
    mesh_volume_mm3 = sum(volumes.values())
    quality_metrics = compute_tet_quality_metrics(
        points,
        raw_tets,
        cad_volume_m3=cad_volume_mm3 * 1e-9,
        element_order=element_order,
        volume_scale_to_m3=1e-9,
        num_inverted_override=num_inverted,
    )
    _require(math.isfinite(quality_metrics['minimum_mean_ratio_quality']) and
             quality_metrics['minimum_mean_ratio_quality'] > 0, 'Invalid cell quality.')
    metrics = {
        'cad_volume_mm3': cad_volume_mm3,
        'tetrahedron_volume_mm3': mesh_volume_mm3,
        'source_cad_volumes_mm3': source_volumes,
        'fragment_mesh_volumes_mm3': {str(k): v for k, v in volumes.items()},
        **quality_metrics,
    }
    exported_path = None
    if mesh_opts.get('export_msh_path'):
        exported_path = _export_msh_file(
            gmsh,
            mesh_opts['export_msh_path'],
            msh_version=msh_version,
            binary=binary,
        )
    result = {'contract': 'spike/gmsh-occ-mesh-result/v2' if focused else 'spike/gmsh-occ-mesh-result/v1',
            'status': 'completed', 'mesh': mesh,
            'boundary_triangles': [face['vertices'] for face in boundary], 'boundary_faces': boundary,
            'interface_faces': interfaces, 'fragment_ownership': {str(k): v for k,v in ownership.items()},
            'metrics': metrics,
            'algorithm_3d': algorithm_3d,
            'element_order': element_order,
            'msh_version': msh_version,
            'production_qualified': False,
            'scope': ('planar_polygon_prisms_and_analytic_tubes_second_order_tetrahedra'
                      if element_order == 2 else
                      'planar_polygon_prisms_and_analytic_tubes_first_order_tetrahedra')}
    if element_order == 2:
        result['high_order_tetrahedra'] = high_order_tets
        result['high_order_triangles'] = high_order_tris
    if exported_path is not None:
        result['export_msh_path'] = exported_path
    if request['contract'] == 'spike/gmsh-occ-step/v1':
        result['scope'] = 'single_closed_step_solid_first_order_tetrahedra'
    if joint:
        result['scope'] = 'joint_retained_occurrence_conformal_first_order_tetrahedra'
        result['joint_interface_admission'] = interface_admission
        result['encapsulation_exports'] = encapsulation_exports
        result['encapsulation_origins'] = {s['id']: {'occurrence_id':s['occurrence_id'],
            'local_source_id':s['id'], 'metadata':{'kind':s['shape']['kind']}}
            for s in solids if s['shape']['kind'] in ('coating','potting')}
    if focus_plan is not None:
        from .pcb_focus_sizing import assess_focus_mesh
        result['focus_plan'] = focus_plan
        result['focus_assessment'] = assess_focus_mesh(mesh, focus_plan['regions'], request['focus']['coarse_size_mm'],
                                                       include_mesh=False)
        result['whole_model_retained'] = mesh_covered == {s['id'] for s in solids}
    return result


def validate_step_mesh_request(params):
    """Validate multi-solid STEP CAD meshing parameters before invoking Gmsh OCC."""
    _require(isinstance(params, dict), 'STEP mesh parameters must be an object.')
    _require(set(params) <= set(_STEP_ALLOWED_KEYS),
             f'Unexpected STEP mesh fields: {sorted(set(params) - set(_STEP_ALLOWED_KEYS))}')
    step_path_raw = params.get('step_path')
    _require(isinstance(step_path_raw, str) and bool(step_path_raw.strip()),
             'step_path must be a non-empty string path.')
    step_path = Path(step_path_raw)
    _require(step_path.suffix.lower() in ('.step', '.stp'),
             'step_path must have a .step or .stp extension.')
    _require(not step_path.is_symlink() and step_path.is_file(),
             f'STEP file does not exist or is a symlink: {step_path}')
    size_bytes = step_path.stat().st_size
    _require(0 < size_bytes <= MAX_STEP_BYTES, 'STEP file is empty or exceeds size limit.')

    min_size_m = _number(params.get('min_size_m', 0.002))
    max_size_m = _number(params.get('max_size_m', 0.02))
    _require(0 < min_size_m <= max_size_m, 'Expected 0 < min_size_m <= max_size_m.')

    _validate_optional_mesh_options({
        k: params[k] for k in _OPTIONAL_MESH_KEYS if k in params
    })

    if 'max_cells' in params:
        _require(type(params['max_cells']) is int and 4 <= params['max_cells'] <= 5_000_000,
                 'max_cells must be an integer between 4 and 5000000.')
    if 'max_vertices' in params:
        _require(type(params['max_vertices']) is int and 4 <= params['max_vertices'] <= 5_000_000,
                 'max_vertices must be an integer between 4 and 5000000.')

    refinement_boxes = params.get('refinement_boxes')
    if refinement_boxes is not None:
        _require(isinstance(refinement_boxes, list) and len(refinement_boxes) <= 64,
                 'refinement_boxes must be a list of at most 64 boxes.')
        for box in refinement_boxes:
            _require(isinstance(box, dict), 'Each refinement box must be an object.')
            bounds = box.get('bounds_m')
            _require(isinstance(bounds, list) and len(bounds) == 6,
                     'refinement box bounds_m must be [xmin, ymin, zmin, xmax, ymax, zmax].')
            vals = [_number(v) for v in bounds]
            _require(vals[0] < vals[3] and vals[1] < vals[4] and vals[2] < vals[5],
                     'refinement box bounds_m min coordinates must be strictly less than max coordinates.')
            s_min = _number(box.get('size_min_m', min_size_m))
            s_max = _number(box.get('size_max_m', max_size_m))
            _require(0 < s_min <= s_max, 'refinement box requires 0 < size_min_m <= size_max_m.')
            d_min = _number(box.get('dist_min_m', 0.0))
            d_max = _number(box.get('dist_max_m', 0.0))
            _require(0.0 <= d_min <= d_max, 'refinement box requires 0 <= dist_min_m <= dist_max_m.')

    dist_ref = params.get('distance_refinement')
    if dist_ref is not None:
        _require(isinstance(dist_ref, dict), 'distance_refinement must be an object.')
        s_min = _number(dist_ref.get('size_min_m', min_size_m))
        s_max = _number(dist_ref.get('size_max_m', max_size_m))
        d_min = _number(dist_ref.get('dist_min_m', min_size_m))
        d_max = _number(dist_ref.get('dist_max_m', max_size_m))
        _require(0 < s_min <= s_max, 'distance_refinement requires 0 < size_min_m <= size_max_m.')
        _require(0.0 <= d_min <= d_max, 'distance_refinement requires 0 <= dist_min_m <= dist_max_m.')
        if 'surface_tags' in dist_ref and dist_ref['surface_tags'] is not None:
            _require(isinstance(dist_ref['surface_tags'], list) and
                     all(type(t) is int and t > 0 for t in dist_ref['surface_tags']),
                     'distance_refinement surface_tags must be positive integers.')

    bl = params.get('boundary_layer')
    if bl is not None:
        _require(isinstance(bl, dict), 'boundary_layer must be an object.')
        thickness_m = _number(bl.get('thickness_m'))
        n_layers = bl.get('n_layers')
        ratio = _number(bl.get('ratio', 1.2))
        _require(thickness_m > 0.0, 'boundary_layer thickness_m must be positive.')
        _require(type(n_layers) is int and 1 <= n_layers <= 64,
                 'boundary_layer n_layers must be an integer between 1 and 64.')
        _require(1.0 <= ratio <= 5.0, 'boundary_layer ratio must be between 1.0 and 5.0.')
        if 'surface_tags' in bl and bl['surface_tags'] is not None:
            _require(isinstance(bl['surface_tags'], list) and
                     all(type(t) is int and t > 0 for t in bl['surface_tags']),
                     'boundary_layer surface_tags must be positive integers.')


def _compute_bl_heights(thickness_m, n_layers, ratio):
    """Cumulative geometric progression layer heights summing to thickness_m."""
    if n_layers == 1 or abs(ratio - 1.0) <= 1e-12:
        step = thickness_m / n_layers
        return [step * (i + 1) for i in range(n_layers)]
    first = thickness_m * (ratio - 1.0) / (ratio ** n_layers - 1.0)
    heights = []
    acc = 0.0
    for i in range(n_layers):
        acc += first * (ratio ** i)
        heights.append(acc)
    heights[-1] = thickness_m
    return heights


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def _configure_step_refinement_fields(gmsh, params, exterior_surface_tags, min_size_m, max_size_m):
    """Configure optional Box and Distance/Threshold refinement fields combined via Min."""
    boxes = params.get('refinement_boxes') or []
    dist_ref = params.get('distance_refinement')
    if not boxes and not dist_ref:
        return {'box_count': 0, 'distance_threshold': False}

    fields = gmsh.model.mesh.field
    field_tags = []
    for box in boxes:
        xmin, ymin, zmin, xmax, ymax, zmax = (float(v) for v in box['bounds_m'])
        s_min = float(box.get('size_min_m', min_size_m))
        s_max = float(box.get('size_max_m', max_size_m))
        d_min = float(box.get('dist_min_m', 0.0))
        d_max = float(box.get('dist_max_m', 0.0))
        tag = fields.add('Box')
        fields.setNumber(tag, 'VIn', s_min)
        fields.setNumber(tag, 'VOut', s_max)
        fields.setNumber(tag, 'XMin', xmin)
        fields.setNumber(tag, 'XMax', xmax)
        fields.setNumber(tag, 'YMin', ymin)
        fields.setNumber(tag, 'YMax', ymax)
        fields.setNumber(tag, 'ZMin', zmin)
        fields.setNumber(tag, 'ZMax', zmax)
        fields.setNumber(tag, 'Thickness', max(0.0, d_max - d_min))
        field_tags.append(tag)

    dist_applied = False
    if dist_ref:
        target_surfs = dist_ref.get('surface_tags') or list(exterior_surface_tags)
        if target_surfs:
            d_tag = fields.add('Distance')
            fields.setNumbers(d_tag, 'SurfacesList', target_surfs)
            fields.setNumber(d_tag, 'Sampling', int(dist_ref.get('sampling', 20)))
            t_tag = fields.add('Threshold')
            fields.setNumber(t_tag, 'InField', d_tag)
            fields.setNumber(t_tag, 'SizeMin', float(dist_ref.get('size_min_m', min_size_m)))
            fields.setNumber(t_tag, 'SizeMax', float(dist_ref.get('size_max_m', max_size_m)))
            fields.setNumber(t_tag, 'DistMin', float(dist_ref.get('dist_min_m', min_size_m)))
            fields.setNumber(t_tag, 'DistMax', float(dist_ref.get('dist_max_m', max_size_m)))
            field_tags.append(t_tag)
            dist_applied = True

    if len(field_tags) == 1:
        fields.setAsBackgroundMesh(field_tags[0])
    elif len(field_tags) > 1:
        m_tag = fields.add('Min')
        fields.setNumbers(m_tag, 'FieldsList', field_tags)
        fields.setAsBackgroundMesh(m_tag)
    return {'box_count': len(boxes), 'distance_threshold': dist_applied}


def mesh_step_cad(gmsh, params):
    """Import any multi-solid STEP/STP assembly, fragment conformally, and mesh.

    Supports P1 (TET4) and P2 (TET10) elements, algorithm selection (delaunay/hxt/pdel3d),
    curvature-based adaptive sizing, Box and Distance/Threshold refinement fields,
    optional 3D BoundaryLayer extrusion, rich quality diagnostics, and native .msh export
    (MSH 2.2 / 4.1 / 4.2) for ElmerGrid/OpenFOAM interoperability.
    """
    validate_step_mesh_request(params)
    step_path = Path(params['step_path']).resolve()
    step_sha256 = _sha256_file(step_path)

    min_size_m = float(params.get('min_size_m', 0.002))
    max_size_m = float(params.get('max_size_m', 0.02))
    element_order = int(params.get('element_order', 1))
    algorithm_3d = str(params.get('algorithm_3d', 'pdel3d'))
    msh_version = normalize_msh_version(params.get('msh_version', 4.2))
    threads = int(params.get('threads', 4))
    binary = bool(params.get('binary', False))
    curvature = int(params.get('mesh_size_from_curvature', 16))
    max_cells = int(params.get('max_cells', 500_000))
    max_vertices = int(params.get('max_vertices', 500_000))

    gmsh.clear()
    gmsh.model.add('spike_step_cad')
    gmsh.option.setString('Geometry.OCCTargetUnit', 'M')
    _apply_profile_options(
        gmsh,
        algorithm_3d=algorithm_3d,
        element_order=element_order,
        h_min=min_size_m,
        h_max=max_size_m,
        threads=threads,
        msh_version=msh_version,
        binary=binary,
        mesh_size_from_curvature=curvature,
        preserve_save_all=False,
    )

    occ = gmsh.model.occ
    entities = occ.importShapes(str(step_path), highestDimOnly=False, format='step')
    volumes = [(dim, tag) for dim, tag in entities if dim == 3]
    _require(bool(volumes), 'STEP_SOURCE_VOLUME: STEP file contains no 3D solid volumes.')

    if len(volumes) > 1:
        fragments, _ = occ.fragment(volumes[:1], volumes[1:])
        occ.synchronize()
        vol_tags = sorted({tag for dim, tag in fragments if dim == 3})
    else:
        occ.synchronize()
        vol_tags = [volumes[0][1]]
    if not vol_tags:
        vol_tags = sorted({tag for dim, tag in gmsh.model.getEntities(3) if dim == 3})
    _require(bool(vol_tags), 'STEP_SOURCE_VOLUME: no 3D volumes retained after OCC fragment.')

    # Assign Physical Volume per solid and compute CAD volume in m^3.
    physical_volumes = []
    surface_owner_counts = {}
    core_cad_volume_m3 = 0.0
    for idx, vol_tag in enumerate(vol_tags, start=1):
        vol_m3 = float(occ.getMass(3, vol_tag))
        _require(math.isfinite(vol_m3) and vol_m3 > 0.0,
                 f'STEP_SOURCE_VOLUME: volume {vol_tag} lacks positive CAD volume.')
        core_cad_volume_m3 += vol_m3
        phys_name = f'solid_{idx}'
        phys_tag = int(gmsh.model.addPhysicalGroup(3, [vol_tag], idx, name=phys_name))
        physical_volumes.append({
            'physical_tag': phys_tag,
            'name': phys_name,
            'volume_tags': [vol_tag],
            'cad_volume_m3': vol_m3,
        })
        boundary = gmsh.model.getBoundary([(3, vol_tag)], oriented=False)
        for dim, s_tag in boundary:
            if dim == 2:
                abs_tag = abs(s_tag)
                surface_owner_counts[abs_tag] = surface_owner_counts.get(abs_tag, 0) + 1

    exterior_surfaces = sorted(tag for tag, count in surface_owner_counts.items() if count == 1)
    physical_surfaces = []
    if exterior_surfaces:
        surf_phys_tag = int(gmsh.model.addPhysicalGroup(2, exterior_surfaces, 1, name='exterior_boundary'))
        physical_surfaces.append({
            'physical_tag': surf_phys_tag,
            'name': 'exterior_boundary',
            'surface_tags': exterior_surfaces,
        })

    refinement_applied = _configure_step_refinement_fields(
        gmsh, params, exterior_surfaces, min_size_m, max_size_m
    )

    bl_info = None
    bl_expected_volume_m3 = 0.0
    bl_params = params.get('boundary_layer')
    if bl_params:
        thickness_m = float(bl_params['thickness_m'])
        n_layers = int(bl_params['n_layers'])
        ratio = float(bl_params.get('ratio', 1.2))
        target_surfs = bl_params.get('surface_tags') or exterior_surfaces[:1]
        _require(bool(target_surfs), 'boundary_layer requires at least one exterior surface.')
        heights = _compute_bl_heights(thickness_m, n_layers, ratio)
        bl_area_m2 = sum(float(occ.getMass(2, s_tag)) for s_tag in target_surfs)
        bl_expected_volume_m3 = bl_area_m2 * thickness_m
        out_dim_tags = gmsh.model.geo.extrudeBoundaryLayer(
            [(2, s_tag) for s_tag in target_surfs],
            numElements=[1] * n_layers,
            heights=heights,
            recombine=False,
        )
        gmsh.model.geo.synchronize()
        bl_vol_tags = sorted({tag for dim, tag in out_dim_tags if dim == 3})
        if bl_vol_tags:
            bl_phys_id = len(physical_volumes) + 1
            bl_phys_tag = int(gmsh.model.addPhysicalGroup(3, bl_vol_tags, bl_phys_id, name='boundary_layer'))
            physical_volumes.append({
                'physical_tag': bl_phys_tag,
                'name': 'boundary_layer',
                'volume_tags': bl_vol_tags,
                'cad_volume_m3': bl_expected_volume_m3,
            })
        bl_info = {
            'applied': True,
            'thickness_m': thickness_m,
            'n_layers': n_layers,
            'ratio': ratio,
            'heights_m': heights,
            'surface_tags': list(target_surfs),
            'volume_tags': bl_vol_tags,
            'expected_volume_m3': bl_expected_volume_m3,
        }

    gmsh.option.setNumber('Mesh.Optimize', 1)
    gmsh.option.setNumber('Mesh.OptimizeNetgen', 1)
    gmsh.model.mesh.generate(3)

    node_tags, coords, _ = gmsh.model.mesh.getNodes()
    _require(4 <= len(node_tags) <= max_vertices, 'Vertex output budget exceeded.')
    points = [list(map(float, coords[i:i + 3])) for i in range(0, len(coords), 3)]
    node_map = {int(t): idx for idx, t in enumerate(node_tags)}
    _require(all(math.isfinite(c) for pt in points for c in pt), 'Nonfinite mesh coordinates.')

    expected_tet_kind = 11 if element_order == 2 else 4
    expected_tet_stride = 10 if element_order == 2 else 4
    all_tets = []
    all_tet_ids = []
    all_vol_tags = [tag for entry in physical_volumes for tag in entry['volume_tags']]
    for v_tag in all_vol_tags:
        types, elem_tags, node_lists = gmsh.model.mesh.getElements(3, v_tag)
        for kind, ids, nodes in zip(types, elem_tags, node_lists):
            _require(int(kind) == expected_tet_kind,
                     f'Expected 3D element kind {expected_tet_kind} for order {element_order}, got {int(kind)}.')
            _require(len(all_tets) + len(ids) <= max_cells, 'Cell output budget exceeded.')
            for offset in range(len(ids)):
                full_idx = [node_map[int(n)] for n in nodes[expected_tet_stride * offset:expected_tet_stride * (offset + 1)]]
                all_tets.append(full_idx[:4])
                all_tet_ids.append(int(ids[offset]))

    _require(bool(all_tets), 'No tetrahedra generated from STEP assembly.')

    expected_cad_volume_m3 = core_cad_volume_m3 + bl_expected_volume_m3
    metrics = compute_tet_quality_metrics(
        points,
        all_tets,
        cad_volume_m3=expected_cad_volume_m3,
        element_order=element_order,
        volume_scale_to_m3=1.0,
    )
    metrics['core_cad_volume_m3'] = core_cad_volume_m3
    metrics['boundary_layer_expected_volume_m3'] = bl_expected_volume_m3
    metrics['num_volumes'] = len(all_vol_tags)
    metrics['num_solids'] = len(vol_tags)
    try:
        jac_vals = gmsh.model.mesh.getElementQualities(all_tet_ids, 'minDetJac')
        if jac_vals is not None and len(jac_vals) > 0:
            metrics['min_det_jac'] = float(min(jac_vals))
    except Exception:
        pass

    exported_path = None
    if params.get('export_msh_path'):
        exported_path = _export_msh_file(
            gmsh,
            params['export_msh_path'],
            msh_version=msh_version,
            binary=binary,
        )

    return {
        'contract': 'spike/gmsh-step-mesh-result/v1',
        'status': 'completed',
        'solved': False,
        'model_status': 'experimental',
        'production_qualified': False,
        'units': 'm',
        'step_path': str(step_path),
        'step_sha256': step_sha256,
        'algorithm_3d': algorithm_3d,
        'element_order': element_order,
        'msh_version': msh_version,
        'export_msh_path': exported_path,
        'physical_volumes': physical_volumes,
        'physical_surfaces': physical_surfaces,
        'metrics': metrics,
        'boundary_layer': bl_info,
        'refinement_applied': refinement_applied,
        'scope': 'multi_solid_step_conformal_tetrahedra',
    }
