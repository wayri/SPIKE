# SPIKE Public Antigravity Plugin — Operating Rules

These rules apply whenever the public `spike` plugin is enabled.

## 1. Honest Capability & Qualification Reporting

- Always probe live runtime availability (`spike_capabilities`, `spike_list_solvers`, `spike_engine_probe`) before claiming any solver or opt-in external engine is installed or ready.
- Preserve every solver and extension status flag verbatim: `model_status`, `approximate`, `experimental`, `unsupported`, `solved: false`, and `production_qualified: false`.
- Schema validation, clean `.spike` v3 package verification, and UI/viewport display never constitute physical or production qualification.
- Never invent net names, stackup layers, copper weights, loss budgets, convection coefficients, port terminations, or convergence claims.

## 2. Opt-In External Engine & License Boundaries

- SPIKE core and this plugin are **Apache-2.0**.
- **Gmsh 5.0.0** (legacy fallback `4.15.2`, GPL-2.0-or-later SDK / AGPL-3.0-or-later PyPI wheel), **Elmer FEM** (GPL-2.0-or-later / LGPL-2.1), **EMerge 3.0.10** (GPL-2.0-or-later; runtime may pull AGPL-3.0-or-later / Intel MKL), and **Optycal 0.2.0** (MIT beta) are **separately installed, opt-in external processes**. Never bundle or statically link copyleft libraries into Apache-2.0 code, and never bypass SHA-256 admission checks where configured.
- Missing external engines must remain honestly reported as unavailable; never auto-download runtimes silently.

## 3. Native `.spike` (`v3`) Package Hygiene

- Always verify generated or supplied `.spike` archives with `spike_package_verify` (manifest SHA-256, per-member digests, ZIP64 bounds, `SpiDeRV2` / `AssemblyIRV1` consistency).
- Keep every MCP `CallToolResult` returned to the model under **1 MiB**; inspect large packages or arrays via bounded queries or the offline MCP App inspector (`ui://spike/inspector.html`).
- Keep the offline MCP App strictly self-contained (`default-src 'none'`, zero external CDN or network fetches).

## 4. Safety & Configuration Boundaries

- Never execute arbitrary shell commands or untrusted scripts through MCP, and never elevate extension trust via MCP.
- Never hand-edit `~/.gemini/config/config.json`, curl Antigravity Language Server ports, or read `ANTIGRAVITY_CSRF_TOKEN`.
