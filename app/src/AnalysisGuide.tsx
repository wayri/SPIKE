// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
import { useEffect, useMemo, useRef, useState } from "react";
import { ArrowLeft, ArrowRight, CircleHelp, Focus, X } from "./icons";
import { usePanelPresentation } from "./panelPresentation";
import "./AnalysisGuide.css";

export type GuideDestination = "board-import" | "emerge" | "emerge-emi" | "emerge-em-result" | "pi" | "si" | "emi" | "thermal" | "circuit" | "results";
type GuideFlow = "elmer-gmsh" | "emerge-si" | "emerge-radiation" | "multiboard-autolink" | "pi" | "pi-peec" | "si" | "emi" | "thermal" | "thermal-board" | "circuit";
type GuideStep = { title: string; instruction: string; destination?: GuideDestination; selectors: string[]; optional?: boolean };

const importStep: GuideStep = {
  title: "Import a board or open a .spike v3 example",
  instruction: "Use Import to load a KiCad/IPC-2581/ODB++ board or open a package from examples/packages/. Inspect the stackup and validation warnings first.",
  destination: "board-import",
  selectors: ['[data-guide="board-import"]', '.ribbon-home .tool[title="Import"]', '.ribbon-tools .tool[title="Import"]'],
};

const resultStep: GuideStep = {
  title: "Inspect the result",
  instruction: "Review returned plots, units, model status, residuals, and warnings. A visible curve alone does not establish solver validation.",
  destination: "results",
  selectors: ['[data-guide="emerge-result"]', '.result-visualizer', '[data-guide="results"]', '.extension-output'],
  optional: true,
};

const flows: Record<GuideFlow, { label: string; capability: string; next: string; steps: GuideStep[] }> = {
  "elmer-gmsh": {
    label: "Elmer FEM & Gmsh 5.0.0 (opt-in)",
    capability: "Requires user-installed Gmsh 5.0.0 (or 4.15.2) and SHA-256-pinned ElmerSolver. Supports steady thermal (q / rho), elasticity, electrostatics, and magnetostatics via SIF/VTU.",
    next: "Inspect returned VTU field ranges, heat/force balance, and mesh refinement sensitivity; keep external-engine versions recorded.",
    steps: [importStep, {
      title: "Verify Gmsh & Elmer runtimes",
      instruction: "Open Settings → External engines and confirm offline probe readiness for Gmsh 5.0.0/4.15.2 and ElmerSolver.",
      destination: "thermal",
      selectors: ['[data-guide="thermal-setup"]', '.ribbon-thermal'],
      optional: true,
    }, {
      title: "Generate tetrahedral OCC volume mesh",
      instruction: "Assign reviewed layer and solid material properties, set refinement limits, and emit MSH 4.2 tetra volumes.",
      destination: "thermal",
      selectors: ['[data-guide="thermal-run"]'],
      optional: true,
    }, {
      title: "Run Elmer FEM case",
      instruction: "Review SIF boundaries (heat sources, contacts, convection, fixed faces) and execute ElmerSolver. Results return via vtu_field_bridge.",
      destination: "thermal",
      selectors: ['[data-guide="thermal-run"]'],
      optional: true,
    }, resultStep],
  },
  "multiboard-autolink": {
    label: "Multi-board Auto-Link & harness",
    capability: "Scores cross-board pairs by 3D proximity, pin count, and normalized nets (5V/3V3/GND/SPI/I2C/UART/CAN/diff pairs). User review is required before saving.",
    next: "Save boards and links into the .spike v3 package before running coupled multi-board PI, SI, thermal, or EM studies.",
    steps: [{
      title: "Load two or more board occurrences",
      instruction: "Open Multi-board workspace (or mezzanine_power_si.spike / harness_power_si.spike from examples/packages/).",
      destination: "board-import",
      selectors: ['[data-guide="board-import"]'],
      optional: true,
    }, {
      title: "Run Auto-Link Boards",
      instruction: "Open Connector links or Link Manager and click Auto-Link Boards. Inspect confidence %, Mate vs Harness badge, and GND return check.",
      selectors: ['.connector-link-autolink-btn', '.connector-graph-autolink-btn'],
      optional: true,
    }, {
      title: "Review pin mapping & presets",
      instruction: "Choose Auto by net, Straight 1→1, Reversed 1→N, or Custom, swap pins if needed, and pick a preset (22/24 AWG, 10/25 mΩ, Z₀ = 50/90/100 Ω).",
      selectors: ['.connector-autolink-panel', '.connector-graph-autolink-panel'],
      optional: true,
    }, {
      title: "Apply & save",
      instruction: "Click Apply Selected / Apply All, then Save boards and links.",
      selectors: ['.connector-autolink-actions button.primary'],
      optional: true,
    }],
  },
  "emerge-si": {
    label: "HF / SI EMerge 3.0 S-parameters",
    capability: "EMerge is optional. SPIKE enables its S-parameter route only when the trusted runtime probe reports si_s_parameters; imported-board results remain unvalidated.",
    next: "Compare selected frequency traces and port definitions with the setup; retain model status and warnings with exports.",
    steps: [importStep, {
      title: "Open HF / SI",
      instruction: "Open HF / SI. The S-parameter solver selector controls S-parameters and Ports; impedance, crosstalk, eye, and Touchstone keep internal paths.",
      destination: "si",
      selectors: ['[data-guide="si-setup"]'],
    }, {
      title: "Check and select EMerge",
      instruction: "Use Check Emerge when needed. Select EMerge only after the trusted runtime probe reports si_s_parameters.",
      destination: "si",
      selectors: ['[data-guide="si-sparameter-solver"]', '[data-guide="si-check-emerge"]'],
    }, {
      title: "Open the EMerge port setup",
      instruction: "Choose S-parameters or Ports. With EMerge selected and available, either opens the EMerge SI setup.",
      destination: "si",
      selectors: ['[data-guide="si-sparameters"]', '[data-guide="si-ports"]'],
    }, {
      title: "Set nets, ports, sweep & mesh",
      instruction: "Choose signal and return nets, aligned pads, frequency range, sample count, and mesh resolution.",
      destination: "si",
      selectors: ['[data-guide="emerge-emi-setup"]', '[data-guide="emerge-frequency"]'],
    }, {
      title: "Run S-parameters",
      instruction: "Review setup, then click Run beside EMerge SI/S-parameters.",
      destination: "si",
      selectors: ['[data-guide="emerge-si-run"]'],
    }, { ...resultStep, destination: "si", selectors: ['[data-guide="emerge-si-result"]'] }],
  },
  "emerge-radiation": {
    label: "EMerge 3.0 & Optycal radiation",
    capability: "External EMerge 3.0.10 (+ optional Optycal 0.2.0 PEC structural scattering). Relative patterns do not establish calibrated gain or EMI compliance.",
    next: "Inspect the 3D pattern, angular principal cuts, S11, and optional dielectric/PEC scattering warnings.",
    steps: [importStep, {
      title: "Open EMerge in EM",
      instruction: "Open EM → EMerge. Browse EMergeExamples for retained radiation, radome, and near-field studies.",
      destination: "emerge-emi",
      selectors: ['[data-guide="emerge-emi-setup"]', '.tool[title="EMerge"]'],
    }, {
      title: "Set geometry, ports & optional radome",
      instruction: "Select signal/return nets and pads, sweep frequency, and optionally add a dielectric radome cover or Optycal PEC obstacle.",
      destination: "emerge-emi",
      selectors: ['[data-guide="emerge-emi-setup"]', '[data-guide="emerge-radome"]'],
    }, {
      title: "Check runtime",
      instruction: "Click Check EMerge runtime and confirm the selected interpreter reports radiation_pattern.",
      destination: "emerge-emi",
      selectors: ['[data-guide="emerge-emi-probe"]'],
    }, {
      title: "Run radiation analysis",
      instruction: "Click Run beside EMerge radiation when ready. The guide never clicks Run automatically.",
      destination: "emerge-emi",
      selectors: ['[data-guide="emerge-emi-run-radiation"]'],
    }, {
      ...resultStep,
      destination: "emerge-em-result",
      selectors: ['[data-guide="emerge-em-result"]'],
      instruction: "Inspect 3D patterns, angular cuts, and chamber overlay. Relative patterns are not an EMI compliance prediction.",
    }],
  },
  pi: {
    label: "SPIKE copper DC / PI",
    capability: "SPIKE Copper Geometry DC solves an approximate resistive network over tracks, vias, pads, and zones. Zone results require convergence review.",
    next: "Compare voltage drop and current density against limits; refine zone meshes where sensitive.",
    steps: [importStep, {
      title: "Choose copper DC",
      instruction: "Open PI → DC drop and verify SPIKE Copper Geometry DC is selected.",
      destination: "pi",
      selectors: ['[data-guide="pi-analysis"]', '.tool[title="DC drop"]'],
    }, {
      title: "Configure sources, loads & returns",
      instruction: "Select power/return nets, exact anchors, stackup, and limits.",
      destination: "pi",
      selectors: ['[data-guide="pi-setup"]', '.pi-run-dialog'],
    }, {
      title: "Run PI",
      instruction: "Click Run PI after reviewing preflight warnings.",
      destination: "pi",
      selectors: ['[data-guide="pi-run"]', '.tool[title="Run PI"]'],
    }, resultStep],
  },
  "pi-peec": {
    label: "SPIKE PEEC AC / transient",
    capability: "Native PEEC AC/RLCG and transient modes are experimental and approximate.",
    next: "Check passivity, energy conservation, and convergence diagnostics against a DC or analytical reference.",
    steps: [importStep, {
      title: "Choose PEEC workflow",
      instruction: "Open PI → AC sweep or Transient.",
      destination: "pi",
      selectors: ['.tool[title="AC sweep"]', '.tool[title="Transient"]'],
    }, {
      title: "Review model & limits",
      instruction: "Set terminals, excitation, frequency/time grid, and memory budget.",
      destination: "pi",
      selectors: ['[data-guide="pi-setup"]', '.pi-run-dialog'],
    }, {
      title: "Run experimental PEEC",
      instruction: "Start Run only after eligibility checks pass.",
      destination: "pi",
      selectors: ['.tool[title="Run PI"]'],
    }, resultStep],
  },
  si: {
    label: "HF / SI SPIKE internal",
    capability: "Internal geometry-derived SI supports bounded channel and coupled-pair studies experimentally. SPIKE internal is the default.",
    next: "Check reference paths, passivity, reciprocity, and port matching before comparing Touchstone or measured data.",
    steps: [importStep, {
      title: "Keep SPIKE internal selected",
      instruction: "Open HF / SI and confirm SPIKE internal is selected in the S-parameter solver selector.",
      destination: "si",
      selectors: ['[data-guide="si-setup"]', '[data-guide="si-sparameter-solver"]'],
    }, {
      title: "Choose an SI analysis",
      instruction: "Open impedance, S-parameters, NEXT/FEXT, eye, or Touchstone workflows.",
      destination: "si",
      selectors: ['[data-guide="si-sparameters"]'],
    }, {
      title: "Run supported channel",
      instruction: "Configure endpoints and click Run when preflight reports a supported setup.",
      destination: "si",
      selectors: ['[data-guide="si-run"]'],
      optional: true,
    }, resultStep],
  },
  emi: {
    label: "SPIKE EMI screening",
    capability: "Built-in EMI screening is a prioritization risk estimate, not a full-wave compliance solver.",
    next: "Review flagged loops and return discontinuities; use opt-in EMerge/Optycal or lab measurements for emission levels.",
    steps: [importStep, {
      title: "Open EM setup & run preflight",
      instruction: "Select candidate/return nets and enter traceable dV/dt, dI/dt, and loop parameters.",
      destination: "emi",
      selectors: ['[data-guide="emi-setup"]', '[data-guide="emi-preflight"]', '.ribbon-emi'],
    }, {
      title: "Run risk screen",
      instruction: "Inspect relative risk rankings and warnings.",
      destination: "emi",
      selectors: ['[data-guide="emi-run"]', '.tool[title="Risk screen"]'],
      optional: true,
    }, resultStep],
  },
  thermal: {
    label: "SPIKE object thermal",
    capability: "Built-in steady/transient object thermal is a lumped RC estimate, not a spatial temperature field.",
    next: "Inspect object peaks, transient histories, and energy balance; escalate to Elmer FEM for solid 3D conduction.",
    steps: [importStep, {
      title: "Open Thermal setup",
      instruction: "Assign component power W, Rth K/W, heat capacity J/K, and ambient conditions.",
      destination: "thermal",
      selectors: ['[data-guide="thermal-setup"]', '.ribbon-thermal'],
    }, {
      title: "Run thermal analysis",
      instruction: "Click Run after verifying explicit heat paths.",
      destination: "thermal",
      selectors: ['[data-guide="thermal-run"]'],
      optional: true,
    }, { ...resultStep, destination: "thermal", selectors: ['.thermal-native-results', '.thermal-validation.valid', '[data-guide="thermal-run"]'] }],
  },
  "thermal-board": {
    label: "SPIKE board thermal",
    capability: "Approximate 2D plate or layered stack grid. Use Elmer FEM for 3D solid conduction.",
    next: "Inspect layer maps and sensitivity to conductivity, mesh, and convection coefficients.",
    steps: [importStep, {
      title: "Open board thermal",
      instruction: "Choose plate or layered mode with a complete physical stackup.",
      destination: "thermal",
      selectors: ['[data-guide="thermal-board-setup"]', '.board-thermal-section'],
    }, {
      title: "Run board thermal",
      instruction: "Review input warnings and start the approximate model.",
      destination: "thermal",
      selectors: ['[data-guide="thermal-board-run"]', '.board-thermal-section .run-btn'],
    }, { ...resultStep, destination: "thermal", selectors: ['.board-thermal-section .thermal-validation.valid'] }],
  },
  circuit: {
    label: "SPIKE native circuit MNA / ngspice",
    capability: "Accepts reviewed explicit linear R/L/C circuits (MNA) or isolated ngspice netlists.",
    next: "Review element values, node bindings, waveforms, and diagnostics.",
    steps: [importStep, {
      title: "Open circuit workspace",
      instruction: "Assign models and nodes, then Compose & validate.",
      destination: "circuit",
      selectors: ['[data-guide="circuit-workspace"]', '[data-guide="circuit-compose"]', '.spice-workbench'],
    }, {
      title: "Run circuit",
      instruction: "Execute only after validation passes.",
      destination: "circuit",
      selectors: ['[data-guide="circuit-run"]', '.spice-workbench footer .run-btn'],
    }, resultStep],
  },
};

function visible(element: HTMLElement, ownerWindow: Window): boolean {
  if (!element.isConnected || element.closest('[aria-hidden="true"], [hidden]')) return false;
  const style = ownerWindow.getComputedStyle(element);
  return style.display !== "none" && style.visibility !== "hidden" && element.getClientRects().length > 0;
}

function findTarget(selectors: string[], ownerDocument: Document, ownerWindow: Window): HTMLElement | null {
  for (const selector of selectors) {
    try {
      const target = [...ownerDocument.querySelectorAll<HTMLElement>(selector)].find(element => visible(element, ownerWindow));
      if (target) return target;
    } catch { /* Ignore unsupported fallback selector. */ }
  }
  return null;
}

export default function AnalysisGuide({ boardLoaded, resultAvailable, onNavigate, onClose }: {
  boardLoaded: boolean; resultAvailable: boolean; onNavigate: (destination: GuideDestination) => void; onClose: () => void;
}) {
  const { ownerDocument, ownerWindow, detached } = usePanelPresentation();
  const [flow, setFlow] = useState<GuideFlow>("elmer-gmsh");
  const [index, setIndex] = useState(0);
  const [target, setTarget] = useState<HTMLElement | null>(null);
  const [pulse, setPulse] = useState(0);
  const navigateRef = useRef(onNavigate);
  navigateRef.current = onNavigate;
  const step = flows[flow].steps[index];
  const workflow = flows[flow];
  const completed = useMemo(() => index === 0 && boardLoaded, [boardLoaded, index]);
  const recommendation = detached
    ? "Dock the guide to highlight and focus controls in the SPIKE workspace."
    : !boardLoaded ? "Import a board, then check its stackup and validation issues."
      : !target && !step.optional ? "Open the indicated workspace or setup panel, then use Find control."
        : index < workflow.steps.length - 1 ? `Continue with “${workflow.steps[index + 1].title}” after reviewing this step.`
          : `For this workflow's result: ${workflow.next}`;

  useEffect(() => {
    if (step.destination) navigateRef.current(step.destination);
    const doc = ownerDocument, view = ownerWindow;
    if (!doc || !view || detached) { setTarget(null); return; }
    const realm = view as Window & typeof globalThis;
    let highlighted: HTMLElement | null = null;
    let initialized = false;
    const update = () => {
      const next = findTarget(step.selectors, doc, view);
      if (initialized && next === highlighted) return;
      initialized = true;
      highlighted?.classList.remove("analysis-guide-highlight");
      highlighted = next;
      next?.classList.add("analysis-guide-highlight");
      setTarget(next);
      next?.scrollIntoView({ block: "nearest", inline: "nearest", behavior: "smooth" });
    };
    const frame = realm.requestAnimationFrame(update);
    const observer = realm.MutationObserver ? new realm.MutationObserver(update) : null;
    observer?.observe(doc.body, { childList: true, subtree: true });
    update();
    return () => { realm.cancelAnimationFrame(frame); observer?.disconnect(); highlighted?.classList.remove("analysis-guide-highlight"); };
  }, [ownerDocument, ownerWindow, detached, flow, index, step]);

  const findControl = () => {
    if (step.destination) navigateRef.current(step.destination);
    if (detached || !ownerDocument || !ownerWindow) { setTarget(null); return; }
    const next = findTarget(step.selectors, ownerDocument, ownerWindow);
    if (!next) { setTarget(null); return; }
    next.scrollIntoView({ block: "center", inline: "nearest", behavior: "smooth" });
    const focusable = next.matches("button, input, select, textarea, [tabindex]") ? next : next.querySelector<HTMLElement>("button, input, select, textarea, [tabindex]");
    focusable?.focus({ preventScroll: true });
    next.classList.remove("analysis-guide-highlight");
    void next.offsetWidth;
    next.classList.add("analysis-guide-highlight");
    setTarget(next);
    setPulse(value => value + 1);
  };

  return <aside className="analysis-guide floating-panel" aria-label="Analysis guide">
    <div className="floating-heading"><div><CircleHelp size={15} /><b>ANALYSIS GUIDE</b></div><button type="button" className="spike-panel-close spike-control--icon" title="Close guide" aria-label="Close guide" onClick={onClose}><X size={15} /></button></div>
    <div className="analysis-guide-body">
      <label htmlFor="analysis-guide-flow">Analysis workflow</label>
      <select id="analysis-guide-flow" value={flow} onChange={event => { setFlow(event.target.value as GuideFlow); setIndex(0); }}>
        {Object.entries(flows).map(([key, value]) => <option key={key} value={key}>{value.label}</option>)}
      </select>
      <p className="analysis-guide-capability">{workflow.capability}</p>
      <div className="analysis-guide-progress" aria-label={`Step ${index + 1} of ${flows[flow].steps.length}`}>
        {flows[flow].steps.map((_, position) => <button key={position} type="button" className={position === index ? "active" : ""} title={`Step ${position + 1}: ${flows[flow].steps[position].title}`} aria-label={`Go to step ${position + 1}: ${flows[flow].steps[position].title}`} onClick={() => setIndex(position)} />)}
      </div>
      <small>Step {index + 1} of {flows[flow].steps.length}</small>
      <h3>{step.title}</h3>
      <p>{step.instruction}</p>
      <div className={target ? "analysis-guide-target found" : "analysis-guide-target missing"} role="status" aria-live="polite" data-pulse={pulse}>
        {detached ? "Dock the guide to highlight controls in the SPIKE workspace" : target ? "Control highlighted in SPIKE" : completed ? "Board already loaded" : index === workflow.steps.length - 1 && resultAvailable ? "A saved result exists; confirm it belongs to this workflow" : step.optional ? "Control is not currently available in this workspace" : "Target unavailable. Open the relevant panel, then use Find control."}
      </div>
      <button type="button" className="analysis-guide-find" onClick={findControl} disabled={detached} title={detached ? "Dock the guide to find workspace controls" : undefined}><Focus size={14} /> Find control</button>
      <section className="analysis-guide-next" aria-label="Recommended next step">
        <b>RECOMMENDED NEXT STEP</b>
        <p>{recommendation}</p>
        {index < workflow.steps.length - 1 && <button type="button" onClick={() => setIndex(position => position + 1)}>Go to next step <ArrowRight size={13} /></button>}
      </section>
    </div>
    <div className="analysis-guide-actions">
      <button type="button" onClick={() => setIndex(position => Math.max(0, position - 1))} disabled={index === 0}><ArrowLeft size={14} /> Back</button>
      <button type="button" onClick={() => index === flows[flow].steps.length - 1 ? onClose() : setIndex(position => position + 1)}>{index === flows[flow].steps.length - 1 ? "Finish" : "Next"}{index < flows[flow].steps.length - 1 && <ArrowRight size={14} />}</button>
    </div>
  </aside>;
}
