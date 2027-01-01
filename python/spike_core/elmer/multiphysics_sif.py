# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
"""Elmer FEM multiphysics catalog, validation, and SIF section builders.

Supports 11 admitted physics modes with homogeneous or multi-material TET4/TET10
meshes. No native snippets, project paths, arbitrary equations, or solver
procedures are accepted.
"""
import math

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


def _build_simulation_lines(physics, request):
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
    return sim_lines


def _build_solver_sections(physics, request, has_radiation):
    parts = []
    if physics == 'thermoelastic':
        parts.append('Equation 1\n  Active Solvers(2) = 1 2\nEnd\n')
        parts.append(_solver_block(1, 'Heat Equation', '"HeatSolve" "HeatSolver"', 'Temperature', 1))
        parts.append(_solver_block(
            2, 'Linear Elasticity', '"StressSolve" "StressSolver"', 'Displacement', 3,
            extra_lines=('Displace Mesh = Logical False', 'Calculate Stresses = Logical True'),
        ))
        parts.append(
            'Solver 3\n  Exec Solver = After Saving\n  Equation = ResultOutput\n'
            '  Procedure = "ResultOutputSolve" "ResultOutputSolver"\n'
            '  Output File Name = "thermoelastic_out"\n  Vtu Format = Logical True\n'
            '  Binary Output = Logical True\n  Save Bulk Only = Logical True\n'
            '  Single Precision = Logical False\n  Scalar Field 1 = String Temperature\n'
            '  Vector Field 1 = String Displacement\n  Scalar Field 2 = String vonMises\nEnd\n'
        )
    elif physics == 'transient_thermal':
        parts.append('Equation 1\n  Active Solvers(1) = 1\nEnd\n')
        parts.append(_solver_block(
            1, 'Heat Equation', '"HeatSolve" "HeatSolver"', 'Temperature', 1,
            nonlinear_max_iter=(30 if has_radiation else None),
            nonlinear_tol=('1.0e-8' if has_radiation else None),
        ))
        parts.append(
            'Solver 2\n  Exec Solver = After Timestep\n  Equation = ResultOutput\n'
            '  Procedure = "ResultOutputSolve" "ResultOutputSolver"\n'
            '  Output File Name = "transient_thermal_out"\n  Vtu Format = Logical True\n'
            '  Binary Output = Logical True\n  Save Bulk Only = Logical True\n'
            '  Single Precision = Logical False\n  Scalar Field 1 = String Temperature\nEnd\n'
        )
        parts.append(
            'Solver 3\n  Exec Solver = After Timestep\n  Equation = SaveScalars\n'
            '  Procedure = "SaveData" "SaveScalars"\n'
            '  Filename = "transient_scalars.dat"\n'
            '  Variable 1 = Temperature\n  Operator 1 = max\n'
            '  Variable 2 = Temperature\n  Operator 2 = min\n'
            '  Variable 3 = Temperature\n  Operator 3 = mean\nEnd\n'
        )
    elif physics == 'elasticity':
        parts.append('Equation 1\n  Active Solvers(1) = 1\nEnd\n')
        parts.append(_solver_block(
            1, 'Linear Elasticity', '"StressSolve" "StressSolver"', 'Displacement', 3,
            extra_lines=('Displace Mesh = Logical False', 'Calculate Stresses = Logical True'),
        ))
        parts.append(
            'Solver 2\n  Exec Solver = After Saving\n  Equation = ResultOutput\n'
            '  Procedure = "ResultOutputSolve" "ResultOutputSolver"\n'
            '  Output File Name = "elasticity_out"\n  Vtu Format = Logical True\n'
            '  Binary Output = Logical True\n  Save Bulk Only = Logical True\n'
            '  Single Precision = Logical False\n  Vector Field 1 = String Displacement\n'
            '  Scalar Field 1 = String vonMises\nEnd\n'
        )
    elif physics == 'modal':
        n_modes = _positive_int(request.get('n_modes', 5), 'n_modes', minimum=1, maximum=50)
        parts.append('Equation 1\n  Active Solvers(1) = 1\nEnd\n')
        parts.append(_solver_block(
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
        parts.append(
            'Solver 2\n  Exec Solver = After Saving\n  Equation = ResultOutput\n'
            '  Procedure = "ResultOutputSolve" "ResultOutputSolver"\n'
            '  Output File Name = "modal_out"\n  Vtu Format = Logical True\n'
            '  Binary Output = Logical True\n  Save Bulk Only = Logical True\n'
            '  Single Precision = Logical False\n  Vector Field 1 = String Displacement\nEnd\n'
        )
    elif physics == 'electrothermal':
        parts.append('Equation 1\n  Active Solvers(2) = 1 2\nEnd\n')
        parts.append(_solver_block(
            1, 'StatCurrent', '"StatCurrentSolve" "StatCurrentSolver"', 'Potential', 1,
            extra_lines=('Calculate Volume Current = Logical True', 'Calculate Joule Heating = Logical True'),
        ))
        parts.append(_solver_block(
            2, 'Heat Equation', '"HeatSolve" "HeatSolver"', 'Temperature', 1,
            nonlinear_max_iter=(30 if has_radiation else None),
            nonlinear_tol=('1.0e-8' if has_radiation else None),
        ))
        parts.append(
            'Solver 3\n  Exec Solver = After Saving\n  Equation = ResultOutput\n'
            '  Procedure = "ResultOutputSolve" "ResultOutputSolver"\n'
            '  Output File Name = "electrothermal_out"\n  Vtu Format = Logical True\n'
            '  Binary Output = Logical True\n  Save Bulk Only = Logical True\n'
            '  Single Precision = Logical False\n  Scalar Field 1 = String Potential\n'
            '  Scalar Field 2 = String Temperature\n  Scalar Field 3 = String Joule Heating\nEnd\n'
        )
    elif physics == 'electrostatics':
        parts.append('Equation 1\n  Active Solvers(1) = 1\nEnd\n')
        parts.append(_solver_block(
            1, 'Stat Elec Solver', '"StatElecSolve" "StatElecSolver"', 'Potential', 1,
            extra_lines=('Calculate Electric Field = Logical True', 'Calculate Electric Energy = Logical True'),
        ))
        parts.append(
            'Solver 2\n  Exec Solver = After Saving\n  Equation = ResultOutput\n'
            '  Procedure = "ResultOutputSolve" "ResultOutputSolver"\n'
            '  Output File Name = "electrostatics_out"\n  Vtu Format = Logical True\n'
            '  Binary Output = Logical True\n  Save Bulk Only = Logical True\n'
            '  Single Precision = Logical False\n  Scalar Field 1 = String Potential\n'
            '  Vector Field 1 = String Electric Field\nEnd\n'
        )
    elif physics == 'magnetostatics':
        parts.append('Equation 1\n  Active Solvers(2) = 1 2\nEnd\n')
        parts.append(_solver_block(1, 'MagnetoDynamics', '"MagnetoDynamics" "WhitneyAVSolver"', 'AV', 1))
        parts.append(_solver_block(
            2, 'MagnetoDynamicsCalc', '"MagnetoDynamics" "MagnetoDynamicsCalcFields"', None, None,
            extra_lines=(
                'Potential Variable = String "AV"',
                'Calculate Magnetic Field Strength = Logical True',
                'Calculate Magnetic Flux Density = Logical True',
                'Calculate Elemental Fields = Logical False',
            ),
            linear_solver=None,
        ))
        parts.append(
            'Solver 3\n  Exec Solver = After Saving\n  Equation = ResultOutput\n'
            '  Procedure = "ResultOutputSolve" "ResultOutputSolver"\n'
            '  Output File Name = "magnetostatics_out"\n  Vtu Format = Logical True\n'
            '  Binary Output = Logical True\n  Save Bulk Only = Logical True\n'
            '  Single Precision = Logical False\n  Scalar Field 1 = String AV\n'
            '  Vector Field 1 = String Magnetic Flux Density\n'
            '  Vector Field 2 = String Magnetic Field Strength\nEnd\n'
        )
    elif physics == 'eddy_current':
        parts.append('Equation 1\n  Active Solvers(2) = 1 2\nEnd\n')
        parts.append(_solver_block(
            1, 'MagnetoDynamicsHarmonic', '"MagnetoDynamics" "WhitneyAVHarmonicSolver"',
            'AV[AV re:1 AV im:1]', 2,
        ))
        parts.append(_solver_block(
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
        parts.append(
            'Solver 3\n  Exec Solver = After Saving\n  Equation = ResultOutput\n'
            '  Procedure = "ResultOutputSolve" "ResultOutputSolver"\n'
            '  Output File Name = "eddy_current_out"\n  Vtu Format = Logical True\n'
            '  Binary Output = Logical True\n  Save Bulk Only = Logical True\n'
            '  Single Precision = Logical False\n  Scalar Field 1 = String Joule Heating\n'
            '  Vector Field 1 = String Magnetic Flux Density Re\n'
            '  Vector Field 2 = String Magnetic Flux Density Im\nEnd\n'
        )
    elif physics == 'navier_stokes_cht':
        parts.append('Equation 1\n  Active Solvers(2) = 1 2\n  Convection = Computed\nEnd\n')
        parts.append(_solver_block(
            1, 'Navier-Stokes', '"FlowSolve" "FlowSolver"', 'Flow Solution[Velocity:3 Pressure:1]', None,
            extra_lines=('Stabilize = Logical True',),
            nonlinear_max_iter=30,
            nonlinear_tol='1.0e-5',
            nonlinear_relax=0.8,
            linear_tol='1.0e-8',
            steady_tol='1.0e-5',
        ))
        parts.append(_solver_block(
            2, 'Heat Equation', '"HeatSolve" "HeatSolver"', 'Temperature', 1,
            extra_lines=('Stabilize = Logical True',),
            nonlinear_max_iter=15,
            nonlinear_tol='1.0e-5',
            linear_tol='1.0e-8',
            steady_tol='1.0e-5',
        ))
        parts.append(
            'Solver 3\n  Exec Solver = After Saving\n  Equation = ResultOutput\n'
            '  Procedure = "ResultOutputSolve" "ResultOutputSolver"\n'
            '  Output File Name = "navier_stokes_cht_out"\n  Vtu Format = Logical True\n'
            '  Binary Output = Logical True\n  Save Bulk Only = Logical True\n'
            '  Single Precision = Logical False\n  Vector Field 1 = String Velocity\n'
            '  Scalar Field 1 = String Pressure\n  Scalar Field 2 = String Temperature\nEnd\n'
        )
    elif physics == 'acoustics':
        parts.append('Equation 1\n  Active Solvers(1) = 1\nEnd\n')
        parts.append(_solver_block(
            1, 'Helmholtz Equation', '"HelmholtzSolve" "HelmholtzSolver"',
            'Pressure Wave[Pressure Wave re:1 Pressure Wave im:1]', 2,
            linear_method='BiCGStab',
            precond='ILU0',
            linear_tol='1.0e-10',
        ))
        parts.append(
            'Solver 2\n  Exec Solver = After Saving\n  Equation = ResultOutput\n'
            '  Procedure = "ResultOutputSolve" "ResultOutputSolver"\n'
            '  Output File Name = "acoustics_out"\n  Vtu Format = Logical True\n'
            '  Binary Output = Logical True\n  Save Bulk Only = Logical True\n'
            '  Single Precision = Logical False\n  Scalar Field 1 = String Pressure Wave Re\n'
            '  Scalar Field 2 = String Pressure Wave Im\nEnd\n'
        )
    else:
        # thermal
        parts.append('Equation 1\n  Active Solvers(1) = 1\nEnd\n')
        parts.append(_solver_block(
            1, 'Heat Equation', '"HeatSolve" "HeatSolver"', 'Temperature', 1,
            nonlinear_max_iter=(30 if has_radiation else None),
            nonlinear_tol=('1.0e-8' if has_radiation else None),
            nonlinear_relax=(0.8 if has_radiation else None),
        ))
        parts.append(
            'Solver 2\n  Exec Solver = After Saving\n  Equation = ResultOutput\n'
            '  Procedure = "ResultOutputSolve" "ResultOutputSolver"\n'
            '  Output File Name = "thermal_out"\n  Vtu Format = Logical True\n'
            '  Binary Output = Logical True\n  Save Bulk Only = Logical True\n'
            '  Single Precision = Logical False\n  Scalar Field 1 = String Temperature\nEnd\n'
        )
    return parts


def _build_material_and_body_force_sections(physics, materials, heat_sources, current_densities, default_ref_temp):
    parts = []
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
        parts.append('\n'.join(lines))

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
            parts.append('\n'.join(bf_lines))
    return parts


def _build_boundary_condition_sections(physics, boundaries):
    parts = []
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
        parts.append('\n'.join(lines))
    return parts


def _build_multiphysics_sif(physics, request, materials, boundaries, heat_sources, current_densities):
    """Assemble the complete Elmer case.sif text for a validated multiphysics request."""
    has_radiation = any(isinstance(b, dict) and b.get('type') == 'radiation' for b in boundaries)
    sif_parts = [
        'Header\n  CHECK KEYWORDS Warn\n  Mesh DB "." "."\nEnd\n',
        '\n'.join(_build_simulation_lines(physics, request)),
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

    sif_parts.extend(_build_solver_sections(physics, request, has_radiation))
    sif_parts.extend(_build_material_and_body_force_sections(
        physics, materials, heat_sources, current_densities, request.get('reference_temperature_k'),
    ))
    sif_parts.extend(_build_boundary_condition_sections(physics, boundaries))
    return ''.join(sif_parts)
