# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 wayri
"""Round-trip and CLI/MCP helper tests for native v3 .spike package I/O."""
from __future__ import annotations

import argparse
import tempfile
import unittest
from pathlib import Path

from python.spike_core.project_package import PROJECT_FORMAT_V3, ProjectPackageError, read_spike_package
from python.spike_core.spike_package_io import (
    add_out_spike_argument,
    build_step_model_entry,
    coerce_spider_v2,
    maybe_write_cli_spike_package,
    maybe_write_mcp_spike_package,
    verify_spike_package,
    write_spike_project,
    write_spike_result_bundle,
)


def _sample_lightweight_board(design_id: str, conn_ref: str) -> dict:
    return {
        "id": design_id,
        "name": f"Board {design_id}",
        "nets": [{"id": "n1", "name": "+5V"}, {"id": "n2", "name": "GND"}],
        "components": [{"id": f"c_{conn_ref}", "reference": conn_ref, "position_mm": [10.0, 15.0]}],
        "pins": [{"id": "p1", "number": "1"}, {"id": "p2", "number": "2"}],
        "pads": [
            {"id": "pad1", "component_id": f"c_{conn_ref}", "pin_id": "p1", "net_id": "n1", "name": "1"},
            {"id": "pad2", "component_id": f"c_{conn_ref}", "pin_id": "p2", "net_id": "n2", "name": "2"},
        ],
    }


class SpikePackageIoTests(unittest.TestCase):
    def test_multiboard_portable_project_and_result_bundle_round_trip(self) -> None:
        carrier = coerce_spider_v2(_sample_lightweight_board("des-carrier", "J1"))
        daughter = coerce_spider_v2(_sample_lightweight_board("des-daughter", "J2"))
        assembly = {
            "assembly_id": "asm-test-hat",
            "name": "Test Mezzanine",
            "boards": [
                {
                    "id": "b1", "name": "Carrier", "design_id": "des-carrier",
                    "frame": {"frame_id": "f1", "parent_frame_id": "assembly", "transform": [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]},
                },
                {
                    "id": "b2", "name": "Daughter", "design_id": "des-daughter",
                    "frame": {"frame_id": "f2", "parent_frame_id": "assembly", "transform": [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 8.5, 0, 0, 0, 1]},
                },
            ],
        }
        with tempfile.TemporaryDirectory(prefix="spike-pkg-io-") as tmp:
            root = Path(tmp)
            proj_path = root / "mezzanine.spike"
            rec = write_spike_project(
                proj_path,
                name="Mezzanine Test",
                design=carrier,
                assembly_ir=assembly,
                assembly_designs=[carrier, daughter],
                results={"contract": "spike/results-index/v1", "latest_result": {"vdrop_mv": 42.5}},
            )
            self.assertEqual(rec["format"], PROJECT_FORMAT_V3)
            self.assertEqual(rec["profile"], "portable_project")

            ver = verify_spike_package(proj_path, require_results=True)
            self.assertTrue(ver["ok"])
            self.assertTrue(ver["has_assembly"])
            self.assertEqual(ver["board_count"], 2)
            self.assertIn("design/assembly-ir.json", ver["members"])
            self.assertIn("design/assembly-designs.json", ver["members"])

            bundle_path = root / "bundle.spike"
            brec = write_spike_result_bundle(
                bundle_path,
                name="Result Bundle",
                design=carrier,
                results={"contract": "spike/results-index/v1", "latest_result": {"s11_db": -25.1}},
            )
            self.assertEqual(brec["profile"], "result_bundle")
            opened = read_spike_package(bundle_path)
            self.assertEqual(opened.manifest["profile"], "result_bundle")
            self.assertEqual(opened.payload["results"]["latest_result"]["s11_db"], -25.1)

    def test_step_model_embedding_and_cli_mcp_helpers(self) -> None:
        design = coerce_spider_v2(_sample_lightweight_board("des-rf", "J1"))
        with tempfile.TemporaryDirectory(prefix="spike-pkg-io-") as tmp:
            root = Path(tmp)
            step_file = root / "reflector.step"
            step_file.write_text("ISO-10303-21;\nHEADER;\nENDSEC;\nDATA;\nENDSEC;\nEND-ISO-10303-21;\n", encoding="utf-8")
            model_entry, model_bytes = build_step_model_entry(step_file, model_id="m1")

            parser = argparse.ArgumentParser()
            add_out_spike_argument(parser)
            cli_out = root / "cli_out.spike"
            args = parser.parse_args(["--out-spike", str(cli_out), "--spike-profile", "result_bundle"])
            cli_rec = maybe_write_cli_spike_package(
                args,
                name="CLI RF Run",
                design=design,
                results={"contract": "spike/results-index/v1", "latest_result": {"peak_dir_dbi": 7.03}},
                models=[model_entry],
                model_artifacts=model_bytes,
            )
            self.assertIsNotNone(cli_rec)
            ver = verify_spike_package(cli_out, require_results=True)
            self.assertEqual(ver["model_count"], 1)
            self.assertIn("models/artifacts/reflector.step", ver["members"])

            mcp_out = root / "mcp_out.spike"
            mcp_rec = maybe_write_mcp_spike_package(
                {"out_spike_path": str(mcp_out)},
                name="MCP Thermal Run",
                design=design,
                results={"contract": "spike/results-index/v1", "latest_result": {"t_max_c": 62.5}},
            )
            self.assertIsNotNone(mcp_rec)
            self.assertTrue(verify_spike_package(mcp_out, require_results=True)["ok"])

            with self.assertRaises(ProjectPackageError):
                maybe_write_mcp_spike_package(
                    {"out_spike_path": str(root / "bad.json")},
                    name="Bad Extension",
                    design=design,
                    results={"latest_result": {}},
                )


if __name__ == "__main__":
    unittest.main()
