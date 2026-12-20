// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
/**
 * High-capacity InstancedMesh 3D arrow/cone glyph layer for airflow velocity,
 * current density, and Poynting vectors (up to 16,384 interactive instances;
 * LOD-thinned to 2,048 during camera orbit drag, exact restore on settle).
 */
import * as THREE from "three";

export type VectorGlyphOptions = {
  maxInstances?: number;
  orbitLodLimit?: number;
  scaleMode?: "magnitude" | "uniform" | "log";
  baseLengthMm?: number;
  opacity?: number;
  palette?: "viridis" | "plasma";
};

export type VectorGlyphSample = {
  positionMm: [number, number, number];
  vector: [number, number, number];
};

export const MAX_VECTOR_GLYPHS = 16_384;
export const DEFAULT_ORBIT_LOD_GLYPHS = 2_048;

// 5-stop perceptually uniform sRGB control stops (Viridis & Plasma).
const PALETTES: Record<"viridis" | "plasma", [number, number, number][]> = {
  viridis: [
    [0.267, 0.004, 0.329],
    [0.229, 0.322, 0.545],
    [0.127, 0.566, 0.550],
    [0.369, 0.788, 0.382],
    [0.993, 0.906, 0.144],
  ],
  plasma: [
    [0.050, 0.029, 0.527],
    [0.494, 0.011, 0.657],
    [0.798, 0.280, 0.469],
    [0.973, 0.580, 0.254],
    [0.940, 0.975, 0.131],
  ],
};

function samplePalette(t: number, palette: "viridis" | "plasma", target: THREE.Color): THREE.Color {
  const stops = PALETTES[palette];
  const clamped = Math.max(0, Math.min(1, t));
  const scaled = clamped * (stops.length - 1);
  const lo = Math.floor(scaled);
  const hi = Math.min(stops.length - 1, lo + 1);
  const f = scaled - lo;
  const r = stops[lo][0] + (stops[hi][0] - stops[lo][0]) * f;
  const g = stops[lo][1] + (stops[hi][1] - stops[lo][1]) * f;
  const b = stops[lo][2] + (stops[hi][2] - stops[lo][2]) * f;
  return target.setRGB(r, g, b, THREE.SRGBColorSpace);
}

/** Single merged arrow geometry pointing along +Y (unit height 1.0). */
function buildUnitArrowGeometry(): THREE.BufferGeometry {
  const cone = new THREE.ConeGeometry(0.16, 0.38, 10, 1);
  cone.translate(0, 0.81, 0);
  const shaft = new THREE.CylinderGeometry(0.055, 0.055, 0.62, 8, 1);
  shaft.translate(0, 0.31, 0);

  const posC = cone.getAttribute("position").array as Float32Array;
  const posS = shaft.getAttribute("position").array as Float32Array;
  const normC = cone.getAttribute("normal").array as Float32Array;
  const normS = shaft.getAttribute("normal").array as Float32Array;
  const idxC = cone.getIndex()!;
  const idxS = shaft.getIndex()!;

  const pos = new Float32Array(posC.length + posS.length);
  pos.set(posC, 0);
  pos.set(posS, posC.length);
  const norm = new Float32Array(normC.length + normS.length);
  norm.set(normC, 0);
  norm.set(normS, normC.length);

  const offset = posC.length / 3;
  const indices = new Uint32Array(idxC.count + idxS.count);
  for (let i = 0; i < idxC.count; i++) indices[i] = idxC.getX(i);
  for (let i = 0; i < idxS.count; i++) indices[idxC.count + i] = idxS.getX(i) + offset;

  cone.dispose();
  shaft.dispose();

  const merged = new THREE.BufferGeometry();
  merged.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  merged.setAttribute("normal", new THREE.BufferAttribute(norm, 3));
  merged.setIndex(new THREE.BufferAttribute(indices, 1));
  return merged;
}

export type VectorGlyphLayerHandle = {
  mesh: THREE.InstancedMesh;
  totalEligible: number;
  drawnFull: number;
  orbitLodLimit: number;
  minMagnitude: number;
  maxMagnitude: number;
  setOrbitMode: (orbiting: boolean) => void;
  dispose: () => void;
};

export function selectGlyphIndices(total: number, limit: number): number[] {
  if (total <= 0 || limit <= 0) return [];
  const count = Math.min(total, Math.trunc(limit));
  const indices: number[] = new Array(count);
  for (let i = 0; i < count; i++) indices[i] = Math.floor((i * total) / count);
  return indices;
}

export function buildVectorGlyphLayer(
  samples: readonly VectorGlyphSample[],
  options: VectorGlyphOptions = {},
): VectorGlyphLayerHandle {
  const maxInstances = Math.max(1, Math.min(MAX_VECTOR_GLYPHS, options.maxInstances ?? MAX_VECTOR_GLYPHS));
  const orbitLodLimit = Math.max(1, Math.min(maxInstances, options.orbitLodLimit ?? DEFAULT_ORBIT_LOD_GLYPHS));
  const scaleMode = options.scaleMode ?? "magnitude";
  const baseLength = Number.isFinite(options.baseLengthMm) && options.baseLengthMm! > 0 ? options.baseLengthMm! : 4;
  const palette = options.palette ?? "viridis";
  const opacity = Number.isFinite(options.opacity) ? Math.max(0.05, Math.min(1, options.opacity!)) : 0.95;

  const valid: { pos: [number, number, number]; vec: [number, number, number]; mag: number }[] = [];
  let minMag = Number.POSITIVE_INFINITY;
  let maxMag = 0;
  for (let i = 0; i < samples.length; i++) {
    const s = samples[i];
    if (!s.positionMm.every(Number.isFinite) || !s.vector.every(Number.isFinite)) continue;
    const mag = Math.hypot(s.vector[0], s.vector[1], s.vector[2]);
    if (!(mag > 0) || !Number.isFinite(mag)) continue;
    if (mag < minMag) minMag = mag;
    if (mag > maxMag) maxMag = mag;
    valid.push({ pos: s.positionMm, vec: s.vector, mag });
  }
  if (minMag === Number.POSITIVE_INFINITY) minMag = 0;

  const chosenIndices = selectGlyphIndices(valid.length, maxInstances);
  const drawnFull = chosenIndices.length;
  const geometry = buildUnitArrowGeometry();
  const material = new THREE.MeshBasicMaterial({
    transparent: opacity < 1,
    opacity,
    depthWrite: opacity >= 0.999,
    toneMapped: false,
  });

  const mesh = new THREE.InstancedMesh(geometry, material, Math.max(1, drawnFull));
  mesh.name = "spike-vector-glyph-layer";
  mesh.userData.presentationOnly = true;
  mesh.count = drawnFull;

  const up = new THREE.Vector3(0, 1, 0);
  const dir = new THREE.Vector3();
  const quat = new THREE.Quaternion();
  const scale = new THREE.Vector3();
  const pos = new THREE.Vector3();
  const mat = new THREE.Matrix4();
  const color = new THREE.Color();
  const span = maxMag > minMag ? maxMag - minMag : 1;
  const logMin = Math.log10(Math.max(minMag, 1e-12));
  const logSpan = Math.max(1e-6, Math.log10(Math.max(maxMag, 1e-12)) - logMin);

  for (let i = 0; i < drawnFull; i++) {
    const entry = valid[chosenIndices[i]];
    dir.set(entry.vec[0] / entry.mag, entry.vec[1] / entry.mag, entry.vec[2] / entry.mag);
    quat.setFromUnitVectors(up, dir);
    const t = maxMag > minMag ? (entry.mag - minMag) / span : 1;
    const lenFactor =
      scaleMode === "uniform" ? 1
      : scaleMode === "log" ? 0.35 + 0.65 * Math.max(0, Math.min(1, (Math.log10(Math.max(entry.mag, 1e-12)) - logMin) / logSpan))
      : 0.2 + 0.8 * (entry.mag / (maxMag || 1));
    const len = baseLength * lenFactor;
    pos.set(entry.pos[0], entry.pos[1], entry.pos[2]);
    scale.set(Math.max(0.2, len * 0.6), len, Math.max(0.2, len * 0.6));
    mat.compose(pos, quat, scale);
    mesh.setMatrixAt(i, mat);
    mesh.setColorAt(i, samplePalette(t, palette, color));
  }
  mesh.instanceMatrix.needsUpdate = true;
  if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
  mesh.computeBoundingSphere();

  return {
    mesh,
    totalEligible: valid.length,
    drawnFull,
    orbitLodLimit,
    minMagnitude: minMag,
    maxMagnitude: maxMag,
    setOrbitMode: (orbiting: boolean) => {
      mesh.count = orbiting ? Math.min(drawnFull, orbitLodLimit) : drawnFull;
    },
    dispose: () => {
      geometry.dispose();
      material.dispose();
    },
  };
}
