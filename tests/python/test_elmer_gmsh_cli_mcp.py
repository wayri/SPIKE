# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 wayri
"""Unit tests for Elmer/Gmsh discovery, CLI subcommands, and MCP tools."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from python.spike_core.cli_refined import (
    ELMER_PHYSICS_MODES,
    build_standalone_parser,
    dispatch_refined,
    elmer_physics_catalog,
)
from python.spike_core.external_engine_discovery import _elmer, _gmsh
from python.spike_core.mcp_refined_tools import (
    MAX_MCP_RESULT_BYTES,
    REFINED_TOOL_NAMES,
    _bound_mcp_payload,
    handle_refined_tool,
    refined_tool_descriptors,
)
from python.spike_core.runtime_locations import (
    elmer_runtime_candidates,
    external_solvers_root,
    gmsh_runtime_candidates,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


class ExternalRuntimeDiscoveryTests(unittest.TestCase):
    def test_external_solvers_root_and_candidate_priority(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            explicit_elmer = root / "explicit_elmer"
            explicit_elmer.mkdir(parents=True)
            pool_root = root / "solvers"
            (pool_root / "ElmerFEM" / "bin").mkdir(parents=True)
            (pool_root / "gmsh-5.0.0").mkdir(parents=True)
            with patch.dict(
                os.environ,
                {
                    "SPIKE_ELMER_HOME": str(explicit_elmer),
                    "SPIKE_EXTERNAL_SOLVERS_ROOT": str(pool_root),
                },
                clear=False,
            ):
                self.assertEqual(external_solvers_root(), pool_root.resolve())
                elmer_cands = [str(p) for p in elmer_runtime_candidates()]
                self.assertTrue(elmer_cands[0].startswith(str(explicit_elmer)))
                self.assertTrue(any(str(pool_root / "ElmerFEM") in p for p in elmer_cands))
                gmsh_cands = gmsh_runtime_candidates()
                sources = [c["source"] for c in gmsh_cands]
                self.assertIn("env:SPIKE_EXTERNAL_SOLVERS_ROOT", sources)

    def test_elmer_discovery_no_stale_adapter_pending(self):
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp) / "bin"
            bin_dir.mkdir(parents=True)
            solver = bin_dir / ("ElmerSolver.exe" if os.name == "nt" else "ElmerSolver")
            grid = bin_dir / ("ElmerGrid.exe" if os.name == "nt" else "ElmerGrid")
            solver.write_bytes(b"stub")
            grid.write_bytes(b"stub")
            with patch.dict(os.environ, {"SPIKE_ELMER_HOME": str(tmp)}, clear=False), patch(
                "python.spike_core.external_engine_discovery._registered",
                return_value=str(tmp),
            ):
                info = _elmer()
        self.assertNotEqual(info["state"], "installed_adapter_pending")
        self.assertNotIn("no runnable SPIKE adapter", info["reason"].lower())
        self.assertEqual(info["state"], "opt_in_adapter_available")
        self.assertEqual(info["adapter"], "spike.elmer-suite")
        self.assertEqual(info["model_status"], "experimental")
        self.assertTrue(info["opt_in_required"])
        self.assertFalse(info["production_qualified"])
        self.assertTrue(info["elmer_grid_available"])
        self.assertTrue(info["elmer_grid_executable"].endswith(grid.name))

    def test_gmsh_discovery_returns_honest_status(self):
        info = _gmsh()
        self.assertEqual(info["id"], "external.gmsh")
        self.assertIn(info["model_status"], ("experimental", "unsupported"))
        self.assertIn(info["state"], ("available", "unavailable"))


class ElmerGmshCliRefinedTests(unittest.TestCase):
    def setUp(self):
        self.parser = build_standalone_parser()

    def test_gmsh_parser_and_probe_and_mesh_step(self):
        args_probe = self.parser.parse_args(["gmsh", "--action", "probe"])
        result, code = dispatch_refined(args_probe, repo_root=REPO_ROOT)
        self.assertEqual(code, 0)
        self.assertEqual(result["extension_id"], "spike.gmsh-suite")
        self.assertEqual(result["contribution_id"], "gmsh-probe")
        self.assertFalse(result["production_qualified"])

        with tempfile.TemporaryDirectory() as tmp:
            step = Path(tmp) / "part.step"
            step.write_text("ISO-10303-21;\nEND-ISO-10303-21;\n", encoding="utf-8")
            msh_out = Path(tmp) / "out.msh"
            args_step = self.parser.parse_args([
                "gmsh",
                "--action", "mesh-step",
                "--input", str(step),
                "--order", "2",
                "--algo", "hxt",
                "--export-msh", str(msh_out),
            ])
            res_step, code_step = dispatch_refined(args_step, repo_root=REPO_ROOT)
        self.assertEqual(code_step, 0)
        self.assertEqual(res_step["contribution_id"], "gmsh-mesh-step")
        self.assertFalse(res_step["solved"])
        self.assertFalse(res_step["production_qualified"])

    def test_elmer_parser_probe_list_physics_and_legacy_alias(self):
        args_probe = self.parser.parse_args(["elmer", "--action", "probe"])
        res_probe, code_probe = dispatch_refined(args_probe, repo_root=REPO_ROOT)
        self.assertEqual(code_probe, 0)
        self.assertEqual(res_probe["extension_id"], "spike.elmer-suite")
        self.assertEqual(res_probe["contribution_id"], "elmer-probe")
        self.assertFalse(res_probe["production_qualified"])

        args_list = self.parser.parse_args(["elmer", "--action", "list-physics"])
        res_list, code_list = dispatch_refined(args_list, repo_root=REPO_ROOT)
        self.assertEqual(code_list, 0)
        self.assertEqual(res_list["contract"], "spike/elmer-physics-catalog/v1")
        self.assertEqual(res_list["mode_count"], 11)
        modes = [m["physics"] for m in res_list["modes"]]
        self.assertEqual(tuple(modes), ELMER_PHYSICS_MODES)
        self.assertFalse(res_list["production_qualified"])

        args_legacy = self.parser.parse_args(["thermal-elmer", "--action", "probe"])
        res_legacy, code_legacy = dispatch_refined(args_legacy, repo_root=REPO_ROOT)
        self.assertEqual(code_legacy, 0)
        self.assertEqual(res_legacy["contribution_id"], "elmer-probe")


class ElmerGmshMcpToolsTests(unittest.TestCase):
    def test_tool_registration_and_backward_compatibility(self):
        descriptors = {d["name"]: d for d in refined_tool_descriptors()}
        for required in (
            "spike_gmsh_mesh_pcb",
            "spike_gmsh_mesh_step",
            "spike_elmer_thermal",
            "spike_elmer_multiphysics",
        ):
            self.assertIn(required, REFINED_TOOL_NAMES)
            self.assertIn(required, descriptors)

        mp_schema = descriptors["spike_elmer_multiphysics"]["inputSchema"]
        self.assertEqual(
            set(mp_schema["properties"]["physics"]["enum"]),
            set(ELMER_PHYSICS_MODES),
        )
        step_schema = descriptors["spike_gmsh_mesh_step"]["inputSchema"]
        self.assertEqual(
            step_schema["properties"]["mesh_options"]["properties"]["order"]["enum"],
            [1, 2],
        )

    def test_bounded_payload_enforces_under_1mib(self):
        oversized = {
            "contract": "spike/test/v1",
            "extension_id": "spike.gmsh-suite",
            "operation": "gmsh-mesh-step",
            "blob": "x" * (1024 * 1024 + 50_000),
            "production_qualified": False,
        }
        bounded = _bound_mcp_payload(oversized)
        encoded = json.dumps(bounded, separators=(",", ":")).encode("utf-8")
        self.assertLess(len(encoded), MAX_MCP_RESULT_BYTES)
        self.assertTrue(bounded["truncated"])
        self.assertFalse(bounded["production_qualified"])

    def test_handle_elmer_multiphysics_and_gmsh_mesh_step(self):
        catalog = handle_refined_tool(
            "spike_elmer_multiphysics",
            {"operation": "elmer-list-physics"},
            repo_root=REPO_ROOT,
            allowed_roots=(REPO_ROOT,),
        )
        self.assertEqual(catalog["mode_count"], 11)
        self.assertFalse(catalog["production_qualified"])
        self.assertEqual(set(catalog["adapter_supported_physics"]), set(ELMER_PHYSICS_MODES))

        with self.assertRaises(RuntimeError) as ctx:
            handle_refined_tool(
                "spike_elmer_multiphysics",
                {"operation": "elmer-multiphysics-prepare", "physics": "acoustics"},
                repo_root=REPO_ROOT,
                allowed_roots=(REPO_ROOT,),
            )
        self.assertIn("ELMER_INPUT", str(ctx.exception))

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp).resolve()
            step = tmp_path / "board.step"
            step.write_text("ISO-10303-21;\nEND-ISO-10303-21;\n", encoding="utf-8")
            step_res = handle_refined_tool(
                "spike_gmsh_mesh_step",
                {"step_path": str(step), "mesh_options": {"order": 2, "algo": "delaunay"}},
                repo_root=REPO_ROOT,
                allowed_roots=(REPO_ROOT, tmp_path),
            )
        self.assertEqual(step_res["operation"], "gmsh-mesh-step")
        self.assertFalse(step_res["solved"])
        self.assertFalse(step_res["production_qualified"])
        self.assertLess(
            len(json.dumps(step_res, separators=(",", ":")).encode("utf-8")),
            MAX_MCP_RESULT_BYTES,
        )


if __name__ == "__main__":
    unittest.main()
