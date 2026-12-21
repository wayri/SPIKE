// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
import * as THREE from "three";
import type { ViewportBackground } from "./viewportEnvironment";

export interface HorizonGridPalette {
  background: THREE.Color;
  minor: THREE.Color;
  major: THREE.Color;
  axisX: THREE.Color;
  axisY: THREE.Color;
  minorAlpha: number;
  majorAlpha: number;
  axisAlpha: number;
}

export function horizonGridPalette(mode: ViewportBackground): HorizonGridPalette {
  if (mode === "light") {
    return {
      background: new THREE.Color("#edf2f4"),
      minor: new THREE.Color("#9ab0bc"),
      major: new THREE.Color("#56707e"),
      axisX: new THREE.Color("#c94c4c"),
      axisY: new THREE.Color("#2a8f5e"),
      minorAlpha: 0.45,
      majorAlpha: 0.68,
      axisAlpha: 0.78,
    };
  }
  if (mode === "amoled") {
    return {
      background: new THREE.Color("#000000"),
      minor: new THREE.Color("#1f303a"),
      major: new THREE.Color("#365766"),
      axisX: new THREE.Color("#e05d5d"),
      axisY: new THREE.Color("#3ed49a"),
      minorAlpha: 0.46,
      majorAlpha: 0.72,
      axisAlpha: 0.82,
    };
  }
  return {
    background: new THREE.Color("#0b141a"),
    minor: new THREE.Color("#29414f"),
    major: new THREE.Color("#4e7485"),
    axisX: new THREE.Color("#d9645f"),
    axisY: new THREE.Color("#4cc994"),
    minorAlpha: 0.46,
    majorAlpha: 0.7,
    axisAlpha: 0.78,
  };
}

export interface InfiniteHorizonGridHandle {
  mesh: THREE.Mesh<THREE.PlaneGeometry, THREE.ShaderMaterial>;
  setTheme: (mode: ViewportBackground) => void;
  update: (params: {
    targetX: number;
    targetY: number;
    z: number;
    fadeRadius: number;
    minorStep: number;
    majorStep: number;
    visible: boolean;
  }) => void;
  dispose: () => void;
}

const VERTEX_SHADER = /* glsl */ `
varying vec3 vWorldPos;
void main() {
  vec4 world = modelMatrix * vec4(position, 1.0);
  vWorldPos = world.xyz;
  gl_Position = projectionMatrix * viewMatrix * world;
}
`;

const FRAGMENT_SHADER = /* glsl */ `
varying vec3 vWorldPos;
uniform vec2 uCenter;
uniform float uMinorStep;
uniform float uMajorStep;
uniform float uFadeRadius;
uniform vec3 uMinorColor;
uniform vec3 uMajorColor;
uniform vec3 uAxisXColor;
uniform vec3 uAxisYColor;
uniform float uMinorAlpha;
uniform float uMajorAlpha;
uniform float uAxisAlpha;

float gridLine(vec2 coord, float stepSize) {
  vec2 scaled = coord / max(stepSize, 1e-4);
  vec2 grid = abs(fract(scaled - 0.5) - 0.5) / max(fwidth(scaled), vec2(1e-5));
  float line = min(grid.x, grid.y);
  return 1.0 - min(line, 1.0);
}

void main() {
  vec2 p = vWorldPos.xy;
  float minor = gridLine(p, uMinorStep);
  float major = gridLine(p, uMajorStep);

  // Axis hairlines along world X (y=0) and Y (x=0)
  vec2 fw = max(fwidth(p), vec2(1e-5));
  float axisX = 1.0 - min(abs(p.y) / (fw.y * 1.4), 1.0);
  float axisY = 1.0 - min(abs(p.x) / (fw.x * 1.4), 1.0);

  // Smooth exponential + radial fade so no square edge is ever visible
  float dist = length(p - uCenter);
  float radial = clamp(1.0 - smoothstep(uFadeRadius * 0.22, uFadeRadius * 0.92, dist), 0.0, 1.0);
  float horizon = exp(-pow(dist / max(uFadeRadius * 0.58, 1.0), 2.15));
  float fade = radial * mix(0.35, 1.0, horizon);

  vec3 color = uMinorColor;
  float alpha = minor * uMinorAlpha;

  if (major > 0.001) {
    float ma = major * uMajorAlpha;
    color = mix(color, uMajorColor, major);
    alpha = max(alpha, ma);
  }
  if (axisX > 0.001) {
    color = mix(color, uAxisXColor, axisX);
    alpha = max(alpha, axisX * uAxisAlpha);
  }
  if (axisY > 0.001) {
    color = mix(color, uAxisYColor, axisY);
    alpha = max(alpha, axisY * uAxisAlpha);
  }

  alpha *= fade;
  if (alpha < 0.004) discard;
  gl_FragColor = vec4(color, alpha);
  #include <colorspace_fragment>
}
`;

/**
 * Display-only infinite horizon ground grid (Z-up PCB world plane).
 * Recentered smoothly on the camera target each frame with screen-space
 * anti-aliased minor/major lines and radial horizon fade so no square border
 * is ever visible at any zoom or pan distance.
 */
export function createInfiniteHorizonGrid(initialMode: ViewportBackground): InfiniteHorizonGridHandle {
  const palette = horizonGridPalette(initialMode);
  const geometry = new THREE.PlaneGeometry(1, 1, 1, 1);
  const material = new THREE.ShaderMaterial({
    vertexShader: VERTEX_SHADER,
    fragmentShader: FRAGMENT_SHADER,
    transparent: true,
    depthWrite: false,
    toneMapped: false,
    side: THREE.DoubleSide,
    polygonOffset: true,
    polygonOffsetFactor: 1,
    polygonOffsetUnits: 1,
    uniforms: {
      uCenter: { value: new THREE.Vector2(0, 0) },
      uMinorStep: { value: 5.0 },
      uMajorStep: { value: 25.0 },
      uFadeRadius: { value: 450.0 },
      uMinorColor: { value: palette.minor.clone() },
      uMajorColor: { value: palette.major.clone() },
      uAxisXColor: { value: palette.axisX.clone() },
      uAxisYColor: { value: palette.axisY.clone() },
      uMinorAlpha: { value: palette.minorAlpha },
      uMajorAlpha: { value: palette.majorAlpha },
      uAxisAlpha: { value: palette.axisAlpha },
    },
  });
  const mesh = new THREE.Mesh(geometry, material);
  mesh.name = "spike-infinite-horizon-grid";
  mesh.renderOrder = -12;
  mesh.frustumCulled = false;
  mesh.raycast = () => undefined;

  return {
    mesh,
    setTheme(mode: ViewportBackground) {
      const next = horizonGridPalette(mode);
      material.uniforms.uMinorColor.value.copy(next.minor);
      material.uniforms.uMajorColor.value.copy(next.major);
      material.uniforms.uAxisXColor.value.copy(next.axisX);
      material.uniforms.uAxisYColor.value.copy(next.axisY);
      material.uniforms.uMinorAlpha.value = next.minorAlpha;
      material.uniforms.uMajorAlpha.value = next.majorAlpha;
      material.uniforms.uAxisAlpha.value = next.axisAlpha;
    },
    update({ targetX, targetY, z, fadeRadius, minorStep, majorStep, visible }) {
      mesh.visible = visible;
      if (!visible) return;
      const span = Math.max(fadeRadius * 2.4, 240);
      mesh.position.set(targetX, targetY, z);
      mesh.scale.set(span, span, 1);
      material.uniforms.uCenter.value.set(targetX, targetY);
      material.uniforms.uFadeRadius.value = Math.max(fadeRadius, 80);
      material.uniforms.uMinorStep.value = Math.max(minorStep, 0.25);
      material.uniforms.uMajorStep.value = Math.max(majorStep, minorStep * 5);
    },
    dispose() {
      geometry.dispose();
      material.dispose();
    },
  };
}
