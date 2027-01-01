# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
"""Explicit opt-in, fixed Elmer process; never invoke Gmsh or install software."""
import copy
import hashlib
from pathlib import Path
import re

from ..runtime_locations import elmer_runtime_candidates, spike_scratch_root, temporary_job_dir
from ..sparselizard_process import run_adapter_process
from .thermal_case import compile_case, compile_multiphysics_case
from .thermal_result import (
    normalize_result,
    parse_elmer_eigenfrequencies_hz,
    parse_elmer_save_scalars,
    read_multiphysics_vtu,
)


def _expected_fields_for_physics(physics):
    return {
        'thermal': ('temperature_k',),
        'transient_thermal': ('temperature_k',),
        'elasticity': ('displacement_m',),
        'modal': ('displacement_eigenmode_1_m',),
        'thermoelastic': ('temperature_k', 'displacement_m'),
        'electrothermal': ('potential_v', 'temperature_k'),
        'electrostatics': ('potential_v',),
        'magnetostatics': ('av',),
        'eddy_current': (),
        'navier_stokes_cht': ('velocity_m_s', 'pressure_pa', 'temperature_k'),
        'acoustics': (),
    }[physics]


def probe_elmer_grid():
    """Discover ElmerGrid(.exe) beside ElmerSolver(.exe) with SHA-256 hash; never executes."""
    runtime = probe_runtime()
    if not runtime.get('available'):
        return {'available': False, 'status': 'runtime_unavailable', 'solver_id': 'external.elmer_grid'}
    solver_dir = Path(runtime['executable']).resolve().parent
    for name in ('ElmerGrid.exe', 'ElmerGrid'):
        candidate = solver_dir / name
        if candidate.is_file() and not candidate.is_symlink():
            with candidate.open('rb') as stream:
                digest = hashlib.file_digest(stream, 'sha256').hexdigest()
            return {
                'available': True,
                'status': 'detected_not_validated',
                'executable': str(candidate.resolve()),
                'executable_sha256': digest,
                'solver_id': 'external.elmer_grid',
            }
    return {'available': False, 'status': 'runtime_unavailable', 'solver_id': 'external.elmer_grid'}


def convert_gmsh_msh_to_elmer_mesh(
    msh_path,
    out_dir,
    *,
    opt_in=False,
    expected_executable_sha256='',
    timeout_seconds=120,
    memory_limit_mb=2048,
    cancellation_event=None,
):
    """Convert a Gmsh .msh file to an Elmer mesh DB using opt-in external ElmerGrid 14 2."""
    if opt_in is not True:
        raise ValueError('ELMER_OPT_IN_REQUIRED')
    if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 600:
        raise ValueError('ELMER_TIMEOUT: integer seconds in [1,600] required.')
    if type(memory_limit_mb) is not int or not 256 <= memory_limit_mb <= 16384:
        raise ValueError('ELMER_MEMORY: integer MiB in [256,16384] required.')
    if cancellation_event is not None and cancellation_event.is_set():
        raise ValueError('ELMER_CANCELLED')

    src = Path(msh_path)
    if src.is_symlink() or not src.is_file() or src.suffix.lower() != '.msh':
        raise ValueError('ELMER_GRID_INPUT: a regular .msh file is required.')
    if src.stat().st_size <= 0 or src.stat().st_size > 256 * 1024**2:
        raise ValueError('ELMER_GRID_INPUT: .msh size out of bounds (1..256 MiB).')

    grid = probe_elmer_grid()
    if not grid['available']:
        return {
            'contract': 'spike/elmer-grid-conversion/v1',
            'status': 'unsupported',
            'model_status': 'unsupported',
            'production_qualified': False,
            'reason': 'ELMER_GRID_UNAVAILABLE',
        }
    if (expected_executable_sha256
            and (not isinstance(expected_executable_sha256, str)
                 or not re.fullmatch('[0-9a-f]{64}', expected_executable_sha256)
                 or expected_executable_sha256 != grid['executable_sha256'])):
        raise ValueError('ELMER_RUNTIME_IDENTITY: ElmerGrid SHA256 mismatch.')
    if not expected_executable_sha256:
        raise ValueError('ELMER_RUNTIME_IDENTITY: review and pin the detected ElmerGrid SHA256.')

    dest = Path(out_dir).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    src_resolved = src.resolve()
    src_sha256 = hashlib.sha256(src_resolved.read_bytes()).hexdigest()

    if probe_elmer_grid() != grid:
        raise ValueError('ELMER_RUNTIME_IDENTITY: ElmerGrid changed before invocation.')

    process = run_adapter_process(
        [grid['executable'], '14', '2', str(src_resolved), '-out', str(dest)],
        cwd=dest,
        timeout_s=timeout_seconds,
        memory_limit_mb=memory_limit_mb,
        single_thread=True,
        output_limit_bytes=256 * 1024**2,
        stream_limit_bytes=2 * 1024**2,
        directory_limit_bytes=512 * 1024**2,
        cancellation_event=cancellation_event,
    )
    if process['return_code'] != 0:
        detail = process['stderr'] or process['stdout']
        raise ValueError(f"ELMER_GRID_FAILED: exit {process['return_code']}: {detail[-2000:]}")

    required_files = ('mesh.header', 'mesh.nodes', 'mesh.elements', 'mesh.boundary')
    files_sha256 = {}
    for fname in required_files:
        fpath = dest / fname
        if fpath.is_symlink() or not fpath.is_file():
            raise ValueError(f'ELMER_GRID_OUTPUT: missing required Elmer mesh file {fname!r}.')
        files_sha256[fname] = hashlib.sha256(fpath.read_bytes()).hexdigest()

    header_lines = (dest / 'mesh.header').read_text(encoding='ascii', errors='replace').splitlines()
    node_count = element_count = boundary_count = 0
    if header_lines:
        parts = header_lines[0].split()
        if len(parts) >= 3:
            node_count, element_count, boundary_count = int(parts[0]), int(parts[1]), int(parts[2])

    return {
        'contract': 'spike/elmer-grid-conversion/v1',
        'status': 'experimental',
        'model_status': 'experimental',
        'production_qualified': False,
        'source_msh': str(src_resolved),
        'source_msh_sha256': src_sha256,
        'output_dir': str(dest),
        'node_count': node_count,
        'element_count': element_count,
        'boundary_count': boundary_count,
        'mesh_header': '\n'.join(header_lines),
        'files_sha256': files_sha256,
        'provenance': {
            **grid,
            'process': process,
            'native_executed': True,
            'independently_validated': False,
        },
    }


def probe_runtime():
    # Reuse existing registration/discovery; this performs no process probe.
    from ..external_engine_discovery import _elmer
    state = _elmer()
    executable = state.get('executable')
    if not executable:
        for candidate in elmer_runtime_candidates():
            if candidate.is_file() and not candidate.is_symlink():
                executable = str(candidate.resolve())
                break
    if not executable:
        return {'available': False, 'status': 'runtime_unavailable', 'solver_id': 'external.elmer'}
    path = Path(executable)
    if path.name.lower() not in ('elmersolver', 'elmersolver.exe') or not path.is_file():
        return {'available': False, 'status': 'runtime_unavailable', 'solver_id': 'external.elmer'}
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    return {'available': True, 'status': 'detected_not_validated', 'executable': str(path.resolve()),
            'executable_sha256': digest, 'solver_id': 'external.elmer'}


def run_elmer_thermal(request, *, opt_in=False, expected_executable_sha256='',
                      timeout_seconds=60, cancellation_event=None):
    """Run only the admitted request, never caller-supplied SIF/files/argv.

    Expected executable hash is an explicit caller-reviewed runtime binding,
    not a signature, trust certification, or physics qualification.
    """
    if opt_in is not True:
        raise ValueError('ELMER_OPT_IN_REQUIRED')
    if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 120:
        raise ValueError('ELMER_TIMEOUT: integer seconds in [1,120] required.')
    if cancellation_event is not None and cancellation_event.is_set():
        raise ValueError('ELMER_CANCELLED')
    request = copy.deepcopy(request)
    compiled = compile_case(request)
    runtime = probe_runtime()
    if not runtime['available']:
        return {'contract': 'spike/elmer-thermal-execution/v1', 'status': 'unsupported',
                'model_status': 'unsupported', 'production_qualified': False,
                'reason': 'ELMER_RUNTIME_UNAVAILABLE', 'request_sha256': compiled['request_sha256']}
    if (not isinstance(expected_executable_sha256, str)
            or not re.fullmatch('[0-9a-f]{64}', expected_executable_sha256)
            or expected_executable_sha256 != runtime['executable_sha256']):
        raise ValueError('ELMER_RUNTIME_IDENTITY: review and pin the detected executable SHA256.')
    with temporary_job_dir(prefix='spike-elmer-') as root:
        for name, content in compiled['files'].items():
            (root/name).write_text(content, encoding='ascii', newline='\n')
        # Recheck immediately before fixed invocation; no environment-supplied SIF.
        if probe_runtime() != runtime:
            raise ValueError('ELMER_RUNTIME_IDENTITY: runtime changed before invocation.')
        process = run_adapter_process([runtime['executable'], 'case.sif'], cwd=root,
            timeout_s=timeout_seconds, memory_limit_mb=1024, single_thread=True, output_limit_bytes=32*1024**2,
            stream_limit_bytes=1024**2, directory_limit_bytes=32*1024**2,
            cancellation_event=cancellation_event)
        if process['return_code'] != 0:
            detail = process['stderr'] or process['stdout']
            raise ValueError(f"ELMER_PROCESS_FAILED: exit {process['return_code']}: {detail[-2000:]}")
        if cancellation_event is not None and cancellation_event.is_set():
            raise ValueError('ELMER_CANCELLED')
        for name, digest in compiled['files_sha256'].items():
            p = root/name
            if p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest() != digest:
                raise ValueError('ELMER_INPUT_CHANGED')
        outputs = list(root.glob('thermal*.vtu'))
        if len(outputs) != 1 or outputs[0].is_symlink() or outputs[0].stat().st_size > 16*1024**2:
            raise ValueError('ELMER_OUTPUT: one bounded regular VTU required.')
        provenance = {**runtime, 'case_files_sha256': compiled['files_sha256'],
                      'process': process, 'native_version': 'unreported; executable hash bound',
                      'native_executed': True, 'independently_validated': False}
        return normalize_result(request, outputs[0].read_bytes(), provenance)


def run_elmer_multiphysics(request, *, opt_in=False, expected_executable_sha256='',
                           timeout_seconds=300, memory_limit_mb=2048, cancellation_event=None):
    """Run an extended D:-staged Elmer multiphysics/thermal case with larger budgets."""
    if opt_in is not True:
        raise ValueError('ELMER_OPT_IN_REQUIRED')
    if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 1800:
        raise ValueError('ELMER_TIMEOUT: integer seconds in [1,1800] required.')
    if type(memory_limit_mb) is not int or not 256 <= memory_limit_mb <= 16384:
        raise ValueError('ELMER_MEMORY: integer MiB in [256,16384] required.')
    if cancellation_event is not None and cancellation_event.is_set():
        raise ValueError('ELMER_CANCELLED')
    compiled = compile_multiphysics_case(copy.deepcopy(request))
    runtime = probe_runtime()
    if not runtime['available']:
        return {'contract': 'spike/elmer-multiphysics-result/v1', 'status': 'unsupported',
                'model_status': 'unsupported', 'production_qualified': False,
                'reason': 'ELMER_RUNTIME_UNAVAILABLE', 'request_sha256': compiled['request_sha256']}
    if (not isinstance(expected_executable_sha256, str)
            or not re.fullmatch('[0-9a-f]{64}', expected_executable_sha256)
            or expected_executable_sha256 != runtime['executable_sha256']):
        raise ValueError('ELMER_RUNTIME_IDENTITY: review and pin the detected executable SHA256.')
    with temporary_job_dir(prefix='spike-elmer-mp-') as root:
        for name, content in compiled['files'].items():
            (root/name).write_text(content, encoding='ascii', newline='\n')
        if probe_runtime() != runtime:
            raise ValueError('ELMER_RUNTIME_IDENTITY: runtime changed before invocation.')
        process = run_adapter_process([runtime['executable'], 'case.sif'], cwd=root,
            timeout_s=timeout_seconds, memory_limit_mb=memory_limit_mb, single_thread=True,
            output_limit_bytes=256*1024**2, stream_limit_bytes=2*1024**2,
            directory_limit_bytes=512*1024**2, cancellation_event=cancellation_event)
        if process['return_code'] != 0:
            detail = process['stderr'] or process['stdout']
            raise ValueError(f"ELMER_PROCESS_FAILED: exit {process['return_code']}: {detail[-2000:]}")
        for name, digest in compiled['files_sha256'].items():
            p = root/name
            if p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest() != digest:
                raise ValueError('ELMER_INPUT_CHANGED')
        outputs = sorted(root.glob('*.vtu'))
        is_multi_vtu = compiled['physics'] in ('transient_thermal', 'modal', 'navier_stokes_cht')
        if not outputs or (not is_multi_vtu and len(outputs) != 1):
            raise ValueError('ELMER_OUTPUT: expected bounded regular VTU output(s).')
        primary_vtu = outputs[-1] if compiled['physics'] in ('transient_thermal', 'navier_stokes_cht') else outputs[0]
        if primary_vtu.is_symlink() or primary_vtu.stat().st_size > 256*1024**2:
            raise ValueError('ELMER_OUTPUT: one bounded regular VTU required.')
        from extension_sdk.python.spike_extension_sdk import write_bulk_artifact
        retained_dir = (spike_scratch_root() / 'artifacts' / ('elmer-' + compiled['request_sha256'][:16])).resolve()
        vtu_bytes = primary_vtu.read_bytes()
        expected_fields = _expected_fields_for_physics(compiled['physics'])
        mesh_data = request['mesh']
        xyz = mesh_data['vertices']
        if mesh_data.get('units', 'm') == 'mm':
            xyz = [[float(c) * 1e-3 for c in p] for p in xyz]
        decoded = read_multiphysics_vtu(
            vtu_bytes,
            expected_xyz=xyz,
            expected_cells=mesh_data['cells'],
            expected_fields=expected_fields,
        )
        bulk_vtu = write_bulk_artifact(
            retained_dir,
            primary_vtu.name,
            vtu_bytes,
            fmt='vtu',
            counts={'vertices': len(compiled['node_map']), 'cells': len(compiled['cell_map'])},
            summary={'physics': compiled['physics'], 'units': compiled['units'], 'present_fields': decoded['present_fields']},
            solved=True,
        )
        result = {
            'contract': 'spike/elmer-multiphysics-result/v1',
            'status': 'experimental',
            'model_status': 'experimental',
            'production_qualified': False,
            'physics': compiled['physics'],
            'element_order': compiled.get('element_order', 1),
            'vtu_count': len(outputs),
            'present_fields': decoded['present_fields'],
            'field_summary': decoded['field_summary'],
            'bulk_artifact': bulk_vtu,
            'provenance': {
                **runtime,
                'case_files_sha256': compiled['files_sha256'],
                'process': process,
                'request_sha256': compiled['request_sha256'],
                'mesh_sha256': compiled['mesh_sha256'],
                'native_executed': True,
                'independently_validated': False,
            },
        }
        if compiled['physics'] == 'modal':
            result['eigenfrequencies_hz'] = parse_elmer_eigenfrequencies_hz(process.get('stdout', ''))
        if compiled['physics'] == 'transient_thermal':
            scalars_path = root / 'transient_scalars.dat'
            result['timestep_count'] = len(outputs)
            if scalars_path.is_file() and not scalars_path.is_symlink():
                result['scalars_series'] = parse_elmer_save_scalars(
                    scalars_path.read_text(encoding='ascii', errors='replace')
                )
        return result
