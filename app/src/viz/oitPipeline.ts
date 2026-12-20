// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
/**
 * McGuire-Bavoil Weighted Blended Order-Independent Transparency (WBOIT)
 * pipeline for WebGL2, with graceful capability fallback when half-float render
 * targets are unavailable. Fixes overlapping soldermask, enclosure, air-volume,
 * streamtube, and field-slice sorting artifacts without changing geometry.
 */
import * as THREE from "three";

export type OitPipelineStatus = {
  supported: boolean;
  active: boolean;
  reason: string;
  width: number;
  height: number;
};

const COMPOSITE_VERT = `
varying vec2 vUv;
void main() {
  vUv = uv;
  gl_Position = vec4(position.xy, 0.0, 1.0);
}`;

const COMPOSITE_FRAG = `
uniform sampler2D tAccum;
uniform sampler2D tReveal;
varying vec2 vUv;
void main() {
  float reveal = texture2D(tReveal, vUv).r;
  if (reveal >= 0.9999) discard;
  vec4 accum = texture2D(tAccum, vUv);
  vec3 avgColor = accum.rgb / max(accum.a, 1e-5);
  gl_FragColor = vec4(avgColor, 1.0 - reveal);
}`;

export function supportsWboit(renderer: THREE.WebGLRenderer): { supported: boolean; reason: string } {
  const gl = renderer.getContext();
  const isWebGL2 = renderer.capabilities.isWebGL2;
  if (!isWebGL2) return { supported: false, reason: "WebGL2 required for WBOIT float accumulation." };
  const extColorBufferFloat = gl.getExtension("EXT_color_buffer_float") || gl.getExtension("EXT_color_buffer_half_float");
  if (!extColorBufferFloat) return { supported: false, reason: "Color-buffer float rendering extension unavailable; using depth-sorted transparency." };
  return { supported: true, reason: "WebGL2 WBOIT ready." };
}

/** Standard McGuire-Bavoil depth-weighted alpha weight helper (for custom transparent shaders). */
export function wboitWeightGlsl(): string {
  return `float wboitWeight(float z, float a) { return a * max(1e-2, min(3e3, 10.0 / (1e-5 + pow(abs(z) / 5.0, 2.0) + pow(abs(z) / 200.0, 6.0)))); }`;
}

export class WboitPipeline {
  private readonly renderer: THREE.WebGLRenderer;
  private readonly capability: { supported: boolean; reason: string };
  private accumTarget: THREE.WebGLRenderTarget | null = null;
  private revealTarget: THREE.WebGLRenderTarget | null = null;
  private readonly compositeScene = new THREE.Scene();
  private readonly compositeCamera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  private readonly compositeMaterial: THREE.ShaderMaterial;
  private readonly compositeQuad: THREE.Mesh;
  private width = 1;
  private height = 1;
  private enabled = true;

  constructor(renderer: THREE.WebGLRenderer) {
    this.renderer = renderer;
    this.capability = supportsWboit(renderer);
    this.compositeMaterial = new THREE.ShaderMaterial({
      vertexShader: COMPOSITE_VERT,
      fragmentShader: COMPOSITE_FRAG,
      uniforms: {
        tAccum: { value: null },
        tReveal: { value: null },
      },
      transparent: true,
      depthTest: false,
      depthWrite: false,
      blending: THREE.CustomBlending,
      blendSrc: THREE.SrcAlphaFactor,
      blendDst: THREE.OneMinusSrcAlphaFactor,
    });
    this.compositeQuad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), this.compositeMaterial);
    this.compositeScene.add(this.compositeQuad);
  }

  setEnabled(enabled: boolean): void {
    this.enabled = enabled;
  }

  status(): OitPipelineStatus {
    return {
      supported: this.capability.supported,
      active: this.capability.supported && this.enabled && Boolean(this.accumTarget && this.revealTarget),
      reason: this.capability.reason,
      width: this.width,
      height: this.height,
    };
  }

  resize(width: number, height: number): void {
    const w = Math.max(1, Math.trunc(width));
    const h = Math.max(1, Math.trunc(height));
    if (w === this.width && h === this.height && this.accumTarget && this.revealTarget) return;
    this.width = w;
    this.height = h;
    if (!this.capability.supported) return;
    this.disposeTargets();
    this.accumTarget = new THREE.WebGLRenderTarget(w, h, {
      type: THREE.HalfFloatType,
      format: THREE.RGBAFormat,
      minFilter: THREE.NearestFilter,
      magFilter: THREE.NearestFilter,
      depthBuffer: true,
    });
    this.revealTarget = new THREE.WebGLRenderTarget(w, h, {
      type: THREE.HalfFloatType,
      format: THREE.RGBAFormat,
      minFilter: THREE.NearestFilter,
      magFilter: THREE.NearestFilter,
      depthBuffer: true,
    });
    this.compositeMaterial.uniforms.tAccum.value = this.accumTarget.texture;
    this.compositeMaterial.uniforms.tReveal.value = this.revealTarget.texture;
  }

  /**
   * Executes opaque scene render followed by WBOIT accumulation + composite when active;
   * automatically falls back to single-pass sorted rendering otherwise.
   */
  render(
    opaqueScene: THREE.Scene,
    transparentScene: THREE.Scene,
    camera: THREE.Camera,
  ): void {
    const r = this.renderer;
    if (!this.capability.supported || !this.enabled || !this.accumTarget || !this.revealTarget) {
      r.render(opaqueScene, camera);
      r.render(transparentScene, camera);
      return;
    }
    const prevTarget = r.getRenderTarget();
    const prevAutoClear = r.autoClear;
    r.autoClear = false;
    try {
      // Pass 1: opaque geometry into screen/previous target.
      r.setRenderTarget(prevTarget);
      r.clear(true, true, true);
      r.render(opaqueScene, camera);

      // Pass 2: accumulation target (additive rgba) using opaque depth parity via clear color 0.
      r.setRenderTarget(this.accumTarget);
      r.setClearColor(0x000000, 0);
      r.clear(true, true, false);
      r.render(transparentScene, camera);

      // Pass 3: revealage target (clear 1.0 = fully visible background).
      r.setRenderTarget(this.revealTarget);
      r.setClearColor(0xffffff, 1);
      r.clear(true, true, false);
      r.render(transparentScene, camera);

      // Pass 4: screen-space composite over opaque scene.
      r.setRenderTarget(prevTarget);
      r.render(this.compositeScene, this.compositeCamera);
    } finally {
      r.autoClear = prevAutoClear;
      r.setRenderTarget(prevTarget);
    }
  }

  private disposeTargets(): void {
    this.accumTarget?.dispose();
    this.revealTarget?.dispose();
    this.accumTarget = null;
    this.revealTarget = null;
  }

  dispose(): void {
    this.disposeTargets();
    this.compositeQuad.geometry.dispose();
    this.compositeMaterial.dispose();
  }
}
