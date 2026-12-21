# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 wayri
"""Pure-stdlib portable stdio MCP + MCP Apps server for Public SPIKE.

Top-level imports use Python 3.9+ stdlib ONLY so bare system Python can
auto-discover an installed Public SPIKE desktop app (Windows/macOS/Linux) or
source checkout and seamlessly delegate to the bundled frozen ``spike-worker``
runtime when ``numpy``/``scipy``/``jsonschema`` are absent in system Python.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
from pathlib import Path
import sys
from typing import Any, BinaryIO, Sequence

SERVER_DIR = Path(__file__).resolve().parent
PLUGIN_ROOT = SERVER_DIR.parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from spike_runtime_discovery import (  # noqa: E402
    RELEASE_URL,
    discover_spike_installation as _discover_impl,
    relay_to_frozen_worker as _relay_impl,
    runtime_deps_available as _runtime_deps_available,
)

INSPECTOR_URI = "ui://spike/inspector.html"
INSPECTOR_MIME = "text/html;profile=mcp-app"
MAX_HTML_BYTES = 10 * 1024 * 1024
MAX_TRAJECTORY_BYTES = 900_000


def _compact_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def discover_spike_installation(
    *,
    cli_repo_root: str | None = None,
    cli_install_dir: str | None = None,
    cli_worker_bin: str | None = None,
) -> dict[str, Path | None]:
    return _discover_impl(
        plugin_root=PLUGIN_ROOT,
        cli_repo_root=cli_repo_root,
        cli_install_dir=cli_install_dir,
        cli_worker_bin=cli_worker_bin,
    )


def _resolve_package_dirs(repo_root: Path, install_dir: Path | None, cli_dirs: Sequence[str] | None, plugin_root: Path) -> tuple[Path, ...]:
    candidates: list[Path] = []
    if cli_dirs:
        candidates.extend(Path(item).expanduser().resolve() for item in cli_dirs if item)
    env_dirs = os.environ.get("SPIKE_PACKAGE_DIRS", "")
    if env_dirs:
        candidates.extend(Path(item).expanduser().resolve() for item in env_dirs.split(os.pathsep) if item.strip())
    for base in (install_dir, repo_root):
        if base is not None:
            for rel in (Path("examples") / "packages", Path("examples")):
                cand = base / rel
                if cand.is_dir():
                    candidates.append(cand.resolve())
    unique: list[Path] = []
    seen: set[Path] = set()
    for p in candidates:
        if p not in seen and p.is_dir():
            seen.add(p)
            unique.append(p)
    return tuple(unique)


def _load_refined_module(repo_root: Path, plugin_root: Path) -> Any:
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    from python.spike_core import mcp_refined_tools  # type: ignore[import-not-found]
    return mcp_refined_tools


def _inspector_tool_defs() -> list[dict[str, Any]]:
    pane_meta = {
        "ui": {"resourceUri": INSPECTOR_URI},
        "com.google.antigravity/ui": {
            "entrypoints": [
                {"type": "aux_pane", "title": "SPIKE Inspector", "hideFloatingComposer": True},
                {"type": "global", "title": "SPIKE Inspector"},
            ]
        },
    }
    app_only = {"ui": {"visibility": ["app"]}}
    return [
        {
            "name": "spike_open_inspector",
            "title": "SPIKE Inspector",
            "description": "Open the offline SPIKE MCP App inspector for .spike v3 packages, Multi-Board Auto-Link graphs, S11/pattern summaries, and PI/Thermal metrics. All arguments are optional.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "package_path": {"type": "string"},
                    "tab": {"type": "string", "enum": ["auto", "package", "autolink", "rf", "pi_thermal", "engines"]},
                },
                "additionalProperties": False,
            },
            "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
            "_meta": pane_meta,
        },
        {
            "name": "spike_app_list_packages",
            "title": "App: List .spike Packages",
            "description": "List discovered v3 .spike packages for the inspector picker.",
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
            "_meta": app_only,
        },
        {
            "name": "spike_app_inspect_package",
            "title": "App: Inspect .spike Package Details",
            "description": "Return compact package metadata, Auto-Link graph, S11/pattern series, and PI/Thermal summaries for the inspector UI.",
            "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"], "additionalProperties": False},
            "_meta": app_only,
        },
        {
            "name": "spike_app_probe_engines",
            "title": "App: Probe External Engines",
            "description": "Probe the 4 opt-in external engines for the inspector status tab.",
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
            "_meta": app_only,
        },
    ]


class PublicSpikeMcpServer:
    """Public Apache-2.0 stdio MCP + MCP Apps server for wayri/SPIKE."""

    def __init__(
        self,
        *,
        repo_root: Path,
        package_dirs: tuple[Path, ...] = (),
        plugin_root: Path | None = None,
        app_html_override: str | None = None,
    ) -> None:
        self.repo_root = repo_root.resolve()
        self.plugin_root = (plugin_root or PLUGIN_ROOT).resolve()
        self.package_dirs = package_dirs
        self.app_html_override = app_html_override
        self.refined = _load_refined_module(self.repo_root, self.plugin_root)

        from python.spike_core.automation import SpikeAutomation
        from python.spike_core.mcp_protocol import McpProtocol
        from python.spike_core.mcp_protocol_catalog import CatalogPager
        from python.spike_core.mcp_resources import SchemaResources
        from python.spike_core.mcp_server import McpServer

        self.protocol = McpProtocol()
        self.protocol.server_info = {"name": "spike-public", "version": "0.5.7"}
        self.pager = CatalogPager()
        self.schema_resources = SchemaResources(self.pager)
        self.automation = SpikeAutomation()
        self.core_server = McpServer(self.automation)
        self.include_gui = os.environ.get("SPIKE_PUBLIC_INCLUDE_GUI_BRIDGE", "0") == "1"
        self._inspector_tools = {t["name"]: t for t in _inspector_tool_defs()}
        self._refined_tools = {t["name"]: t for t in self.refined.refined_tool_descriptors()}
        roots = [self.repo_root, self.plugin_root, *self.package_dirs]
        tmp_env = os.environ.get("TEMP") or os.environ.get("TMP")
        if tmp_env and Path(tmp_env).exists():
            roots.append(Path(tmp_env).resolve())
        self.allowed_roots = tuple(dict.fromkeys(roots))

    def _app_html_path(self) -> Path:
        raw = self.app_html_override or os.environ.get("SPIKE_PUBLIC_APP_HTML") or str(self.plugin_root / "app" / "dist" / "index.html")
        return Path(raw)

    def _read_app_html(self) -> str:
        path = self._app_html_path()
        if not path.is_file():
            raise FileNotFoundError(f"Offline inspector HTML not found at {path}.")
        raw = path.read_bytes()
        if not raw or len(raw) > MAX_HTML_BYTES:
            raise ValueError(f"Inspector HTML must be non-empty and <= {MAX_HTML_BYTES} bytes.")
        return raw.decode("utf-8")

    def _inherited_core_tools(self) -> list[dict[str, Any]]:
        taken = set(self._inspector_tools) | set(self._refined_tools)
        out = []
        for desc in self.core_server.tools():
            if desc["name"] in taken:
                continue
            transport = (desc.get("_meta") or {}).get("io.wayri.spike/transport")
            if transport == "desktop" and not self.include_gui:
                continue
            out.append(desc)
        return out

    def tools(self) -> list[dict[str, Any]]:
        combined = list(self._inspector_tools.values()) + list(self._refined_tools.values()) + self._inherited_core_tools()
        combined.sort(key=lambda item: item["name"])
        return combined

    def _discover_packages(self) -> list[dict[str, Any]]:
        found: list[dict[str, Any]] = []
        seen: set[str] = set()
        for pdir in self.package_dirs:
            if not pdir.is_dir():
                continue
            for sp in sorted(pdir.glob("*.spike")):
                key = str(sp.resolve())
                if key in seen:
                    continue
                seen.add(key)
                found.append({"name": sp.name, "path": key, "size_bytes": sp.stat().st_size})
        return found

    def _build_package_view(self, path_str: str) -> dict[str, Any]:
        from python.spike_core.project_package import read_spike_package

        verified = self.refined.handle_refined_tool(
            "spike_package_inspect", {"path": path_str}, repo_root=self.repo_root, allowed_roots=self.allowed_roots
        )
        opened = read_spike_package(Path(verified["path"]), include_members=False)
        payload = opened.payload
        assembly = payload.get("assembly_ir") or {}
        results = payload.get("results") or {}
        boards = assembly.get("boards", []) if isinstance(assembly, dict) else []
        harnesses = assembly.get("harnesses", []) if isinstance(assembly, dict) else []
        links = assembly.get("links", []) if isinstance(assembly, dict) else []
        compact_results = results if len(_compact_json(results).encode("utf-8")) <= 350_000 else {
            "keys": sorted(results.keys())[:40] if isinstance(results, dict) else [], "truncated": True
        }
        return {
            "contract": "spike/public-inspector-package/v1",
            "verified": verified,
            "design_name": (payload.get("design_ir") or {}).get("name"),
            "assembly": {
                "board_count": len(boards),
                "boards": [{"id": b.get("id") or b.get("board_id"), "name": b.get("name"), "position_mm": b.get("position_mm")} for b in boards[:32] if isinstance(b, dict)],
                "link_count": len(links), "links": links[:64] if isinstance(links, list) else [],
                "harness_count": len(harnesses), "harnesses": harnesses[:32] if isinstance(harnesses, list) else [],
            },
            "results": compact_results,
            "production_qualified": False,
        }

    def _wrap_result(self, payload: dict[str, Any], *, is_error: bool = False) -> dict[str, Any]:
        encoded = _compact_json(payload).encode("utf-8")
        if len(encoded) > MAX_TRAJECTORY_BYTES:
            payload = {"truncated": True, "original_bytes": len(encoded), "keys": sorted(payload.keys())[:40]}
            encoded = _compact_json(payload).encode("utf-8")
        return {"content": [{"type": "text", "text": encoded.decode("utf-8")}], "structuredContent": payload, "isError": is_error}

    def call_tool(self, name: str, arguments: Any = None) -> dict[str, Any]:
        args = {} if arguments is None else arguments
        if not isinstance(args, dict):
            return self._wrap_result({"ok": False, "error": "arguments must be an object"}, is_error=True)
        try:
            with contextlib.redirect_stdout(sys.stderr):
                if name == "spike_open_inspector":
                    pkgs = self._discover_packages()
                    selected = args.get("package_path") or (pkgs[0]["path"] if pkgs else None)
                    return self._wrap_result({"contract": "spike/inspector-open/v1", "selected_package_path": selected, "tab": args.get("tab", "auto"), "packages": pkgs, "production_qualified": False})
                if name == "spike_app_list_packages":
                    return self._wrap_result({"packages": self._discover_packages()})
                if name == "spike_app_inspect_package":
                    return self._wrap_result(self._build_package_view(str(args["path"])))
                if name == "spike_app_probe_engines":
                    return self._wrap_result(self.refined.handle_refined_tool("spike_engine_probe", {"engine": "all"}, repo_root=self.repo_root, allowed_roots=self.allowed_roots))
                refined_res = self.refined.handle_refined_tool(name, args, repo_root=self.repo_root, allowed_roots=self.allowed_roots)
                if refined_res is not None:
                    return self._wrap_result(refined_res)
                if any(t["name"] == name for t in self._inherited_core_tools()):
                    return self.core_server.call_tool(name, args)
                return self._wrap_result({"ok": False, "error": f"Unknown tool: {name}"}, is_error=True)
        except Exception as exc:
            return self._wrap_result({"ok": False, "error": str(exc), "type": type(exc).__name__}, is_error=True)

    def _list_resources(self, params: dict[str, Any]) -> dict[str, Any]:
        app_res = {
            "uri": INSPECTOR_URI, "name": "SPIKE Inspector",
            "description": "Offline single-file MCP App for .spike v3 packages, Multi-Board Auto-Link graphs, S11/pattern summaries, and PI/Thermal metrics.",
            "mimeType": INSPECTOR_MIME, "_meta": {"ui": {"prefersBorder": False}},
        }
        schema_page = self.schema_resources.list(params)
        if not params.get("cursor"):
            refined_res = self.refined.refined_resources_list(self.repo_root, self.package_dirs)
            schema_page["resources"] = [app_res] + refined_res + list(schema_page.get("resources", []))
        return schema_page

    def _read_resource(self, params: dict[str, Any]) -> dict[str, Any]:
        uri = str(params.get("uri") or "")
        if uri == INSPECTOR_URI:
            return {"contents": [{"uri": INSPECTOR_URI, "mimeType": INSPECTOR_MIME, "text": self._read_app_html(), "_meta": {"ui": {"prefersBorder": False}}}]}
        refined_content = self.refined.refined_resources_read(uri, repo_root=self.repo_root, allowed_roots=self.allowed_roots, package_dirs=self.package_dirs)
        if refined_content is not None:
            return refined_content
        return self.schema_resources.read(params)

    def handle(self, request: Any) -> dict[str, Any] | None:
        from python.spike_core.mcp_protocol import ProtocolError

        consumed, response = self.protocol.gate(request)
        if consumed:
            if response and isinstance(response.get("result"), dict) and isinstance(response["result"].get("capabilities"), dict):
                response["result"]["capabilities"]["prompts"] = {"listChanged": False}
            return response
        method = request["method"]
        params = request.get("params", {})
        try:
            if method == "tools/list":
                value = {"tools": self.tools()} if not params.get("cursor") and "limit" not in params else self.pager.page(self.tools(), params, "tools", "name")
            elif method == "resources/list":
                value = self._list_resources(params)
            elif method == "resources/read":
                value = self._read_resource(params)
            elif method == "prompts/list":
                value = self.refined.refined_prompts_list()
            elif method == "prompts/get":
                if not isinstance(params.get("name"), str):
                    raise ValueError("prompts/get requires a prompt name.")
                value = self.refined.refined_prompts_get(params["name"], params.get("arguments"))
            elif method == "tools/call":
                if set(params) - {"name", "arguments", "_meta"} or not isinstance(params.get("name"), str):
                    raise ValueError("Invalid tools/call parameters")
                value = self.call_tool(params["name"], params.get("arguments", {}))
            else:
                return self.protocol.error(request, -32601, "Method not found")
            return self.protocol.result(request, value)
        except ProtocolError as exc:
            return self.protocol.error(request, exc.code, str(exc))
        except (ValueError, KeyError, TypeError, FileNotFoundError, PermissionError) as exc:
            return self.protocol.error(request, -32602, str(exc))
        except (OSError, RuntimeError) as exc:
            return self.protocol.error(request, -32603, str(exc))


def serve(server: PublicSpikeMcpServer, input_stream: BinaryIO | None = None, output_stream: BinaryIO | None = None) -> None:
    from python.spike_core.mcp_protocol import MAX_REQUEST_BYTES, MAX_RESPONSE_BYTES, ProtocolError, decode_request, encode_response

    source = input_stream or sys.stdin.buffer
    target = output_stream or sys.stdout.buffer
    while True:
        line = source.readline(MAX_REQUEST_BYTES + 1)
        if not line:
            return
        oversized = len(line) > MAX_REQUEST_BYTES
        try:
            request = decode_request(line, MAX_REQUEST_BYTES)
            response = server.handle(request)
        except ProtocolError as exc:
            response = server.protocol.error(None, exc.code, str(exc))
        if response is not None:
            try:
                encoded = encode_response(response, MAX_RESPONSE_BYTES)
            except ProtocolError as exc:
                encoded = encode_response(server.protocol.error(response, exc.code, str(exc)), MAX_RESPONSE_BYTES)
            target.write(encoded)
            target.flush()
        if oversized:
            return


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Public SPIKE Antigravity Plugin stdio MCP server")
    parser.add_argument("--repo-root", default=None)
    parser.add_argument("--install-dir", default=None)
    parser.add_argument("--worker-bin", default=None)
    parser.add_argument("--plugin-root", default=None)
    parser.add_argument("--package-dir", action="append", default=[])
    parser.add_argument("--app-html", default=None)
    parser.add_argument("--in-worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--discover-only", action="store_true", help="Print auto-discovered SPIKE installation JSON and exit.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    plugin_root = Path(args.plugin_root).expanduser().resolve() if args.plugin_root else PLUGIN_ROOT
    discovered = discover_spike_installation(
        cli_repo_root=args.repo_root,
        cli_install_dir=args.install_dir,
        cli_worker_bin=args.worker_bin,
    )
    repo_root = discovered["repo_root"]
    install_dir = discovered["install_dir"]
    worker_bin = discovered["worker_bin"]
    in_process_ready = _runtime_deps_available(repo_root)

    if args.discover_only:
        print(_compact_json({
            "repo_root": str(repo_root) if repo_root else None,
            "install_dir": str(install_dir) if install_dir else None,
            "worker_bin": str(worker_bin) if worker_bin else None,
            "in_process_ready": in_process_ready,
            "frozen": bool(getattr(sys, "frozen", False)),
        }))
        return 0

    if not args.in_worker and not in_process_ready:
        if worker_bin is not None:
            return _relay_impl(
                worker_bin,
                plugin_root=plugin_root,
                script_path=Path(__file__),
                install_dir=install_dir,
                repo_root=repo_root or install_dir,
                package_dirs=args.package_dir,
                app_html=args.app_html,
            )
        msg = (
            "Public SPIKE installation or Python runtime not found. "
            f"Install SPIKE from {RELEASE_URL}, or set SPIKE_INSTALL_DIR / SPIKE_REPO_ROOT "
            "to a directory containing bundled/spike-worker or python/spike_core (with numpy, scipy, jsonschema)."
        )
        print(msg, file=sys.stderr)
        return 2

    effective_root = repo_root or install_dir
    if effective_root is None:
        print(f"SPIKE root not found. Install Public SPIKE from {RELEASE_URL} or set SPIKE_INSTALL_DIR.", file=sys.stderr)
        return 2

    package_dirs = _resolve_package_dirs(effective_root, install_dir, args.package_dir, plugin_root)
    server = PublicSpikeMcpServer(
        repo_root=effective_root,
        package_dirs=package_dirs,
        plugin_root=plugin_root,
        app_html_override=args.app_html,
    )
    serve(server)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
