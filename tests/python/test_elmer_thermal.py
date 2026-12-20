# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
"""Analytical fixtures are not native Elmer execution evidence."""
import copy
import itertools
import threading
import unittest
from unittest.mock import patch

import numpy as np

from python.spike_core.elmer.thermal_case import compile_case, compile_multiphysics_case, admit
from python.spike_core.elmer.thermal_result import normalize_result
from python.spike_core.elmer.thermal_runtime import probe_runtime, run_elmer_multiphysics, run_elmer_thermal
from python.spike_core.internal_meshing_engine import run_internal_meshing
from python.spike_core.assembly_tetra_thermal import run_assembly_tetra_thermal
from tests.python.test_assembly_tetra_thermal import cube, request, boundary, faces_at


def problem(mesh=None):
    raw = request(mesh)
    raw['materials'][0]['thermal_conductivity_w_mk'] = 1.
    raw['boundaries'] = boundary(faces_at(raw['mesh'], 0), 'temperature', temperature_k=300.) + boundary(faces_at(raw['mesh'], 1), 'temperature', temperature_k=310.)
    return raw


def vtu(raw, temperatures=None):
    mesh = raw['mesh']; data = admit(raw)
    def array(name, values, components=1):
        return f'<DataArray Name="{name}" format="ascii" NumberOfComponents="{components}">'+' '.join(map(str, values))+'</DataArray>'
    n, m = len(mesh['vertices']), len(mesh['cells'])
    points = array('Points', data['xyz'].ravel(), 3)
    temperatures = temperatures if temperatures is not None else 300+10*data['xyz'][:, 0]
    cells = array('connectivity', [i for c in mesh['cells'] for i in c['vertices']])+array('offsets', range(4,4*m+1,4))+array('types',[10]*m)
    return (f'<VTKFile><UnstructuredGrid><Piece NumberOfPoints="{n}" NumberOfCells="{m}"><Points>{points}</Points><Cells>{cells}</Cells><PointData>'+array('temperature',temperatures)+'</PointData></Piece></UnstructuredGrid></VTKFile>').encode()


class ElmerThermalTests(unittest.TestCase):
    def test_owned_fixture_translation_and_result_units(self):
        raw = problem(cube(2)); before = copy.deepcopy(raw)
        case = compile_case(raw)
        self.assertEqual(raw, before)
        self.assertEqual(set(case['files']), {'case.sif','mesh.header','mesh.nodes','mesh.elements','mesh.boundary'})
        result = normalize_result(raw, vtu(raw), {'native_executed':False})
        self.assertFalse(result['provenance']['native_executed'])
        self.check_oracle(raw, result)

    def check_oracle(self, raw, result):
        x = np.array(raw['mesh']['vertices'])[:,0]
        np.testing.assert_allclose(result['node_temperatures_k'],300+10*x,atol=1e-7,rtol=0)
        np.testing.assert_allclose([c['heat_flux_w_m2'] for c in result['cell_heat_flux_w_m2']],np.tile([-10.,0.,0.],(len(raw['mesh']['cells']),1)),atol=1e-6,rtol=0)
        reactions = {int(i): v for i,v in result['reactions_w'].items()}
        self.assertAlmostEqual(sum(v for i,v in reactions.items() if x[i]==0),-10.,places=6)
        self.assertAlmostEqual(sum(v for i,v in reactions.items() if x[i]==1),10.,places=6)
        self.assertLess(abs(sum(reactions.values())),1e-6)

    def test_internal_mesher_internal_solver_refinement_actual(self):
        for n in (1,2,3):
            with self.subTest(n=n):
                generated = run_internal_meshing({'contract':'spike/internal-mesh-request/v1','operation':'generate','parameters':{'points':[list(p) for p in itertools.product([i/n for i in range(n+1)],repeat=3)],'units':'m','material_id':'k','source_object_id':'solid','optimize':False}})
                raw = problem(generated['candidate']['mesh'])
                self.check_oracle(raw,run_assembly_tetra_thermal(raw))
                compile_case(raw)  # translation only, not a native Elmer solve

    def test_unsupported_inputs(self):
        for mutate in (lambda r:r['materials'][0].update(thermal_conductivity_w_mk=0),
                       lambda r:r.update(mode='transient'),lambda r:r.update(boundaries=[]),
                       lambda r:r['mesh'].update(units='inch'),
                       lambda r:r['mesh']['vertices'][0].__setitem__(0,float('nan'))):
            r=problem(); mutate(r)
            with self.assertRaises(ValueError): compile_case(r)

    def test_result_corruption_and_residual(self):
        raw=problem(cube(2)); payload=vtu(raw)
        for bad in (payload.replace(b'format="ascii"',b'format="binary"'), b'<!DOCTYPE x>'+payload,
                    payload.replace(b'Name="temperature"',b'Name="pressure"')):
            with self.assertRaises(ValueError): normalize_result(raw,bad,{})
        temperatures=300+10*np.array(raw['mesh']['vertices'])[:,0]
        temperatures[13]+=1
        with self.assertRaisesRegex(ValueError,'residual'): normalize_result(raw,vtu(raw,temperatures),{})

    def test_bulk_binary_vtu_and_rejection(self):
        import xml.etree.ElementTree as ET
        raw = problem(cube(2))
        sif = compile_case(raw)["files"]["case.sif"]
        self.assertIn("Save Bulk Only = Logical True", sif)
        self.assertIn("Binary Output = Logical True", sif)
        tree = ET.fromstring(vtu(raw))
        tree.attrib.update(byte_order="LittleEndian", type="UnstructuredGrid")
        data = bytearray()
        for array in tree.iter("DataArray"):
            integer = array.get("Name") in ("types", "offsets", "connectivity")
            block = np.fromstring(array.text, dtype="<i4" if integer else "<f8", sep=" ").tobytes()
            array.text = None
            array.attrib.update(offset=str(len(data)), format="appended", type="Int32" if integer else "Float64")
            data.extend(len(block).to_bytes(4, "little") + block)
        marker = b'<AppendedData encoding="raw">\n_'
        content = ET.tostring(tree).replace(b"</VTKFile>", b"<!-- metadata -->" + marker +
                                            data + b"\n</AppendedData></VTKFile>")
        self.check_oracle(raw, normalize_result(raw, content, {"native_executed": False}))
        for bad in (content[:-18], content.replace(marker, marker + b"x"),
                    content.replace(b'offset="0"', b'offset="10"'),
                    content.replace(b'Float64', b'Float32'), content.replace(b'LittleEndian', b'BigEndian'),
                    b"<!DOCTYPE x>" + content, content.replace(b"</AppendedData>", b"x</AppendedData>")):
            with self.assertRaises(ValueError):
                normalize_result(raw, bad, {})

    def test_mm_conversion_and_bad_topology(self):
        raw=problem(cube(2))
        raw['mesh']['vertices']=[[1000*x for x in p] for p in raw['mesh']['vertices']]
        raw['mesh']['units']='mm'
        result=normalize_result(raw,vtu(raw),{'native_executed':False})
        self.assertAlmostEqual(max(result['node_temperatures_k']),310.)
        np.testing.assert_allclose(result['cell_heat_flux_w_m2'][0]['heat_flux_w_m2'],[-10,0,0],atol=1e-6)
        with self.assertRaisesRegex(ValueError,'linear tetrahedra'):
            normalize_result(raw,vtu(raw).replace(b'>10 10',b'>5 10'),{})

    def test_opt_in_cancel_and_missing_runtime_never_launch(self):
        with patch('python.spike_core.elmer.thermal_runtime.run_adapter_process') as launch:
            with self.assertRaisesRegex(ValueError,'OPT_IN'): run_elmer_thermal(problem())
            cancel=threading.Event();cancel.set()
            with self.assertRaisesRegex(ValueError,'CANCELLED'): run_elmer_thermal(problem(),opt_in=True,cancellation_event=cancel)
            with patch('python.spike_core.elmer.thermal_runtime.probe_runtime',return_value={'available':False}):
                result=run_elmer_thermal(problem(),opt_in=True)
                self.assertEqual(result['status'],'unsupported')
            launch.assert_not_called()

    def test_runtime_digest_and_timeout_rejection(self):
        with patch('python.spike_core.elmer.thermal_runtime.probe_runtime',return_value={'available':True,'executable_sha256':'a'*64}):
            with self.assertRaisesRegex(ValueError,'IDENTITY'): run_elmer_thermal(problem(),opt_in=True)
        for timeout in (True,0,121,1.5):
            with self.assertRaisesRegex(ValueError,'TIMEOUT'): run_elmer_thermal(problem(),opt_in=True,timeout_seconds=timeout)

    def test_fixture_process_contract_and_cleanup_not_native(self):
        raw=problem(); directories=[]
        runtime={'available':True,'executable':'trusted/ElmerSolver.exe','executable_sha256':'a'*64}
        def fixture_process(command, **kwargs):
            self.assertEqual(command,['trusted/ElmerSolver.exe','case.sif'])
            self.assertEqual(kwargs['memory_limit_mb'],1024)
            self.assertTrue(kwargs['single_thread'])
            self.assertEqual(kwargs['directory_limit_bytes'],32*1024**2)
            root=kwargs['cwd'];directories.append(root)
            (root/'thermal0001.vtu').write_bytes(vtu(raw))
            return {'return_code':0,'stdout':'fixture only','stderr':''}
        prefix='python.spike_core.elmer.thermal_runtime.'
        with patch(prefix+'probe_runtime',return_value=runtime), patch(prefix+'run_adapter_process',side_effect=fixture_process):
            result=run_elmer_thermal(raw,opt_in=True,expected_executable_sha256='a'*64)
            self.check_oracle(raw,result)
        self.assertTrue(all(not p.exists() for p in directories))
        with patch(prefix+'probe_runtime',return_value=runtime), patch(prefix+'run_adapter_process',side_effect=RuntimeError('bounded failure')):
            with self.assertRaisesRegex(RuntimeError,'bounded failure'):
                run_elmer_thermal(raw,opt_in=True,expected_executable_sha256='a'*64)

    def test_multiphysics_volumetric_heat_source_emits_density_and_specific_power(self):
        mesh = cube(2)
        bcs = (
            boundary(faces_at(mesh, 0), 'temperature', temperature_k=300.0)
            + boundary(faces_at(mesh, 1), 'temperature', temperature_k=300.0)
        )
        req_default = {
            'physics': 'thermal',
            'mesh': mesh,
            'materials': [{'id': 'k', 'thermal_conductivity_w_mk': 1.0}],
            'heat_sources_w_m3': {'k': 100.0},
            'boundaries': bcs,
        }
        sif_default = compile_multiphysics_case(req_default)['files']['case.sif']
        self.assertIn('Density = 1\n', sif_default)
        self.assertIn('Heat Source = 100\n', sif_default)

        req_rho = copy.deepcopy(req_default)
        req_rho['materials'][0]['density_kg_m3'] = 2500.0
        sif_rho = compile_multiphysics_case(req_rho)['files']['case.sif']
        self.assertIn('Density = 2500\n', sif_rho)
        self.assertEqual(sif_rho.count('Density = '), 1)
        self.assertIn(f'Heat Source = {(100.0 / 2500.0):.17g}\n', sif_rho)

        req_te = copy.deepcopy(req_rho)
        req_te['physics'] = 'thermoelastic'
        req_te['materials'][0].update({
            'youngs_modulus_pa': 7.0e10,
            'poissons_ratio': 0.33,
            'cte_1_per_k': 2.3e-5,
            'reference_temperature_k': 300.0,
        })
        req_te['boundaries'] = [
            {'vertices': b['vertices'], 'type': 'thermoelastic_bc', 'temperature_k': 300.0, 'value_m': [0.0, 0.0, 0.0]}
            for b in bcs
        ]
        sif_te = compile_multiphysics_case(req_te)['files']['case.sif']
        self.assertIn('Density = 2500\n', sif_te)
        self.assertEqual(sif_te.count('Density = '), 1)
        self.assertIn(f'Heat Source = {(100.0 / 2500.0):.17g}\n', sif_te)

    def test_live_elmer_volumetric_heat_source_matches_exact_poisson_and_ekips(self):
        rt = probe_runtime()
        if not rt.get('available'):
            self.skipTest('Native ElmerSolver not installed on this host.')
        mesh = cube(4)
        bcs = (
            boundary(faces_at(mesh, 0), 'temperature', temperature_k=300.0)
            + boundary(faces_at(mesh, 1), 'temperature', temperature_k=300.0)
        )
        ekips_req = {
            'contract': 'spike/assembly-tetra-thermal-request/v1',
            'mode': 'steady_state',
            'mesh': mesh,
            'materials': [{'id': 'k', 'thermal_conductivity_w_mk': 1.0}],
            'heat_sources_w_m3': {c['id']: 100.0 for c in mesh['cells']},
            'boundaries': bcs,
        }
        ekips_res = run_assembly_tetra_thermal(ekips_req)
        ekips_t = np.asarray(ekips_res['node_temperatures_k'], dtype=float)
        self.assertAlmostEqual(float(np.max(ekips_t)), 312.5, delta=0.15)

        for physics, rho in (('thermal', None), ('thermal', 2500.0), ('thermoelastic', 2500.0)):
            with self.subTest(physics=physics, density_kg_m3=rho):
                mat = {'id': 'k', 'thermal_conductivity_w_mk': 1.0}
                if rho is not None:
                    mat['density_kg_m3'] = rho
                if physics == 'thermoelastic':
                    mat.update({
                        'youngs_modulus_pa': 7.0e10,
                        'poissons_ratio': 0.33,
                        'cte_1_per_k': 2.3e-5,
                        'reference_temperature_k': 300.0,
                    })
                    case_bcs = [
                        {'vertices': b['vertices'], 'type': 'thermoelastic_bc', 'temperature_k': 300.0, 'value_m': [0.0, 0.0, 0.0]}
                        for b in bcs
                    ]
                else:
                    case_bcs = bcs
                elmer_req = {
                    'physics': physics,
                    'mesh': mesh,
                    'materials': [mat],
                    'heat_sources_w_m3': {'k': 100.0},
                    'boundaries': case_bcs,
                }
                out = run_elmer_multiphysics(
                    elmer_req,
                    opt_in=True,
                    expected_executable_sha256=rt['executable_sha256'],
                )
                t_max = float(out['field_summary']['temperature_k']['max'])
                self.assertAlmostEqual(t_max, float(np.max(ekips_t)), delta=1e-4)
                self.assertAlmostEqual(t_max, 312.5, delta=0.15)


if __name__ == '__main__':
    unittest.main()
