// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
/**
 * Toolkit-independent workbench command registry for SPIKE's minimalist
 * viewport-first shell (5 flat top menus, right-side expandable panel tabs,
 * <= 3 depth for all common actions and <= 5 absolute worst-case for expert
 * actions). Feeds menus, Ctrl+K search, toolbars, and shortcut dispatch from
 * one authoritative definition.
 */
import { isEditableShortcutTarget, type ShortcutEventLike } from "./commandHistory";

export const TOP_LEVEL_MENUS = ["File", "Edit", "View", "Study", "Tools"] as const;
export type TopLevelMenu = typeof TOP_LEVEL_MENUS[number];

export const RIGHT_PANEL_TABS = ["tree", "inspect", "setup", "results", "activity"] as const;
export type RightPanelTab = typeof RIGHT_PANEL_TABS[number];

export const CORE_STUDY_IDS = ["pi", "si", "thermal", "em"] as const;
export type CoreStudyId = typeof CORE_STUDY_IDS[number];

export const MAX_COMMON_MENU_DEPTH = 3;
export const MAX_EXPERT_MENU_DEPTH = 5;

export type CommandTier = "common" | "expert";
export type CommandScope = "project" | "history" | "view" | "study" | "tool";

export type CommandContext = {
  hasBoard: boolean;
  hasAssembly: boolean;
  hasSelection: boolean;
  hasNet: boolean;
  hasResults: boolean;
  desktop: boolean;
  busy: boolean;
  projectDirty: boolean;
  canUndo: boolean;
  canRedo: boolean;
  undoLabel?: string | null;
  redoLabel?: string | null;
  viewMode: "2D" | "3D";
  activePanelTab: RightPanelTab | null;
  activeStudyType: CoreStudyId | string;
  expertMode?: boolean;
};

export type CommandDefinition = {
  id: string;
  label: string;
  menuPath: readonly [TopLevelMenu, ...string[]];
  tier: CommandTier;
  scope: CommandScope;
  iconName: string;
  description: string;
  shortcut?: string;
  shortcutAliases?: readonly string[];
  keywords?: readonly string[];
  panelTab?: RightPanelTab;
  isEnabled?: (ctx: CommandContext) => boolean;
  dynamicLabel?: (ctx: CommandContext) => string;
};

export type MenuTreeNode = {
  id: string;
  label: string;
  depth: number;
  command?: CommandDefinition;
  enabled?: boolean;
  children: MenuTreeNode[];
};

export type CommandTreeValidation = {
  ok: boolean;
  maxCommonDepth: number;
  maxExpertDepth: number;
  duplicateIds: string[];
  duplicateShortcuts: string[];
  violations: string[];
};

export type ResolvedCommand = {
  command: CommandDefinition;
  label: string;
  enabled: boolean;
  breadcrumb: string;
};

const hasDesign = (ctx: CommandContext) => ctx.hasBoard || ctx.hasAssembly;
const notBusy = (ctx: CommandContext) => !ctx.busy;

export const SPIKE_BASE_COMMANDS: readonly CommandDefinition[] = [
  // --- File (depth 2-3) ---
  { id: "file.new", label: "New project", menuPath: ["File", "New project"], tier: "common", scope: "project", iconName: "FilePlus", shortcut: "Ctrl+N", description: "Start an empty SPIKE project" },
  { id: "file.open", label: "Open project…", menuPath: ["File", "Open project…"], tier: "common", scope: "project", iconName: "FolderOpen", shortcut: "Ctrl+O", description: "Open a saved .spike project" },
  { id: "file.import.board", label: "Import PCB / CAD…", menuPath: ["File", "Import", "Import PCB / CAD…"], tier: "common", scope: "project", iconName: "Upload", description: "Import KiCad, ODB++, Gerber, or STEP sources" },
  { id: "file.import.odb", label: "Import ODB++ archive", menuPath: ["File", "Import", "Import ODB++ archive"], tier: "common", scope: "project", iconName: "ImportArtifactIcon", description: "Import an ODB++ compressed archive" },
  { id: "file.import.step", label: "Attach MCAD STEP…", menuPath: ["File", "Import", "Attach MCAD STEP…"], tier: "common", scope: "project", iconName: "Boxes", description: "Attach enclosure or mechanical parts", isEnabled: ctx => ctx.desktop },
  { id: "file.save", label: "Save project", menuPath: ["File", "Save project"], tier: "common", scope: "project", iconName: "Save", shortcut: "Ctrl+S", description: "Save the current project package", isEnabled: notBusy },
  { id: "file.save_as", label: "Save as…", menuPath: ["File", "Save as…"], tier: "common", scope: "project", iconName: "SaveAs", shortcut: "Ctrl+Shift+S", description: "Save a copy under a new filename" },
  { id: "file.export.report", label: "Engineering report", menuPath: ["File", "Export", "Engineering report"], tier: "common", scope: "project", iconName: "FileChartColumn", description: "Preview or print engineering report" },
  { id: "file.export.step", label: "Export STEP", menuPath: ["File", "Export", "Export STEP"], tier: "common", scope: "project", iconName: "ExportArtifactIcon", description: "Export neutral 3D STEP geometry", isEnabled: ctx => ctx.hasBoard },
  { id: "file.export.csv", label: "Export probe CSV", menuPath: ["File", "Export", "Export probe CSV"], tier: "common", scope: "project", iconName: "FileSpreadsheet", description: "Export probe table rows to CSV", isEnabled: ctx => ctx.hasResults },
  { id: "file.manager", label: "Project manager", menuPath: ["File", "Project manager"], tier: "common", scope: "project", iconName: "ProjectFilesIcon", description: "Manage backups, linked sources, and metadata" },

  // --- Edit (depth 2 — zero nested History/Clipboard submenus!) ---
  { id: "edit.undo", label: "Undo", menuPath: ["Edit", "Undo"], tier: "common", scope: "history", iconName: "UndoIcon", shortcut: "Ctrl+Z", description: "Undo the most recent action", isEnabled: ctx => ctx.canUndo, dynamicLabel: ctx => ctx.undoLabel || "Undo" },
  { id: "edit.redo", label: "Redo", menuPath: ["Edit", "Redo"], tier: "common", scope: "history", iconName: "RedoIcon", shortcut: "Ctrl+Y", shortcutAliases: ["Ctrl+Shift+Z"], description: "Redo the most recently undone action", isEnabled: ctx => ctx.canRedo, dynamicLabel: ctx => ctx.redoLabel || "Redo" },
  { id: "edit.copy", label: "Copy selection", menuPath: ["Edit", "Copy selection"], tier: "common", scope: "project", iconName: "Copy", shortcut: "Ctrl+C", description: "Copy the selected object or occurrence", isEnabled: ctx => ctx.hasSelection },
  { id: "edit.paste", label: "Paste instance", menuPath: ["Edit", "Paste instance"], tier: "common", scope: "project", iconName: "ClipboardPaste", shortcut: "Ctrl+V", description: "Paste copied object or board occurrence" },
  { id: "edit.stackup", label: "Physical stackup", menuPath: ["Edit", "Physical stackup"], tier: "common", scope: "project", iconName: "PhysicalStackupIcon", description: "Edit dielectric and copper thicknesses", isEnabled: hasDesign },
  { id: "edit.pin_groups", label: "Net & pin groups", menuPath: ["Edit", "Net & pin groups"], tier: "common", scope: "project", iconName: "PinGroupSplitIcon", description: "Auto-assign or split net pins into terminals", panelTab: "inspect", isEnabled: hasDesign },
  { id: "edit.materials", label: "Materials & boundaries", menuPath: ["Edit", "Materials & boundaries"], tier: "common", scope: "project", iconName: "MaterialsLibraryIcon", description: "Assign thermal, electrical, and flow properties", panelTab: "setup", isEnabled: hasDesign },
  { id: "edit.harness", label: "Harness connectivity", menuPath: ["Edit", "Harness connectivity"], tier: "common", scope: "project", iconName: "Cable", description: "Edit multi-board cable and harness definitions" },
  { id: "edit.shortcuts", label: "Keyboard shortcuts", menuPath: ["Edit", "Keyboard shortcuts"], tier: "common", scope: "tool", iconName: "Keyboard", description: "Customize keyboard bindings" },
  { id: "edit.settings", label: "Settings", menuPath: ["Edit", "Settings"], tier: "common", scope: "tool", iconName: "Settings2", description: "Preferences, themes, and offline defaults" },

  // --- View (depth 2-3) ---
  { id: "view.mode.2d", label: "2D layout", menuPath: ["View", "2D layout"], tier: "common", scope: "view", iconName: "View2DIcon", description: "Switch to planar 2D layout view", isEnabled: hasDesign },
  { id: "view.mode.3d", label: "3D viewport", menuPath: ["View", "3D viewport"], tier: "common", scope: "view", iconName: "View3DIcon", description: "Switch to 3D ECAD/MCAD viewport", isEnabled: hasDesign },
  { id: "view.fit", label: "Fit all", menuPath: ["View", "Fit all"], tier: "common", scope: "view", iconName: "FitViewIcon", shortcut: "F", description: "Frame the entire board or assembly", isEnabled: hasDesign },
  { id: "view.camera.top", label: "Top (+Z)", menuPath: ["View", "Camera", "Top (+Z)"], tier: "common", scope: "view", iconName: "CameraTopIcon", description: "Align camera to top face", isEnabled: hasDesign },
  { id: "view.camera.bottom", label: "Bottom (-Z)", menuPath: ["View", "Camera", "Bottom (-Z)"], tier: "common", scope: "view", iconName: "CameraBottomIcon", description: "Align camera to bottom face", isEnabled: hasDesign },
  { id: "view.camera.front", label: "Front (-Y)", menuPath: ["View", "Camera", "Front (-Y)"], tier: "common", scope: "view", iconName: "CameraFrontIcon", description: "Align camera to front side", isEnabled: hasDesign },
  { id: "view.camera.iso", label: "Isometric", menuPath: ["View", "Camera", "Isometric"], tier: "common", scope: "view", iconName: "CameraIsometricIcon", description: "Restore isometric 3D viewpoint", isEnabled: hasDesign },
  { id: "view.projection.ortho", label: "Orthographic / Perspective", menuPath: ["View", "Camera", "Orthographic / Perspective"], tier: "common", scope: "view", iconName: "ProjectionOrthoIcon", description: "Toggle camera projection mode", isEnabled: ctx => hasDesign(ctx) && ctx.viewMode === "3D" },
  { id: "view.section.toggle", label: "Section / clip plane", menuPath: ["View", "Section / clip plane"], tier: "common", scope: "view", iconName: "SectionPlaneIcon", description: "Cut geometry interactively along X, Y, or Z", isEnabled: hasDesign },
  { id: "view.measure", label: "Measure distance", menuPath: ["View", "Measure distance"], tier: "common", scope: "view", iconName: "MeasureDistanceIcon", description: "Measure point-to-point distance in mm", isEnabled: hasDesign },
  { id: "view.isolate", label: "Isolate selected", menuPath: ["View", "Isolate selected"], tier: "common", scope: "view", iconName: "IsolateSelectedIcon", description: "Isolate selected net, part, or board occurrence", isEnabled: ctx => ctx.hasSelection || ctx.hasNet },
  { id: "view.explode", label: "Explode assembly", menuPath: ["View", "Explode assembly"], tier: "common", scope: "view", iconName: "ExplodeAssemblyIcon", description: "Separate stacked boards and enclosure parts", isEnabled: ctx => ctx.hasAssembly },
  { id: "view.rendering.studio", label: "Studio lighting", menuPath: ["View", "Rendering", "Studio lighting"], tier: "common", scope: "view", iconName: "StudioLightingIcon", description: "Switch graphite, bright-lab, or inspection-flat lighting" },
  { id: "view.rendering.oit", label: "Order-independent transparency", menuPath: ["View", "Rendering", "Order-independent transparency"], tier: "common", scope: "view", iconName: "OitTransparencyIcon", description: "Toggle translucent housing/substrate compositing" },
  { id: "view.rendering.vectors", label: "Velocity & current glyphs", menuPath: ["View", "Rendering", "Velocity & current glyphs"], tier: "common", scope: "view", iconName: "VectorGlyphIcon", description: "Toggle instanced 3D vector arrows", isEnabled: ctx => ctx.hasResults },
  { id: "view.rendering.mesh_quality", label: "Mesh quality overlay", menuPath: ["View", "Rendering", "Mesh quality overlay"], tier: "common", scope: "view", iconName: "MeshCutCellIcon", description: "Inspect cut cells, octree refinement, and skew" },
  { id: "view.panel.tree", label: "Tree panel", menuPath: ["View", "Panels", "Tree"], tier: "common", scope: "view", iconName: "PanelTreeIcon", description: "Scene tree, layers, stackup, and studies", panelTab: "tree" },
  { id: "view.panel.inspect", label: "Inspect panel", menuPath: ["View", "Panels", "Inspect"], tier: "common", scope: "view", iconName: "PanelInspectIcon", description: "Selection properties, pin groups, and cross-probe", panelTab: "inspect" },
  { id: "view.panel.setup", label: "Setup panel", menuPath: ["View", "Panels", "Setup"], tier: "common", scope: "view", iconName: "PanelSetupIcon", description: "Study setup, profiles, BCs, mesh, and solver", panelTab: "setup" },
  { id: "view.panel.results", label: "Results panel", menuPath: ["View", "Panels", "Results"], tier: "common", scope: "view", iconName: "PanelResultsIcon", description: "Field overlays, plots, Sankey, and comparison", panelTab: "results" },
  { id: "view.panel.activity", label: "Activity panel", menuPath: ["View", "Panels", "Activity"], tier: "common", scope: "view", iconName: "PanelActivityIcon", description: "Issues, probes, console, and notifications", panelTab: "activity" },

  // --- Study (4 core base + Coupled recipes, depth 2-3) ---
  { id: "study.base.pi", label: "Power integrity", menuPath: ["Study", "New study", "Power integrity"], tier: "common", scope: "study", iconName: "StudyPiIcon", description: "DC IR drop, bulk nets, AC impedance, and transient PI", panelTab: "setup" },
  { id: "study.base.si", label: "Signal integrity", menuPath: ["Study", "New study", "Signal integrity"], tier: "common", scope: "study", iconName: "StudySiIcon", description: "S-parameters, TDR, crosstalk, and eye review", panelTab: "setup" },
  { id: "study.base.thermal", label: "Thermal", menuPath: ["Study", "New study", "Thermal"], tier: "common", scope: "study", iconName: "StudyThermalIcon", description: "Board and package thermal field screening", panelTab: "setup" },
  { id: "study.base.em", label: "Electromagnetics", menuPath: ["Study", "New study", "Electromagnetics"], tier: "common", scope: "study", iconName: "StudyEmIcon", description: "EMI screening, near/far field, and openEMS/EMerge setup", panelTab: "setup" },
  { id: "study.coupled.electrothermal", label: "Electrothermal (PI + Thermal)", menuPath: ["Study", "Coupled recipes", "Electrothermal"], tier: "common", scope: "study", iconName: "CoupledElectrothermalIcon", description: "Couple Joule heating losses into thermal screening (approximate)", panelTab: "setup" },
  { id: "study.coupled.cht", label: "CHT / Airflow (Thermal + Flow)", menuPath: ["Study", "Coupled recipes", "CHT / Airflow"], tier: "common", scope: "study", iconName: "CoupledChtAirflowIcon", description: "Conjugate heat transfer with fans, inlets, and vents (approximate)", panelTab: "setup" },
  { id: "study.coupled.thermomech", label: "Thermomechanical", menuPath: ["Study", "Coupled recipes", "Thermomechanical"], tier: "common", scope: "study", iconName: "CoupledThermomechIcon", description: "Couple temperature fields to stress/warpage extensions (experimental)", panelTab: "setup" },
  { id: "study.coupled.em_thermal", label: "EM-Thermal", menuPath: ["Study", "Coupled recipes", "EM-Thermal"], tier: "common", scope: "study", iconName: "CoupledEmThermalIcon", description: "Couple RF/EM loss density into thermal analysis (experimental)", panelTab: "setup" },
  { id: "study.coupled.si_pdn", label: "SI + PDN Co-analysis", menuPath: ["Study", "Coupled recipes", "SI + PDN"], tier: "common", scope: "study", iconName: "CoupledSiPdnIcon", description: "Review rail impedance alongside signal return paths (experimental)", panelTab: "setup" },
  { id: "study.profile", label: "Simulation profile", menuPath: ["Study", "Simulation profile"], tier: "common", scope: "study", iconName: "SimulationProfileIcon", description: "Select quick screen, balanced 3D, fine reference, or custom", panelTab: "setup" },
  { id: "study.mesh", label: "Mesh setup", menuPath: ["Study", "Mesh setup"], tier: "common", scope: "study", iconName: "MeshWorkspaceIcon", description: "Configure octree/cut-cell/tetra discretization", panelTab: "setup", isEnabled: hasDesign },
  { id: "study.run", label: "Run active study", menuPath: ["Study", "Run active study"], tier: "common", scope: "study", iconName: "RunStudyIcon", shortcut: "F5", description: "Run preflight checks and execute the active solver", isEnabled: ctx => hasDesign(ctx) && notBusy(ctx) },
  { id: "study.stop", label: "Stop active run", menuPath: ["Study", "Stop active run"], tier: "common", scope: "study", iconName: "StopStudyIcon", description: "Cancel the running mesh or solver job", isEnabled: ctx => ctx.busy },
  { id: "study.compare", label: "Compare revisions", menuPath: ["Study", "Compare revisions"], tier: "common", scope: "study", iconName: "RevisionDiffIcon", description: "Inspect study diffs, CAD SHA-256 drift, and remesh deltas", panelTab: "results" },
  { id: "study.plots", label: "Multiphysics plots", menuPath: ["Study", "Multiphysics plots"], tier: "common", scope: "study", iconName: "PlotIcon", description: "Open S-Params, Z(f), Eye, Skew/TDR, and Thermal curves", panelTab: "results", isEnabled: ctx => ctx.hasResults },
  { id: "study.sankey", label: "Energy balance Sankey", menuPath: ["Study", "Energy balance Sankey"], tier: "common", scope: "study", iconName: "SankeyFlowIcon", description: "Inspect power losses, unattributed power, and residual", panelTab: "results", isEnabled: ctx => ctx.hasResults },
  { id: "study.playback", label: "Transient playback", menuPath: ["Study", "Transient playback"], tier: "common", scope: "study", iconName: "TransientPlayIcon", description: "Play or scrub transient thermal/PI/EM frames", panelTab: "results", isEnabled: ctx => ctx.hasResults },

  // --- Tools (depth 2-3; expert diagnostics up to depth 4 <= 5) ---
  { id: "tools.assembly", label: "Assembly workspace", menuPath: ["Tools", "Assembly workspace"], tier: "common", scope: "tool", iconName: "MCADAssemblyIcon", description: "Multi-board occurrence placement and connector mates" },
  { id: "tools.power_tree", label: "Power tree", menuPath: ["Tools", "Power tree"], tier: "common", scope: "tool", iconName: "Workflow", description: "Interactive rail-to-load power tree and flow view" },
  { id: "tools.spice", label: "Circuit / SPICE workspace", menuPath: ["Tools", "Circuit / SPICE workspace"], tier: "common", scope: "tool", iconName: "Microchip", description: "Open bundled SPICE schematic and simulation studio" },
  { id: "tools.extensions", label: "Extensions manager", menuPath: ["Tools", "Extensions manager"], tier: "common", scope: "tool", iconName: "Puzzle", description: "Browse, trust, and manage solver extensions" },
  { id: "tools.solvers", label: "Solver manager", menuPath: ["Tools", "Solver manager"], tier: "common", scope: "tool", iconName: "ExternalEngineIcon", description: "Detect and configure native/external engines" },
  { id: "tools.python", label: "Python workspace", menuPath: ["Tools", "Python workspace"], tier: "common", scope: "tool", iconName: "PythonIcon", description: "Run local automation and post-processing scripts" },
  { id: "tools.review", label: "Engineering review", menuPath: ["Tools", "Engineering review"], tier: "common", scope: "tool", iconName: "ClipboardCheck", description: "BoM, part limits, and evidence checklist" },
  { id: "tools.cross_probe", label: "Cross-probe status", menuPath: ["Tools", "Cross-probe status"], tier: "common", scope: "tool", iconName: "CrossProbeIcon", description: "Jump between schematic, PCB, 3D, and plots", panelTab: "inspect" },
  { id: "tools.icons", label: "Icon gallery", menuPath: ["Tools", "Icon gallery"], tier: "common", scope: "tool", iconName: "GalleryVertical", description: "Inspect all registered SPIKE SVG icons" },
  { id: "tools.help", label: "Help & verification", menuPath: ["Tools", "Help & verification"], tier: "common", scope: "tool", iconName: "HelpLibraryIcon", description: "User guide, accuracy benchmarks, and solver status" },
  { id: "tools.expert.adapter_source", label: "Generated adapter source", menuPath: ["Tools", "Advanced", "Diagnostics", "Generated adapter source"], tier: "expert", scope: "tool", iconName: "SquareTerminal", description: "Inspect read-only prepared external solver adapter scripts" },
  { id: "tools.expert.history_stats", label: "Command history telemetry", menuPath: ["Tools", "Advanced", "Diagnostics", "Command history telemetry"], tier: "expert", scope: "tool", iconName: "HistoryStackIcon", description: "Inspect undo/redo revision split and memory count" },
];

export function normalizeShortcut(chord: string): string {
  return chord
    .split("+")
    .map(part => part.trim().toLowerCase())
    .map(part => (part === "cmd" || part === "command" || part === "meta" ? "ctrl" : part))
    .sort((a, b) => {
      const rank = (k: string) => (k === "ctrl" ? 0 : k === "shift" ? 1 : k === "alt" ? 2 : 3);
      return rank(a) - rank(b) || a.localeCompare(b);
    })
    .join("+");
}

function eventToShortcut(event: ShortcutEventLike): string | null {
  if (!event.key || ["control", "shift", "alt", "meta"].includes(event.key.toLowerCase())) return null;
  const parts: string[] = [];
  if (event.ctrlKey || event.metaKey) parts.push("ctrl");
  if (event.shiftKey) parts.push("shift");
  if (event.altKey) parts.push("alt");
  parts.push(event.key.toLowerCase());
  return normalizeShortcut(parts.join("+"));
}

export function resolveCommandState(command: CommandDefinition, ctx: CommandContext): ResolvedCommand {
  return {
    command,
    label: command.dynamicLabel ? command.dynamicLabel(ctx) : command.label,
    enabled: command.isEnabled ? command.isEnabled(ctx) : true,
    breadcrumb: command.menuPath.join(" > "),
  };
}

/**
 * Validates menu-depth caps (<= 3 common, <= 5 worst-case expert), unique IDs,
 * canonical top-level menu roots, and non-colliding keyboard shortcuts.
 */
export function validateCommandTree(commands: readonly CommandDefinition[]): CommandTreeValidation {
  const allowedRoots = new Set<string>(TOP_LEVEL_MENUS);
  const seenIds = new Set<string>();
  const duplicateIds: string[] = [];
  const seenShortcuts = new Map<string, string>();
  const duplicateShortcuts: string[] = [];
  const violations: string[] = [];
  let maxCommonDepth = 0;
  let maxExpertDepth = 0;

  for (const cmd of commands) {
    if (seenIds.has(cmd.id)) duplicateIds.push(cmd.id);
    seenIds.add(cmd.id);

    const depth = cmd.menuPath.length;
    if (!allowedRoots.has(cmd.menuPath[0])) {
      violations.push(`${cmd.id}: root "${cmd.menuPath[0]}" is not in TOP_LEVEL_MENUS`);
    }
    if (depth < 2) {
      violations.push(`${cmd.id}: menuPath must contain a root menu and item label`);
    }
    if (cmd.tier === "common") {
      maxCommonDepth = Math.max(maxCommonDepth, depth);
      if (depth > MAX_COMMON_MENU_DEPTH) {
        violations.push(`${cmd.id}: common depth ${depth} exceeds cap ${MAX_COMMON_MENU_DEPTH} (${cmd.menuPath.join(" > ")})`);
      }
    } else {
      maxExpertDepth = Math.max(maxExpertDepth, depth);
      if (depth > MAX_EXPERT_MENU_DEPTH) {
        violations.push(`${cmd.id}: expert depth ${depth} exceeds cap ${MAX_EXPERT_MENU_DEPTH} (${cmd.menuPath.join(" > ")})`);
      }
    }

    for (const chord of [cmd.shortcut, ...(cmd.shortcutAliases ?? [])]) {
      if (!chord) continue;
      const norm = normalizeShortcut(chord);
      const owner = seenShortcuts.get(norm);
      if (owner && owner !== cmd.id) {
        duplicateShortcuts.push(`${norm} (${owner} vs ${cmd.id})`);
      } else {
        seenShortcuts.set(norm, cmd.id);
      }
    }
  }

  return {
    ok: !duplicateIds.length && !duplicateShortcuts.length && !violations.length,
    maxCommonDepth,
    maxExpertDepth,
    duplicateIds,
    duplicateShortcuts,
    violations,
  };
}

export function buildMenuTree(commands: readonly CommandDefinition[], ctx: CommandContext): MenuTreeNode[] {
  const roots = new Map<string, MenuTreeNode>();
  for (const rootLabel of TOP_LEVEL_MENUS) {
    roots.set(rootLabel, { id: `menu:${rootLabel.toLowerCase()}`, label: rootLabel, depth: 1, children: [] });
  }
  for (const cmd of commands) {
    if (cmd.tier === "expert" && !ctx.expertMode) continue;
    const resolved = resolveCommandState(cmd, ctx);
    const root = roots.get(cmd.menuPath[0]);
    if (!root) continue;
    let current: MenuTreeNode = root;
    for (let index = 1; index < cmd.menuPath.length; index += 1) {
      const segment = cmd.menuPath[index];
      const isLeaf = index === cmd.menuPath.length - 1;
      if (isLeaf) {
        current.children.push({
          id: cmd.id,
          label: resolved.label,
          depth: index + 1,
          command: cmd,
          enabled: resolved.enabled,
          children: [],
        });
      } else {
        let group: MenuTreeNode | undefined = current.children.find(child => !child.command && child.label === segment);
        if (!group) {
          group = {
            id: `${current.id}:${segment.toLowerCase().replace(/[^a-z0-9]+/g, "-")}`,
            label: segment,
            depth: index + 1,
            children: [],
          };
          current.children.push(group);
        }
        current = group;
      }
    }
  }
  return Array.from(roots.values());
}

export function searchCommands(
  commands: readonly CommandDefinition[],
  query: string,
  ctx: CommandContext,
): ResolvedCommand[] {
  const terms = query.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const scored: Array<{ score: number; entry: ResolvedCommand }> = [];
  for (const cmd of commands) {
    if (cmd.tier === "expert" && !ctx.expertMode && terms.length === 0) continue;
    const entry = resolveCommandState(cmd, ctx);
    const labelLower = entry.label.toLowerCase();
    const haystack = [entry.label, cmd.id, entry.breadcrumb, cmd.description, ...(cmd.keywords ?? [])].join(" ").toLowerCase();
    if (!terms.every(term => haystack.includes(term))) continue;
    let score = entry.enabled ? 10 : 0;
    if (terms.length > 0) {
      if (labelLower.startsWith(terms[0])) score += 30;
      else if (labelLower.includes(terms[0])) score += 15;
    }
    score -= cmd.menuPath.length;
    scored.push({ score, entry });
  }
  return scored
    .sort((a, b) => b.score - a.score || a.entry.label.localeCompare(b.entry.label))
    .map(item => item.entry);
}

export function matchCommandShortcut(
  commands: readonly CommandDefinition[],
  event: ShortcutEventLike,
): CommandDefinition | null {
  if (isEditableShortcutTarget(event.target)) return null;
  const pressed = eventToShortcut(event);
  if (!pressed) return null;
  for (const cmd of commands) {
    for (const chord of [cmd.shortcut, ...(cmd.shortcutAliases ?? [])]) {
      if (chord && normalizeShortcut(chord) === pressed) return cmd;
    }
  }
  return null;
}
