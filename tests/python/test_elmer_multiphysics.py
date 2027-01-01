# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
"""Unit and opt-in live tests for Elmer multiphysics SIF generation, TET10, ElmerGrid, and VTU decoding."""
from __future__ import annotations

import math
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

import numpy as np

from extensions.elmer_suite import extension as elmer_extension
from python.spike_core.elmer import thermal_runtime
from python.spike_core.elmer.thermal_case import (
    SUPPORTED_PHYSICS,
    compile_multiphysics_case,
    list_supported_physics,
)
from python.spike_core.elmer.thermal_result import (
    parse_elmer_eigenfrequencies_hz,
    read_multiphysics_vtu,
)
from tests.python.test_assembly_tetra_thermal import boundary, cube, faces_at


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


def _tet10_mesh() -> dict:
    corners = [
        [0.0, 0.0, 0.0],
        [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0],
        [0.0, 0.0, 1.0],
    ]
    edge_pairs = [(0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3)]
    mids = [
        [(corners[a][k] + corners[b][k]) * 0.5 for k in range(3)]
        for a, b in edge_pairs
    ]
    return {
        "units": "m",
        "vertices": corners + mids,
        "cells": [{"id": "c0", "material_id": "cu", "vertices": list(range(10))}],
    }


def _box_mesh(lx: float, ly: float, lz: float, nx: int, ny: int, nz: int, mat_id: str = "m1") -> dict:
    """Create a structured hexahedral-split-to-6-tets mesh for live physics tests."""
    verts = []
    idx_map = {}
    for k in range(nz + 1):
        for j in range(ny + 1):
            for i in range(nx + 1):
                idx_map[(i, j, k)] = len(verts)
                verts.append([lx * i / nx, ly * j / ny, lz * k / nz])
    cells = []
    # 5-tet alternating decomposition is conforming across shared faces without diagonal flipping.
    for k in range(nz):
        for j in range(ny):
            for i in range(nx):
                n000 = idx_map[(i, j, k)]
                n100 = idx_map[(i + 1, j, k)]
                n010 = idx_map[(i, j + 1, k)]
                n110 = idx_map[(i + 1, j + 1, k)]
                n001 = idx_map[(i, j, k + 1)]
                n101 = idx_map[(i + 1, j, k + 1)]
                n011 = idx_map[(i, j + 1, k + 1)]
                n111 = idx_map[(i + 1, j + 1, k + 1)]
                if (i + j + k) % 2 == 0:
                    tets = [
                        [n000, n100, n010, n001],
                        [n100, n110, n010, n111],
                        [n100, n001, n101, n111],
                        [n010, n001, n011, n111],
                        [n100, n010, n001, n111],
                    ]
                else:
                    tets = [
                        [n000, n100, n110, n101],
                        [n000, n110, n010, n011],
                        [n000, n101, n001, n011],
                        [n110, n101, n011, n111],
                        [n000, n110, n101, n011],
                    ]
                for t in tets:
                    cells.append({"id": f"c{len(cells)}", "material_id": mat_id, "vertices": t})
    return {"units": "m", "vertices": verts, "cells": cells}


def _box_faces(mesh: dict, axis: int, value: float, tol: float = 1e-9) -> list[list[int]]:
    xyz = mesh["vertices"]
    counts: dict[tuple[int, int, int], int] = {}
    for cell in mesh["cells"]:
        vs = cell["vertices"]
        for face in ((vs[0], vs[1], vs[2]), (vs[0], vs[1], vs[3]), (vs[0], vs[2], vs[3]), (vs[1], vs[2], vs[3])):
            key = tuple(sorted(face))
            counts[key] = counts.get(key, 0) + 1
    out = []
    for key, cnt in sorted(counts.items()):
        if cnt == 1 and all(abs(xyz[v][axis] - value) < tol for v in key):
            out.append(list(key))
    return out


def _minimal_gmsh_v22_tet() -> str:
    return (
        "$MeshFormat\n"
        "2.2 0 8\n"
        "$EndMeshFormat\n"
        "$Nodes\n"
        "4\n"
        "1 0 0 0\n"
        "2 1 0 0\n"
        "3 0 1 0\n"
        "4 0 0 1\n"
        "$EndNodes\n"
        "$Elements\n"
        "5\n"
        "1 2 2 1 1 1 2 3\n"
        "2 2 2 2 2 1 2 4\n"
        "3 2 2 3 3 2 3 4\n"
        "4 2 2 4 4 1 3 4\n"
        "5 4 2 10 10 1 2 3 4\n"
        "$EndElements\n"
    )


def _build_multifield_vtu(
    xyz: list[list[float]],
    cells: list[dict],
    point_fields: list[tuple[str, int, np.ndarray]],
    *,
    appended_raw: bool = False,
    header_type: str = "UInt32",
    vtk_type: int = 10,
) -> bytes:
    n, m = len(xyz), len(cells)
    npc = 10 if vtk_type == 24 else 4
    pts = np.asarray(xyz, dtype="<f8").ravel()
    conn = np.asarray([i for c in cells for i in c["vertices"]], dtype="<i4")
    offsets = np.arange(npc, npc * m + 1, npc, dtype="<i4")
    types = np.full(m, vtk_type, dtype="<i4")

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
    def test_supported_physics_catalog_has_all_11_modes(self) -> None:
        expected = {
            "thermal",
            "transient_thermal",
            "elasticity",
            "modal",
            "thermoelastic",
            "electrothermal",
            "electrostatics",
            "magnetostatics",
            "eddy_current",
            "navier_stokes_cht",
            "acoustics",
        }
        self.assertEqual(set(SUPPORTED_PHYSICS), expected)
        self.assertEqual(len(SUPPORTED_PHYSICS), 11)
        catalog = list_supported_physics()
        self.assertEqual(len(catalog), 11)
        self.assertEqual({entry["id"] for entry in catalog}, expected)
        for entry in catalog:
            self.assertEqual(entry["model_status"], "experimental")
            self.assertFalse(entry["production_qualified"])
        ext_catalog = elmer_extension.list_supported_physics()
        self.assertEqual({e["id"] for e in ext_catalog}, expected)
        probe = elmer_extension.execute({
            "contract": "spike/extension/v1",
            "contribution_id": "elmer-probe",
            "context": {"parameters": {}},
        })
        self.assertEqual(set(probe["data"]["supported_physics"]), expected)
        self.assertEqual(len(probe["data"]["physics_catalog"]), 11)
        self.assertFalse(probe["data"]["production_qualified"])

    def test_thermal_radiation_and_heat_gap_bcs(self) -> None:
        req = {
            "physics": "thermal",
            "mesh": _tet_mesh(),
            "materials": [{"id": "cu", "thermal_conductivity_w_mk": 390.0}],
            "boundaries": [
                {"vertices": [0, 1, 2], "type": "temperature", "temperature_k": 350.0},
                {"vertices": [0, 1, 3], "type": "radiation", "emissivity": 0.85, "external_temperature_k": 300.0},
                {"vertices": [1, 2, 3], "type": "heat_gap", "thermal_resistance_m2k_w": 0.01, "external_temperature_k": 300.0},
            ],
        }
        sif = compile_multiphysics_case(req)["files"]["case.sif"]
        self.assertIn("Radiation = Idealized", sif)
        self.assertRegex(sif, r"Emissivity = 0\.8[45]")
        self.assertIn("Heat Gap = Logical True", sif)
        self.assertIn("Heat Transfer Coefficient = 100", sif)
        self.assertIn("Nonlinear System Max Iterations = 30", sif)

    def test_transient_thermal_compilation(self) -> None:
        req = {
            "physics": "transient_thermal",
            "mesh": _tet_mesh(),
            "timestep_s": 0.5,
            "timestep_intervals": 4,
            "bdf_order": 1,
            "initial_temperature_k": 300.0,
            "materials": [{"id": "cu", "thermal_conductivity_w_mk": 390.0, "density_kg_m3": 8960.0, "specific_heat_j_kgk": 385.0}],
            "boundaries": [{"vertices": [0, 1, 2], "type": "temperature", "temperature_k": 350.0}],
        }
        sif = compile_multiphysics_case(req)["files"]["case.sif"]
        self.assertIn("Simulation Type = Transient", sif)
        self.assertIn("Timestepping Method = BDF", sif)
        self.assertIn("BDF Order = 1", sif)
        self.assertIn("Timestep Sizes = 0.5", sif)
        self.assertIn("Timestep Intervals = 4", sif)
        self.assertIn("Heat Capacity = 385", sif)
        self.assertIn("Initial Condition 1", sif)
        self.assertIn('"SaveData" "SaveScalars"', sif)

    def test_elasticity_sif_uses_vector_field_pressure_traction_and_vonmises(self) -> None:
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
            "boundaries": [
                {"vertices": [0, 1, 2], "type": "fixed_displacement", "value_m": [0.0, 0.0, 0.0]},
                {"vertices": [0, 1, 3], "type": "pressure_pa", "pressure_pa": 1.0e6},
                {"vertices": [1, 2, 3], "type": "traction_pa", "value_pa": [0.0, 0.0, -5.0e5]},
            ],
        }
        sif = compile_multiphysics_case(req)["files"]["case.sif"]
        self.assertIn("Vector Field 1 = String Displacement", sif)
        self.assertIn("Scalar Field 1 = String vonMises", sif)
        self.assertIn("Calculate Stresses = Logical True", sif)
        self.assertIn("Displace Mesh = Logical False", sif)
        self.assertNotIn("Scalar Field 1 = String Displacement", sif)
        self.assertIn("Normal Force = -1000000", sif)
        self.assertIn("Force 3 = -500000", sif)
        self.assertIn("Density = 8960", sif)
        self.assertRegex(sif, r"Heat Expansion Coefficient = 1\.65\d*e-05")
        self.assertRegex(sif, r"Reference Temperature = 293\.1[45]")

    def test_modal_sif_compilation_and_eigenfrequency_parser(self) -> None:
        req = {
            "physics": "modal",
            "n_modes": 3,
            "mesh": _tet_mesh(),
            "materials": [{
                "id": "cu",
                "youngs_modulus_pa": 1.1e11,
                "poissons_ratio": 0.34,
                "density_kg_m3": 8960.0,
            }],
            "boundaries": [{"vertices": [0, 1, 2], "type": "fixed_displacement"}],
        }
        sif = compile_multiphysics_case(req)["files"]["case.sif"]
        self.assertIn("Eigen Analysis = Logical True", sif)
        self.assertIn("Eigen System Values = 3", sif)
        self.assertIn("Eigen System Select = Smallest Magnitude", sif)
        sample_out = (
            "EigenSolve: Computed 2 eigenvalues:\n"
            "Eigenvalue   1:  3.94784176E+05  0.00000000E+00\n"
            "Eigenvalue   2:  1.57913670E+06  0.00000000E+00\n"
        )
        freqs = parse_elmer_eigenfrequencies_hz(sample_out)
        self.assertEqual(len(freqs), 2)
        self.assertAlmostEqual(freqs[0], 100.0, places=3)
        self.assertAlmostEqual(freqs[1], 200.0, places=3)

    def test_electrothermal_sif_compilation(self) -> None:
        req = {
            "physics": "electrothermal",
            "mesh": _tet_mesh(),
            "materials": [{
                "id": "cu",
                "electric_conductivity_s_m": 1.0e6,
                "thermal_conductivity_w_mk": 390.0,
                "density_kg_m3": 8960.0,
            }],
            "boundaries": [
                {"vertices": [0, 1, 2], "type": "electrothermal_bc", "potential_v": 0.0, "temperature_k": 300.0},
                {"vertices": [0, 1, 3], "type": "potential", "potential_v": 1.0},
            ],
        }
        sif = compile_multiphysics_case(req)["files"]["case.sif"]
        self.assertIn("Active Solvers(2) = 1 2", sif)
        self.assertIn('"StatCurrentSolve" "StatCurrentSolver"', sif)
        self.assertIn("Calculate Joule Heating = Logical True", sif)
        self.assertIn('Heat Source = Variable "Joule Heating"', sif)
        self.assertIn("Real MATC", sif)
        self.assertIn("Electric Conductivity = 1000000", sif)
        self.assertIn("Potential = 1", sif)

    def test_electrostatics_sif_compilation(self) -> None:
        req = {
            "physics": "electrostatics",
            "mesh": _tet_mesh(),
            "materials": [{"id": "cu", "relative_permittivity": 4.2}],
            "boundaries": [{"vertices": [0, 1, 2], "type": "potential", "potential_v": 5.0}],
        }
        sif = compile_multiphysics_case(req)["files"]["case.sif"]
        self.assertIn('"StatElecSolve" "StatElecSolver"', sif)
        self.assertIn("Calculate Electric Field = Logical True", sif)
        self.assertIn("Calculate Electric Energy = Logical True", sif)
        self.assertIn("Relative Permittivity = 4.2", sif)

    def test_magnetostatics_sif_emits_current_density_calcfields_and_av_zero_bcs(self) -> None:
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
        self.assertIn('"MagnetoDynamics" "MagnetoDynamicsCalcFields"', sif)
        self.assertIn("Calculate Magnetic Field Strength = Logical True", sif)
        self.assertIn("Magnetic Flux Density", sif)
        self.assertIn("Body Force = 1", sif)
        self.assertIn("Current Density 1 = 0", sif)
        self.assertIn("Current Density 3 = 1000000", sif)
        self.assertIn("AV = 0", sif)
        self.assertIn("Scalar Field 1 = String AV", sif)

    def test_eddy_current_sif_compilation(self) -> None:
        req = {
            "physics": "eddy_current",
            "frequency_hz": 1000.0,
            "mesh": _tet_mesh(),
            "materials": [{"id": "cu", "relative_permeability": 1.0, "electric_conductivity_s_m": 5.8e7}],
            "boundaries": [{"vertices": [0, 1, 2], "type": "av_zero"}],
        }
        sif = compile_multiphysics_case(req)["files"]["case.sif"]
        self.assertIn('"MagnetoDynamics" "WhitneyAVHarmonicSolver"', sif)
        self.assertIn('"MagnetoDynamics" "MagnetoDynamicsCalcFields"', sif)
        self.assertIn("Calculate Joule Heating = Logical True", sif)
        self.assertIn(f"Angular Frequency = {2.0 * math.pi * 1000.0:.17g}", sif)

    def test_navier_stokes_cht_sif_compilation(self) -> None:
        req = {
            "physics": "navier_stokes_cht",
            "mesh": _tet_mesh(),
            "materials": [{
                "id": "cu",
                "density_kg_m3": 1.2,
                "viscosity_pa_s": 1.8e-5,
                "thermal_conductivity_w_mk": 0.026,
                "specific_heat_j_kgk": 1005.0,
            }],
            "boundaries": [
                {"vertices": [0, 1, 2], "type": "inlet", "velocity_m_s": [0.5, 0.0, 0.0], "temperature_k": 300.0},
                {"vertices": [0, 1, 3], "type": "outlet", "pressure_pa": 0.0},
                {"vertices": [1, 2, 3], "type": "no_slip", "temperature_k": 350.0},
            ],
        }
        sif = compile_multiphysics_case(req)["files"]["case.sif"]
        self.assertIn('"FlowSolve" "FlowSolver"', sif)
        self.assertIn("Convection = Computed", sif)
        self.assertIn("Viscosity = 1.8", sif)
        self.assertIn("Velocity 1 = 0.5", sif)
        self.assertIn("External Pressure = 0", sif)
        self.assertIn("Noslip wall BC = Logical True", sif)

    def test_acoustics_helmholtz_sif_compilation(self) -> None:
        req = {
            "physics": "acoustics",
            "frequency_hz": 500.0,
            "mesh": _tet_mesh(),
            "materials": [{"id": "cu", "sound_speed_m_s": 343.0, "density_kg_m3": 1.2}],
            "boundaries": [
                {"vertices": [0, 1, 2], "type": "wave_flux", "wave_flux_re": 1.0, "wave_flux_im": 0.0},
                {"vertices": [0, 1, 3], "type": "impedance", "impedance_re": 411.6, "impedance_im": 0.0},
                {"vertices": [1, 2, 3], "type": "pressure_real", "pressure_re": 10.0, "pressure_im": 0.0},
            ],
        }
        sif = compile_multiphysics_case(req)["files"]["case.sif"]
        self.assertIn('"HelmholtzSolve" "HelmholtzSolver"', sif)
        self.assertIn("Sound Speed = 343", sif)
        self.assertIn("Wave Flux 1 = 1", sif)
        self.assertIn("Wave impedance 1 = 411.6", sif)
        self.assertIn("Pressure Wave 1 = 10", sif)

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

    def test_p2_tet10_mesh_writing_and_vtu_type_24_decoding(self) -> None:
        mesh10 = _tet10_mesh()
        req = {
            "physics": "thermal",
            "mesh": mesh10,
            "materials": [{"id": "cu", "thermal_conductivity_w_mk": 390.0}],
            "boundaries": [{"vertices": [0, 1, 2], "type": "temperature", "temperature_k": 300.0}],
        }
        case = compile_multiphysics_case(req)
        self.assertEqual(case["element_order"], 2)
        self.assertEqual(case["elmer_element_type"], 510)
        self.assertIn("510 1", case["files"]["mesh.header"])
        self.assertIn("306 4", case["files"]["mesh.header"])
        self.assertTrue(case["files"]["mesh.elements"].startswith("1 1 510 1 2 3 4 5 6 7 8 9 10"))
        self.assertIn(" 306 ", case["files"]["mesh.boundary"])
        # Verify face (0,1,2) got boundary ID 1 with mid-edges 4,5,6 (1-indexed: 5,6,7).
        self.assertIn("1 1 1 0 306 1 2 3 5 6 7", case["files"]["mesh.boundary"])

        temps10 = np.linspace(300.0, 310.0, 10)
        vtu24 = _build_multifield_vtu(
            mesh10["vertices"],
            mesh10["cells"],
            [("Temperature", 1, temps10)],
            appended_raw=True,
            vtk_type=24,
        )
        decoded = read_multiphysics_vtu(
            vtu24,
            expected_xyz=mesh10["vertices"],
            expected_cells=mesh10["cells"],
            expected_fields=("temperature_k",),
        )
        self.assertEqual(decoded["vtk_cell_type"], 24)
        self.assertEqual(decoded["element_order"], 2)
        np.testing.assert_allclose(decoded["fields"]["temperature_k"], temps10)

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

    def test_convert_gmsh_msh_requires_opt_in_and_hash_pin(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            msh = Path(tmp) / "tet.msh"
            out_dir = Path(tmp) / "elmer_db"
            msh.write_text(_minimal_gmsh_v22_tet(), encoding="ascii")
            with self.assertRaisesRegex(ValueError, "OPT_IN"):
                thermal_runtime.convert_gmsh_msh_to_elmer_mesh(msh, out_dir)
            grid_rt = {"available": True, "executable": "D:/trusted/ElmerGrid.exe", "executable_sha256": "b" * 64}
            with patch("python.spike_core.elmer.thermal_runtime.probe_elmer_grid", return_value=grid_rt):
                with self.assertRaisesRegex(ValueError, "IDENTITY"):
                    thermal_runtime.convert_gmsh_msh_to_elmer_mesh(
                        msh, out_dir, opt_in=True, expected_executable_sha256="0" * 64,
                    )

    def test_live_elmer_grid_converts_gmsh_msh(self) -> None:
        grid = thermal_runtime.probe_elmer_grid()
        if not grid.get("available"):
            self.skipTest("Native ElmerGrid not installed on this host.")
        with tempfile.TemporaryDirectory() as tmp:
            msh = Path(tmp) / "tet.msh"
            out_dir = Path(tmp) / "elmer_db"
            msh.write_text(_minimal_gmsh_v22_tet(), encoding="ascii")
            res = thermal_runtime.convert_gmsh_msh_to_elmer_mesh(
                msh,
                out_dir,
                opt_in=True,
                expected_executable_sha256=grid["executable_sha256"],
            )
            self.assertEqual(res["contract"], "spike/elmer-grid-conversion/v1")
            self.assertEqual(res["status"], "experimental")
            self.assertFalse(res["production_qualified"])
            self.assertEqual(res["node_count"], 4)
            self.assertEqual(res["element_count"], 1)
            self.assertEqual(res["boundary_count"], 4)
            for fname in ("mesh.header", "mesh.nodes", "mesh.elements", "mesh.boundary"):
                self.assertTrue((out_dir / fname).is_file())

    def test_live_electrothermal_joule_heating(self) -> None:
        rt = thermal_runtime.probe_runtime()
        if not rt.get("available"):
            self.skipTest("Native ElmerSolver not installed on this host.")
        mesh = cube(2)
        bcs = (
            [{"vertices": f, "type": "electrothermal_bc", "potential_v": 0.0, "temperature_k": 300.0} for f in faces_at(mesh, 0)]
            + [{"vertices": f, "type": "electrothermal_bc", "potential_v": 1.0, "temperature_k": 300.0} for f in faces_at(mesh, 1)]
        )
        req = {
            "physics": "electrothermal",
            "mesh": mesh,
            "materials": [{
                "id": "k",
                "electric_conductivity_s_m": 100.0,
                "thermal_conductivity_w_mk": 1.0,
                "density_kg_m3": 2500.0,
            }],
            "boundaries": bcs,
        }
        out = thermal_runtime.run_elmer_multiphysics(
            req, opt_in=True, expected_executable_sha256=rt["executable_sha256"],
        )
        self.assertEqual(out["model_status"], "experimental")
        self.assertFalse(out["production_qualified"])
        self.assertAlmostEqual(out["field_summary"]["potential_v"]["min"], 0.0, delta=1e-6)
        self.assertAlmostEqual(out["field_summary"]["potential_v"]["max"], 1.0, delta=1e-6)
        # Exact 1D Joule heating: q = sigma*(V/L)^2 = 100 W/m^3, T_max = 300 + q*L^2/(8*k) = 312.5 K.
        self.assertAlmostEqual(out["field_summary"]["temperature_k"]["max"], 312.5, delta=1.0)
        self.assertGreater(out["field_summary"]["joule_heating_w_m3"]["max"], 90.0)

    def test_live_elasticity_pressure_and_von_mises(self) -> None:
        rt = thermal_runtime.probe_runtime()
        if not rt.get("available"):
            self.skipTest("Native ElmerSolver not installed on this host.")
        mesh = _box_mesh(1.0, 0.2, 0.2, 4, 1, 1, mat_id="steel")
        bcs = (
            [{"vertices": f, "type": "fixed_displacement", "value_m": [0.0, 0.0, 0.0]} for f in _box_faces(mesh, 0, 0.0)]
            + [{"vertices": f, "type": "pressure_pa", "pressure_pa": 1.0e6} for f in _box_faces(mesh, 0, 1.0)]
        )
        req = {
            "physics": "elasticity",
            "mesh": mesh,
            "materials": [{
                "id": "steel",
                "youngs_modulus_pa": 2.0e11,
                "poissons_ratio": 0.3,
                "density_kg_m3": 7850.0,
            }],
            "boundaries": bcs,
        }
        out = thermal_runtime.run_elmer_multiphysics(
            req, opt_in=True, expected_executable_sha256=rt["executable_sha256"],
        )
        self.assertEqual(out["model_status"], "experimental")
        self.assertFalse(out["production_qualified"])
        self.assertGreater(out["field_summary"]["displacement_m"]["max_norm"], 1e-6)
        self.assertIn("von_mises_pa", out["present_fields"])
        self.assertGreater(out["field_summary"]["von_mises_pa"]["max"], 5.0e5)

    def test_live_modal_eigenanalysis(self) -> None:
        rt = thermal_runtime.probe_runtime()
        if not rt.get("available"):
            self.skipTest("Native ElmerSolver not installed on this host.")
        mesh = _box_mesh(1.0, 0.1, 0.1, 5, 1, 1, mat_id="steel")
        bcs = [{"vertices": f, "type": "fixed_displacement", "value_m": [0.0, 0.0, 0.0]} for f in _box_faces(mesh, 0, 0.0)]
        req = {
            "physics": "modal",
            "n_modes": 3,
            "mesh": mesh,
            "materials": [{
                "id": "steel",
                "youngs_modulus_pa": 2.0e11,
                "poissons_ratio": 0.3,
                "density_kg_m3": 7850.0,
            }],
            "boundaries": bcs,
        }
        out = thermal_runtime.run_elmer_multiphysics(
            req, opt_in=True, expected_executable_sha256=rt["executable_sha256"],
        )
        self.assertEqual(out["model_status"], "experimental")
        self.assertFalse(out["production_qualified"])
        self.assertIn("eigenfrequencies_hz", out)
        self.assertGreaterEqual(len(out["eigenfrequencies_hz"]), 1)
        self.assertGreater(out["eigenfrequencies_hz"][0], 0.0)

    def test_live_transient_thermal_multistep(self) -> None:
        rt = thermal_runtime.probe_runtime()
        if not rt.get("available"):
            self.skipTest("Native ElmerSolver not installed on this host.")
        mesh = cube(2)
        bcs = boundary(faces_at(mesh, 0), "temperature", temperature_k=300.0) + boundary(faces_at(mesh, 1), "temperature", temperature_k=400.0)
        req = {
            "physics": "transient_thermal",
            "mesh": mesh,
            "timestep_s": 0.1,
            "timestep_intervals": 3,
            "bdf_order": 1,
            "initial_temperature_k": 300.0,
            "materials": [{
                "id": "k",
                "thermal_conductivity_w_mk": 10.0,
                "density_kg_m3": 100.0,
                "specific_heat_j_kgk": 1.0,
            }],
            "boundaries": bcs,
        }
        out = thermal_runtime.run_elmer_multiphysics(
            req, opt_in=True, expected_executable_sha256=rt["executable_sha256"],
        )
        self.assertEqual(out["model_status"], "experimental")
        self.assertFalse(out["production_qualified"])
        self.assertEqual(out["timestep_count"], 3)
        self.assertAlmostEqual(out["field_summary"]["temperature_k"]["max"], 400.0, delta=1e-4)
        self.assertGreater(len(out.get("scalars_series", [])), 0)

    def test_live_acoustics_helmholtz(self) -> None:
        rt = thermal_runtime.probe_runtime()
        if not rt.get("available"):
            self.skipTest("Native ElmerSolver not installed on this host.")
        mesh = _box_mesh(1.0, 0.2, 0.2, 4, 1, 1, mat_id="air")
        bcs = (
            [{"vertices": f, "type": "wave_flux", "wave_flux_re": 100.0, "wave_flux_im": 0.0} for f in _box_faces(mesh, 0, 0.0)]
            + [{"vertices": f, "type": "impedance", "impedance_re": 411.6, "impedance_im": 0.0} for f in _box_faces(mesh, 0, 1.0)]
        )
        req = {
            "physics": "acoustics",
            "frequency_hz": 100.0,
            "mesh": mesh,
            "materials": [{"id": "air", "sound_speed_m_s": 343.0, "density_kg_m3": 1.2}],
            "boundaries": bcs,
        }
        out = thermal_runtime.run_elmer_multiphysics(
            req, opt_in=True, expected_executable_sha256=rt["executable_sha256"],
        )
        self.assertEqual(out["model_status"], "experimental")
        self.assertFalse(out["production_qualified"])
        self.assertIn("pressure_wave_re_pa", out["present_fields"])
        self.assertGreater(
            max(abs(out["field_summary"]["pressure_wave_re_pa"]["min"]), abs(out["field_summary"]["pressure_wave_re_pa"]["max"])),
            1.0,
        )

    def test_live_navier_stokes_cht(self) -> None:
        rt = thermal_runtime.probe_runtime()
        if not rt.get("available"):
            self.skipTest("Native ElmerSolver not installed on this host.")
        mesh = _box_mesh(1.0, 0.5, 0.5, 3, 2, 2, mat_id="air")
        inlet = _box_faces(mesh, 0, 0.0)
        outlet = _box_faces(mesh, 0, 1.0)
        walls = (
            _box_faces(mesh, 1, 0.0)
            + _box_faces(mesh, 1, 0.5)
            + _box_faces(mesh, 2, 0.0)
            + _box_faces(mesh, 2, 0.5)
        )
        bcs = (
            [{"vertices": f, "type": "inlet", "velocity_m_s": [0.1, 0.0, 0.0], "temperature_k": 300.0} for f in inlet]
            + [{"vertices": f, "type": "outlet", "pressure_pa": 0.0} for f in outlet]
            + [{"vertices": f, "type": "no_slip", "temperature_k": 320.0} for f in walls]
        )
        req = {
            "physics": "navier_stokes_cht",
            "steady_state_max_iterations": 10,
            "mesh": mesh,
            "materials": [{
                "id": "air",
                "density_kg_m3": 1.2,
                "viscosity_pa_s": 0.05,
                "thermal_conductivity_w_mk": 0.5,
                "specific_heat_j_kgk": 1005.0,
            }],
            "boundaries": bcs,
        }
        out = thermal_runtime.run_elmer_multiphysics(
            req, opt_in=True, expected_executable_sha256=rt["executable_sha256"],
        )
        self.assertEqual(out["model_status"], "experimental")
        self.assertFalse(out["production_qualified"])
        self.assertGreater(out["field_summary"]["velocity_m_s"]["max_norm"], 0.05)
        self.assertGreater(out["field_summary"]["temperature_k"]["max"], 319.0)


if __name__ == "__main__":
    unittest.main()
