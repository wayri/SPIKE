# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
import copy
import hashlib
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from python.spike_core import gmsh_occ_runtime as runtime
from tests.python.test_gmsh_occ_mesher import request


class OccFixedLaunchTests(unittest.TestCase):
    def test_fixed_launch_skips_site_processing_and_keeps_single_process_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            case = Path(directory)/'case'

            def process(argv, **options):
                self.assertEqual(argv[1:], ['-I', '-B', '-S', '-'])
                self.assertEqual(options['windows_active_process_limit'], 1)
                self.assertIn('sys.path.extend(', options['stdin_payload'].decode())
                self.assertNotIn('site.addsitedir', options['stdin_payload'].decode())
                digest = hashlib.sha256((case/'request.json').read_bytes()).hexdigest()
                (case/'result.json').write_text(json.dumps({'request_sha256': digest, 'runtime_provenance': {}}))
                (case/'environment.json').write_text(json.dumps({'status': 'passed', 'isolated': True, 'site_disabled': True}))
                return {'return_code': 0, 'stdout': '', 'stderr': ''}

            with patch.object(runtime, 'verify_installation', return_value={}), \
                    patch.object(runtime, 'run_adapter_process', side_effect=process):
                runtime.run_occ_case(request(), case)
            evidence = json.loads((case/'process.json').read_text())
            self.assertEqual(len(evidence['worker_interpreter_sha256']), 64)

    def test_missing_trusted_interpreter_never_creates_case(self):
        with tempfile.TemporaryDirectory() as directory:
            case = Path(directory)/'case'
            with patch.object(runtime, 'verify_installation', return_value={}), \
                    patch.object(runtime.sys, 'executable', str(Path(directory)/'absent.exe')), \
                    patch.object(runtime.sys, 'prefix', runtime.sys.base_prefix), \
                    patch.object(runtime, 'run_adapter_process') as process:
                with self.assertRaisesRegex(ValueError, 'trusted interpreter'):
                    runtime.run_occ_case(request(), case)
                process.assert_not_called()
                self.assertFalse(case.exists())


@unittest.skipUnless(sys.platform == 'win32' and sys.version_info[:2] >= (3, 11) and importlib.util.find_spec("shapely"), "Local OCC adapter targets Windows CPython >= 3.11 with Shapely")
class OccRuntimeTests(unittest.TestCase):
    def test_venv_launch_uses_base_without_relaxing_process_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            base = root/'python.exe'
            base.write_bytes(b'fixture')
            packages = root/'packages'
            packages.mkdir()
            with patch.object(runtime.sys, 'prefix', str(root/'venv')), \
                    patch.object(runtime.sys, 'base_prefix', str(root)), \
                    patch.object(runtime.sys, '_base_executable', str(base)), \
                    patch.object(runtime.sysconfig, 'get_path', return_value=str(packages)):
                executable, paths = runtime._worker_interpreter()
            self.assertEqual(executable, base.resolve())
            self.assertEqual(paths, [str(packages.resolve())])

    def test_tampered_installation_never_launches(self):
        with tempfile.TemporaryDirectory() as directory:
            fake = Path(directory)/'vendor.py'
            fake.write_text('not the admitted artifact')
            with patch.object(runtime, 'ARTIFACTS', {fake:'0'*64}), patch.object(runtime, 'run_adapter_process') as run:
                with self.assertRaisesRegex(ValueError, 'GMSH_HASH'):
                    runtime.run_occ_case(request(), Path(directory)/'case')
                run.assert_not_called()
                self.assertFalse((Path(directory)/'case').exists())

    def test_bad_input_and_budgets_never_launch(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(runtime, 'verify_installation', return_value={}), patch.object(runtime, 'run_adapter_process') as run:
            value = request()
            value['script'] = 'untrusted'
            with self.assertRaises(ValueError):
                runtime.run_occ_case(value, Path(directory)/'case')
            for options in ({'timeout_s':True}, {'timeout_s':0}, {'memory_limit_mb':1}):
                with self.assertRaises(ValueError):
                    runtime.run_occ_case(request(), Path(directory)/'case', **options)
            run.assert_not_called()

    def test_existing_case_not_overwritten(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(runtime, 'verify_installation', return_value={}), patch.object(runtime, 'run_adapter_process') as run:
            with self.assertRaises(FileExistsError):
                runtime.run_occ_case(request(), directory)
            run.assert_not_called()

    def test_duplicate_json_rejected(self):
        with self.assertRaises(ValueError):
            runtime._unique([('solids', []), ('solids', [])])

    def test_gmsh5_manifest_is_default_over_legacy_415_even_on_python_312(self):
        if sys.platform != 'win32':
            self.skipTest('Windows runtime selection test')
        with tempfile.TemporaryDirectory() as directory:
            sdk = Path(directory) / 'gmsh-5.0.0-Windows64-sdk' / 'lib'
            sdk.mkdir(parents=True)
            api = sdk / 'gmsh.py'
            dll = sdk / 'gmsh-5.0.dll'
            api.write_text('GMSH_API_VERSION = "5.0.0"\n', encoding='utf-8')
            dll.write_bytes(b'MZ-gmsh-5.0-test')
            pins = dict(runtime.KNOWN_GMSH_PINS)
            pins['5.0.0'] = {
                'api': runtime._sha(api),
                'dll': runtime._sha(dll),
            }
            manifest = Path(directory) / 'gmsh5-manifest.json'
            manifest.write_text(json.dumps({
                'contract': 'spike/gmsh-runtime-manifest/v1',
                'version': '5.0.0',
                'api_path': str(api),
                'api_sha256': pins['5.0.0']['api'],
                'dll_path': str(dll),
                'dll_sha256': pins['5.0.0']['dll'],
                'redistribution_approved': True,  # Must stay False in verify_installation().
            }), encoding='utf-8')
            with patch.object(runtime, 'KNOWN_GMSH_PINS', pins), \
                 patch.object(runtime, 'registered_engine_record', return_value={}), \
                 patch.object(runtime, 'gmsh_runtime_candidates', return_value=[{'source': 'msys64_legacy', 'path': 'C:/msys64/ucrt64'}]), \
                 patch.object(runtime.sys, 'version_info', (3, 12, 9)), \
                 patch.dict(os.environ, {'SPIKE_GMSH5_MANIFEST': str(manifest)}, clear=False):
                info = runtime.verify_installation()
            self.assertEqual(info['version'], '5.0.0')
            self.assertEqual(info['default_version'], '5.0.0')
            self.assertEqual(info['source'], 'env:SPIKE_GMSH5_MANIFEST')
            self.assertFalse(info['redistribution_approved'])

    def test_gmsh5_tampered_manifest_fails_closed_without_415_fallback(self):
        if sys.platform != 'win32':
            self.skipTest('Windows runtime selection test')
        with tempfile.TemporaryDirectory() as directory:
            sdk = Path(directory) / 'lib'
            sdk.mkdir(parents=True)
            api = sdk / 'gmsh.py'
            dll = sdk / 'gmsh-5.0.dll'
            api.write_text('GMSH_API_VERSION = "5.0.0"\n', encoding='utf-8')
            dll.write_bytes(b'tampered-dll')
            manifest = Path(directory) / 'gmsh5-manifest.json'
            manifest.write_text(json.dumps({
                'contract': 'spike/gmsh-runtime-manifest/v1',
                'version': '5.0.0',
                'api_path': str(api),
                'api_sha256': runtime.KNOWN_GMSH_PINS['5.0.0']['api'],
                'dll_path': str(dll),
                'dll_sha256': runtime.KNOWN_GMSH_PINS['5.0.0']['dll'],
                'redistribution_approved': False,
            }), encoding='utf-8')
            with patch.dict(os.environ, {'SPIKE_GMSH5_MANIFEST': str(manifest)}, clear=False), \
                 patch.object(runtime, 'registered_engine_record', return_value={}):
                with self.assertRaisesRegex(ValueError, 'GMSH_HASH'):
                    runtime.resolve_gmsh_artifacts()

    def test_legacy_415_fallback_only_when_gmsh5_absent(self):
        if sys.platform != 'win32':
            self.skipTest('Windows runtime selection test')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            legacy = root / 'legacy-415'
            (legacy / 'lib').mkdir(parents=True)
            (legacy / 'bin').mkdir(parents=True)
            api = legacy / 'lib' / 'gmsh.py'
            dll = legacy / 'bin' / 'libgmsh.dll'
            api.write_text('GMSH_API_VERSION = "4.15.2"\n', encoding='utf-8')
            dll.write_bytes(b'legacy-415-dll')
            pins = dict(runtime.KNOWN_GMSH_PINS)
            pins['4.15.2'] = {'api': runtime._sha(api), 'dll': runtime._sha(dll)}
            with patch.dict(os.environ, {'SPIKE_GMSH5_MANIFEST': ''}, clear=False), \
                 patch.object(runtime, 'app_root', return_value=root / 'empty-repo'), \
                 patch.object(runtime, 'registered_engine_record', return_value={}), \
                 patch.object(runtime, 'KNOWN_GMSH_PINS', pins), \
                 patch.object(runtime, 'gmsh_runtime_candidates', return_value=[{'source': 'msys64_legacy', 'path': str(legacy)}]):
                resolved = runtime.resolve_gmsh_artifacts()
            self.assertEqual(resolved['version'], '4.15.2')
            self.assertEqual(resolved['source'], 'msys64_legacy')


if __name__ == '__main__':
    unittest.main()
