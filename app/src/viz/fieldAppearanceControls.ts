// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
/**
 * Clean-room CAD-over-field visual styling, 6-plane + Box multi-plane clipping
 * state, and calm matte backdrop token definitions for SPIKE 3D viewports.
 */
import * as THREE from "three";
import type {
  ColorClampMode,
  ColorIntervalMode,
  ColorRangeMode,
  ColorScaleMode,
  ColormapId,
} from "./scientificColormaps";

export type FieldShadingMode = "skin" | "edges" | "wireframe";
export type FieldNormalMode = "smooth" | "faceted";

export type FieldAppearanceState = {
  shading: FieldShadingMode;
  normals: FieldNormalMode;
  showCadBoundaryCurves: boolean;
  showVertexMarkers: boolean;
  twoSidedLighting: boolean;
  colormap: ColormapId;
  intervalMode: ColorIntervalMode;
  isoCount: number;
  scaleMode: ColorScaleMode;
  rangeMode: ColorRangeMode;
  customMin?: number;
  customMax?: number;
  outOfRange: ColorClampMode;
};

export const DEFAULT_FIELD_APPEARANCE: FieldAppearanceState = {
  shading: "skin",
  normals: "smooth",
  showCadBoundaryCurves: true,
  showVertexMarkers: false,
  twoSidedLighting: true,
  colormap: "turbo",
  intervalMode: "continuous",
  isoCount: 10,
  scaleMode: "linear",
  rangeMode: "default",
  outOfRange: "saturate",
};

export type ClipPlaneId = "px" | "nx" | "py" | "ny" | "pz" | "nz";

export type ClipPlaneSpec = {
  id: ClipPlaneId;
  label: string;
  normal: [number, number, number];
  enabled: boolean;
  /** Normalized offset in [-1, 1] relative to the active bounds half-extent. */
  offset: number;
};

export type MultiPlaneClipState = {
  boxMode: boolean;
  planes: Record<ClipPlaneId, ClipPlaneSpec>;
};

export function createDefaultMultiPlaneClipState(): MultiPlaneClipState {
  return {
    boxMode: false,
    planes: {
      px: { id: "px", label: "+X", normal: [-1, 0, 0], enabled: false, offset: 1 },
      nx: { id: "nx", label: "−X", normal: [1, 0, 0], enabled: false, offset: -1 },
      py: { id: "py", label: "+Y", normal: [0, -1, 0], enabled: false, offset: 1 },
      ny: { id: "ny", label: "−Y", normal: [0, 1, 0], enabled: false, offset: -1 },
      pz: { id: "pz", label: "+Z", normal: [0, 0, -1], enabled: false, offset: 1 },
      nz: { id: "nz", label: "−Z", normal: [0, 0, 1], enabled: false, offset: -1 },
    },
  };
}

export const CLIP_PLANE_ORDER: readonly ClipPlaneId[] = ["px", "nx", "py", "ny", "pz", "nz"];

/**
 * Generates live Three.js clipping planes for up to 6 orthogonal faces (or an
 * active 6-sided box clamp when `boxMode` is enabled).
 */
export function buildClipPlanesFromState(
  state: MultiPlaneClipState,
  bounds: { min: [number, number, number]; max: [number, number, number] },
): THREE.Plane[] {
  const result: THREE.Plane[] = [];
  const cx = (bounds.min[0] + bounds.max[0]) * 0.5;
  const cy = (bounds.min[1] + bounds.max[1]) * 0.5;
  const cz = (bounds.min[2] + bounds.max[2]) * 0.5;
  const hx = Math.max(0.5, (bounds.max[0] - bounds.min[0]) * 0.5);
  const hy = Math.max(0.5, (bounds.max[1] - bounds.min[1]) * 0.5);
  const hz = Math.max(0.5, (bounds.max[2] - bounds.min[2]) * 0.5);

  for (const id of CLIP_PLANE_ORDER) {
    const spec = state.planes[id];
    if (!state.boxMode && !spec.enabled) continue;
    const t = Math.max(-1, Math.min(1, spec.offset));
    const point = new THREE.Vector3(
      id === "px" || id === "nx" ? cx + t * hx : cx,
      id === "py" || id === "ny" ? cy + t * hy : cy,
      id === "pz" || id === "nz" ? cz + t * hz : cz,
    );
    const normal = new THREE.Vector3(spec.normal[0], spec.normal[1], spec.normal[2]).normalize();
    const plane = new THREE.Plane().setFromNormalAndCoplanarPoint(normal, point);
    result.push(plane);
  }
  return result;
}

export function activeClipPlaneCount(state: MultiPlaneClipState): number {
  if (state.boxMode) return 6;
  return CLIP_PLANE_ORDER.filter(id => state.planes[id].enabled).length;
}

/**
 * Applies CAD-over-field shading toggles non-destructively to any managed
 * overlay/field subtree: smooth vs faceted normals, two-sided directional
 * shading, wireframe toggle, and boundary/vertex visibility flags.
 */
export function applyFieldAppearanceToGroup(group: THREE.Object3D, state: FieldAppearanceState): void {
  group.traverse(obj => {
    const tag = obj.userData?.spikeLayerRole as string | undefined;
    if (tag === "cad-boundary-curve") {
      obj.visible = state.showCadBoundaryCurves;
      return;
    }
    if (tag === "cad-vertex-marker") {
      obj.visible = state.showVertexMarkers;
      return;
    }
    if (tag === "element-edge") {
      obj.visible = state.shading === "edges";
      return;
    }
    const mesh = obj as THREE.Mesh;
    if (!mesh.isMesh) return;
    const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
    for (const mat of mats) {
      if (!mat) continue;
      if ("wireframe" in mat) (mat as THREE.MeshStandardMaterial).wireframe = state.shading === "wireframe";
      if ("flatShading" in mat) {
        const std = mat as THREE.MeshStandardMaterial;
        const wantFlat = state.normals === "faceted";
        if (std.flatShading !== wantFlat) {
          std.flatShading = wantFlat;
          std.needsUpdate = true;
        }
      }
      if ("side" in mat && state.twoSidedLighting) {
        const m = mat as THREE.Material;
        if (m.side !== THREE.DoubleSide) {
          m.side = THREE.DoubleSide;
          m.needsUpdate = true;
        }
      }
    }
  });
}

export type BackdropThemeMode = "light" | "dark" | "amoled";

export const BACKDROP_CLASS_FOR_MODE: Readonly<Record<BackdropThemeMode, string>> = {
  light: "spike-backdrop-light",
  dark: "spike-backdrop-graphite",
  amoled: "spike-backdrop-amoled",
};
