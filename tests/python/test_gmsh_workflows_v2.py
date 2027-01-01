# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
"""Tests for Gmsh 5.0.0 v2 profiles, P2 TET10, quality diagnostics, and multi-solid STEP meshing."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

from extensions.gmsh_suite.extension import execute_v2
from extensions.gmsh_suite.profile_v2 import (
    ALGORITHM_3D_MAP,
    build_gmsh5_options,
    normalize_msh_version,
)
from python.spike_core.gmsh_occ_mesher import (
    OccMeshingError,
    build_occ_mesh,
    compute_tet_quality_metrics,
    mesh_step_cad,
    validate_request,
    validate_step_mesh_request,
)

GMSH5_ROOT = Path(r"D:\external-solvers\gmsh-5.0.0")
GMSH5_API = GMSH5_ROOT / "lib" / "gmsh.py"
GMSH5_DLL = GMSH5_ROOT / "lib" / "gmsh-5.0.dll"
GMSH5_T20_STEP = GMSH5_ROOT / "share" / "doc" / "gmsh" / "tutorials" / "t20_data.step"
HAS_LIVE_GMSH5 = sys.platform == "win32" and GMSH5_API.is_file() and GMSH5_DLL.is_file()


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _write_gmsh5_manifest(directory: Path) -> Path:
    manifest_path = directory / "gmsh5-manifest.json"
    manifest_path.write_text(
        json.dumps({
            "contract": "spike/gmsh-runtime-manifest/v1",
            "version": "5.0.0",
            "api_path": str(GMSH5_API),
            "api_sha256": _sha256(GMSH5_API),
            "dll_path": str(GMSH5_DLL),
            "dll_sha256": _sha256(GMSH5_DLL),
            "redistribution_approved": False,
        }),
        encoding="utf-8",
    )
    return manifest_path


def _load_gmsh5():
    import ctypes.util
    with os.add_dll_directory(str(GMSH5_DLL.parent)):
        prev_find = ctypes.util.find_library
        try:
            ctypes.util.find_library = (
                lambda name: str(GMSH5_DLL) if name and name.startswith("gmsh") else prev_find(name)
            )
            spec = importlib.util.spec_from_file_location("gmsh_live_test", GMSH5_API)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
        finally:
            ctypes.util.find_library = prev_find


def _generate_multisolid_step(step_path: Path) -> float:
    """Create a 2-solid conformal base-plate + heatsink block STEP file in meters."""
    gmsh = _load_gmsh5()
    gmsh.initialize(["gmsh", "-nopopup"], readConfigFiles=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.option.setString("Geometry.OCCTargetUnit", "M")
        occ = gmsh.model.occ
        base = occ.addBox(0.0, 0.0, 0.0, 0.04, 0.04, 0.005)
        heatsink = occ.addBox(0.01, 0.01, 0.005, 0.02, 0.02, 0.015)
        occ.synchronize()
        total_vol = occ.getMass(3, base) + occ.getMass(3, heatsink)
        gmsh.write(str(step_path))
        return float(total_vol)
    finally:
        gmsh.finalize()


class TestProfileV2Options(unittest.TestCase):
    def test_algorithm_and_msh_version_mapping(self):
        for algo, code in (("delaunay", 1), ("hxt", 10), ("pdel3d", 11), ("rtree3d", 9)):
            opts = build_gmsh5_options(
                algorithm_3d=algo,
                element_order=2,
                h_min_m=1e-3,
                h_max_m=1e-2,
                threads=4,
                msh_version=4.2,
                binary=False,
                mesh_size_from_curvature=20,
            )
            self.assertEqual(opts["Mesh.Algorithm3D"], code)
            self.assertEqual(opts["Mesh.ElementOrder"], 2)
            self.assertEqual(opts["Mesh.MshFileVersion"], 4.2)
            self.assertEqual(opts["Mesh.Binary"], 0)
            self.assertEqual(opts["Mesh.MeshSizeFromCurvature"], 20)
            self.assertEqual(ALGORITHM_3D_MAP[algo], code)

    def test_msh_version_normalization_and_validation(self):
        self.assertEqual(normalize_msh_version("2.2"), 2.2)
        self.assertEqual(normalize_msh_version(4.1), 4.1)
        self.assertEqual(normalize_msh_version("4.2"), 4.2)
        for bad in (1.0, 3.0, "5.0", True, "invalid"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                normalize_msh_version(bad)

    def test_invalid_option_inputs_rejected(self):
        with self.assertRaises(ValueError):
            build_gmsh5_options(algorithm_3d="unknown_algo", msh_version=4.2)
        with self.assertRaises(ValueError):
            build_gmsh5_options(algorithm_3d="pdel3d", element_order=3, msh_version=4.2)
        with self.assertRaises(ValueError):
            build_gmsh5_options(algorithm_3d="pdel3d", h_min_m=0.02, h_max_m=0.01, msh_version=4.2)
        with self.assertRaises(ValueError):
            build_gmsh5_options(algorithm_3d="pdel3d", threads=0, msh_version=4.2)


class TestAnalyticalMeshQualityMetrics(unittest.TestCase):
    def test_regular_tetrahedron_exact_metrics(self):
        # Regular tetrahedron of edge length sqrt(2) inscribed in unit cube.
        # Vertices chosen so signed determinant (p1-p0).((p2-p0)x(p3-p0)) > 0.
        points = [
            [0.0, 0.0, 0.0],
            [1.0, 1.0, 0.0],
            [0.0, 1.0, 1.0],
            [1.0, 0.0, 1.0],
        ]
        # Exact volume = 1/3 m^3; det = 2.0 > 0.
        metrics = compute_tet_quality_metrics(
            points, [[0, 1, 2, 3]], cad_volume_m3=1.0 / 3.0, element_order=1
        )
        self.assertEqual(metrics["num_nodes"], 4)
        self.assertEqual(metrics["num_tets"], 1)
        self.assertEqual(metrics["element_order"], 1)
        self.assertEqual(metrics["num_inverted"], 0)
        self.assertAlmostEqual(metrics["minimum_mean_ratio_quality"], 1.0, places=9)
        self.assertAlmostEqual(metrics["mean_ratio_p05"], 1.0, places=9)
        self.assertAlmostEqual(metrics["aspect_ratio_max"], 1.0, places=9)
        expected_deg = math.degrees(math.acos(1.0 / 3.0))
        self.assertAlmostEqual(metrics["min_dihedral_deg"], expected_deg, places=6)
        self.assertAlmostEqual(metrics["max_dihedral_deg"], expected_deg, places=6)
        self.assertAlmostEqual(metrics["mesh_volume_m3"], 1.0 / 3.0, places=9)
        self.assertAlmostEqual(metrics["volume_rel_error"], 0.0, places=9)

    def test_right_corner_tet_and_inverted_detection(self):
        points = [
            [0.0, 0.0, 0.0],
            [1.0, 0.0, 0.0],
            [0.0, 1.0, 0.0],
            [0.0, 0.0, 1.0],
        ]
        ok = compute_tet_quality_metrics(
            points, [[0, 1, 2, 3]], cad_volume_m3=1.0 / 6.0, element_order=2
        )
        self.assertEqual(ok["num_inverted"], 0)
        self.assertEqual(ok["element_order"], 2)
        self.assertAlmostEqual(ok["min_dihedral_deg"], math.degrees(math.acos(1.0 / math.sqrt(3.0))), places=6)
        self.assertAlmostEqual(ok["max_dihedral_deg"], 90.0, places=6)
        self.assertAlmostEqual(ok["volume_rel_error"], 0.0, places=9)

        inv = compute_tet_quality_metrics(
            points, [[0, 2, 1, 3]], cad_volume_m3=1.0 / 6.0, element_order=1
        )
        self.assertEqual(inv["num_inverted"], 1)
        self.assertAlmostEqual(inv["mesh_volume_m3"], 1.0 / 6.0, places=9)

    def test_percentile_and_aspect_ratio_over_mixed_tets(self):
        # One regular tet + one flat sliver tet.
        points = [
            [0.0, 0.0, 0.0], [1.0, 1.0, 0.0], [0.0, 1.0, 1.0], [1.0, 0.0, 1.0],
            [10.0, 0.0, 0.0], [11.0, 0.0, 0.0], [10.0, 1.0, 0.0], [10.0, 0.0, 0.05],
        ]
        metrics = compute_tet_quality_metrics(points, [[0, 1, 2, 3], [4, 5, 6, 7]])
        self.assertEqual(metrics["num_tets"], 2)
        self.assertLess(metrics["minimum_mean_ratio_quality"], 0.35)
        self.assertGreater(metrics["mean_ratio_p05"], metrics["minimum_mean_ratio_quality"])
        self.assertLess(metrics["mean_ratio_p05"], 0.5)
        self.assertGreater(metrics["aspect_ratio_max"], 5.0)


class TestStepAndMeshRequestValidation(unittest.TestCase):
    def test_step_request_rejects_invalid_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad_ext = Path(tmp) / "part.stl"
            bad_ext.write_bytes(b"solid x")
            with self.assertRaises(OccMeshingError):
                validate_step_mesh_request({"step_path": str(bad_ext)})

            step = Path(tmp) / "part.step"
            step.write_bytes(b"ISO-10303-21;")
            for patch_opts in (
                {"algorithm_3d": "bogus"},
                {"element_order": 3},
                {"msh_version": "3.5"},
                {"min_size_m": 0.05, "max_size_m": 0.01},
                {"boundary_layer": {"thickness_m": -0.001, "n_layers": 3, "ratio": 1.2}},
                {"boundary_layer": {"thickness_m": 0.001, "n_layers": 0, "ratio": 1.2}},
                {"boundary_layer": {"thickness_m": 0.001, "n_layers": 3, "ratio": 0.5}},
                {"refinement_boxes": [{"bounds_m": [1, 0, 0, 0, 1, 1]}]},
                {"unexpected_field": 123},
            ):
                with self.subTest(opts=patch_opts), self.assertRaises(OccMeshingError):
                    validate_step_mesh_request({"step_path": str(step), **patch_opts})

    @unittest.skipUnless(importlib.util.find_spec("shapely"), "Requires Shapely")
    def test_pcb_request_accepts_optional_v2_mesh_fields(self):
        req = {
            "contract": "spike/gmsh-occ-mesh/v1",
            "solids": [{
                "id": "board",
                "material_id": "fr4",
                "priority": 0,
                "shape": {
                    "kind": "polygon_prism",
                    "outer_mm": [[0, 0], [4, 0], [4, 3], [0, 3]],
                    "holes_mm": [],
                    "z_min_mm": 0,
                    "z_max_mm": 1,
                },
            }],
            "mesh": {
                "min_size_mm": 0.2,
                "max_size_mm": 1.0,
                "max_cells": 20000,
                "max_vertices": 20000,
                "algorithm_3d": "pdel3d",
                "element_order": 2,
                "msh_version": "4.2",
                "threads": 2,
                "binary": False,
            },
        }
        validate_request(req)


@unittest.skipUnless(HAS_LIVE_GMSH5, "Requires live Gmsh 5.0.0 at D:\\external-solvers\\gmsh-5.0.0")
class TestLiveGmsh5Workflows(unittest.TestCase):
    def setUp(self):
        base = Path(os.environ.get("TEMP", r"D:\CodexTemp"))
        base.mkdir(parents=True, exist_ok=True)
        self.tmpdir = Path(tempfile.mkdtemp(prefix="spike-gmsh5-v2-", dir=base))
        self.manifest = _write_gmsh5_manifest(self.tmpdir)

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_live_multisolid_step_p2_tet10_pdel3d_and_msh_export(self):
        step_path = self.tmpdir / "board_heatsink.step"
        expected_vol_m3 = _generate_multisolid_step(step_path)
        msh42_path = self.tmpdir / "exports" / "board_heatsink_42.msh"
        msh22_path = self.tmpdir / "exports" / "board_heatsink_22.msh"

        with patch.dict(os.environ, {"SPIKE_GMSH5_MANIFEST": str(self.manifest)}, clear=False):
            env_res = execute_v2({
                "contribution_id": "gmsh-mesh-step",
                "context": {
                    "parameters": {
                        "step_path": str(step_path),
                        "min_size_m": 0.002,
                        "max_size_m": 0.008,
                        "element_order": 2,
                        "algorithm_3d": "pdel3d",
                        "mesh_size_from_curvature": 16,
                        "msh_version": "4.2",
                        "binary": False,
                        "export_msh_path": str(msh42_path),
                        "refinement_boxes": [{
                            "bounds_m": [0.009, 0.009, 0.004, 0.031, 0.031, 0.021],
                            "size_min_m": 0.0025,
                            "size_max_m": 0.008,
                            "dist_min_m": 0.0,
                            "dist_max_m": 0.004,
                        }],
                    }
                },
            })

        data = env_res["data"]
        self.assertEqual(data["contract"], "spike/gmsh-step-mesh/v1")
        self.assertEqual(data["status"], "completed")
        self.assertFalse(data["solved"])
        self.assertEqual(data["model_status"], "experimental")
        self.assertFalse(data["production_qualified"])
        self.assertEqual(data["element_order"], 2)
        self.assertEqual(data["algorithm_3d"], "pdel3d")
        self.assertEqual(len(data["physical_volumes"]), 2)
        self.assertEqual(data["physical_surfaces"][0]["name"], "exterior_boundary")

        metrics = data["metrics"]
        self.assertEqual(metrics["element_order"], 2)
        self.assertEqual(metrics["num_inverted"], 0)
        self.assertGreater(metrics["num_tets"], 50)
        self.assertGreater(metrics["num_nodes"], metrics["num_tets"])
        self.assertGreater(metrics["minimum_mean_ratio_quality"], 0.2)
        self.assertGreater(metrics["mean_ratio_p05"], metrics["minimum_mean_ratio_quality"])
        self.assertGreater(metrics["min_dihedral_deg"], 5.0)
        self.assertLess(metrics["max_dihedral_deg"], 175.0)
        self.assertAlmostEqual(metrics["cad_volume_m3"], expected_vol_m3, places=9)
        self.assertLess(metrics["volume_rel_error"], 0.01)

        self.assertTrue(msh42_path.is_file() and msh42_path.stat().st_size > 1000)
        header_42 = msh42_path.read_text(encoding="utf-8", errors="ignore")[:200]
        self.assertIn("$MeshFormat", header_42)
        self.assertIn("4.2", header_42)
        self.assertIn("$PhysicalNames", msh42_path.read_text(encoding="utf-8", errors="ignore"))

        # Also verify MSH 2.2 export for direct ElmerGrid import
        with patch.dict(os.environ, {"SPIKE_GMSH5_MANIFEST": str(self.manifest)}, clear=False):
            res22 = execute_v2({
                "contribution_id": "gmsh-mesh-step",
                "context": {
                    "parameters": {
                        "step_path": str(step_path),
                        "min_size_m": 0.003,
                        "max_size_m": 0.01,
                        "element_order": 2,
                        "algorithm_3d": "hxt",
                        "msh_version": "2.2",
                        "binary": False,
                        "export_msh_path": str(msh22_path),
                    }
                },
            })
        self.assertEqual(res22["data"]["metrics"]["num_inverted"], 0)
        self.assertTrue(msh22_path.is_file() and msh22_path.stat().st_size > 1000)
        self.assertIn("2.2", msh22_path.read_text(encoding="utf-8", errors="ignore")[:200])

    @unittest.skipUnless(GMSH5_T20_STEP.is_file(), "Requires Gmsh 5.0.0 tutorial t20_data.step")
    def test_live_t20_step_p2_tet10_distance_threshold_and_msh42(self):
        msh_path = self.tmpdir / "t20_p2.msh"
        with patch.dict(os.environ, {"SPIKE_GMSH5_MANIFEST": str(self.manifest)}, clear=False):
            env_res = execute_v2({
                "contribution_id": "gmsh-mesh-step",
                "context": {
                    "parameters": {
                        "step_path": str(GMSH5_T20_STEP),
                        "min_size_m": 0.002,
                        "max_size_m": 0.015,
                        "element_order": 2,
                        "algorithm_3d": "pdel3d",
                        "mesh_size_from_curvature": 16,
                        "msh_version": "4.2",
                        "binary": False,
                        "export_msh_path": str(msh_path),
                        "distance_refinement": {
                            "size_min_m": 0.003,
                            "size_max_m": 0.015,
                            "dist_min_m": 0.001,
                            "dist_max_m": 0.008,
                            "sampling": 15,
                        },
                    }
                },
            })
        data = env_res["data"]
        metrics = data["metrics"]
        self.assertEqual(data["element_order"], 2)
        self.assertEqual(metrics["num_inverted"], 0)
        self.assertTrue(data["refinement_applied"]["distance_threshold"])
        self.assertGreater(metrics["minimum_mean_ratio_quality"], 0.2)
        self.assertLess(metrics["volume_rel_error"], 0.01)
        self.assertTrue(msh_path.is_file() and msh_path.stat().st_size > 1000)

    def test_live_multisolid_step_with_boundary_layer_extrusion(self):
        step_path = self.tmpdir / "bl_plate.step"
        _generate_multisolid_step(step_path)
        gmsh = _load_gmsh5()
        gmsh.initialize(["gmsh", "-nopopup"], readConfigFiles=False)
        try:
            res = mesh_step_cad(gmsh, {
                "step_path": str(step_path),
                "min_size_m": 0.003,
                "max_size_m": 0.01,
                "element_order": 1,
                "algorithm_3d": "delaunay",
                "boundary_layer": {
                    "thickness_m": 0.001,
                    "n_layers": 3,
                    "ratio": 1.2,
                },
                "msh_version": "4.2",
                "binary": False,
                "export_msh_path": str(self.tmpdir / "bl_plate.msh"),
            })
        finally:
            gmsh.finalize()
        self.assertTrue(res["boundary_layer"]["applied"])
        self.assertEqual(res["boundary_layer"]["n_layers"], 3)
        self.assertEqual(res["metrics"]["num_inverted"], 0)
        self.assertGreater(res["metrics"]["num_tets"], 50)
        self.assertLess(res["metrics"]["volume_rel_error"], 0.01)
        self.assertTrue(Path(res["export_msh_path"]).stat().st_size > 1000)

    @unittest.skipUnless(importlib.util.find_spec("shapely"), "Requires Shapely")
    def test_live_build_occ_mesh_p2_tet10_pdel3d_and_export(self):
        msh_path = self.tmpdir / "pcb_p2.msh"
        req = {
            "contract": "spike/gmsh-occ-mesh/v1",
            "solids": [{
                "id": "board",
                "material_id": "fr4",
                "priority": 0,
                "shape": {
                    "kind": "polygon_prism",
                    "outer_mm": [[0, 0], [4, 0], [4, 4], [0, 4]],
                    "holes_mm": [],
                    "z_min_mm": 0,
                    "z_max_mm": 1,
                },
            }],
            "mesh": {
                "min_size_mm": 0.5,
                "max_size_mm": 1.5,
                "max_cells": 20000,
                "max_vertices": 20000,
                "algorithm_3d": "pdel3d",
                "element_order": 2,
                "msh_version": "4.2",
                "binary": False,
                "export_msh_path": str(msh_path),
            },
        }
        gmsh = _load_gmsh5()
        gmsh.initialize(["gmsh", "-nopopup"], readConfigFiles=False)
        try:
            res = build_occ_mesh(gmsh, req)
        finally:
            gmsh.finalize()
        self.assertEqual(res["element_order"], 2)
        self.assertEqual(res["algorithm_3d"], "pdel3d")
        self.assertFalse(res["production_qualified"])
        self.assertEqual(len(res["high_order_tetrahedra"]), res["metrics"]["num_tets"])
        self.assertEqual(len(res["high_order_tetrahedra"][0]), 10)
        self.assertEqual(res["metrics"]["num_inverted"], 0)
        self.assertGreater(res["metrics"]["minimum_mean_ratio_quality"], 0.2)
        self.assertLess(res["metrics"]["volume_rel_error"], 0.01)
        self.assertTrue(msh_path.is_file() and msh_path.stat().st_size > 1000)


if __name__ == "__main__":
    unittest.main()
