# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 wayri
"""CLI & MCP adapter helpers for Multi-Board Auto-Link, Link Definition & PI/SI.

Public-clean Apache-2.0 adapter ready for registration inside `cli.py` and
`mcp_server.py` in BOTH flat `D:\\SPIKE` and nested `D:\\EKIPS`.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Mapping

from .multiboard_autolink import (
    apply_autolink_proposals,
    define_board_link,
    define_harness_link,
    discover_multiboard_links,
    solve_multiboard_pi_si,
)

MCP_TOOL_DESCRIPTORS: list[dict[str, Any]] = [
    {
        "name": "spike_multiboard_autolink",
        "description": "Auto-discover board-to-board connector mates and wire harnesses across a multi-board assembly.",
        "inputSchema": {
            "type": "object",
            "required": ["assembly", "designs"],
            "properties": {
                "assembly": {"type": "object"},
                "designs": {"type": "object"},
                "max_mate_distance_mm": {"type": "number", "default": 15.0},
                "include_harnesses": {"type": "boolean", "default": True},
                "min_confidence": {"type": "number", "default": 0.45},
                "apply": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "spike_multiboard_link",
        "description": "Declaratively define a board-to-board connector mate or inter-board wire harness link.",
        "inputSchema": {
            "type": "object",
            "required": ["assembly", "designs", "endpoint_a", "endpoint_b", "kind"],
            "properties": {
                "assembly": {"type": "object"},
                "designs": {"type": "object"},
                "endpoint_a": {"type": "string"},
                "endpoint_b": {"type": "string"},
                "kind": {"enum": ["mate", "connector-mate", "harness"]},
                "pin_mode": {"enum": ["auto", "straight", "reversed", "by_net", "explicit"], "default": "auto"},
                "pin_overrides": {"type": "object"},
                "wire_awg": {"type": "number", "default": 22.0},
                "length_mm": {"type": "number", "default": 250.0},
                "contact_resistance_mohm": {"type": "number"},
                "z0_ohm": {"type": "number"},
                "apply": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "spike_multiboard_pi_si",
        "description": "Execute coupled inter-board DC IR drop and optional AC/SI transfer solve across linked boards.",
        "inputSchema": {
            "type": "object",
            "required": ["assembly", "board_models", "link_models", "ground"],
            "properties": {
                "assembly": {"type": "object"},
                "board_models": {"type": "array"},
                "link_models": {"type": "array"},
                "ground": {"type": "object"},
                "ac_analysis": {"type": "object"},
            },
        },
    },
]


def handle_mcp_tool(name: str, arguments: Mapping[str, Any]) -> dict[str, Any]:
    """Dispatch `spike_multiboard_*` MCP tool requests cleanly."""
    if name == "spike_multiboard_autolink":
        result = discover_multiboard_links(
            arguments["assembly"],
            arguments["designs"],
            max_mate_distance_mm=float(arguments.get("max_mate_distance_mm", 15.0)),
            include_harnesses=bool(arguments.get("include_harnesses", True)),
            min_confidence=float(arguments.get("min_confidence", 0.45)),
        )
        if arguments.get("apply") and result["proposals"]:
            updated_asm, link_models = apply_autolink_proposals(
                arguments["assembly"], result["proposals"], designs=arguments["designs"]
            )
            result["applied_assembly"] = updated_asm
            result["applied_link_models"] = link_models
        return result
    if name == "spike_multiboard_link":
        kind = str(arguments["kind"]).lower()
        pin_mode = str(arguments.get("pin_mode", "auto"))
        overrides = arguments.get("pin_overrides")
        if kind in {"mate", "connector-mate"}:
            prop = define_board_link(
                arguments["assembly"],
                arguments["designs"],
                arguments["endpoint_a"],
                arguments["endpoint_b"],
                pin_mode=pin_mode,
                pin_overrides=overrides,
                contact_resistance_mohm=float(arguments.get("contact_resistance_mohm", 15.0)),
                z0_ohm=float(arguments.get("z0_ohm", 50.0)),
            )
        elif kind == "harness":
            prop = define_harness_link(
                arguments["assembly"],
                arguments["designs"],
                arguments["endpoint_a"],
                arguments["endpoint_b"],
                pin_mode=pin_mode,
                pin_overrides=overrides,
                wire_awg=float(arguments.get("wire_awg", 22.0)),
                length_mm=float(arguments.get("length_mm", 250.0)),
                contact_resistance_mohm=float(arguments.get("contact_resistance_mohm", 20.0)),
                z0_ohm=float(arguments.get("z0_ohm", 100.0)),
            )
        else:
            raise ValueError(f"Unsupported link kind {kind!r}.")
        out: dict[str, Any] = {"proposal": prop}
        if arguments.get("apply"):
            updated_asm, link_models = apply_autolink_proposals(
                arguments["assembly"], [prop], designs=arguments["designs"]
            )
            out["applied_assembly"] = updated_asm
            out["applied_link_models"] = link_models
        return out
    if name == "spike_multiboard_pi_si":
        return solve_multiboard_pi_si(
            assembly=arguments["assembly"],
            board_models=arguments["board_models"],
            link_models=arguments["link_models"],
            ground=arguments["ground"],
            ac_analysis=arguments.get("ac_analysis"),
        )
    raise ValueError(f"Unknown multiboard MCP tool: {name!r}.")


def register_cli_subparsers(subparsers: Any) -> None:
    """Register `multiboard-autolink`, `multiboard-link`, and `multiboard-pi-si` subcommands."""
    p_auto = subparsers.add_parser("multiboard-autolink", help="Auto-discover inter-board mates & harnesses.")
    p_auto.add_argument("--assembly", required=True, type=Path)
    p_auto.add_argument("--designs", required=True, type=Path)
    p_auto.add_argument("--max-mate-distance-mm", type=float, default=15.0)
    p_auto.add_argument("--min-confidence", type=float, default=0.45)
    p_auto.add_argument("--no-harnesses", action="store_true")
    p_auto.add_argument("--apply", action="store_true")
    p_auto.add_argument("--output", type=Path)

    p_link = subparsers.add_parser("multiboard-link", help="Define a board-to-board mate or wire harness link.")
    p_link.add_argument("--assembly", required=True, type=Path)
    p_link.add_argument("--designs", required=True, type=Path)
    p_link.add_argument("--endpoint-a", required=True)
    p_link.add_argument("--endpoint-b", required=True)
    p_link.add_argument("--kind", choices=["mate", "connector-mate", "harness"], required=True)
    p_link.add_argument("--pin-mode", choices=["auto", "straight", "reversed", "by_net", "explicit"], default="auto")
    p_link.add_argument("--pin-overrides", help="Optional JSON object mapping pinA->pinB.")
    p_link.add_argument("--wire-awg", type=float, default=22.0)
    p_link.add_argument("--length-mm", type=float, default=250.0)
    p_link.add_argument("--contact-resistance-mohm", type=float)
    p_link.add_argument("--apply", action="store_true")
    p_link.add_argument("--output", type=Path)

    p_run = subparsers.add_parser("multiboard-pi-si", help="Run coupled inter-board DC IR drop and AC/SI solve.")
    p_run.add_argument("--request", required=True, type=Path)
    p_run.add_argument("--output", type=Path)


def run_cli_command(args: argparse.Namespace) -> dict[str, Any]:
    """Execute one registered multiboard CLI command and optionally write JSON output."""
    cmd = args.command
    if cmd == "multiboard-autolink":
        payload = {
            "assembly": json.loads(args.assembly.read_text(encoding="utf-8")),
            "designs": json.loads(args.designs.read_text(encoding="utf-8")),
            "max_mate_distance_mm": args.max_mate_distance_mm,
            "min_confidence": args.min_confidence,
            "include_harnesses": not args.no_harnesses,
            "apply": bool(args.apply),
        }
        result = handle_mcp_tool("spike_multiboard_autolink", payload)
    elif cmd == "multiboard-link":
        payload = {
            "assembly": json.loads(args.assembly.read_text(encoding="utf-8")),
            "designs": json.loads(args.designs.read_text(encoding="utf-8")),
            "endpoint_a": args.endpoint_a,
            "endpoint_b": args.endpoint_b,
            "kind": args.kind,
            "pin_mode": args.pin_mode,
            "wire_awg": args.wire_awg,
            "length_mm": args.length_mm,
            "apply": bool(args.apply),
        }
        if args.pin_overrides:
            payload["pin_overrides"] = json.loads(args.pin_overrides)
        if args.contact_resistance_mohm is not None:
            payload["contact_resistance_mohm"] = args.contact_resistance_mohm
        result = handle_mcp_tool("spike_multiboard_link", payload)
    elif cmd == "multiboard-pi-si":
        req = json.loads(args.request.read_text(encoding="utf-8"))
        result = handle_mcp_tool("spike_multiboard_pi_si", req)
    else:
        raise ValueError(f"Unsupported command {cmd!r}.")

    if getattr(args, "output", None):
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SPIKE multi-board Auto-Link & PI/SI CLI")
    sub = parser.add_subparsers(dest="command", required=True)
    register_cli_subparsers(sub)
    args = parser.parse_args(argv)
    result = run_cli_command(args)
    if not getattr(args, "output", None):
        print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "MCP_TOOL_DESCRIPTORS",
    "handle_mcp_tool",
    "main",
    "register_cli_subparsers",
    "run_cli_command",
]
