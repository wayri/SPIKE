// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
import PlotlyChart from "./PlotlyChart";
import { savedPrincipalCuts } from "./emPrincipalCuts";

export default function EMPrincipalPolarPlot({ pattern }: { pattern: unknown }) {
  const cuts = savedPrincipalCuts(pattern);
  if (!cuts.length) return null;
  const frequency = (pattern as { frequency_hz?: number }).frequency_hz;
  if (typeof frequency !== "number" || !Number.isFinite(frequency) || frequency <= 0) return null;
  const floor = -40;
  return <section className="em-manager-graph" aria-label="Saved principal-plane polar cuts"><b>Principal-plane polar cuts · {frequency.toPrecision(6)} Hz</b>
    <div className="em-linked-plot"><PlotlyChart title="Saved relative E-field principal-plane polar cuts" revision={`em-polar:${frequency}:${cuts.map(c => c.relativeDb.join(",")).join("|")}`}
      data={cuts.map(cut => ({ type: "scatterpolar", mode: "lines", name: cut.label, theta: cut.anglesDeg,
        r: cut.relativeDb.map(db => Math.max(floor, db) - floor), customdata: cut.relativeDb,
        hovertemplate: "θ %{theta}°<br>%{customdata:.3f} dB relative E<extra>%{fullData.name}</extra>" }))}
      layout={{ margin: { t: 25, b: 45, l: 45, r: 45 }, showlegend: true, legend: { orientation: "h", y: -0.15 },
        polar: { angularaxis: { rotation: 90, direction: "clockwise" }, radialaxis: { range: [0, 40], tickvals: [0, 10, 20, 30, 40], ticktext: ["−40 dB", "−30", "−20", "−10", "0 dB"] } } }} /></div>
    <small>Relative E amplitude (dB), saved normalization; display clipped below −40 dB. Only exact saved φ planes are shown. Straight segments join solved samples; no gain, directivity or RCS conversion.</small>
  </section>;
}
