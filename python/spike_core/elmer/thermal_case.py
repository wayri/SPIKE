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
SUPPORTED_PHYSICS = ('thermal', 'elasticity', 'electrostatics', 'magnetostatics', 'thermoelastic')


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


def _solver_block(solver_index, eq_name, proc, var_name, dofs):
    extra = '  Displace Mesh = Logical False\n' if '"StressSolver"' in proc else ''
    return (
        f'Solver {solver_index}\n  Equation = {eq_name}\n  Procedure = {proc}\n'
        f'  Variable = {var_name}\n  Variable DOFs = {dofs}\n{extra}'
        '  Linear System Solver = Iterative\n  Linear System Iterative Method = BiCGStab\n'
        '  Linear System Preconditioning = ILU0\n  Linear System Max Iterations = 10000\n'
        '  Linear System Convergence Tolerance = 1.0e-10\n  Linear System Abort Not Converged = True\n'
        '  Steady State Convergence Tolerance = 1.0e-8\nEnd\n'
    )


def compile_multiphysics_case(request):
    """Translate multi-material thermal/elasticity/electrostatics/magnetostatics/thermoelastic requests to Elmer mesh+SIF."""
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
    for cell in cells:
        verts = cell.get('vertices')
        if not isinstance(verts, list) or len(verts) != 4 or any(type(v) is not int or not 0 <= v < len(xyz) for v in verts) or len(set(verts)) != 4:
            raise ValueError('ELMER_INPUT: linear tetrahedral cells required.')
        if cell.get('material_id') not in mat_by_id:
            raise ValueError(f"ELMER_INPUT: unknown cell material_id {cell.get('material_id')!r}.")

    boundaries = request.get('boundaries', [])
    if not isinstance(boundaries, list) or not boundaries:
        raise ValueError('ELMER_INPUT: boundaries list is required.')
    faces = {}
    for index, cell in enumerate(cells, 1):
        for face in itertools.combinations(cell['vertices'], 3):
            faces.setdefault(tuple(sorted(face)), []).append(index)
    labels = {tuple(sorted(b['vertices'])): i for i, b in enumerate(boundaries, 1) if isinstance(b, dict) and isinstance(b.get('vertices'), list)}
    boundary_lines = []
    for face, owners in sorted(faces.items()):
        if len(owners) == 1:
            boundary_lines.append(f"{len(boundary_lines)+1} {labels.get(face, len(labels)+1)} {owners[0]} 0 303 " + ' '.join(str(i+1) for i in face))

    files = {
        'mesh.header': f'{len(xyz)} {len(cells)} {len(boundary_lines)}\n2\n504 {len(cells)}\n303 {len(boundary_lines)}\n',
        'mesh.nodes': ''.join(f"{i} -1 " + ' '.join(format(float(v) * scale, '.17g') for v in p) + '\n' for i, p in enumerate(xyz, 1)),
        'mesh.elements': ''.join(f"{i} {mat_by_id[c['material_id']]} 504 " + ' '.join(str(n+1) for n in c['vertices']) + '\n' for i, c in enumerate(cells, 1)),
        'mesh.boundary': '\n'.join(boundary_lines) + '\n',
    }

    heat_sources = request.get('heat_sources_w_m3', {})
    if not isinstance(heat_sources, dict):
        raise ValueError('ELMER_INPUT: heat_sources_w_m3 must be an object.')
    current_densities = request.get('current_density_a_m2', {})
    if not isinstance(current_densities, dict):
        raise ValueError('ELMER_INPUT: current_density_a_m2 must be an object.')

    sif_parts = [
        'Header\n  CHECK KEYWORDS Warn\n  Mesh DB "." "."\nEnd\n',
        'Simulation\n  Coordinate System = Cartesian 3D\n  Simulation Type = Steady State\n  Steady State Max Iterations = 1\n  Output Intervals = 1\nEnd\n',
    ]
    for idx, mat in enumerate(materials, 1):
        mid = mat['id']
        has_heat_src = physics in ('thermal', 'thermoelastic') and mid in heat_sources
        has_j_src = physics == 'magnetostatics' and mid in current_densities
        bf_line = f'  Body Force = {idx}\n' if (has_heat_src or has_j_src) else ''
        sif_parts.append(f'Body {idx}\n  Target Bodies(1) = {idx}\n  Equation = 1\n  Material = {idx}\n{bf_line}End\n')

    if physics == 'thermoelastic':
        sif_parts.append('Equation 1\n  Active Solvers(2) = 1 2\nEnd\n')
        sif_parts.append(_solver_block(1, 'Heat Equation', '"HeatSolve" "HeatSolver"', 'Temperature', 1))
        sif_parts.append(_solver_block(2, 'Linear Elasticity', '"StressSolve" "StressSolver"', 'Displacement', 3))
        sif_parts.append(
            'Solver 3\n  Exec Solver = After Saving\n  Equation = ResultOutput\n'
            '  Procedure = "ResultOutputSolve" "ResultOutputSolver"\n'
            '  Output File Name = "thermoelastic_out"\n  Vtu Format = Logical True\n'
            '  Binary Output = Logical True\n  Save Bulk Only = Logical True\n'
            '  Single Precision = Logical False\n  Scalar Field 1 = String Temperature\n'
            '  Vector Field 1 = String Displacement\nEnd\n'
        )
    else:
        solver_spec = {
            'thermal': ('Heat Equation', '"HeatSolve" "HeatSolver"', 'Temperature', 1, 'thermal_out', 'Scalar Field 1'),
            'elasticity': ('Linear Elasticity', '"StressSolve" "StressSolver"', 'Displacement', 3, 'elasticity_out', 'Vector Field 1'),
            'electrostatics': ('Stat Elec Solver', '"StatElecSolve" "StatElecSolver"', 'Potential', 1, 'electrostatics_out', 'Scalar Field 1'),
            'magnetostatics': ('MagnetoDynamics', '"MagnetoDynamics" "WhitneyAVSolver"', 'AV', 1, 'magnetostatics_out', 'Scalar Field 1'),
        }[physics]
        eq_name, proc, var_name, dofs, out_name, field_decl = solver_spec
        sif_parts.append('Equation 1\n  Active Solvers(1) = 1\nEnd\n')
        sif_parts.append(_solver_block(1, eq_name, proc, var_name, dofs))
        sif_parts.append(
            f'Solver 2\n  Exec Solver = After Saving\n  Equation = ResultOutput\n'
            '  Procedure = "ResultOutputSolve" "ResultOutputSolver"\n'
            f'  Output File Name = "{out_name}"\n  Vtu Format = Logical True\n'
            '  Binary Output = Logical True\n  Save Bulk Only = Logical True\n'
            f'  Single Precision = Logical False\n  {field_decl} = String {var_name}\nEnd\n'
        )

    default_ref_temp = request.get('reference_temperature_k')
    for idx, mat in enumerate(materials, 1):
        lines = [f'Material {idx}']
        material_rho = None
        if physics in ('thermal', 'thermoelastic'):
            k = _finite_number(mat['thermal_conductivity_w_mk'], 'thermal_conductivity_w_mk', positive=True)
            lines.append(f'  Heat Conductivity = {k:.17g}')
            if physics == 'thermal':
                # Elmer HeatSolve multiplies Body Force Heat Source (W/kg) by Material Density (kg/m^3).
                material_rho = _finite_number(mat.get('density_kg_m3', 1.0), 'density_kg_m3', positive=True)
                lines.append(f'  Density = {material_rho:.17g}')
        if physics in ('elasticity', 'thermoelastic'):
            _append_elastic_material_lines(
                lines, mat, require_thermoelastic=(physics == 'thermoelastic'), default_ref_temp=default_ref_temp,
            )
            if physics == 'thermoelastic':
                material_rho = _finite_number(mat['density_kg_m3'], 'density_kg_m3', positive=True)
        elif physics == 'electrostatics':
            eps = _finite_number(mat['relative_permittivity'], 'relative_permittivity', positive=True)
            lines.append(f'  Relative Permittivity = {eps:.17g}')
        elif physics == 'magnetostatics':
            mu = _finite_number(mat['relative_permeability'], 'relative_permeability', positive=True)
            lines.append(f'  Relative Permeability = {mu:.17g}')
        lines.append('End\n')
        sif_parts.append('\n'.join(lines))

        bf_lines = [f'Body Force {idx}']
        if physics in ('thermal', 'thermoelastic') and mat['id'] in heat_sources:
            q_val = _finite_number(heat_sources[mat['id']], 'heat_source')
            # Convert volumetric heat generation (W/m^3) to specific power (W/kg) so rho * Heat Source == q_val.
            bf_lines.append(f'  Heat Source = {(q_val / material_rho):.17g}')
        if physics == 'magnetostatics' and mat['id'] in current_densities:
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
            lines.append(f'  Heat Transfer Coefficient = {_finite_number(b["heat_transfer_coefficient_w_m2k"], "heat_transfer_coefficient_w_m2k"):.17g}')
            lines.append(f'  External Temperature = {_finite_number(b["ambient_temperature_k"], "ambient_temperature_k", positive=True):.17g}')
        elif btype == 'heat_flux':
            lines.append(f'  Heat Flux = {_finite_number(b["heat_flux_w_m2"], "heat_flux_w_m2"):.17g}')
        elif btype == 'fixed_displacement':
            vec = _finite_vec3(b['value_m'], 'value_m') if 'value_m' in b else [0.0, 0.0, 0.0]
            for comp, axis in enumerate(('Displacement 1', 'Displacement 2', 'Displacement 3')):
                lines.append(f'  {axis} = {vec[comp]:.17g}')
        elif btype == 'thermoelastic_bc':
            if 'temperature_k' in b:
                lines.append(f'  Temperature = {_finite_number(b["temperature_k"], "temperature_k", positive=True):.17g}')
            if 'heat_transfer_coefficient_w_m2k' in b and 'ambient_temperature_k' in b:
                lines.append(f'  Heat Transfer Coefficient = {_finite_number(b["heat_transfer_coefficient_w_m2k"], "heat_transfer_coefficient_w_m2k"):.17g}')
                lines.append(f'  External Temperature = {_finite_number(b["ambient_temperature_k"], "ambient_temperature_k", positive=True):.17g}')
            if 'value_m' in b or b.get('fixed_displacement'):
                vec = _finite_vec3(b['value_m'], 'value_m') if 'value_m' in b else [0.0, 0.0, 0.0]
                for comp, axis in enumerate(('Displacement 1', 'Displacement 2', 'Displacement 3')):
                    lines.append(f'  {axis} = {vec[comp]:.17g}')
        elif btype == 'potential':
            lines.append(f'  Potential = {_finite_number(b["potential_v"], "potential_v"):.17g}')
        elif btype in ('av_zero', 'magnetic_flux_parallel', 'potential_av'):
            av_val = _finite_number(b.get('av_value', 0.0), 'av_value')
            lines.append(f'  AV = {av_val:.17g}')
        elif btype in ('adiabatic', 'insulated', 'free'):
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
        'coordinate_system': 'right_handed_xyz',
        'units': 'm',
        'production_qualified': False,
    }
