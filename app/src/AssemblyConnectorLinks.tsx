// SPDX-License-Identifier: Apache-2.0
// Copyright (c) Wayri contributors
import { useState } from "react";
import { AlertTriangle, ArrowRightLeft, Cable, Check, CheckCircle2, ChevronDown, ChevronRight, CircleDashed, Link2, Plus, Search, Trash2, X, Zap } from "./icons";
import type { AssemblyDesigns, AssemblyIr } from "./mcadAssembly";
import { boardOccurrences, connectorOccurrences, validateExplicitNetLink, type ExplicitNetLinkRow } from "./assemblyBoardManagerModel";
import {
  CONNECTION_PRESETS,
  applyProposalsToAssembly,
  buildPinPairsForMode,
  evaluateReturnPath,
  extractAutolinkConnectors,
  extractExistingLinks,
  getConnectionPreset,
  occupiedPinSet,
  proposeMultiboardLinks,
  swapPinPairTargets,
  type AutolinkKind,
  type AutolinkProposal,
  type ConnectionPresetId,
  type PinMapMode,
  type PinPairRelation,
} from "./multiboardAutolinkUi";
import "./assemblyConnectorLinks.css";

interface ProposalOverride {
  kind?: AutolinkKind;
  presetId?: ConnectionPresetId;
  mode?: PinMapMode;
  pairs?: PinPairRelation[];
  expanded?: boolean;
}

export default function AssemblyConnectorLinks({ assembly, designs, rows, edits, onChange, onApply, onApplyBatch, onSave, onRemove, onDiscard, onAdd }: {
  assembly: AssemblyIr; designs: AssemblyDesigns; rows: ExplicitNetLinkRow[]; edits: Record<string, ExplicitNetLinkRow>;
  onChange: (original: ExplicitNetLinkRow, value: Partial<ExplicitNetLinkRow>) => void;
  onApply: (row: ExplicitNetLinkRow) => void;
  onApplyBatch?: (nextAssembly: AssemblyIr, summary: string) => void;
  onSave: (original: ExplicitNetLinkRow, row: ExplicitNetLinkRow) => void;
  onRemove: (original: ExplicitNetLinkRow) => void; onDiscard: (original: ExplicitNetLinkRow) => void; onAdd: () => void;
}) {
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(0);
  const [autolinkOpen, setAutolinkOpen] = useState(false);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [overrides, setOverrides] = useState<Record<string, ProposalOverride>>({});
  const [autolinkNotice, setAutolinkNotice] = useState("");
  const [builderOpen, setBuilderOpen] = useState(false);
  const [builderBoardA, setBuilderBoardA] = useState("");
  const [builderConnA, setBuilderConnA] = useState("");
  const [builderBoardB, setBuilderBoardB] = useState("");
  const [builderConnB, setBuilderConnB] = useState("");
  const [builderKind, setBuilderKind] = useState<AutolinkKind>("mate");
  const [builderPreset, setBuilderPreset] = useState<ConnectionPresetId>("mezzanine-10mohm");
  const [builderMode, setBuilderMode] = useState<PinMapMode>("by-net");
  const [builderPairs, setBuilderPairs] = useState<PinPairRelation[]>([]);

  const boards = boardOccurrences(assembly, designs), connectors = connectorOccurrences(assembly, designs);
  const names = boards.map((board, index) => {
    const rawName = assembly.boards.find(item => item.id === board.id)?.name;
    return typeof rawName === "string" && rawName.trim() ? rawName : designs.designs.find(design => design.design_id === board.designId)?.name || `Board ${index + 1}`;
  });
  const boardLabels = new Map(boards.map((board, index) => [board.id, names.filter(name => name === names[index]).length > 1 ? `${names[index]} (${index + 1})` : names[index]]));
  const boardName = (endpoint: string) => boardLabels.get(connectors.find(connector => connector.occurrenceId === endpoint)?.boardId ?? "") ?? "Choose a board connector";
  const connector = (endpoint: string) => connectors.find(connector => connector.occurrenceId === endpoint);
  const pinName = (endpoint: string, id: string) => connector(endpoint)?.pins.find(pin => pin.id === id)?.net?.name ?? "unresolved net";
  const pending = rows.filter(row => !row.applied || Boolean(edits[row.id])).length;
  const visible = rows.filter(original => {
    const row = edits[original.id] ?? original;
    return [boardName(row.endpointA), connector(row.endpointA)?.name, row.pinA, pinName(row.endpointA, row.pinA), boardName(row.endpointB), connector(row.endpointB)?.name, row.pinB, pinName(row.endpointB, row.pinB)]
      .join(" ").toLowerCase().includes(query.trim().toLowerCase());
  });
  const lastPage = Math.max(0, Math.ceil(visible.length / 100) - 1), currentPage = Math.min(page, lastPage);

  const autoConnectors = autolinkOpen || builderOpen ? extractAutolinkConnectors(assembly, designs) : [];
  const existingLinks = autolinkOpen || builderOpen ? extractExistingLinks(assembly) : [];
  const occupied = autolinkOpen || builderOpen ? occupiedPinSet(existingLinks) : new Set<string>();
  const proposals = autolinkOpen ? proposeMultiboardLinks(autoConnectors, existingLinks) : [];
  const autoByKey = new Map(autoConnectors.map(item => [item.key, item]));

  const runAutolink = () => {
    const nextConnectors = extractAutolinkConnectors(assembly, designs);
    const nextProposals = proposeMultiboardLinks(nextConnectors, extractExistingLinks(assembly));
    setAutolinkOpen(true);
    setSelectedIds(nextProposals.filter(item => !item.hasConflict && item.confidencePct >= 50).map(item => item.id));
    setOverrides({});
    setAutolinkNotice(nextProposals.length
      ? `${nextProposals.length} candidate link${nextProposals.length === 1 ? "" : "s"} scored locally (proximity + pin count + normalized nets). Review before applying.`
      : "No cross-board connector matches found. Use Quick link to pick boards and connectors directly.");
  };

  const getProposalState = (proposal: AutolinkProposal) => {
    const ov = overrides[proposal.id] ?? {};
    const kind = ov.kind ?? proposal.recommendedKind;
    const presetId = ov.presetId ?? proposal.recommendedPresetId;
    const mode = ov.mode ?? proposal.recommendedMode;
    const pairs = ov.pairs ?? proposal.pinPairs;
    return { kind, presetId, mode, pairs, expanded: ov.expanded ?? false, returnPath: evaluateReturnPath(pairs) };
  };

  const patchProposal = (proposal: AutolinkProposal, patch: Partial<ProposalOverride>) => {
    setOverrides(current => ({ ...current, [proposal.id]: { ...current[proposal.id], ...patch } }));
  };

  const setProposalMode = (proposal: AutolinkProposal, mode: PinMapMode) => {
    const a = autoByKey.get(proposal.endpointA), b = autoByKey.get(proposal.endpointB);
    if (!a || !b) return;
    const current = getProposalState(proposal).pairs;
    patchProposal(proposal, { mode, pairs: buildPinPairsForMode(a, b, mode, occupied, current), expanded: true });
  };

  const commitProposals = (targets: AutolinkProposal[]) => {
    if (!targets.length) return;
    const overridesMap = Object.fromEntries(targets.map(item => {
      const state = getProposalState(item);
      return [item.id, { kind: state.kind, presetId: state.presetId, pairs: state.pairs }];
    }));
    const result = applyProposalsToAssembly(assembly, targets, overridesMap);
    if (onApplyBatch && result.appliedCount > 0) {
      onApplyBatch(result.assembly, `Applied ${result.appliedCount} link${result.appliedCount === 1 ? "" : "s"} (${result.pinPairCount} pin pair${result.pinPairCount === 1 ? "" : "s"}).`);
      setAutolinkNotice(`Applied ${result.appliedCount} link${result.appliedCount === 1 ? "" : "s"} (${result.pinPairCount} pin pairs).`);
      setSelectedIds(current => current.filter(id => !targets.some(item => item.id === id)));
      return;
    }
    if (result.pinPairCount === 1 && targets.length === 1) {
      const only = getProposalState(targets[0]).pairs[0];
      if (only) {
        onApply({ id: `connector-mate-${targets[0].connectorIdA}-${targets[0].connectorIdB}-${only.pinA}`, endpointA: targets[0].endpointA, pinA: only.pinA, endpointB: targets[0].endpointB, pinB: only.pinB, applied: false });
        setAutolinkNotice(`Applied 1 pin pair (${only.pinA} → ${only.pinB}).`);
        return;
      }
    }
    setAutolinkNotice("Multi-pin batch commit requires onApplyBatch from the host panel. Click Apply pin on individual rows below, or use Link Manager for atomic batch apply.");
  };

  const effectiveBoardA = builderBoardA || boards[0]?.id || "";
  const effectiveBoardB = builderBoardB || boards.find(board => board.id !== effectiveBoardA)?.id || "";
  const connsA = autoConnectors.filter(item => item.boardId === effectiveBoardA);
  const connsB = autoConnectors.filter(item => item.boardId === effectiveBoardB);
  const selectedConnA = connsA.find(item => item.key === builderConnA) ?? connsA[0];
  const selectedConnB = connsB.find(item => item.key === builderConnB) ?? connsB[0];
  const activeBuilderPairs = builderMode === "custom"
    ? builderPairs
    : selectedConnA && selectedConnB
      ? buildPinPairsForMode(selectedConnA, selectedConnB, builderMode, occupied, builderPairs)
      : [];
  const builderReturnPath = evaluateReturnPath(activeBuilderPairs);
  const activePreset = getConnectionPreset(builderPreset);

  const applyQuickBuilder = () => {
    if (!selectedConnA || !selectedConnB || !activeBuilderPairs.length) return;
    const pseudo: AutolinkProposal = {
      id: `quick:${selectedConnA.key}:${selectedConnB.key}`,
      endpointA: selectedConnA.key, boardIdA: selectedConnA.boardId, boardNameA: selectedConnA.boardName,
      connectorIdA: selectedConnA.connectorId, connectorNameA: selectedConnA.name,
      endpointB: selectedConnB.key, boardIdB: selectedConnB.boardId, boardNameB: selectedConnB.boardName,
      connectorIdB: selectedConnB.connectorId, connectorNameB: selectedConnB.name,
      confidencePct: 99, recommendedKind: builderKind, recommendedPresetId: builderPreset, recommendedMode: builderMode,
      separationMm: null, pinCountA: Object.keys(selectedConnA.pins).length, pinCountB: Object.keys(selectedConnB.pins).length,
      pinPairs: activeBuilderPairs, rationale: ["manual quick link"], returnPath: builderReturnPath, hasConflict: false,
    };
    commitProposals([pseudo]);
  };

  const renderPinTable = (pairs: PinPairRelation[], endpointA: string, endpointB: string, onSwap: (idx: number) => void, onRemovePair: (idx: number) => void, allowSingleApply: boolean) => (
    <div className="connector-autolink-pin-table" role="region" aria-label="Pin-to-pin relation preview">
      <table>
        <thead><tr><th>Side A pin / net</th><th aria-label="Direction" /><th>Side B pin / net</th><th>Match</th><th>Actions</th></tr></thead>
        <tbody>{pairs.map((pair, idx) => (
          <tr key={`${pair.pinA}-${pair.pinB}-${idx}`} className={pair.isReturn ? "is-return" : ""}>
            <td><b>{pair.pinA}</b> <small>{pair.netA || "unnamed"}</small></td>
            <td aria-hidden="true">→</td>
            <td><b>{pair.pinB}</b> <small>{pair.netB || "unnamed"}</small></td>
            <td><span className={`connector-link-pill role-${pair.role}`}>{pair.isReturn ? "GND" : pair.matchType}</span></td>
            <td className="connector-autolink-pin-actions">
              {idx < pairs.length - 1 && <button type="button" title="Swap target pins with next row" onClick={() => onSwap(idx)}><ArrowRightLeft size={12} /> Swap</button>}
              <button type="button" title="Remove pin pair" onClick={() => onRemovePair(idx)}><X size={12} /></button>
              {allowSingleApply && <button type="button" className="primary" onClick={() => onApply({ id: `connector-mate-${endpointA}-${endpointB}-${pair.pinA}`, endpointA, pinA: pair.pinA, endpointB, pinB: pair.pinB, applied: false })}>Apply pin</button>}
            </td>
          </tr>
        ))}</tbody>
      </table>
      {!pairs.length && <p className="connector-autolink-muted">No free pin pairs for this mapping mode. Choose another mode or connector.</p>}
    </div>
  );

  const endpointCard = (original: ExplicitNetLinkRow, row: ExplicitNetLinkRow, side: "A" | "B") => {
    const endpoint = side === "A" ? row.endpointA : row.endpointB, pinId = side === "A" ? row.pinA : row.pinB;
    const opposite = side === "A" ? row.endpointB : row.endpointA;
    const selected = connector(endpoint);
    const choices = connectors.filter(item => item.occurrenceId !== opposite && item.boardId !== connector(opposite)?.boardId);
    return <section className="connector-link-endpoint" aria-label={`Board ${side}`}>
      <div className="connector-link-board"><span className="connector-link-side">{side}</span><b title={boardName(endpoint)}>{boardName(endpoint)}</b></div>
      {original.applied ? <div className="connector-link-connector"><Cable size={15}/><b title={selected?.name}>{selected?.name ?? "Unavailable connector"}</b><small>Connector</small></div>
        : <label className="connector-link-field">Connector<select aria-label={`Connector ${side}`} value={endpoint} onChange={event => onChange(original, side === "A" ? { endpointA: event.target.value, pinA: "" } : { endpointB: event.target.value, pinB: "" })}>
          <option value="">Choose board / connector</option>{choices.map(item => <option key={item.occurrenceId} value={item.occurrenceId}>{boardName(item.occurrenceId)} / {item.name}</option>)}
        </select></label>}
      <label className="connector-link-field">Pin &amp; net<select aria-label={`Pin and net ${side}`} title={pinId ? `${pinId} · ${pinName(endpoint, pinId)}` : "Choose pin"} value={pinId} disabled={!selected} onChange={event => onChange(original, side === "A" ? { pinA: event.target.value } : { pinB: event.target.value })}>
        <option value="">Choose pin</option>{pinId && !selected?.pins.some(pin => pin.id === pinId) && <option value={pinId}>Unavailable pin</option>}
        {(selected?.pins ?? []).map(pin => <option key={pin.id} value={pin.id}>{pin.id} · {pin.net?.name ?? "unresolved net"}</option>)}
      </select></label>
    </section>;
  };

  const selectedProposals = proposals.filter(item => selectedIds.includes(item.id));
  const nonConflicting = proposals.filter(item => !item.hasConflict);
  return <div className="assembly-connector-links">
    <header className="connector-links-intro">
      <div><h2><Cable size={19}/> Connect boards</h2><p>Map one connector pin to another. Matching net names are linked only through these connections.</p></div>
      <div className="connector-links-head-actions">
        <button type="button" className="connector-link-autolink-btn" onClick={runAutolink}><Zap size={14}/> Auto-Link Boards</button>
        <button type="button" onClick={() => setBuilderOpen(open => !open)} aria-expanded={builderOpen}><ArrowRightLeft size={14}/> Quick link</button>
        <button type="button" className="connector-link-add" onClick={() => { setQuery(""); setPage(Math.floor(rows.length / 100)); onAdd(); }}><Plus size={15}/> Add connection</button>
      </div>
    </header>

    {autolinkOpen && (
      <section className="connector-autolink-panel" aria-label="Auto-link board proposals">
        <header className="connector-autolink-head">
          <div><b>Auto-Link Proposals</b><small>{autolinkNotice || "Review proposed board-to-board mates and harnesses before applying."}</small></div>
          <div className="connector-autolink-actions">
            <button type="button" className="primary" disabled={!selectedProposals.length || (!onApplyBatch && selectedProposals.some(item => getProposalState(item).pairs.length > 1))} onClick={() => commitProposals(selectedProposals)}>Apply Selected ({selectedProposals.length})</button>
            <button type="button" disabled={!nonConflicting.length || (!onApplyBatch && nonConflicting.some(item => getProposalState(item).pairs.length > 1))} onClick={() => commitProposals(nonConflicting)}>Apply All ({nonConflicting.length})</button>
            <button type="button" aria-label="Close auto-link proposals" onClick={() => setAutolinkOpen(false)}><X size={13}/></button>
          </div>
        </header>
        {!onApplyBatch && proposals.some(item => item.pinPairs.length > 1) && (
          <p className="connector-autolink-warn" role="status"><AlertTriangle size={13}/> Expand a proposal to apply single pins directly, or open Link Manager for atomic multi-pin batch commit.</p>
        )}
        <div className="connector-autolink-list">
          {proposals.map(proposal => {
            const state = getProposalState(proposal);
            const checked = selectedIds.includes(proposal.id);
            return (
              <div key={proposal.id} className={`connector-autolink-card ${checked ? "is-selected" : ""}`}>
                <div className="connector-autolink-row">
                  <label className="connector-autolink-check">
                    <input type="checkbox" checked={checked} onChange={event => setSelectedIds(current => event.target.checked ? [...current, proposal.id] : current.filter(id => id !== proposal.id))} />
                    <span><b>{proposal.boardNameA} · {proposal.connectorNameA}</b> ↔ <b>{proposal.boardNameB} · {proposal.connectorNameB}</b></span>
                  </label>
                  <span className="connector-link-pill confidence">{proposal.confidencePct}% match</span>
                  <button type="button" className={`connector-link-pill kind-${state.kind}`} title="Toggle Board-to-Board Mate vs Wire Harness" onClick={() => patchProposal(proposal, { kind: state.kind === "mate" ? "harness" : "mate", presetId: state.kind === "mate" ? "harness-24awg-150mm" : "header-25mohm" })}>
                    {state.kind === "mate" ? "Board-to-Board Mate" : "Wire Harness"}
                  </button>
                  <span className={`connector-link-pill return-${state.returnPath.status}`} title={state.returnPath.note}>
                    {state.returnPath.hasGround ? <><Check size={11}/> GND ok</> : <><AlertTriangle size={11}/> No GND</>}
                  </span>
                  <button type="button" aria-expanded={state.expanded} onClick={() => patchProposal(proposal, { expanded: !state.expanded })}>
                    {state.expanded ? <ChevronDown size={13}/> : <ChevronRight size={13}/>} {state.pairs.length} pin{state.pairs.length === 1 ? "" : "s"}
                  </button>
                </div>
                <p className="connector-autolink-rationale">{proposal.rationale.join(" · ")}{proposal.hasConflict ? " · shares pins with a higher-ranked proposal" : ""}</p>
                {state.expanded && (
                  <div className="connector-autolink-detail">
                    <div className="connector-autolink-controls">
                      <label>Pin mapping
                        <select value={state.mode} onChange={event => setProposalMode(proposal, event.target.value as PinMapMode)}>
                          <option value="by-net">Auto by net</option>
                          <option value="straight">Straight 1→1</option>
                          <option value="reversed">Reversed 1→N</option>
                          <option value="custom">Custom</option>
                        </select>
                      </label>
                      <label>Preset
                        <select value={state.presetId} onChange={event => {
                          const next = getConnectionPreset(event.target.value as ConnectionPresetId);
                          patchProposal(proposal, { presetId: next.id, kind: next.kind });
                        }}>
                          {CONNECTION_PRESETS.map(preset => <option key={preset.id} value={preset.id}>{preset.label}</option>)}
                        </select>
                      </label>
                    </div>
                    {renderPinTable(
                      state.pairs,
                      proposal.endpointA,
                      proposal.endpointB,
                      idx => patchProposal(proposal, { mode: "custom", pairs: swapPinPairTargets(state.pairs, idx, idx + 1) }),
                      idx => patchProposal(proposal, { mode: "custom", pairs: state.pairs.filter((_, i) => i !== idx) }),
                      !onApplyBatch,
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </section>
    )}

    {builderOpen && (
      <section className="connector-quick-builder" aria-label="Quick connection builder">
        <header className="connector-autolink-head">
          <div><b>Quick Connection Builder</b><small>Pick two boards and connectors, choose Mate vs Harness and pin mode, then apply in one click.</small></div>
          <button type="button" aria-label="Close quick connection builder" onClick={() => setBuilderOpen(false)}><X size={13}/></button>
        </header>
        <div className="connector-quick-grid">
          <label>Board A<select value={effectiveBoardA} onChange={event => { setBuilderBoardA(event.target.value); setBuilderConnA(""); setBuilderPairs([]); }}>{boards.map(board => <option key={board.id} value={board.id}>{boardLabels.get(board.id) ?? board.name}</option>)}</select></label>
          <label>Connector A<select value={selectedConnA?.key ?? ""} onChange={event => { setBuilderConnA(event.target.value); setBuilderPairs([]); }}>{connsA.map(item => <option key={item.key} value={item.key}>{item.name} ({Object.keys(item.pins).length} pins)</option>)}</select></label>
          <label>Board B<select value={effectiveBoardB} onChange={event => { setBuilderBoardB(event.target.value); setBuilderConnB(""); setBuilderPairs([]); }}>{boards.filter(board => board.id !== effectiveBoardA).map(board => <option key={board.id} value={board.id}>{boardLabels.get(board.id) ?? board.name}</option>)}</select></label>
          <label>Connector B<select value={selectedConnB?.key ?? ""} onChange={event => { setBuilderConnB(event.target.value); setBuilderPairs([]); }}>{connsB.map(item => <option key={item.key} value={item.key}>{item.name} ({Object.keys(item.pins).length} pins)</option>)}</select></label>
        </div>
        <div className="connector-autolink-controls">
          <div className="connector-kind-toggle" role="group" aria-label="Connection type">
            <button type="button" aria-pressed={builderKind === "mate"} onClick={() => { setBuilderKind("mate"); setBuilderPreset("mezzanine-10mohm"); }}>Board-to-Board Mate</button>
            <button type="button" aria-pressed={builderKind === "harness"} onClick={() => { setBuilderKind("harness"); setBuilderPreset("harness-24awg-150mm"); }}>Wire Harness</button>
          </div>
          <label>Preset
            <select value={builderPreset} onChange={event => { const p = getConnectionPreset(event.target.value as ConnectionPresetId); setBuilderPreset(p.id); setBuilderKind(p.kind); }}>
              {CONNECTION_PRESETS.map(preset => <option key={preset.id} value={preset.id}>{preset.label}</option>)}
            </select>
          </label>
          <label>Pin mapping
            <select value={builderMode} onChange={event => {
              const mode = event.target.value as PinMapMode;
              if (mode === "custom") setBuilderPairs(activeBuilderPairs);
              setBuilderMode(mode);
            }}>
              <option value="by-net">Auto by net</option>
              <option value="straight">Straight 1→1</option>
              <option value="reversed">Reversed 1→N</option>
              <option value="custom">Custom</option>
            </select>
          </label>
          <span className={`connector-link-pill return-${builderReturnPath.status}`} title={builderReturnPath.note}>
            {builderReturnPath.hasGround ? <><Check size={11}/> GND ok</> : <><AlertTriangle size={11}/> No GND</>}
          </span>
          <button type="button" className="primary" disabled={!selectedConnA || !selectedConnB || !activeBuilderPairs.length || (!onApplyBatch && activeBuilderPairs.length > 1)} onClick={applyQuickBuilder}>Apply link ({activeBuilderPairs.length})</button>
        </div>
        <p className="connector-autolink-rationale">{activePreset.note} · R_contact {(activePreset.contactResistanceOhm * 1000).toFixed(0)} mΩ{activePreset.z0Ohm ? ` · Z₀ ${activePreset.z0Ohm} Ω` : ""}{activePreset.lengthMm ? ` · ${activePreset.lengthMm} mm` : ""}</p>
        {selectedConnA && selectedConnB && renderPinTable(
          activeBuilderPairs,
          selectedConnA.key,
          selectedConnB.key,
          idx => { setBuilderMode("custom"); setBuilderPairs(swapPinPairTargets(activeBuilderPairs, idx, idx + 1)); },
          idx => { setBuilderMode("custom"); setBuilderPairs(activeBuilderPairs.filter((_, i) => i !== idx)); },
          !onApplyBatch,
        )}
      </section>
    )}

    <div className="connector-links-toolbar"><label><Search size={14}/><input aria-label="Find connector links" placeholder="Find a board, connector or net" value={query} onChange={event => { setQuery(event.target.value); setPage(0); }}/>{query && <button onClick={() => { setQuery(""); setPage(0); }} aria-label="Clear link search"><X size={13}/></button>}</label>
      <span><CheckCircle2 size={13}/>{rows.filter(row => row.applied).length} applied</span>{pending > 0 && <span className="pending"><CircleDashed size={13}/>{pending} pending</span>}
    </div>
    <div className="connector-link-cards">{visible.slice(currentPage * 100, (currentPage + 1) * 100).map(original => {
      const row = edits[original.id] ?? original;
      let issue = ""; try { validateExplicitNetLink(assembly, designs, row); } catch (error) { issue = error instanceof Error ? error.message : "Review both connectors and pins."; }
      const changed = Boolean(edits[original.id]);
      const state = issue ? "Needs setup" : original.applied && !changed ? "Applied" : changed ? "Unsaved edit" : "Ready to connect";
      return <article key={original.id} className={`connector-link-card ${issue ? "incomplete" : original.applied && !changed ? "applied" : "pending"}`} aria-label={`Connection: ${boardName(row.endpointA)} to ${boardName(row.endpointB)}`}>
        <div className="connector-link-flow">{endpointCard(original, row, "A")}<div className="connector-link-bridge" aria-label="Pin-to-pin connection"><i/><span><Link2 size={20}/></span><i/></div>{endpointCard(original, row, "B")}</div>
        <footer><div className="connector-link-state">{original.applied && !changed && !issue ? <CheckCircle2 size={14}/> : <CircleDashed size={14}/>}<b>{state}</b>{issue && <small>{issue}</small>}</div>
          <div className="connector-link-actions">{original.applied ? <><button className="primary" disabled={!changed || Boolean(issue)} onClick={() => onSave(original, row)}>Save changes</button>{changed && <button onClick={() => onDiscard(original)}>Discard edit</button>}<button onClick={() => onRemove(original)} aria-label={`Remove connection from ${boardName(row.endpointA)} to ${boardName(row.endpointB)}`}><Trash2 size={13}/> Remove</button></>
            : <><button className="primary" disabled={Boolean(issue)} onClick={() => onApply(row)}>Apply connection</button><button onClick={() => onDiscard(original)}>Discard</button></>}</div>
        </footer>
      </article>;
    })}</div>
    {lastPage > 0 && <div className="connector-links-pagination"><button disabled={currentPage === 0} onClick={() => setPage(currentPage - 1)}>Previous</button><span>Page {currentPage + 1} of {lastPage + 1}</span><button disabled={currentPage === lastPage} onClick={() => setPage(currentPage + 1)}>Next</button></div>}
    {!visible.length && <div className="connector-links-empty"><Link2 size={28}/><b>{query ? "No connections match your search" : "Connect your first pair of boards"}</b><p>{query ? "Search by board, connector, pin or net name." : "Choose two board connectors, match their pins, then apply the connection."}</p>{query ? <button onClick={() => setQuery("")}>Clear search</button> : <button onClick={onAdd}><Plus size={14}/> Add connection</button>}</div>}
  </div>;
}
