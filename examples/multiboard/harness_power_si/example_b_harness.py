# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 wayri
"""Example B: Battery/PSU Board -> 6-pin 22 AWG 250 mm Harness -> Controller Board.

Auto-links via normalized net/CAN/UART bus matching despite 250 mm board
separation, then solves coupled end-to-end harness + dual-board DC IR drop
AND differential CAN AC/SI transfer.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from python.spike_core.multiboard_autolink import (
    apply_autolink_proposals,
    define_harness_link,
    discover_multiboard_links,
    solve_multiboard_pi_si,
)


def _frame(frame_id: str, tx_mm: float, ty_mm: float = 0.0, tz_mm: float = 0.0) -> dict[str, Any]:
    return {
        "frame_id": frame_id,
        "parent_frame_id": "assembly",
        "transform": [
            1.0, 0.0, 0.0, tx_mm,
            0.0, 1.0, 0.0, ty_mm,
            0.0, 0.0, 1.0, tz_mm,
            0.0, 0.0, 0.0, 1.0,
        ],
    }


def _make_design(design_id: str, conn_ref: str, conn_xy: list[float], pin_nets: dict[str, str]) -> dict[str, Any]:
    net_names = sorted(set(pin_nets.values()))
    nets = [{"id": f"n_{i + 1}", "name": name} for i, name in enumerate(net_names)]
    name_to_id = {n["name"]: n["id"] for n in nets}
    pins = [{"id": f"p_{k}", "number": k} for k in pin_nets]
    pads = [
        {"id": f"pad_{k}", "component_id": f"c_{conn_ref}", "pin_id": f"p_{k}", "net_id": name_to_id[v], "name": k}
        for k, v in pin_nets.items()
    ]
    return {
        "id": design_id,
        "name": design_id,
        "nets": nets,
        "components": [{"id": f"c_{conn_ref}", "reference": conn_ref, "position_mm": conn_xy}],
        "pins": pins,
        "pads": pads,
    }


def build_harness_fixture() -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    psu_pins = {"1": "VBAT", "2": "PGND", "3": "CAN_H", "4": "CAN_L", "5": "UART_TX", "6": "UART_RX"}
    ctrl_pins = {"1": "VBAT", "2": "GND", "3": "CAN_H", "4": "CAN_L", "5": "UART_TX", "6": "UART_RX"}
    assembly = {
        "assembly_id": "asm-psu-controller-harness",
        "name": "PSU to Controller 22 AWG Harness Assembly",
        "boards": [
            {"id": "psu", "name": "Battery PSU Board", "design_id": "des-psu", "frame": _frame("f-psu", 0.0)},
            {"id": "ctrl", "name": "Controller Board", "design_id": "des-ctrl", "frame": _frame("f-ctrl", 250.0)},
        ],
    }
    designs = {
        "des-psu": _make_design("des-psu", "J10", [50.0, 20.0], psu_pins),
        "des-ctrl": _make_design("des-ctrl", "J20", [0.0, 20.0], ctrl_pins),
    }
    return assembly, designs


def run_example_b(export_dir: Path | None = None) -> dict[str, Any]:
    assembly, designs = build_harness_fixture()
    discovered = discover_multiboard_links(assembly, designs, max_mate_distance_mm=15.0, include_harnesses=True)
    # Build explicit 22 AWG 250 mm harness link matching the discovered pair cleanly.
    link = define_harness_link(
        assembly,
        designs,
        "psu:J10",
        "ctrl:J20",
        pin_mode="auto",
        wire_awg=22.0,
        length_mm=250.0,
        contact_resistance_mohm=20.0,
        inductance_nh_per_m=600.0,
        capacitance_pf_per_m=80.0,
        link_id="harness-22awg-250mm",
    )
    updated_asm, link_models = apply_autolink_proposals(assembly, [link], designs=designs)

    # PSU: 12.0 V battery, 50 mOhm board trace; differential CAN driver (+/-0.5 V AC -> 1.0 V diff).
    psu_elements = [
        {"id": "vbat", "type": "voltage_source", "positive_node": "bat_p", "negative_node": "gnd_psu", "dc_value": 12.0, "ac_magnitude": 0.0},
        {"id": "rp_bat", "type": "resistor", "positive_node": "bat_p", "negative_node": "J10:1", "resistance_ohm": 0.05},
        {"id": "rp_gnd", "type": "resistor", "positive_node": "gnd_psu", "negative_node": "J10:2", "resistance_ohm": 0.03},
        {"id": "v_canp", "type": "voltage_source", "positive_node": "can_txp", "negative_node": "gnd_psu", "dc_value": 0.0, "ac_magnitude": 0.5, "ac_phase_deg": 0.0},
        {"id": "v_cann", "type": "voltage_source", "positive_node": "can_txn", "negative_node": "gnd_psu", "dc_value": 0.0, "ac_magnitude": 0.5, "ac_phase_deg": 180.0},
        {"id": "rc_h", "type": "resistor", "positive_node": "can_txp", "negative_node": "J10:3", "resistance_ohm": 30.0},
        {"id": "rc_l", "type": "resistor", "positive_node": "can_txn", "negative_node": "J10:4", "resistance_ohm": 30.0},
        {"id": "ru_tx", "type": "resistor", "positive_node": "gnd_psu", "negative_node": "J10:5", "resistance_ohm": 50.0},
        {"id": "ru_rx", "type": "resistor", "positive_node": "gnd_psu", "negative_node": "J10:6", "resistance_ohm": 50.0},
    ]
    # Controller: 2.0 A load + 40 mOhm VBAT / 20 mOhm GND traces + 120 Ohm split CAN termination!
    ctrl_elements = [
        {"id": "rc_bat", "type": "resistor", "positive_node": "J20:1", "negative_node": "vbat_load", "resistance_ohm": 0.04},
        {"id": "load", "type": "current_source", "positive_node": "vbat_load", "negative_node": "gnd_ctrl", "dc_value": 2.0, "ac_magnitude": 0.0},
        {"id": "rc_gnd", "type": "resistor", "positive_node": "J20:2", "negative_node": "gnd_ctrl", "resistance_ohm": 0.02},
        {"id": "r_term", "type": "resistor", "positive_node": "J20:3", "negative_node": "J20:4", "resistance_ohm": 120.0},
        {"id": "rt_tx", "type": "resistor", "positive_node": "J20:5", "negative_node": "gnd_ctrl", "resistance_ohm": 10_000.0},
        {"id": "rt_rx", "type": "resistor", "positive_node": "J20:6", "negative_node": "gnd_ctrl", "resistance_ohm": 10_000.0},
    ]

    result = solve_multiboard_pi_si(
        assembly=updated_asm,
        board_models=[
            {"board_id": "psu", "elements": psu_elements},
            {"board_id": "ctrl", "elements": ctrl_elements},
        ],
        link_models=link_models,
        ground={"board_id": "psu", "node": "gnd_psu"},
        ac_analysis={"mode": "ac", "start_hz": 1e5, "stop_hz": 5e7, "points": 25, "scale": "log"},
        designs=designs,
        trace_net_seed=("psu", "n_1"),
    )

    if export_dir is not None:
        export_dir.mkdir(parents=True, exist_ok=True)
        (export_dir / "harness_assembly.json").write_text(json.dumps(assembly, indent=2), encoding="utf-8")
        (export_dir / "harness_designs.json").write_text(json.dumps(designs, indent=2), encoding="utf-8")
        (export_dir / "harness_applied.json").write_text(json.dumps(updated_asm, indent=2), encoding="utf-8")
    return {"discovered": discovered, "link": link, "result": result}


if __name__ == "__main__":
    out = run_example_b(Path(__file__).parent)
    dc = out["result"]["dc_pi"]
    nm = dc["node_map"]["ctrl"]
    v = dc["native_result"]["data"]["node_voltage_v"]
    print(f"Example B wire R={out['link']['electrical_defaults']['wire_resistance_ohm'] * 1e3:.3f} mOhm")
    print(f"  VBAT at controller load: {v[nm['vbat_load']] - v[nm['gnd_ctrl']]:.6f} V (GND bounce={v[nm['gnd_ctrl']]:.6f} V)")
