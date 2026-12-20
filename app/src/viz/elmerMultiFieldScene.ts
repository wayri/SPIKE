// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
/**
 * Live Elmer FEM multi-field 3D scene builder (strictly honest admission):
 * supports scalar Temperature (°C) and Potential (V) plus 3D vector
 * Displacement (m, with optional warp deformation + arrow glyphs) and
 * Magnetic Vector Potential AV (T·m, magnitude scalar + arrow glyphs).
 * Never fabricates missing nodal values or claims unverified validation.
 */
import * as THREE from "three";
import {
  normalizeScalarValue,
  sampleColormapRgb,
  type ColorClampMode,
  type ColorIntervalMode,
  type ColorScaleMode,
  type ColormapId,
} from "./scientificColormaps";
import { buildVectorGlyphLayer, type VectorGlyphLayerHandle, type VectorGlyphSample } from "./vectorGlyphLayer";

export type ElmerFieldKind = "temperature" | "potential" | "displacement" | "magnetic_vector";

export type ElmerMultiFieldPayload = {
  id?: string;
  label?: string;
  modelStatus?: string;
  units?: "mm" | "m";
  vertices: readonly [number, number, number][];
  triangles?: readonly [number, number, number][];
  tets?: readonly [number, number, number, number][];
  temperature_c?: readonly number[];
  potential_v?: readonly number[];
  displacement_m?: readonly [number, number, number][];
  magnetic_av_t_m?: readonly [number, number, number][];
};

export type ElmerMultiFieldData = {
  id: string;
  label: string;
  modelStatus: string;
  verticesMm: [number, number, number][];
  triangles: [number, number, number][];
  temperatureC?: number[];
  potentialV?: number[];
  displacementM?: [number, number, number][];
  magneticAvTm?: [number, number, number][];
  availableFields: ElmerFieldKind[];
  boundsMm: { min: [number, number, number]; max: [number, number, number] };
};

export type ElmerSceneOptions = {
  field: ElmerFieldKind;
  warpScale?: number;
  colormap?: ColormapId;
  scaleMode?: ColorScaleMode;
  intervalMode?: ColorIntervalMode;
  clampMode?: ColorClampMode;
  customMin?: number;
  customMax?: number;
  showVectors?: boolean;
  showEdges?: boolean;
  showVertices?: boolean;
  faceted?: boolean;
};

export type ElmerScaleInfo = {
  field: ElmerFieldKind;
  label: string;
  subtitle: string;
  unit: string;
  min: number;
  max: number;
  modelStatus: string;
  glyphCount: number;
};

export type ElmerSceneHandle = {
  group: THREE.Group;
  scale: ElmerScaleInfo;
  boundsMm: { min: [number, number, number]; max: [number, number, number] };
  dispose: () => void;
};

const isVec3 = (v: unknown): v is [number, number, number] =>
  Array.isArray(v) && v.length === 3 && v.every(x => typeof x === "number" && Number.isFinite(x));

const isFiniteArr = (v: unknown, len: number): v is number[] =>
  Array.isArray(v) && v.length === len && v.every(x => typeof x === "number" && Number.isFinite(x));

const isVec3Arr = (v: unknown, len: number): v is [number, number, number][] =>
  Array.isArray(v) && v.length === len && v.every(isVec3);

function extractTetBoundaryTriangles(tets: readonly [number, number, number, number][]): [number, number, number][] {
  const faces = new Map<string, { tri: [number, number, number]; count: number }>();
  for (const [a, b, c, d] of tets) {
    const candidates: [number, number, number][] = [
      [a, c, b], [a, b, d], [a, d, c], [b, c, d],
    ];
    for (const tri of candidates) {
      const key = [...tri].sort((x, y) => x - y).join(":");
      const prev = faces.get(key);
      if (prev) prev.count += 1;
      else faces.set(key, { tri, count: 1 });
    }
  }
  const out: [number, number, number][] = [];
  for (const entry of faces.values()) {
    if (entry.count === 1) out.push(entry.tri);
  }
  return out;
}

export function admitElmerMultiField(
  payload: unknown,
): { ok: true; data: ElmerMultiFieldData } | { ok: false; reason: string } {
  if (!payload || typeof payload !== "object") {
    return { ok: false, reason: "Elmer multi-field payload is absent." };
  }
  const raw = payload as Partial<ElmerMultiFieldPayload>;
  if (!Array.isArray(raw.vertices) || raw.vertices.length < 3 || !raw.vertices.every(isVec3)) {
    return { ok: false, reason: "Elmer mesh vertices are missing or contain non-finite coordinates." };
  }
  const nVerts = raw.vertices.length;
  const scaleToMm = raw.units === "m" ? 1000 : 1;
  const verticesMm: [number, number, number][] = raw.vertices.map(([x, y, z]) => [x * scaleToMm, y * scaleToMm, z * scaleToMm]);

  let triangles: [number, number, number][] = [];
  if (Array.isArray(raw.triangles) && raw.triangles.length > 0) {
    for (const t of raw.triangles) {
      if (!Array.isArray(t) || t.length !== 3 || !t.every(i => Number.isInteger(i) && i >= 0 && i < nVerts)) {
        return { ok: false, reason: "Elmer surface triangle index is out of range." };
      }
      triangles.push([t[0], t[1], t[2]]);
    }
  } else if (Array.isArray(raw.tets) && raw.tets.length > 0) {
    for (const tet of raw.tets) {
      if (!Array.isArray(tet) || tet.length !== 4 || !tet.every(i => Number.isInteger(i) && i >= 0 && i < nVerts)) {
        return { ok: false, reason: "Elmer tetrahedron vertex index is out of range." };
      }
    }
    triangles = extractTetBoundaryTriangles(raw.tets);
  }
  if (!triangles.length) {
    return { ok: false, reason: "Elmer payload provides no valid surface triangles or tetrahedra." };
  }

  const availableFields: ElmerFieldKind[] = [];
  const temperatureC = isFiniteArr(raw.temperature_c, nVerts) ? [...raw.temperature_c] : undefined;
  if (temperatureC) availableFields.push("temperature");
  const potentialV = isFiniteArr(raw.potential_v, nVerts) ? [...raw.potential_v] : undefined;
  if (potentialV) availableFields.push("potential");
  const displacementM = isVec3Arr(raw.displacement_m, nVerts) ? raw.displacement_m.map(v => [...v] as [number, number, number]) : undefined;
  if (displacementM) availableFields.push("displacement");
  const magneticAvTm = isVec3Arr(raw.magnetic_av_t_m, nVerts) ? raw.magnetic_av_t_m.map(v => [...v] as [number, number, number]) : undefined;
  if (magneticAvTm) availableFields.push("magnetic_vector");

  if (!availableFields.length) {
    return { ok: false, reason: "Elmer payload contains no complete nodal scalar or vector field matching vertex count." };
  }

  const min: [number, number, number] = [Infinity, Infinity, Infinity];
  const max: [number, number, number] = [-Infinity, -Infinity, -Infinity];
  for (const [x, y, z] of verticesMm) {
    if (x < min[0]) min[0] = x;
    if (y < min[1]) min[1] = y;
    if (z < min[2]) min[2] = z;
    if (x > max[0]) max[0] = x;
    if (y > max[1]) max[1] = y;
    if (z > max[2]) max[2] = z;
  }

  return {
    ok: true,
    data: {
      id: typeof raw.id === "string" && raw.id.trim() ? raw.id.trim() : "elmer-result",
      label: typeof raw.label === "string" && raw.label.trim() ? raw.label.trim() : "Elmer FEM Result",
      modelStatus: typeof raw.modelStatus === "string" && raw.modelStatus.trim() ? raw.modelStatus.trim() : "Unvalidated",
      verticesMm,
      triangles,
      temperatureC,
      potentialV,
      displacementM,
      magneticAvTm,
      availableFields,
      boundsMm: { min, max },
    },
  };
}

function fieldValuesAndMeta(
  data: ElmerMultiFieldData,
  kind: ElmerFieldKind,
  warpScale: number,
): { scalars: number[]; vectors?: [number, number, number][]; label: string; subtitle: string; unit: string } {
  const effectiveKind = data.availableFields.includes(kind) ? kind : data.availableFields[0];
  if (effectiveKind === "temperature" && data.temperatureC) {
    return { scalars: data.temperatureC, label: "Temperature", subtitle: "Nodal scalar", unit: "°C" };
  }
  if (effectiveKind === "potential" && data.potentialV) {
    return { scalars: data.potentialV, label: "Potential", subtitle: "Electric scalar", unit: "V" };
  }
  if (effectiveKind === "displacement" && data.displacementM) {
    return {
      scalars: data.displacementM.map(([x, y, z]) => Math.hypot(x, y, z)),
      vectors: data.displacementM,
      label: "Displacement",
      subtitle: warpScale > 0 ? `|u| · warp ×${warpScale}` : "|u| · undeformed",
      unit: "m",
    };
  }
  const av = data.magneticAvTm ?? [];
  return {
    scalars: av.map(([x, y, z]) => Math.hypot(x, y, z)),
    vectors: av,
    label: "Magnetic Vector A",
    subtitle: "|A| vector potential",
    unit: "T·m",
  };
}

export function buildElmerMultiFieldScene(
  data: ElmerMultiFieldData,
  options: ElmerSceneOptions,
): ElmerSceneHandle {
  const colormap = options.colormap ?? "turbo";
  const scaleMode = options.scaleMode ?? "linear";
  const clampMode = options.clampMode ?? "saturate";
  const warpScale = typeof options.warpScale === "number" && Number.isFinite(options.warpScale)
    ? Math.max(0, Math.min(1e6, options.warpScale))
    : 0;
  const activeField = data.availableFields.includes(options.field) ? options.field : data.availableFields[0];
  const { scalars, vectors, label, subtitle, unit } = fieldValuesAndMeta(data, activeField, warpScale);

  let dataMin = Infinity;
  let dataMax = -Infinity;
  for (const s of scalars) {
    if (s < dataMin) dataMin = s;
    if (s > dataMax) dataMax = s;
  }
  if (!Number.isFinite(dataMin) || !Number.isFinite(dataMax)) {
    dataMin = 0;
    dataMax = 1;
  }
  const effMin = typeof options.customMin === "number" && Number.isFinite(options.customMin) ? options.customMin : dataMin;
  const effMax = typeof options.customMax === "number" && Number.isFinite(options.customMax) && options.customMax > effMin ? options.customMax : (dataMax > effMin ? dataMax : effMin + 1);

  const applyWarp = activeField === "displacement" && warpScale > 0 && Boolean(data.displacementM);
  const deformedVerts: [number, number, number][] = data.verticesMm.map((v, i) => {
    if (!applyWarp || !data.displacementM) return v;
    const u = data.displacementM[i];
    // displacement is in m, scene coords are mm -> multiply by 1000 * warpScale
    return [v[0] + u[0] * 1000 * warpScale, v[1] + u[1] * 1000 * warpScale, v[2] + u[2] * 1000 * warpScale];
  });

  const positions = new Float32Array(data.triangles.length * 9);
  const colors = new Float32Array(data.triangles.length * 9);
  for (let ti = 0; ti < data.triangles.length; ti += 1) {
    const tri = data.triangles[ti];
    for (let k = 0; k < 3; k += 1) {
      const vi = tri[k];
      const base = ti * 9 + k * 3;
      const pt = deformedVerts[vi];
      positions[base] = pt[0];
      positions[base + 1] = pt[1];
      positions[base + 2] = pt[2];
      const norm = normalizeScalarValue(scalars[vi] ?? effMin, effMin, effMax, scaleMode, clampMode);
      if (norm === null) {
        colors[base] = 0.25;
        colors[base + 1] = 0.28;
        colors[base + 2] = 0.32;
      } else {
        const [r, g, b] = sampleColormapRgb(norm, colormap);
        colors[base] = r / 255;
        colors[base + 1] = g / 255;
        colors[base + 2] = b / 255;
      }
    }
  }

  const group = new THREE.Group();
  group.name = `spike-elmer-field:${data.id}:${activeField}`;

  const geom = new THREE.BufferGeometry();
  geom.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  geom.setAttribute("color", new THREE.BufferAttribute(colors, 3));
  geom.computeVertexNormals();

  const surfaceMat = new THREE.MeshStandardMaterial({
    vertexColors: true,
    side: THREE.DoubleSide,
    roughness: 0.55,
    metalness: 0.08,
    flatShading: Boolean(options.faceted),
  });
  const surfaceMesh = new THREE.Mesh(geom, surfaceMat);
  surfaceMesh.name = "elmer-surface-mesh";
  group.add(surfaceMesh);

  const edgeGeom = new THREE.EdgesGeometry(geom, 1);
  const edgeMat = new THREE.LineBasicMaterial({ color: 0xb7c6f5, transparent: true, opacity: 0.42 });
  const edges = new THREE.LineSegments(edgeGeom, edgeMat);
  edges.userData = { spikeLayerRole: "element-edge" };
  edges.visible = Boolean(options.showEdges);
  group.add(edges);

  const vertFlat = new Float32Array(deformedVerts.length * 3);
  for (let i = 0; i < deformedVerts.length; i += 1) {
    vertFlat[i * 3] = deformedVerts[i][0];
    vertFlat[i * 3 + 1] = deformedVerts[i][1];
    vertFlat[i * 3 + 2] = deformedVerts[i][2];
  }
  const vertGeom = new THREE.BufferGeometry();
  vertGeom.setAttribute("position", new THREE.BufferAttribute(vertFlat, 3));
  const vertMat = new THREE.PointsMaterial({ color: 0xe6eef8, size: 1.8, sizeAttenuation: false });
  const vertPoints = new THREE.Points(vertGeom, vertMat);
  vertPoints.userData = { spikeLayerRole: "cad-vertex-marker" };
  vertPoints.visible = Boolean(options.showVertices);
  group.add(vertPoints);

  let glyphHandle: VectorGlyphLayerHandle | null = null;
  if (vectors && options.showVectors !== false) {
    const samples: VectorGlyphSample[] = deformedVerts.map((pt, idx) => ({
      positionMm: pt,
      vector: vectors[idx],
    }));
    glyphHandle = buildVectorGlyphLayer(samples, {
      palette: activeField === "magnetic_vector" ? "plasma" : "viridis",
      scaleMode: "magnitude",
    });
    group.add(glyphHandle.mesh);
  }

  return {
    group,
    boundsMm: data.boundsMm,
    scale: {
      field: activeField,
      label,
      subtitle,
      unit,
      min: effMin,
      max: effMax,
      modelStatus: data.modelStatus,
      glyphCount: glyphHandle ? glyphHandle.mesh.count : 0,
    },
    dispose: () => {
      geom.dispose();
      surfaceMat.dispose();
      edgeGeom.dispose();
      edgeMat.dispose();
      vertGeom.dispose();
      vertMat.dispose();
      glyphHandle?.dispose();
    },
  };
}
