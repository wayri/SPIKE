# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 wayri
"""Multi-board Auto-Link engine, declarative link/harness builders & PI/SI runner.

Public-clean Apache-2.0 module compatible with BOTH flat `D:\\SPIKE` and nested
`D:\\EKIPS` package layouts. Zero proprietary or third-party copyleft imports.
All coordinates are mm and electrical quantities are SI (Ohm, H, F, V, A, W, Hz).
"""
from __future__ import annotations

import copy
import math
import re
from typing import Any, Mapping, Sequence

from .assembly_frames import resolve_world
from .assembly_linked_nets import linked_assembly_nets
from .harness_authoring import discover_connectors, validate_harness_connections
from .spider_v2 import AssemblyIRV1, Harness
from .spider_v2_schema import NamedRecord

try:  # Flat public D:\SPIKE layout.
    from .multiboard_circuit import REQUEST_CONTRACT as CIRCUIT_REQUEST_CONTRACT
    from .multiboard_circuit import run_multiboard_circuit
except ImportError:  # Nested D:\EKIPS layout.
    from .solvers.circuits.models.multiboard_circuit import REQUEST_CONTRACT as CIRCUIT_REQUEST_CONTRACT
    from .solvers.circuits.models.multiboard_circuit import run_multiboard_circuit

AUTOLINK_CONTRACT = "spike/multiboard-autolink-proposals/v1"
LINK_PROPOSAL_CONTRACT = "spike/multiboard-link-proposal/v1"
COPPER_RESISTIVITY_OHM_M = 1.7241e-8  # IACS annealed copper at 20 C.

_GND_TOKENS = frozenset({"gnd", "pgnd", "dgnd", "agnd", "sgnd", "cgnd", "vss", "vssa", "vssd", "0v", "rtn", "return"})
_BUS_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("CAN", re.compile(r"(?:^|[_/-])can\d*[_/-]?(?:h|l|high|low|tx|rx|p|n)?(?:$|[_/-])", re.I)),
    ("SPI", re.compile(r"(?:^|[_/-])(?:sclk|sck|mosi|miso|spi\d*[_/-]?(?:sck|clk|mosi|miso|cs|ss|ce)|n?cs\d*|ss\d*)(?:$|[_/-])", re.I)),
    ("I2C", re.compile(r"(?:^|[_/-])(?:i2c\d*[_/-]?)?(?:scl|sda)(?:$|[_/-])", re.I)),
    ("UART", re.compile(r"(?:^|[_/-])(?:uart\d*[_/-]?)?(?:txd?|rxd?|rts|cts)(?:$|[_/-])", re.I)),
    ("JTAG", re.compile(r"(?:^|[_/-])(?:tck|tms|tdi|tdo|trst|swdio|swclk)(?:$|[_/-])", re.I)),
)
_DIFF_SUFFIXES: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"^(.*?)[_/-]?(p|\+|high|h)$", re.I), "+"),
    (re.compile(r"^(.*?)[_/-]?(n|-|low|l)$", re.I), "-"),
)
_RAIL_RE = re.compile(r"^[+-]?(\d+)(?:[vV.](\d+))?[vV]?$|(?:vcc|vdd|vbat|vbatt|vin|vsys|vbus|vout|vref)")


def awg_wire_resistance_ohm(gauge_awg: float, length_mm: float, resistivity_ohm_m: float = COPPER_RESISTIVITY_OHM_M) -> float:
    """ASTM B258 round solid copper wire DC resistance for given AWG and length (mm)."""
    if gauge_awg < -4.0 or gauge_awg > 50.0 or length_mm < 0.0 or resistivity_ohm_m <= 0.0:
        raise ValueError("Invalid AWG gauge, wire length, or resistivity.")
    diameter_m = (0.127 * (92.0 ** ((36.0 - float(gauge_awg)) / 39.0))) * 1e-3
    area_m2 = 0.25 * math.pi * diameter_m * diameter_m
    return resistivity_ohm_m * (float(length_mm) * 1e-3) / area_m2


def _parse_endpoint(endpoint: str) -> tuple[str, str]:
    token = str(endpoint or "").strip()
    board, sep, conn = token.partition("::" if "::" in token else ":")
    if not sep or not board or not conn:
        raise ValueError(f"Endpoint {endpoint!r} must use 'board_id::connector' or 'board_id:connector'.")
    return board.strip(), conn.strip()


def _canonical_endpoint(board_id: str, connector_id: str) -> str:
    return f"{board_id}::{connector_id}"


def _world_point(assembly: AssemblyIRV1, board_id: str, local_xyz: Sequence[float]) -> tuple[float, float, float]:
    board = next(b for b in assembly.boards if b.id == board_id)
    m = resolve_world(assembly, board.frame)
    x, y, z = float(local_xyz[0]), float(local_xyz[1]), float(local_xyz[2]) if len(local_xyz) > 2 else 0.0
    return (
        m[0] * x + m[1] * y + m[2] * z + m[3],
        m[4] * x + m[5] * y + m[6] * z + m[7],
        m[8] * x + m[9] * y + m[10] * z + m[11],
    )


def _board_z_normal(assembly: AssemblyIRV1, board_id: str) -> tuple[float, float, float]:
    board = next(b for b in assembly.boards if b.id == board_id)
    m = resolve_world(assembly, board.frame)
    nx, ny, nz = m[2], m[6], m[10]
    norm = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
    return (nx / norm, ny / norm, nz / norm)


def _normalize_net(name: str) -> str:
    raw = str(name or "").strip().casefold()
    if not raw or raw in {"unconnected", "nc", "no_net", "<no net>"}:
        return ""
    stripped = raw.lstrip("/").strip()
    if stripped in _GND_TOKENS or any(tok in _GND_TOKENS for tok in re.split(r"[_/-]+", stripped)):
        return "GND"
    # Canonicalize power rail variants: +3V3 / 3.3V / 3V3 / VDD_3V3 -> RAIL:3V3
    rail_clean = stripped.replace("+", "").replace(" ", "")
    m_v = re.fullmatch(r"(?:vcc|vdd|rail|pwr)?[_-]?(\d+)(?:v(\d+)|\.(\d+)v?|v)?", rail_clean)
    if m_v:
        whole = m_v.group(1)
        frac = (m_v.group(2) or m_v.group(3) or "").rstrip("0")
        return f"RAIL:{whole}V{frac}"
    for prefix in ("vcc_", "vdd_", "vin_", "vbus_", "vbat"):
        if rail_clean.startswith(prefix):
            return f"RAIL:{rail_clean.upper()}"
    return re.sub(r"[^a-z0-9]+", "", stripped).upper()


def _detect_bus_family(net_name: str) -> str | None:
    if not net_name:
        return None
    for family, pat in _BUS_PATTERNS:
        if pat.search(net_name):
            return family
    return None


def _is_diff_pair_pair(net_a: str, net_b: str) -> bool:
    for pat, _ in _DIFF_SUFFIXES:
        ma = pat.fullmatch(net_a.strip())
        mb = pat.fullmatch(net_b.strip())
        if ma and mb and ma.group(1).casefold() == mb.group(1).casefold() and ma.group(1):
            return True
    return False


def _sorted_pins(pins: Mapping[str, str]) -> list[str]:
    def key_fn(pin: str) -> tuple[int, int, str]:
        return (0, int(pin), "") if pin.isdigit() else (1, 0, pin)
    return sorted(pins.keys(), key=key_fn)


def _occupied_pins(assembly: AssemblyIRV1) -> set[tuple[str, str]]:
    occ: set[tuple[str, str]] = set()
    for h in assembly.harnesses:
        ea = _canonical_endpoint(*_parse_endpoint(h.endpoint_a))
        eb = _canonical_endpoint(*_parse_endpoint(h.endpoint_b))
        for pa, pb in h.pin_map.items():
            occ.add((ea, pa))
            occ.add((eb, pb))
    for m in assembly.connector_mappings:
        if m.kind != "connector-mate":
            continue
        ea = _canonical_endpoint(*_parse_endpoint(m.data["endpoint_a"]))
        eb = _canonical_endpoint(*_parse_endpoint(m.data["endpoint_b"]))
        for pa, pb in m.data["pin_map"].items():
            occ.add((ea, pa))
            occ.add((eb, pb))
    return occ


def _match_pin_map(
    pins_a: Mapping[str, str],
    pins_b: Mapping[str, str],
    mode: str,
    pin_overrides: Mapping[str, str] | None = None,
) -> tuple[str, dict[str, str], list[dict[str, str]], list[str]]:
    keys_a = _sorted_pins(pins_a)
    keys_b = _sorted_pins(pins_b)
    if mode == "explicit":
        if not pin_overrides:
            raise ValueError("pin_mode='explicit' requires non-empty pin_overrides.")
        pin_map = {str(k): str(v) for k, v in pin_overrides.items()}
    elif mode == "straight":
        pin_map = {ka: kb for ka, kb in zip(keys_a, keys_b)}
    elif mode == "reversed":
        pin_map = {ka: kb for ka, kb in zip(keys_a, reversed(keys_b))}
    elif mode == "by_net":
        norm_b: dict[str, list[str]] = {}
        for kb in keys_b:
            nb = _normalize_net(pins_b[kb])
            if nb:
                norm_b.setdefault(nb, []).append(kb)
        pin_map = {}
        used_b: set[str] = set()
        for ka in keys_a:
            na = _normalize_net(pins_a[ka])
            if not na:
                continue
            for kb in norm_b.get(na, []):
                if kb not in used_b:
                    pin_map[ka] = kb
                    used_b.add(kb)
                    break
    elif mode == "auto":
        best_score = -1.0
        best_tuple: tuple[str, dict[str, str], list[dict[str, str]], list[str]] | None = None
        for cand in ("by_net", "straight", "reversed"):
            _, pm, matched, unres = _match_pin_map(pins_a, pins_b, cand)
            if not pm:
                continue
            exact_ratio = sum(1 for row in matched if row["match_kind"] == "normalized_net") / max(1, len(keys_a))
            coverage = len(pm) / max(1, min(len(keys_a), len(keys_b)))
            score = 0.75 * exact_ratio + 0.25 * coverage + (0.01 if cand == "straight" else 0.0)
            if score > best_score:
                best_score = score
                best_tuple = (cand, pm, matched, unres)
        if best_tuple is None:
            return "straight", {}, [], [f"A:{p}" for p in keys_a] + [f"B:{p}" for p in keys_b]
        mode, pin_map, _, _ = best_tuple
    else:
        raise ValueError(f"Unsupported pin_mode {mode!r}; expected auto|straight|reversed|by_net|explicit.")

    if pin_overrides and mode != "explicit":
        used_targets = {str(v) for v in pin_overrides.values()}
        pin_map = {k: v for k, v in pin_map.items() if k not in pin_overrides and v not in used_targets}
        pin_map.update({str(k): str(v) for k, v in pin_overrides.items()})

    matched_nets: list[dict[str, str]] = []
    for pa, pb in pin_map.items():
        na, nb = pins_a.get(pa, ""), pins_b.get(pb, "")
        norm_a, norm_b_val = _normalize_net(na), _normalize_net(nb)
        if norm_a and norm_a == norm_b_val:
            kind = "normalized_net"
        elif _detect_bus_family(na) and _detect_bus_family(na) == _detect_bus_family(nb):
            kind = "bus_family"
        elif na and nb and na.casefold() == nb.casefold():
            kind = "exact_net"
        else:
            kind = "positional"
        matched_nets.append({
            "pin_a": pa, "pin_b": pb, "net_a": na, "net_b": nb,
            "canonical_net": norm_a if norm_a == norm_b_val else "",
            "bus": _detect_bus_family(na) or _detect_bus_family(nb) or "",
            "match_kind": kind,
        })
    unresolved = [f"A:{p}" for p in keys_a if p not in pin_map] + [f"B:{p}" for p in keys_b if p not in set(pin_map.values())]
    return mode, pin_map, matched_nets, unresolved


def _score_connector_pair(
    distance_mm: float,
    parallel_cos: float,
    pins_a: Mapping[str, str],
    pins_b: Mapping[str, str],
    matched_nets: Sequence[Mapping[str, str]],
    max_mate_distance_mm: float,
) -> tuple[float, str, bool, list[str], list[str]]:
    kind = "connector-mate" if (distance_mm <= max_mate_distance_mm and parallel_cos >= 0.9) else "harness"
    min_pins = max(1, min(len(pins_a), len(pins_b)))
    max_pins = max(1, max(len(pins_a), len(pins_b)))
    pin_ratio = min_pins / max_pins
    semantic_hits = sum(1 for row in matched_nets if row["match_kind"] in {"normalized_net", "exact_net", "bus_family"})
    semantic_ratio = semantic_hits / max(1, len(matched_nets)) if matched_nets else 0.0
    return_ok = any(row["canonical_net"] == "GND" for row in matched_nets)
    bus_families = sorted({row["bus"] for row in matched_nets if row["bus"]})

    # Proximity factor strong for close mates; neutral baseline for harnesses matched by net/bus semantics.
    prox_score = max(0.0, 1.0 - distance_mm / max(max_mate_distance_mm, 1e-6)) if kind == "connector-mate" else 0.25
    score = (
        (0.35 * prox_score + 0.15 * pin_ratio + 0.40 * semantic_ratio + (0.10 if return_ok else 0.0))
        if kind == "connector-mate"
        else (0.15 * pin_ratio + 0.65 * semantic_ratio + (0.15 if return_ok else 0.0) + (0.05 if bus_families else 0.0))
    )
    score = round(min(0.99, max(0.0, score)), 4)

    rationale = [
        f"3D connector distance={distance_mm:.2f} mm, board normal |cos|={parallel_cos:.3f} -> {kind}.",
        f"Pin count {len(pins_a)} vs {len(pins_b)}; semantic matches={semantic_hits}/{len(matched_nets)}.",
        "Explicit GND return-path pin matched." if return_ok else "No GND return pin matched — verify return path!",
    ]
    if bus_families:
        rationale.append(f"Detected shared bus family(ies): {bus_families}.")
    return score, kind, return_ok, bus_families, rationale


def discover_multiboard_links(
    assembly: Mapping[str, Any] | AssemblyIRV1,
    designs: Mapping[str, Mapping[str, Any]],
    *,
    max_mate_distance_mm: float = 15.0,
    include_harnesses: bool = True,
    min_confidence: float = 0.45,
) -> dict[str, Any]:
    """Deterministically auto-discover board-to-board mates and wire harnesses."""
    asm = assembly if isinstance(assembly, AssemblyIRV1) else AssemblyIRV1.from_dict(dict(assembly))
    connectors = discover_connectors(asm, designs)
    occupied = _occupied_pins(asm)
    world_pos = {k: _world_point(asm, v["board_id"], v["position_mm"]) for k, v in connectors.items()}
    normals = {b.id: _board_z_normal(asm, b.id) for b in asm.boards}

    keys = sorted(connectors.keys())
    proposals: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    for i in range(len(keys)):
        ka = keys[i]
        ca = connectors[ka]
        for j in range(i + 1, len(keys)):
            kb = keys[j]
            cb = connectors[kb]
            if ca["board_id"] == cb["board_id"]:
                continue
            pins_a = {p: n for p, n in ca.get("pins", {}).items() if (ka, p) not in occupied}
            pins_b = {p: n for p, n in cb.get("pins", {}).items() if (kb, p) not in occupied}
            if not pins_a or not pins_b:
                skipped.append({"endpoint_a": ka, "endpoint_b": kb, "reason": "no_unoccupied_pins"})
                continue
            pa, pb = world_pos[ka], world_pos[kb]
            dist = math.sqrt((pa[0] - pb[0]) ** 2 + (pa[1] - pb[1]) ** 2 + (pa[2] - pb[2]) ** 2)
            na, nb = normals[ca["board_id"]], normals[cb["board_id"]]
            parallel_cos = abs(na[0] * nb[0] + na[1] * nb[1] + na[2] * nb[2])
            pin_mode, pin_map, matched, unresolved = _match_pin_map(pins_a, pins_b, "auto")
            score, kind, return_ok, buses, rationale = _score_connector_pair(
                dist, parallel_cos, pins_a, pins_b, matched, max_mate_distance_mm
            )
            if kind == "harness" and not include_harnesses:
                skipped.append({"endpoint_a": ka, "endpoint_b": kb, "reason": "harness_excluded"})
                continue
            if score < min_confidence:
                skipped.append({"endpoint_a": ka, "endpoint_b": kb, "reason": f"score_below_threshold:{score:.3f}"})
                continue
            defaults = (
                {"contact_resistance_mohm": 15.0, "contact_inductance_nh": 1.2, "z0_ohm": 50.0}
                if kind == "connector-mate"
                else {
                    "wire_awg": 22.0,
                    "length_mm": round(max(dist * 1.15, 50.0), 2),
                    "contact_resistance_mohm": 20.0,
                    "inductance_nh_per_m": 600.0,
                    "capacitance_pf_per_m": 80.0,
                    "z0_ohm": 100.0,
                }
            )
            proposals.append({
                "contract": LINK_PROPOSAL_CONTRACT,
                "id": f"auto-{kind}:{ca['board_id']}-{ca['connector_id']}__{cb['board_id']}-{cb['connector_id']}",
                "kind": kind,
                "endpoint_a": ka,
                "endpoint_b": kb,
                "distance_mm": round(dist, 4),
                "pin_mode": pin_mode,
                "pin_map": pin_map,
                "matched_nets": matched,
                "bus_families": buses,
                "confidence": score,
                "rationale": rationale,
                "return_path_ok": return_ok,
                "unresolved_pins": unresolved,
                "electrical_defaults": defaults,
            })

    proposals.sort(key=lambda p: (-p["confidence"], p["distance_mm"], p["id"]))
    return {
        "contract": AUTOLINK_CONTRACT,
        "assembly_id": asm.assembly_id,
        "proposal_count": len(proposals),
        "proposals": proposals,
        "skipped_pairs": skipped,
        "review_required": True,
        "compliance_claimed": False,
    }


def _build_link_model(
    link_id: str,
    kind: str,
    pin_map: Mapping[str, str],
    *,
    wire_r_ohm: float,
    wire_l_h: float,
    wire_c_f: float,
    contact_r_ohm: float,
    contact_l_h: float,
    capacitance_reference: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    pins: list[dict[str, Any]] = []
    for pa, pb in pin_map.items():
        row: dict[str, Any] = {
            "source_pin": pa,
            "target_pin": pb,
            "resistance_ohm": wire_r_ohm,
            "inductance_h": wire_l_h,
            "capacitance_f": wire_c_f,
            "contact_a_resistance_ohm": contact_r_ohm,
            "contact_b_resistance_ohm": contact_r_ohm,
            "contact_a_inductance_h": contact_l_h,
            "contact_b_inductance_h": contact_l_h,
        }
        if wire_c_f > 0.0 and capacitance_reference is not None:
            row["reference"] = dict(capacitance_reference)
        pins.append(row)
    return {
        "link_id": link_id,
        "kind": "mate" if kind == "connector-mate" else "harness",
        "pins": pins,
    }


def define_board_link(
    assembly: Mapping[str, Any] | AssemblyIRV1,
    designs: Mapping[str, Mapping[str, Any]],
    endpoint_a: str,
    endpoint_b: str,
    *,
    pin_mode: str = "auto",
    pin_overrides: Mapping[str, str] | None = None,
    contact_resistance_mohm: float = 15.0,
    contact_inductance_nh: float = 1.2,
    z0_ohm: float = 50.0,
    link_id: str | None = None,
) -> dict[str, Any]:
    """Declarative 1-call builder for a direct board-to-board connector mate."""
    asm = assembly if isinstance(assembly, AssemblyIRV1) else AssemblyIRV1.from_dict(dict(assembly))
    connectors = discover_connectors(asm, designs)
    ea = _canonical_endpoint(*_parse_endpoint(endpoint_a))
    eb = _canonical_endpoint(*_parse_endpoint(endpoint_b))
    if ea not in connectors or eb not in connectors:
        raise ValueError(f"Unknown connector endpoint(s): {ea!r}, {eb!r}.")
    resolved_mode, pin_map, matched, unresolved = _match_pin_map(
        connectors[ea].get("pins", {}), connectors[eb].get("pins", {}), pin_mode, pin_overrides
    )
    pa, pb = _world_point(asm, connectors[ea]["board_id"], connectors[ea]["position_mm"]), _world_point(
        asm, connectors[eb]["board_id"], connectors[eb]["position_mm"]
    )
    dist = math.sqrt((pa[0] - pb[0]) ** 2 + (pa[1] - pb[1]) ** 2 + (pa[2] - pb[2]) ** 2)
    lid = link_id or f"mate:{ea}__{eb}".replace("::", "_")
    cr_ohm = float(contact_resistance_mohm) * 1e-3
    cl_h = float(contact_inductance_nh) * 1e-9
    return {
        "contract": LINK_PROPOSAL_CONTRACT,
        "id": lid,
        "kind": "connector-mate",
        "endpoint_a": ea,
        "endpoint_b": eb,
        "distance_mm": round(dist, 4),
        "pin_mode": resolved_mode,
        "pin_map": pin_map,
        "matched_nets": matched,
        "bus_families": sorted({r["bus"] for r in matched if r["bus"]}),
        "confidence": 1.0,
        "rationale": [f"Explicit board-to-board mate via pin_mode={resolved_mode!r}."],
        "return_path_ok": any(r["canonical_net"] == "GND" for r in matched),
        "unresolved_pins": unresolved,
        "electrical_defaults": {
            "contact_resistance_mohm": float(contact_resistance_mohm),
            "contact_inductance_nh": float(contact_inductance_nh),
            "z0_ohm": float(z0_ohm),
        },
        "link_model": _build_link_model(
            lid, "connector-mate", pin_map,
            wire_r_ohm=0.0, wire_l_h=0.0, wire_c_f=0.0,
            contact_r_ohm=cr_ohm, contact_l_h=cl_h,
        ),
    }


def define_harness_link(
    assembly: Mapping[str, Any] | AssemblyIRV1,
    designs: Mapping[str, Mapping[str, Any]],
    endpoint_a: str,
    endpoint_b: str,
    *,
    pin_mode: str = "auto",
    pin_overrides: Mapping[str, str] | None = None,
    wire_awg: float = 22.0,
    length_mm: float = 250.0,
    contact_resistance_mohm: float = 20.0,
    contact_inductance_nh: float = 1.5,
    inductance_nh_per_m: float = 600.0,
    capacitance_pf_per_m: float = 80.0,
    z0_ohm: float = 100.0,
    link_id: str | None = None,
) -> dict[str, Any]:
    """Declarative 1-call builder for an inter-board wire harness with AWG R/L/C."""
    asm = assembly if isinstance(assembly, AssemblyIRV1) else AssemblyIRV1.from_dict(dict(assembly))
    connectors = discover_connectors(asm, designs)
    ea = _canonical_endpoint(*_parse_endpoint(endpoint_a))
    eb = _canonical_endpoint(*_parse_endpoint(endpoint_b))
    if ea not in connectors or eb not in connectors:
        raise ValueError(f"Unknown connector endpoint(s): {ea!r}, {eb!r}.")
    resolved_mode, pin_map, matched, unresolved = _match_pin_map(
        connectors[ea].get("pins", {}), connectors[eb].get("pins", {}), pin_mode, pin_overrides
    )
    pa, pb = _world_point(asm, connectors[ea]["board_id"], connectors[ea]["position_mm"]), _world_point(
        asm, connectors[eb]["board_id"], connectors[eb]["position_mm"]
    )
    dist = math.sqrt((pa[0] - pb[0]) ** 2 + (pa[1] - pb[1]) ** 2 + (pa[2] - pb[2]) ** 2)
    lid = link_id or f"harness:{ea}__{eb}".replace("::", "_")
    wire_r = awg_wire_resistance_ohm(wire_awg, length_mm)
    length_m = float(length_mm) * 1e-3
    wire_l = float(inductance_nh_per_m) * 1e-9 * length_m
    wire_c = float(capacitance_pf_per_m) * 1e-12 * length_m
    cr_ohm = float(contact_resistance_mohm) * 1e-3
    cl_h = float(contact_inductance_nh) * 1e-9
    return {
        "contract": LINK_PROPOSAL_CONTRACT,
        "id": lid,
        "kind": "harness",
        "endpoint_a": ea,
        "endpoint_b": eb,
        "distance_mm": round(dist, 4),
        "pin_mode": resolved_mode,
        "pin_map": pin_map,
        "matched_nets": matched,
        "bus_families": sorted({r["bus"] for r in matched if r["bus"]}),
        "confidence": 1.0,
        "rationale": [
            f"Explicit {wire_awg:g} AWG, {length_mm:g} mm harness via pin_mode={resolved_mode!r}.",
            f"Computed wire R={wire_r * 1e3:.3f} mOhm, L={wire_l * 1e9:.2f} nH, C={wire_c * 1e12:.2f} pF per conductor.",
        ],
        "return_path_ok": any(r["canonical_net"] == "GND" for r in matched),
        "unresolved_pins": unresolved,
        "electrical_defaults": {
            "wire_awg": float(wire_awg),
            "length_mm": float(length_mm),
            "wire_resistance_ohm": wire_r,
            "wire_inductance_h": wire_l,
            "wire_capacitance_f": wire_c,
            "contact_resistance_mohm": float(contact_resistance_mohm),
            "contact_inductance_nh": float(contact_inductance_nh),
            "z0_ohm": float(z0_ohm),
        },
        "link_model": _build_link_model(
            lid, "harness", pin_map,
            wire_r_ohm=wire_r, wire_l_h=wire_l, wire_c_f=wire_c,
            contact_r_ohm=cr_ohm, contact_l_h=cl_h,
        ),
    }


def apply_autolink_proposals(
    assembly: Mapping[str, Any] | AssemblyIRV1,
    proposals: Sequence[Mapping[str, Any]],
    *,
    designs: Mapping[str, Mapping[str, Any]] | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Apply selected mate/harness proposals to a copy of AssemblyIRV1 and validate."""
    asm = AssemblyIRV1.from_dict(copy.deepcopy(assembly if isinstance(assembly, Mapping) else assembly.to_dict()))
    existing_conn = {
        f"{m.data['board_id']}::{m.data['connector_id']}"
        for m in asm.connector_mappings
        if m.data.get("board_id") and m.data.get("connector_id")
    }
    discovered = discover_connectors(asm, designs) if designs is not None else {}

    def _ensure_conn(endpoint: str) -> None:
        if endpoint in existing_conn or endpoint not in discovered:
            return
        info = discovered[endpoint]
        asm.connector_mappings.append(
            NamedRecord(
                id=f"conn:{info['board_id']}:{info['connector_id']}",
                kind="connector",
                data={
                    "board_id": info["board_id"],
                    "connector_id": info["connector_id"],
                    "position_mm": list(info["position_mm"]),
                    "pins": dict(info.get("pins", {})),
                },
            )
        )
        existing_conn.add(endpoint)

    link_models: list[dict[str, Any]] = []
    for prop in proposals:
        kind = str(prop["kind"])
        ea = _canonical_endpoint(*_parse_endpoint(prop["endpoint_a"]))
        eb = _canonical_endpoint(*_parse_endpoint(prop["endpoint_b"]))
        pin_map = {str(k): str(v) for k, v in prop["pin_map"].items()}
        lid = str(prop["id"])
        _ensure_conn(ea)
        _ensure_conn(eb)
        defaults = prop.get("electrical_defaults") or {}
        if kind == "connector-mate":
            asm.connector_mappings.append(
                NamedRecord(
                    id=lid,
                    kind="connector-mate",
                    data={"endpoint_a": ea, "endpoint_b": eb, "pin_map": pin_map},
                )
            )
            if "link_model" in prop:
                link_models.append(copy.deepcopy(prop["link_model"]))
            else:
                cr = float(defaults.get("contact_resistance_mohm", 15.0)) * 1e-3
                cl = float(defaults.get("contact_inductance_nh", 1.2)) * 1e-9
                link_models.append(_build_link_model(lid, kind, pin_map, wire_r_ohm=0.0, wire_l_h=0.0, wire_c_f=0.0, contact_r_ohm=cr, contact_l_h=cl))
        elif kind == "harness":
            length_mm = float(defaults.get("length_mm", max(float(prop.get("distance_mm", 50.0)), 50.0)))
            awg = float(defaults.get("wire_awg", 22.0))
            asm.harnesses.append(
                Harness(
                    id=lid,
                    name=lid,
                    endpoint_a=ea,
                    endpoint_b=eb,
                    length_mm=length_mm,
                    conductor_material_id="copper",
                    gauge_awg=awg,
                    pin_map=pin_map,
                )
            )
            if "link_model" in prop:
                link_models.append(copy.deepcopy(prop["link_model"]))
            else:
                wr = float(defaults.get("wire_resistance_ohm", awg_wire_resistance_ohm(awg, length_mm)))
                wl = float(defaults.get("wire_inductance_h", 600e-9 * length_mm * 1e-3))
                wc = float(defaults.get("wire_capacitance_f", 80e-12 * length_mm * 1e-3))
                cr = float(defaults.get("contact_resistance_mohm", 20.0)) * 1e-3
                cl = float(defaults.get("contact_inductance_nh", 1.5)) * 1e-9
                link_models.append(_build_link_model(lid, kind, pin_map, wire_r_ohm=wr, wire_l_h=wl, wire_c_f=wc, contact_r_ohm=cr, contact_l_h=cl))
        else:
            raise ValueError(f"Unsupported link proposal kind {kind!r}.")

    validate_harness_connections(asm)
    return asm.to_dict(), link_models


def solve_multiboard_pi_si(
    *,
    assembly: Mapping[str, Any],
    board_models: Sequence[Mapping[str, Any]],
    link_models: Sequence[Mapping[str, Any]],
    ground: Mapping[str, str],
    ac_analysis: Mapping[str, Any] | None = None,
    designs: Mapping[str, Mapping[str, Any]] | None = None,
    trace_net_seed: tuple[str, str] | None = None,
) -> dict[str, Any]:
    """Run coupled DC IR drop AND optional linear AC/SI sweep via native multiboard_circuit."""
    # Bind explicit ground reference for any link pin declaring shunt pi capacitance without one.
    normalized_links: list[dict[str, Any]] = []
    for lm in link_models:
        lm_copy = copy.deepcopy(dict(lm))
        for pin in lm_copy.get("pins", []):
            if float(pin.get("capacitance_f", 0.0)) > 0.0 and "reference" not in pin:
                pin["reference"] = dict(ground)
        normalized_links.append(lm_copy)
    dc_req = {
        "contract": CIRCUIT_REQUEST_CONTRACT,
        "assembly": dict(assembly),
        "domain": "pi",
        "board_models": list(board_models),
        "link_models": normalized_links,
        "ground": dict(ground),
        "analysis": {"mode": "operating_point"},
    }
    dc_res = run_multiboard_circuit(dc_req)
    ac_res = None
    if ac_analysis is not None:
        ac_req = {
            **dc_req,
            "domain": "si",
            "analysis": dict(ac_analysis),
        }
        ac_res = run_multiboard_circuit(ac_req)
    linked_nets = None
    if designs is not None and trace_net_seed is not None:
        linked_nets = linked_assembly_nets({
            "assembly": dict(assembly),
            "designs": dict(designs),
            "board_id": trace_net_seed[0],
            "net_id": trace_net_seed[1],
        })
    return {
        "contract": "spike/multiboard-pi-si-result/v1",
        "dc_pi": dc_res,
        "ac_si": ac_res,
        "linked_nets": linked_nets,
        "model_status": "experimental",
        "compliance_claimed": False,
    }


__all__ = [
    "AUTOLINK_CONTRACT",
    "LINK_PROPOSAL_CONTRACT",
    "apply_autolink_proposals",
    "awg_wire_resistance_ohm",
    "define_board_link",
    "define_harness_link",
    "discover_multiboard_links",
    "solve_multiboard_pi_si",
]
