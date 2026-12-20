// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 wayri
// Offline single-file MCP App Inspector for Public SPIKE (default-src 'none').
import {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
} from "@modelcontextprotocol/ext-apps";
import "./styles.css";

type TabId = "package" | "autolink" | "rf" | "pi_thermal" | "engines";

interface PackageRef { name: string; path: string; size_bytes: number; }
interface PackageView {
  verified: {
    path: string; format: string; profile: string; package_id: string;
    size_bytes: number; file_sha256: string; member_count: number;
    members: string[]; design_id: string; has_results: boolean;
    has_assembly: boolean; board_count: number; model_count: number;
  };
  design_name?: string;
  assembly: {
    board_count: number;
    boards: { id?: string; name?: string; position_mm?: number[] }[];
    link_count: number;
    links: Record<string, unknown>[];
    harness_count: number;
    harnesses: Record<string, unknown>[];
  };
  results: Record<string, unknown>;
}
interface EngineEntry {
  id: string; name: string; preferred_version: string; license: string;
  extension_installed: boolean; available: boolean; error?: string | null;
}

const state = {
  tab: "package" as TabId,
  packages: [] as PackageRef[],
  selectedPath: "",
  pkgView: null as PackageView | null,
  engines: [] as EngineEntry[],
  status: "Connecting to SPIKE...",
};

const app = new App({ name: "SPIKE Inspector", version: "0.5.4" }, {});
const root = document.getElementById("root")!;

async function loadPackages(): Promise<void> {
  try {
    const res = await app.callServerTool({ name: "spike_app_list_packages", arguments: {} });
    const sc = (res.structuredContent ?? {}) as { packages?: PackageRef[] };
    state.packages = Array.isArray(sc.packages) ? sc.packages : [];
    if (!state.selectedPath && state.packages.length > 0) {
      state.selectedPath = state.packages[0].path;
    }
  } catch (err) {
    state.status = `Package discovery unavailable: ${String(err)}`;
  }
}

async function loadSelectedPackage(): Promise<void> {
  if (!state.selectedPath) {
    state.pkgView = null;
    state.status = "No .spike v3 packages discovered. Set SPIKE_PACKAGE_DIRS or call spike_open_inspector(package_path=...).";
    render();
    return;
  }
  state.status = `Inspecting ${state.selectedPath}...`;
  render();
  try {
    const res = await app.callServerTool({ name: "spike_app_inspect_package", arguments: { path: state.selectedPath } });
    state.pkgView = (res.structuredContent ?? null) as PackageView | null;
    state.status = "";
  } catch (err) {
    state.pkgView = null;
    state.status = `Package read failed: ${String(err)}`;
  }
  render();
}

async function loadEngines(): Promise<void> {
  try {
    const res = await app.callServerTool({ name: "spike_app_probe_engines", arguments: {} });
    const sc = (res.structuredContent ?? {}) as { engines?: EngineEntry[] };
    state.engines = Array.isArray(sc.engines) ? sc.engines : [];
  } catch {
    state.engines = [];
  }
  render();
}

function renderAutoLinkSvg(pv: PackageView): string {
  const boards = pv.assembly.boards;
  if (!boards.length) {
    return `<div class="panel">No multi-board AssemblyIR in this package (single-board design).</div>`;
  }
  const w = 600, h = 210;
  const step = w / (boards.length + 1);
  const pos = new Map<string, [number, number]>();
  const nodes = boards.map((b, i) => {
    const x = step * (i + 1), y = 105;
    const id = String(b.id || b.name || `board-${i + 1}`);
    pos.set(id, [x, y]);
    return `<g><rect x="${x - 58}" y="${y - 26}" width="116" height="52" rx="8" fill="#1e293b" stroke="#38bdf8" stroke-width="2"/>
      <text x="${x}" y="${y - 4}" text-anchor="middle" fill="#f8fafc" font-size="11" font-weight="600">${id.slice(0, 16)}</text>
      <text x="${x}" y="${y + 14}" text-anchor="middle" fill="#94a3b8" font-size="10">${(b.name || "").slice(0, 18)}</text></g>`;
  });
  const edges: string[] = [];
  const allLinks = [...pv.assembly.links, ...pv.assembly.harnesses];
  allLinks.forEach((lk, idx) => {
    const from = String(lk.from_board || lk.source_board || boards[0]?.id || "");
    const to = String(lk.to_board || lk.target_board || boards[Math.min(1, boards.length - 1)]?.id || "");
    const a = pos.get(from), b = pos.get(to);
    if (a && b && a !== b) {
      const cy = 45 + (idx % 3) * 28;
      edges.push(`<path d="M ${a[0]} ${a[1] - 26} Q ${(a[0] + b[0]) / 2} ${cy} ${b[0]} ${b[1] - 26}" fill="none" stroke="#10b981" stroke-width="2"/>`);
    }
  });
  return `<div class="panel">
    <svg class="viz" viewBox="0 0 ${w} ${h}" role="img" aria-label="Multi-board Auto-Link graph">
      ${edges.join("")}${nodes.join("")}
    </svg>
    <div>Boards: ${pv.assembly.board_count} · Links: ${pv.assembly.link_count} · Harnesses: ${pv.assembly.harness_count}</div>
  </div>`;
}

function findNumericSeries(obj: unknown, keyMatch: RegExp): number[] {
  if (!obj || typeof obj !== "object") return [];
  for (const [k, v] of Object.entries(obj as Record<string, unknown>)) {
    if (keyMatch.test(k) && Array.isArray(v) && v.length >= 2 && v.every((x) => typeof x === "number" && Number.isFinite(x))) {
      return v as number[];
    }
    if (v && typeof v === "object" && !Array.isArray(v)) {
      const nested = findNumericSeries(v, keyMatch);
      if (nested.length) return nested;
    }
  }
  return [];
}

function renderRfSvg(pv: PackageView): string {
  const s11 = findNumericSeries(pv.results, /s11|return_loss|gain|directivity|pattern/i);
  if (!s11.length) {
    return `<div class="panel">No S11 / radiation pattern series embedded in this package. Keys: ${Object.keys(pv.results).join(", ") || "none"}</div>`;
  }
  const w = 600, h = 210, pad = 32;
  const lo = Math.min(...s11), hi = Math.max(...s11), span = Math.max(hi - lo, 1e-9);
  const pts = s11.map((v, i) => `${(pad + (i / (s11.length - 1)) * (w - pad * 2)).toFixed(1)},${(h - pad - ((v - lo) / span) * (h - pad * 2)).toFixed(1)}`).join(" ");
  return `<div class="panel"><svg class="viz" viewBox="0 0 ${w} ${h}" role="img" aria-label="RF S11 and pattern summary">
    <line x1="${pad}" y1="${pad}" x2="${pad}" y2="${h - pad}" stroke="#475569"/>
    <line x1="${pad}" y1="${h - pad}" x2="${w - pad}" y2="${h - pad}" stroke="#475569"/>
    <polyline fill="none" stroke="#f59e0b" stroke-width="2" points="${pts}"/>
    <text x="${pad}" y="${h - 8}" fill="#cbd5e1" font-size="11">RF / Pattern samples (${s11.length}) · min=${lo.toFixed(2)} · max=${hi.toFixed(2)}</text>
  </svg></div>`;
}

function renderPiThermal(pv: PackageView): string {
  const metrics: [string, string][] = [];
  const walk = (o: unknown, prefix = "") => {
    if (!o || typeof o !== "object" || Array.isArray(o) || metrics.length >= 16) return;
    for (const [k, v] of Object.entries(o as Record<string, unknown>)) {
      const label = prefix ? `${prefix}.${k}` : k;
      if (typeof v === "number" && Number.isFinite(v)) metrics.push([label, v.toPrecision(5)]);
      else if (typeof v === "string" && v.length <= 48 && /status|mode|unit|solver|model/i.test(k)) metrics.push([label, v]);
      else if (v && typeof v === "object" && !Array.isArray(v) && prefix.split(".").length < 2) walk(v, label);
    }
  };
  walk(pv.results);
  if (!metrics.length) {
    return `<div class="panel">No scalar PI / Thermal metrics embedded in <code>results/index.json</code>.</div>`;
  }
  return `<div class="grid">${metrics.map(([k, v]) => `<div class="card"><h3>${k}</h3><div class="metric">${v}</div></div>`).join("")}</div>`;
}

function render(): void {
  const caps = app.getHostCapabilities();
  const pv = state.pkgView;
  let body = "";
  if (state.status) {
    body = `<div class="panel">${state.status}</div>`;
  } else if (state.tab === "engines") {
    body = state.engines.length
      ? `<div class="grid">${state.engines.map((e) => `<div class="card">
          <h3>${e.name}</h3>
          <div class="metric">${e.available ? "AVAILABLE" : "NOT INSTALLED"}</div>
          <div>Preferred: ${e.preferred_version}</div>
          <div>${e.license}</div>
        </div>`).join("")}</div>`
      : `<div class="panel">Click Refresh to probe Gmsh 5.0.0, Elmer FEM, EMerge 3.0.10, and Optycal 0.2.0.</div>`;
  } else if (!pv) {
    body = `<div class="panel">Select a native v3 <code>.spike</code> package to inspect.</div>`;
  } else if (state.tab === "package") {
    const v = pv.verified;
    body = `<div class="grid">
      <div class="card"><h3>Format / Profile</h3><div class="metric">${v.profile}</div><div>${v.format}</div></div>
      <div class="card"><h3>Archive Size</h3><div class="metric">${(v.size_bytes / 1024).toFixed(1)} KiB</div><div>${v.member_count} members</div></div>
      <div class="card"><h3>Boards / Models</h3><div class="metric">${v.board_count || 1} / ${v.model_count}</div><div>Assembly: ${v.has_assembly ? "yes" : "no"}</div></div>
      <div class="card"><h3>Embedded Results</h3><div class="metric">${v.has_results ? "PRESENT" : "EMPTY"}</div><div>Design: ${pv.design_name || v.design_id.slice(0, 12)}</div></div>
    </div>
    <div class="panel"><strong>Members (${v.member_count}):</strong><ul class="list">${v.members.map((m) => `<li>${m}</li>`).join("")}</ul></div>`;
  } else if (state.tab === "autolink") {
    body = renderAutoLinkSvg(pv);
  } else if (state.tab === "rf") {
    body = renderRfSvg(pv);
  } else {
    body = renderPiThermal(pv);
  }

  root.innerHTML = `
    <div class="topbar">
      <span class="brand">SPIKE</span>
      <select class="picker" id="pkg-picker" aria-label="Select .spike package">
        ${state.packages.length ? state.packages.map((p) => `<option value="${p.path}" ${p.path === state.selectedPath ? "selected" : ""}>${p.name} (${(p.size_bytes / 1024).toFixed(1)} KiB)</option>`).join("") : `<option value="">No .spike packages</option>`}
      </select>
      <div class="tabs">
        ${(["package", "autolink", "rf", "pi_thermal", "engines"] as TabId[]).map((t) => `<button class="tab ${state.tab === t ? "active" : ""}" data-tab="${t}">${t.replace("_", "/").toUpperCase()}</button>`).join("")}
      </div>
      <button class="btn" id="btn-refresh">Refresh</button>
      ${caps?.updateModelContext ? `<button class="btn" id="btn-attach">Attach</button>` : ""}
    </div>
    <div class="main">${body}</div>
    <div class="footer">
      <span class="badge">${pv ? pv.verified.package_id.slice(0, 16) : "no-package"}</span>
      <span class="badge">sha256: ${pv ? pv.verified.file_sha256.slice(0, 12) : "—"}</span>
      <span class="badge ok">Apache-2.0 · Offline CSP</span>
      <span class="badge warn">production_qualified: false</span>
    </div>
  `;

  document.getElementById("pkg-picker")?.addEventListener("change", (e) => {
    state.selectedPath = (e.target as HTMLSelectElement).value;
    void loadSelectedPackage();
  });
  document.querySelectorAll<HTMLButtonElement>("[data-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.tab = btn.dataset.tab as TabId;
      if (state.tab === "engines" && !state.engines.length) void loadEngines();
      else render();
    });
  });
  document.getElementById("btn-refresh")?.addEventListener("click", () => {
    if (state.tab === "engines") void loadEngines();
    else void loadPackages().then(loadSelectedPackage);
  });
  document.getElementById("btn-attach")?.addEventListener("click", async () => {
    if (!pv) return;
    await app.updateModelContext({
      content: [{ type: "text", text: `Inspecting .spike package ${pv.verified.path} (sha256=${pv.verified.file_sha256}, profile=${pv.verified.profile}, boards=${pv.verified.board_count}).` }],
    });
  });
}

app.ontoolinput = () => { state.status = "Loading SPIKE Inspector..."; render(); };
app.ontoolresult = (result) => {
  const sc = (result.structuredContent ?? {}) as { selected_package_path?: string; tab?: string; packages?: PackageRef[] };
  if (Array.isArray(sc.packages)) state.packages = sc.packages;
  if (sc.selected_package_path) state.selectedPath = sc.selected_package_path;
  if (sc.tab && sc.tab !== "auto") state.tab = sc.tab as TabId;
  void loadSelectedPackage();
};
app.onhostcontextchanged = (ctx) => {
  if (ctx.theme) applyDocumentTheme(ctx.theme);
  if (ctx.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
};

render();
void (async () => {
  await app.connect();
  const ctx = app.getHostContext();
  if (ctx?.theme) applyDocumentTheme(ctx.theme);
  if (ctx?.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
  await loadPackages();
  await loadSelectedPackage();
})();
