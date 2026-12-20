# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 wayri
"""Example A: Stacked Mezzanine / HAT (Power Carrier -> 10-pin Header -> Compute Daughterboard).

Auto-links via 3D proximity (8.5 mm board-to-board stack height) and normalized
net/SPI bus matching, then solves coupled inter-board DC IR drop (incl. header
contact drop & GND return bounce) AND inter-board SPI AC/SI transfer.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from python.spike_core.multiboard_autolink import (
    apply_autolink_proposals,
    discover_multiboard_links,
    solve_multiboard_pi_si,
)


def _identity_frame(frame_id: str, tz_mm: float = 0.0) -> dict[str, Any]:
    return {
        "frame_id": frame_id,
        "parent_frame_id": "assembly",
        "transform": [
            1.0, 0.0, 0.0, 0.0,
            0.0, 1.0, 0.0, 0.0,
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


def build_mezzanine_fixture() -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    carrier_pins = {
        "1": "+5V", "2": "+5V", "3": "+3V3", "4": "+3V3",
        "5": "GND", "6": "GND", "7": "SPI_SCK", "8": "SPI_MOSI",
        "9": "SPI_MISO", "10": "SPI_CS",
    }
    daughter_pins = {
        "1": "5V0", "2": "5V0", "3": "3.3V", "4": "3.3V",
        "5": "DGND", "6": "DGND", "7": "SPI_SCK", "8": "SPI_MOSI",
        "9": "SPI_MISO", "10": "SPI_CS",
    }
    assembly = {
        "assembly_id": "asm-mezzanine-hat",
        "name": "Stacked Mezzanine HAT Assembly",
        "boards": [
            {"id": "carrier", "name": "Power Carrier", "design_id": "des-carrier", "frame": _identity_frame("f-carrier", 0.0)},
            {"id": "daughter", "name": "Compute Daughterboard", "design_id": "des-daughter", "frame": _identity_frame("f-daughter", 8.5)},
        ],
    }
    designs = {
        "des-carrier": _make_design("des-carrier", "J1", [25.0, 12.0], carrier_pins),
        "des-daughter": _make_design("des-daughter", "J2", [25.0, 12.0], daughter_pins),
    }
    return assembly, designs


def run_example_a(export_dir: Path | None = None) -> dict[str, Any]:
    assembly, designs = build_mezzanine_fixture()
    discovered = discover_multiboard_links(assembly, designs, max_mate_distance_mm=15.0)
    updated_asm, link_models = apply_autolink_proposals(assembly, discovered["proposals"], designs=designs)

    # Carrier VRM models: 5V (20 mOhm feed) + 3V3 (25 mOhm feed) + GND (10 mOhm plane) + SPI driver (33 Ohm).
    # Daughterboard models: 5V load (1.0 A), 3V3 load (1.5 A) with trace resistance + GND return + 100 pF/10k SPI rx.
    carrier_elements: list[dict[str, Any]] = [
        {"id": "v5", "type": "voltage_source", "positive_node": "v5_src", "negative_node": "gnd_ref", "dc_value": 5.0, "ac_magnitude": 0.0},
        {"id": "r5_1", "type": "resistor", "positive_node": "v5_src", "negative_node": "J1:1", "resistance_ohm": 0.04},
        {"id": "r5_2", "type": "resistor", "positive_node": "v5_src", "negative_node": "J1:2", "resistance_ohm": 0.04},
        {"id": "v3", "type": "voltage_source", "positive_node": "v3_src", "negative_node": "gnd_ref", "dc_value": 3.3, "ac_magnitude": 0.0},
        {"id": "r3_3", "type": "resistor", "positive_node": "v3_src", "negative_node": "J1:3", "resistance_ohm": 0.05},
        {"id": "r3_4", "type": "resistor", "positive_node": "v3_src", "negative_node": "J1:4", "resistance_ohm": 0.05},
        {"id": "rg_5", "type": "resistor", "positive_node": "gnd_ref", "negative_node": "J1:5", "resistance_ohm": 0.02},
        {"id": "rg_6", "type": "resistor", "positive_node": "gnd_ref", "negative_node": "J1:6", "resistance_ohm": 0.02},
        {"id": "v_spi", "type": "voltage_source", "positive_node": "spi_tx", "negative_node": "gnd_ref", "dc_value": 0.0, "ac_magnitude": 1.0, "ac_phase_deg": 0.0},
        {"id": "rs_sck", "type": "resistor", "positive_node": "spi_tx", "negative_node": "J1:7", "resistance_ohm": 33.0},
        {"id": "rs_mosi", "type": "resistor", "positive_node": "gnd_ref", "negative_node": "J1:8", "resistance_ohm": 50.0},
        {"id": "rs_miso", "type": "resistor", "positive_node": "gnd_ref", "negative_node": "J1:9", "resistance_ohm": 50.0},
        {"id": "rs_cs", "type": "resistor", "positive_node": "gnd_ref", "negative_node": "J1:10", "resistance_ohm": 50.0},
    ]
    daughter_elements: list[dict[str, Any]] = [
        {"id": "rb5_1", "type": "resistor", "positive_node": "J2:1", "negative_node": "bus5", "resistance_ohm": 0.03},
        {"id": "rb5_2", "type": "resistor", "positive_node": "J2:2", "negative_node": "bus5", "resistance_ohm": 0.03},
        {"id": "load5", "type": "current_source", "positive_node": "bus5", "negative_node": "gnd_d", "dc_value": 1.0, "ac_magnitude": 0.0},
        {"id": "rb3_3", "type": "resistor", "positive_node": "J2:3", "negative_node": "bus3", "resistance_ohm": 0.04},
        {"id": "rb3_4", "type": "resistor", "positive_node": "J2:4", "negative_node": "bus3", "resistance_ohm": 0.04},
        {"id": "load3", "type": "current_source", "positive_node": "bus3", "negative_node": "gnd_d", "dc_value": 1.5, "ac_magnitude": 0.0},
        {"id": "rbg_5", "type": "resistor", "positive_node": "J2:5", "negative_node": "gnd_d", "resistance_ohm": 0.02},
        {"id": "rbg_6", "type": "resistor", "positive_node": "J2:6", "negative_node": "gnd_d", "resistance_ohm": 0.02},
        {"id": "rt_sck", "type": "resistor", "positive_node": "J2:7", "negative_node": "gnd_d", "resistance_ohm": 10_000.0},
        {"id": "ct_sck", "type": "capacitor", "positive_node": "J2:7", "negative_node": "gnd_d", "capacitance_f": 100e-12},
        {"id": "rt_mosi", "type": "resistor", "positive_node": "J2:8", "negative_node": "gnd_d", "resistance_ohm": 10_000.0},
        {"id": "rt_miso", "type": "resistor", "positive_node": "J2:9", "negative_node": "gnd_d", "resistance_ohm": 10_000.0},
        {"id": "rt_cs", "type": "resistor", "positive_node": "J2:10", "negative_node": "gnd_d", "resistance_ohm": 10_000.0},
    ]

    result = solve_multiboard_pi_si(
        assembly=updated_asm,
        board_models=[
            {"board_id": "carrier", "elements": carrier_elements},
            {"board_id": "daughter", "elements": daughter_elements},
        ],
        link_models=link_models,
        ground={"board_id": "carrier", "node": "gnd_ref"},
        ac_analysis={"mode": "ac", "start_hz": 1e5, "stop_hz": 1e8, "points": 31, "scale": "log"},
        designs=designs,
        trace_net_seed=("carrier", "n_1"),
    )

    if export_dir is not None:
        export_dir.mkdir(parents=True, exist_ok=True)
        (export_dir / "mezzanine_assembly.json").write_text(json.dumps(assembly, indent=2), encoding="utf-8")
        (export_dir / "mezzanine_designs.json").write_text(json.dumps(designs, indent=2), encoding="utf-8")
        (export_dir / "mezzanine_applied.json").write_text(json.dumps(updated_asm, indent=2), encoding="utf-8")
    return {"discovered": discovered, "result": result}


if __name__ == "__main__":
    out = run_example_a(Path(__file__).parent)
    dc = out["result"]["dc_pi"]
    nm = dc["node_map"]["daughter"]
    v = dc["native_result"]["data"]["node_voltage_v"]
    print(f"Example A proposals={out['discovered']['proposal_count']} kind={out['discovered']['proposals'][0]['kind']}")
    print(f"  5V rail at daughter load: {v[nm['bus5']] - v[nm['gnd_d']]:.6f} V (GND bounce={v[nm['gnd_d']]:.6f} V)")
    print(f"  3V3 rail at daughter load: {v[nm['bus3']] - v[nm['gnd_d']]:.6f} V")
