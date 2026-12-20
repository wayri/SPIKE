// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
/**
 * Diagnostic mesh-quality, 2:1 Morton octree, and Dompierre SDF cut-cell overlays
 * for `spike/solver-mesh/v1` inspection.
 * Semantic colors are fixed diagnostic markers distinct from scalar result ramps.
 */
import * as THREE from "three";

export type OctreeCellBox = {
  minMm: [number, number, number];
  maxMm: [number, number, number];
  level: number;
  isCutCell?: boolean;
  meanRatioQuality?: number;
  nonOrthogonalityDeg?: number;
  jacobian?: number;
};

export type MeshQualityOverlayOptions = {
  showOctree?: boolean;
  showCutCells?: boolean;
  showFaults?: boolean;
  minQualityThreshold?: number;
  maxNonOrthoDeg?: number;
  maxBoxes?: number;
};

export type MeshQualitySummary = {
  totalCells: number;
  cutCellCount: number;
  sliverCount: number;
  nonOrthoFaultCount: number;
  invertedCount: number;
  renderedBoxCount: number;
};

const BOX_EDGES: [number, number][] = [
  [0, 1], [1, 3], [3, 2], [2, 0],
  [4, 5], [5, 7], [7, 6], [6, 4],
  [0, 4], [1, 5], [2, 6], [3, 7],
];

const OCTREE_COLOR = 0x5d7284;
const CUT_CELL_COLOR = 0x45c4b0;
const FAULT_COLOR = 0xff6b57;

function pushBoxEdges(target: number[], minMm: [number, number, number], maxMm: [number, number, number]): void {
  const [x0, y0, z0] = minMm;
  const [x1, y1, z1] = maxMm;
  const corners: [number, number, number][] = [
    [x0, y0, z0], [x1, y0, z0], [x0, y1, z0], [x1, y1, z0],
    [x0, y0, z1], [x1, y0, z1], [x0, y1, z1], [x1, y1, z1],
  ];
  for (const [a, b] of BOX_EDGES) {
    target.push(corners[a][0], corners[a][1], corners[a][2], corners[b][0], corners[b][1], corners[b][2]);
  }
}

export function classifyMeshCells(
  cells: readonly OctreeCellBox[],
  minQualityThreshold = 0.2,
  maxNonOrthoDeg = 70,
): MeshQualitySummary {
  let cutCellCount = 0;
  let sliverCount = 0;
  let nonOrthoFaultCount = 0;
  let invertedCount = 0;
  for (const cell of cells) {
    if (cell.isCutCell) cutCellCount += 1;
    if (cell.meanRatioQuality !== undefined && Number.isFinite(cell.meanRatioQuality) && cell.meanRatioQuality < minQualityThreshold) {
      sliverCount += 1;
    }
    if (cell.nonOrthogonalityDeg !== undefined && Number.isFinite(cell.nonOrthogonalityDeg) && cell.nonOrthogonalityDeg > maxNonOrthoDeg) {
      nonOrthoFaultCount += 1;
    }
    if (cell.jacobian !== undefined && Number.isFinite(cell.jacobian) && cell.jacobian <= 0) {
      invertedCount += 1;
    }
  }
  return {
    totalCells: cells.length,
    cutCellCount,
    sliverCount,
    nonOrthoFaultCount,
    invertedCount,
    renderedBoxCount: cells.length,
  };
}

export function buildMeshQualityOverlay(
  cells: readonly OctreeCellBox[],
  options: MeshQualityOverlayOptions = {},
): { group: THREE.Group; summary: MeshQualitySummary; dispose: () => void } {
  const showOctree = options.showOctree ?? true;
  const showCutCells = options.showCutCells ?? true;
  const showFaults = options.showFaults ?? true;
  const minQ = options.minQualityThreshold ?? 0.2;
  const maxNO = options.maxNonOrthoDeg ?? 70;
  const maxBoxes = Math.max(1, Math.min(20_000, options.maxBoxes ?? 12_000));

  const summary = classifyMeshCells(cells, minQ, maxNO);
  const octreeVerts: number[] = [];
  const cutVerts: number[] = [];
  const faultVerts: number[] = [];
  let drawn = 0;

  for (let i = 0; i < cells.length && drawn < maxBoxes; i++) {
    const cell = cells[i];
    if (!cell.minMm.every(Number.isFinite) || !cell.maxMm.every(Number.isFinite)) continue;
    const isFault =
      (cell.jacobian !== undefined && cell.jacobian <= 0) ||
      (cell.meanRatioQuality !== undefined && cell.meanRatioQuality < minQ) ||
      (cell.nonOrthogonalityDeg !== undefined && cell.nonOrthogonalityDeg > maxNO);
    if (isFault && showFaults) {
      pushBoxEdges(faultVerts, cell.minMm, cell.maxMm);
      drawn += 1;
    } else if (cell.isCutCell && showCutCells) {
      pushBoxEdges(cutVerts, cell.minMm, cell.maxMm);
      drawn += 1;
    } else if (showOctree) {
      pushBoxEdges(octreeVerts, cell.minMm, cell.maxMm);
      drawn += 1;
    }
  }
  summary.renderedBoxCount = drawn;

  const group = new THREE.Group();
  group.name = "spike-mesh-quality-overlay";
  group.userData.presentationOnly = true;

  const ownedGeos: THREE.BufferGeometry[] = [];
  const ownedMats: THREE.Material[] = [];

  const addLayer = (name: string, verts: number[], color: number, opacity: number) => {
    if (!verts.length) return;
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(verts, 3));
    const mat = new THREE.LineBasicMaterial({ color, transparent: opacity < 1, opacity, depthWrite: false, toneMapped: false });
    const lines = new THREE.LineSegments(geo, mat);
    lines.name = name;
    lines.userData.presentationOnly = true;
    group.add(lines);
    ownedGeos.push(geo);
    ownedMats.push(mat);
  };

  addLayer("octree-wireframe", octreeVerts, OCTREE_COLOR, 0.35);
  addLayer("dompierre-cut-cells", cutVerts, CUT_CELL_COLOR, 0.85);
  addLayer("mesh-quality-faults", faultVerts, FAULT_COLOR, 0.95);

  return {
    group,
    summary,
    dispose: () => {
      ownedGeos.forEach(g => g.dispose());
      ownedMats.forEach(m => m.dispose());
      group.clear();
    },
  };
}
