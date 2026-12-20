# SPIKE Antigravity Plugin (Public `wayri/SPIKE` v0.5.5)

Apache-2.0 Antigravity plugin for [wayri/SPIKE](https://github.com/wayri/SPIKE): headless PCB PI/SI/Thermal analysis, **Multi-Board Auto-Link**, native **`.spike` (`v3`)** project archives, all 4 opt-in external engines (**Gmsh 5.0.0**, **Elmer FEM**, **EMerge 3.0.10**, **Optycal 0.2.0**), guided MCP prompts, and an offline single-file interactive inspector.

## 1-Command Install

### Windows (PowerShell, zero-copy NTFS junction)

```powershell
New-Item -ItemType Junction -Path "$env:USERPROFILE\.gemini\config\plugins\spike" -Target "<path-to-SPIKE>\antigravity-plugin\spike"
```

### Linux / macOS (symlink)

```bash
ln -s "<path-to-SPIKE>/antigravity-plugin/spike" "$HOME/.gemini/config/plugins/spike"
```

Set `SPIKE_REPO_ROOT` in your environment (or `mcp_config.json`) if your `wayri/SPIKE` checkout is not an ancestor of the plugin directory, and optionally set `SPIKE_PACKAGE_DIRS` to a path-separated list of `.spike` showcase directories.

## Included Capabilities

- **MCP Tools (`spike_runtime`)**:
  - Native `.spike` v3 packages: `spike_package_inspect`, `spike_package_verify`, `spike_package_create`
  - External engines: `spike_engine_catalog`, `spike_engine_probe`, `spike_gmsh_probe`, `spike_gmsh_mesh_pcb`, `spike_elmer_probe`, `spike_elmer_thermal`, `spike_emerge_probe`, `spike_emerge_antenna`, `spike_optycal_probe`, `spike_optycal_radiation`
  - Multi-Board Auto-Link: `spike_multiboard_autolink_discover`, `spike_multiboard_autolink_solve`
  - Offline Inspector MCP App: `spike_open_inspector` (`aux_pane` + `global`) + 3 app-only tools (`spike_app_list_packages`, `spike_app_inspect_package`, `spike_app_probe_engines`)
  - Plus all headless tools re-exported from `python.spike_core.mcp_server` (PI, SI, Thermal, Airflow, Harness, SMPS, SpiDeR, Schema catalog)
- **MCP Resources**: `ui://spike/inspector.html`, `spike://engines`, `spike://examples`, `spike://package/<path>`, `spike://schemas/*`
- **MCP Prompts**: `pi-ir-audit`, `antenna-structural-interference`, `multiboard-autolink-power-si`, `thermal-airflow-study`
- **6 Skills**: `spike-pcb-pi-si`, `spike-multiboard-autolink`, `spike-emerge-optycal`, `spike-elmer-gmsh`, `spike-cli-and-packages`, `spike-quick-suite`

## Opt-In External Engine Licenses

| Engine | Preferred Version | License & Boundary |
| --- | --- | --- |
| **Gmsh** | `5.0.0` (legacy `4.15.2`) | GPL-2.0-or-later SDK / AGPL-3.0-or-later PyPI wheel, isolated external process |
| **Elmer FEM** | `26.2` | GPL-2.0-or-later / LGPL-2.1, isolated external process |
| **EMerge** | `3.0.10` | GPL-2.0-or-later (runtime may pull AGPL-3.0-or-later / Intel MKL), isolated external process |
| **Optycal** | `0.2.0` | MIT (beta), isolated external process |

## Verification

```powershell
python -B tests/test_public_spike_plugin.py -v
```
