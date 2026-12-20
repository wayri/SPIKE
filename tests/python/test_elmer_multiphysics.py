# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
"""Unit tests for Elmer multiphysics SIF generation and multi-field VTU decoding."""
from __future__ import annotations

import json
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

import numpy as np

from python.spike_core.elmer import thermal_runtime
from python.spike_core.elmer.thermal_case import (
    SUPPORTED_PHYSICS,
    compile_multiphysics_case,
)
from python.spike_core.elmer.thermal_result import read_multiphysics_vtu


def _tet_mesh(units: str = "m") -> dict:
    return {
        "units": units,
        "vertices": [
            [0.0, 0.0, 0.0],
            [1.0, 0.0, 0.0],
            [0.0, 1.0, 0.0],
            [0.0, 0.0, 1.0],
        ],
        "cells": [{"id": "c0", "material_id": "cu", "vertices": [0, 1, 2, 3]}],
    }


def _build_multifield_vtu(
    xyz: list[list[float]],
    cells: list[dict],
    point_fields: list[tuple[str, int, np.ndarray]],
    *,
    appended_raw: bool = False,
    header_type: str = "UInt32",
) -> bytes:
    n, m = len(xyz), len(cells)
    pts = np.asarray(xyz, dtype="<f8").ravel()
    conn = np.asarray([i for c in cells for i in c["vertices"]], dtype="<i4")
    offsets = np.arange(4, 4 * m + 1, 4, dtype="<i4")
    types = np.full(m, 10, dtype="<i4")

    root = ET.Element("VTKFile", {"type": "UnstructuredGrid", "version": "0.1"})
    if appended_raw:
        root.attrib.update({"byte_order": "LittleEndian", "header_type": header_type})
    header_size = 8 if header_type == "UInt64" else 4
    grid = ET.SubElement(root, "UnstructuredGrid")
    piece = ET.SubElement(grid, "Piece", {"NumberOfPoints": str(n), "NumberOfCells": str(m)})
    points_el = ET.SubElement(piece, "Points")
    cells_el = ET.SubElement(piece, "Cells")
    pdata_el = ET.SubElement(piece, "PointData")

    raw_blobs = bytearray()

    def add_array(parent: ET.Element, name: str, arr: np.ndarray, comps: int, *, integer: bool = False) -> None:
        attrs = {"Name": name, "NumberOfComponents": str(comps)}
        if appended_raw:
            blob = arr.astype("<i4" if integer else "<f8", copy=False).tobytes()
            attrs.update({
                "format": "appended",
                "type": "Int32" if integer else "Float64",
                "offset": str(len(raw_blobs)),
            })
            raw_blobs.extend(len(blob).to_bytes(header_size, "little"))
            raw_blobs.extend(blob)
            ET.SubElement(parent, "DataArray", attrs)
        else:
            attrs["format"] = "ascii"
            el = ET.SubElement(parent, "DataArray", attrs)
            el.text = " ".join(str(int(v) if integer else float(v)) for v in arr.ravel())

    add_array(points_el, "Points", pts, 3)
    add_array(cells_el, "connectivity", conn, 1, integer=True)
    add_array(cells_el, "offsets", offsets, 1, integer=True)
    add_array(cells_el, "types", types, 1, integer=True)
    for name, comps, values in point_fields:
        add_array(pdata_el, name, np.asarray(values, dtype="<f8"), comps)

    xml_bytes = ET.tostring(root, encoding="ascii")
    if not appended_raw:
        return xml_bytes
    return xml_bytes.replace(
        b"</VTKFile>",
        b'<AppendedData encoding="raw">\n_' + bytes(raw_blobs) + b"\n</AppendedData></VTKFile>",
    )


class ElmerMultiphysicsTests(unittest.TestCase):
    def test_elasticity_sif_uses_vector_field_and_thermal_expansion_properties(self) -> None:
        req = {
            "physics": "elasticity",
            "mesh": _tet_mesh(),
            "materials": [{
                "id": "cu",
                "youngs_modulus_pa": 1.1e11,
                "poissons_ratio": 0.34,
                "density_kg_m3": 8960.0,
                "heat_expansion_coefficient_1_per_k": 1.65e-5,
                "reference_temperature_k": 293.15,
            }],
            "boundaries": [{"vertices": [0, 1, 2], "type": "fixed_displacement", "value_m": [0.0, 0.0, 0.0]}],
        }
        sif = compile_multiphysics_case(req)["files"]["case.sif"]
        self.assertIn("Vector Field 1 = String Displacement", sif)
        self.assertIn("Displace Mesh = Logical False", sif)
        self.assertNotIn("Scalar Field 1 = String Displacement", sif)
        self.assertIn("Density = 8960", sif)
        self.assertRegex(sif, r"Heat Expansion Coefficient = 1\.65\d*e-05")
        self.assertRegex(sif, r"Reference Temperature = 293\.1[45]")

    def test_magnetostatics_sif_emits_current_density_and_av_zero_bcs(self) -> None:
        req = {
            "physics": "magnetostatics",
            "mesh": _tet_mesh(),
            "materials": [{"id": "cu", "relative_permeability": 1.0}],
            "current_density_a_m2": {"cu": [0.0, 0.0, 1.0e6]},
            "boundaries": [
                {"vertices": [0, 1, 2], "type": "av_zero"},
                {"vertices": [0, 1, 3], "type": "potential_av", "av_value": 0.0},
            ],
        }
        sif = compile_multiphysics_case(req)["files"]["case.sif"]
        self.assertIn('"MagnetoDynamics" "WhitneyAVSolver"', sif)
        self.assertIn("Body Force = 1", sif)
        self.assertIn("Current Density 1 = 0", sif)
        self.assertIn("Current Density 3 = 1000000", sif)
        self.assertIn("AV = 0", sif)
        self.assertIn("Scalar Field 1 = String AV", sif)

    def test_thermoelastic_coupled_sif_activates_two_solvers_and_outputs_both_fields(self) -> None:
        self.assertIn("thermoelastic", SUPPORTED_PHYSICS)
        req = {
            "physics": "thermoelastic",
            "mesh": _tet_mesh("mm"),
            "materials": [{
                "id": "cu",
                "thermal_conductivity_w_mk": 390.0,
                "youngs_modulus_pa": 1.1e11,
                "poissons_ratio": 0.34,
                "density_kg_m3": 8960.0,
                "cte_1_per_k": 1.65e-5,
                "reference_temperature_k": 300.0,
            }],
            "heat_sources_w_m3": {"cu": 5.0e6},
            "boundaries": [
                {"vertices": [0, 1, 2], "type": "thermoelastic_bc", "temperature_k": 300.0, "value_m": [0.0, 0.0, 0.0]},
                {"vertices": [0, 1, 3], "type": "convection", "heat_transfer_coefficient_w_m2k": 25.0, "ambient_temperature_k": 295.0},
            ],
        }
        case = compile_multiphysics_case(req)
        sif = case["files"]["case.sif"]
        self.assertIn("Active Solvers(2) = 1 2", sif)
        self.assertIn('"HeatSolve" "HeatSolver"', sif)
        self.assertIn('"StressSolve" "StressSolver"', sif)
        self.assertIn("Scalar Field 1 = String Temperature", sif)
        self.assertIn("Vector Field 1 = String Displacement", sif)
        self.assertIn("Displace Mesh = Logical False", sif)
        self.assertRegex(sif, r"Heat Expansion Coefficient = 1\.65\d*e-05")
        self.assertIn("Reference Temperature = 300", sif)
        self.assertIn("Density = 8960", sif)
        self.assertEqual(sif.count("Density = "), 1)
        self.assertIn(f"Heat Source = {(5.0e6 / 8960.0):.17g}", sif)
        self.assertIn("Displacement 1 = 0", sif)

    def test_vtu_parser_decodes_multifield_ascii_and_appended_raw(self) -> None:
        mesh = _tet_mesh()
        temps = np.array([300.0, 305.0, 310.0, 315.0], dtype=np.float64)
        disp = np.array([[0.0, 0.0, 0.0], [1e-5, 0.0, 0.0], [0.0, 2e-5, 0.0], [0.0, 0.0, 3e-5]], dtype=np.float64)
        pot = np.array([0.0, 1.2, 2.4, 3.6], dtype=np.float64)
        av = np.array([0.0, 1e-4, 2e-4, 3e-4], dtype=np.float64)
        point_fields = [
            ("Temperature", 1, temps),
            ("Displacement", 3, disp),
            ("Potential", 1, pot),
            ("AV", 1, av),
        ]
        for appended, header_type in ((False, "UInt32"), (True, "UInt32"), (True, "UInt64")):
            with self.subTest(appended=appended, header_type=header_type):
                payload = _build_multifield_vtu(
                    mesh["vertices"],
                    mesh["cells"],
                    point_fields,
                    appended_raw=appended,
                    header_type=header_type,
                )
                decoded = read_multiphysics_vtu(
                    payload,
                    expected_xyz=mesh["vertices"],
                    expected_cells=mesh["cells"],
                    expected_fields=("temperature_k", "displacement_m", "potential_v", "av"),
                )
                self.assertEqual(decoded["contract"], "spike/elmer-vtu-fields/v1")
                self.assertEqual(decoded["present_fields"], ["av", "displacement_m", "potential_v", "temperature_k"])
                np.testing.assert_allclose(decoded["fields"]["temperature_k"], temps)
                np.testing.assert_allclose(decoded["fields"]["displacement_m"], disp)
                np.testing.assert_allclose(decoded["fields"]["potential_v"], pot)
                np.testing.assert_allclose(decoded["fields"]["av"], av)

        bad_payload = _build_multifield_vtu(
            mesh["vertices"],
            mesh["cells"],
            [("Temperature", 1, np.array([-5.0, 300.0, 300.0, 300.0]))],
            appended_raw=True,
        )
        with self.assertRaisesRegex(ValueError, "below absolute zero"):
            read_multiphysics_vtu(bad_payload)

    def test_run_elmer_multiphysics_decodes_thermoelastic_vtu_and_retains_bulk(self) -> None:
        mesh = _tet_mesh()
        req = {
            "physics": "thermoelastic",
            "mesh": mesh,
            "materials": [{
                "id": "cu",
                "thermal_conductivity_w_mk": 390.0,
                "youngs_modulus_pa": 1.1e11,
                "poissons_ratio": 0.34,
                "density_kg_m3": 8960.0,
                "cte_1_per_k": 1.65e-5,
                "reference_temperature_k": 300.0,
            }],
            "boundaries": [{"vertices": [0, 1, 2], "type": "thermoelastic_bc", "temperature_k": 300.0, "value_m": [0.0, 0.0, 0.0]}],
        }
        vtu_bytes = _build_multifield_vtu(
            mesh["vertices"],
            mesh["cells"],
            [
                ("Temperature", 1, np.array([300.0, 300.0, 300.0, 310.0])),
                ("Displacement", 3, np.array([[0.0, 0.0, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, 1e-6]])),
            ],
            appended_raw=True,
        )
        runtime = {"available": True, "executable": "D:/trusted/ElmerSolver.exe", "executable_sha256": "a" * 64}

        def fake_proc(command, **kwargs):
            cwd = Path(kwargs["cwd"])
            (cwd / "thermoelastic_out0001.vtu").write_bytes(vtu_bytes)
            return {"return_code": 0, "stdout": "", "stderr": ""}

        prefix = "python.spike_core.elmer.thermal_runtime."
        with patch(prefix + "probe_runtime", return_value=runtime), \
                patch(prefix + "run_adapter_process", side_effect=fake_proc):
            out = thermal_runtime.run_elmer_multiphysics(
                req, opt_in=True, expected_executable_sha256="a" * 64,
            )
        self.assertEqual(out["physics"], "thermoelastic")
        self.assertEqual(out["present_fields"], ["displacement_m", "temperature_k"])
        self.assertAlmostEqual(out["field_summary"]["temperature_k"]["max"], 310.0)
        self.assertAlmostEqual(out["field_summary"]["displacement_m"]["max_norm"], 1e-6)
        self.assertTrue(Path(out["bulk_artifact"]["path"]).is_file())


if __name__ == "__main__":
    unittest.main()
