<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright (c) 2026 wayri -->
# Getting Started with SPIKE

SPIKE is an open-source (**Apache-2.0**), local-first multiphysics and PCB integrity workbench for Power Integrity (PI), Signal Integrity (SI), thermal/airflow, Multi-Board Auto-Link, and opt-in external FEM/EM engines.

> [!NOTE]
> SPIKE reports solver status honestly (`implemented_approximate`, `experimental`, `unsupported`, `production_qualified: false`). Schema validation, clean `.spike` archive verification, and UI display never constitute physical or production qualification.

---

## 1. Install Public SPIKE

Download the latest release from [github.com/wayri/SPIKE/releases](https://github.com/wayri/SPIKE/releases):

| Platform | Package | Default Install / CLI Location |
| --- | --- | --- |
| **Windows (x64)** | `SPIKE_<ver>_x64-setup.exe` (NSIS) or `.msi` | `%LOCALAPPDATA%\SPIKE` or custom folder (e.g., `D:\Applications\SPIKE`) — includes `spike.cmd` and `bundled\spike-worker\spike-worker.exe` |
| **macOS (Apple Silicon & Intel)** | `SPIKE_<ver>_macos-arm64_EXPERIMENTAL.dmg` / `macos-x86_64_EXPERIMENTAL.dmg` | `/Applications/SPIKE.app` (resources under `Contents/Resources`) |
| **Linux (x86-64)** | `SPIKE_<ver>_linux-x86_64_EXPERIMENTAL.flatpak` | Flatpak sandbox (`/app/share/spike`) |

### From Source (Developers)

```bash
git clone https://github.com/wayri/SPIKE.git
cd SPIKE
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m python.spike_core.cli capabilities
```

---

## 2. 5-Minute Desktop Quickstart

1. **Open a bundled `.spike` (`v3`) showcase package** from `examples/packages/` (bundled with the installer):
   - `usb_pd_buck_thermal_pi.spike` — USB-PD buck converter DC PI & thermal
   - `mezzanine_power_si.spike` / `harness_power_si.spike` — Multi-Board Auto-Link power & SI
   - `esp32_airflow_thermal.spike` — ESP32 board thermal & airflow
   - `balanis_245ghz_inset_patch.spike` — 2.45 GHz inset patch antenna (EMerge)
   - `patch_on_mast_structural_interference.spike` — antenna + mast scattering (Optycal)
2. **Import your own KiCad PCB**: **File → Open / Import** any `.kicad_pcb` file to inspect nets, pads, copper layers, and stackup.
3. **Navigate fast**: press **`Ctrl+K`** (Universal Search) to jump to nets, components, studies, or panels, and click any `<select>` dropdown (`SelectSearchLayer`) to search options across controls and layers.
4. **Run a preflighted study**: pick DC PI, SI, Thermal, or Multi-Board Auto-Link, supply explicit physical sources/loads/boundaries, run **Preflight**, then **Run**, and inspect results in the 3D viewport and **Help Center**.

---

## 3. Headless CLI Quickstart (`spike`)

Every desktop install includes the `spike` CLI (`spike.cmd` on Windows, `spike` on macOS/Linux) backed by the bundled frozen worker — no separate Python environment needed:

```bash
# 1. Inspect runtime capabilities & qualification status
spike capabilities

# 2. Verify & inspect a native v3 .spike archive
spike package verify examples/packages/balanis_245ghz_inset_patch.spike --require-results
spike package inspect examples/packages/mezzanine_power_si.spike --summary

# 3. Run quasi-static Trace Z0 (WayriCAD Quick Suite parity)
spike quick-trace-z0 --topology microstrip --width-mm 0.2 --height-mm 0.1 --er 4.4

# 4. Discover Multi-Board Auto-Link connector/net proposals
spike multiboard-autolink discover --package examples/packages/mezzanine_power_si.spike

# 5. Probe opt-in external engines (Gmsh 5.0.0, Elmer FEM, EMerge 3.0.10, Optycal 0.2.0)
spike engine list --summary
spike engine probe --engine all
```

Pass `--out-spike <path.spike>` to save headless analysis outputs directly into a verified v3 `.spike` archive.

---

## 4. Optional Opt-In External Engines

SPIKE core is **Apache-2.0**. The four external engines below are **separately installed, opt-in external processes** — never bundled or statically linked into SPIKE core, and never auto-downloaded silently:

| Engine | Preferred Version | License | Environment Variables / Discovery |
| --- | --- | --- | --- |
| **Gmsh** | `5.0.0` (legacy `4.15.2`) | GPL-2.0-or-later SDK / AGPL-3.0-or-later PyPI wheel | `SPIKE_GMSH5_MANIFEST`, `SPIKE_GMSH_HOME`, or `SPIKE_GMSH_PATH` |
| **Elmer FEM** | `26.2` | GPL-2.0-or-later / LGPL-2.1 | `SPIKE_ELMER_SOLVER` / `ELMER_HOME` (or `ElmerSolver` on `PATH`) |
| **EMerge** | `3.0.10` | GPL-2.0-or-later (runtime may pull AGPL-3.0-or-later / Intel MKL) | `SPIKE_EMERGE_PYTHON` (Python env with `emerge` installed) |
| **Optycal** | `0.2.0` | MIT (beta) | `SPIKE_OPTYCAL_PYTHON` (Python env with `optycal` installed) |

Verify configured engines without running a solve:

```bash
spike engine probe --engine all
```

---

## 5. Google Antigravity Plugin & Offline MCP App

The Public SPIKE Antigravity plugin (`antigravity-plugin/spike/`) works **out of the box** with any installed Public SPIKE desktop app — its `server/spike_public_mcp.py` launcher uses Python 3.9+ stdlib only and automatically delegates to SPIKE's bundled `spike-worker` runtime.

### Install the Plugin

```bash
# Via Antigravity CLI (or Marketplace card once published)
agy plugin install https://github.com/wayri/SPIKE --subpath antigravity-plugin/spike
```

Or link locally from a cloned `wayri/SPIKE` repo:

```powershell
# Windows (zero-copy NTFS junction)
New-Item -ItemType Junction -Path "$env:USERPROFILE\.gemini\config\plugins\spike" -Target "<path-to-SPIKE>\antigravity-plugin\spike"
```

```bash
# macOS / Linux
ln -s "<path-to-SPIKE>/antigravity-plugin/spike" "$HOME/.gemini/config/plugins/spike"
```

Validate plugin packaging locally:

```bash
agy plugin validate --strict antigravity-plugin/spike
```

### Open the Offline SPIKE Inspector

Ask Antigravity to run `spike_open_inspector` (or pick **SPIKE Inspector** from the side pane **`+`** menu / left sidebar) to inspect `.spike` v3 packages, Multi-Board Auto-Link graphs, S11/pattern summaries, PI/Thermal metrics, and external engine probes completely offline (`default-src 'none'`).

If SPIKE is installed in a non-standard directory, set `SPIKE_INSTALL_DIR` (or `SPIKE_REPO_ROOT` for source checkouts) in your environment.
