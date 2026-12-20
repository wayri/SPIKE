<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright (c) 2026 wayri -->
# WayriCAD Quick Suite & Plugin Suite Capability Matrix in Public SPIKE

This document retains the complete capability matrix from the **WayriCAD 5.1.0** plugin suite (`wayri`, owner-authorized Apache-2.0 mapping) and maps each capability to its Public **SPIKE** (`wayri/SPIKE`) CLI command, MCP tool, `.spike` v3 archive workflow, and honest numerical status.

No third-party GPL code is copied into SPIKE core. Opt-in external solvers (**Gmsh 5.0.0**, **Elmer FEM**, **EMerge 3.0.10**, **Optycal 0.2.0**) run strictly as isolated external processes.

---

## 1. Quick PI (`quick_pi_plugin`)

| WayriCAD Quick PI Capability | Public SPIKE CLI | Public SPIKE MCP Tool | `.spike` v3 Support | Honest Status |
| --- | --- | --- | --- | --- |
| DC IR drop, CC/CPL, multi-endpoint, shared return | `quick-pi --mode dc` / `analyze-dc` | `spike_quick_pi` / `spike_preflight_analysis` + `spike_run_preflighted_analysis` | `--out-spike` / `out_spike_path` | `implemented_approximate` (`spike.routed_dc`) |
| Return-path resistance routing | `quick-pi --mode return_path` | `spike_quick_pi` / `spike_plan_pi_return_path` | Embedded in `results/index.json` | `approximate` |
| Decoupling / shunt capacitor placement ranking | `quick-pi --mode cap_eval` | `spike_quick_pi` / `spike_evaluate_capacitor_placement` | Embedded in `results/index.json` | `experimental` |
| SMPS converter average power/loss balance | `quick-pi --mode smps` | `spike_quick_pi` / `spike_run_smps_converter` | `--out-spike` | `experimental` |
| PWM buck electrothermal winding feedback | `quick-pi --mode pwm_electrothermal` | `spike_quick_pi` / `spike_run_pwm_electrothermal` | `--out-spike` | `experimental` |
| AC PDN RLCG / impedance / skin & proximity | `analyze-ac` / `quick-pi --mode capabilities` | `spike_capabilities` / `spike_list_solvers` | `--out-spike` | `experimental` |
| Geometry transient / fusing / insulation / Sankey / 3D volume | `analyze-transient` / desktop PI workspace | `spike_capabilities` + desktop PI workflows | Preserved in v3 `results/` | `experimental` (no fabricated Sankey branches) |
| Blender 3D field handoff | Desktop Blender exchange | Desktop/CLI Blender bridge | Preserved in v3 `models/` | `experimental` (presentation only) |

## 2. Quick Therm (`quick_therm_plugin`)

| WayriCAD Quick Therm Capability | Public SPIKE CLI | Public SPIKE MCP Tool | `.spike` v3 Support | Honest Status |
| --- | --- | --- | --- | --- |
| Thermal runtime & capability probe | `quick-therm --mode capabilities` | `spike_quick_therm` / `spike_thermal_capabilities` | — | `available` (probe) |
| Board & compact thermal scenario validation/estimate | `quick-therm --mode validate\|estimate` | `spike_quick_therm` / `spike_validate_thermal` + `spike_estimate_thermal` | `--out-spike` | `experimental` |
| Assembly thermal interface discovery & contact K/W | `quick-therm --mode assembly_links` | `spike_discover_thermal_links` / `spike_prepare_thermal_contact` | Preserved in v3 `assembly/` | `experimental` |
| Transient thermal time-refinement & cooling environments | `quick-therm --mode capabilities` | `spike_validate_thermal_time_refinement` / `spike_run_assembly_field_thermal` | Preserved in v3 `results/` | `experimental` |
| Airflow & bounded laminar CHT | `engine probe` / worker CFD | `spike_cfd_capabilities` / `spike_run_internal_airflow` / `spike_run_native_cfd` / `spike_run_su2_cht` | `esp32_airflow_thermal.spike` | `experimental` |
| External Elmer FEM steady thermal / multiphysics | `thermal-elmer --action probe\|prepare\|run` | `spike_elmer_probe` / `spike_elmer_thermal` | `--out-spike` / `out_spike_path` | `experimental` (opt-in GPL/LGPL process) |
| Copper-loss import, virtual heatsink, thermal Sankey | Desktop Thermal Workbench | `spike_run_assembly_electrothermal` / `spike_run_volume_electrothermal` | Preserved in v3 `results/` | `experimental` |

## 3. Quick EMerge & Optycal (`quick_emerge_plugin`)

| WayriCAD Quick EMerge Capability | Public SPIKE CLI | Public SPIKE MCP Tool | `.spike` v3 Support | Honest Status |
| --- | --- | --- | --- | --- |
| EMerge 3.0.10 runtime probe | `antenna emerge --action probe` / `quick-emerge --mode probe` | `spike_emerge_probe` / `spike_quick_emerge` | — | `available` (opt-in GPL-2.0-or-later process) |
| Patch/SIW/DRA/horn preview, mesh, S11, near/far 3D radiation | `antenna emerge --action preview\|mesh\|radiation\|si` | `spike_emerge_antenna` / `spike_quick_emerge` | `balanis_245ghz_inset_patch.spike` | `experimental` |
| Optycal 0.2.0 physical-optics scattering & radome/mast blockage | `antenna optycal --action probe\|preview\|radiation` | `spike_optycal_probe` / `spike_optycal_radiation` | `patch_on_mast_structural_interference.spike` | `experimental` (one-way PO, opt-in MIT beta process) |
| Gmsh 5.0.0 (`pdel3d`, `rtree3d`, `MSH 4.2`) / 4.15.2 PCB & assembly volume meshing | `engine probe --engine gmsh` | `spike_gmsh_probe` / `spike_gmsh_mesh_pcb` | `--out-spike` | `experimental` (opt-in GPL-2.0 process) |
| EMI conducted / field screening | Worker EMI preflight/screen | `spike_emi_preflight` / `spike_emi_screen` | Embedded in `results/` | `experimental` (`completed_screening_only`) |

## 4. Quick SI, Trace Impedance & Protocol Suites (`signal_integrity_advisor_plugin`, `trace_impedance_plugin`, `protocol_constraint_composer_plugin`)

| WayriCAD SI / Trace Z0 / Protocol Capability | Public SPIKE CLI | Public SPIKE MCP Tool | Honest Status |
| --- | --- | --- | --- |
| Surface microstrip single-ended $Z_0$ (quasi-static) | `quick-trace-z0 --topology microstrip ...` | `spike_quick_trace_z0` | `quasi_static_estimate` (no mask/loss/transition field solve) |
| Centered symmetric stripline single-ended $Z_0$ | `quick-trace-z0 --topology stripline ...` | `spike_quick_trace_z0` | `quasi_static_estimate` (symmetric homogeneous planes only) |
| Coplanar waveguide (CPW / CPWG) single-ended $Z_0$ | `quick-trace-z0 --topology cpw\|cpwg ...` | `spike_quick_trace_z0` | `quasi_static_estimate` (zero-thickness conformal estimate) |
| Edge-coupled symmetric stripline differential $Z_{\text{diff}}$ | `quick-trace-z0 --topology coupled_stripline ...` | `spike_quick_trace_z0` | `quasi_static_estimate` |
| Differential microstrip / diff CPWG / asymmetric / embedded stripline | Rejected honestly by `quick-trace-z0` | Rejected honestly (`unsupported`) | `unsupported` (requires qualified coupled field solver) |
| SI workflow (Touchstone S/Z/Y, renormalization, RLGC, crosstalk, eye) | `quick-si --mode workflow` / `si-workflow` | `spike_quick_si` / `spike_si_workflow_catalog` + `spike_run_si_workflow` | `experimental` (Touchstone I/O `available`) |
| Protocol suite budget screening (I2C, SPI, UART, I2S-TDM, GPIO, SDIO, CAN, LVDS, SerDes, PCI-33, PCIe Gen1–4, SATA 1.5/3/6, USB2/3, DDR3/4/5, RGMII, SGMII, 10GBASE-KR, M.2 PCIe/SATA) | `quick-si --mode protocol_profiles` | `spike_quick_si(mode="protocol_profiles")` | `screening_reference_only` (engineering budgets, never standards compliance) |

## 5. Harness Workbench & Multi-Board Auto-Link (`harness_workbench_plugin`)

| WayriCAD Capability | Public SPIKE CLI | Public SPIKE MCP Tool | `.spike` v3 Showcase | Honest Status |
| --- | --- | --- | --- | --- |
| Multi-Board Auto-Link discovery (connectors, rails, diff pairs, CAN/SPI/I2C/UART/JTAG, ASTM B258 AWG resistance) | `quick-multiboard --mode discover` | `spike_multiboard_autolink_discover` / `spike_quick_multiboard` | `mezzanine_power_si.spike`, `harness_power_si.spike` | `experimental` |
| Multi-Board reduced PI/SI/Thermal/EM solve | `quick-multiboard --mode solve` | `spike_multiboard_autolink_solve` / `spike_run_multiboard_*` | `--out-spike` | `experimental` |
| Harness DC PI, 2-port SI, branched MTL, round-wire RLGC, EM prep | `harness-pi`, `harness-si`, `harness-em` | `spike_run_harness_pi`, `spike_run_harness_si`, `spike_run_harness_mtl`, `spike_extract_harness_round_wire_rlgc`, `spike_prepare_harness_em` | `harness_power_si.spike` | `experimental` |

## 6. Planar Magnetics & Heater Designer (`planar_magnetics_plugin`, `heater_designer_plugin`)

| WayriCAD Capability | Public SPIKE Surface | Honest Status |
| --- | --- | --- |
| Planar magnetics (PCB windings, equivalent circuit, core/thermal coupling) | `capability_ledger` `magnetics.pcb_winding` / `magnetics.em_thermal` + `spike_run_smps_converter` + `spike_run_pwm_electrothermal` | `planned` / `experimental` (no fabricated inductance or core-loss claims) |
| Foil heater patterns & 3D thermal | Board/assembly thermal workflows (`spike_quick_therm`, `spike_elmer_thermal`) with explicit geometry and wattage inputs | `experimental` (pattern authoring stays in WayriCAD KiCad plugin) |

## 7. KiCad-Authoring Companion Plugins (ECAD Layout Scope — Outside SPIKE Solver Core)

SPIKE is a multiphysics simulation and integrity platform; PCB layout authoring remains in KiCad / WayriCAD companion plugins:

- **Layout & routing companions:** `fanout_generator_plugin`, `trace_refiner_plugin`, `via_stitching_plugin`, `copper_balancer_plugin`, `component_arranger_plugin`, `silkscreen_label_plugin`, `bulk_label_editor_plugin`.
- **BOM, DFM & project companions:** `bom_studio_plugin`, `extract_pins_plugin`, `layer_counter_plugin`, `manufacturing_readiness_plugin`, `mechanical_check_plugin`, `variant_manager_plugin`, `embed_3d_plugin`, `project_fusion_plugin`, `review_comments_plugin`, `portable_web_export_plugin`, `suite_assistant_plugin`, `wayricad_runtime`.
- **Interoperability:** KiCad `.kicad_pcb` boards authored with these plugins import directly into SPIKE (`spike_load_design`, `package create --pcb`, `spike_package_create`) with full `SpiDeRV2` provenance.
