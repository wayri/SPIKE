# SPIKE Antigravity Plugin (Public `wayri/SPIKE` v0.5.7)

Apache-2.0 Antigravity plugin for [wayri/SPIKE](https://github.com/wayri/SPIKE) — **out-of-the-box portable** with zero manual Python dependency setup when Public SPIKE is installed.

See [docs/GETTING_STARTED.md](../../docs/GETTING_STARTED.md) for the complete SPIKE Desktop, CLI, External Engines, and Antigravity Plugin startup guide.

## Install

### Option 1 — Antigravity Marketplace / `agy` CLI

```bash
agy plugin install https://github.com/wayri/SPIKE --subpath antigravity-plugin/spike
```

### Option 2 — Local Install (Windows / macOS / Linux)

- **Windows (zero-copy NTFS junction):**
  ```powershell
  New-Item -ItemType Junction -Path "$env:USERPROFILE\.gemini\config\plugins\spike" -Target "<path-to-SPIKE>\antigravity-plugin\spike"
  ```
- **macOS / Linux (symlink):**
  ```bash
  ln -s "<path-to-SPIKE>/antigravity-plugin/spike" "$HOME/.gemini/config/plugins/spike"
  ```

### Validate Locally

```bash
agy plugin validate --strict antigravity-plugin/spike
```

## Zero-Config Auto-Detection

`server/spike_public_mcp.py` uses **Python 3.9+ stdlib only** at startup and automatically finds your Public SPIKE runtime in priority order:

1. Explicit overrides: `SPIKE_REPO_ROOT`, `SPIKE_INSTALL_DIR`, `SPIKE_HOME`, or `SPIKE_WORKER_BIN`
2. Ancestor `wayri/SPIKE` checkout (when installed from source)
3. Standard OS installation paths:
   - **Windows**: `HKCU`/`HKLM` Uninstall `InstallLocation`, `%LOCALAPPDATA%\SPIKE`, `%ProgramFiles%\SPIKE`, `D:\Applications\SPIKE`, `PATH` (`spike.cmd` / `spike.exe`)
   - **macOS**: `/Applications/SPIKE.app/Contents/Resources`, `~/Applications/SPIKE.app/Contents/Resources`
   - **Linux**: `/app/share/spike`, `/usr/share/spike`, `~/.local/share/spike`, `PATH` (`spike`)

When bare system Python lacks `numpy`/`scipy`/`jsonschema`, the launcher transparently relays stdio byte-for-byte to the installed app's frozen `bundled/spike-worker` runtime (`--public-mcp`, with automatic fallback to `--extension-host` on v0.5.6 installs).

## Included Surface

- **MCP Tools (`spike_runtime`)**: native `.spike` v3 packages, WayriCAD Quick Suite parity (`spike_quick_{pi,therm,emerge,si,trace_z0,multiboard}`), Multi-Board Auto-Link, opt-in external engines (**Gmsh 5.0.0**, **Elmer FEM**, **EMerge 3.0.10**, **Optycal 0.2.0**), `spike_open_inspector` + 3 app-only tools, and all headless core PI/SI/Thermal/Airflow/SpiDeR/Schema tools.
- **MCP Resources**: `ui://spike/inspector.html` (offline single-file MCP App, `default-src 'none'`), `spike://engines`, `spike://examples`, `spike://package/<path>`, `spike://schemas/*`.
- **MCP Prompts**: `pi-ir-audit`, `antenna-structural-interference`, `multiboard-autolink-power-si`, `thermal-airflow-study`.
- **6 Skills**: `spike-pcb-pi-si`, `spike-quick-suite`, `spike-multiboard-autolink`, `spike-emerge-optycal`, `spike-elmer-gmsh`, `spike-cli-and-packages`.
