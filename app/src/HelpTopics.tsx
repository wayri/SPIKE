// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
import { defaultShortcuts, fixedShortcuts, shortcutGroups, shortcutLabels } from "./shortcutCatalog";
import { DemoFrame, MeshRefineDemo, MultiboardAutolinkDemo, OrbitPivotDemo, ProbeDemo, PulseAnatomyDemo, TerminalPlacementDemo, WireConnectDemo, WorkflowGifDemo, WorkspaceTourDemo } from "./helpDemos";
import type { HelpTopic } from "./helpModel";

function Figure({ src, caption }: { src: string; caption: string }) {
  return <figure><button type="button" className="help-image-button" data-help-image aria-label={`Enlarge: ${caption}`}><img loading="lazy" src={src} alt={caption} /></button><figcaption>{caption}</figcaption></figure>;
}
function Steps({ children }: { children: React.ReactNode }) { return <ol className="help-steps">{children}</ol>; }
const TopicLink = ({ id, children }: { id: string; children: React.ReactNode }) => <a href={`#help/${id}`} data-help-topic={id}>{children}</a>;

export const helpFeatureCoverage = [
  { family: "Analysis overview and result evidence", topic: "analytics-overview", pictured: "v0.5.5 workflow GIF and evidence rules", gap: "Independent physical measurement correlation per domain" },
  { family: "PI analytics", topic: "analytics-pi", pictured: "Authored prerequisites, DC/AC/transient workflows", gap: "Converged desktop DC/AC/transient captures on all reference boards" },
  { family: "SI analytics", topic: "analytics-si", pictured: "Authored channel, crosstalk, eye and Touchstone workflows", gap: "Full-board automated extraction and measured correlation" },
  { family: "EMerge 3.0 & Optycal 0.2.0", topic: "analytics-em", pictured: "EMerge gallery capture (radiation, radome, near field)", gap: "Calibrated chamber correlation and absolute gain certification" },
  { family: "Thermal analytics", topic: "analytics-thermal", pictured: "Object, board-grid and Elmer solid-volume routes", gap: "Package-level calibrated thermal measurements" },
  { family: "Hybrid and multi-solve", topic: "analytics-hybrid", pictured: "Authored coupling and parallel-worker workflow", gap: "General automatic simultaneous multiphysics coupling" },
  { family: "Conjugate heat transfer", topic: "analytics-cht", pictured: "Bounded laminar channel reference", gap: "General enclosure turbulence and measured cooling correlation" },
  { family: "CFD and airflow", topic: "analytics-cfd", pictured: "Native 2D laminar cavity reference", gap: "General CAD airflow qualification" },
  { family: "Multi-board Auto-Link & analytics", topic: "multi-board-graph", pictured: "mezzanine_power_si.spike Auto-Link capture (94% match)", gap: "Full spatial field coupling across arbitrary assemblies" },
  { family: "Elmer FEM & Gmsh 5.0.0", topic: "volume-engines", pictured: "Workflow docs and external-runtime gating", gap: "Packaged desktop Elmer multi-field screenshot after mount" },
  { family: "Import and design readiness", topic: "importing", pictured: "v0.5.5 ESP32 2D/3D browser import captures", gap: "Native dialog captures and full IPC-2581/ODB++ matrix" },
  { family: "2D layers, selection and net names", topic: "navigation", pictured: "ESP32 2D copper layout capture", gap: "Every layer, filter and zoom state" },
  { family: "3D viewport, HUD pill and clipping", topic: "doc:docs/WORKBENCH_HANDBOOK.md", pictured: "v0.5.5 ESP32 3D viewport capture", gap: "Multi-plane clipping & scientific colorbar desktop capture" },
  { family: "DC power integrity", topic: "recorded-pic-dc", pictured: "Recorded numerical evaluation values", gap: "Current desktop converged field capture" },
  { family: "AC impedance and transient PI", topic: "transient-pi", pictured: "Illustrative pulse guide", gap: "Desktop sweep and waveform captures" },
  { family: "Terminals and power tree", topic: "power-tree", pictured: "Illustrative placement and wiring animations", gap: "Board-specific return-loop correlation" },
  { family: "Source and load returns", topic: "pi-returns", pictured: "Written return-loop setup guide", gap: "Board-specific loop correlation" },
  { family: "Mesh and convergence", topic: "mesh", pictured: "Illustrative refinement animation", gap: "Gmsh 5.0.0 tetra mesh convergence screenshots" },
  { family: "Results, probes and formulas", topic: "results", pictured: "Illustrative probe guide", gap: "Solved PCB field probe captures" },
  { family: "Reports", topic: "reports", pictured: "Written export and print sequence", gap: "Solved desktop report capture" },
  { family: "Native .spike v3 packages & examples", topic: "projects", pictured: "6 openable example packages documented", gap: "Signed-package trust walkthrough screenshot" },
  { family: "Signal integrity", topic: "si-workbench", pictured: "Written SI, eye, Touchstone sequence", gap: "Desktop eye and TDR captures" },
  { family: "EM and radiation screening", topic: "emi", pictured: "EMerge 3.0 gallery capture", gap: "Reproducible compliance chamber fixtures" },
  { family: "Solver & engine readiness", topic: "solver-manager", pictured: "Written opt-in runtime policy", gap: "External runtime install/probe screenshots" },
  { family: "Circuit workspace (ngspice / MNA)", topic: "spice", pictured: "Written circuit workflow", gap: "Recorded linear/ngspice run capture" },
  { family: "Settings, search and shortcuts", topic: "shortcuts", pictured: "Ctrl+K universal search & SelectSearchLayer captures", gap: "Keyboard-rebind screenshot" },
  { family: "CLI, 110-tool MCP & Antigravity plugin", topic: "local-llm-mcp", pictured: "Written CLI/MCP/plugin reference", gap: "Live MCP session capture" },
  { family: "WayriCAD Quick Suite matrix", topic: "doc:docs/WAYRICAD_QUICK_SUITE_CAPABILITY_MATRIX.md", pictured: "Published capability matrix", gap: "Full automated parity benchmarks" },
];

export function helpTopics(): HelpTopic[] {
  return [
    { id: "quick-start", title: "Quick start", keywords: "new open import save run results esp32 v0.5.5 workflow gif", body: <>
      <p>Follow the core loop for a first review. Save as a native <code>.spike</code> v3 package before running long solves so geometry, terminals, mesh settings, and results stay checksummed together.</p>
      <WorkflowGifDemo caption="SPIKE v0.5.5 end-to-end UI workflow capture: clean shell, ESP32 2D/3D import, orbit, flat menu, Ctrl+K search, SelectSearchLayer, Multi-board Auto-Link, and EMerge 3.0 gallery. No solver executed during capture." />
      <Steps>
        <li>Choose <b>File → New project</b> or open one of the 6 runnable packages in <code>examples/packages/</code>.</li>
        <li>Import a KiCad (<code>.kicad_pcb</code>), IPC-2581, or ODB++ snapshot and review the import-quality report.</li>
        <li>Open <b>PI → DC drop</b>, pick a power rail, and place source, load, and return anchors on exact copper.</li>
        <li>Preview the mesh and clear blocking preflight issues before running.</li>
        <li>Inspect fields, probes, warnings, and model status, then save or export an HTML/PDF report.</li>
      </Steps>
      <DemoFrame caption="First-analysis sequence: import, place terminals, refine mesh, solve, report. Illustrative guide, not a simulation."><WorkspaceTourDemo /></DemoFrame>
    </> },
    { id: "picture-guide", title: "Follow the pictures: SPIKE v0.5.5 walkthrough", keywords: "pictures screenshot visual tutorial esp32 search autolink emerge v0.5.5", body: <>
      <p className="help-lead">Actual v0.5.5 browser and component captures (commit <code>69405ff7</code>). Click any image to enlarge.</p>
      <p>Captures show interface state and retained example plots rather than new solver executions. Stand-in 3D component bodies decorate the imported PCB scene only.</p>
      <h2>1. Import a public PCB into the 3D viewport</h2>
      <Figure src="/help/v055/spike-v055-viewport.png" caption="Live browser capture of SPIKE v0.5.5 after importing examples/esp32/source/iot-esp-eth-ind.kicad_pcb. Shows the Clean header, floating ViewportHudPill, and 3D board view (stand-in bodies; no solver run)." />
      <Steps><li>Confirm the project name and view mode (2D/3D) in the floating HUD pill.</li><li>Review Issues and Design readiness before configuring terminals or meshes.</li></Steps>
      <h2>2. Search commands, nets, and case types quickly</h2>
      <Figure src="/help/v055/spike-v055-universal-search.png" caption="Live Ctrl+K universal search overlay filtering PI workspaces, setup actions, and project files without executing a solve." />
      <Figure src="/help/v055/spike-v055-select-search-crop.png" caption="SelectSearchLayer dropdown using uniform 1px rounded borders and inset vertical category pills (SelectSearchLayer.tsx + SelectSearchLayer.css, mounted in the desktop shell)." />
      <h2>3. Auto-link multi-board connectors</h2>
      <Figure src="/help/v055/spike-v055-multiboard-autolink.png" caption="AssemblyConnectorLinks rendered with unlinked connectors from examples/packages/mezzanine_power_si.spike: 94% match, Board-to-Board Mate, GND return check, and 10 normalized/exact pin pairs." />
      <h2>4. Inspect EMerge 3.0 example studies</h2>
      <Figure src="/help/v055/spike-v055-emerge-examples.png" caption="EMergeExamples gallery showing retained radiation sphere, dielectric radome cuts, and complex near-field E/H plane plots from examples/emerge/gui_workflow/ (unvalidated physical models)." />
      <p>Continue with <TopicLink id="multi-board-graph">Multi-board Auto-Link</TopicLink>, <TopicLink id="volume-engines">Elmer FEM &amp; Gmsh 5.0.0</TopicLink>, or <TopicLink id="feature-coverage">Feature coverage</TopicLink>.</p>
    </> },
    { id: "volume-engines", title: "Elmer FEM & Gmsh 5.0.0", keywords: "elmer fem gmsh 5.0.0 tetrahedral msh 4.2 vtu scientific colorbar clipping elasticity electrostatics magnetostatics thermal", body: <>
      <p><b>Gmsh 5.0.0</b> (dual-profile compatible with 4.15.2) and <b>Elmer FEM</b> are opt-in external runtimes invoked as user-installed subprocesses—zero AGPL-3.0 or proprietary MKL binaries are redistributed by SPIKE.</p>
      <Steps>
        <li>Install Gmsh 5.0.0 (or 4.15.2) and SHA-256-pinned <code>ElmerSolver</code> locally, then register them under <b>Settings → External engines</b>.</li>
        <li>Verify offline readiness using the runtime probe (<code>gmsh-probe-v2</code> / Elmer capability check).</li>
        <li>Generate tetrahedral OCC volume meshes (<code>pdel3d</code> / <code>rtree3d</code> / MSH 4.2) with explicit layer and solid material assignments.</li>
        <li>Run Elmer steady thermal (with <code>Density</code> and <code>q / rho</code> volumetric heat sources), linear elasticity, electrostatics, or magnetostatics via SIF/VTU export.</li>
        <li>Inspect returned VTU fields in the 3D viewport via <code>vtu_field_bridge</code> and <code>field_artifact_v2</code>. Cross-section planes, vector glyphs, displacement warp, and scientific colorbar controls require the matching multi-field viewport release.</li>
      </Steps>
      <p>Missing runtimes, stale geometry bindings, or resource limits block execution explicitly. Visual component bodies never substitute for physical solids. External FEM results remain approximate until mesh convergence and physical correlation are attached.</p>
    </> },
    { id: "analytics-em", title: "EMerge 3.0.10 & Optycal 0.2.0", keywords: "emerge 3.0.10 optycal 0.2.0 antenna rf radome pec structural interference near field far field s-parameters", body: <>
      <p><b>EMerge 3.0.10</b> and <b>Optycal 0.2.0</b> extend SPIKE with opt-in full-wave RF/antenna simulation and one-way PEC STEP structural scattering. Both run as separate user-installed external engines.</p>
      <Steps>
        <li>Open <b>EM → EMerge</b> and browse <b>EMergeExamples</b> for retained radiation, radome detuning, complex near-field E/H plane, and surrogate board studies.</li>
        <li>Import PCB copper (<code>emerge.read.FileBasedPCB</code> with fallback, or Gerber import UI) and assign explicit signal/return pad ports and frequency sweeps.</li>
        <li>For radome or enclosure checks, solve the bare antenna first, then add a dielectric slab or launch <b>Optycal 0.2.0</b> for one-way PEC structural interference.</li>
        <li>Inspect 3D radiation patterns, angular principal-plane cuts (<code>EMPrincipalPolarPlot</code>), S11 reflection, and near-field planes alongside model status and warnings.</li>
      </Steps>
      <Figure src="/help/v055/spike-v055-emerge-examples.png" caption="EMerge 3.0 gallery displaying retained solver plots from examples/emerge/gui_workflow/. Unvalidated physical models; a runtime is required only for a new solve." />
      <p>Relative radiation patterns and PEC scattering screens do not certify calibrated antenna gain, chamber correlation, or regulatory EMI compliance. See <TopicLink id="doc:docs/EMERGE_ANTENNA_WALKTHROUGH.md">EMerge antenna walkthrough</TopicLink> and <TopicLink id="doc:docs/VIRTUAL_EMI_EMERGE_TUTORIAL.md">Virtual EMI tutorial</TopicLink>.</p>
    </> },
    { id: "multi-board-graph", title: "Multi-board Auto-Link & connector/harness relations", keywords: "multiboard auto-link autolink connector graph harness mate pin map mezzanine return path gnd preset", body: <>
      <p>SPIKE discovers cross-board links automatically using <b>3D exit proximity</b>, <b>matching pin counts</b>, and <b>normalized power/ground/bus net names</b> (<code>5V</code>/<code>5V0</code>, <code>3V3</code>/<code>3.3V</code>, <code>GND</code>/<code>DGND</code>/<code>PGND</code>, SPI, I2C, UART, CAN, polarity-safe diff pairs). Matching net names are proposals until you review and apply them.</p>
      <Steps>
        <li>Open <b>Assembly Board Managers → Connector links</b> or <b>Link Manager → Connector graph</b> with two or more board occurrences loaded.</li>
        <li>Click <b>Auto-Link Boards</b> (tries backend <code>multiboard_autolink</code> RPC when available, with instant deterministic client-side scoring fallback).</li>
        <li>Review each proposal's <b>confidence % badge</b>, <b>Board-to-Board Mate vs Wire Harness</b> badge, <b>match rationale</b>, and <b>GND ok / No GND</b> return-path check.</li>
        <li>Expand the inline pin table to switch between <b>Auto by net</b>, <b>Straight 1→1</b>, <b>Reversed 1→N</b>, or <b>Custom</b>, swap target pins, and apply presets (<code>22 AWG / 250 mm</code>, <code>24 AWG / 150 mm</code>, <code>Mezzanine 10 mΩ</code>, <code>Header 25 mΩ</code>, <code>Z₀ = 50 / 90 / 100 Ω</code>).</li>
        <li>Use <b>Quick link</b> to define any custom Board A ↔ Board B connection directly, then click <b>Apply Selected / Apply All</b> and save boards and links into the <code>.spike</code> v3 package.</li>
      </Steps>
      <DemoFrame caption="Auto-Link scoring matches normalized rails (+5V↔5V0, +3V3↔3.3V), ground returns (GND↔DGND), and bus nets across boards. Illustrative diagram."><MultiboardAutolinkDemo /></DemoFrame>
      <Figure src="/help/v055/spike-v055-multiboard-autolink.png" caption="Live mezzanine_power_si.spike Auto-Link proposal showing 94% match, Board-to-Board Mate, GND ok, and 10 normalized/exact pin pairs." />
      <p>CLI equivalents: <code>spike multiboard-autolink</code>, <code>spike multiboard-link</code>, and <code>spike multiboard-pi-si</code>. See <TopicLink id="doc:docs/MULTIBOARD_HARNESS_ASSEMBLIES.md">Multi-board harness assemblies</TopicLink>.</p>
    </> },
    { id: "projects", title: "Native .spike v3 packages & 6 openable examples", keywords: "spike v3 package zip64 manifest checksum examples out-spike balanis esp32 mezzanine harness usb pd buck", body: <>
      <p>A <code>.spike</code> v3 file is a versioned ZIP64 project package with a canonical JSON manifest and checksummed design, source, model, result, report, audit, and extension entries. Export packages directly from the CLI using <code>--out-spike</code>.</p>
      <h2>Six openable example packages (<code>examples/packages/</code>)</h2>
      <div className="help-table-wrap"><table><thead><tr><th>Package</th><th>Domain &amp; contents</th></tr></thead><tbody>
        <tr><td><code>esp32_airflow_thermal.spike</code></td><td>Public ESP32 KiCad board (111 nets, 150 parts, 2,603 tracks) + natural/forced convection regimes &amp; 1D Fourier oracle.</td></tr>
        <tr><td><code>mezzanine_power_si.spike</code></td><td>Two-board Power Carrier ↔ Compute Daughterboard (10-pin mezzanine J1↔J2, normalized rails + SPI).</td></tr>
        <tr><td><code>harness_power_si.spike</code></td><td>Battery PSU ↔ Controller Board (6-pin 22 AWG / 250 mm harness: VBAT, GND, CAN, UART).</td></tr>
        <tr><td><code>usb_pd_buck_thermal_pi.spike</code></td><td>USB-PD buck board thermal + DC PI starter package.</td></tr>
        <tr><td><code>balanis_245ghz_inset_patch.spike</code></td><td>2.45 GHz inset-fed patch antenna package with retained S11/pattern/near-field figure.</td></tr>
        <tr><td><code>patch_on_mast_structural_interference.spike</code></td><td>Patch antenna with mast structure for EMerge + Optycal PEC interference workflow.</td></tr>
      </tbody></table></div>
      <p>Unsigned packages remain labeled unsigned. Signed v3 packages are verified before workspace state is loaded; failed signature checks stop cleanly without bypassing trust policy.</p>
    </> },
    { id: "local-llm-mcp", title: "Refined CLI, 110-tool MCP server & Antigravity plugin", keywords: "cli mcp 110 tools stdio antigravity plugin quick suite wayricad ollama lm studio automation", body: <>
      <p>SPIKE exposes a refined CLI, a loopback-only stdio <b>MCP server with 110 allowlisted tools</b> (89 core + 21 refined), and a bundled Apache-2.0 <b>Antigravity plugin</b> (<code>antigravity-plugin/spike/</code>) containing an offline inspector (<code>ui://spike/inspector.html</code>), 6 skills, and 4 guided MCP prompts.</p>
      <h2>CLI highlights</h2>
      <ul>
        <li><code>package</code>, <code>engine</code>, <code>antenna</code>, <code>thermal-elmer</code>, <code>batch</code>, and <code>quick-*</code> subcommands (plus <code>--out-spike</code> package output).</li>
        <li><code>multiboard-autolink</code>, <code>multiboard-link</code>, and <code>multiboard-pi-si</code> for scripted assembly graph setup and analysis.</li>
        <li>Exit codes: <code>0</code> success, <code>1</code> usage/input error, <code>2</code> analysis failure, <code>3</code> validation failure, <code>4</code> warning gate.</li>
      </ul>
      <h2>WayriCAD Quick Suite capability matrix</h2>
      <p>Compare built-in, opt-in external, and planned parity across PI, SI, thermal, EM/RF, and meshing in <TopicLink id="doc:docs/WAYRICAD_QUICK_SUITE_CAPABILITY_MATRIX.md">WAYRICAD_QUICK_SUITE_CAPABILITY_MATRIX.md</TopicLink>. See also <TopicLink id="doc:docs/LOCAL_LLM_MCP.md">LOCAL_LLM_MCP.md</TopicLink> and <TopicLink id="doc:antigravity-plugin/spike/README.md">Antigravity plugin README</TopicLink>.</p>
    </> },
    { id: "ui-navigation", title: "UI map and navigation", keywords: "UX UI flow menu depth Clean Classic tabs panels search Ctrl+K HUD pill", body: <>
      <p><b>Clean</b> is the default layout: a compact global header, full-height 2D/3D viewport, floating <b>ViewportHudPill</b>, and contextual right-side panels. Press <kbd>Ctrl+K</kbd> for Universal Search across commands, workspaces, nets, and parts.</p>
      <Figure src="/help/ui-current/navigation-map.svg" caption="SPIKE Clean layout command map and study loop. Interface diagram, not a solver result." />
      <p><b>Study loop:</b> Import → review → setup → mesh/preflight → solve → inspect results → save <code>.spike</code> v3 / report.</p>
    </> },
    { id: "focus-workspace", title: "Clean and Classic workspace", keywords: "clean classic menu ribbon theme graphite light amoled high contrast", body: <><p>Switch between <b>Clean</b> and <b>Classic</b> under interface settings; both share identical project data and solver requests. Workspace theme (Graphite + Teal, Light + Teal, High contrast, Follow system) is independent of viewport backdrop (Graphite, Light, AMOLED black).</p></> },
    { id: "assembly-placement", title: "Move assembly boards precisely", keywords: "multi board translation rotate angle gizmo delta mm degrees", body: <><p>Select a board occurrence in the Multi-board workspace and drag its local gizmo arrows/rings or enter signed numeric deltas in mm/degrees. Placement edits invalidate old geometry-bound results.</p></> },
    { id: "coupled-multiboard", title: "Coupled multi-board studies", keywords: "PI SI thermal EM connector contact harness shared solve", body: <><p>Use <TopicLink id="multi-board-graph">Auto-Link</TopicLink> to establish reviewed mates or harnesses, then assign reduced board and contact models (blank = required input; <code>0</code> = explicit ideal property). Save results with assembly identity; placement changes mark old results stale.</p></> },
    { id: "dock-panels", title: "Expand, resize and hide dock panels", keywords: "dock panel collapse expand minimize restore shelf", body: <><p>Collapse or resize side panels from their title bars and dividers, minimize floating tools to the bottom shelf, and restore hidden panels via <b>Show hidden tools</b> or <kbd>Ctrl+K</kbd>.</p></> },
    { id: "navigation", title: "Viewport and selection", keywords: "2d 3d orbit pan zoom pivot filter net names", body: <><p>3D left-drag orbits, middle/right-drag pans, wheel zooms, and middle-click sets the orbit center. 2D pans/zooms flat copper with toggleable net names.</p><DemoFrame caption="Middle-click sets a pivot on the board; later orbits stay centered there. Illustrative guide."><OrbitPivotDemo /></DemoFrame></> },
    { id: "analytics-overview", title: "Analysis workflows and evidence", keywords: "analytics overview PI SI EM thermal hybrid CHT CFD multiboard", body: <><p>Pick the narrowest workflow matching your engineering question: <TopicLink id="analytics-pi">PI</TopicLink>, <TopicLink id="analytics-si">SI</TopicLink>, <TopicLink id="analytics-em">EMerge &amp; Optycal</TopicLink>, <TopicLink id="analytics-thermal">Thermal</TopicLink>, <TopicLink id="analytics-hybrid">Hybrid</TopicLink>, <TopicLink id="analytics-cht">CHT</TopicLink>, <TopicLink id="analytics-cfd">CFD</TopicLink>, or <TopicLink id="multi-board-graph">Multi-board</TopicLink>. Record revision, solver version, units, residuals, convergence, and warnings alongside every result.</p></> },
    { id: "analytics-pi", title: "PI analytics", keywords: "power integrity DC IR drop AC impedance transient voltage current density KCL", body: <><p>Configure exact source, load, and return anchors on connected copper, review stackup thicknesses and via plating, preview the mesh (including connected-region filled-plane aggregation), and run DC IR drop, AC impedance, or transient PI. Review KCL balance, residual, excluded branches, and three-level mesh refinement sensitivity; current-density sign-off requires convergence review and independent checks.</p></> },
    { id: "analytics-si", title: "SI analytics", keywords: "signal integrity S parameters RLGC Touchstone crosstalk eye TDR passivity reciprocity", body: <><p>Define ports, returns, reference impedances, frequency grids, and endpoint loading before running a sweep. Run sampled-network, uniform/cascade/star RLGC, NEXT/FEXT crosstalk, eye, or TDR studies and verify passivity, reciprocity, causality, and power-balance diagnostics alongside warnings. Opt-in EMerge handles bounded two-layer pad-port S-parameter sweeps; nonlinear IBIS-AMI and protocol compliance remain out of scope.</p></> },
    { id: "analytics-thermal", title: "Thermal analytics", keywords: "thermal object node board grid elmer solid volume temperature heat balance", body: <><p>Choose model resolution deliberately: lumped object nodes for fast power/Rth budgets, 2D/layered board grid for copper-spreading estimates, or opt-in <b>Elmer FEM</b> solid-volume thermal conduction with material <code>Density</code> and volumetric <code>q / rho</code> heat sources (SIF/VTU). Supply explicit boundary conditions and contact resistances, then check heat balance, residual, and mesh sensitivity before citing peak temperatures.</p></> },
    { id: "analytics-hybrid", title: "Hybrid coupling and multi-solve", keywords: "hybrid multisolve electrothermal parallel worker batch", body: <><p>Map electrical loss owners to explicit thermal owners with matching net, layer, or body identity and verify units before solving. Review coupling tolerances, iteration limits, relaxation settings, and energy-ledger conservation on every iteration; incomplete convergence remains visible. Parallel workers schedule independent bounded jobs (multi-solve batch execution, not distributed single-solve MPI).</p></> },
    { id: "analytics-cht", title: "Conjugate heat transfer", keywords: "CHT laminar channel solid fluid interface heat balance", body: <><p>The bundled laminar channel reference solves fully developed plane-channel momentum and coupled solid/fluid energy from a supplied pressure gradient, explicit material properties, and interface thermal continuity. Inspect wall heat-flux balance, grid refinement, and residual diagnostics alongside model status. It is a bounded reference model, not general 3D enclosure airflow, fan-curve, or turbulence qualification.</p></> },
    { id: "analytics-cfd", title: "CFD and airflow analytics", keywords: "CFD airflow native cavity pressure velocity", body: <><p>The native 2D laminar cavity reference returns velocity and pressure fields for grid-refinement and residual checks using explicit viscosity, density, lid speed, and wall boundary conditions. Isothermal airflow remains distinct from conjugate heat transfer; do not infer thermal cooling from velocity alone. General 3D enclosure CAD airflow, radiation, and turbulence remain outside the built-in solver scope.</p></> },
    { id: "analytics-multiboard", title: "Multi-board analytics", keywords: "multiboard coupled electrothermal connectors contacts conservation", body: <><p>Start with <TopicLink id="multi-board-graph">Auto-Link</TopicLink> to review proposed connector mates, pin maps, and wire harnesses, confirming explicit wire gauge/length, contact resistance, and ground-return continuity before applying. Run reduced PI, SI, thermal, or EM coupling across board occurrences and review per-board outputs, contact losses, and conservation residuals; changing board placement marks saved geometry-bound results stale.</p></> },
    { id: "pi-setup", title: "PI analysis setup", keywords: "source sink load return isolated ground pulse transient", body: <><p>Anchor sources and loads to pads, vias, zones, or traces. Pick an explicit return net when loop drop matters, preview the mesh, and clear blocking diagnostics before solving.</p><DemoFrame caption="Source and load anchors snap to exact copper; dashed return closes the current loop. Illustrative guide."><TerminalPlacementDemo /></DemoFrame></> },
    { id: "pi-returns", title: "Source and load returns in PI", keywords: "source return local reference load returns ground explicit return isolated secondary", body: <><p>Place the source return on the local 0 V reference pad and pair each load sink with one return anchor in matching order. Choose rail-only approximation, explicit board return, or isolated secondary depending on your boundary.</p></> },
    { id: "transient-pi", title: "Transient PI waveforms", keywords: "step pulse pwl delay rise fall period timestep", body: <><p>Supports DC, Step, Pulse (<code>TD</code>, <code>TR</code>, <code>PW</code>, <code>TF</code>, <code>PER &gt;= TR+PW+TF</code>), and PWL with SPICE suffixes (<code>m</code> milli, <code>meg</code> mega). Nonlinear device models require explicit ngspice co-simulation.</p><DemoFrame caption="Pulse waveform anatomy checked before running transient PI. Illustrative guide."><PulseAnatomyDemo /></DemoFrame></> },
    { id: "power-tree", title: "Power Tree wiring and SPICE", keywords: "ptree power architecture wire rail ngspice model assistant", body: <><p>Compose or extract directed source-to-load power architectures, assign primitive R/L/C or reviewed subcircuit models, and validate reachability before handing jobs off to PI or isolated <code>ngspice</code>.</p><DemoFrame caption="Click OUT → click IN to connect a directed wire; Esc cancels. Illustrative guide."><WireConnectDemo /></DemoFrame></> },
    { id: "mesh", title: "Mesh and preflight", keywords: "2.5d 3d gmsh mesh preview convergence", body: <><p>Inspect clipped conductor meshes before running. Compare at least three refinement levels for publishable DC work, and use opt-in Gmsh 5.0.0 for full tetrahedral CAD volumes.</p><DemoFrame caption="Coarse, nominal, and fine mesh convergence comparison. Illustrative guide."><MeshRefineDemo /></DemoFrame></> },
    { id: "plot-interactions", title: "Plot axes, navigation and clipboard", keywords: "graph plot axes zoom pan copy image data paste traces", body: <><p>Toggle linear/log axes, zoom with Ctrl+wheel, pan with Shift+wheel, copy PNG (Ctrl+C) or tabular samples (Ctrl+Shift+C), and paste comparison traces (Ctrl+V) without modifying saved project results.</p></> },
    { id: "results", title: "Results and probes", keywords: "voltage drop current density power impedance contour probes", body: <><p>Universal probes inspect all returned quantities at the clicked mesh location. Vector overlays toggle independently of scalar heatmaps; disabled modes indicate the solver did not emit that field.</p><DemoFrame caption="Universal probe readout over a board field. Illustrative guide."><ProbeDemo /></DemoFrame></> },
    { id: "reports", title: "Reports", keywords: "preview print html export evidence analytics", body: <><p>Review project identity, run status, warnings, stackup, probes, and plots in Report preview before printing to PDF or exporting self-contained HTML.</p></> },
    { id: "spice", title: "Circuit simulation in SPIKE", keywords: "ngspice linear MNA circuit netlist transient", body: <><p>Use the built-in linear MNA solver or an isolated <code>ngspice</code> subprocess (disallowing shell/include/control blocks) for explicit circuit models with reviewed pin bindings.</p></> },
    { id: "emi", title: "EM test workbench", keywords: "em electromagnetics emi screening emerge optycal radiation", body: <><p>Run preflight and risk screening to prioritize return discontinuities and high-dI/dt loops, then switch to opt-in <b>EMerge 3.0.10</b> / <b>Optycal 0.2.0</b> for port sweeps, near-field planes, radome checks, and PEC structural scattering.</p></> },
    { id: "solver-manager", title: "Solver & engine manager", keywords: "external engine elmer gmsh emerge optycal ngspice register", body: <><p>Manage opt-in local runtimes under <b>Settings → External engines</b>. SPIKE registers user-installed paths (Gmsh 5.0.0/4.15.2, Elmer FEM, EMerge 3.0.10, Optycal 0.2.0, ngspice) and never silently substitutes a missing engine.</p></> },
    { id: "importing", title: "Importing designs", keywords: "kicad pcb ipc-2581 odb++ stackup zones vias", body: <><p>Native KiCad (<code>.kicad_pcb</code>), IPC-2581, and ODB++ imports normalize into the CAD-neutral DesignIR with explicit import-quality counts and diagnostics. Malformed archives fail closed with a coded import error.</p></> },
    { id: "thermal", title: "Thermal analysis", keywords: "thermal steady transient board grid elmer", body: <><p>Use lumped object thermal for quick power/Rth budgets, 2D/layered board thermal for approximate spreading, or opt-in <b>Elmer FEM</b> solid conduction for volumetric temperature fields.</p></> },
    { id: "si-workbench", title: "Signal integrity workbench", keywords: "si s parameters emerge touchstone rlgc eye tdr crosstalk ibis", body: <><p>Compose loaded channels from RLGC, Touchstone, or bounded geometry paths; inspect NEXT/FEXT, eye, TDR, and IBIS approximations; or run opt-in two-port EMerge sweeps on two-layer boards.</p></> },
    { id: "validation", title: "Accuracy and validation", keywords: "benchmark standard convergence validated approximate", body: <><p>Open <b>Help → Accuracy and validation</b> to check analytical copper/via resistance, zone convergence, and capacitance/AC monotonicity. Passing unit benchmarks does not substitute for physical hardware correlation.</p></> },
    { id: "recorded-pic-dc", title: "Read a recorded DC result", keywords: "real simulation example PIC voltage drop copper loss approximate warnings", body: <>
      <p>Recorded local PI-only evaluation (23 Sep 2026, PIC programmer <code>/pic_sockets/VCC_PIC</code>, 1 V source, 0.1 A load, implicit return):</p>
      <div className="help-table-wrap"><table><thead><tr><th>Field</th><th>Value</th><th>Notes</th></tr></thead><tbody>
        <tr><td>Status</td><td>completed / approximate</td><td>Completion did not establish convergence.</td></tr>
        <tr><td>Max voltage drop</td><td>16.382762821 mV</td><td>~1.6383% of 1 V source.</td></tr>
        <tr><td>Copper loss</td><td>1.638276282 mW</td><td>767 nodes / 787 edges; 49 excluded branches.</td></tr>
      </tbody></table></div>
    </> },
    { id: "feature-coverage", title: "Feature coverage and missing evidence", keywords: "all features coverage gaps screenshots matrix", body: <>
      <p>“Pictured” describes shipped offline evidence, not exhaustive testing. Animated SVG guides explain workflow concepts and contain no solver output.</p>
      <div className="help-table-wrap"><table><thead><tr><th>Feature</th><th>Available evidence</th><th>Remaining gap</th></tr></thead><tbody>{helpFeatureCoverage.map(row => <tr key={row.family}><td><TopicLink id={row.topic}>{row.family}</TopicLink></td><td>{row.pictured}</td><td>{row.gap}</td></tr>)}</tbody></table></div>
    </> },
    { id: "data-tables", title: "Find and edit table rows", keywords: "table grid rows search compact paging keyboard", body: <><p>Use <b>Find rows</b>, exact quoted phrases, <b>Compact</b> density, Enter/Shift+Enter vertical cell navigation, and Alt+Arrow horizontal jumps across editable cells. Tables paginate past 100 row groups.</p></> },
    { id: "shortcuts", title: "Keyboard shortcuts", keywords: "hotkey save open undo redo fit panels layers", body: <><p>Open <b>Tools → Shortcut manager</b> or press <kbd>{defaultShortcuts.shortcutWindow}</kbd> to customize shortcuts.</p>{shortcutGroups.map(group => <section key={group.label}><h2>{group.label}</h2><ul>{group.actions.map(action => <li key={action}><kbd>{defaultShortcuts[action]}</kbd> {shortcutLabels[action]}</li>)}</ul></section>)}<h2>Fixed</h2><ul>{fixedShortcuts.map(item => <li key={item.key}><kbd>{item.key}</kbd> {item.label}</li>)}</ul></> },
    { id: "saved-results", title: "Save and load simulations", keywords: "save load results spike v3 standalone json", body: <><p>Use <b>Save</b> for checksummed <code>.spike</code> v3 packages (with embedded geometry, setup, and results) or <b>Save results file</b> for standalone <code>.spike-results.json</code> snapshots.</p></> },
    { id: "field-volume", title: "Volume fields, streamlines and playback", keywords: "volume voxel velocity arrows streamlines playback transient", body: <><p>Import <code>spike/field-volume-view/v1</code> JSON via the viewport <b>Fields</b> icon to inspect voxels, points, velocity arrows, connected streamlines, X/Y/Z cuts, and saved transient timestamps without modifying source solver values.</p></> },
    { id: "part-limits", title: "Part limits, stress and headroom reports", keywords: "rating voltage current thermal temperature power margin derating", body: <><p>Record explicit lower/upper limits and reviewed observations in <b>Engineering review → Part limits &amp; stress</b>. Unchecked parts remain marked incomplete rather than passing silently.</p></> },
    { id: "native-runtime", title: "Desktop runtime", keywords: "tauri webview native offline windows linux mac", body: <><p>SPIKE runs offline as a native Tauri desktop executable using the OS WebView for its React/Three.js UI. Browser previews support import, configuration, and visualization only.</p></> },
    { id: "error-codes", title: "Errors and troubleshooting", keywords: "error warning code frontend backend signature trust", body: <><p>Diagnostics follow <code>SPIKE-ORIGIN-DOMAIN-CLASS-NNNN</code> (<code>FE</code> frontend/host, <code>BE</code> worker/solver; classes <code>I/W/P/E/C/S</code>). Preserve code, operation ID, app/worker versions, and solver settings when escalating. Full reference: <code>docs/ERROR_CODE_CATALOG.md</code> and <code>TROUBLESHOOTING.md</code>.</p></> },
  ];
}
