// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
/**
 * Clean-room perceptually uniform scientific colormaps, value-scale
 * transforms (Linear / Log / Symlog), interval modes (Continuous / Filled
 * iso-values / Iso-values), range modes (Default / Custom / Per step),
 * out-of-range clamp modes (Saturate / Threshold), and scientific ×10^k tick
 * formatting for SPIKE post-processing colorbars and WebGL field overlays.
 */

export type ColormapId = "turbo" | "viridis" | "inferno" | "coolwarm" | "rainbow";
export type ColorIntervalMode = "continuous" | "filled_iso" | "iso_lines";
export type ColorScaleMode = "linear" | "log" | "symlog";
export type ColorRangeMode = "default" | "custom" | "per_step";
export type ColorClampMode = "saturate" | "threshold";

export type ColormapSpec = {
  id: ColormapId;
  label: string;
  perceptual: boolean;
  stops: readonly [number, number, number][];
};

export const COLORMAP_SPECS: Readonly<Record<ColormapId, ColormapSpec>> = {
  turbo: {
    id: "turbo",
    label: "Turbo",
    perceptual: true,
    stops: [
      [48, 18, 59],
      [62, 108, 224],
      [27, 200, 179],
      [164, 232, 62],
      [249, 152, 42],
      [122, 4, 3],
    ],
  },
  viridis: {
    id: "viridis",
    label: "Viridis",
    perceptual: true,
    stops: [
      [68, 1, 84],
      [59, 82, 139],
      [33, 145, 140],
      [94, 201, 98],
      [253, 231, 37],
    ],
  },
  inferno: {
    id: "inferno",
    label: "Inferno",
    perceptual: true,
    stops: [
      [0, 0, 4],
      [87, 16, 110],
      [188, 55, 84],
      [249, 142, 9],
      [252, 255, 164],
    ],
  },
  coolwarm: {
    id: "coolwarm",
    label: "Coolwarm",
    perceptual: true,
    stops: [
      [59, 76, 192],
      [141, 176, 254],
      [221, 221, 221],
      [244, 154, 123],
      [180, 4, 38],
    ],
  },
  rainbow: {
    id: "rainbow",
    label: "Rainbow (classic)",
    perceptual: false,
    stops: [
      [50, 75, 220],
      [24, 190, 210],
      [65, 210, 75],
      [245, 210, 45],
      [220, 45, 45],
    ],
  },
};

export const COLORMAP_ORDER: readonly ColormapId[] = [
  "turbo",
  "viridis",
  "inferno",
  "coolwarm",
  "rainbow",
];

export function sampleColormapRgb(t: number, id: ColormapId): [number, number, number] {
  const stops = COLORMAP_SPECS[id].stops;
  const clamped = Number.isFinite(t) ? Math.max(0, Math.min(1, t)) : 0;
  const scaled = clamped * (stops.length - 1);
  const low = Math.floor(scaled);
  const high = Math.min(stops.length - 1, low + 1);
  const f = scaled - low;
  return [
    Math.round(stops[low][0] + (stops[high][0] - stops[low][0]) * f),
    Math.round(stops[low][1] + (stops[high][1] - stops[low][1]) * f),
    Math.round(stops[low][2] + (stops[high][2] - stops[low][2]) * f),
  ];
}

export function cssGradientForColormap(
  id: ColormapId,
  intervalMode: ColorIntervalMode = "continuous",
  isoCount = 8,
): string {
  const n = Math.max(2, Math.min(24, Math.floor(isoCount)));
  if (intervalMode === "continuous") {
    const stops = COLORMAP_SPECS[id].stops.map((rgb, idx, arr) => {
      const pct = (idx / (arr.length - 1)) * 100;
      return `rgb(${rgb[0]}, ${rgb[1]}, ${rgb[2]}) ${pct.toFixed(1)}%`;
    });
    return `linear-gradient(90deg, ${stops.join(", ")})`;
  }
  if (intervalMode === "filled_iso") {
    const bands: string[] = [];
    for (let i = 0; i < n; i += 1) {
      const [r, g, b] = sampleColormapRgb((i + 0.5) / n, id);
      const start = (i / n) * 100;
      const end = ((i + 1) / n) * 100;
      bands.push(`rgb(${r}, ${g}, ${b}) ${start.toFixed(2)}% ${end.toFixed(2)}%`);
    }
    return `linear-gradient(90deg, ${bands.join(", ")})`;
  }
  // iso_lines: subtle dark track with bright contour ticks colored by map value.
  const ticks: string[] = [];
  for (let i = 0; i < n; i += 1) {
    const pos = ((i + 0.5) / n) * 100;
    const [r, g, b] = sampleColormapRgb((i + 0.5) / n, id);
    const prev = Math.max(0, pos - 1.2);
    const next = Math.min(100, pos + 1.2);
    ticks.push(`transparent ${prev.toFixed(2)}%`, `rgb(${r}, ${g}, ${b}) ${pos.toFixed(2)}%`, `transparent ${next.toFixed(2)}%`);
  }
  return `linear-gradient(90deg, ${ticks.join(", ")})`;
}

export function normalizeScalarValue(
  value: number,
  min: number,
  max: number,
  scaleMode: ColorScaleMode,
  clampMode: ColorClampMode = "saturate",
  symlogLinThresh?: number,
): number | null {
  if (!Number.isFinite(value) || !Number.isFinite(min) || !Number.isFinite(max) || max <= min) return null;
  if (clampMode === "threshold" && (value < min || value > max)) return null;
  const v = clampMode === "saturate" ? Math.max(min, Math.min(max, value)) : value;

  const transform = (x: number): number => {
    if (scaleMode === "linear") return x;
    if (scaleMode === "log") {
      const floor = Math.max(1e-12, Math.min(Math.abs(min), Math.abs(max)) * 1e-4 || 1e-12);
      return Math.log10(Math.max(floor, x));
    }
    const thresh = symlogLinThresh && symlogLinThresh > 0
      ? symlogLinThresh
      : Math.max(1e-9, Math.max(Math.abs(min), Math.abs(max)) * 0.05);
    return Math.sign(x) * Math.log10(1 + Math.abs(x) / thresh);
  };

  const lo = transform(min);
  const hi = transform(max);
  if (!(hi > lo)) return 0;
  return Math.max(0, Math.min(1, (transform(v) - lo) / (hi - lo)));
}

export type ScientificTicksResult = {
  exponent: number;
  exponentLabel: string;
  ticks: string[];
  rawTicks: number[];
};

const SUPERSCRIPT_MAP: Record<string, string> = {
  "-": "⁻", "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴",
  "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹",
};

function toSuperscript(n: number): string {
  return String(n).split("").map(ch => SUPERSCRIPT_MAP[ch] ?? ch).join("");
}

/**
 * Formats evenly spaced colorbar ticks with a shared ×10^k scientific factor
 * whenever magnitudes exceed clean 3-digit ranges.
 */
export function formatScientificTicks(
  min: number,
  max: number,
  count = 5,
  scaleMode: ColorScaleMode = "linear",
): ScientificTicksResult {
  const n = Math.max(2, Math.min(9, Math.floor(count)));
  const rawTicks: number[] = [];
  if (scaleMode === "log" && min > 0 && max > min) {
    const lo = Math.log10(min);
    const hi = Math.log10(max);
    for (let i = 0; i < n; i += 1) {
      rawTicks.push(10 ** (lo + ((hi - lo) * i) / (n - 1)));
    }
  } else {
    for (let i = 0; i < n; i += 1) {
      rawTicks.push(min + ((max - min) * i) / (n - 1));
    }
  }
  const maxAbs = Math.max(Math.abs(min), Math.abs(max));
  const useExp = maxAbs > 0 && (maxAbs >= 1000 || maxAbs < 0.01);
  const exponent = useExp ? Math.floor(Math.log10(maxAbs)) : 0;
  const divisor = exponent !== 0 ? 10 ** exponent : 1;
  const ticks = rawTicks.map(val => {
    const scaled = val / divisor;
    if (Math.abs(scaled) < 1e-12) return "0";
    return Number(scaled.toPrecision(3)).toString();
  });
  return {
    exponent,
    exponentLabel: exponent !== 0 ? `×10${toSuperscript(exponent)}` : "",
    ticks,
    rawTicks,
  };
}
