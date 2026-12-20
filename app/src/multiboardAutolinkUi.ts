// SPDX-License-Identifier: Apache-2.0
// Copyright (c) Wayri contributors
/**
 * Client-side multi-board auto-link scoring, pin-relation builder, and optional
 * backend `multiboard_autolink` RPC bridge with deterministic local fallback.
 * Pure TypeScript with zero private imports and zero React/CSS dependencies.
 */

import type { AssemblyDesigns, AssemblyIr } from "./mcadAssembly";

export type AutolinkKind = "mate" | "harness";
export type PinMapMode = "by-net" | "straight" | "reversed" | "custom";
export type NetMatchType = "exact" | "normalized" | "positional" | "manual";
export type NetRole = "power" | "ground" | "bus" | "diff_p" | "diff_n" | "signal" | "empty";

export type ConnectionPresetId =
  | "harness-22awg-250mm"
  | "harness-24awg-150mm"
  | "mezzanine-10mohm"
  | "header-25mohm"
  | "coax-50ohm"
  | "diff-90ohm"
  | "diff-100ohm";

export interface ConnectionPreset {
  id: ConnectionPresetId; label: string; kind: AutolinkKind;
  gaugeAwg: number | null; lengthMm: number; contactResistanceOhm: number; z0Ohm: number | null;
  slackPercent: number; terminationAllowanceMm: number; clearanceMm: number; note: string;
}

export const CONNECTION_PRESETS: readonly ConnectionPreset[] = [
  { id: "harness-22awg-250mm", label: "22 AWG / 250 mm", kind: "harness", gaugeAwg: 22, lengthMm: 250, contactResistanceOhm: 0.025, z0Ohm: null, slackPercent: 10, terminationAllowanceMm: 10, clearanceMm: 2, note: "Power / general harness default (~53 mΩ/m per conductor)" },
  { id: "harness-24awg-150mm", label: "24 AWG / 150 mm", kind: "harness", gaugeAwg: 24, lengthMm: 150, contactResistanceOhm: 0.03, z0Ohm: null, slackPercent: 10, terminationAllowanceMm: 10, clearanceMm: 2, note: "Short inter-board signal / low-current harness (~84 mΩ/m)" },
  { id: "mezzanine-10mohm", label: "Mezzanine 10 mΩ", kind: "mate", gaugeAwg: null, lengthMm: 0, contactResistanceOhm: 0.01, z0Ohm: null, slackPercent: 0, terminationAllowanceMm: 0, clearanceMm: 0, note: "Low-resistance stacked board-to-board mezzanine contact" },
  { id: "header-25mohm", label: "Header 25 mΩ", kind: "mate", gaugeAwg: null, lengthMm: 0, contactResistanceOhm: 0.025, z0Ohm: null, slackPercent: 0, terminationAllowanceMm: 0, clearanceMm: 0, note: "Standard pin header / receptacle board-to-board mate" },
  { id: "coax-50ohm", label: "Z₀ = 50 Ω", kind: "harness", gaugeAwg: 28, lengthMm: 150, contactResistanceOhm: 0.02, z0Ohm: 50, slackPercent: 10, terminationAllowanceMm: 10, clearanceMm: 2, note: "Single-ended RF / clock coaxial interconnect preset" },
  { id: "diff-90ohm", label: "Z₀ = 90 Ω", kind: "harness", gaugeAwg: 28, lengthMm: 150, contactResistanceOhm: 0.02, z0Ohm: 90, slackPercent: 10, terminationAllowanceMm: 10, clearanceMm: 2, note: "USB / differential pair cable preset (90 Ω nominal)" },
  { id: "diff-100ohm", label: "Z₀ = 100 Ω", kind: "harness", gaugeAwg: 28, lengthMm: 150, contactResistanceOhm: 0.02, z0Ohm: 100, slackPercent: 10, terminationAllowanceMm: 10, clearanceMm: 2, note: "Ethernet / LVDS / CAN twisted-pair preset (100 Ω nominal)" },
] as const;

export function getConnectionPreset(id: ConnectionPresetId): ConnectionPreset {
  return CONNECTION_PRESETS.find(item => item.id === id) ?? CONNECTION_PRESETS[0];
}

export interface AutolinkConnector {
  key: string; boardId: string; boardName: string; connectorId: string; name: string;
  pins: Record<string, string>;
  positionMm: [number, number, number] | null; assemblyPositionMm: [number, number, number] | null;
}

export interface ExistingPinLink { endpointA: string; endpointB: string; pinMap: Record<string, string>; }

export interface PinPairRelation {
  pinA: string; netA: string; pinB: string; netB: string;
  matchType: NetMatchType; role: NetRole; isReturn: boolean;
}

export interface ReturnPathCheck {
  status: "ok" | "warning" | "missing"; hasGround: boolean;
  groundPairCount: number; powerPairCount: number; signalPairCount: number; note: string;
}

export interface AutolinkProposal {
  id: string; endpointA: string; boardIdA: string; boardNameA: string; connectorIdA: string; connectorNameA: string;
  endpointB: string; boardIdB: string; boardNameB: string; connectorIdB: string; connectorNameB: string;
  confidencePct: number; recommendedKind: AutolinkKind; recommendedPresetId: ConnectionPresetId; recommendedMode: PinMapMode;
  separationMm: number | null; pinCountA: number; pinCountB: number;
  pinPairs: PinPairRelation[]; rationale: string[]; returnPath: ReturnPathCheck; hasConflict: boolean;
}

export interface NormalizedNet { raw: string; normalized: string; role: NetRole; family: string; }
export interface AutolinkDiscoveryResult { source: "backend" | "client"; proposals: AutolinkProposal[]; diagnostics: string[]; }
export type WorkerInvoker = (request: { method: string; params: Record<string, unknown> }) => Promise<{ ok: boolean; result?: unknown; error?: string } | null | undefined>;

const GROUND_TOKENS = new Set([
  "GND", "AGND", "DGND", "PGND", "SGND", "VSS", "AVSS", "DVSS", "PVSS",
  "0V", "RET", "RETURN", "EARTH", "CHASSIS", "CHASSISGND", "GNDA", "GNDD", "GNDP",
]);

const RAIL_ALIASES: ReadonlyArray<readonly [RegExp, string, string]> = [
  [/^(?:VCC|VDD|VBUS|VIN|VSYS|PWR|V)?[_-]?5(?:V0?|P0?V?|V)(?:[_-]?MAIN|[_-]?OUT|[_-]?IN|[_-]?SW|[_-]?BUS)?$/, "5V", "PWR_5V"],
  [/^(?:VCC|VDD|VBUS|PWR|V)?[_-]?(?:3\.3V|3V3|3P3V?)(?:[_-]?MAIN|[_-]?OUT|[_-]?IN|[_-]?IO|[_-]?MCU|[_-]?DIG)?$/, "3V3", "PWR_3V3"],
  [/^(?:VCC|VDD|PWR|V)?[_-]?(?:1\.8V|1V8|1P8V?)(?:[_-]?IO|[_-]?CORE|[_-]?DIG)?$/, "1V8", "PWR_1V8"],
  [/^(?:VCC|VDD|PWR|V)?[_-]?(?:2\.5V|2V5|2P5V?)$/, "2V5", "PWR_2V5"],
  [/^(?:VCC|VDD|PWR|V)?[_-]?(?:1\.2V|1V2|1P2V?)$/, "1V2", "PWR_1V2"],
  [/^(?:VCC|VDD|VIN|PWR|V)?[_-]?12(?:V0?|P0?V?|V)$/, "12V", "PWR_12V"],
  [/^(?:VCC|VDD|VIN|PWR|V)?[_-]?24(?:V0?|P0?V?|V)$/, "24V", "PWR_24V"],
  [/^(?:VCC|VDD|AVCC|AVDD|DVCC|DVDD|PVCC|PVDD|VBAT|VBUS|VIN|VSYS)$/, "VCC", "PWR_GENERIC"],
];

const BUS_PATTERNS: ReadonlyArray<readonly [RegExp, string]> = [
  [/(?:^|_)SPI\d*_(?:SCLK|SCK|CLK|MOSI|MISO|CS|SS|NSS)(?:_|$)/, "SPI"],
  [/(?:^|_)(?:SCLK|SCK|MOSI|MISO|NSS)(?:_|$)/, "SPI"],
  [/(?:^|_)I2C\d*_(?:SDA|SCL)(?:_|$)/, "I2C"],
  [/(?:^|_)(?:SDA|SCL)\d*(?:_|$)/, "I2C"],
  [/(?:^|_)UART\d*_(?:TXD?|RXD?|RTS|CTS)(?:_|$)/, "UART"],
  [/(?:^|_)(?:TXD?|RXD?)\d*(?:_|$)/, "UART"],
  [/(?:^|_)CAN\d*_?(?:H|L|TX|RX|HIGH|LOW|P|N)(?:_|$)/, "CAN"],
  [/(?:^|_)USB\d*_(?:DP|DN|DM|DPLUS|DMINUS)(?:_|$)/, "USB"],
  [/(?:^|_)(?:SWDIO|SWCLK|SWO|JTAG|TDI|TDO|TMS|TCK)(?:_|$)/, "DEBUG"],
];

export function normalizeNetName(rawNet: string): NormalizedNet {
  const raw = rawNet.trim();
  if (!raw) return { raw: "", normalized: "", role: "empty", family: "" };
  const compact = raw.replace(/^[/+]+/, "").replace(/\s+/g, "_").replace(/[()]/g, "").toUpperCase().replace(/[^A-Z0-9.+_-]/g, "");
  const noSep = compact.replace(/[_.-]/g, "");

  if (GROUND_TOKENS.has(compact) || GROUND_TOKENS.has(noSep)) {
    return { raw, normalized: "GND", role: "ground", family: "GND" };
  }
  const railKey = compact.replace(/\+/g, "");
  for (const [pattern, canonical, family] of RAIL_ALIASES) {
    if (pattern.test(railKey)) {
      return { raw, normalized: canonical === "VCC" ? railKey.replace(/[_-]/g, "") : canonical, role: "power", family };
    }
  }
  const voltMatch = /^(\d+)[.P_](\d)V$/.exec(railKey) ?? /^(\d+)V$/.exec(railKey);
  if (voltMatch) {
    const volts = voltMatch[2] && voltMatch[2] !== "0" ? `${voltMatch[1]}V${voltMatch[2]}` : `${voltMatch[1]}V`;
    return { raw, normalized: volts, role: "power", family: `PWR_${volts}` };
  }
  if (/USB.*(?:D\+|DP|DPLUS)$/.test(compact) || compact === "D+") return { raw, normalized: "USB_DP", role: "diff_p", family: "USB_D" };
  if (/USB.*(?:D-|DN|DM|DMINUS)$/.test(compact) || compact === "D-") return { raw, normalized: "USB_DN", role: "diff_n", family: "USB_D" };

  // Preserve diff-pair polarity so _P never matches _N.
  const diffPMatch = /^(.+?)(?:_?(?:DP|P)|\+)$/.exec(compact);
  if (diffPMatch && /(?:_P|_DP|\+)$/.test(compact)) {
    const base = diffPMatch[1].replace(/[^A-Z0-9]/g, "");
    return { raw, normalized: `${base}_P`, role: "diff_p", family: base };
  }
  const diffNMatch = /^(.+?)(?:_?(?:DN|DM|N)|-)$/.exec(compact);
  if (diffNMatch && /(?:_N|_DN|_DM|-)$/.test(compact)) {
    const base = diffNMatch[1].replace(/[^A-Z0-9]/g, "");
    return { raw, normalized: `${base}_N`, role: "diff_n", family: base };
  }

  const busCleaned = compact.replace(/CAN_([HL])(?=$|_)/, "CAN$1").replace(/([A-Z]+)_(\d+)_/, "$1$2_");
  for (const [re, family] of BUS_PATTERNS) {
    if (re.test(busCleaned)) return { raw, normalized: busCleaned.replace(/_+/g, "_").replace(/^_|_$/g, ""), role: "bus", family };
  }
  const fallback = busCleaned.replace(/[_-]+/g, "_").replace(/^_|_$/g, "");
  return { raw, normalized: fallback, role: "signal", family: fallback };
}

export function sortPinIds(pins: string[]): string[] {
  return [...pins].sort((a, b) => a.localeCompare(b, undefined, { numeric: true, sensitivity: "base" }));
}

export function transformPointByFrame(localMm: readonly [number, number, number], transform: readonly number[] | null | undefined): [number, number, number] {
  if (!transform || transform.length !== 16 || !transform.every(Number.isFinite)) return [localMm[0], localMm[1], localMm[2]];
  const [x, y, z] = localMm;
  return [
    transform[0] * x + transform[4] * y + transform[8] * z + transform[12],
    transform[1] * x + transform[5] * y + transform[9] * z + transform[13],
    transform[2] * x + transform[6] * y + transform[10] * z + transform[14],
  ];
}

export function distanceMm(a: readonly [number, number, number] | null | undefined, b: readonly [number, number, number] | null | undefined): number | null {
  if (!a || !b) return null;
  const d = Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
  return Number.isFinite(d) ? d : null;
}

const rec = (value: unknown): Record<string, unknown> | null => (value && typeof value === "object" && !Array.isArray(value) ? (value as Record<string, unknown>) : null);
const str = (value: unknown): string => (typeof value === "string" ? value.trim() : "");
const vec3 = (value: unknown): [number, number, number] | null =>
  Array.isArray(value) && value.length === 3 && value.every(n => typeof n === "number" && Number.isFinite(n)) ? [value[0], value[1], value[2]] : null;

export function extractAutolinkConnectors(assembly: AssemblyIr, designs: AssemblyDesigns): AutolinkConnector[] {
  const designMap = new Map(designs.designs.map(d => [d.design_id, d]));
  const rawNames = assembly.boards.map((board, index) => str(board.name) || str(designMap.get(str(board.design_id))?.name) || `Board ${index + 1}`);
  const boardInfo = new Map<string, { name: string; designId: string; transform: number[] | null }>();
  assembly.boards.forEach((board, index) => {
    const id = str(board.id);
    if (!id) return;
    const duplicates = rawNames.filter(name => name === rawNames[index]).length > 1;
    const frame = rec(board.frame);
    const transform = Array.isArray(frame?.transform) && frame.transform.length === 16 ? (frame.transform as number[]) : null;
    boardInfo.set(id, { name: duplicates ? `${rawNames[index]} (${index + 1})` : rawNames[index], designId: str(board.design_id), transform });
  });

  const out: AutolinkConnector[] = [];
  for (const raw of assembly.connector_mappings ?? []) {
    const mapping = rec(raw), data = rec(mapping?.data);
    if (!mapping || !data || mapping.kind === "connector-mate") continue;
    const boardId = str(data.board_id), connectorId = str(data.connector_id ?? mapping.id), pinsRaw = rec(data.pins), info = boardInfo.get(boardId);
    if (!info || !connectorId || !pinsRaw) continue;
    const design = designMap.get(info.designId);
    const designNets = (Array.isArray(design?.nets) ? design.nets : []).flatMap((item, idx) => {
      const n = rec(item);
      return n ? [{ id: str(n.id ?? n.net_id) || `net-${idx + 1}`, name: str(n.name) }] : [];
    });
    const pins: Record<string, string> = {};
    for (const [pinId, rawIdentity] of Object.entries(pinsRaw)) {
      if (!pinId.trim()) continue;
      const identity = str(rawIdentity);
      if (!identity) { pins[pinId] = ""; continue; }
      const byId = designNets.find(net => net.id === identity);
      if (byId) { pins[pinId] = byId.name; continue; }
      const byName = designNets.filter(net => net.name === identity);
      pins[pinId] = byName.length === 1 ? byName[0].name : identity;
    }
    const localPos = vec3(data.position_mm);
    const asmPos = vec3(data.assembly_position_mm) ?? (localPos ? transformPointByFrame(localPos, info.transform) : null);
    out.push({ key: `${boardId}::${connectorId}`, boardId, boardName: info.name, connectorId, name: str(data.name ?? mapping.name) || connectorId, pins, positionMm: localPos, assemblyPositionMm: asmPos });
  }
  return out.sort((a, b) => a.boardId.localeCompare(b.boardId) || a.connectorId.localeCompare(b.connectorId));
}

export function extractExistingLinks(assembly: AssemblyIr): ExistingPinLink[] {
  const links: ExistingPinLink[] = [];
  const cleanMap = (pm: Record<string, unknown>) =>
    Object.fromEntries(Object.entries(pm).filter(([k, v]) => k.trim() && typeof v === "string" && v.trim())) as Record<string, string>;
  for (const raw of assembly.harnesses ?? []) {
    const h = rec(raw), pm = rec(h?.pin_map), a = str(h?.endpoint_a), b = str(h?.endpoint_b);
    if (a && b && pm) links.push({ endpointA: a, endpointB: b, pinMap: cleanMap(pm) });
  }
  for (const raw of assembly.connector_mappings ?? []) {
    const m = rec(raw), data = rec(m?.data), pm = rec(data?.pin_map);
    if (!m || m.kind !== "connector-mate" || !data || !pm) continue;
    const a = str(data.endpoint_a), b = str(data.endpoint_b);
    if (a && b) links.push({ endpointA: a, endpointB: b, pinMap: cleanMap(pm) });
  }
  return links;
}

export function occupiedPinSet(links: readonly ExistingPinLink[]): Set<string> {
  const occupied = new Set<string>();
  for (const link of links) {
    for (const [pinA, pinB] of Object.entries(link.pinMap)) {
      occupied.add(`${link.endpointA}\u0000${pinA}`);
      occupied.add(`${link.endpointB}\u0000${pinB}`);
    }
  }
  return occupied;
}

function classifyRelation(pinA: string, netA: string, pinB: string, netB: string, matchType: NetMatchType): PinPairRelation {
  const normA = normalizeNetName(netA), normB = normalizeNetName(netB);
  return { pinA, netA, pinB, netB, matchType, role: normA.role !== "empty" ? normA.role : normB.role, isReturn: normA.role === "ground" || normB.role === "ground" };
}

export function evaluateReturnPath(pairs: readonly PinPairRelation[]): ReturnPathCheck {
  if (!pairs.length) return { status: "missing", hasGround: false, groundPairCount: 0, powerPairCount: 0, signalPairCount: 0, note: "No pin pairs mapped yet." };
  let groundPairCount = 0, powerPairCount = 0, signalPairCount = 0;
  for (const pair of pairs) {
    if (pair.isReturn) groundPairCount++;
    else if (pair.role === "power") powerPairCount++;
    else if (pair.role !== "empty") signalPairCount++;
  }
  if (groundPairCount > 0) return { status: "ok", hasGround: true, groundPairCount, powerPairCount, signalPairCount, note: `${groundPairCount} return/GND pair${groundPairCount === 1 ? "" : "s"} present.` };
  if (powerPairCount > 0 || signalPairCount > 0) {
    return { status: "warning", hasGround: false, groundPairCount: 0, powerPairCount, signalPairCount, note: "No GND return pair in this link — add a return pin or confirm a shared chassis/harness return." };
  }
  return { status: "warning", hasGround: false, groundPairCount: 0, powerPairCount: 0, signalPairCount: 0, note: "Unnamed pins only — verify return-path GND assignment before solving." };
}

export function buildPinPairsForMode(
  connectorA: AutolinkConnector, connectorB: AutolinkConnector, mode: PinMapMode,
  occupied: ReadonlySet<string> = new Set(), currentPairs: readonly PinPairRelation[] = [],
): PinPairRelation[] {
  if (mode === "custom") return [...currentPairs];
  const freeA = sortPinIds(Object.keys(connectorA.pins).filter(pin => !occupied.has(`${connectorA.key}\u0000${pin}`)));
  const freeB = sortPinIds(Object.keys(connectorB.pins).filter(pin => !occupied.has(`${connectorB.key}\u0000${pin}`)));
  if (!freeA.length || !freeB.length) return [];
  if (mode === "straight" || mode === "reversed") {
    const count = Math.min(freeA.length, freeB.length);
    return Array.from({ length: count }, (_, idx) => {
      const pinA = freeA[idx], pinB = mode === "straight" ? freeB[idx] : freeB[freeB.length - 1 - idx];
      return classifyRelation(pinA, connectorA.pins[pinA] ?? "", pinB, connectorB.pins[pinB] ?? "", "positional");
    });
  }
  const usedA = new Set<string>(), usedB = new Set<string>(), matched: PinPairRelation[] = [];
  for (const pinA of freeA) {
    const netA = (connectorA.pins[pinA] ?? "").trim();
    if (!netA) continue;
    const hitB = freeB.find(pinB => !usedB.has(pinB) && (connectorB.pins[pinB] ?? "").trim().toUpperCase() === netA.toUpperCase());
    if (hitB) { usedA.add(pinA); usedB.add(hitB); matched.push(classifyRelation(pinA, netA, hitB, connectorB.pins[hitB] ?? "", "exact")); }
  }
  for (const pinA of freeA) {
    if (usedA.has(pinA)) continue;
    const netA = (connectorA.pins[pinA] ?? "").trim();
    const normA = normalizeNetName(netA);
    if (!normA.normalized) continue;
    const hitB = freeB.find(pinB => {
      if (usedB.has(pinB)) return false;
      const netB = (connectorB.pins[pinB] ?? "").trim();
      if (!netB) return false;
      const normB = normalizeNetName(netB);
      if ((normA.role === "diff_p" && normB.role !== "diff_p") || (normA.role === "diff_n" && normB.role !== "diff_n")) return false;
      return normB.normalized === normA.normalized;
    });
    if (hitB) { usedA.add(pinA); usedB.add(hitB); matched.push(classifyRelation(pinA, netA, hitB, connectorB.pins[hitB] ?? "", "normalized")); }
  }
  return matched.sort((a, b) => a.pinA.localeCompare(b.pinA, undefined, { numeric: true, sensitivity: "base" }));
}

export function pinPairsToMap(pairs: readonly PinPairRelation[]): Record<string, string> {
  return Object.fromEntries(pairs.filter(p => p.pinA && p.pinB).map(p => [p.pinA, p.pinB]));
}

export function swapPinPairTargets(pairs: readonly PinPairRelation[], indexA: number, indexB: number): PinPairRelation[] {
  if (indexA === indexB || indexA < 0 || indexB < 0 || indexA >= pairs.length || indexB >= pairs.length) return [...pairs];
  const next = pairs.map(item => ({ ...item }));
  const targetA = { pinB: next[indexA].pinB, netB: next[indexA].netB };
  next[indexA] = classifyRelation(next[indexA].pinA, next[indexA].netA, next[indexB].pinB, next[indexB].netB, "manual");
  next[indexB] = classifyRelation(next[indexB].pinA, next[indexB].netA, targetA.pinB, targetA.netB, "manual");
  return next;
}

export function proposeMultiboardLinks(connectors: readonly AutolinkConnector[], existingLinks: readonly ExistingPinLink[] = [], options: { minConfidencePct?: number } = {}): AutolinkProposal[] {
  const occupied = occupiedPinSet(existingLinks);
  const minConfidence = options.minConfidencePct ?? 25;
  const rawProposals: AutolinkProposal[] = [];

  for (let i = 0; i < connectors.length; i++) {
    for (let j = i + 1; j < connectors.length; j++) {
      const a = connectors[i], b = connectors[j];
      if (a.boardId === b.boardId) continue;
      const byNet = buildPinPairsForMode(a, b, "by-net", occupied);
      const pinCountA = Object.keys(a.pins).length, pinCountB = Object.keys(b.pins).length;
      const maxPins = Math.max(pinCountA, pinCountB, 1), minPins = Math.min(pinCountA, pinCountB);
      const sep = distanceMm(a.assemblyPositionMm, b.assemblyPositionMm);

      let score = 0;
      const rationale: string[] = [];
      const exactCount = byNet.filter(pair => pair.matchType === "exact").length;
      const normCount = byNet.filter(pair => pair.matchType === "normalized").length;
      if (byNet.length > 0) {
        score += Math.round((byNet.length / maxPins) * 34 + (exactCount / byNet.length) * 12);
        if (exactCount > 0) rationale.push(`${exactCount} exact net match${exactCount === 1 ? "" : "es"}`);
        if (normCount > 0) rationale.push(`${normCount} normalized alias match${normCount === 1 ? "" : "es"}`);
      }
      if (pinCountA === pinCountB && pinCountA >= 2) { score += 20; rationale.push(`matching ${pinCountA}-pin count`); }
      else if (minPins >= 2) { score += Math.round((minPins / maxPins) * 12); rationale.push(`${pinCountA}-pin ↔ ${pinCountB}-pin`); }

      let recommendedKind: AutolinkKind = "harness";
      let recommendedPresetId: ConnectionPresetId = "harness-24awg-150mm";
      if (sep !== null) {
        if (sep <= 15) { score += 30; recommendedKind = "mate"; recommendedPresetId = sep <= 8 ? "mezzanine-10mohm" : "header-25mohm"; rationale.push(`${sep.toFixed(1)} mm apart (board-to-board mate range)`); }
        else if (sep <= 40) { score += 18; recommendedKind = sep <= 25 ? "mate" : "harness"; recommendedPresetId = sep <= 25 ? "header-25mohm" : "harness-24awg-150mm"; rationale.push(`${sep.toFixed(1)} mm apart`); }
        else if (sep <= 150) { score += 10; recommendedKind = "harness"; recommendedPresetId = "harness-24awg-150mm"; rationale.push(`${sep.toFixed(1)} mm apart (harness)`); }
        else { score += 2; recommendedKind = "harness"; recommendedPresetId = "harness-22awg-250mm"; rationale.push(`${sep.toFixed(1)} mm apart (long harness)`); }
      } else if (byNet.length > 0 && pinCountA === pinCountB) rationale.push("no 3D exit coordinates (harness default)");

      let recommendedMode: PinMapMode = byNet.length > 0 ? "by-net" : "straight";
      let pinPairs = byNet;
      if (!pinPairs.length && pinCountA === pinCountB && minPins >= 2 && sep !== null && sep <= 40) {
        pinPairs = buildPinPairsForMode(a, b, "straight", occupied);
        recommendedMode = "straight";
        rationale.push("straight 1→1 preview (no named net matches)");
      }
      if (!pinPairs.length) continue;

      const returnPath = evaluateReturnPath(pinPairs);
      if (returnPath.hasGround && (returnPath.powerPairCount > 0 || returnPath.signalPairCount > 0)) { score += 5; rationale.push("GND return present"); }
      else if (returnPath.status === "warning") rationale.push("missing GND return");

      const confidencePct = Math.max(0, Math.min(99, score));
      if (confidencePct < minConfidence) continue;
      if (recommendedKind === "harness" && pinPairs.some(pair => pair.role === "diff_p" || pair.role === "diff_n")) {
        recommendedPresetId = pinPairs.some(pair => normalizeNetName(pair.netA).family === "USB_D") ? "diff-90ohm" : "diff-100ohm";
      }
      rawProposals.push({
        id: `autolink:${a.key}::${b.key}`,
        endpointA: a.key, boardIdA: a.boardId, boardNameA: a.boardName, connectorIdA: a.connectorId, connectorNameA: a.name,
        endpointB: b.key, boardIdB: b.boardId, boardNameB: b.boardName, connectorIdB: b.connectorId, connectorNameB: b.name,
        confidencePct, recommendedKind, recommendedPresetId, recommendedMode, separationMm: sep,
        pinCountA, pinCountB, pinPairs, rationale, returnPath, hasConflict: false,
      });
    }
  }

  rawProposals.sort((a, b) => b.confidencePct - a.confidencePct || a.endpointA.localeCompare(b.endpointA) || a.endpointB.localeCompare(b.endpointB));
  const claimed = new Set<string>();
  return rawProposals.map(proposal => {
    const conflict = proposal.pinPairs.some(p => claimed.has(`${proposal.endpointA}\u0000${p.pinA}`) || claimed.has(`${proposal.endpointB}\u0000${p.pinB}`));
    if (!conflict) for (const p of proposal.pinPairs) { claimed.add(`${proposal.endpointA}\u0000${p.pinA}`); claimed.add(`${proposal.endpointB}\u0000${p.pinB}`); }
    return conflict ? { ...proposal, hasConflict: true } : proposal;
  });
}

function normalizeBackendProposals(raw: unknown, connectors: readonly AutolinkConnector[], existingLinks: readonly ExistingPinLink[]): AutolinkProposal[] | null {
  const items = Array.isArray(rec(raw)?.proposals) ? (rec(raw)!.proposals as unknown[]) : null;
  if (!items) return null;
  const byKey = new Map(connectors.map(item => [item.key, item]));
  const occupied = occupiedPinSet(existingLinks);
  const out: AutolinkProposal[] = [];
  for (const item of items) {
    const row = rec(item), endpointA = str(row?.endpoint_a), endpointB = str(row?.endpoint_b);
    const a = byKey.get(endpointA), b = byKey.get(endpointB), pm = rec(row?.pin_map);
    if (!a || !b || a.boardId === b.boardId || !pm) continue;
    const pinPairs: PinPairRelation[] = [];
    for (const [pinA, rawPinB] of Object.entries(pm)) {
      const pinB = str(rawPinB);
      if (!pinA || !pinB || !(pinA in a.pins) || !(pinB in b.pins)) continue;
      if (occupied.has(`${endpointA}\u0000${pinA}`) || occupied.has(`${endpointB}\u0000${pinB}`)) continue;
      const netA = a.pins[pinA] ?? "", netB = b.pins[pinB] ?? "";
      const matchType: NetMatchType = netA && netB && netA.toUpperCase() === netB.toUpperCase()
        ? "exact" : netA && netB && normalizeNetName(netA).normalized === normalizeNetName(netB).normalized ? "normalized" : "manual";
      pinPairs.push(classifyRelation(pinA, netA, pinB, netB, matchType));
    }
    if (!pinPairs.length) continue;
    const sep = typeof row?.separation_mm === "number" && Number.isFinite(row.separation_mm) ? row.separation_mm : distanceMm(a.assemblyPositionMm, b.assemblyPositionMm);
    const kind: AutolinkKind = row?.link_kind === "mate" ? "mate" : "harness";
    const presetId: ConnectionPresetId = kind === "mate" ? (sep !== null && sep <= 8 ? "mezzanine-10mohm" : "header-25mohm") : (sep !== null && sep <= 150 ? "harness-24awg-150mm" : "harness-22awg-250mm");
    const conf = typeof row?.confidence === "number" && Number.isFinite(row.confidence) ? Math.max(0, Math.min(99, Math.round(row.confidence <= 1 ? row.confidence * 100 : row.confidence))) : 70;
    const rationale = Array.isArray(row?.rationale) ? row.rationale.map(entry => str(entry)).filter(Boolean) : ["backend multiboard_autolink match"];
    out.push({
      id: `autolink:${endpointA}::${endpointB}`,
      endpointA, boardIdA: a.boardId, boardNameA: a.boardName, connectorIdA: a.connectorId, connectorNameA: a.name,
      endpointB, boardIdB: b.boardId, boardNameB: b.boardName, connectorIdB: b.connectorId, connectorNameB: b.name,
      confidencePct: conf, recommendedKind: kind, recommendedPresetId: presetId, recommendedMode: "by-net",
      separationMm: sep, pinCountA: Object.keys(a.pins).length, pinCountB: Object.keys(b.pins).length,
      pinPairs, rationale, returnPath: evaluateReturnPath(pinPairs), hasConflict: false,
    });
  }
  return out;
}

export async function discoverAutolinkProposals(params: {
  assembly: AssemblyIr; designs: AssemblyDesigns | null;
  connectors: readonly AutolinkConnector[]; existingLinks: readonly ExistingPinLink[];
  invokeWorker?: WorkerInvoker;
}): Promise<AutolinkDiscoveryResult> {
  const { assembly, designs, connectors, existingLinks, invokeWorker } = params;
  if (invokeWorker && designs && assembly.boards.length >= 2) {
    try {
      const response = await invokeWorker({ method: "multiboard_autolink", params: { request: { assembly, designs: Object.fromEntries(designs.designs.map(item => [item.design_id, item])) } } });
      if (response?.ok && response.result) {
        const parsed = normalizeBackendProposals(response.result, connectors, existingLinks);
        if (parsed?.length) return { source: "backend", proposals: parsed, diagnostics: ["Proposals scored by backend multiboard_autolink."] };
      }
    } catch { /* Deterministic client fallback when backend RPC is unavailable. */ }
  }
  const proposals = proposeMultiboardLinks(connectors, existingLinks);
  return {
    source: "client",
    proposals,
    diagnostics: proposals.length
      ? ["Instant local auto-link preview (proximity + pin-count + normalized nets). Review before applying."]
      : ["No automatic cross-board connector matches found. Use Quick Connection Builder to define one manually."],
  };
}

export function applyProposalsToAssembly(
  assembly: AssemblyIr,
  proposals: readonly AutolinkProposal[],
  overrides: Readonly<Record<string, { kind?: AutolinkKind; presetId?: ConnectionPresetId; pairs?: readonly PinPairRelation[] }>> = {},
): { assembly: AssemblyIr; appliedCount: number; pinPairCount: number } {
  const nextHarnesses = [...(assembly.harnesses ?? [])];
  const nextMappings = [...(assembly.connector_mappings ?? [])];
  let appliedCount = 0, pinPairCount = 0;

  for (let idx = 0; idx < proposals.length; idx++) {
    const proposal = proposals[idx], override = overrides[proposal.id] ?? {};
    const kind = override.kind ?? proposal.recommendedKind;
    const preset = getConnectionPreset(override.presetId ?? proposal.recommendedPresetId);
    const pinMap = pinPairsToMap(override.pairs ?? proposal.pinPairs);
    const count = Object.keys(pinMap).length;
    if (!count) continue;
    const suffix = `${Date.now().toString(36)}-${idx}`;
    if (kind === "mate") {
      nextMappings.push({
        id: `connector-mate-auto-${suffix}`, name: `${proposal.connectorNameA} ↔ ${proposal.connectorNameB}`, kind: "connector-mate",
        data: { endpoint_a: proposal.endpointA, endpoint_b: proposal.endpointB, pin_map: pinMap, preset_id: preset.id, contact_resistance_ohm: preset.contactResistanceOhm, ...(preset.z0Ohm !== null ? { z0_ohm: preset.z0Ohm } : {}) },
      });
    } else {
      nextHarnesses.push({
        id: `harness-auto-${suffix}`, name: `${proposal.boardNameA} ${proposal.connectorNameA} ↔ ${proposal.boardNameB} ${proposal.connectorNameB}`,
        endpoint_a: proposal.endpointA, endpoint_b: proposal.endpointB, length_mm: preset.lengthMm, pin_map: pinMap,
        ...(preset.gaugeAwg !== null ? { gauge_awg: preset.gaugeAwg } : {}), contact_resistance_ohm: preset.contactResistanceOhm,
        ...(preset.z0Ohm !== null ? { z0_ohm: preset.z0Ohm } : {}), preset_id: preset.id,
      });
    }
    appliedCount++; pinPairCount += count;
  }
  return { assembly: { ...assembly, harnesses: nextHarnesses, connector_mappings: nextMappings }, appliedCount, pinPairCount };
}
