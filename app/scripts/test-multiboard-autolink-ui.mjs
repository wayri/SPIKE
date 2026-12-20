// SPDX-License-Identifier: Apache-2.0
// Copyright (c) Wayri contributors
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import ts from "typescript";
import { importTestTypescript } from "./import-test-typescript.mjs";

const api = await importTestTypescript("multiboardAutolinkUi");
const managerModel = await importTestTypescript("assemblyBoardManagerModel");

// 1. Net normalization & diff-pair polarity safety
assert.deepEqual(api.normalizeNetName("+3.3V").normalized, "3V3");
assert.equal(api.normalizeNetName("VCC_3V3").normalized, "3V3");
assert.equal(api.normalizeNetName("VBUS_5V").normalized, "5V");
assert.equal(api.normalizeNetName("+5.0V").normalized, "5V");
assert.equal(api.normalizeNetName("PGND").role, "ground");
assert.equal(api.normalizeNetName("DGND").normalized, "GND");
assert.equal(api.normalizeNetName("CAN_H").normalized, "CANH");
assert.equal(api.normalizeNetName("USB_D+").role, "diff_p");
assert.equal(api.normalizeNetName("USB_D-").role, "diff_n");
assert.notEqual(api.normalizeNetName("ETH_TX_P").normalized, api.normalizeNetName("ETH_TX_N").normalized);

// 2. Presets coverage (exact Founder list)
const presetLabels = api.CONNECTION_PRESETS.map(p => p.label);
for (const expected of ["22 AWG / 250 mm", "24 AWG / 150 mm", "Mezzanine 10 mΩ", "Header 25 mΩ", "Z₀ = 50 Ω", "Z₀ = 90 Ω", "Z₀ = 100 Ω"]) {
  assert.ok(presetLabels.includes(expected), `Missing preset: ${expected}`);
}

// 3. Pin mapping modes: straight, reversed, by-net, manual swap, natural sort
const connA = {
  key: "A::J1", boardId: "A", boardName: "Controller", connectorId: "J1", name: "J1",
  pins: { "1": "+3.3V", "2": "GND", "3": "I2C_SDA", "10": "CAN_H" },
  positionMm: [0, 0, 0], assemblyPositionMm: [0, 0, 0],
};
const connB = {
  key: "B::J2", boardId: "B", boardName: "Power", connectorId: "J2", name: "J2",
  pins: { "1": "VCC_3V3", "2": "PGND", "3": "I2C_SDA", "10": "CANH" },
  positionMm: [0, 0, 0], assemblyPositionMm: [0, 0, 6],
};
const connNoGndA = {
  key: "A::J3", boardId: "A", boardName: "Controller", connectorId: "J3", name: "J3",
  pins: { "1": "5V", "2": "USB_D+", "3": "USB_D-" },
  positionMm: [0, 0, 0], assemblyPositionMm: [0, 0, 0],
};
const connNoGndB = {
  key: "B::J4", boardId: "B", boardName: "Power", connectorId: "J4", name: "J4",
  pins: { "1": "VBUS_5V", "2": "USB_DP", "3": "USB_DN" },
  positionMm: [0, 0, 0], assemblyPositionMm: [120, 0, 0],
};

const straight = api.buildPinPairsForMode(connA, connB, "straight");
assert.deepEqual(straight.map(p => [p.pinA, p.pinB]), [["1", "1"], ["2", "2"], ["3", "3"], ["10", "10"]]);

const reversed = api.buildPinPairsForMode(connA, connB, "reversed");
assert.deepEqual(reversed.map(p => [p.pinA, p.pinB]), [["1", "10"], ["2", "3"], ["3", "2"], ["10", "1"]]);

const byNet = api.buildPinPairsForMode(connA, connB, "by-net");
assert.equal(byNet.length, 4);
assert.equal(byNet.find(p => p.pinA === "3").matchType, "exact");
assert.equal(byNet.find(p => p.pinA === "1").matchType, "normalized");
assert.equal(byNet.find(p => p.pinA === "2").isReturn, true);
assert.equal(byNet.find(p => p.pinA === "10").matchType, "normalized");
assert.equal(api.evaluateReturnPath(byNet).status, "ok");

// Polarity protection: USB D+ must never cross-match USB D-
const diffPairs = api.buildPinPairsForMode(connNoGndA, connNoGndB, "by-net");
assert.equal(diffPairs.find(p => p.pinA === "2").pinB, "2");
assert.equal(diffPairs.find(p => p.pinA === "3").pinB, "3");
assert.equal(api.evaluateReturnPath(diffPairs).status, "warning");
assert.match(api.evaluateReturnPath(diffPairs).note, /No GND/);

// Manual swap
const swapped = api.swapPinPairTargets(straight, 0, 1);
assert.deepEqual(swapped.slice(0, 2).map(p => [p.pinA, p.pinB]), [["1", "2"], ["2", "1"]]);
assert.equal(swapped[0].matchType, "manual");

// 4. Auto-link scoring, proximity mate vs harness, return-path check & conflict flagging
const proposals = api.proposeMultiboardLinks([connA, connB, connNoGndA, connNoGndB]);
assert.equal(proposals[0].endpointA, "A::J1");
assert.equal(proposals[0].endpointB, "B::J2");
assert.equal(proposals[0].recommendedKind, "mate");
assert.equal(proposals[0].recommendedPresetId, "mezzanine-10mohm");
assert.ok(proposals[0].confidencePct >= 85, `Expected high confidence, got ${proposals[0].confidencePct}`);
assert.equal(proposals[0].returnPath.status, "ok");
assert.equal(proposals[0].hasConflict, false);

const usbHarness = proposals.find(p => p.endpointA === "A::J3" && p.endpointB === "B::J4");
assert.ok(usbHarness);
assert.equal(usbHarness.recommendedKind, "harness");
assert.equal(usbHarness.recommendedPresetId, "diff-90ohm");
assert.equal(usbHarness.returnPath.status, "warning");

// Occupied pins skip already-linked pairs
const occupiedProposals = api.proposeMultiboardLinks([connA, connB], [{ endpointA: "A::J1", endpointB: "B::J2", pinMap: { "1": "1", "2": "2", "3": "3", "10": "10" } }]);
assert.equal(occupiedProposals.length, 0);

// 5. Backend RPC bridge & graceful local fallback
const assembly = {
  contract: "spike/assembly-ir/v1", assembly_id: "asm-1", name: "Dual Board",
  boards: [
    { id: "A", name: "Controller", design_id: "da", frame: { frame_id: "A", parent_frame_id: "world", units: "mm", handedness: "right", transform: [1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1] } },
    { id: "B", name: "Power", design_id: "db", frame: { frame_id: "B", parent_frame_id: "world", units: "mm", handedness: "right", transform: [1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,6,1] } },
  ],
  connector_mappings: [
    { id: "cm1", kind: "connector", data: { board_id: "A", connector_id: "J1", position_mm: [0,0,0], pins: { "1": "+3.3V", "2": "GND" } } },
    { id: "cm2", kind: "connector", data: { board_id: "B", connector_id: "J2", position_mm: [0,0,0], pins: { "1": "VCC_3V3", "2": "PGND" } } },
  ],
  harnesses: [], parts: [],
};
const designs = {
  contract: "spike/assembly-designs/v1", active_design_id: "da",
  designs: [
    { design_id: "da", name: "Controller", nets: [{ id: "+3.3V", name: "+3.3V" }, { id: "GND", name: "GND" }] },
    { design_id: "db", name: "Power", nets: [{ id: "VCC_3V3", name: "VCC_3V3" }, { id: "PGND", name: "PGND" }] },
  ],
};
const extracted = api.extractAutolinkConnectors(assembly, designs);
assert.equal(extracted.length, 2);
const fallbackRes = await api.discoverAutolinkProposals({
  assembly, designs, connectors: extracted, existingLinks: [],
  invokeWorker: async () => ({ ok: false, error: "method unavailable" }),
});
assert.equal(fallbackRes.source, "client");
assert.equal(fallbackRes.proposals.length, 1);

const backendRes = await api.discoverAutolinkProposals({
  assembly, designs, connectors: extracted, existingLinks: [],
  invokeWorker: async req => {
    assert.equal(req.method, "multiboard_autolink");
    return { ok: true, result: { proposals: [{ endpoint_a: "A::J1", endpoint_b: "B::J2", pin_map: { "1": "1", "2": "2" }, confidence: 0.94, link_kind: "mate", separation_mm: 6, rationale: ["backend exact match"] }] } };
  },
});
assert.equal(backendRes.source, "backend");
assert.equal(backendRes.proposals[0].confidencePct, 94);
assert.equal(backendRes.proposals[0].recommendedKind, "mate");

// 6. Atomic applyProposalsToAssembly
const applied = api.applyProposalsToAssembly(assembly, proposals.slice(0, 1));
assert.equal(applied.appliedCount, 1);
assert.equal(applied.pinPairCount, 4);
assert.equal(applied.assembly.connector_mappings.filter(m => m.kind === "connector-mate").length, 1);

const appliedHarness = api.applyProposalsToAssembly(assembly, [usbHarness]);
assert.equal(appliedHarness.appliedCount, 1);
assert.equal(appliedHarness.assembly.harnesses.length, 1);
assert.equal(appliedHarness.assembly.harnesses[0].z0_ohm, 90);

// 7. Render check on AssemblyConnectorLinks (Auto-Link Boards + Quick link buttons present, zero raw private imports)
const srcLinks = readFileSync(new URL("../src/AssemblyConnectorLinks.tsx", import.meta.url), "utf8");
const srcGraph = readFileSync(new URL("../src/ConnectorGraphEditor.tsx", import.meta.url), "utf8");
const srcHelper = readFileSync(new URL("../src/multiboardAutolinkUi.ts", import.meta.url), "utf8");
for (const [label, code] of [["AssemblyConnectorLinks", srcLinks], ["ConnectorGraphEditor", srcGraph], ["multiboardAutolinkUi", srcHelper]]) {
  assert.doesNotMatch(code, /spatial_complex|scbin|webTransport|SigHarmonic/, `${label} must stay free of EKIPS-private imports`);
  assert.match(code, /SPDX-License-Identifier:\s*Apache-2\.0/, `${label} must carry Apache-2.0 header`);
}

const js = ts.transpileModule(srcLinks, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX } }).outputText;
const mod = { exports: {} };
new Function("require", "module", "exports", js)(
  name => name === "react" ? React
    : name === "./assemblyBoardManagerModel" ? managerModel
    : name === "./multiboardAutolinkUi" ? api
    : name === "./icons" ? new Proxy({}, { get: () => () => null })
    : name.endsWith(".css") ? {}
    : name === "react/jsx-runtime" ? { jsx: React.createElement, jsxs: React.createElement, Fragment: React.Fragment }
    : (() => { throw new Error(`Unexpected import ${name}`); })(),
  mod, mod.exports,
);
const html = renderToStaticMarkup(React.createElement(mod.exports.default, {
  assembly, designs, rows: [], edits: {}, onChange() {}, onApply() {}, onApplyBatch() {}, onSave() {}, onRemove() {}, onDiscard() {}, onAdd() {},
}));
assert.match(html, /Auto-Link Boards/);
assert.match(html, /Quick link/);

console.log("Multi-board Auto-Link UI PASSED: straight/reversed/by-net/swap/return-path, diff polarity, backend+fallback, atomic apply, Apache-2.0 clean.");
