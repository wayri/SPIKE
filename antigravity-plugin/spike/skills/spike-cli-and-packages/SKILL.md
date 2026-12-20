---
name: spike-cli-and-packages
description: >-
  Use when inspecting, verifying, or creating native v3 .spike packages
  (`spike-project-package/v3`), running refined SPIKE CLI subcommands (`package`,
  `engine`, `antenna`, `thermal-elmer`, `batch`), or opening the offline SPIKE Inspector.
---

# SPIKE CLI & Native `.spike` (`v3`) Package Workflow

## 1. Native `.spike` (`v3`) Operations

- **MCP tools**:
  - `spike_package_inspect(path=...)` — read manifest, member list, design ID, board/model counts, and result status.
  - `spike_package_verify(path=..., require_results=...)` — verify ZIP64 bounds, manifest SHA-256, per-member digests, and `SpiDeRV2` / `AssemblyIRV1` consistency.
  - `spike_package_create(name=..., pcb_path=... | design=..., out_spike_path=...)` — write a verified `portable_project` or `result_bundle` `.spike` archive.
- **MCP resources**: `spike://engines`, `spike://examples`, `spike://package/<path>`, `spike://schemas/*`.
- **MCP prompts**: `pi-ir-audit`, `antenna-structural-interference`, `multiboard-autolink-power-si`, `thermal-airflow-study`.

## 2. Refined CLI Subcommands

```bash
python -m python.spike_core.cli package inspect my_board.spike
python -m python.spike_core.cli package verify my_board.spike --require-results
python -m python.spike_core.cli engine list --summary
python -m python.spike_core.cli engine probe --engine all
python -m python.spike_core.cli antenna emerge --action probe
python -m python.spike_core.cli thermal-elmer --action probe
```

## 3. Offline Interactive Inspector

Call `spike_open_inspector()` (optionally with `package_path`) to open `ui://spike/inspector.html` in the Antigravity side pane or sidebar for `.spike` v3 metadata, Multi-Board Auto-Link graphs, S11/pattern summaries, and PI/Thermal metrics.
