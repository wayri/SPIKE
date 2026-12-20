// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
/**
 * Transactional, scope-aware Undo/Redo history for SPIKE.
 *
 * Document edits (stackup, harness, limits, powerNets, analysisMode,
 * materials, boundary conditions, ports/loads, assembly placement/structure,
 * studies, solver setups, and probes) increment `documentRevision` and mark
 * the project dirty. View/selection edits (camera, visibility, opacity,
 * section plane, selection, isolation) increment only `viewRevision` so pure
 * inspection actions never dirty a saved project or invalidate solver caches.
 */

export type DocumentHistoryDomain =
  | "stackup"
  | "harness"
  | "limits"
  | "powerNets"
  | "analysisMode"
  | "piSetup"
  | "siSetup"
  | "emiSetup"
  | "thermalScenario"
  | "materials"
  | "boundaryConditions"
  | "portsAndLoads"
  | "assemblyStructure"
  | "assemblyPlacement"
  | "studies"
  | "probes"
  | "bonds"
  | "modelAssignments"
  | "extensions"
  | "mixed";

export type ViewHistoryDomain =
  | "selection"
  | "visibility"
  | "layerOpacity"
  | "sectionPlane"
  | "camera"
  | "viewportDisplay";

export type HistoryDomain = DocumentHistoryDomain | ViewHistoryDomain;
export type HistoryScope = "document" | "view";

export const VIEW_ONLY_HISTORY_DOMAINS: ReadonlySet<HistoryDomain> = new Set<ViewHistoryDomain>([
  "selection",
  "visibility",
  "layerOpacity",
  "sectionPlane",
  "camera",
  "viewportDisplay",
]);

export function historyScopeForDomain(domain: HistoryDomain): HistoryScope {
  return VIEW_ONLY_HISTORY_DOMAINS.has(domain) ? "view" : "document";
}

export function isViewOnlyDomain(domain: HistoryDomain): boolean {
  return historyScopeForDomain(domain) === "view";
}

/**
 * Canonical keys covered by unified Undo/Redo (replaces the incomplete legacy
 * `ProjectSnapshot` list that omitted stackup, harnessDocument, limits,
 * powerNets, analysisMode, and extension/study configs).
 */
export const DOCUMENT_HISTORY_KEYS = [
  "stackup",
  "harnessDocument",
  "limits",
  "powerNets",
  "analysisMode",
  "materials",
  "boundaryConditions",
  "portsAndLoads",
  "piSetup",
  "piTopology",
  "siTopology",
  "selectedSiSuite",
  "siDeploymentWorkspaces",
  "spiceWorkspace",
  "emiSetup",
  "thermalScenario",
  "componentBonds",
  "modelAssignments",
  "assemblyModelAssignments",
  "assemblyPlacement",
  "assemblyIr",
  "assemblyDesigns",
  "assemblyPackageShapes",
  "modelIndex",
  "studies",
  "probes",
  "probeFormulaRows",
  "probeReferenceIds",
  "opticalStudy",
  "channelChtStudy",
  "propulsionPodStudy",
  "assemblyEmWorkspace",
  "engineeringReviewWorkspace",
  "parallelWorkspace",
  "workspaceOpenEMSSetup",
  "emergeEmiSetup",
  "externalSolverWorkflows",
  "solverId",
  "formulation",
  "solverSelections",
  "frequency",
  "boardFile",
] as const;

export const VIEW_HISTORY_KEYS = [
  "selected",
  "selectionFilter",
  "isolatedNet",
  "visibleLayers",
  "layerOpacity",
  "layerSeparation",
  "assemblyLayerFocus",
  "assemblyLayerVisibility",
  "assemblyLayerOpacity",
  "assemblyBoardVisibility",
  "assemblyNetNameVisibility",
  "zoneDisplay",
  "assemblyZoneDisplay",
  "componentAppearance",
  "mechanicalVisuals",
  "geometrySelections",
  "topologySelections",
  "assemblySection",
  "assemblyExplodedDistanceMm",
  "showVias",
  "showNetNames",
  "showAxes",
  "showModels",
  "showSmdModels",
  "showThtModels",
  "navigationInertia",
  "viewMode",
  "resultVisualization",
  "resultDisplay",
  "emViewportSettings",
  "emiChamberOpen",
  "cameraState",
  "workspace",
] as const;

export const DEFAULT_HISTORY_LIMIT = 100;
export const DEFAULT_COALESCE_WINDOW_MS = 400;

export type HistoryMeta = {
  label: string;
  domain: HistoryDomain;
  coalesceKey?: string;
  timestampMs?: number;
};

export type HistoryRecord<TState> = {
  id: number;
  label: string;
  domain: HistoryDomain;
  scope: HistoryScope;
  dirtiesProject: boolean;
  invalidatesSolverCache: boolean;
  timestampMs: number;
  coalesceKey?: string;
  revisionBefore: number;
  revisionAfter: number;
  beforePatch: Partial<TState>;
  afterPatch: Partial<TState>;
};

export type HistoryStepResult<TState> = {
  applied: boolean;
  state: TState;
  entry: HistoryRecord<TState> | null;
  dirtiesProject: boolean;
  invalidatesSolverCache: boolean;
  documentRevision: number;
  viewRevision: number;
};

export type HistoryStats = {
  undoCount: number;
  redoCount: number;
  documentUndoCount: number;
  viewUndoCount: number;
  documentRevision: number;
  viewRevision: number;
  canUndo: boolean;
  canRedo: boolean;
  undoLabel: string | null;
  redoLabel: string | null;
};

export type HistoryManagerOptions = {
  maxEntries?: number;
  coalesceWindowMs?: number;
  now?: () => number;
};

/**
 * Computes a shallow key-level delta using structural sharing so unchanged
 * large domains (board geometry, assembly IR, designs) are never cloned.
 */
export function computeStateDelta<TState extends Record<string, unknown>>(
  before: TState,
  after: TState,
  keys?: readonly (keyof TState)[],
): { beforePatch: Partial<TState>; afterPatch: Partial<TState>; changedKeys: (keyof TState)[] } {
  const candidates = keys ?? (Array.from(new Set([...Object.keys(before), ...Object.keys(after)])) as (keyof TState)[]);
  const beforePatch: Partial<TState> = {};
  const afterPatch: Partial<TState> = {};
  const changedKeys: (keyof TState)[] = [];
  for (const key of candidates) {
    if (!Object.is(before[key], after[key])) {
      beforePatch[key] = before[key];
      afterPatch[key] = after[key];
      changedKeys.push(key);
    }
  }
  return { beforePatch, afterPatch, changedKeys };
}

export function applyStatePatch<TState extends Record<string, unknown>>(
  state: TState,
  patch: Partial<TState>,
): TState {
  const next = { ...state };
  for (const key of Object.keys(patch) as (keyof TState)[]) {
    next[key] = patch[key] as TState[keyof TState];
  }
  return next;
}

function mergePatches<TState>(
  earlier: Partial<TState>,
  later: Partial<TState>,
  mode: "before" | "after",
): Partial<TState> {
  if (mode === "after") {
    return { ...earlier, ...later };
  }
  const merged = { ...earlier };
  for (const key of Object.keys(later) as (keyof TState)[]) {
    if (!Object.prototype.hasOwnProperty.call(merged, key)) {
      merged[key] = later[key];
    }
  }
  return merged;
}

function patchesEqual<TState extends Record<string, unknown>>(
  left: Partial<TState>,
  right: Partial<TState>,
): boolean {
  const keys = Array.from(new Set([...Object.keys(left), ...Object.keys(right)])) as (keyof TState)[];
  return keys.every(key => Object.is(left[key], right[key]));
}

export class CommandHistoryManager<TState extends Record<string, unknown>> {
  private readonly maxEntries: number;
  private readonly coalesceWindowMs: number;
  private readonly now: () => number;
  private undoStack: HistoryRecord<TState>[] = [];
  private redoStack: HistoryRecord<TState>[] = [];
  private nextId = 1;
  private docRevision = 0;
  private vwRevision = 0;
  private transactionSealed = false;

  constructor(options: HistoryManagerOptions = {}) {
    this.maxEntries = Math.max(1, Math.floor(options.maxEntries ?? DEFAULT_HISTORY_LIMIT));
    this.coalesceWindowMs = Math.max(0, options.coalesceWindowMs ?? DEFAULT_COALESCE_WINDOW_MS);
    this.now = options.now ?? (() => Date.now());
  }

  get documentRevision(): number {
    return this.docRevision;
  }

  get viewRevision(): number {
    return this.vwRevision;
  }

  sealCoalescing(): void {
    this.transactionSealed = true;
  }

  recordDelta(
    meta: HistoryMeta,
    before: TState,
    after: TState,
    keys?: readonly (keyof TState)[],
  ): { entry: HistoryRecord<TState> | null; coalesced: boolean } {
    const scope = historyScopeForDomain(meta.domain);
    const allowedKeys = keys ?? (scope === "view"
      ? (VIEW_HISTORY_KEYS as readonly string[]).filter(k => k in before || k in after) as (keyof TState)[]
      : undefined);
    const { beforePatch, afterPatch, changedKeys } = computeStateDelta(before, after, allowedKeys);
    if (!changedKeys.length) {
      return { entry: null, coalesced: false };
    }
    const timestampMs = meta.timestampMs ?? this.now();
    const dirtiesProject = scope === "document";
    const invalidatesSolverCache = scope === "document";
    const previous = this.undoStack[this.undoStack.length - 1];

    if (
      !this.transactionSealed
      && previous
      && meta.coalesceKey
      && previous.coalesceKey === meta.coalesceKey
      && previous.domain === meta.domain
      && previous.scope === scope
      && timestampMs - previous.timestampMs <= this.coalesceWindowMs
    ) {
      const mergedBefore = mergePatches(previous.beforePatch, beforePatch, "before");
      const mergedAfter = mergePatches(previous.afterPatch, afterPatch, "after");
      if (patchesEqual(mergedBefore, mergedAfter)) {
        this.undoStack.pop();
        if (dirtiesProject) this.docRevision += 1;
        else this.vwRevision += 1;
        this.redoStack = [];
        return { entry: null, coalesced: true };
      }
      const nextRevision = dirtiesProject ? ++this.docRevision : ++this.vwRevision;
      const merged: HistoryRecord<TState> = {
        ...previous,
        label: meta.label,
        timestampMs,
        revisionAfter: nextRevision,
        beforePatch: mergedBefore,
        afterPatch: mergedAfter,
      };
      this.undoStack[this.undoStack.length - 1] = merged;
      this.redoStack = [];
      return { entry: merged, coalesced: true };
    }

    const revisionBefore = dirtiesProject ? this.docRevision : this.vwRevision;
    const revisionAfter = dirtiesProject ? ++this.docRevision : ++this.vwRevision;
    const entry: HistoryRecord<TState> = {
      id: this.nextId++,
      label: meta.label,
      domain: meta.domain,
      scope,
      dirtiesProject,
      invalidatesSolverCache,
      timestampMs,
      coalesceKey: meta.coalesceKey,
      revisionBefore,
      revisionAfter,
      beforePatch,
      afterPatch,
    };
    this.undoStack.push(entry);
    if (this.undoStack.length > this.maxEntries) {
      this.undoStack = this.undoStack.slice(-this.maxEntries);
    }
    this.redoStack = [];
    this.transactionSealed = false;
    return { entry, coalesced: false };
  }

  /**
   * Executes a multi-step edit atomically so every modified field lands as a
   * single undo entry with one revision increment and closed coalescing boundary.
   */
  runTransaction(
    label: string,
    domain: HistoryDomain,
    state: TState,
    transform: (current: TState) => TState,
    options?: { keys?: readonly (keyof TState)[]; timestampMs?: number },
  ): { state: TState; entry: HistoryRecord<TState> | null } {
    const nextState = transform(state);
    this.transactionSealed = true;
    const { entry } = this.recordDelta(
      { label, domain, timestampMs: options?.timestampMs },
      state,
      nextState,
      options?.keys,
    );
    this.transactionSealed = true;
    return { state: entry ? nextState : state, entry };
  }

  undo(state: TState): HistoryStepResult<TState> {
    const entry = this.undoStack.pop();
    if (!entry) {
      return {
        applied: false,
        state,
        entry: null,
        dirtiesProject: false,
        invalidatesSolverCache: false,
        documentRevision: this.docRevision,
        viewRevision: this.vwRevision,
      };
    }
    const nextState = applyStatePatch(state, entry.beforePatch);
    this.redoStack.push(entry);
    if (entry.dirtiesProject) this.docRevision += 1;
    else this.vwRevision += 1;
    this.transactionSealed = true;
    return {
      applied: true,
      state: nextState,
      entry,
      dirtiesProject: entry.dirtiesProject,
      invalidatesSolverCache: entry.invalidatesSolverCache,
      documentRevision: this.docRevision,
      viewRevision: this.vwRevision,
    };
  }

  redo(state: TState): HistoryStepResult<TState> {
    const entry = this.redoStack.pop();
    if (!entry) {
      return {
        applied: false,
        state,
        entry: null,
        dirtiesProject: false,
        invalidatesSolverCache: false,
        documentRevision: this.docRevision,
        viewRevision: this.vwRevision,
      };
    }
    const nextState = applyStatePatch(state, entry.afterPatch);
    this.undoStack.push(entry);
    if (entry.dirtiesProject) this.docRevision += 1;
    else this.vwRevision += 1;
    this.transactionSealed = true;
    return {
      applied: true,
      state: nextState,
      entry,
      dirtiesProject: entry.dirtiesProject,
      invalidatesSolverCache: entry.invalidatesSolverCache,
      documentRevision: this.docRevision,
      viewRevision: this.vwRevision,
    };
  }

  peekUndo(): HistoryRecord<TState> | null {
    return this.undoStack[this.undoStack.length - 1] ?? null;
  }

  peekRedo(): HistoryRecord<TState> | null {
    return this.redoStack[this.redoStack.length - 1] ?? null;
  }

  getStats(): HistoryStats {
    const topUndo = this.peekUndo();
    const topRedo = this.peekRedo();
    const documentUndoCount = this.undoStack.filter(item => item.scope === "document").length;
    return {
      undoCount: this.undoStack.length,
      redoCount: this.redoStack.length,
      documentUndoCount,
      viewUndoCount: this.undoStack.length - documentUndoCount,
      documentRevision: this.docRevision,
      viewRevision: this.vwRevision,
      canUndo: Boolean(topUndo),
      canRedo: Boolean(topRedo),
      undoLabel: topUndo ? `Undo: ${topUndo.label}` : "Undo",
      redoLabel: topRedo ? `Redo: ${topRedo.label}` : "Redo",
    };
  }

  clear(): void {
    this.undoStack = [];
    this.redoStack = [];
    this.transactionSealed = false;
  }
}

export type ShortcutEventLike = {
  key: string;
  ctrlKey?: boolean;
  metaKey?: boolean;
  shiftKey?: boolean;
  altKey?: boolean;
  target?: { tagName?: string; isContentEditable?: boolean } | null;
};

export function isEditableShortcutTarget(target: ShortcutEventLike["target"]): boolean {
  if (!target) return false;
  if (target.isContentEditable) return true;
  const tag = (target.tagName ?? "").toUpperCase();
  return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT";
}

/**
 * Matches standard Undo/Redo chords (`Ctrl+Z`, `Ctrl+Y`, `Ctrl+Shift+Z`, and
 * macOS `Cmd` equivalents) while preserving native text-input undo inside
 * inputs, textareas, selects, and contentEditable elements.
 */
export function resolveHistoryShortcut(event: ShortcutEventLike): "undo" | "redo" | null {
  if (event.altKey || isEditableShortcutTarget(event.target)) return null;
  const mod = Boolean(event.ctrlKey || event.metaKey);
  if (!mod) return null;
  const key = event.key.toLowerCase();
  if (key === "z") return event.shiftKey ? "redo" : "undo";
  if (key === "y" && !event.shiftKey) return "redo";
  return null;
}
