// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
/**
 * Cohesive viewport controller composing Phase C Three.js visualization layers:
 * studio PBR lighting presets, WBOIT capability status (honestly reports when
 * awaiting split opaque/transparent render passes), instanced vector glyphs,
 * and cut-cell / octree mesh-quality overlays.
 */
import * as THREE from "three";
import { createStudioLightingRig, type StudioLightingPresetId, type StudioLightingRig } from "./studioLighting";
import { supportsWboit, type OitPipelineStatus } from "./oitPipeline";
import { buildVectorGlyphLayer, type VectorGlyphLayerHandle, type VectorGlyphSample } from "./vectorGlyphLayer";
import { buildMeshQualityOverlay, type MeshQualitySummary, type OctreeCellBox } from "./meshQualityOverlay";
import {
  activeClipPlaneCount,
  applyFieldAppearanceToGroup,
  buildClipPlanesFromState,
  type FieldAppearanceState,
  type MultiPlaneClipState,
} from "./fieldAppearanceControls";
import {
  buildElmerMultiFieldScene,
  type ElmerMultiFieldData,
  type ElmerScaleInfo,
  type ElmerSceneHandle,
  type ElmerSceneOptions,
} from "./elmerMultiFieldScene";

export type ViewportVizControllerOptions = {
  studioPreset?: StudioLightingPresetId;
  oitEnabled?: boolean;
  showVectorGlyphs?: boolean;
  vectorSamples?: readonly VectorGlyphSample[];
  showMeshQuality?: boolean;
  meshCells?: readonly OctreeCellBox[];
  fieldAppearance?: FieldAppearanceState;
  multiClip?: MultiPlaneClipState;
  clipBoundsMm?: { min: [number, number, number]; max: [number, number, number] };
  elmerField?: ElmerMultiFieldData | null;
  elmerOptions?: ElmerSceneOptions;
};

export type ViewportVizStatus = {
  studioPreset: StudioLightingPresetId | null;
  oit: OitPipelineStatus;
  vectorGlyphCount: number;
  meshSummary: MeshQualitySummary | null;
  activeClipCount: number;
  activeClipPlanes: THREE.Plane[];
  elmerScale: ElmerScaleInfo | null;
};

export class ViewportVizController {
  private readonly scene: THREE.Scene;
  private readonly renderer: THREE.WebGLRenderer;
  private readonly root = new THREE.Group();
  private lightingRig: StudioLightingRig | null = null;
  private vectorLayer: VectorGlyphLayerHandle | null = null;
  private meshGroup: THREE.Group | null = null;
  private elmerHandle: ElmerSceneHandle | null = null;
  private meshSummary: MeshQualitySummary | null = null;
  private lastPreset: StudioLightingPresetId | null = null;
  private lastOitEnabled = false;

  constructor(scene: THREE.Scene, renderer: THREE.WebGLRenderer) {
    this.scene = scene;
    this.renderer = renderer;
    this.root.name = "spike-phase-c-viz-overlays";
    this.scene.add(this.root);
  }

  apply(options: ViewportVizControllerOptions): ViewportVizStatus {
    // 1. Studio PBR lighting preset (applied only when explicitly chosen so defaults stay untouched).
    if (options.studioPreset && options.studioPreset !== this.lastPreset) {
      if (!this.lightingRig) {
        this.lightingRig = createStudioLightingRig(this.renderer, this.scene, options.studioPreset);
      } else {
        this.lightingRig.applyPreset(options.studioPreset);
      }
      this.lastPreset = options.studioPreset;
    }

    // 2. WBOIT capability status (truthful reporting: split opaque/transparent pass lands in Phase D).
    this.lastOitEnabled = Boolean(options.oitEnabled);
    const cap = supportsWboit(this.renderer);
    const oit: OitPipelineStatus = {
      supported: cap.supported,
      active: false,
      reason: this.lastOitEnabled
        ? (cap.supported
          ? "WebGL2 WBOIT supported; awaiting split transparent overlay pass (using depth-sorted fallback)."
          : cap.reason)
        : "OIT disabled.",
      width: this.renderer.domElement.width,
      height: this.renderer.domElement.height,
    };

    // 3. Instanced vector glyphs.
    this.clearVectorLayer();
    if (options.showVectorGlyphs && options.vectorSamples?.length) {
      this.vectorLayer = buildVectorGlyphLayer(options.vectorSamples, {
        palette: "viridis",
        scaleMode: "magnitude",
      });
      this.root.add(this.vectorLayer.mesh);
    }

    // 4. Cut-cell / octree mesh-quality overlay.
    this.clearMeshOverlay();
    if (options.showMeshQuality && options.meshCells?.length) {
      const built = buildMeshQualityOverlay(options.meshCells, {
        showOctree: true,
        showCutCells: true,
        showFaults: true,
      });
      this.meshGroup = built.group;
      this.meshSummary = built.summary;
      this.root.add(built.group);
    }

    // 5. Live Elmer FEM multi-field scene (temperature / potential / displacement / AV).
    this.clearElmerField();
    if (options.elmerField && options.elmerOptions) {
      this.elmerHandle = buildElmerMultiFieldScene(options.elmerField, {
        ...options.elmerOptions,
        colormap: options.fieldAppearance?.colormap ?? options.elmerOptions.colormap,
        scaleMode: options.fieldAppearance?.scaleMode ?? options.elmerOptions.scaleMode,
        intervalMode: options.fieldAppearance?.intervalMode ?? options.elmerOptions.intervalMode,
        clampMode: options.fieldAppearance?.outOfRange ?? options.elmerOptions.clampMode,
        customMin: options.fieldAppearance?.rangeMode === "custom" ? options.fieldAppearance.customMin : options.elmerOptions.customMin,
        customMax: options.fieldAppearance?.rangeMode === "custom" ? options.fieldAppearance.customMax : options.elmerOptions.customMax,
        showEdges: options.fieldAppearance?.shading === "edges" || options.elmerOptions.showEdges,
        showVertices: options.fieldAppearance?.showVertexMarkers ?? options.elmerOptions.showVertices,
        faceted: options.fieldAppearance?.normals === "faceted" || options.elmerOptions.faceted,
      });
      this.root.add(this.elmerHandle.group);
    }

    // 6. Apply CAD-over-field shading toggles non-destructively to overlay subtree.
    if (options.fieldAppearance) {
      applyFieldAppearanceToGroup(this.root, options.fieldAppearance);
    }

    // 7. Compute live Three.js 6-plane / Box clipping planes using Elmer or caller bounds.
    const bounds = this.elmerHandle?.boundsMm ?? options.clipBoundsMm ?? { min: [-120, -120, -20], max: [120, 120, 40] };
    const activeClipPlanes = options.multiClip ? buildClipPlanesFromState(options.multiClip, bounds) : [];

    return {
      studioPreset: this.lastPreset,
      oit,
      vectorGlyphCount: (this.vectorLayer ? this.vectorLayer.mesh.count : 0) + (this.elmerHandle?.scale.glyphCount ?? 0),
      meshSummary: this.meshSummary,
      activeClipCount: options.multiClip ? activeClipPlaneCount(options.multiClip) : 0,
      activeClipPlanes,
      elmerScale: this.elmerHandle?.scale ?? null,
    };
  }

  private clearVectorLayer(): void {
    if (!this.vectorLayer) return;
    this.root.remove(this.vectorLayer.mesh);
    this.vectorLayer.dispose();
    this.vectorLayer = null;
  }

  private clearMeshOverlay(): void {
    if (!this.meshGroup) return;
    this.root.remove(this.meshGroup);
    this.meshGroup.traverse(obj => {
      const mesh = obj as THREE.LineSegments | THREE.Mesh;
      mesh.geometry?.dispose?.();
      if (Array.isArray(mesh.material)) mesh.material.forEach(mat => mat.dispose());
      else mesh.material?.dispose?.();
    });
    this.meshGroup = null;
    this.meshSummary = null;
  }

  private clearElmerField(): void {
    if (!this.elmerHandle) return;
    this.root.remove(this.elmerHandle.group);
    this.elmerHandle.dispose();
    this.elmerHandle = null;
  }

  dispose(): void {
    this.clearVectorLayer();
    this.clearMeshOverlay();
    this.clearElmerField();
    this.lightingRig?.dispose();
    this.lightingRig = null;
    this.scene.remove(this.root);
  }
}
