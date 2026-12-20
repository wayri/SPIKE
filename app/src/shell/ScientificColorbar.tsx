// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
/**
 * Clean borderless-label floating horizontal colorbar for scientific scalar
 * fields: field name, component/real-imag subtitle, shared ×10^k exponent,
 * crisp ticks, perceptually uniform colormaps (Turbo/Viridis/Inferno/Coolwarm),
 * Continuous / Filled iso-values / Iso-values, Linear / Log / Symlog,
 * Default / Custom / Per-step range, and Saturate / Threshold clamping.
 */
import { useState } from "react";
import { SlidersHorizontal, X } from "../icons";
import {
  COLORMAP_ORDER,
  COLORMAP_SPECS,
  cssGradientForColormap,
  formatScientificTicks,
  type ColorClampMode,
  type ColorIntervalMode,
  type ColorRangeMode,
  type ColorScaleMode,
  type ColormapId,
} from "../viz/scientificColormaps";
import "../buttonStandard.css";
import "./ScientificColorbar.css";

export type ScientificColorbarSettings = {
  colormap: ColormapId;
  intervalMode: ColorIntervalMode;
  isoCount: number;
  scaleMode: ColorScaleMode;
  rangeMode: ColorRangeMode;
  customMin?: number;
  customMax?: number;
  outOfRange: ColorClampMode;
};

export type ScientificColorbarProps = {
  label: string;
  subtitle?: string;
  unit?: string;
  minimum: number;
  maximum: number;
  settings: ScientificColorbarSettings;
  onChange: (patch: Partial<ScientificColorbarSettings>) => void;
};

export default function ScientificColorbar({
  label,
  subtitle,
  unit = "",
  minimum,
  maximum,
  settings,
  onChange,
}: ScientificColorbarProps) {
  const [open, setOpen] = useState(false);
  if (!Number.isFinite(minimum) || !Number.isFinite(maximum) || maximum < minimum) return null;

  const effMin = settings.rangeMode === "custom" && typeof settings.customMin === "number" && Number.isFinite(settings.customMin)
    ? settings.customMin
    : minimum;
  const effMax = settings.rangeMode === "custom" && typeof settings.customMax === "number" && Number.isFinite(settings.customMax) && settings.customMax > effMin
    ? settings.customMax
    : maximum;

  const gradient = cssGradientForColormap(settings.colormap, settings.intervalMode, settings.isoCount);
  const formatted = formatScientificTicks(effMin, effMax, 5, settings.scaleMode);
  const metaParts = [subtitle, unit ? `(${unit})` : "", formatted.exponentLabel].filter(Boolean);

  return <section className="sci-colorbar" aria-label={`${label} color scale`}>
    <div className="sci-colorbar__head">
      <div className="sci-colorbar__titles">
        <b>{label}</b>
        {metaParts.length > 0 && <small>{metaParts.join(" · ")}</small>}
      </div>
      <button
        type="button"
        className="spike-control--icon sci-colorbar__toggle"
        aria-expanded={open}
        aria-label="Colorbar display settings"
        title="Colorbar colormap, scale, intervals, and range"
        onClick={() => setOpen(v => !v)}
      >
        {open ? <X size={13} aria-hidden="true" /> : <SlidersHorizontal size={13} aria-hidden="true" />}
      </button>
    </div>

    <div
      className="sci-colorbar__ramp"
      data-interval={settings.intervalMode}
      data-colormap={settings.colormap}
      style={{ background: gradient }}
      role="img"
      aria-label={`${COLORMAP_SPECS[settings.colormap].label} ${settings.scaleMode} scale from ${effMin} to ${effMax} ${unit}`}
    />
    <div className="sci-colorbar__ticks">
      {formatted.ticks.map((tick, idx) => <span key={idx}>{tick}</span>)}
    </div>

    {open && <div className="sci-colorbar__popover" role="dialog" aria-label="Color scale controls">
      <label>
        <span>Colormap</span>
        <select aria-label="Colormap" value={settings.colormap} onChange={e => onChange({ colormap: e.target.value as ColormapId })}>
          {COLORMAP_ORDER.map(id => <option key={id} value={id}>{COLORMAP_SPECS[id].label}</option>)}
        </select>
      </label>
      <label>
        <span>Display</span>
        <select aria-label="Interval display" value={settings.intervalMode} onChange={e => onChange({ intervalMode: e.target.value as ColorIntervalMode })}>
          <option value="continuous">Continuous</option>
          <option value="filled_iso">Filled iso-values</option>
          <option value="iso_lines">Iso-values</option>
        </select>
      </label>
      <label>
        <span>Scale</span>
        <select aria-label="Value scale mode" value={settings.scaleMode} onChange={e => onChange({ scaleMode: e.target.value as ColorScaleMode })}>
          <option value="linear">Linear</option>
          <option value="log">Log</option>
          <option value="symlog">Symlog</option>
        </select>
      </label>
      <label>
        <span>Range</span>
        <select aria-label="Range mode" value={settings.rangeMode} onChange={e => onChange({ rangeMode: e.target.value as ColorRangeMode })}>
          <option value="default">Default</option>
          <option value="custom">Custom</option>
          <option value="per_step">Per step</option>
        </select>
      </label>
      <label>
        <span>Clamp</span>
        <select aria-label="Out of range mode" value={settings.outOfRange} onChange={e => onChange({ outOfRange: e.target.value as ColorClampMode })}>
          <option value="saturate">Saturate</option>
          <option value="threshold">Threshold</option>
        </select>
      </label>
      {settings.rangeMode === "custom" && <div className="sci-colorbar__custom">
        <label><span>Min</span><input type="number" step="any" value={settings.customMin ?? minimum} onChange={e => onChange({ customMin: Number(e.target.value) })} /></label>
        <label><span>Max</span><input type="number" step="any" value={settings.customMax ?? maximum} onChange={e => onChange({ customMax: Number(e.target.value) })} /></label>
      </div>}
    </div>}
  </section>;
}
