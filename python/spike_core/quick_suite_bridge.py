# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 wayri
"""WayriCAD Quick Suite parity bridge for Public SPIKE CLI and MCP.

Exposes clean Quick-Suite-parity entrypoints (``quick-pi``, ``quick-therm``,
``quick-emerge``, ``quick-si``, ``quick-trace-z0``, ``quick-multiboard``)
wrapping Public SPIKE's existing solvers and quasi-static analytical Z0 models.
Zero fabricated/mock solver outputs; honest provenance on every result.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Mapping

PROTOCOL_PROFILES: tuple[dict[str, Any], ...] = (
    {"id": "i2c-standard", "family": "I2C", "topology": "single-ended", "rate": "100 kHz"},
    {"id": "i2c-fast", "family": "I2C", "topology": "single-ended", "rate": "400 kHz"},
    {"id": "i2c-fast-plus", "family": "I2C", "topology": "single-ended", "rate": "1 MHz"},
    {"id": "spi", "family": "SPI", "topology": "synchronous-bus", "rate": "device-defined"},
    {"id": "uart", "family": "UART", "topology": "single-ended", "rate": "device-defined"},
    {"id": "i2s-tdm", "family": "I2S-TDM", "topology": "synchronous-bus", "rate": "device-defined"},
    {"id": "parallel-gpio", "family": "GPIO", "topology": "synchronous-bus", "rate": "device-defined"},
    {"id": "sdio", "family": "SDIO", "topology": "synchronous-bus", "rate": "device-defined"},
    {"id": "can-classic", "family": "CAN", "topology": "differential", "rate": "1 Mbps", "nominal_zdiff_ohm": 120.0},
    {"id": "lvds", "family": "LVDS", "topology": "differential", "rate": "generic", "nominal_zdiff_ohm": 100.0},
    {"id": "serdes-nrz", "family": "SerDes", "topology": "differential", "rate": "generic", "nominal_zdiff_ohm": 100.0},
    {"id": "pci-33", "family": "PCI", "topology": "synchronous-bus", "rate": "33 MHz"},
    {"id": "pcie-gen1", "family": "PCIe", "topology": "differential", "rate": "2.5 GT/s", "nominal_zdiff_ohm": 85.0},
    {"id": "pcie-gen2", "family": "PCIe", "topology": "differential", "rate": "5.0 GT/s", "nominal_zdiff_ohm": 85.0},
    {"id": "pcie-gen3", "family": "PCIe", "topology": "differential", "rate": "8.0 GT/s", "nominal_zdiff_ohm": 85.0},
    {"id": "pcie-gen4", "family": "PCIe", "topology": "differential", "rate": "16.0 GT/s", "nominal_zdiff_ohm": 85.0},
    {"id": "sata-1-5", "family": "SATA", "topology": "differential", "rate": "1.5 Gbps", "nominal_zdiff_ohm": 100.0},
    {"id": "sata-3", "family": "SATA", "topology": "differential", "rate": "3.0 Gbps", "nominal_zdiff_ohm": 100.0},
    {"id": "sata-6", "family": "SATA", "topology": "differential", "rate": "6.0 Gbps", "nominal_zdiff_ohm": 100.0},
    {"id": "usb2-fs", "family": "USB", "topology": "differential", "rate": "12 Mbps", "nominal_zdiff_ohm": 90.0},
    {"id": "usb2-hs", "family": "USB", "topology": "differential", "rate": "480 Mbps", "nominal_zdiff_ohm": 90.0},
    {"id": "usb3-gen1", "family": "USB", "topology": "differential", "rate": "5 Gbps", "nominal_zdiff_ohm": 90.0},
    {"id": "usb3-gen2", "family": "USB", "topology": "differential", "rate": "10 Gbps", "nominal_zdiff_ohm": 90.0},
    {"id": "ddr3", "family": "DDR", "topology": "synchronous-bus", "rate": "1600 MT/s", "nominal_z0_ohm": 50.0},
    {"id": "ddr4", "family": "DDR", "topology": "synchronous-bus", "rate": "2400 MT/s", "nominal_z0_ohm": 48.0},
    {"id": "ddr5", "family": "DDR", "topology": "synchronous-bus", "rate": "4800 MT/s", "nominal_z0_ohm": 45.0},
    {"id": "rgmii", "family": "Ethernet", "topology": "synchronous-bus", "rate": "125 MHz", "nominal_z0_ohm": 50.0},
    {"id": "sgmii", "family": "Ethernet", "topology": "differential", "rate": "1.25 Gbps", "nominal_zdiff_ohm": 100.0},
    {"id": "10gbase-kr", "family": "Ethernet", "topology": "differential", "rate": "10.3125 Gbps", "nominal_zdiff_ohm": 100.0},
    {"id": "m2-pcie-gen3", "family": "M.2", "topology": "differential", "rate": "8.0 GT/s", "nominal_zdiff_ohm": 85.0},
    {"id": "m2-pcie-gen4", "family": "M.2", "topology": "differential", "rate": "16.0 GT/s", "nominal_zdiff_ohm": 85.0},
    {"id": "m2-sata-6", "family": "M.2", "topology": "differential", "rate": "6.0 Gbps", "nominal_zdiff_ohm": 100.0},
)

ETA0_OHM = 376.730313668
C0_M_S = 299_792_458.0


def _agm_k_ratio(k: float) -> float:
    """Compute K(k) / K'(k) via arithmetic-geometric mean (0 < k < 1)."""
    if not (0.0 < k < 1.0):
        raise ValueError("Elliptic modulus k must lie strictly in (0, 1).")

    def _agm(a: float, b: float) -> float:
        for _ in range(32):
            an, bn = 0.5 * (a + b), math.sqrt(a * b)
            if abs(an - bn) <= 1e-15 * an:
                return an
            a, b = an, bn
        return 0.5 * (a + b)

    kp = math.sqrt(max(1e-30, 1.0 - k * k))
    return _agm(1.0, k) / _agm(1.0, kp)


def compute_quick_trace_z0(params: Mapping[str, Any]) -> dict[str, Any]:
    """Quasi-static cross-section Z0 calculator aligned with RLC_EMERGE_CAPABILITY_MATRIX.

    Supports ``microstrip``, ``stripline``, ``cpw``, ``cpwg``, and ``coupled_stripline``.
    Honestly rejects unsupported topologies (differential microstrip, differential CPWG,
    asymmetric/embedded stripline) instead of fabricating an approximation.
    """
    topo = str(params.get("topology", "")).strip().lower()
    if topo in {"diff_microstrip", "differential_microstrip", "diff_cpwg", "asymmetric_stripline", "embedded_stripline", "broadside"}:
        return {
            "contract": "spike/quick-trace-z0/v1",
            "topology": topo,
            "status": "unsupported",
            "z0_ohm": None,
            "note": "Unsupported topology in quasi-static scalar model; use a qualified coupled 2D/3D field solver.",
            "production_qualified": False,
        }
    w = float(params["width_mm"])
    er = float(params["er"])
    t = float(params.get("thickness_mm", 0.035))
    if w <= 0 or er < 1.0 or t < 0:
        raise ValueError("width_mm > 0, er >= 1.0, and thickness_mm >= 0 are required.")

    if topo == "microstrip":
        h = float(params["height_mm"])
        if h <= 0:
            raise ValueError("height_mm > 0 is required for microstrip.")
        u = w / h
        if t > 0:
            du = (t / (math.pi * h)) * (1.0 + math.log(2.0 * h / t)) if u >= 1.0 / (2.0 * math.pi) else (t / (math.pi * h)) * (1.0 + math.log(4.0 * math.pi * w / t))
            u_eff = u + du * (1.0 + 1.0 / math.cosh(math.sqrt(er - 1.0))) / 2.0
        else:
            u_eff = u
        a = 1.0 + (1.0 / 49.0) * math.log((u_eff**4 + (u_eff / 52.0) ** 2) / (u_eff**4 + 0.432)) + (1.0 / 18.7) * math.log(1.0 + (u_eff / 18.1) ** 3)
        b = 0.564 * ((er - 0.9) / (er + 3.0)) ** 0.053
        er_eff = 0.5 * (er + 1.0) + 0.5 * (er - 1.0) * (1.0 + 10.0 / u_eff) ** (-a * b)
        f1 = 6.0 + (2.0 * math.pi - 6.0) * math.exp(-((30.666 / u_eff) ** 0.7528))
        z0 = (ETA0_OHM / (2.0 * math.pi * math.sqrt(er_eff))) * math.log(f1 / u_eff + math.sqrt(1.0 + (2.0 / u_eff) ** 2))
        delay_ps_mm = (math.sqrt(er_eff) / C0_M_S) * 1e9
        return {
            "contract": "spike/quick-trace-z0/v1",
            "topology": "microstrip",
            "model_status": "quasi_static_estimate",
            "z0_ohm": round(z0, 4),
            "er_eff": round(er_eff, 5),
            "delay_ps_per_mm": round(delay_ps_mm, 4),
            "assumptions": ["homogeneous_dielectric", "infinite_ground", "no_soldermask_or_loss"],
            "production_qualified": False,
        }

    if topo == "stripline":
        b_plane = float(params["plane_spacing_mm"])
        if b_plane <= t:
            raise ValueError("plane_spacing_mm must exceed thickness_mm.")
        x = t / b_plane
        m = 2.0 / (1.0 + (2.0 / 3.0) * (x / (1.0 - x)))
        dw = (t / math.pi) * (1.0 - 0.5 * math.log((x / (2.0 - x)) ** 2 + (0.0796 * x / (w / b_plane + 1.1 * x)) ** m)) if t > 0 else 0.0
        w_eff = max(1e-9, w + dw)
        k = math.tanh(math.pi * w_eff / (2.0 * (b_plane - t)))
        z0 = (ETA0_OHM / (4.0 * math.sqrt(er))) * (1.0 / _agm_k_ratio(k))
        delay_ps_mm = (math.sqrt(er) / C0_M_S) * 1e9
        return {
            "contract": "spike/quick-trace-z0/v1",
            "topology": "stripline",
            "model_status": "quasi_static_estimate",
            "z0_ohm": round(z0, 4),
            "er_eff": round(er, 5),
            "delay_ps_per_mm": round(delay_ps_mm, 4),
            "assumptions": ["centered_symmetric_planes", "homogeneous_dielectric"],
            "production_qualified": False,
        }

    if topo in {"cpw", "cpwg"}:
        s = float(params["slot_mm"])
        h = float(params["height_mm"])
        if s <= 0 or h <= 0:
            raise ValueError("slot_mm > 0 and height_mm > 0 are required for CPW/CPWG.")
        a_half = w / 2.0
        b_half = a_half + s
        k0 = a_half / b_half
        kr0 = _agm_k_ratio(k0)
        if topo == "cpw":
            k1 = math.sinh(math.pi * a_half / (2.0 * h)) / math.sinh(math.pi * b_half / (2.0 * h))
            kr1 = _agm_k_ratio(min(0.999999999, max(1e-12, k1)))
            er_eff = 1.0 + 0.5 * (er - 1.0) * (kr1 / kr0)
            z0 = (ETA0_OHM / (4.0 * math.sqrt(er_eff))) * (1.0 / kr0)
        else:
            k1 = math.tanh(math.pi * a_half / (2.0 * h)) / math.tanh(math.pi * b_half / (2.0 * h))
            kr1 = _agm_k_ratio(min(0.999999999, max(1e-12, k1)))
            er_eff = (1.0 + er * (kr1 / kr0)) / (1.0 + (kr1 / kr0))
            z0 = (ETA0_OHM / (2.0 * math.sqrt(er_eff))) * (1.0 / (kr0 + kr1))
        delay_ps_mm = (math.sqrt(er_eff) / C0_M_S) * 1e9
        return {
            "contract": "spike/quick-trace-z0/v1",
            "topology": topo,
            "model_status": "quasi_static_estimate",
            "z0_ohm": round(z0, 4),
            "er_eff": round(er_eff, 5),
            "delay_ps_per_mm": round(delay_ps_mm, 4),
            "assumptions": ["zero_copper_thickness_conformal", "continuous_lateral_ground", "no_soldermask"],
            "production_qualified": False,
        }

    if topo == "coupled_stripline":
        gap = float(params["gap_mm"])
        b_plane = float(params["plane_spacing_mm"])
        if gap <= 0 or b_plane <= 0:
            raise ValueError("gap_mm > 0 and plane_spacing_mm > 0 are required for coupled_stripline.")
        ke = math.tanh(math.pi * w / (2.0 * b_plane)) * math.tanh(math.pi * (w + gap) / (2.0 * b_plane))
        ko = math.tanh(math.pi * w / (2.0 * b_plane)) / math.tanh(math.pi * (w + gap) / (2.0 * b_plane))
        ze = (ETA0_OHM / (4.0 * math.sqrt(er))) * (1.0 / _agm_k_ratio(min(0.999999999, ke)))
        zo = (ETA0_OHM / (4.0 * math.sqrt(er))) * (1.0 / _agm_k_ratio(min(0.999999999, ko)))
        return {
            "contract": "spike/quick-trace-z0/v1",
            "topology": "coupled_stripline",
            "model_status": "quasi_static_estimate",
            "z_even_ohm": round(ze, 4),
            "z_odd_ohm": round(zo, 4),
            "z_diff_ohm": round(2.0 * zo, 4),
            "z_common_ohm": round(0.5 * ze, 4),
            "er_eff": round(er, 5),
            "assumptions": ["centered_symmetric_planes", "zero_copper_thickness_conformal"],
            "production_qualified": False,
        }

    raise ValueError(f"Unknown topology: {topo!r}. Choose microstrip, stripline, cpw, cpwg, or coupled_stripline.")


def dispatch_quick_suite(
    suite: str,
    mode: str,
    params: Mapping[str, Any],
    *,
    repo_root: Path,
    allowed_roots: tuple[Path, ...],
) -> dict[str, Any]:
    """Dispatch a Quick-Suite-parity action to Public SPIKE's existing workers."""
    if suite == "quick-trace-z0":
        return compute_quick_trace_z0(params)

    from python.spike_core.automation import SpikeAutomation
    try:
        from .mcp_refined_tools import handle_refined_tool
    except ImportError:
        from mcp_refined_tools import handle_refined_tool  # type: ignore[no-redef]

    auto = SpikeAutomation()
    if suite == "quick-pi":
        method_map = {
            "capabilities": "capabilities",
            "preflight": "preflight_analysis",
            "dc": "run_preflighted_analysis",
            "return_path": "plan_pi_return_path",
            "cap_eval": "evaluate_capacitor_placement",
            "smps": "run_smps_converter",
            "pwm_electrothermal": "run_pwm_electrothermal",
        }
        if mode not in method_map:
            raise ValueError(f"Unsupported quick-pi mode: {mode}")
        res = auto.call(method_map[mode], dict(params) if mode != "capabilities" else {})
        return {"suite": "quick-pi", "mode": mode, "result": res, "production_qualified": False}

    if suite == "quick-therm":
        if mode == "elmer_probe":
            return handle_refined_tool("spike_elmer_probe", {}, repo_root=repo_root, allowed_roots=allowed_roots) or {}
        method_map = {
            "capabilities": "thermal_capabilities",
            "validate": "validate_thermal",
            "estimate": "estimate_thermal",
            "assembly_links": "discover_assembly_thermal_links",
        }
        if mode not in method_map:
            raise ValueError(f"Unsupported quick-therm mode: {mode}")
        res = auto.call(method_map[mode], dict(params) if mode != "capabilities" else {})
        return {"suite": "quick-therm", "mode": mode, "result": res, "production_qualified": False}

    if suite == "quick-emerge":
        if mode == "probe":
            return handle_refined_tool("spike_emerge_probe", {}, repo_root=repo_root, allowed_roots=allowed_roots) or {}
        if mode == "optycal_probe":
            return handle_refined_tool("spike_optycal_probe", {}, repo_root=repo_root, allowed_roots=allowed_roots) or {}
        if mode == "optycal_radiation":
            return handle_refined_tool("spike_optycal_radiation", {"operation": "optycal-radiation", "parameters": dict(params)}, repo_root=repo_root, allowed_roots=allowed_roots) or {}
        op = f"emerge-{mode}"
        return handle_refined_tool("spike_emerge_antenna", {"operation": op, "parameters": dict(params)}, repo_root=repo_root, allowed_roots=allowed_roots) or {}

    if suite == "quick-si":
        if mode == "protocol_profiles":
            return {
                "contract": "spike/quick-si-protocol-profiles/v1",
                "profile_count": len(PROTOCOL_PROFILES),
                "profiles": list(PROTOCOL_PROFILES),
                "note": "Reference engineering budget profiles only; never standards compliance.",
                "production_qualified": False,
            }
        method_map = {
            "catalog": "si_workflow_catalog",
            "workflow": "run_si_workflow",
            "harness_si": "run_harness_si",
            "harness_mtl": "run_harness_mtl",
        }
        if mode not in method_map:
            raise ValueError(f"Unsupported quick-si mode: {mode}")
        res = auto.call(method_map[mode], dict(params) if mode != "catalog" else {})
        return {"suite": "quick-si", "mode": mode, "result": res, "production_qualified": False}

    if suite == "quick-multiboard":
        tool = "spike_multiboard_autolink_discover" if mode == "discover" else "spike_multiboard_autolink_solve"
        return handle_refined_tool(tool, dict(params), repo_root=repo_root, allowed_roots=allowed_roots) or {}

    raise ValueError(f"Unknown Quick Suite domain: {suite}")
