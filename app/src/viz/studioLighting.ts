// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
/**
 * Switchable studio PBR lighting presets for SPIKE 3D WebGL viewports.
 * Cleanly owns and disposes its lights and PMREM environment texture.
 */
import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";

export type StudioLightingPresetId = "graphite-studio" | "bright-lab" | "inspection-flat";

export type StudioLightingPreset = {
  id: StudioLightingPresetId;
  label: string;
  backgroundHex: number;
  exposure: number;
  envIntensity: number;
  keyIntensity: number;
  fillIntensity: number;
  rimIntensity: number;
  hemiSkyHex: number;
  hemiGroundHex: number;
  hemiIntensity: number;
};

export const STUDIO_LIGHTING_PRESETS: Record<StudioLightingPresetId, StudioLightingPreset> = {
  "graphite-studio": {
    id: "graphite-studio",
    label: "Graphite Studio",
    backgroundHex: 0x151a20,
    exposure: 1.05,
    envIntensity: 0.82,
    keyIntensity: 2.1,
    fillIntensity: 0.8,
    rimIntensity: 0.95,
    hemiSkyHex: 0xdce8f4,
    hemiGroundHex: 0x1c242c,
    hemiIntensity: 0.45,
  },
  "bright-lab": {
    id: "bright-lab",
    label: "Bright Lab",
    backgroundHex: 0xe9eef3,
    exposure: 1.0,
    envIntensity: 0.92,
    keyIntensity: 2.2,
    fillIntensity: 1.1,
    rimIntensity: 0.65,
    hemiSkyHex: 0xffffff,
    hemiGroundHex: 0xc2ccd6,
    hemiIntensity: 0.62,
  },
  "inspection-flat": {
    id: "inspection-flat",
    label: "Inspection Flat",
    backgroundHex: 0x1a222a,
    exposure: 1.0,
    envIntensity: 0.65,
    keyIntensity: 1.0,
    fillIntensity: 1.0,
    rimIntensity: 0.45,
    hemiSkyHex: 0xf4f7fa,
    hemiGroundHex: 0x9aa8b6,
    hemiIntensity: 1.1,
  },
};

export type StudioLightingRig = {
  preset: StudioLightingPresetId;
  group: THREE.Group;
  keyLight: THREE.DirectionalLight;
  fillLight: THREE.DirectionalLight;
  rimLight: THREE.DirectionalLight;
  hemiLight: THREE.HemisphereLight;
  applyPreset: (id: StudioLightingPresetId) => void;
  dispose: () => void;
};

export function createStudioLightingRig(
  renderer: THREE.WebGLRenderer,
  scene: THREE.Scene,
  initialPreset: StudioLightingPresetId = "graphite-studio",
): StudioLightingRig {
  const environment = new RoomEnvironment();
  const pmrem = new THREE.PMREMGenerator(renderer);
  const envTarget = pmrem.fromScene(environment, 0.04);
  environment.dispose();
  pmrem.dispose();

  const group = new THREE.Group();
  group.name = "spike-studio-lighting-rig";

  const hemiLight = new THREE.HemisphereLight(0xdce8f4, 0x1c242c, 0.45);
  const keyLight = new THREE.DirectionalLight(0xffffff, 2.1);
  keyLight.position.set(140, -120, 220);
  keyLight.castShadow = true;
  keyLight.shadow.bias = -0.0005;
  keyLight.shadow.normalBias = 0.04;

  const fillLight = new THREE.DirectionalLight(0xdce9f8, 0.8);
  fillLight.position.set(-160, 120, 110);

  const rimLight = new THREE.DirectionalLight(0x9ee6da, 0.95);
  rimLight.position.set(-110, -170, 90);

  group.add(hemiLight, keyLight, fillLight, rimLight);
  scene.add(group);

  let current: StudioLightingPresetId = initialPreset;
  const applyPreset = (id: StudioLightingPresetId) => {
    const p = STUDIO_LIGHTING_PRESETS[id] ?? STUDIO_LIGHTING_PRESETS["graphite-studio"];
    current = p.id;
    scene.background = new THREE.Color(p.backgroundHex);
    scene.environment = envTarget.texture;
    scene.environmentIntensity = p.envIntensity;
    renderer.toneMapping = THREE.NeutralToneMapping;
    renderer.toneMappingExposure = p.exposure;
    hemiLight.color.setHex(p.hemiSkyHex);
    hemiLight.groundColor.setHex(p.hemiGroundHex);
    hemiLight.intensity = p.hemiIntensity;
    keyLight.intensity = p.keyIntensity;
    fillLight.intensity = p.fillIntensity;
    rimLight.intensity = p.rimIntensity;
    renderer.shadowMap.needsUpdate = true;
  };
  applyPreset(initialPreset);

  return {
    get preset() { return current; },
    group,
    keyLight,
    fillLight,
    rimLight,
    hemiLight,
    applyPreset,
    dispose: () => {
      scene.remove(group);
      if (scene.environment === envTarget.texture) scene.environment = null;
      envTarget.dispose();
    },
  };
}
