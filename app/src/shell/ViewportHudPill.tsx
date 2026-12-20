// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
import {
  CameraIsometricIcon,
  Crosshair,
  FitViewIcon,
  IsolateSelectedIcon,
  MeasureDistanceIcon,
  PanelResultsIcon,
  Pause,
  Play,
  ProjectionOrthoIcon,
  ProjectionPerspectiveIcon,
  Redo2,
  SectionPlaneIcon,
  Undo2,
  View2DIcon,
  View3DIcon,
} from "../icons";
import "../buttonStandard.css";
import "./ViewportHudPill.css";

export type HudCameraPreset = "x" | "y" | "z" | "iso" | "1:1";

type Props = {
  viewMode: "2D" | "3D";
  hasDesign: boolean;
  sectionActive: boolean;
  canIsolate: boolean;
  isolated: boolean;
  canUndo: boolean;
  canRedo: boolean;
  undoLabel: string;
  redoLabel: string;
  hasResults: boolean;
  ortho?: boolean;
  queryActive?: boolean;
  measureActive?: boolean;
  playable?: boolean;
  playing?: boolean;
  onViewMode: (mode: "2D" | "3D") => void;
  onFit: () => void;
  onCameraPreset?: (preset: HudCameraPreset) => void;
  onToggleOrtho?: () => void;
  onToggleSection: () => void;
  onToggleIsolate: () => void;
  onToggleQuery?: () => void;
  onToggleMeasure?: () => void;
  onTogglePlay?: () => void;
  onUndo: () => void;
  onRedo: () => void;
  onOpenResults: () => void;
};

/** Compact floating HUD pill keeping primary viewport, camera, probe, and playback controls reachable without left/bottom rails. */
export default function ViewportHudPill(props: Props) {
  return <div className="viewport-hud-pill" role="toolbar" aria-label="Viewport quick controls">
    <div className="viewport-hud-group" role="group" aria-label="View mode">
      <button type="button" aria-pressed={props.viewMode === "2D"} disabled={!props.hasDesign} title="2D layout view" onClick={() => props.onViewMode("2D")}>
        <View2DIcon size={14} aria-hidden="true" /><span>2D</span>
      </button>
      <button type="button" aria-pressed={props.viewMode === "3D"} disabled={!props.hasDesign} title="3D viewport" onClick={() => props.onViewMode("3D")}>
        <View3DIcon size={14} aria-hidden="true" /><span>3D</span>
      </button>
    </div>
    {props.onCameraPreset && <>
      <span className="viewport-hud-sep" aria-hidden="true" />
      <div className="viewport-hud-group" role="group" aria-label="Camera presets">
        {(["x", "y", "z"] as const).map(axis => (
          <button key={axis} type="button" disabled={!props.hasDesign} title={`View along ${axis.toUpperCase()} axis`} aria-label={`View ${axis.toUpperCase()}`} onClick={() => props.onCameraPreset?.(axis)}>
            <b className="viewport-hud-axis">{axis.toUpperCase()}</b>
          </button>
        ))}
        <button type="button" disabled={!props.hasDesign} title="Isometric view" aria-label="Isometric view" onClick={() => props.onCameraPreset?.("iso")}>
          <CameraIsometricIcon size={14} aria-hidden="true" />
        </button>
        <button type="button" disabled={!props.hasDesign} title="1:1 fit geometry" aria-label="1:1 fit" onClick={() => props.onCameraPreset?.("1:1")}>
          <b className="viewport-hud-axis">1:1</b>
        </button>
      </div>
    </>}
    <span className="viewport-hud-sep" aria-hidden="true" />
    <button type="button" disabled={!props.hasDesign} title="Fit geometry (F)" aria-label="Fit geometry" onClick={props.onFit}>
      <FitViewIcon size={14} aria-hidden="true" />
    </button>
    {props.onToggleOrtho && <button type="button" aria-pressed={Boolean(props.ortho)} disabled={!props.hasDesign || props.viewMode !== "3D"} title={props.ortho ? "Switch to Perspective projection" : "Switch to Orthographic projection"} aria-label={props.ortho ? "Perspective projection" : "Orthographic projection"} onClick={props.onToggleOrtho}>
      {props.ortho ? <ProjectionOrthoIcon size={14} aria-hidden="true" /> : <ProjectionPerspectiveIcon size={14} aria-hidden="true" />}
    </button>}
    <button type="button" aria-pressed={props.sectionActive} disabled={!props.hasDesign} title="Toggle section plane" aria-label="Toggle section plane" onClick={props.onToggleSection}>
      <SectionPlaneIcon size={14} aria-hidden="true" />
    </button>
    <button type="button" aria-pressed={props.isolated} disabled={!props.canIsolate} title={props.isolated ? "Restore full view" : "Isolate selected net or part"} aria-label={props.isolated ? "Restore full view" : "Isolate selection"} onClick={props.onToggleIsolate}>
      <IsolateSelectedIcon size={14} aria-hidden="true" />
    </button>
    {props.onToggleQuery && <button type="button" aria-pressed={Boolean(props.queryActive)} disabled={!props.hasDesign} title="Query value / hover probe" aria-label="Query probe" onClick={props.onToggleQuery}>
      <Crosshair size={14} aria-hidden="true" />
    </button>}
    {props.onToggleMeasure && <button type="button" aria-pressed={Boolean(props.measureActive)} disabled={!props.hasDesign} title="Measure distance" aria-label="Measure distance" onClick={props.onToggleMeasure}>
      <MeasureDistanceIcon size={14} aria-hidden="true" />
    </button>}
    {props.onTogglePlay && <button type="button" aria-pressed={Boolean(props.playing)} disabled={!props.playable} title={props.playing ? "Pause step playback" : "Play step / transient frames"} aria-label={props.playing ? "Pause playback" : "Play playback"} onClick={props.onTogglePlay}>
      {props.playing ? <Pause size={14} aria-hidden="true" /> : <Play size={14} aria-hidden="true" />}
    </button>}
    <span className="viewport-hud-sep" aria-hidden="true" />
    <button type="button" disabled={!props.canUndo} title={`${props.undoLabel} (Ctrl+Z)`} aria-label={props.undoLabel} onClick={props.onUndo}>
      <Undo2 size={14} aria-hidden="true" />
    </button>
    <button type="button" disabled={!props.canRedo} title={`${props.redoLabel} (Ctrl+Y / Ctrl+Shift+Z)`} aria-label={props.redoLabel} onClick={props.onRedo}>
      <Redo2 size={14} aria-hidden="true" />
    </button>
    <span className="viewport-hud-sep" aria-hidden="true" />
    <button type="button" disabled={!props.hasResults} title="Open results panel" aria-label="Open results panel" onClick={props.onOpenResults}>
      <PanelResultsIcon size={14} aria-hidden="true" /><span>Results</span>
    </button>
  </div>;
}
