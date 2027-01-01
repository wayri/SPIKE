# SPIKE Release Notes

## SPIKE desktop 0.5.8 — Full ElmerFEM Multiphysics & Gmsh 5.0.0 CAD Suite

**Channel:** engineering preview (unsigned source preparation; not production
or physics-signoff qualified). Knowledgeable human numerical and firmware review
remains pending.

- **Expanded opt-in ElmerFEM 26.2 multiphysics suite (`11` workflows):** added
  `thermal` (with radiation and contact `heat_gap`), `transient_thermal`,
  `elasticity` (with pressure/traction loads and `vonMises`), `modal`
  eigenanalysis, `thermoelastic`, `electrothermal` Joule heating,
  `electrostatics`, `magnetostatics` (with 3-component `B`), `eddy_current`,
  `navier_stokes_cht`, and `acoustics` (Helmholtz); added P2 TET10 (`510`/`306`)
  and `VTK_QUADRATIC_TETRA` decoding plus an opt-in `ElmerGrid.exe` MSH-to-Elmer
  bridge.
- **Upgraded opt-in Gmsh 5.0.0 CAD & meshing adapter:** added `pdel3d`/`hxt`/
  Delaunay meshing, P2 TET10 output, multi-solid STEP CAD `gmsh-mesh-step`,
  adaptive curvature and `Distance`/`Threshold` sizing, 3D
  `extrudeBoundaryLayer`, MSH 2.2/4.2 export, and expanded mesh quality metrics.
- **CLI, MCP & plugin integration:** added first-class `spike gmsh` and
  `spike elmer` CLI subcommands, `< 1 MiB` bounded MCP tools
  (`spike_gmsh_mesh_step`, `spike_elmer_multiphysics`), updated the
  `spike-elmer-gmsh` plugin skill, and verified Thermal, PI/PDN, SI/S-parameter,
  and EMerge EM workflows.
- **License boundary & honesty note:** SPIKE core remains **Apache-2.0**. Gmsh,
  Elmer FEM, and EMerge are strictly opt-in, user-installed external processes
  (no copyleft binaries bundled). All new workflows carry
  `model_status: "experimental"` and `production_qualified: false`.
- Bumped package/UI/Tauri/Cargo/Python/CMake/plugin versions to `0.5.8`.
- **Cross-platform release artifacts:** publishes Windows x64 `.exe` installer, Linux x86_64 `.flatpak` bundle (`org.spike.integrity`), and macOS `.dmg` packages with verified `.sha256` checksum manifests.

## SPIKE desktop 0.5.7 — AMOLED theme, horizon grid, bundled examples & Marketplace OOBE plugin

**Channel:** engineering preview (unsigned source preparation; not production
or physics-signoff qualified). Knowledgeable human numerical and firmware review
remains pending.

- **UI, viewport, AMOLED & bundled examples (`#6`):** added
  `infiniteHorizonGrid.ts`, `bundledExamples.ts`, `BundledExamplesPanel.tsx`,
  and `bundledExamples.css`; packaged `../../examples/packages` in
  `app/src-tauri/tauri.conf.json` and wired backend listing/loading in
  `app/src-tauri/src/lib.rs` and `workerBridge.ts`; updated AMOLED true-black
  theme, `tableTheme.css`, `DataTable.tsx`, `UniversalSettingsModal.tsx`,
  `FocusWorkspace.css`, `WorkspaceViewTabs.css`, flush resizable
  `FocusToolDeck.tsx`, `BoardViewport.tsx`, `ProjectManager.tsx`, `App.tsx`,
  `HelpCenter.tsx`, `AnalysisGuide.tsx`, `ResultVisualizationPanel.tsx`,
  `SavedThermalResults.tsx`, `StudyManager.tsx`, `SolverSuitePanel.tsx`, and
  theme/deck tests.
- **Marketplace-ready Antigravity plugin, frozen worker & Startup Guide (`#8`):**
  - Added `$schema` to `antigravity-plugin/spike/plugin.json` (`0.5.7`), pure-stdlib
    `server/spike_runtime_discovery.py` + updated `server/spike_public_mcp.py`,
    and expanded `test_public_spike_plugin.py` (`8` tests).
  - Added `python/spike_core/public_mcp_bridge.py`, `--public-mcp` dispatch in
    `scripts/spike_worker_entry.py`, and PyInstaller `--hidden-import` in
    `scripts/build_packaged_worker.py`.
  - Fixed frozen `SPIKE_HOME` source-root resolution in
    `python/spike_core/gmsh_extension_runtime.py`.
  - Added `docs/GETTING_STARTED.md` (with `THIRD_PARTY_NOTICES.md`-aligned
    external-engine licenses and actual release asset names) and top Quick Links
    in `README.md`.
- Regenerated `helpReference.generated.json` & `helpControls.generated.json`
  and bumped all tracked versions to `0.5.7`.

## SPIKE desktop 0.5.6 — README visuals, workflow GIF, Help Center refresh & `SelectSearchLayer`

**Channel:** engineering preview (unsigned source preparation; not production
or physics-signoff qualified). Knowledgeable human numerical and firmware review
remains pending.

- **Verified UI visuals & animated workflow GIF (`app/public/help/v055/`):**
  embedded `spike-workflow-demo.gif` (`9` frames, `960×570`) and fresh real
  browser/component captures (`spike-v055-viewport`, `spike-v055-universal-search`,
  `spike-v055-select-search-crop`, `spike-v055-multiboard-autolink`,
  `spike-v055-emerge-examples`) with full provenance in
  `app/public/help/v055/manifest.json` in both `README.md` and the in-app Help
  Center.
- **`/help/emerge/` production asset fix:** copied
  `examples/emerge/gui_workflow/*.png` (`12` plots) into
  `app/public/help/emerge/` so `EMergeExamples.tsx` plots render cleanly in
  packaged builds.
- **`SelectSearchLayer` mounted live:** promoted `app/src/SelectSearchLayer.tsx`,
  `app/src/searchCategory.ts`, and `app/src/searchCategory.css` (Apache-2.0) and
  mounted `<SelectSearchLayer />` in `app/src/App.tsx` alongside
  `SelectSearchLayer.css`.
- **In-app Help Center refresh & regenerated inventories:** updated
  `HelpTopics.tsx`, `helpDemos.tsx`, `HelpCenter.tsx`, `AnalysisGuide.tsx`, and
  `app/scripts/test-help-workflows.mjs` for `Elmer FEM & Gmsh 5.0.0`,
  `EMerge 3.0.10 & Optycal 0.2.0`, `Multi-board Auto-Link`, `.spike` v3
  packages, CLI/110-tool MCP/Antigravity plugin, and `WayriCAD Quick Suite`
  matrix; regenerated `app/src/helpReference.generated.json` and
  `app/src/helpControls.generated.json`.
- Bumped package/UI/Tauri/Cargo/Python/CMake/plugin versions to `0.5.6`.

## SPIKE desktop 0.5.5 — macOS Intel Apple Clang + `libomp` release build fix

**Channel:** engineering preview (unsigned source preparation; not production
or physics-signoff qualified). Knowledgeable human numerical and firmware review
remains pending.

- Switched `.github/workflows/unix-release.yml` macOS dependencies from
  `brew install ninja libomp llvm` to `brew install ninja libomp` so
  `macos-15-intel` no longer builds LLVM from source and times out at `75 min`.
- Updated `scripts/build_unix_release.sh` on Darwin to use preinstalled Apple
  Clang (`/usr/bin/clang`, `/usr/bin/clang++`) with explicit Homebrew `libomp`
  CMake flags (`-Xpreprocessor -fopenmp`, `OpenMP_omp_LIBRARY`).
- Guarded bare `-fopenmp` compile/link options in `CMakeLists.txt`
  (`spike_enable_legacy_hpc`) with `if(NOT APPLE)` so Apple Clang uses
  `OpenMP::OpenMP_CXX` cleanly without unsupported `-fopenmp` errors.
- Bumped package/UI/Tauri/Cargo/Python/CMake/plugin versions to `0.5.5`.

## SPIKE desktop 0.5.4 — native `.spike` v3 pack, Elmer fix, polished docs & cleanup

**Channel:** engineering preview (unsigned source preparation; not production
or physics-signoff qualified). Knowledgeable human numerical and firmware review
remains pending.

### Highlights
- **Native `.spike` (`spike-project-package/v3`) standardization:** added
  `python/spike_core/spike_package_io.py` and `tests/python/test_spike_package_io.py`
  for round-trip-verified portable project archives and result bundles, ready for
  CLI `--out-spike` and MCP `out_spike_path` integration.
- **Six directly desktop-openable `.spike` v3 examples (`examples/packages/`):**
  - `mezzanine_power_si.spike` (`57 KB` / `12` members) — 2-board `8.5 mm`
    10-pin mezzanine Auto-Link, DC IR drop & GND bounce, SPI AC SI
  - `harness_power_si.spike` (`36 KB` / `12` members) — 2-board `22 AWG`
    `250 mm` 6-pin harness DC IR drop & differential CAN SI
  - `balanis_245ghz_inset_patch.spike` (`140 KB` / `12` members) — `2.45 GHz`
    inset-fed microstrip patch (`EMerge 3.0.10` + KiCad)
  - `patch_on_mast_structural_interference.spike` (`229 KB` / `13` members) —
    `2.45 GHz` patch + PEC mast/reflector STEP (`EMerge 3.0.10` + `Optycal 0.2.0`)
  - `usb_pd_buck_thermal_pi.spike` (`11 KB` / `11` members) — `20 V -> 5 V / 5 A`
    USB-PD buck PCB (`DC PI` + `SI` + thermal + `Gmsh 5` / `Elmer`)
  - `esp32_airflow_thermal.spike` (`1.58 MB` / `11` members) — public ESP32
    thermal and airflow reference
- **Multi-board Auto-Link:** deterministic connector/pin discovery, relation
  builder, CLI (`multiboard-autolink`, `multiboard-link`, `multiboard-pi-si`),
  MCP (`spike_multiboard_autolink`, `spike_multiboard_link`,
  `spike_multiboard_pi_si`), and one-click **Auto-Link Boards** / batch Apply UI.
- **Elmer FEM volumetric heat-source fix:** updated
  `python/spike_core/elmer/thermal_case.py` to emit material `Density` and
  convert volumetric heat generation `q (W/m^3)` to specific power `q / rho
  (W/kg)` so Elmer's `HeatSolve` matches `rho * Heat Source == q_val` (both
  `thermal` and `thermoelastic` modes verified with updated unit/live tests).
- **General repository cleanup & privacy gate closure:**
  - Replaced `README.md` with the streamlined `0.5.4` documentation (updated
    badges, `## Highlights`, `.spike` v3 package table, CLI/MCP quickstarts,
    external runtime license table, and Acknowledgements).
  - Updated `docs/PLATFORM_PACKAGES.md` (`0.4.0-alpha.1` / `Gamma` / `0.3.5` ->
    `0.5.4`) and `examples/README.md`.
  - Normalized `3` pre-existing `SigHarmonic` copyright headers to
    `Yawar B (wayri) and SPIKE contributors`.
  - Retired `scripts/multiboard_em_acceptance.py` and decoupled the `3`
    remaining `openems_suite` script imports (`run_interboard_field_capture.py`,
    `run_arduino_routed_em.py`, `validate_retained_em_field_scaling.py`).
  - Pruned `27` unlinked dated validation docs (`149.8 KB`) and removed the `13`
    pre-existing native-optics/particle paths (`93.8 KB`) plus their
    `docs/SUBSYSTEM_INDEX.md` entry so `check_private_research.py --repo D:\SPIKE`
    exits `0`.
- **Public Antigravity Plugin, refined CLI & MCP (`110` tools):**
  - Added `antigravity-plugin/spike/` (Apache-2.0, `plugin.json` `0.5.4`,
    `mcp_config.json` portable `${PLUGIN_ROOT}`, `rules/AGENTS.md`, `6` skills,
    `server/spike_public_mcp.py`, and prebuilt offline `458 kB` MCP App inspector
    at `app/dist/index.html` with zero `node_modules`).
  - Added `python/spike_core/{cli_refined,mcp_refined_tools,quick_suite_bridge}.py`
    and `docs/WAYRICAD_QUICK_SUITE_CAPABILITY_MATRIX.md`, wired into
    `python/spike_core/cli.py` (`package`, `engine`, `antenna`, `thermal-elmer`,
    `batch`, `quick-pi`, `quick-therm`, `quick-emerge`, `quick-si`,
    `quick-trace-z0`, `quick-multiboard`) and `python/spike_core/mcp_server.py`
    (`21` refined tools -> `110` total, `4` guided prompts, and
    `spike://engines`, `spike://examples`, `spike://package/<path>` resources).
  - Added `6` PyInstaller `--hidden-import` entries in
    `scripts/build_packaged_worker.py` for `spike_package_io`, `cli_refined`,
    `mcp_refined_tools`, `quick_suite_bridge`, `multiboard_autolink`, and
    `multiboard_autolink_cli`.
  - Aligned external-engine license strings across the plugin, CLI catalog, and
    matrix with `THIRD_PARTY_NOTICES.md` (`Gmsh` SDK GPL-2.0 / PyPI AGPL-3.0,
    `Elmer` GPL-2.0/LGPL-2.1, `EMerge` GPL-2.0, `Optycal` MIT beta).
- **Filled-GND-plane DC IR fix:** added `python/spike_core/filled_cell_regions.py`
  and `python/spike_core/track_junctions.py` plus spatial-indexed active-edge
  sweep clipping (`boundary_spatial_index.py`, `source_filled_boundary.py`,
  `filled_copper_path.py`, `local_mesh_controls.py`, `hybrid_mesh.py`) so holed
  filled copper planes aggregate connected trapezoid slabs per cell with exact
  area conservation and `O(B)` 1D boundary-interval conductance links (verified
  on real ZSWatch Dock/Watch & ESP32-ETH-IND boards to `~1e-17` residual; dense
  10–12L `67k`-pt planes remain an active optimization target).
- **External engine compatibility & licensing:** SPIKE host code, adapters, UI
  panels, and workflows are `Apache-2.0`. Optional external engines remain
  user-installed subprocesses (`Gmsh 5.0.0`, `Elmer FEM`, `EMerge 3.0.10`,
  `Optycal 0.2.0`) and are not redistributed inside installers.

## SPIKE desktop 0.5.3 — cross-platform Gmsh probe fix

**Channel:** engineering preview (unsigned source preparation; not production
or physics-signoff qualified). Knowledgeable human numerical and firmware review
remains pending.

- Switched `scripts/verify_extension_runtime.py` from `gmsh-probe` to the
  pure-Python offline `gmsh-probe-v2` probe (verifies `"profiles"` presence on
  Windows, Linux, macOS arm64, and macOS Intel without requiring a local Python
  3.11 bridge).
- Updated `python/spike_core/gmsh_extension_runtime.py` `dispatch()` so
  `gmsh-probe` returns a structured offline `completed` result (`available:
  false`) instead of an unhandled `ValueError` when `_interpreter()` finds no
  compatible bridge runtime.
- Carries forward the full `0.5.2` / `0.5.1` / `0.5.0` feature set and
  PyInstaller hidden-import fixes.

## SPIKE desktop 0.5.2 — packaging verification fix

**Channel:** engineering preview (unsigned source preparation; not production
or physics-signoff qualified). Knowledgeable human numerical and firmware review
remains pending.

- Updated `scripts/verify_extension_runtime.py` to remove the retired
  `spike.harness` probe and run deterministic offline probes against the
  retained bundled `spike.elmer-suite` (`elmer-probe`) and `spike.gmsh-suite`
  (`gmsh-probe`) extensions (no external engine binaries required on CI
  runners).
- Carries forward the full `0.5.1` / `0.5.0` feature set (Elmer FEM, Gmsh
  5.0.0/4.15.2, EMerge 3.0.10, Optycal 0.2.0, upgraded 3D viewport, Multi-Board
  Auto-Link, 5 curated Apache-2.0 examples/benchmarks, and `BUG-001..003`
  fixes).

## SPIKE desktop 0.5.1 — canonical squash preview release

**Channel:** engineering preview (unsigned source preparation; not production
or physics-signoff qualified). Knowledgeable human numerical and firmware review
remains pending.

- Republishes the full `0.5.0` feature set (Elmer FEM, Gmsh 5.0.0/4.15.2,
  EMerge 3.0.10, Optycal 0.2.0, upgraded 3D viewport, Multi-Board Auto-Link,
  5 curated Apache-2.0 examples/benchmarks, and `BUG-001..003` fixes) on a
  canonical `wayri` / GitHub `web-flow` squash commit so cross-platform
  `release.yml` publication checks succeed cleanly.
- Syncs `app/src-tauri/Cargo.lock` `spike-desktop` version to `0.5.1`.

## SPIKE desktop 0.5.0 — focused engineering preview

**Channel:** engineering preview (unsigned source preparation; not production
or physics-signoff qualified). Knowledgeable human numerical and firmware review
remains pending.

### Retained & upgraded capabilities
- **Elmer FEM (`extensions/elmer_suite/`, `python/spike_core/elmer/`):** opt-in
  SHA-256-pinned external `ElmerSolver` integration covering steady thermal,
  linear elasticity, electrostatics, and magnetostatics (SIF/VTU), backed by
  `vtu_field_bridge.py` (`Temperature`, `Displacement`, `Potential`, `AV`),
  `field_artifact_v2.py`, `process_memory_observation.py`, and bounded
  file-backed bulk artifacts (`extension_sdk/python/spike_extension_sdk.py`,
  `runtime_locations.py`, `sparselizard_process.py`).
- **Gmsh 5.0.0 opt-in meshing (`extensions/gmsh_suite/profile_v2.py`):** dual
  `4.15.2` / `5.0.0` SHA-256 manifest discovery (`pdel3d`, `rtree3d`, MSH 4.2)
  with external process isolation and zero bundled binaries.
- **EMerge & Optycal retained and refreshed:** `emerge_suite` (`gerber_source`,
  `README`, `spike-extension.json`), `optycal_suite` manifest sync, EMerge UI
  upgrades (`EMergeExtension`, `EMergeGerberImport`, `EMergeExamples`,
  `examples/emerge/gallery/`, `EMPrincipalPolarPlot`, `emPrincipalCuts`), and
  relocated local `pad_polygon` helper (no `openems_suite` dependency).
- **Upgraded 3D viewport & minimalist UI polish:** `elmerMultiFieldScene`,
  `ViewportVizController`, `fieldAppearanceControls` (CAD-over-field and
  6-plane/box clipping), `studioLighting`, `vectorGlyphLayer`,
  `meshQualityOverlay`, `oitPipeline`, `scientificColormaps`,
  `ScientificColorbar`, `RightPanelTabRail`, `ViewportHudPill`,
  `commandHistory`, `commandRegistry` (`5` menus, max depth `4`),
  `SelectSearchLayer.css` dropdown border fix, expanded Apache-2.0 icon set
  (`226` exports), and Phase D CSS grid fixes.
- **Multi-board Auto-Link & connector/pin workflow:** clean-room
  `multiboard_autolink.py` and `multiboard_autolink_cli.py` wired into CLI
  (`multiboard-autolink`, `multiboard-link`, `multiboard-pi-si`), MCP stdio
  (`spike_multiboard_autolink`, `spike_multiboard_link`,
  `spike_multiboard_pi_si`), and UI (`multiboardAutolinkUi.ts`,
  `AssemblyConnectorLinks.tsx`, `ConnectorGraphEditor.tsx`, batch Apply via
  `AssemblyBoardManagers.tsx`).
- **Curated Apache-2.0 examples & public benchmarks:** added
  `examples/multiboard/mezzanine_power_si/` (`8.5 mm` 10-pin mezzanine IR drop
  + SPI AC SI), `examples/multiboard/harness_power_si/` (`22 AWG` `250 mm`
  6-pin harness IR drop + differential CAN AC SI), and
  `examples/public_benchmarks/` (`balanis_245ghz_inset_patch`,
  `patch_on_mast_structural_interference`, `opensource_usb_pd_buck_pcb`).
- **Extension schema & subprocess environment fixes:** `ExtensionManifest` and
  `extension_workflows.py` accept `capabilities`, `ipc`,
  `runtime_requirements`, `solver_domains`, and `role`; fixed
  `external_engine_catalog(refresh=...)`, `ProcessExtension.invoke()` env
  forwarding (`SPIKE_GMSH5_MANIFEST`, `SPIKE_ELMER_HOME`, `SPIKE_HOME`,
  `SPIKE_SCRATCH_ROOT`, `SPIKE_RUNTIME_ROOT`, `PYTHONDONTWRITEBYTECODE`), and
  `sparselizard_process._adapter_environment()`. Retained extensions:
  `elmer_suite`, `gmsh_suite`, `emerge_suite`, `optycal_suite`, `mcad-export`
  (`Apache-2.0`), `odb-import` (`Apache-2.0`), and `net-inventory`.

### Focused pruning
- Removed `7` experimental non-core extensions (`palace_suite`, `openems_suite`,
  `su2_suite`, `calculix_suite`, `xyce_suite`, `converter-analysis`,
  `harness-engine`), obsolete extension scripts/tests, `30` incomplete UI
  panels, and `10` stale root development/experiment items.
- Kept the `13` pre-existing tracked native-optics/particle backend paths
  unchanged in this release pass.

### Licensing & external runtime policy (zero-conflict lightweight release)
- All SPIKE host code, adapters, UI panels, and workflows carry `Apache-2.0`
  notices.
- External third-party engine runtimes are **NOT redistributed** inside SPIKE
  Windows/Linux/macOS installers — keeping packages lightweight and free of
  AGPL-3.0 / proprietary Intel MKL EULA redistribution conflicts. Users install
  optional engines separately as isolated external subprocesses:
  - `EMerge 3.0.10`: `GPL-2.0-or-later` (runtime venv pulls external deps such
    as AGPL-3.0 `gmsh`/`sparta-solver` and proprietary Intel MKL/OpenMP).
  - `Optycal 0.2.0`: `MIT`.
  - `Gmsh 5.0.0`: PyPI wheel `AGPL-3.0-or-later` / standalone SDK
    `GPL-2.0-or-later`.
  - `Elmer FEM`: `GPL-2.0-or-later` / `LGPL-2.1`.

---

## SPIKE desktop 0.3.0 — community engineering preview

**Channel:** community engineering preview for testing. The current-source
Windows MSI is unsigned and requests all-user privileges. Its size, SHA-256,
package contents, and validation limits are recorded in
`docs/RELEASE_0_3_0_VERIFICATION.md`. An NSIS installer is unavailable for
this build. No PI/SI/thermal/EM solver is promoted to production or
engineering-signoff qualification by this release.

- Adds a managed extension browser for local ZIP/directory packages with
  manifest preview, permission review, install/update, and managed removal.
  Installed capabilities appear in a shared Extensions menu and ribbon.
- Adds optional EMerge board SI/S-parameter and relative radiation workflows,
  plots, sampled 3D patterns, probing, and EMI bench visualization. The HF / SI
  ribbon selects EMerge for two-port S-parameters only when its trusted runtime
  reports that capability. These solver results remain unvalidated.
- Expands contextual help and the floating analysis guide with EMerge and
  internal-solver steps, highlighted controls, and suggested next actions.
- Adds project studies and ordered PI, SI, thermal, and EM cases; each case
  retains its setup and any captured result. Project files can now be saved as
  a separate result-free copy or a standalone result snapshot. Older project
  packages offer an explicit v3 upgrade that preserves the source file.
- Adds assembly-aware board occurrence selection and explicit direct-connector
  and cable-harness planning. PI, thermal, and EM requests bind one selected
  active-design board occurrence; multi-board SI uses explicit board jobs.
  These are analysis-scope and persistence changes, not coupled multi-board
  field physics.
- Adds optional loopback-only local LLM/MCP setup for reviewed desktop study
  and workspace actions. The bridge is opt-in and tool availability does not
  execute a solver or establish numerical validity.
- Refreshes dock controls, result tools, in-app Help Center topics, and the
  checked-in user guides for the current interface. Solver qualification,
  clean-machine installation, numerical human review, and fresh 0.3.0
  release evidence remain separate gates; the recorded verification predates
  the current source changes.

## SPIKE desktop 0.2.13 — engineering preview

**Channel:** unsigned engineering preview; not production or physics signoff qualified.

- Adds an in-app Python workspace with script open/save, run/stop, bounded
  output, board/result context, worker automation, and checked field publishing.
- Adds design-bound external analysis results through the extension SDK,
  result viewer, project history, and reports; external packages can be
  explicitly trusted for the current session.
- Improves PI/SI result presentation and input editing, loaded SI/NEXT/FEXT
  controls, thermal boundary/input workflows, viewport fields, navigation,
  layer visibility, and result-panel recovery.
- Includes experimental numerical changes. External and internal solver
  output still requires model-specific validation and knowledgeable human
  review before engineering signoff.


## Development — result display and probe workspace

- Geometry-based smooth fields replace blurred scalar overlays; connected
  face contours, raw-face cursor mapping, and opaque-surface depth checks
  improve the PI/SI result views.
- Probe tables support unit-aware calculated rows, stable references,
  project persistence, and CSV export with visible calculation errors.
- Result controls, probe tables, and trace plots can detach into separate
  native windows. Main-workspace state remains authoritative.
- These are source changes. Native multi-monitor interaction and installed
  release acceptance have not been verified by this change.

## SPIKE desktop 0.2.11 — integrated engineering preview

Release candidate: 2026-09-07. Unsigned preview; not production/signoff qualified.

- Persistent minimized workspace ribbon, viewport navigation fixes, via stress
  maps in results/reports, and per-board independent SI batch setup/results export.
- Thirty-board data admission, four-board placement/harness regression coverage,
  whole-batch SI preflight, and bounded streamed Marble connection evidence.
- Owned SPICE workspace selection, loaded NEXT/FEXT, explicit N-port reduced
  networks, measured Touchstone processing and constrained RLC resonance fits.
- Bounded conforming-mesh/refinement tools and experimental external field/CFD
  integrations. Installed external dependencies remain separately required.
- Cross-board three-mesh stability FAILED its acceptance threshold. General
  assembly field physics, four-Marble end-to-end performance, measured thermal
  correlation and arbitrary enclosure production readiness are NOT qualified.

See docs/RELEASE_0_2_11_VERIFICATION.md for package and verification status.

## SPIKE desktop 0.2.10 — portable save and result workflows

**Release date:** 2026-09-06  
**Channel:** unsigned engineering preview; physics qualification unchanged

- Integrates native project state, results and imported visual artifacts with
  manifest-bound reads, canonical design retention and result-file loading.
- Includes accumulated table, staged-import, MCAD and owned-engine workflow fixes.
- Refreshes contextual help and rejects active/external restored SVG content.
- Fixes the rejected 0.2.9 frontend snapshot path and serializes installer builds.

Final local deployment evidence: `docs/RELEASE_0_2_10_VERIFICATION.md`.

## SPIKE desktop 0.2.9 — integrated workflow preview

**Release date:** 2026-09-06  
**Channel:** unsigned engineering preview; no production/signoff promotion

- Integrates tabular PI/SI inputs and the owned-SPIKES circuit workbench.
- Corrects owned-SPICE execution entitlement and heavy-job serialization.
- Adds named-solid MCAD assembly export and digest-checked native artifact saving.
- Includes current importer and bounded thermal reference development, with
  explicit geometry/runtime/correlation limitations retained.

Exact build, installation and capability boundaries:
`docs/RELEASE_0_2_9_VERIFICATION.md`. General PCB thermal, arbitrary SI extraction
and measured PI/SI/thermal signoff are not established by this release.

## SPIKE desktop 0.2.8 — tabular analysis inputs

**Release date:** 2026-09-05  
**Channel:** unsigned engineering preview; physics qualification unchanged

- PI sources/sinks, independent batch entries and explicit-return terminals now
  use compact single-row input tables. Pad/waveform details expand per row.
- SI sources/aggressors and receivers use grouped endpoint tables with explicit
  1-based ports, model parameters and IBIS binding controls.
- PI/SPICE edits participate in unsaved-project protection. The SPICE assistant
  exposes the reviewed owned-engine route with explicit probes and JSON export.
- Rebuilt from the integrated source checkpoint. Source-level solver additions
  do not imply qualified desktop field workflows or production signoff.

0.2.7 did not contain the PI table UI; this release is the first delivery of it.
Exact installer evidence and later unshipped source drift are recorded in
`docs/RELEASE_0_2_8_VERIFICATION.md`. Installation is pending; 0.2.7 remains installed.

## SPIKE desktop 0.2.7 — integrated stability preview

**Release date:** 2026-09-05  
**Channel:** unsigned engineering preview; physics qualification unchanged

- Includes the 0.2.6 stability repairs and subsequent unified board/component
  visibility policy, category-filter fallbacks and actionable loader errors.
- Includes verified embedded-source identities for native boards inside assembly
  exchange packages, integrated help, and experimental ODB++/harness imports.
- Rebuilds the packaged CPython 3.12 worker, native libraries, extension hosting
  and release probes from the current source; refreshes the generated help index.
- The source qualification also covers the latest bounded structured thermal
  reference work; its standalone runner is not a new desktop workflow. This does
  not establish full-board CHT/electrothermal, SI or PI signoff qualification.

Exact build, tests and local installation evidence is maintained in
`docs/RELEASE_0_2_7_VERIFICATION.md`. The archived 0.2.6 candidate is unchanged.

## SPIKE desktop 0.2.6 — stability update

**Release date:** 2026-09-05  
**Channel:** unsigned engineering preview; physics qualification unchanged

- Correct GLB loading for extensionless verified board/component Blob URLs.
- Preserve exact source bytes during Windows package save and Save As.
- Reset stale package, assembly, models and results on new-board import.
- Resolve wildcard copper selectors against the physical 2–32 layer stack.
- Retain legacy KiCad layers marked `hide` in visual exports; source visibility
  no longer silently removes back copper from the layer manager's artifacts.
- Restore readable full-width preflight warning cards.
- Replace repeated full-scene component-pick scans with one indexed pass and
  avoid needless material invalidation during selection/visibility updates.
- Includes the current topology/workflow work present in the source tree;
  experimental solver capabilities retain their existing qualification limits.

The supported Windows worker uses the repository's pinned CPython 3.12 runtime,
ABI-matched geometry extension and owned SPIKES circuit library. System-Python
3.11 test failures are not representative of this packaged runtime. Exact
installer and installed-image evidence is recorded separately after verification.

## SPIKES 0.3.0-beta.1 bounded engine candidate

**Release date:** 2026-09-05  
**Status:** unsigned, experimental circuit-engine beta candidate

- CLI, Python package, built-in library metadata, and the engine-release
  builder now share one engine version source.
- At the time of this engine candidate, the SPIKE desktop was separately
  versioned at 0.2.5. This engine version does not promote desktop or PCB-physics
  capabilities.
- The beta label covers the reviewed bounded engine interfaces accumulated in
  the alpha series. It does not claim complete SPICE3/IBIS coverage, arbitrary
  PCB physics, physical-HIL certification, or production qualification.
- A public offline readiness probe verifies circuit-package hashes,
  layout-scoring process declarations, and the verification-only native
  adapter boundary before examples are run.

## 0.3.0-alpha.4 OSDI 0.4/BSIM and evidence-gated preview

**Release date:** 2026-08-31  
**Status:** unsigned circuit-engine engineering preview

- The native OSDI 0.4 loader now supports descriptor parameter metadata,
  case-insensitive aliases, typed model/instance assignments, simulator
  parameters, Verilog-A logging, the reference-node sentinel, DC residual and
  Jacobian evaluation, reactive charge, and noise callbacks.
- Official Berkeley BSIM-BULK 107.2.1 and BSIM-CMG 112.1.0 Verilog-A releases
  were compiled with a hash-pinned OpenVAF-reloaded build. Native tests execute
  both model families and require an active `corl` noise source with
  `TNOIMOD=1`. The compiled modules ship with their ECL-2.0 license and notice.
- Fixed-step backward-Euler OSDI transient execution and native noise-source
  decomposition are executable. General OSDI multistep history and a complete
  output-referred AC noise solve remain open.
- Behavioral analysis accepts arbitrary validated tone sets and evaluates
  frequency-dependent first-, second-, and third-order Volterra mixing terms.
  This remains a bounded memoryless reference, not a general HB/PSS engine.
- SPICE input adds `.func`, `.ac`, scalar `.temp`, capacitor/inductor `IC=`,
  and `.tran ... UIC` execution. The complete SPICE3 grammar is not claimed.
- A nine-case equal-model DC/transient corpus now covers ideal PWM buck, passive
  RF RLC ringing, and a fixed-speed motor-armature electrical surrogate across
  SPIKES, ngspice, and LTspice. All 27 engine/case results pass declared
  accuracy tolerances; results do not establish performance superiority.
- A fail-closed physical-HIL evidence gate requires a named target and fixture,
  exact firmware/solver hashes, calibration, raw cross-clock traces, zero
  deadline misses, bounded p99.999 latency/jitter, physical fault injection,
  and independent signed attestation. No physical certification is claimed on
  this host because those external artifacts were not supplied.
- Production vendor GaN, SiC, IGBT, and thyristor qualification remains blocked
  pending redistribution rights, selected model cards, device validity
  envelopes, and vendor or laboratory golden data.

## 0.3.0-alpha.3 native sparse/WBG/OSDI isolation preview

**Release date:** 2026-08-31  
**Status:** unsigned circuit-engine engineering preview

- Nonlinear BE/BDF2 transient now assembles sparse analytic Jacobians directly,
  reuses symbolic ordering, and performs numeric-only refactorization as
  switching/device values change. The embedded companion solve uses the same
  sparse path.
- The bounded native GaN HEMT/SiC MOSFET model now integrates conservative
  terminal charge and an explicit electrothermal state in BE/BDF2 transient.
- Biased noise accepts validated complex source correlations, and a bounded
  frequency-dependent one-tone Volterra reference computes first-, second-,
  and third-harmonic kernels.
- OSDI 0.3 devices can register directly with the C++ DC MNA kernel. A separate
  Windows AppContainer worker route runs hostile-marked OSDI DC evaluations
  with zero network capabilities, staging-directory ACL confinement, Job
  memory/process limits, and digest-bound binaries. Filesystem and socket denial
  probes pass in the retained qualification report.
- SPICE physical-line continuation is supported with source-located fail-closed
  diagnostics. The executable corpus adds first-party CC0 converter, RF, and
  fixed-speed motor-armature fixtures.
- Complete SPICE3 compatibility, production BSIM/IGBT/thyristor/vendor compact
  models, OSDI transient/noise callbacks, deterministic WCET, physical I/O,
  and hardware HIL certification remain open; competitive-superiority claims
  remain prohibited.

## 0.3.0-alpha.2 SPIKES native console/dashboard SDK preview

**Release date:** 2026-08-31  
**Status:** unsigned circuit-engine engineering preview

- Added the compiled `spikes_console` application and reusable
  `spikes_dashboard` C++ static library on top of the persistent native
  transient session.
- Console projects can declare electrical, electrothermal, and saturating-
  magnetic elements; toggleable source controls; and live voltage, current,
  power, temperature, dissipation, and aggregate failure-margin probes.
- The dashboard provides bounded rolling histories, ASCII trends, CSV capture,
  runtime probe attachment, checkpoint/restore, scripted runs, continuous
  stepping, and best-effort wall-clock pacing.
- The additive ABI-v1 persistent-session surface now exposes element terminal
  voltage, completing native V/I/P probe evaluation without reconstructing a
  result object. The explicit Python bridge feature-detects the symbol.
- The engineering-preview bundle now automatically includes the console,
  C ABI DLL/import library, native core/dashboard static libraries, and public
  C/C++ headers when built from a complete native output directory.
- Native dashboard, scripted-console, persistent C ABI, and the 22-test pinned
  Python ABI suite pass. Hard-real-time/HIL, complete SPICE3 parity, hostile-
  code safety, and competitive-superiority claims remain prohibited.

## 0.3.0-alpha.1 SPIKES nonlinear/DAE Wave 6 engine preview

**Release date:** 2026-08-31  
**Status:** unsigned circuit-engine engineering preview

- The native C++ transient kernel adds a charge-control dynamic diode with
  junction capacitance and reverse-recovery state, a coupled
  `R(T)-Rth-Cth` electrothermal resistor, and a smooth flux-linkage saturating
  inductor. The devices support backward Euler, variable-step BDF2, persistent
  state, analytic Jacobians, and the nonlinear BDF2/BE embedded-LTE path.
- Behavioral expressions add bounded differentiable `TABLE`, `URAMP`, `U`,
  `SGN`, `FLOOR`, `CEIL`, `INT`, and modulo semantics. Diode `KF`/`AF`
  parameters feed frequency-dependent biased 1/f noise alongside resistor
  thermal and diode shot noise.
- Native OSDI 0.3 DC callbacks remain out of process. Windows workers are now
  created suspended and assigned to the Job Object before user-code execution;
  hostile-code mode remains disabled because filesystem and network isolation
  are not implemented.
- Pinned OpenVAF 23.5.0, Icarus 14 development, Verilator 5.051, and GHDL
  6.0.0 toolchains pass their first-party qualification fixtures.
- The staged CC0 16/500/2,000-section equal-model corpus records five cold and
  five warm process-inclusive runs plus peak memory for SPIKES and ngspice 46.
  Accuracy is exact in the declared scalar metrics. SPIKES uses less peak
  memory but is slower on every ladder, so competitive performance claims
  remain prohibited.
- This preview does not claim complete SPICE3 compatibility, BSIM/vendor model
  qualification, WBG charge/thermal transient support, hostile-code safety,
  hard real-time/HIL qualification, or superiority over another simulator.

## 0.2.0-alpha.5 bounded DDR/SerDes SI workflow (Windows package 0.2.4)

- Dedicated DDR/GDDR and SerDes-family suite entries now open the executable
  geometry-derived channel workbench with family-specific bit-rate and frequency
  presets, explicit board net, P/N mate, reference net/layer, and fail-closed
  piecewise-pair tolerance controls.
- The independent bounded solver now accepts connected constant-width same-layer
  planar trace chains, records bend evidence while explicitly omitting bend
  discontinuity physics, and supports a conservative two-route coupled model.
- Differential pairs use an orthonormal four-port mixed-mode transform and expose
  a differential two-port, S-parameters, TDR/TDT, NEXT/FEXT, and a deterministic
  normalized NRZ eye. Native bounded charts and JSON/offline SVG-HTML export are
  available in the desktop workbench.
- The selected suite and latest bounded result survive project save/reopen.
- This remains an unsigned engineering preview. Vias, launches, packages,
  connectors, full loss/roughness models, Tx/Rx IBIS binding, CDR/equalization,
  jitter/PAM4, licensed protocol limits, independent correlation, measured
  VNA/TDR evidence, compliance and production/signoff qualification remain open.

## 0.2.0-alpha.4 performance hotfix (Windows package 0.2.3)

**Release date:** 2026-08-30  
**Status:** unsigned engineering preview; installed for the current Windows user

- Large-board PI/SI topology derivation now indexes pads by component once.
  The regression fixture extracts both topologies for 4,000 components and
  16,000 pads in about 235 ms instead of performing component-by-pad scans.
- 2D selection and hover-probe picking use a board-feature bounds index rather
  than scanning components, pads, vias, tracks, and zones on every pointer
  query.
- Dense result surfaces now enforce explicit 60,000/120,000 display-triangle
  budgets and compute face Z extents once per datum. Complete solver values
  remain retained for numerical tables, storage, and export.
- Transient playback materializes only the field being displayed and keeps a
  four-entry frame cache. A 25,000-sample selected field materializes in about
  5 ms on the development host; a repeated frame is returned from cache.
- Report visualization payloads are substantially smaller, transient extrema
  are computed directly from compact values, and report fingerprints no longer
  stringify entire project/board/result object graphs.
- Repeated assembly/selector GLTF instances share a bounded decoded-scene
  cache. Copper/via procedural construction pools reusable geometry, and exact
  pick proxies take ownership of pre-batch geometry instead of cloning every
  track, pad, and zone.
- `BoardViewport` is memoized; thermal conversion and viewport callbacks keep
  stable identities across resource-telemetry renders. Selection and hover no
  longer invalidate the complete 3D picking index.
- The artificial viewport ceiling is now 60 FPS for standard scenes, 45 FPS
  for large scenes, and 30 FPS only beyond 250,000 scene/result objects.
- TypeScript, focused parser/topology/result/report/viewport checks,
  architecture checks, and the production Vite build pass.
- The current-user NSIS installer is 87,441,428 bytes with SHA-256
  `4fde49432520a677034fa525f5910aa7ca497e5c721495e6980e6bba691fc3c8`.
  The installed and release executables match at SHA-256
  `f64973b1d24c4f97c3d3de0d9940aca7a5f16ab03617113d6ab87cd02e13c0f9`;
  the installed worker reports `ready` / `0.2.0-alpha.4`, the Start Menu
  target is corrected, and a bounded five-second launch smoke passes.
- This hotfix improves bounded interactive rendering but does not yet qualify
  1M/10M file-backed LOD, binary native artifact streaming, or packaged p95
  performance on every user board. Physics/signoff qualification is unchanged.

## 0.2.0-alpha.3 engineering preview (Windows package 0.2.2)

**Release date:** 2026-08-30  
**Status:** unsigned engineering preview; installed for the current Windows user

- SPIKES now includes a native damped-Newton adaptive transient path for
  diode/smooth-switch circuits, BE companion solves for trapezoidal/BDF2 LTE
  control, scaled rejection, and rollback/retry on nonlinear failure.
- Behavioral expressions add guarded relational logic, lazy `IF`, power and
  engineering functions. Fail-closed deck analyses now cover biased device
  noise, adjoint sensitivity, and bounded two-tone distortion/nonlinear
  small-signal workflows.
- The native OSDI 0.3 preview executes bounded out-of-process DC
  setup/evaluate/residual/Jacobian callbacks with digest binding and
  crash/non-finite rejection; hostile-code mode remains disabled pending an
  OS-enforced isolation boundary.
- Windows engine/SDK, portable desktop, NSIS, and MSI preview packages carry
  integrity manifests and fresh qualification evidence. They are unsigned;
  MSI ICE validation was suppressed because Windows Installer was unavailable
  on the build host, so NSIS is the preferred installer.
- Non-demo KiCad boards now derive bounded, digest-verified board/component
  GLB scenes while procedural proxies remain available during load or failure.
- Raw board import, project-package board reopen, and bundled-board parsing run
  outside the UI thread.
- Large-result hover and click selection use spatial indexes; unchanged result
  overlays survive telemetry renders; large procedural scenes pool materials.
- Layer Manager uses the canonical physical stackup and shows the complete
  17-layer fixture as 6 copper, 5 dielectric, and 6 finish layers.
- The dual-mode preview artifacts are `NotSigned`: NSIS SHA-256
  `d14139db1de7b24be5bcbec31e24f128baa91c5fb095ded0539b33c05f492386`
  and MSI SHA-256
  `3f239fd0390ff35c6643607156df730972033cac94222bbdd7794d7a21cd0c94`.
  A current-user-only NSIS helper (SHA-256
  `76996fd705b5d4b6adf9f12e450f74b1ab765f473964bf07e40517c6041e8553`)
  installed the preview without weakening the signed-production gate.
- The installed executable exactly matches the release executable at SHA-256
  `85a32d8deacadb449f647c8bb0963249eaa0ec06733d01bb547ce97a78a1ddc4`;
  its packaged worker reports `ready` and `0.2.0-alpha.3`. A five-second
  installed launch/stay-running smoke passes.
- Physics qualification is unchanged. PI and SI signoff claims remain gated,
  and packaged real-board p95 plus million-point/file-backed LOD acceptance is
  still pending.

## 0.2.0-alpha.2 engineering preview (Windows package 0.2.1)

**Release date:** 2026-08-30  
**Status:** unsigned engineering preview; installed for the current Windows user

- Built MSI and NSIS installers from the current tree and installed the NSIS
  current-user package at `%LOCALAPPDATA%\Programs\SPIKE`.
- Packaged-worker verification passes all 1,084 declared file hashes, 15/15
  native benchmarks, and 8/8 source/package runtime-parity checks. The installed
  desktop executable exactly matches the release executable.
- Installed-image Wave 1 automation passes 21/21 checks. Human clean-machine,
  signing, upgrade, uninstall, file-association, and pixel-review evidence is
  still pending.
- PI remains an approximate/experimental engineering workflow: the production
  PI gate is intentionally blocked at 2/8 until six numerical workflows have
  independent/measured validation.
- SI provides protocol setup, custom declarative suite authoring, Channel Tree,
  and Touchstone inspection. Geometry-derived S-parameters/TDR, NEXT/FEXT,
  eyes/BER/jitter, and protocol compliance are not release-ready.
- HTML reports no longer carry the redundant multi-megabyte Plotly payload;
  result visibility and report/live coordinate orientation regressions are
  fixed and covered by focused tests.

This version is suitable for evaluation and workflow development. It must not
be represented as a signed production release or physics-signoff tool.

## SPIKE v0.1.6.0 Release Notes

## Agent Identity & Operational Protocols Release

**Release Date:** 2026-02-07  
**Version:** 0.1.6.0  
**Status:** ✅ COMPLETED

---

## 🎯 Release Objectives

This release establishes the foundational architecture and operational protocols for Project SPIKE, a world-class SI/PI/Thermal multiphysics suite designed to surpass Ansys/HyperLynx.

### Completed Objectives

✅ **Agent Identity Establishment**
- Defined Lead Systems Architect persona with 20+ years EDA experience
- Established Zero-Hallucination Policy (scientific literature only)
- Set HPC mindset standards (SIMD, OpenMP, async execution)

✅ **Directory Structure Creation**
- Professional Core-Shell architecture
- C++ kernel modules (PEEC, Thermal, Math)
- Python shell modules (GUI, Viz, I/O)
- Infrastructure support (aether_boot.py)

✅ **Session State Tracking**
- Implemented `ccd_tracker.json` for milestone tracking
- Comprehensive session logging

✅ **Build System Foundation**
- CMake configuration with C++20 standard
- HPC-grade optimization flags (AVX2, OpenMP, LTO)
- Modular library structure

---

## 📦 Deliverables

### Documentation
- **README.md** - Project vision and architecture overview
- **ARCHITECTURE.md** - Detailed solver algorithms and data flow
- **DEVELOPMENT.md** - Setup guide, coding standards, troubleshooting
- **RELEASE_NOTES.md** - This file

### Build System
- **CMakeLists.txt** - Professional CMake configuration
  - C++20 standard
  - Eigen3 integration
  - OpenMP parallelization
  - MSVC/GCC/Clang support
  - AVX2 SIMD optimization

### Infrastructure
- **infra/aether_boot.py** - Python environment bootstrap
  - Virtual environment creation
  - Dependency installation (wxPython, PyVista, NumPy)
  - Cross-platform support (Windows/Linux)
  - Validation utilities

### C++ Kernel (Stubs)

#### PEEC Solver
- **src/peec/peec_solver.hpp** - Interface with complete API documentation
- **src/peec/peec_solver.cpp** - Stub implementation
- Features:
  - `Filament` and `Patch` geometry structures
  - Partial inductance calculation (volume integration)
  - Resistance and capacitance extraction
  - MNA system solver
  - Frequency sweep support

#### Thermal Solver
- **src/thermal/thermal_solver.hpp** - FEM solver interface
- **src/thermal/thermal_solver.cpp** - Stub implementation
- Features:
  - Steady-state heat equation solver
  - Transient thermal analysis
  - Material property definitions (Copper, FR4)
  - Boundary conditions (Dirichlet, Neumann, Convection, Radiation)

#### Math Utilities
- **src/math/sparse_solver.hpp** - Sparse linear algebra
- Features:
  - SparseLU for general systems
  - Conjugate Gradient for SPD systems
  - Template-based design for flexibility

### Python Shell

#### GUI
- **python/gui/main.py** - wxPython Ribbon UI
- Features:
  - RibbonBar with 5 tabs (Home, PI Analysis, SI Analysis, Thermal, Reports)
  - AUI docking manager for panels
  - 3D Viewport placeholder
  - Properties panel placeholder
  - Log console placeholder

#### Package Structure
- **python/__init__.py** - Main package
- **python/gui/__init__.py** - GUI subpackage
- **python/viz/__init__.py** - Visualization subpackage
- **python/io/__init__.py** - I/O subpackage

---

## 🏗️ Architecture Highlights

### Core-Shell Performance Model

```
┌─────────────────────────────────────┐
│     Python Shell (UI/Viz)           │
│  wxPython | PyVista | KiCad API     │
└──────────────┬──────────────────────┘
               │ nanobind (Zero-Copy)
┌──────────────┴──────────────────────┐
│     C++ Kernel (Solvers)            │
│  PEEC | Thermal FEM | Math Utils    │
│  OpenMP | SIMD | Custom Allocators  │
└─────────────────────────────────────┘
```

### Key Design Principles

1. **Zero-Hallucination Policy**
   - All physics models from peer-reviewed literature
   - References: Ruehli (PEEC), Zienkiewicz (FEM), Taflove (FDTD)

2. **HPC Performance**
   - O(n log n) algorithms preferred
   - SIMD vectorization (`#pragma omp simd`)
   - Multi-core parallelism (OpenMP)
   - Cache-friendly data structures

3. **Professional Standards**
   - Industry-grade code quality
   - Comprehensive API documentation
   - Modular, testable design

---

## 🚀 Quick Start

### 1. Initialize Python Environment

```powershell
cd <SPIKE-checkout>
python infra/aether_boot.py --init
```

### 2. Activate Environment

```powershell
# Windows PowerShell
.\aether_env\Scripts\Activate.ps1

# Linux/macOS
source aether_env/bin/activate
```

### 3. Run GUI (Stub)

```powershell
python -m python.gui.main
```

You should see the SPIKE Ribbon UI with placeholder panels.

---

## 📊 Project Status

### Current Version: v0.1.6.0 ✅
- Agent identity and protocols established
- Architecture documented
- Build system configured
- Directory structure created
- C++ and Python stubs implemented

### Next Version: v0.1.7.0 (Planned)
- CMake nanobind integration
- PEEC volume integration kernel implementation
- PyVista 3D viewport integration
- KiCad pcbnew API bridge

### Future Versions
- **v0.1.8.0:** KiCad geometry extraction (Zones → Filaments)
- **v0.2.0.0:** First functional DC IR-drop solver with Ribbon UI

---

## ⚠️ Known Issues

### Lint Errors (Expected)
The C++ files show lint errors because Eigen3 is not yet installed. These will be resolved when dependencies are installed in v0.1.7.0.

**Affected Files:**
- `src/peec/peec_solver.hpp`
- `src/peec/peec_solver.cpp`
- `src/thermal/thermal_solver.hpp`
- `src/thermal/thermal_solver.cpp`

**Resolution:** Install Eigen3 via package manager (vcpkg, apt, brew)

### Stub Implementations
All C++ solver methods throw `std::runtime_error("Not yet implemented")`. This is intentional for v0.1.6.0. Full implementations will be completed in v0.1.7.0.

---

## 📚 References

### Scientific Literature
1. **Ruehli, A. E. (1974).** "Equivalent Circuit Models for Three-Dimensional Multiconductor Systems." *IEEE Trans. Microwave Theory Tech.*

2. **Antonini, G., et al. (2003).** "PEEC Modeling of Lightning Protection Systems and Coupling to Coaxial Cables." *IEEE Trans. EMC.*

3. **Zienkiewicz, O. C., Taylor, R. L. (2000).** "The Finite Element Method: Volume 1 - The Basis." *Butterworth-Heinemann.*

4. **Taflove, A., Hagness, S. C. (2005).** "Computational Electrodynamics: The Finite-Difference Time-Domain Method." *Artech House.*

### Technical Standards
- **IPC-2152:** Current carrying capacity in PCB design
- **CISPR 32:** Electromagnetic compatibility of multimedia equipment

---

## 🎓 Development Standards

### C++ Standards
- **C++20** features (concepts, ranges, coroutines)
- **Eigen3** for linear algebra
- **OpenMP** for parallelism
- **Doxygen** documentation

### Python Standards
- **PEP 8** style guide
- **Type hints** for all functions
- **Google-style** docstrings
- **nanobind** for C++ bindings (v0.1.7.0+)

### Performance Guidelines
- Algorithmic complexity: O(n log n) > O(n²)
- Memory: Cache-friendly, SIMD-aligned
- Concurrency: UI never blocks on solver threads
- Profiling: Use perf (Linux) or VTune (Windows)

---

## 👥 Team

**Agent Persona:** Lead Systems Architect  
**Experience:** 20+ years at top-tier EDA firms (Ansys, Cadence, Mentor)  
**Expertise:** C++20, High-Performance Python, Computational Electromagnetics

---

## 📝 License

[To be determined]

---

## 🔗 Additional Resources

- **Project Root:** `<SPIKE-checkout>`
- **Session Tracker:** `ccd_tracker.json`
- **Architecture Docs:** `ARCHITECTURE.md`
- **Development Guide:** `DEVELOPMENT.md`

---

**SPIKE v0.1.6.0** - Building the future of SI/PI/Thermal analysis 🚀
