<p align="center">
  <img src="app/public/spike-logo-tagline.png" alt="SPIKE — SI, PI, Thermal, EM" width="460">
</p>

# SPIKE — Open-Source PCB Multiphysics Simulation Workbench

<p align="center"><strong>Local-first PCB multiphysics from single board to coupled multi-board assembly: PI, SI, thermal, EM/RF, antennas, meshing, CLI, and MCP.</strong></p>

<p align="center">
  <a href="https://github.com/wayri/SPIKE/releases/tag/v0.5.8"><img height="32" alt="Release 0.5.8" src="https://img.shields.io/badge/release-0.5.8-16a6a1?style=for-the-badge"></a>
  <a href="https://github.com/wayri/SPIKE/actions"><img height="32" alt="Cross-platform CI" src="https://img.shields.io/badge/CI-Windows_Linux_macOS-238636?style=for-the-badge"></a>
  <a href="https://github.com/wayri/SPIKE/releases"><img height="32" alt="GitHub release asset downloads" src="https://img.shields.io/github/downloads/wayri/SPIKE/total?style=for-the-badge&amp;label=release%20downloads&amp;color=16a6a1"></a>
  <a href="https://discord.gg/UCmeR9ypzQ"><img height="32" alt="Discord community" src="https://img.shields.io/badge/community-Discord-5865F2?style=for-the-badge&amp;logo=discord&amp;logoColor=white"></a>
  <a href="LICENSE"><img height="32" alt="Apache 2.0 license" src="https://img.shields.io/badge/license-Apache_2.0-476582?style=for-the-badge"></a>
</p>

<p align="center">
  <img alt="KiCad and ODB++ import" src="https://img.shields.io/badge/ECAD-KiCad_%7C_ODB%2B%2B-314CB0?style=flat-square">
  <img alt="Model Context Protocol server" src="https://img.shields.io/badge/MCP-120_tools_(stdio)-0f766e?style=flat-square">
  <img alt="Native project format" src="https://img.shields.io/badge/project_format-.spike_v3-334155?style=flat-square">
  <img alt="Optional external engines" src="https://img.shields.io/badge/engines-Gmsh_5.0.0_%7C_Elmer_26.2_%7C_EMerge_3_%7C_Optycal-64748b?style=flat-square">
</p>

**Quick Links:** [Getting Started](docs/GETTING_STARTED.md) · [Validation](VALIDATION.md) · [Solver Status](docs/SOLVER_STATUS.md) · [Roadmap](ROADMAP.md) · [Headless CLI](docs/HEADLESS_AUTOMATION.md) · [Antigravity Plugin](antigravity-plugin/spike/README.md) · [Releases](https://github.com/wayri/SPIKE/releases)

SPIKE is an open-source, local-first PCB multiphysics simulation workbench built for
**KiCad** and **ODB++** designs — covering **power integrity (PI / DC IR drop / PDN)**,
**signal integrity (SI / S-parameters / crosstalk / TDR)**, **thermal and airflow cooling**,
**antenna & RF simulation** with **EMerge 3.0** and **Optycal** structural interference,
**Gmsh 5.0.0** CAD/PCB tetrahedral meshing, **Elmer FEM 26.2** 11-physics multiphysics,
**multi-board Auto-Link** connector/harness analysis, native **`.spike` v3** packages,
a **headless CLI**, and a **Model Context Protocol (MCP)** server.

<table>
  <tr>
    <td width="50%" align="center">
      <img src="app/public/help/v055/spike-workflow-demo.gif" alt="End-to-end PCB import, 3D orbit, Ctrl+K search, Multi-Board Auto-Link and EMerge 3.0 gallery" width="100%">
      <br><sub><em>End-to-end PCB import, 3D orbit, <code>Ctrl+K</code> search, Multi-Board Auto-Link &amp; EMerge 3.0 gallery</em></sub>
    </td>
    <td width="50%" align="center">
      <img src="app/public/help/v057/spike-themes-examples-demo.gif" alt="Live Light, Dark, and true-black AMOLED 3D viewport, infinite horizon grid, resizable dock and 1-click .spike examples" width="100%">
      <br><sub><em>Live Light / Dark / true-black AMOLED 3D viewport, infinite horizon grid, resizable dock &amp; 1-click <code>.spike</code> examples</em></sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="app/public/help/v057/03_amoled_theme_true_black.png" alt="AMOLED true-black 3D viewport and infinite horizon grid" width="100%">
      <br><sub><em>AMOLED true-black 3D viewport &amp; infinite horizon grid</em></sub>
    </td>
    <td width="50%" align="center">
      <img src="app/public/help/v057/01_light_theme_flush_panel.png" alt="Light mode workspace, flush resizable panel and layer stack" width="100%">
      <br><sub><em>Light mode workspace, flush resizable panel &amp; layer stack</em></sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="app/public/help/v057/04_bundled_examples_launcher.png" alt="6 bundled .spike v3 base examples openable in one click" width="100%">
      <br><sub><em>6 bundled <code>.spike</code> v3 base examples openable in one click</em></sub>
    </td>
    <td width="50%" align="center">
      <img src="app/public/help/v055/spike-v055-multiboard-autolink.jpg" alt="Multi-Board Auto-Link connector and pin matching on mezzanine_power_si.spike" width="100%">
      <br><sub><em>Multi-Board Auto-Link connector/pin matching (<code>mezzanine_power_si.spike</code>)</em></sub>
    </td>
  </tr>
</table>
<p align="center"><sub>Actual local Chromium UI captures with no solver executed during capture (see <a href="app/public/help/v055/manifest.json">capture manifest</a>).</sub></p>

> [!WARNING]
> **0.5.8 is an experimental engineering preview. Knowledgeable human numerical
> and firmware review remains pending.** It is not a qualified, safety-assured,
> or production engineering release. Publication does not qualify any method,
> model, package, or result. Read the [release notes](RELEASE_NOTES.md),
> [validation harness](VALIDATION.md), [solver status](docs/SOLVER_STATUS.md),
> and [third-party notices](THIRD_PARTY_NOTICES.md) before relying on an analysis.

## Module maturity & architecture

SPIKE separates usable core workflows, separately installed external engines, and research/experimental tracks:

| Tier | Modules & workflows | Boundary |
| --- | --- | --- |
| **Usable core (preview)** | KiCad / ODB++ import (`SpiDeR`), `.spike` v3 package verification, DC IR drop / PEEC / PDN, RLGC & Touchstone SI, Multi-Board Auto-Link, 3D viewport, headless CLI, `120`-tool stdio MCP server | Deterministic local execution; explicit diagnostics and conservation checks (`production_qualified: false`). |
| **Opt-in external engines** | **Gmsh 5.0.0 / 4.15.2** (OCC PCB & multi-solid STEP meshing, `pdel3d`/`hxt`, P2 TET10, 3D boundary layers, MSH 2.2/4.2), **Elmer FEM 26.2** (11-physics multiphysics + P2 TET10 + `ElmerGrid.exe` bridge), **EMerge 3.0.10** (planar RF/antenna FEM), **Optycal 0.2.0** (PEC structural scattering), **ngspice**, **OpenFOAM**, **FreeCAD** | User-installed external subprocesses only; never redistributed inside SPIKE installers. |
| **Experimental / research** | Dense 10–12L filled-plane scaling, full-board `PI01-S02` finite-contact qualification, 3D enclosure CHT/airflow, reactive RLGC endpoints | Tracked in [ROADMAP.md](ROADMAP.md) and [docs/SOLVER_STATUS.md](docs/SOLVER_STATUS.md). |

### Architecture & validation

- **Verification harness:** Run the local analytical thermal, PI evidence, and hybrid DC terminal conservation checks documented in [VALIDATION.md](VALIDATION.md) (`14` pytest checks / `11` subtests verified locally on `v0.5.7`).
- **Evidence corpus:** Per-solver limits, dated validation records, and reproducible gallery scripts live in [docs/SOLVER_STATUS.md](docs/SOLVER_STATUS.md), [docs/NUMERICAL_METHOD_EVIDENCE.md](docs/NUMERICAL_METHOD_EVIDENCE.md), [docs/ANALYSIS_GALLERY.md](docs/ANALYSIS_GALLERY.md), and [docs/validation/](docs/validation/).
- **Cross-platform CI & packages:** Desktop builds, checksums, and automated test suites run on Windows, Linux, and macOS via [GitHub Actions](https://github.com/wayri/SPIKE/actions); six manifest-verified `.spike` v3 example packages ship under [examples/packages/](examples/packages/).
- **Planned & open work:** Speculative and in-progress tracks are maintained in [ROADMAP.md](ROADMAP.md).

## What's new in 0.5.x

Granular per-patch release history lives in [RELEASE_NOTES.md](RELEASE_NOTES.md). Major capabilities and refinements across the `0.5.x` line:

- **v0.5.8 — Opt-in ElmerFEM 26.2 11-physics multiphysics suite:** SHA-256-pinned external `ElmerSolver` adapter supporting `thermal` (with radiation and contact `heat_gap`), `transient_thermal`, `elasticity` (with pressure/traction loads and `vonMises`), `modal` eigenanalysis, `thermoelastic`, `electrothermal` Joule heating, `electrostatics`, `magnetostatics` (`B`), `eddy_current`, `navier_stokes_cht`, and `acoustics` (Helmholtz), plus P2 TET10 (`510`/`306`) and `VTK_QUADRATIC_TETRA` decoding, an opt-in `ElmerGrid.exe` MSH-to-Elmer bridge, `vtu_field_bridge`, and `field_artifact_v2` (all workflows tagged `model_status: "experimental"`, `production_qualified: false`).
- **v0.5.8 — Opt-in Gmsh 5.0.0 CAD & PCB meshing suite:** dual-profile **Gmsh 5.0.0 / 4.15.2** OCC meshing (`pdel3d`/`hxt`/Delaunay, `rtree3d`), multi-solid STEP CAD meshing (`gmsh-mesh-step`), P2 TET10 elements, adaptive curvature & `Distance`/`Threshold` sizing, 3D boundary layers (`extrudeBoundaryLayer`), MSH 2.2/4.2 export, mesh quality metrics, and offline `gmsh-probe-v2`.
- **v0.5.8 — `spike gmsh` / `spike elmer` CLI & bounded MCP tools:** added first-class `spike gmsh` and `spike elmer` CLI subcommands, `< 1 MiB` bounded MCP tools (`spike_gmsh_mesh_step`, `spike_elmer_multiphysics`), and updated the `spike-elmer-gmsh` Antigravity plugin skill.
- **EMerge 3.0 & Optycal 0.2.0 structural interference:** updated `emerge_suite` (`emerge.read.FileBasedPCB` + fallback, Windows `python3.dll` handling, Gerber import UI, `EMergeExamples` gallery, `EMPrincipalPolarPlot`) and `optycal_suite` for one-way PEC STEP structural scattering.
- **Upgraded 3D viewport & UI polish:** `ViewportVizController`, `elmerMultiFieldScene`, `fieldAppearanceControls` (CAD-over-field + 6-plane/box clipping), `ScientificColorbar`, `ViewportHudPill`, `commandHistory` / `commandRegistry`, `SelectSearchLayer.css` dropdown fix, and expanded Apache-2.0 icon set (`226` exports).
- **Multi-board Auto-Link & connector/harness workflow:** deterministic `multiboard_autolink` discovery, pin/net relation builder, CLI (`multiboard-autolink`, `multiboard-link`, `multiboard-pi-si`), MCP tools, and one-click **Auto-Link Boards** / batch Apply UI (`AssemblyConnectorLinks`, `ConnectorGraphEditor`).
- **Native `.spike` v3 packages & curated public benchmarks:** `spike_package_io` round-trip verification and `6` directly desktop-openable `.spike` v3 archives under [examples/packages/](examples/packages/) covering mezzanine/harness PI+SI, Balanis patch, patch-on-mast interference, USB-PD buck thermal/PI, and ESP32 airflow/thermal.
- **Public SPIKE Antigravity Plugin, refined CLI/MCP & Quick Suite matrix:** bundled Apache-2.0 [antigravity-plugin/spike/](antigravity-plugin/spike/README.md) with an offline `458 kB` inspector (`ui://spike/inspector.html`), `6` skills, `4` guided MCP prompts, `120` allowlisted MCP stdio tools (`89` core + `31` refined), refined CLI subcommands (`package`, `engine`, `antenna`, `gmsh`, `elmer`, `thermal-elmer`, `batch`, `quick-*`), and the [WayriCAD Quick Suite capability matrix](docs/WAYRICAD_QUICK_SUITE_CAPABILITY_MATRIX.md).
- **Filled-GND-plane DC IR & SI scaling improvements:** exact connected-region cell aggregation (`filled_cell_regions.py`), spatial-indexed active-edge clipping (`query_indexed_edges`), and coalesced track-endpoint splits (`track_junctions.py`) verified on real ZSWatch Dock/Watch and ESP32-ETH-IND boards to `~1e-17` residual *(dense 10–12L `67k`-pt planes remain an active optimization target)*.
- **AMOLED true-black theme, infinite horizon grid & bundled examples launcher:** true-black AMOLED workspace/table polish, infinite horizon viewport grid (`infiniteHorizonGrid.ts`), flush resizable `FocusToolDeck` panel, and bundled `.spike` v3 showcase launcher (`BundledExamplesPanel.tsx` + `examples/packages` packaged in desktop builds).
- **Getting Started & Marketplace-ready Antigravity plugin:** added [docs/GETTING_STARTED.md](docs/GETTING_STARTED.md), `$schema`-validated `antigravity-plugin/spike/plugin.json`, pure-stdlib auto-discovery launcher (`spike_runtime_discovery.py`) delegating to frozen `spike-worker --public-mcp` (`public_mcp_bridge.py`), and frozen `SPIKE_HOME` source-root resolution for Gmsh.
- **Focused repo & extension cleanup:** pruned `7` unfinished experimental suites, `30` incomplete UI panels, unlinked dated docs, and pre-existing optics/particle stubs while keeping third-party engines (`Gmsh`, `Elmer FEM`, `EMerge`, `Optycal`) as user-installed external subprocesses — zero AGPL-3.0 or proprietary MKL binaries redistributed.

## Contents

| Start here | Explore | Reference | Participate |
| --- | --- | --- | --- |
| [Download v0.5.8](#download-v058) | [Interface](#current-ui-and-navigation) | [Capabilities](#pcb-analysis-capabilities) | [Report an issue](https://github.com/wayri/SPIKE/issues) |
| [First workflow](#start-a-study) | [Analysis gallery](#analysis-gallery) | [Solver modules](#solver-modules-and-the-solver-suite) | [Contribute](CONTRIBUTING.md) |
| [ESP32 walkthrough](docs/ESP32_QUICKSTART.md) | [`.spike` examples & benchmarks](#runnable-spike-v3-examples-and-public-benchmarks) | [CLI and MCP](#cli-mcp-and-documentation) | [Discord](https://discord.gg/UCmeR9ypzQ) |
| [Release notes](RELEASE_NOTES.md) | [Headroom and limits](#part-limits-and-operating-headroom) | [Extensions](#extensions) | [License](#license) |

## Download v0.5.8

Download the experimental preview package for your platform from
[SPIKE releases](https://github.com/wayri/SPIKE/releases/tag/v0.5.8) and verify
its adjacent `.sha256` checksum. *(Verify the latest workflow run in [Actions](https://github.com/wayri/SPIKE/actions/workflows/release.yml) for publication status.)* Asset availability and CI
success are packaging evidence, not numerical qualification or supported-platform
acceptance.

| Platform | Experimental package | SHA-256 |
| --- | --- | --- |
| Windows x64 | [**Download EXE**](https://github.com/wayri/SPIKE/releases/download/v0.5.8/SPIKE_0.5.8_x64-setup.exe) | [checksum](https://github.com/wayri/SPIKE/releases/download/v0.5.8/SPIKE_0.5.8_x64-setup.exe.sha256) |
| Linux x86_64 | [**Download Flatpak**](https://github.com/wayri/SPIKE/releases/download/v0.5.8/SPIKE_0.5.8_linux-x86_64_EXPERIMENTAL.flatpak) | [checksum](https://github.com/wayri/SPIKE/releases/download/v0.5.8/SPIKE_0.5.8_linux-x86_64_EXPERIMENTAL.flatpak.sha256) |
| macOS Apple silicon | [**Download DMG**](https://github.com/wayri/SPIKE/releases/download/v0.5.8/SPIKE_0.5.8_macos-arm64_EXPERIMENTAL.dmg) | [checksum](https://github.com/wayri/SPIKE/releases/download/v0.5.8/SPIKE_0.5.8_macos-arm64_EXPERIMENTAL.dmg.sha256) |
| macOS Intel | [**Download DMG**](https://github.com/wayri/SPIKE/releases/download/v0.5.8/SPIKE_0.5.8_macos-x86_64_EXPERIMENTAL.dmg) | [checksum](https://github.com/wayri/SPIKE/releases/download/v0.5.8/SPIKE_0.5.8_macos-x86_64_EXPERIMENTAL.dmg.sha256) |

See [platform installation and CLI commands](docs/PLATFORM_PACKAGES.md).

## Start a study

| Step | In SPIKE | Check before continuing |
| ---: | --- | --- |
| 1 | Import a KiCad/ODB++ board or open a `.spike` (`v3`) project. | Read import diagnostics; omitted objects and substituted 3D models remain explicit. |
| 2 | Choose a workspace or press **Ctrl+K** for an action. | Select the intended physics and solver route. Similar plots may come from different models. |
| 3 | Define nets, ports, materials, sources, loads, boundaries, and returns (or run **Auto-Link Boards** on assemblies). | Geometry import or Auto-Link proposals never invent missing electrical resistance/inductance or thermal resistance. |
| 4 | Review model status, mesh, units, and prerequisites, then run. | External engines require separate compatible installations. A failed or incomplete result never becomes a pass. |
| 5 | Inspect residuals, conservation checks, warnings, probes, and limits. | Plot appearance alone is not validation. Compare against an independent reference for the intended use. |
| 6 | Save the `.spike` project and export a report with provenance. | Keep inputs, engine/source versions, diagnostics, and limitations with shared results. |

Fast entry points: [five-minute ESP32 walkthrough](docs/ESP32_QUICKSTART.md) ·
[UI quick start](docs/UI_QUICKSTART.md) · [task sequences](docs/USER_TASK_SEQUENCES.md) ·
[runnable examples](examples/README.md)

## Runnable `.spike` v3 examples and public benchmarks

Six self-contained Apache-2.0 **`.spike` (`spike-project-package/v3`)**
archives (portable, manifest-verified, directly desktop-openable) with reproducible
source benchmarks under [examples/](examples/README.md):

| `.spike` v3 package | Domain & stack | Size / members | Source / reference |
| --- | --- | --- | --- |
| [mezzanine_power_si.spike](examples/packages/mezzanine_power_si.spike) | 2-board `8.5 mm` 10-pin mezzanine Auto-Link, DC IR drop & GND bounce, SPI AC SI | `57 KB` / `12` | [example_a_mezzanine.py](examples/multiboard/mezzanine_power_si/example_a_mezzanine.py) |
| [harness_power_si.spike](examples/packages/harness_power_si.spike) | 2-board `22 AWG` `250 mm` 6-pin harness (`VBAT`, `GND`, `CAN`, `UART`) DC IR + diff SI | `36 KB` / `12` | [example_b_harness.py](examples/multiboard/harness_power_si/example_b_harness.py) |
| [balanis_245ghz_inset_patch.spike](examples/packages/balanis_245ghz_inset_patch.spike) | `2.45 GHz` inset-fed microstrip patch (`EMerge 3.0.10` + KiCad) | `140 KB` / `12` | [public_benchmarks/balanis_245ghz_inset_patch](examples/public_benchmarks/balanis_245ghz_inset_patch/README.md) |
| [patch_on_mast_structural_interference.spike](examples/packages/patch_on_mast_structural_interference.spike) | `2.45 GHz` patch + PEC mast/reflector STEP (`EMerge 3.0.10` + `Optycal 0.2.0`) | `229 KB` / `13` | [public_benchmarks/patch_on_mast_structural_interference](examples/public_benchmarks/patch_on_mast_structural_interference/README.md) |
| [usb_pd_buck_thermal_pi.spike](examples/packages/usb_pd_buck_thermal_pi.spike) | `20 V -> 5 V / 5 A` USB-PD buck PCB (DC PI + SI + thermal + `Gmsh 5` / `Elmer`) | `11 KB` / `11` | [public_benchmarks/opensource_usb_pd_buck_pcb](examples/public_benchmarks/opensource_usb_pd_buck_pcb/README.md) |
| [esp32_airflow_thermal.spike](examples/packages/esp32_airflow_thermal.spike) | Public ESP32 PCB thermal & airflow reference | `1.58 MB` / `11` | [ESP32 quickstart](docs/ESP32_QUICKSTART.md) |

Additional existing desktop viewport package: [examples/optycal/viewport_example.spike](examples/optycal/viewport_example.spike)
(EMerge patch + Optycal `500 x 500 x 5 mm` PEC reflector study). Full scholarly
citations and clean-room licensing: [examples/public_benchmarks/LICENSE.md](examples/public_benchmarks/LICENSE.md).

## Current UI and navigation

![SPIKE navigation map showing the two command rows, contextual panels, and study loop](app/public/help/ui-current/navigation-map.svg)

Clean mode keeps a global header plus document and assembly tabs. Open a domain
from **Workspaces**, choose **Menu > All actions**, or press **Ctrl+K**. Selecting
an object opens its properties; **Show hidden tools** restores closed panels.
The [visual navigation guide](docs/UI_NAVIGATION.md) maps section ownership, menu
depth, keyboard navigation, and the import → setup → mesh → solve → results → save
loop.

| `Ctrl+K` Universal Command Search | Searchable Dropdown (`SelectSearchLayer`) |
| --- | --- |
| ![Ctrl+K universal search popup filtering PI actions](app/public/help/v055/spike-v055-universal-search.jpg) | ![SelectSearchLayer dropdown with 1px rounded borders and inset category pills](app/public/help/v055/spike-v055-select-search-crop.png) |
| Search suggestions only; no command or analysis was executed. | Uniform 1px rounded borders and inset vertical category pills (`SelectSearchLayer.tsx` mounted in the desktop shell). |

| EMerge 3.0 Examples Gallery (`examples/emerge/gui_workflow/`) |
| --- |
| ![EMerge 3.0 examples gallery showing retained radiation sphere, radome cuts, and near-field plots](app/public/help/v055/spike-v055-emerge-examples.jpg) |
| Retained solver plots from `examples/emerge/gui_workflow/` bundled under `app/public/help/emerge/`; unvalidated physical models, no new EM solve executed. |

These are actual local **browser UI captures** (not mockups or new solver runs)
recorded with SHA-256 digests and honest provenance notes in the
[capture manifest](app/public/help/v055/manifest.json). Graphite/Light/AMOLED
workspace and viewport appearance are independently configurable.

The upgraded viewport (`ViewportVizController`, `elmerMultiFieldScene`,
`ScientificColorbar`, `ViewportHudPill`) displays supplied cells, points,
velocity arrows, temperature and other scalar fields, connected supplied curves,
6-plane/box clipping, CAD-over-field layering, and saved frame playback. Sparse
samples are not joined across unknown gaps. See
[field visualization](docs/FIELD_VISUALIZATION.md).

## Analysis gallery

The eight images below are **computed documentation plots from executed named
examples and postprocessors**. They are not UI screenshots, measurements, or
evidence that every model runs in every workspace. Follow the
[gallery audit and reproduction guide](docs/ANALYSIS_GALLERY.md) for inputs,
units, hashes, model status, and limitations.

| Area | Computed plot | Demonstrated boundary |
| --- | --- | --- |
| PI | ![PI dielectric admittance](examples/analysis_gallery/figures/pi-dielectric-admittance.png) | Retained dielectric electroquasistatic admittance and power accounting; not a full-board DC map or full-wave solve. |
| SI | ![SI RLGC line fields](examples/analysis_gallery/figures/si-rlgc-line-fields.png) | Supplied RLGC line response and coherent longitudinal quantities; no new geometry extraction or measured channel claim. |
| EM | ![EM Huygens far field](examples/analysis_gallery/figures/em-huygens-far-field.png) | Huygens postprocessing of synthetic boundary samples; not a newly executed Maxwell solve or absolute gain. |
| Thermal | ![Two-solid conduction](examples/analysis_gallery/figures/thermal-two-solid-conduction.png) | Steady two-solid conduction with a matched contact; not package-calibrated board prediction. |
| Hybrid | ![Electrothermal convergence](examples/analysis_gallery/figures/hybrid-electrothermal-convergence.png) | Iterated DC loss and temperature feedback with explicit material law; not general simultaneous multiphysics. |
| CFD | ![Native cavity flow](examples/analysis_gallery/figures/cfd-native-cavity.png) | Two-dimensional laminar lid-driven cavity reference; not enclosure airflow, turbulence, or CHT. |
| CHT | ![Laminar channel CHT](examples/analysis_gallery/figures/cht-laminar-channel.png) | Bounded conjugate solid/fluid laminar channel; not a general enclosure solve. |
| Multiboard | ![Multiboard coupled networks](examples/analysis_gallery/figures/multiboard-coupled-networks.png) | Explicit reduced harness and thermal networks; not full spatial fields across all boards. |

## PCB analysis capabilities

| Area | Available workflow | Current limit |
| --- | --- | --- |
| Board and project | Import KiCad PCB and ODB++ data into `SpiDeR`; inspect 2D layers and assembled 3D; save versioned `.spike` (`v3`) projects with study cases. | Some KiCad/ODB++ features or 3D models may be omitted or substituted. Review each import report. |
| Power integrity and circuits | DC voltage-drop (IR drop), PEEC, PDN, power-tree, and linear/circuit workflows with explicit sources, loads, returns, and mesh. | Simplified conductor/return models apply; pin mapping and converter behavior must be supplied explicitly. |
| Signal integrity | Loaded RLGC or Touchstone channels with explicit ports and terminations; S-parameters, reflection, TDR/TDT, eyes, and NEXT/FEXT where returned. | Port networks contain no spatial E/H fields. Nonlinear IBIS-AMI and protocol compliance are out of scope. |
| Thermal and Elmer FEM | Object-node, 2D board-plate, layered steady/transient models, and opt-in external **Elmer FEM 26.2** 11-physics multiphysics (`thermal` + radiation/contact, `transient_thermal`, `elasticity` + `vonMises`, `modal`, `thermoelastic`, `electrothermal`, `electrostatics`, `magnetostatics` `B`, `eddy_current`, `navier_stokes_cht`, `acoustics`) with P2 TET10 and `ElmerGrid.exe` bridge. | Cooling presets prescribe HTC rather than solving airflow; Elmer requires a separately installed runtime (`model_status: "experimental"`, `production_qualified: false`). |
| EM, antennas, and structural scattering | **EMerge 3.0.10** planar SI/radiation FEM plus **Optycal 0.2.0** one-way PEC STEP structural interference; display S-parameters, cuts, and relative patterns. | Simplified substrate/surface-PEC models; Optycal PO omits shadowing, diffraction, and multiple scattering. Normalized patterns are not absolute gain. |
| Meshing | Native PCB/volume meshing plus opt-in dual-profile **Gmsh 5.0.0 / 4.15.2** OCC PCB and multi-solid STEP CAD meshing (`gmsh-mesh-step`, `pdel3d`/`hxt`, P2 TET10, 3D boundary layers, MSH 2.2/4.2 export, quality metrics). | Geometry-only mesh preparation; meshing never implies solver convergence or physics qualification. |
| CFD and CHT | Bounded native laminar cavity/channel references, retained-solid thermal routes, and separately admitted OpenFOAM external adapter. | Isothermal airflow is not CHT. Reference cases do not qualify arbitrary enclosures or turbulence. |
| Multi-board Auto-Link and harnesses | **Auto-Link Boards** discovery, connector/pin relation builder, core harness DC/SI/MTL models, and coupled inter-board PI/SI/thermal networks. | Explicit R/L and contact resistances are required; Auto-Link flags ambiguous >2-endpoint matches for review. |
| Visualization and reports | 2D/3D result layers, `ScientificColorbar`, 6-plane/box clipping, returned-value probes, study comparison, and provenance-bound reports. | Only quantities returned by the selected analysis can be plotted or probed. |
| Automation (CLI, MCP & plugin) | Local worker, headless CLI (`package`, `engine`, `antenna`, `gmsh`, `elmer`, `thermal-elmer`, `batch`, `quick-*`, `--out-spike`), extension/solver managers, **120-tool stdio MCP server** (`scripts/spike_mcp.py`), and [Antigravity plugin](antigravity-plugin/spike/README.md). | External toolchains remain optional; MCP allows only explicitly registered SPIKE tools and bounds payloads `< 1 MiB`. |

### Part limits and operating headroom

[Part limits and stress](docs/PART_LIMITS.md) compares captured observations
against occurrence-specific declared voltage, current, temperature, power,
mechanical stress, and frequency allowances, reporting stress/headroom, coverage,
provenance, and pass/fail/incomplete states in JSON/CSV. Missing evidence never
becomes a pass. These checks are declared-limit comparisons, not automatic
datasheet qualification, reliability, lifetime, or fatigue predictions.

### Circuit simulation choices

The circuit workspace has a built-in linear solver and separate
[ngspice](docs/SOLVER_STATUS.md) and SPIKES backend routes. Select an engine for
the supplied circuit model and check runtime availability. **SPIKES Studio is a
separate program and is not included in the SPIKE desktop release.** See the
[circuit workflow](docs/USER_TASK_SEQUENCES.md).

## Solver modules and the solver suite

Open **Solver manager** from **Ctrl+K** to inspect named modules, scope,
dependencies, runtime readiness, and the appropriate setup workflow.

| Module family | Named workflows | Scope |
| --- | --- | --- |
| PI | DC PI, 2.5D PI, PI Transient, 3D DC conduction, PDN and filters | Reduced networks, quasi-static PEEC, supported transients, bounded solid DC, and explicit circuits. |
| SI | Networks, channels, eye and protocol screens | Sampled networks, supported line/channel models, and deterministic screens. |
| Thermal and coupling | Board/solid thermal, Elmer FEM 26.2 (opt-in 11-physics), assembly electrothermal, PWM electrothermal | Explicit heat models and mapped loss/temperature feedback. |
| CFD and CHT | 2D CFD, channel airflow, Elmer `navier_stokes_cht` (opt-in), admitted external OpenFOAM cooling/CHT adapter | Bounded native references and separately installed engines; isothermal CFD and CHT remain distinct. |
| EM and antennas | EMerge 3.0.10 SI/radiation, Optycal 0.2.0 PEC scattering, Elmer `magnetostatics`/`eddy_current` (opt-in), 2D magnetic FEM, lumped EM machines | Bounded external RF/antenna workflows and native quasi-static/magnetic models. |
| Meshing | Native PCB/focus meshing, Gmsh 5.0.0 / 4.15.2 OCC PCB & multi-solid STEP meshing (`pdel3d`/`hxt`, P2 TET10, 3D boundary layers) | Geometry-only mesh preparation; meshing does not imply physics qualification. |
| Circuits | Circuit MNA, adaptive transient, I/Q device models, SMPS stability | Supported structured routes; some authoring lives in separate Studio or CLI tools. |
| Mechanics and MCAD | 3D structural, thermoelastic, geometry/FreeCAD adapters | Bounded static mechanics, same-mesh coupling, and geometry exchange. |
| Assemblies and execution | Multi-board Auto-Link, core harness models, scalar co-simulation, parallel workers | Explicit interconnect and coupling contracts; parallel jobs do not automatically couple physics. |

| Module guide | Purpose |
| --- | --- |
| [Solver suite](docs/SOLVER_SUITE.md) | Module families and workflow entry points |
| [Solver blocks](docs/SOLVER_BLOCKS.md) | Dependency groups and unresolved external engines |
| [Solver manager](docs/SOLVER_MANAGER.md) | Engine selection, registration, and readiness |
| [Solver status](docs/SOLVER_STATUS.md) | Authoritative implementation and validation status |
| [Extension SDK](extension_sdk/README.md) | Process isolation, permissions, result contracts, and examples |

## Extensions

<details>
<summary><strong>Retained extension catalog and boundaries (7 bundled Apache-2.0 extensions)</strong></summary>

| Extension | Capability | Dependency and limitation |
| --- | --- | --- |
| [Elmer FEM Suite](extensions/elmer_suite/README.md) | Opt-in SHA-256-pinned Elmer FEM 26.2 11-physics multiphysics (`thermal` + radiation/contact, `transient_thermal`, `elasticity` + `vonMises`, `modal`, `thermoelastic`, `electrothermal`, `electrostatics`, `magnetostatics`, `eddy_current`, `navier_stokes_cht`, `acoustics`), P2 TET10, `ElmerGrid.exe` bridge, `SIF`/`VTU`. | Separately installed external `ElmerSolver` / `ElmerGrid`. |
| [Gmsh OCC Mesher](extensions/gmsh_suite/README.md) | Dual `5.0.0` / `4.15.2` opt-in OCC PCB, assembly, and multi-solid STEP CAD meshing (`gmsh-mesh-step`, `pdel3d`/`hxt`, P2 TET10, 3D boundary layers, MSH 2.2/4.2 export, quality metrics, `gmsh-probe-v2`). | Separately installed external Gmsh runtime. |
| [EMerge Suite](extensions/emerge_suite/README.md) | Simplified selected-net S-parameters, Gerber import, and relative radiation patterns. | Separate compatible `EMerge 3.0.10` runtime; rectangular bounds, one dielectric, surface PEC. |
| [Optycal Suite](extensions/optycal_suite/spike-extension.json) | One-way PEC STEP structural scattering from an EMerge far-zone source. | Separate `Optycal 0.2.0` runtime; omits shadowing, diffraction, multiple scattering. |
| [ODB++ Import](docs/ODB_AND_HARNESS_EXTENSIONS.md) | Experimental board-job import with quality diagnostics. | Unsupported symbols, compositing, and panel repeats are reported; retain the source archive. |
| [MCAD Collaboration](docs/MCAD_EXPORT.md) | Preview and named STEP, FreeCAD, BREP, and metadata export. | Requires FreeCAD; geometry exchange only. |
| [Net Inventory](extensions/net-inventory/spike-extension.json) | Example SDK net/conductor inventory. | No numerical analysis. |

External result format, source, unit, and bounds checks do not repeat an external
engine calculation. See the [extension analysis contract](docs/EXTENSION_ANALYSIS_API.md).

</details>

## CLI, MCP, and documentation

### Headless CLI quickstart

```powershell
# Inspect a board or run DC PI analysis
.\spike.cmd --output-format text inspect board.kicad_pcb
.\spike.cmd --output result.json analyze-dc board.kicad_pcb `
  --net VCC --source 10,10,F.Cu,5 --load 50,20,F.Cu,1

# Auto-Link two boards and solve coupled power/SI (from source checkout)
python -B -m python.spike_cli multiboard-autolink `
  --assembly examples/multiboard/mezzanine_power_si/mezzanine_assembly.json `
  --designs  examples/multiboard/mezzanine_power_si/mezzanine_designs.json `
  --apply

# Refined v3 package, engine probe, antenna, Gmsh 5, Elmer 26.2 & Quick Suite commands
python -B -m python.spike_cli package verify examples/packages/mezzanine_power_si.spike --require-results
python -B -m python.spike_cli engine probe --engine all
python -B -m python.spike_cli gmsh --action probe
python -B -m python.spike_cli gmsh --action mesh-step --input assembly.step --order 2 --algo pdel3d --export-msh assembly.msh
python -B -m python.spike_cli elmer --action list-physics
python -B -m python.spike_cli antenna emerge --action probe
python -B -m python.spike_cli thermal-elmer --action probe
python -B -m python.spike_cli quick-trace-z0 --topology microstrip --width-mm 2.9 --height-mm 1.53 --er 4.5
```

### MCP server quickstart (`120` allowlisted stdio tools)

```json
{
  "mcpServers": {
    "spike": {
      "command": "python",
      "args": ["-B", "scripts/spike_mcp.py"],
      "env": { "PYTHONDONTWRITEBYTECODE": "1" }
    }
  }
}
```

Key MCP tools include `spike_capabilities`, `spike_list_solvers`,
`spike_load_design`, `spike_preflight_analysis`, `spike_run_preflighted_analysis`,
`spike_run_si_workflow`, `spike_package_inspect`, `spike_package_verify`,
`spike_package_create`, `spike_engine_catalog`, `spike_engine_probe`,
`spike_gmsh_probe`, `spike_gmsh_mesh_pcb`, `spike_gmsh_mesh_step`,
`spike_elmer_probe`, `spike_elmer_thermal`, `spike_elmer_multiphysics`,
`spike_emerge_antenna`, `spike_optycal_radiation`, `spike_multiboard_autolink`,
`spike_multiboard_autolink_discover`, `spike_multiboard_autolink_solve`,
`spike_quick_pi`, `spike_quick_therm`, `spike_quick_emerge`, `spike_quick_si`,
`spike_quick_trace_z0`, and `spike_quick_multiboard` (with `< 1 MiB` bounded
tool results) — plus guided prompts
(`pi-ir-audit`, `antenna-structural-interference`, `multiboard-autolink-power-si`,
`thermal-airflow-study`) and dynamic `spike://engines`, `spike://examples`, and
`spike://package/<path>` resources. See [Local LLM and MCP](docs/LOCAL_LLM_MCP.md),
the [Antigravity plugin guide](antigravity-plugin/spike/README.md), and the
[WayriCAD Quick Suite capability matrix](docs/WAYRICAD_QUICK_SUITE_CAPABILITY_MATRIX.md).

| Need | Guide |
| --- | --- |
| Commands, saved requests, batches, and reports | [CLI reference](docs/CLI.md) |
| User workflows and tutorials | [Documentation index](docs/README.md) |
| Numerical implementation status and limits | [Solver status](docs/SOLVER_STATUS.md) |
| Mathematics, methods, and references | [Mathematics](docs/SOLVER_MATHEMATICS.md) · [handbook](docs/SOLVER_HANDBOOK.md) · [references](docs/SOLVER_REFERENCES.md) |
| LM Studio, Ollama, and MCP | [Local LLM and MCP](docs/LOCAL_LLM_MCP.md) |
| Build, architecture, and contribution | [Developer guide](docs/DEVELOPER_GUIDE.md) · [architecture](ARCHITECTURE.md) · [contributing](CONTRIBUTING.md) |

See [product scope](docs/PRODUCT_SCOPE.md) for current assembly and coupling limits.

## Help improve SPIKE

Share reproducible comparisons, especially where SPIKE falls short. Include a
small publishable example, tool versions, settings, geometry, materials, ports,
boundary conditions, and the observed difference. Review reports before sharing
board data. [Open an issue](https://github.com/wayri/SPIKE/issues) or join the
[Discord community](https://discord.gg/UCmeR9ypzQ); the invite opens in the
read-only welcome channel.

<details>
<summary><strong>Disclaimer and development disclosure</strong></summary>

SPIKE is a work in progress and is provided **AS IS**, without warranty or
guarantee of any kind, including accuracy, reliability, or fitness for a
particular purpose. Use it at your own risk. To the extent permitted by
applicable law, and unless otherwise agreed in writing, Yawar B (wayri) and the
contributors are not liable for any damage, loss, or other consequences arising
from using or being unable to use SPIKE, including incorrect results, design
errors, equipment damage, data loss, or financial loss. You are responsible for
checking inputs, assumptions, and results before relying on them. This summarizes
the warranty and liability provisions in the [Apache License 2.0](LICENSE); the
license terms govern.

SPIKE's development effort is largely LLM-driven under human review. Human
direction and responsibility remain distinct from LLM-generated proposals,
code, tests, and documentation. Passing tests and generated reports are
engineering evidence, not independent physical validation. Read the
[LLM-driven development disclosure](docs/LLM_DEVELOPMENT.md). This early
community preview may contain instabilities, bugs, and incomplete behavior.

</details>

## License

Copyright 2026 Yawar B (wayri) and SPIKE contributors. SPIKE-owned code,
adapters, UI panels, workflows, and documentation are licensed under
[Apache 2.0](LICENSE), except where a file or directory specifies different terms.
Optional third-party simulation engines are **not redistributed** inside SPIKE
installers; users install them separately as isolated external subprocesses:

| Optional external engine | Upstream license (user-installed subprocess) |
| --- | --- |
| **Gmsh 5.0.0** (4.15.2 fallback) | PyPI wheel `AGPL-3.0-or-later`; standalone SDK `GPL-2.0-or-later` |
| **Elmer FEM 26.2** | `GPL-2.0-or-later` / `LGPL-2.1` |
| **EMerge 3.0.10** | `GPL-2.0-or-later` (runtime environment may pull `AGPL-3.0-or-later` / Intel MKL) |
| **Optycal 0.2.0** | `MIT` |

See [third-party notices](THIRD_PARTY_NOTICES.md) for complete dependency and
example board notices.

<details>
<summary><strong>Acknowledgements</strong></summary>

- Large language models have produced substantial proposals, code, tests, and
  documentation under human direction and review. The
  [development disclosure](docs/LLM_DEVELOPMENT.md) records this contribution
  and its limits.
- The [KiCad](https://www.kicad.org/) project and its contributors for the open PCB ecosystem SPIKE builds on.
- Christophe Geuzaine, Jean-François Remacle, and the [Gmsh](https://gmsh.info/) contributors for optional tetrahedral OCC meshing.
- CSC — IT Center for Science and the [Elmer FEM](https://www.elmerfem.org/) contributors for optional multiphysics FEM simulation.
- Robert Fennis and the [EMerge](https://github.com/FennisRobert/EMerge) and [Optycal](https://pypi.org/project/optycal/) contributors for optional RF/antenna FEM and physical-optics scattering.
- The Tauri, React, Three.js, Plotly.js, and Lucide projects behind the desktop interface and plots.
- NumPy, SciPy, Shapely/GEOS, PyVista, nanobind, Matplotlib, mplcursors, ReportLab, Apache Arrow, jsonschema, and Eigen contributors.
- [ngspice](https://ngspice.sourceforge.io/), [OpenFOAM](https://www.openfoam.com/), and [FreeCAD](https://www.freecad.org/) communities for optional external circuit, airflow, and MCAD integrations.
- Open-hardware reference ecosystems: Berkeley Lab and the Regents of the University of California (**Marble**), uysan (**`iot-esp-eth`** ESP32), **CERN White Rabbit / WREN**, and **ZSWatch**.
- Contributors, testers, issue reporters, and documentation authors.

If a credit is missing, open an issue or pull request. Source and license details
for included examples and integrations are in
[third-party notices](THIRD_PARTY_NOTICES.md).

</details>
