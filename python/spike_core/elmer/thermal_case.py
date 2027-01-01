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

EXTENDED_MAX_REQUEST_BYTES = 256 * 1024**2
EXTENDED_MAX_VERTICES = 250_000
EXTENDED_MAX_CELLS = 1_000_000
SUPPORTED_PHYSICS = (
    'thermal',
    'transient_thermal',
    'elasticity',
    'modal',
    'thermoelastic',
    'electrothermal',
    'electrostatics',
    'magnetostatics',
    'eddy_current',
    'navier_stokes_cht',
    'acoustics',
)

_PHYSICS_CATALOG = {
    'thermal': {
        'id': 'thermal',
        'name': 'Steady-State Heat Conduction',
        'solvers': ['HeatSolve/HeatSolver'],
        'primary_fields': ['temperature_k'],
        'time_domain': 'steady',
        'supports_tet10': True,
    },
    'transient_thermal': {
        'id': 'transient_thermal',
        'name': 'Transient Heat Conduction (BDF)',
        'solvers': ['HeatSolve/HeatSolver', 'SaveData/SaveScalars'],
        'primary_fields': ['temperature_k'],
        'time_domain': 'transient',
        'supports_tet10': True,
    },
    'elasticity': {
        'id': 'elasticity',
        'name': 'Linear Elasticity & Stress',
        'solvers': ['StressSolve/StressSolver'],
        'primary_fields': ['displacement_m', 'von_mises_pa'],
        'time_domain': 'steady',
        'supports_tet10': True,
    },
    'modal': {
        'id': 'modal',
        'name': 'Structural Modal Eigenanalysis',
        'solvers': ['StressSolve/StressSolver'],
        'primary_fields': ['eigenfrequencies_hz', 'displacement_m'],
        'time_domain': 'eigen',
        'supports_tet10': True,
    },
    'thermoelastic': {
        'id': 'thermoelastic',
        'name': 'Coupled Thermoelasticity',
        'solvers': ['HeatSolve/HeatSolver', 'StressSolve/StressSolver'],
        'primary_fields': ['temperature_k', 'displacement_m', 'von_mises_pa'],
        'time_domain': 'steady',
        'supports_tet10': True,
    },
    'electrothermal': {
        'id': 'electrothermal',
        'name': 'Coupled DC Joule Heating & Thermal',
        'solvers': ['StatCurrentSolve/StatCurrentSolver', 'HeatSolve/HeatSolver'],
        'primary_fields': ['potential_v', 'temperature_k', 'joule_heating_w_m3'],
        'time_domain': 'steady',
        'supports_tet10': True,
    },
    'electrostatics': {
        'id': 'electrostatics',
        'name': 'Electrostatics',
        'solvers': ['StatElecSolve/StatElecSolver'],
        'primary_fields': ['potential_v', 'electric_field_v_m'],
        'time_domain': 'steady',
        'supports_tet10': True,
    },
    'magnetostatics': {
        'id': 'magnetostatics',
        'name': '3D Magnetostatics (Whitney AV)',
        'solvers': ['MagnetoDynamics/WhitneyAVSolver', 'MagnetoDynamics/MagnetoDynamicsCalcFields'],
        'primary_fields': ['av', 'magnetic_flux_density_t'],
        'time_domain': 'steady',
        'supports_tet10': False,
    },
    'eddy_current': {
        'id': 'eddy_current',
        'name': 'Harmonic AC Eddy Currents (Whitney AV)',
        'solvers': ['MagnetoDynamics/WhitneyAVHarmonicSolver', 'MagnetoDynamics/MagnetoDynamicsCalcFields'],
        'primary_fields': ['av_re', 'av_im', 'magnetic_flux_density_re_t', 'joule_heating_w_m3'],
        'time_domain': 'harmonic',
        'supports_tet10': False,
    },
    'navier_stokes_cht': {
        'id': 'navier_stokes_cht',
        'name': '3D Laminar Navier-Stokes Conjugate Heat Transfer',
        'solvers': ['FlowSolve/FlowSolver', 'HeatSolve/HeatSolver'],
        'primary_fields': ['velocity_m_s', 'pressure_pa', 'temperature_k'],
        'time_domain': 'steady',
        'supports_tet10': True,
    },
    'acoustics': {
        'id': 'acoustics',
        'name': 'Frequency-Domain Helmholtz Acoustics',
        'solvers': ['HelmholtzSolve/HelmholtzSolver'],
        'primary_fields': ['pressure_wave_re_pa', 'pressure_wave_im_pa'],
        'time_domain': 'harmonic',
        'supports_tet10': True,
    },
}

# Elmer 510 (10-node tetrahedron) -> 306 (6-node triangle) face node ordering.
# Corners: 0,1,2,3; mid-edges: 4=(0,1), 5=(1,2), 6=(2,0), 7=(0,3), 8=(1,3), 9=(2,3).
_TET10_FACES = (
    (0, 1, 2, 4, 5, 6),
    (0, 1, 3, 4, 8, 7),
    (1, 2, 3, 5, 9, 8),
    (2, 0, 3, 6, 7, 9),
)


def list_supported_physics():
    """Return metadata for all admitted Elmer FEM multiphysics workflows."""
    return [
        {
            **dict(_PHYSICS_CATALOG[pid]),
            'solvers': list(_PHYSICS_CATALOG[pid]['solvers']),
            'primary_fields': list(_PHYSICS_CATALOG[pid]['primary_fields']),
            'model_status': 'experimental',
            'production_qualified': False,
        }
        for pid in SUPPORTED_PHYSICS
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


def _finite_number(value, label, *, positive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        raise ValueError(f'ELMER_INPUT: {label} must be finite.')
    num = float(value)
    if positive and num <= 0.0:
        raise ValueError(f'ELMER_INPUT: {label} must be positive.')
    return num


def _finite_vec3(value, label):
    if not isinstance(value, list) or len(value) != 3:
        raise ValueError(f'ELMER_INPUT: {label} must be a 3-component vector.')
    return [_finite_number(item, label) for item in value]


def _append_elastic_material_lines(lines, mat, *, require_thermoelastic, default_ref_temp):
    e = _finite_number(mat['youngs_modulus_pa'], 'youngs_modulus_pa', positive=True)
    nu = _finite_number(mat['poissons_ratio'], 'poissons_ratio')
    if not (-0.99 < nu < 0.5):
        raise ValueError('ELMER_INPUT: poissons_ratio must lie in (-0.99, 0.5).')
    lines.append(f'  Youngs Modulus = {e:.17g}')
    lines.append(f'  Poisson Ratio = {nu:.17g}')
    if 'density_kg_m3' in mat:
        rho = _finite_number(mat['density_kg_m3'], 'density_kg_m3', positive=True)
        lines.append(f'  Density = {rho:.17g}')
    elif require_thermoelastic:
        raise ValueError('ELMER_INPUT: thermoelastic materials require density_kg_m3.')
    cte_key = 'heat_expansion_coefficient_1_per_k' if 'heat_expansion_coefficient_1_per_k' in mat else 'cte_1_per_k'
    if cte_key in mat:
        cte = _finite_number(mat[cte_key], cte_key)
        lines.append(f'  Heat Expansion Coefficient = {cte:.17g}')
    elif require_thermoelastic:
        raise ValueError('ELMER_INPUT: thermoelastic materials require heat_expansion_coefficient_1_per_k or cte_1_per_k.')
    ref_temp = mat.get('reference_temperature_k', default_ref_temp)
    if ref_temp is not None:
        t_ref = _finite_number(ref_temp, 'reference_temperature_k', positive=True)
        lines.append(f'  Reference Temperature = {t_ref:.17g}')
    elif require_thermoelastic:
        raise ValueError('ELMER_INPUT: thermoelastic materials require reference_temperature_k.')


def _positive_int(value, label, *, minimum=1, maximum=100_000):
    if isinstance(value, bool) or not isinstance(value, int) or not (minimum <= value <= maximum):
        raise ValueError(f'ELMER_INPUT: {label} must be an integer in [{minimum}, {maximum}].')
    return value


def _resolve_angular_frequency(request):
    if 'angular_frequency_rad_s' in request:
        return _finite_number(request['angular_frequency_rad_s'], 'angular_frequency_rad_s', positive=True)
    if 'frequency_hz' in request:
        freq = _finite_number(request['frequency_hz'], 'frequency_hz', positive=True)
        return 2.0 * math.pi * freq
    raise ValueError('ELMER_INPUT: angular_frequency_rad_s or frequency_hz is required.')


def _solver_block(solver_index, eq_name, proc, var_name, dofs=None, *, extra_lines=(),
                  linear_method='BiCGStab', precond='ILU0', linear_solver='Iterative',
                  linear_tol='1.0e-10', steady_tol='1.0e-8', max_iter=10000,
                  nonlinear_max_iter=None, nonlinear_tol=None, nonlinear_relax=None,
                  exec_solver=None, abort_not_converged=True):
    lines = [f'Solver {solver_index}']
    if exec_solver:
        lines.append(f'  Exec Solver = {exec_solver}')
    lines.append(f'  Equation = {eq_name}')
    lines.append(f'  Procedure = {proc}')
    if var_name is not None:
        lines.append(f'  Variable = {var_name}')
    if dofs is not None:
        lines.append(f'  Variable DOFs = {dofs}')
    if '"StressSolver"' in proc and not any('Displace Mesh' in ln for ln in extra_lines):
        lines.append('  Displace Mesh = Logical False')
    for ln in extra_lines:
        lines.append(f'  {ln}')
    if nonlinear_max_iter is not None:
        lines.append(f'  Nonlinear System Max Iterations = {nonlinear_max_iter}')
    if nonlinear_tol is not None:
        lines.append(f'  Nonlinear System Convergence Tolerance = {nonlinear_tol}')
    if nonlinear_relax is not None:
        lines.append(f'  Nonlinear System Relaxation Factor = {nonlinear_relax}')
    if linear_solver is not None:
        lines.append(f'  Linear System Solver = {linear_solver}')
        if linear_solver == 'Iterative':
            lines.append(f'  Linear System Iterative Method = {linear_method}')
            lines.append(f'  Linear System Preconditioning = {precond}')
            lines.append(f'  Linear System Max Iterations = {max_iter}')
            lines.append(f'  Linear System Convergence Tolerance = {linear_tol}')
            lines.append(f'  Linear System Abort Not Converged = {"True" if abort_not_converged else "False"}')
        lines.append(f'  Steady State Convergence Tolerance = {steady_tol}')
    lines.append('End\n')
    return '\n'.join(lines)


def _append_thermal_bc_lines(lines, b):
    if 'temperature_k' in b:
        lines.append(f'  Temperature = {_finite_number(b["temperature_k"], "temperature_k", positive=True):.17g}')
    if 'heat_transfer_coefficient_w_m2k' in b and ('ambient_temperature_k' in b or 'external_temperature_k' in b):
        ext_t = b.get('ambient_temperature_k', b.get('external_temperature_k'))
        lines.append(f'  Heat Transfer Coefficient = {_finite_number(b["heat_transfer_coefficient_w_m2k"], "heat_transfer_coefficient_w_m2k"):.17g}')
        lines.append(f'  External Temperature = {_finite_number(ext_t, "ambient_temperature_k", positive=True):.17g}')
    if 'heat_flux_w_m2' in b:
        lines.append(f'  Heat Flux = {_finite_number(b["heat_flux_w_m2"], "heat_flux_w_m2"):.17g}')


def _append_pressure_bc_line(lines, b):
    p_pa = _finite_number(b['pressure_pa'], 'pressure_pa')
    # Positive surface pressure acts inward; Elmer Normal Force is positive outward.
    lines.append(f'  Normal Force = {-p_pa:.17g}')


def _append_traction_bc_lines(lines, vec, label='traction_pa'):
    fx, fy, fz = _finite_vec3(vec, label)
    lines.append(f'  Force 1 = {fx:.17g}')
    lines.append(f'  Force 2 = {fy:.17g}')
    lines.append(f'  Force 3 = {fz:.17g}')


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

    has_radiation = any(isinstance(b, dict) and b.get('type') == 'radiation' for b in boundaries)

    sim_lines = ['Simulation', '  Coordinate System = Cartesian 3D']
    if physics == 'transient_thermal':
        tc = request.get('time_control') if isinstance(request.get('time_control'), dict) else {}
        dt_s = _finite_number(request.get('timestep_s', tc.get('timestep_s')), 'timestep_s', positive=True)
        n_steps = _positive_int(request.get('timestep_intervals', request.get('n_steps', tc.get('timestep_intervals'))), 'timestep_intervals', minimum=1, maximum=100_000)
        bdf_order = _positive_int(request.get('bdf_order', tc.get('bdf_order', 1)), 'bdf_order', minimum=1, maximum=5)
        out_interval = _positive_int(request.get('output_intervals', tc.get('output_intervals', 1)), 'output_intervals', minimum=1, maximum=10_000)
        sim_lines.extend([
            '  Simulation Type = Transient',
            '  Timestepping Method = BDF',
            f'  BDF Order = {bdf_order}',
            f'  Timestep Sizes = {dt_s:.17g}',
            f'  Timestep Intervals = {n_steps}',
            f'  Output Intervals = {out_interval}',
        ])
    elif physics == 'navier_stokes_cht':
        ss_max = _positive_int(request.get('steady_state_max_iterations', 30), 'steady_state_max_iterations', minimum=1, maximum=500)
        sim_lines.extend([
            '  Simulation Type = Steady State',
            f'  Steady State Max Iterations = {ss_max}',
            '  Output Intervals = 1',
        ])
    elif physics in ('acoustics', 'eddy_current'):
        omega = _resolve_angular_frequency(request)
        sim_lines.extend([
            '  Simulation Type = Steady State',
            '  Steady State Max Iterations = 1',
            '  Output Intervals = 1',
            f'  Angular Frequency = {omega:.17g}',
        ])
    else:
        sim_lines.extend([
            '  Simulation Type = Steady State',
            '  Steady State Max Iterations = 1',
            '  Output Intervals = 1',
        ])
    sim_lines.append('End\n')

    sif_parts = [
        'Header\n  CHECK KEYWORDS Warn\n  Mesh DB "." "."\nEnd\n',
        '\n'.join(sim_lines),
    ]

    if physics == 'transient_thermal':
        t_init = _finite_number(
            request.get('initial_temperature_k', request.get('reference_temperature_k', 300.0)),
            'initial_temperature_k',
            positive=True,
        )
        sif_parts.append(f'Initial Condition 1\n  Temperature = {t_init:.17g}\nEnd\n')

    for idx, mat in enumerate(materials, 1):
        mid = mat['id']
        has_heat_src = physics in ('thermal', 'transient_thermal', 'thermoelastic') and mid in heat_sources
        has_j_src = physics in ('magnetostatics', 'eddy_current') and mid in current_densities
        has_joule_bf = physics == 'electrothermal'
        bf_line = f'  Body Force = {idx}\n' if (has_heat_src or has_j_src or has_joule_bf) else ''
        ic_line = '  Initial Condition = 1\n' if physics == 'transient_thermal' else ''
        sif_parts.append(f'Body {idx}\n  Target Bodies(1) = {idx}\n  Equation = 1\n  Material = {idx}\n{ic_line}{bf_line}End\n')

    if physics == 'thermoelastic':
        sif_parts.append('Equation 1\n  Active Solvers(2) = 1 2\nEnd\n')
        sif_parts.append(_solver_block(1, 'Heat Equation', '"HeatSolve" "HeatSolver"', 'Temperature', 1))
        sif_parts.append(_solver_block(
            2, 'Linear Elasticity', '"StressSolve" "StressSolver"', 'Displacement', 3,
            extra_lines=('Displace Mesh = Logical False', 'Calculate Stresses = Logical True'),
        ))
        sif_parts.append(
            'Solver 3\n  Exec Solver = After Saving\n  Equation = ResultOutput\n'
            '  Procedure = "ResultOutputSolve" "ResultOutputSolver"\n'
            '  Output File Name = "thermoelastic_out"\n  Vtu Format = Logical True\n'
            '  Binary Output = Logical True\n  Save Bulk Only = Logical True\n'
            '  Single Precision = Logical False\n  Scalar Field 1 = String Temperature\n'
            '  Vector Field 1 = String Displacement\n  Scalar Field 2 = String vonMises\nEnd\n'
        )
    elif physics == 'transient_thermal':
        sif_parts.append('Equation 1\n  Active Solvers(1) = 1\nEnd\n')
        sif_parts.append(_solver_block(
            1, 'Heat Equation', '"HeatSolve" "HeatSolver"', 'Temperature', 1,
            nonlinear_max_iter=(30 if has_radiation else None),
            nonlinear_tol=('1.0e-8' if has_radiation else None),
        ))
        sif_parts.append(
            'Solver 2\n  Exec Solver = After Timestep\n  Equation = ResultOutput\n'
            '  Procedure = "ResultOutputSolve" "ResultOutputSolver"\n'
            '  Output File Name = "transient_thermal_out"\n  Vtu Format = Logical True\n'
            '  Binary Output = Logical True\n  Save Bulk Only = Logical True\n'
            '  Single Precision = Logical False\n  Scalar Field 1 = String Temperature\nEnd\n'
        )
        sif_parts.append(
            'Solver 3\n  Exec Solver = After Timestep\n  Equation = SaveScalars\n'
            '  Procedure = "SaveData" "SaveScalars"\n'
            '  Filename = "transient_scalars.dat"\n'
            '  Variable 1 = Temperature\n  Operator 1 = max\n'
            '  Variable 2 = Temperature\n  Operator 2 = min\n'
            '  Variable 3 = Temperature\n  Operator 3 = mean\nEnd\n'
        )
    elif physics == 'elasticity':
        sif_parts.append('Equation 1\n  Active Solvers(1) = 1\nEnd\n')
        sif_parts.append(_solver_block(
            1, 'Linear Elasticity', '"StressSolve" "StressSolver"', 'Displacement', 3,
            extra_lines=('Displace Mesh = Logical False', 'Calculate Stresses = Logical True'),
        ))
        sif_parts.append(
            'Solver 2\n  Exec Solver = After Saving\n  Equation = ResultOutput\n'
            '  Procedure = "ResultOutputSolve" "ResultOutputSolver"\n'
            '  Output File Name = "elasticity_out"\n  Vtu Format = Logical True\n'
            '  Binary Output = Logical True\n  Save Bulk Only = Logical True\n'
            '  Single Precision = Logical False\n  Vector Field 1 = String Displacement\n'
            '  Scalar Field 1 = String vonMises\nEnd\n'
        )
    elif physics == 'modal':
        n_modes = _positive_int(request.get('n_modes', 5), 'n_modes', minimum=1, maximum=50)
        sif_parts.append('Equation 1\n  Active Solvers(1) = 1\nEnd\n')
        sif_parts.append(_solver_block(
            1, 'Linear Elasticity', '"StressSolve" "StressSolver"', 'Displacement', 3,
            extra_lines=(
                'Displace Mesh = Logical False',
                'Eigen Analysis = Logical True',
                f'Eigen System Values = {n_modes}',
                'Eigen System Select = Smallest Magnitude',
                'Eigen System Convergence Tolerance = 1.0e-8',
                'Eigen System Max Iterations = 1000',
            ),
            linear_method='CG',
            precond='ILU0',
            linear_tol='1.0e-12',
            abort_not_converged=False,
        ))
        sif_parts.append(
            'Solver 2\n  Exec Solver = After Saving\n  Equation = ResultOutput\n'
            '  Procedure = "ResultOutputSolve" "ResultOutputSolver"\n'
            '  Output File Name = "modal_out"\n  Vtu Format = Logical True\n'
            '  Binary Output = Logical True\n  Save Bulk Only = Logical True\n'
            '  Single Precision = Logical False\n  Vector Field 1 = String Displacement\nEnd\n'
        )
    elif physics == 'electrothermal':
        sif_parts.append('Equation 1\n  Active Solvers(2) = 1 2\nEnd\n')
        sif_parts.append(_solver_block(
            1, 'StatCurrent', '"StatCurrentSolve" "StatCurrentSolver"', 'Potential', 1,
            extra_lines=('Calculate Volume Current = Logical True', 'Calculate Joule Heating = Logical True'),
        ))
        sif_parts.append(_solver_block(
            2, 'Heat Equation', '"HeatSolve" "HeatSolver"', 'Temperature', 1,
            nonlinear_max_iter=(30 if has_radiation else None),
            nonlinear_tol=('1.0e-8' if has_radiation else None),
        ))
        sif_parts.append(
            'Solver 3\n  Exec Solver = After Saving\n  Equation = ResultOutput\n'
            '  Procedure = "ResultOutputSolve" "ResultOutputSolver"\n'
            '  Output File Name = "electrothermal_out"\n  Vtu Format = Logical True\n'
            '  Binary Output = Logical True\n  Save Bulk Only = Logical True\n'
            '  Single Precision = Logical False\n  Scalar Field 1 = String Potential\n'
            '  Scalar Field 2 = String Temperature\n  Scalar Field 3 = String Joule Heating\nEnd\n'
        )
    elif physics == 'electrostatics':
        sif_parts.append('Equation 1\n  Active Solvers(1) = 1\nEnd\n')
        sif_parts.append(_solver_block(
            1, 'Stat Elec Solver', '"StatElecSolve" "StatElecSolver"', 'Potential', 1,
            extra_lines=('Calculate Electric Field = Logical True', 'Calculate Electric Energy = Logical True'),
        ))
        sif_parts.append(
            'Solver 2\n  Exec Solver = After Saving\n  Equation = ResultOutput\n'
            '  Procedure = "ResultOutputSolve" "ResultOutputSolver"\n'
            '  Output File Name = "electrostatics_out"\n  Vtu Format = Logical True\n'
            '  Binary Output = Logical True\n  Save Bulk Only = Logical True\n'
            '  Single Precision = Logical False\n  Scalar Field 1 = String Potential\n'
            '  Vector Field 1 = String Electric Field\nEnd\n'
        )
    elif physics == 'magnetostatics':
        sif_parts.append('Equation 1\n  Active Solvers(2) = 1 2\nEnd\n')
        sif_parts.append(_solver_block(1, 'MagnetoDynamics', '"MagnetoDynamics" "WhitneyAVSolver"', 'AV', 1))
        sif_parts.append(_solver_block(
            2, 'MagnetoDynamicsCalc', '"MagnetoDynamics" "MagnetoDynamicsCalcFields"', None, None,
            extra_lines=(
                'Potential Variable = String "AV"',
                'Calculate Magnetic Field Strength = Logical True',
                'Calculate Magnetic Flux Density = Logical True',
                'Calculate Elemental Fields = Logical False',
            ),
            linear_solver=None,
        ))
        sif_parts.append(
            'Solver 3\n  Exec Solver = After Saving\n  Equation = ResultOutput\n'
            '  Procedure = "ResultOutputSolve" "ResultOutputSolver"\n'
            '  Output File Name = "magnetostatics_out"\n  Vtu Format = Logical True\n'
            '  Binary Output = Logical True\n  Save Bulk Only = Logical True\n'
            '  Single Precision = Logical False\n  Scalar Field 1 = String AV\n'
            '  Vector Field 1 = String Magnetic Flux Density\n'
            '  Vector Field 2 = String Magnetic Field Strength\nEnd\n'
        )
    elif physics == 'eddy_current':
        sif_parts.append('Equation 1\n  Active Solvers(2) = 1 2\nEnd\n')
        sif_parts.append(_solver_block(
            1, 'MagnetoDynamicsHarmonic', '"MagnetoDynamics" "WhitneyAVHarmonicSolver"',
            'AV[AV re:1 AV im:1]', 2,
        ))
        sif_parts.append(_solver_block(
            2, 'MagnetoDynamicsCalc', '"MagnetoDynamics" "MagnetoDynamicsCalcFields"', None, None,
            extra_lines=(
                'Potential Variable = String "AV"',
                'Calculate Magnetic Field Strength = Logical True',
                'Calculate Magnetic Flux Density = Logical True',
                'Calculate Joule Heating = Logical True',
                'Calculate Elemental Fields = Logical False',
            ),
            linear_solver=None,
        ))
        sif_parts.append(
            'Solver 3\n  Exec Solver = After Saving\n  Equation = ResultOutput\n'
            '  Procedure = "ResultOutputSolve" "ResultOutputSolver"\n'
            '  Output File Name = "eddy_current_out"\n  Vtu Format = Logical True\n'
            '  Binary Output = Logical True\n  Save Bulk Only = Logical True\n'
            '  Single Precision = Logical False\n  Scalar Field 1 = String Joule Heating\n'
            '  Vector Field 1 = String Magnetic Flux Density Re\n'
            '  Vector Field 2 = String Magnetic Flux Density Im\nEnd\n'
        )
    elif physics == 'navier_stokes_cht':
        sif_parts.append('Equation 1\n  Active Solvers(2) = 1 2\n  Convection = Computed\nEnd\n')
        sif_parts.append(_solver_block(
            1, 'Navier-Stokes', '"FlowSolve" "FlowSolver"', 'Flow Solution[Velocity:3 Pressure:1]', None,
            extra_lines=('Stabilize = Logical True',),
            nonlinear_max_iter=30,
            nonlinear_tol='1.0e-5',
            nonlinear_relax=0.8,
            linear_tol='1.0e-8',
            steady_tol='1.0e-5',
        ))
        sif_parts.append(_solver_block(
            2, 'Heat Equation', '"HeatSolve" "HeatSolver"', 'Temperature', 1,
            extra_lines=('Stabilize = Logical True',),
            nonlinear_max_iter=15,
            nonlinear_tol='1.0e-5',
            linear_tol='1.0e-8',
            steady_tol='1.0e-5',
        ))
        sif_parts.append(
            'Solver 3\n  Exec Solver = After Saving\n  Equation = ResultOutput\n'
            '  Procedure = "ResultOutputSolve" "ResultOutputSolver"\n'
            '  Output File Name = "navier_stokes_cht_out"\n  Vtu Format = Logical True\n'
            '  Binary Output = Logical True\n  Save Bulk Only = Logical True\n'
            '  Single Precision = Logical False\n  Vector Field 1 = String Velocity\n'
            '  Scalar Field 1 = String Pressure\n  Scalar Field 2 = String Temperature\nEnd\n'
        )
    elif physics == 'acoustics':
        sif_parts.append('Equation 1\n  Active Solvers(1) = 1\nEnd\n')
        sif_parts.append(_solver_block(
            1, 'Helmholtz Equation', '"HelmholtzSolve" "HelmholtzSolver"',
            'Pressure Wave[Pressure Wave re:1 Pressure Wave im:1]', 2,
            linear_method='BiCGStab',
            precond='ILU0',
            linear_tol='1.0e-10',
        ))
        sif_parts.append(
            'Solver 2\n  Exec Solver = After Saving\n  Equation = ResultOutput\n'
            '  Procedure = "ResultOutputSolve" "ResultOutputSolver"\n'
            '  Output File Name = "acoustics_out"\n  Vtu Format = Logical True\n'
            '  Binary Output = Logical True\n  Save Bulk Only = Logical True\n'
            '  Single Precision = Logical False\n  Scalar Field 1 = String Pressure Wave Re\n'
            '  Scalar Field 2 = String Pressure Wave Im\nEnd\n'
        )
    else:
        # thermal
        sif_parts.append('Equation 1\n  Active Solvers(1) = 1\nEnd\n')
        sif_parts.append(_solver_block(
            1, 'Heat Equation', '"HeatSolve" "HeatSolver"', 'Temperature', 1,
            nonlinear_max_iter=(30 if has_radiation else None),
            nonlinear_tol=('1.0e-8' if has_radiation else None),
            nonlinear_relax=(0.8 if has_radiation else None),
        ))
        sif_parts.append(
            'Solver 2\n  Exec Solver = After Saving\n  Equation = ResultOutput\n'
            '  Procedure = "ResultOutputSolve" "ResultOutputSolver"\n'
            '  Output File Name = "thermal_out"\n  Vtu Format = Logical True\n'
            '  Binary Output = Logical True\n  Save Bulk Only = Logical True\n'
            '  Single Precision = Logical False\n  Scalar Field 1 = String Temperature\nEnd\n'
        )

    default_ref_temp = request.get('reference_temperature_k')
    for idx, mat in enumerate(materials, 1):
        lines = [f'Material {idx}']
        material_rho = None
        if physics in ('thermal', 'transient_thermal', 'thermoelastic', 'electrothermal', 'navier_stokes_cht'):
            k = _finite_number(mat['thermal_conductivity_w_mk'], 'thermal_conductivity_w_mk', positive=True)
            lines.append(f'  Heat Conductivity = {k:.17g}')
            if physics == 'thermal':
                # Elmer HeatSolve multiplies Body Force Heat Source (W/kg) by Material Density (kg/m^3).
                material_rho = _finite_number(mat.get('density_kg_m3', 1.0), 'density_kg_m3', positive=True)
                lines.append(f'  Density = {material_rho:.17g}')
            elif physics == 'transient_thermal':
                material_rho = _finite_number(mat.get('density_kg_m3', 1.0), 'density_kg_m3', positive=True)
                cp = _finite_number(mat['specific_heat_j_kgk'], 'specific_heat_j_kgk', positive=True)
                lines.append(f'  Density = {material_rho:.17g}')
                lines.append(f'  Heat Capacity = {cp:.17g}')
            elif physics == 'electrothermal':
                sigma = _finite_number(mat['electric_conductivity_s_m'], 'electric_conductivity_s_m', positive=True)
                lines.append(f'  Electric Conductivity = {sigma:.17g}')
                # Keep Density = 1.0 when coupling Heat Source = Equals "Joule Heating" (W/m^3) directly.
                material_rho = _finite_number(mat.get('density_kg_m3', 1.0), 'density_kg_m3', positive=True)
                lines.append(f'  Density = {material_rho:.17g}')
            elif physics == 'navier_stokes_cht':
                material_rho = _finite_number(mat['density_kg_m3'], 'density_kg_m3', positive=True)
                mu_dyn = _finite_number(mat['viscosity_pa_s'], 'viscosity_pa_s', positive=True)
                cp = _finite_number(mat['specific_heat_j_kgk'], 'specific_heat_j_kgk', positive=True)
                lines.append(f'  Density = {material_rho:.17g}')
                lines.append(f'  Viscosity = {mu_dyn:.17g}')
                lines.append(f'  Heat Capacity = {cp:.17g}')
        if physics in ('elasticity', 'modal', 'thermoelastic'):
            _append_elastic_material_lines(
                lines, mat,
                require_thermoelastic=(physics == 'thermoelastic'),
                default_ref_temp=default_ref_temp,
            )
            if physics == 'modal' and 'density_kg_m3' not in mat:
                raise ValueError('ELMER_INPUT: modal materials require density_kg_m3.')
            if physics == 'thermoelastic':
                material_rho = _finite_number(mat['density_kg_m3'], 'density_kg_m3', positive=True)
        elif physics == 'electrostatics':
            eps = _finite_number(mat['relative_permittivity'], 'relative_permittivity', positive=True)
            lines.append(f'  Relative Permittivity = {eps:.17g}')
        elif physics == 'magnetostatics':
            mu = _finite_number(mat['relative_permeability'], 'relative_permeability', positive=True)
            lines.append(f'  Relative Permeability = {mu:.17g}')
            if 'electric_conductivity_s_m' in mat:
                sigma = _finite_number(mat['electric_conductivity_s_m'], 'electric_conductivity_s_m', positive=True)
                lines.append(f'  Electric Conductivity = {sigma:.17g}')
        elif physics == 'eddy_current':
            mu = _finite_number(mat['relative_permeability'], 'relative_permeability', positive=True)
            sigma = _finite_number(mat['electric_conductivity_s_m'], 'electric_conductivity_s_m', positive=True)
            lines.append(f'  Relative Permeability = {mu:.17g}')
            lines.append(f'  Electric Conductivity = {sigma:.17g}')
        elif physics == 'acoustics':
            c_sound = _finite_number(mat['sound_speed_m_s'], 'sound_speed_m_s', positive=True)
            lines.append(f'  Sound Speed = {c_sound:.17g}')
            if 'density_kg_m3' in mat:
                rho = _finite_number(mat['density_kg_m3'], 'density_kg_m3', positive=True)
                lines.append(f'  Density = {rho:.17g}')
        lines.append('End\n')
        sif_parts.append('\n'.join(lines))

        bf_lines = [f'Body Force {idx}']
        if physics in ('thermal', 'transient_thermal', 'thermoelastic') and mat['id'] in heat_sources:
            q_val = _finite_number(heat_sources[mat['id']], 'heat_source')
            # Convert volumetric heat generation (W/m^3) to specific power (W/kg) so rho * Heat Source == q_val.
            bf_lines.append(f'  Heat Source = {(q_val / material_rho):.17g}')
        if physics == 'electrothermal':
            # Elmer HeatSolve multiplies Heat Source (W/kg) by Material Density (kg/m^3),
            # while StatCurrentSolve outputs Joule Heating in W/m^3.
            if material_rho == 1.0:
                bf_lines.append('  Heat Source = Equals "Joule Heating"')
            else:
                bf_lines.append('  Heat Source = Variable "Joule Heating"')
                bf_lines.append(f'    Real MATC "tx / {material_rho:.17g}"')
        if physics in ('magnetostatics', 'eddy_current') and mat['id'] in current_densities:
            jx, jy, jz = _finite_vec3(current_densities[mat['id']], 'current_density_a_m2')
            bf_lines.append(f'  Current Density 1 = {jx:.17g}')
            bf_lines.append(f'  Current Density 2 = {jy:.17g}')
            bf_lines.append(f'  Current Density 3 = {jz:.17g}')
        if len(bf_lines) > 1:
            bf_lines.append('End\n')
            sif_parts.append('\n'.join(bf_lines))

    for idx, b in enumerate(boundaries, 1):
        btype = b.get('type')
        lines = [f'Boundary Condition {idx}', f'  Target Boundaries(1) = {idx}']
        if btype == 'temperature':
            lines.append(f'  Temperature = {_finite_number(b["temperature_k"], "temperature_k", positive=True):.17g}')
        elif btype == 'convection':
            ext_t = b.get('ambient_temperature_k', b.get('external_temperature_k'))
            lines.append(f'  Heat Transfer Coefficient = {_finite_number(b["heat_transfer_coefficient_w_m2k"], "heat_transfer_coefficient_w_m2k"):.17g}')
            lines.append(f'  External Temperature = {_finite_number(ext_t, "ambient_temperature_k", positive=True):.17g}')
        elif btype == 'heat_flux':
            lines.append(f'  Heat Flux = {_finite_number(b["heat_flux_w_m2"], "heat_flux_w_m2"):.17g}')
        elif btype == 'radiation':
            eps = _finite_number(b['emissivity'], 'emissivity')
            if not (0.0 <= eps <= 1.0):
                raise ValueError('ELMER_INPUT: emissivity must lie in [0, 1].')
            ext_t = b.get('external_temperature_k', b.get('ambient_temperature_k'))
            lines.append('  Radiation = Idealized')
            lines.append(f'  Emissivity = {eps:.17g}')
            lines.append(f'  External Temperature = {_finite_number(ext_t, "external_temperature_k", positive=True):.17g}')
        elif btype in ('heat_gap', 'thermal_contact'):
            if 'heat_transfer_coefficient_w_m2k' in b:
                h_gap = _finite_number(b['heat_transfer_coefficient_w_m2k'], 'heat_transfer_coefficient_w_m2k', positive=True)
            else:
                r_th = _finite_number(b['thermal_resistance_m2k_w'], 'thermal_resistance_m2k_w', positive=True)
                h_gap = 1.0 / r_th
            lines.append('  Heat Gap = Logical True')
            lines.append(f'  Heat Transfer Coefficient = {h_gap:.17g}')
            ext_t = b.get('external_temperature_k', b.get('ambient_temperature_k'))
            if ext_t is not None:
                lines.append(f'  External Temperature = {_finite_number(ext_t, "external_temperature_k", positive=True):.17g}')
        elif btype == 'fixed_displacement':
            vec = _finite_vec3(b['value_m'], 'value_m') if 'value_m' in b else [0.0, 0.0, 0.0]
            for comp, axis in enumerate(('Displacement 1', 'Displacement 2', 'Displacement 3')):
                lines.append(f'  {axis} = {vec[comp]:.17g}')
        elif btype == 'pressure':
            if physics == 'navier_stokes_cht':
                p_pa = _finite_number(b.get('pressure_pa', 0.0), 'pressure_pa')
                lines.append(f'  External Pressure = {p_pa:.17g}')
                _append_thermal_bc_lines(lines, b)
            elif physics == 'acoustics':
                pr = _finite_number(b.get('pressure_re', b.get('pressure_pa', 0.0)), 'pressure_re')
                pi = _finite_number(b.get('pressure_im', 0.0), 'pressure_im')
                lines.append(f'  Pressure Wave 1 = {pr:.17g}')
                lines.append(f'  Pressure Wave 2 = {pi:.17g}')
            else:
                _append_pressure_bc_line(lines, b)
        elif btype == 'pressure_pa':
            _append_pressure_bc_line(lines, b)
        elif btype in ('force_n', 'traction_pa', 'force'):
            vec = b.get('value_pa', b.get('traction_pa', b.get('force_n', b.get('value_n'))))
            _append_traction_bc_lines(lines, vec, label=btype)
        elif btype == 'thermoelastic_bc':
            _append_thermal_bc_lines(lines, b)
            if 'value_m' in b or b.get('fixed_displacement'):
                vec = _finite_vec3(b['value_m'], 'value_m') if 'value_m' in b else [0.0, 0.0, 0.0]
                for comp, axis in enumerate(('Displacement 1', 'Displacement 2', 'Displacement 3')):
                    lines.append(f'  {axis} = {vec[comp]:.17g}')
            if 'pressure_pa' in b:
                _append_pressure_bc_line(lines, b)
            if 'traction_pa' in b:
                _append_traction_bc_lines(lines, b['traction_pa'], label='traction_pa')
        elif btype == 'electrothermal_bc':
            if 'potential_v' in b:
                lines.append(f'  Potential = {_finite_number(b["potential_v"], "potential_v"):.17g}')
            _append_thermal_bc_lines(lines, b)
        elif btype == 'potential':
            lines.append(f'  Potential = {_finite_number(b["potential_v"], "potential_v"):.17g}')
        elif btype in ('av_zero', 'magnetic_flux_parallel', 'potential_av'):
            av_val = _finite_number(b.get('av_value', 0.0), 'av_value')
            lines.append(f'  AV = {av_val:.17g}')
        elif btype in ('velocity', 'inlet'):
            vx, vy, vz = _finite_vec3(b['velocity_m_s'], 'velocity_m_s')
            lines.append(f'  Velocity 1 = {vx:.17g}')
            lines.append(f'  Velocity 2 = {vy:.17g}')
            lines.append(f'  Velocity 3 = {vz:.17g}')
            _append_thermal_bc_lines(lines, b)
        elif btype == 'outlet':
            p_pa = _finite_number(b.get('pressure_pa', 0.0), 'pressure_pa')
            lines.append(f'  External Pressure = {p_pa:.17g}')
            _append_thermal_bc_lines(lines, b)
        elif btype in ('no_slip', 'wall'):
            lines.append('  Noslip wall BC = Logical True')
            _append_thermal_bc_lines(lines, b)
        elif btype == 'wave_flux':
            wr = _finite_number(b.get('wave_flux_re', b.get('wave_flux', 0.0)), 'wave_flux_re')
            wi = _finite_number(b.get('wave_flux_im', 0.0), 'wave_flux_im')
            lines.append(f'  Wave Flux 1 = {wr:.17g}')
            lines.append(f'  Wave Flux 2 = {wi:.17g}')
        elif btype in ('pressure_real', 'pressure_wave'):
            pr = _finite_number(b.get('pressure_re', b.get('pressure_pa', 0.0)), 'pressure_re')
            pi = _finite_number(b.get('pressure_im', 0.0), 'pressure_im')
            lines.append(f'  Pressure Wave 1 = {pr:.17g}')
            lines.append(f'  Pressure Wave 2 = {pi:.17g}')
        elif btype in ('impedance', 'wave_impedance'):
            if b.get('plane_wave'):
                lines.append('  Plane Wave BC = Logical True')
            else:
                zr = _finite_number(b['impedance_re'], 'impedance_re')
                zi = _finite_number(b.get('impedance_im', 0.0), 'impedance_im')
                lines.append(f'  Wave impedance 1 = {zr:.17g}')
                lines.append(f'  Wave impedance 2 = {zi:.17g}')
        elif btype in ('adiabatic', 'insulated', 'free', 'rigid', 'hard_wall'):
            pass
        else:
            raise ValueError(f'ELMER_TRANSLATION_UNSUPPORTED: unknown boundary type {btype!r}.')
        lines.append('End\n')
        sif_parts.append('\n'.join(lines))

    files['case.sif'] = ''.join(sif_parts)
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
