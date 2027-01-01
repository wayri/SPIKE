# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
"""Multi-solid STEP CAD meshing and tetrahedron quality diagnostics for Gmsh OCC.

Split from gmsh_occ_mesher.py to keep both modules concise and within the
architecture line budget. Public names are re-exported from gmsh_occ_mesher.
"""
from __future__ import annotations

import hashlib
import math
from pathlib import Path

from extensions.gmsh_suite.profile_v2 import normalize_msh_version

MAX_STEP_BYTES = 64 * 1024**2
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
    from .gmsh_occ_mesher import _require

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


def validate_step_mesh_request(params):
    """Validate multi-solid STEP CAD meshing parameters before invoking Gmsh OCC."""
    from .gmsh_occ_mesher import (
        _OPTIONAL_MESH_KEYS,
        _number,
        _require,
        _validate_optional_mesh_options,
    )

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
    from .gmsh_occ_mesher import _apply_profile_options, _export_msh_file, _require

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
