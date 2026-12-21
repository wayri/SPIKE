// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
import { approveNativeBundledExample, isDesktopShell, listNativeBundledExamples, type NativeBundledExample } from "./workerBridge";

export type BundledExampleMeta = {
  id: string;
  fileName: string;
  title: string;
  domain: "Thermal" | "Multi-board" | "PI / Thermal" | "EM / RF" | "EM / Optycal";
  summary: string;
  sizeBytes?: number;
  resolvedPath?: string | null;
};

/**
 * Canonical catalog of the 6 public `.spike` v3 packages shipped under
 * `examples/packages/`. Runtime resolution uses Tauri `list_bundled_examples`
 * on desktop so paths stay inside the verified resource directory.
 */
export const BUNDLED_EXAMPLES: readonly BundledExampleMeta[] = [
  {
    id: "esp32-airflow-thermal",
    fileName: "esp32_airflow_thermal.spike",
    title: "ESP32 Airflow & Thermal",
    domain: "Thermal",
    summary: "Public ESP32 KiCad board (111 nets, 150 parts, 2,603 tracks) with natural/forced convection regimes and 1D Fourier oracle.",
    sizeBytes: 1581438,
  },
  {
    id: "mezzanine-power-si",
    fileName: "mezzanine_power_si.spike",
    title: "Mezzanine Power & SI",
    domain: "Multi-board",
    summary: "Two-board Power Carrier ↔ Compute Daughterboard (10-pin mezzanine J1↔J2, normalized +5V/+3V3/GND + SPI).",
    sizeBytes: 57088,
  },
  {
    id: "harness-power-si",
    fileName: "harness_power_si.spike",
    title: "Harness Power & SI",
    domain: "Multi-board",
    summary: "Battery PSU ↔ Controller Board connected by a 6-pin 22 AWG / 250 mm harness (VBAT, GND, CAN, UART).",
    sizeBytes: 36480,
  },
  {
    id: "usb-pd-buck-thermal-pi",
    fileName: "usb_pd_buck_thermal_pi.spike",
    title: "USB-PD Buck Thermal & PI",
    domain: "PI / Thermal",
    summary: "USB-PD buck board starter package combining DC power integrity and board thermal setup.",
    sizeBytes: 10783,
  },
  {
    id: "balanis-245ghz-inset-patch",
    fileName: "balanis_245ghz_inset_patch.spike",
    title: "2.45 GHz Inset Patch Antenna",
    domain: "EM / RF",
    summary: "Balanis 2.45 GHz inset-fed patch antenna package with retained S11, radiation pattern, and near-field figure.",
    sizeBytes: 139690,
  },
  {
    id: "patch-on-mast-interference",
    fileName: "patch_on_mast_structural_interference.spike",
    title: "Patch on Mast Structural Scattering",
    domain: "EM / Optycal",
    summary: "Patch antenna with mast structure prepared for EMerge + Optycal PEC structural interference.",
    sizeBytes: 229163,
  },
] as const;

export type ApprovedBundledExample = NativeBundledExample;

export function formatExampleSize(bytes?: number): string {
  if (!bytes || !Number.isFinite(bytes)) return "";
  return bytes >= 1024 * 1024 ? `${(bytes / (1024 * 1024)).toFixed(2)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

export async function listBundledExamples(): Promise<BundledExampleMeta[]> {
  if (!isDesktopShell()) return [...BUNDLED_EXAMPLES];
  try {
    const discovered = await listNativeBundledExamples();
    if (!Array.isArray(discovered) || !discovered.length) return [...BUNDLED_EXAMPLES];
    const byName = new Map(discovered.map(item => [item.fileName, item]));
    return BUNDLED_EXAMPLES.map(entry => {
      const hit = byName.get(entry.fileName);
      return hit ? { ...entry, sizeBytes: hit.sizeBytes, resolvedPath: hit.path } : entry;
    });
  } catch {
    return [...BUNDLED_EXAMPLES];
  }
}

export async function approveBundledExample(fileName: string): Promise<ApprovedBundledExample> {
  return approveNativeBundledExample(fileName);
}
