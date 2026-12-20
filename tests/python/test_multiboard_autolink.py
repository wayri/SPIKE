# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 wayri
"""End-to-end tests for Public SPIKE v0.5.0 multi-board Auto-Link, CLI, MCP & PI/SI."""
from __future__ import annotations

import argparse
import cmath
import math
from pathlib import Path
import sys
import unittest

STAGE_ROOT = Path(__file__).resolve().parents[2]
if str(STAGE_ROOT) not in sys.path:
    sys.path.insert(0, str(STAGE_ROOT))

from examples.multiboard.mezzanine_power_si.example_a_mezzanine import build_mezzanine_fixture, run_example_a
from examples.multiboard.harness_power_si.example_b_harness import build_harness_fixture, run_example_b
from python.spike_core.multiboard_autolink import (
    AUTOLINK_CONTRACT,
    awg_wire_resistance_ohm,
    define_board_link,
    define_harness_link,
    discover_multiboard_links,
)
from python.spike_core.multiboard_autolink_cli import (
    MCP_TOOL_DESCRIPTORS,
    handle_mcp_tool,
    register_cli_subparsers,
    run_cli_command,
)


class MultiboardAutolinkTests(unittest.TestCase):
    def test_awg_22_resistance_matches_astm_b258(self):
        # ASTM B258: 22 AWG solid annealed Cu at 20 C ~ 52.96 Ohm/km (13.24 mOhm for 250 mm).
        r_250mm = awg_wire_resistance_ohm(22.0, 250.0)
        self.assertAlmostEqual(r_250mm * 4.0, 0.05296, delta=0.0005)

    def test_example_a_mezzanine_autolink_ir_drop_and_spi_si(self):
        out = run_example_a()
        disc = out["discovered"]
        self.assertEqual(disc["contract"], AUTOLINK_CONTRACT)
        self.assertEqual(disc["proposal_count"], 1)
        prop = disc["proposals"][0]
        self.assertEqual(prop["kind"], "connector-mate")
        self.assertAlmostEqual(prop["distance_mm"], 8.5, places=4)
        self.assertTrue(prop["return_path_ok"])
        self.assertIn("SPI", prop["bus_families"])
        self.assertEqual(len(prop["pin_map"]), 10)
        self.assertGreater(prop["confidence"], 0.8)

        res = out["result"]
        dc = res["dc_pi"]
        self.assertEqual(dc["status"], "completed")
        nm_d = dc["node_map"]["daughter"]
        v = dc["native_result"]["data"]["node_voltage_v"]

        # Exact hand-calculated DC IR drop (each mate contact pair = 2 * 15 mOhm = 30 mOhm):
        # 5V: two parallel paths of (0.04 + 0.03 + 0.03) = 0.10 Ohm -> R_eq = 0.05 Ohm -> drop 0.05 V
        # 3V3: two parallel paths of (0.05 + 0.03 + 0.04) = 0.12 Ohm -> R_eq = 0.06 Ohm -> drop 0.09 V
        # GND: total return = 1.0 + 1.5 = 2.5 A through two parallel (0.02 + 0.03 + 0.02) = 0.07 Ohm
        # (R_gnd = 0.035 Ohm) in parallel with 4 SPI DC return paths (33 + 0.03 + 10k and 3x 50 + 0.03 + 10k).
        r_mate = 0.030
        g_gnd_ret = (1.0 / 0.035) + (1.0 / (33.0 + r_mate + 10_000.0)) + 3.0 * (1.0 / (50.0 + r_mate + 10_000.0))
        expected_gnd_bounce = 2.5 / g_gnd_ret
        v_gnd_bounce = v[nm_d["gnd_d"]]
        v_5v_local = v[nm_d["bus5"]] - v_gnd_bounce
        v_3v3_local = v[nm_d["bus3"]] - v_gnd_bounce
        self.assertAlmostEqual(v_gnd_bounce, expected_gnd_bounce, places=9)
        self.assertAlmostEqual(v[nm_d["bus5"]], 4.95, places=9)
        self.assertAlmostEqual(v[nm_d["bus3"]], 3.21, places=9)
        self.assertAlmostEqual(v_5v_local, 4.95 - expected_gnd_bounce, places=9)
        self.assertAlmostEqual(v_3v3_local, 3.21 - expected_gnd_bounce, places=9)

        # Inter-board SI AC check: SPI_SCK 33 Ohm driver + 30 mOhm mate into 10 kOhm || 100 pF.
        ac = res["ac_si"]
        self.assertEqual(ac["status"], "completed")
        ac_data = ac["native_result"]["data"]
        freqs = ac_data["frequency_hz"]
        sck_wave = ac_data["node_voltage_v"][nm_d["J2:7"]]
        mag_low = abs(complex(sck_wave["real"][0], sck_wave["imaginary"][0]))
        mag_high = abs(complex(sck_wave["real"][-1], sck_wave["imaginary"][-1]))
        self.assertAlmostEqual(mag_low, sck_wave["magnitude"][0], places=9)
        self.assertAlmostEqual(mag_high, sck_wave["magnitude"][-1], places=9)
        self.assertGreater(mag_low, 0.99)
        self.assertLess(mag_high, 0.5)
        self.assertEqual(len(freqs), 31)

    def test_example_b_harness_autolink_ir_drop_and_differential_can_si(self):
        out = run_example_b()
        disc = out["discovered"]
        self.assertEqual(disc["proposal_count"], 1)
        self.assertEqual(disc["proposals"][0]["kind"], "harness")
        self.assertTrue(disc["proposals"][0]["return_path_ok"])
        self.assertIn("CAN", disc["proposals"][0]["bus_families"])
        self.assertIn("UART", disc["proposals"][0]["bus_families"])

        r_wire = out["link"]["electrical_defaults"]["wire_resistance_ohm"]
        r_contact = 2.0 * 0.020  # 20 mOhm * 2 ends = 40 mOhm
        # Exact hand-calculated DC IR drop for 2.0 A load:
        # VBAT path: 0.05 + r_wire + 0.04 + 0.04
        # GND path:  (0.03 + r_wire + 0.04 + 0.02) in parallel with 2 UART DC paths (50 + r_wire + 0.04 + 10k).
        expected_vbat_drop = 2.0 * (0.05 + r_wire + r_contact + 0.04)
        g_gnd_ret = (1.0 / (0.03 + r_wire + r_contact + 0.02)) + 2.0 * (1.0 / (50.0 + r_wire + r_contact + 10_000.0))
        expected_gnd_bounce = 2.0 / g_gnd_ret
        dc = out["result"]["dc_pi"]
        self.assertEqual(dc["status"], "completed")
        nm_c = dc["node_map"]["ctrl"]
        v = dc["native_result"]["data"]["node_voltage_v"]
        self.assertAlmostEqual(v[nm_c["gnd_ctrl"]], expected_gnd_bounce, places=9)
        self.assertAlmostEqual(v[nm_c["vbat_load"]] - v[nm_c["gnd_ctrl"]], 12.0 - expected_vbat_drop - expected_gnd_bounce, places=9)

        # Differential CAN transfer at lowest frequency (100 kHz):
        # V_diff_src = 1.0 V, R_total = 2 * (30 + r_wire + 0.04) + 120 Ohm -> |V_diff_rx| ~ 120 / R_total
        ac = out["result"]["ac_si"]
        self.assertEqual(ac["status"], "completed")
        ac_data = ac["native_result"]["data"]
        vh_w = ac_data["node_voltage_v"][nm_c["J20:3"]]
        vl_w = ac_data["node_voltage_v"][nm_c["J20:4"]]
        vh_c = complex(vh_w["real"][0], vh_w["imaginary"][0])
        vl_c = complex(vl_w["real"][0], vl_w["imaginary"][0])
        v_diff_rx = abs(vh_c - vl_c)
        expected_diff = 120.0 / (2.0 * (30.0 + r_wire + r_contact) + 120.0)
        self.assertAlmostEqual(v_diff_rx, expected_diff, delta=0.005)

    def test_pin_modes_and_mcp_cli_adapters(self):
        asm, designs = build_mezzanine_fixture()
        mate_rev = define_board_link(asm, designs, "carrier:J1", "daughter:J2", pin_mode="reversed")
        self.assertEqual(mate_rev["pin_map"]["1"], "10")
        mate_ov = define_board_link(
            asm, designs, "carrier:J1", "daughter:J2", pin_mode="explicit", pin_overrides={"1": "1", "5": "5"}
        )
        self.assertEqual(mate_ov["pin_map"], {"1": "1", "5": "5"})
        self.assertTrue(mate_ov["return_path_ok"])

        self.assertEqual(len(MCP_TOOL_DESCRIPTORS), 3)
        mcp_out = handle_mcp_tool("spike_multiboard_autolink", {"assembly": asm, "designs": designs, "apply": True})
        self.assertIn("applied_assembly", mcp_out)
        self.assertEqual(len(mcp_out["applied_link_models"]), 1)

        parser = argparse.ArgumentParser()
        sub = parser.add_subparsers(dest="command", required=True)
        register_cli_subparsers(sub)
        parsed = parser.parse_args([
            "multiboard-link", "--assembly", "a.json", "--designs", "d.json",
            "--endpoint-a", "carrier:J1", "--endpoint-b", "daughter:J2",
            "--kind", "harness", "--wire-awg", "20", "--length-mm", "150",
        ])
        self.assertEqual(parsed.command, "multiboard-link")
        self.assertEqual(parsed.wire_awg, 20.0)
        self.assertIsNotNone(run_cli_command)


if __name__ == "__main__":
    unittest.main()
