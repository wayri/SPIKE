# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 wayri
"""Frozen-worker entrypoint for `spike-worker --public-mcp`.

Allows an installed Public SPIKE binary (which already bundles Python, numpy,
scipy, jsonschema, and spike_core) to host the full Public SPIKE Antigravity
MCP + MCP Apps server (`92+` tools, `ui://spike/inspector.html`, resources,
and prompts) when invoked by the pure-stdlib plugin launcher.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
from pathlib import Path
import sys
from typing import Sequence


def _resolve_root(cli_root: str | None) -> Path:
    for raw in (cli_root, os.environ.get("SPIKE_REPO_ROOT"), os.environ.get("SPIKE_HOME"), os.environ.get("SPIKE_INSTALL_DIR")):
        if raw:
            cand = Path(raw).expanduser().resolve()
            if cand.is_dir():
                return cand
    if getattr(sys, "frozen", False):
        exe = Path(sys.executable).resolve()
        for parent in exe.parents:
            if (parent / "extensions").is_dir() or (parent / "python" / "spike_core").is_dir():
                return parent
    return Path(__file__).resolve().parents[2]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="spike-worker --public-mcp")
    parser.add_argument("--check", action="store_true", help="Exit 0 if --public-mcp is supported.")
    parser.add_argument("--plugin-root", default=None)
    parser.add_argument("--repo-root", default=None)
    parser.add_argument("--package-dir", action="append", default=[])
    parser.add_argument("--app-html", default=None)
    args = parser.parse_args(list(argv) if argv is not None else None)
    if args.check:
        print("SPIKE_PUBLIC_MCP_OK")
        return 0

    root = _resolve_root(args.repo_root)
    plugin_root = Path(args.plugin_root).expanduser().resolve() if args.plugin_root else (root / "antigravity-plugin" / "spike")
    server_script = plugin_root / "server" / "spike_public_mcp.py"
    if not server_script.is_file():
        print(f"Public SPIKE MCP script not found at {server_script}", file=sys.stderr)
        return 2

    spec = importlib.util.spec_from_file_location("spike_public_mcp_runtime", server_script)
    if spec is None or spec.loader is None:
        print(f"Unable to load {server_script}", file=sys.stderr)
        return 2
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    pkg_dirs = mod._resolve_package_dirs(root, root, args.package_dir, plugin_root)
    server = mod.PublicSpikeMcpServer(
        repo_root=root,
        package_dirs=pkg_dirs,
        plugin_root=plugin_root,
        app_html_override=args.app_html,
    )
    mod.serve(server)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
