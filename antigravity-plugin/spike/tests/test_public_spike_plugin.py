# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 wayri
"""Verification suite for the Public SPIKE Antigravity Plugin + Refined CLI/MCP."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unittest

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
PUBLIC_SPIKE_ROOT = Path(os.environ.get("SPIKE_REPO_ROOT", str(PLUGIN_ROOT.parents[1]))).resolve()
SPIKE_FORMAT_PACKAGES = PUBLIC_SPIKE_ROOT / "examples" / "packages"

sys.path.insert(0, str(PLUGIN_ROOT / "server"))
sys.path.insert(0, str(PUBLIC_SPIKE_ROOT))

from spike_public_mcp import INSPECTOR_MIME, INSPECTOR_URI, PublicSpikeMcpServer, discover_spike_installation  # noqa: E402
from python.spike_core.cli_refined import main as cli_refined_main  # noqa: E402


class PublicSpikePluginTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
        pkg_dirs = (SPIKE_FORMAT_PACKAGES,) if SPIKE_FORMAT_PACKAGES.is_dir() else ()
        cls.server = PublicSpikeMcpServer(repo_root=PUBLIC_SPIKE_ROOT, package_dirs=pkg_dirs)
        init = cls.server.handle({
            "jsonrpc": "2.0",
            "id": 0,
            "method": "initialize",
            "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "pub-test", "version": "1.0"}},
        })
        assert init and "result" in init
        cls.init_resp = init

    def _rpc(self, req_id: int, method: str, params: dict | None = None) -> dict:
        resp = self.server.handle({"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or {}})
        assert resp is not None
        return resp

    def test_manifest_rules_skills_and_line_budget(self) -> None:
        allowed = {"$schema", "name", "displayName", "version", "description", "logo", "suggestedPrompts", "author", "homepage", "repository", "disabled"}
        manifest = json.loads((PLUGIN_ROOT / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(set(manifest) - allowed, set())
        self.assertEqual(manifest.get("$schema"), "https://antigravity.google/schemas/v1/plugin.json")
        self.assertEqual(manifest["name"], "spike")
        self.assertEqual(manifest["version"], "0.5.8")
        self.assertEqual(len(manifest["suggestedPrompts"]), 3)
        self.assertTrue((PLUGIN_ROOT / manifest["logo"]).is_file())
        rules_text = (PLUGIN_ROOT / "rules" / "AGENTS.md").read_text(encoding="utf-8")
        self.assertLess(len(rules_text.encode("utf-8")), 24_000)
        self.assertFalse(rules_text.startswith("---"))
        skills_dir = PLUGIN_ROOT / "skills"
        skills = sorted(p.name for p in skills_dir.iterdir() if p.is_dir())
        self.assertEqual(skills, [
            "spike-cli-and-packages",
            "spike-elmer-gmsh",
            "spike-emerge-optycal",
            "spike-librarian-manager",
            "spike-multiboard-autolink",
            "spike-pcb-pi-si",
            "spike-quick-suite",
        ])
        for sk in skills:
            md = (skills_dir / sk / "SKILL.md").read_text(encoding="utf-8")
            m = re.search(r"^name:\s*(\S+)\s*$", md, re.M)
            self.assertIsNotNone(m, f"Missing frontmatter name in {sk}/SKILL.md")
            self.assertEqual(m.group(1), sk)
        core_files = [
            PUBLIC_SPIKE_ROOT / "python" / "spike_core" / name
            for name in ("cli_refined.py", "mcp_refined_tools.py", "quick_suite_bridge.py", "spike_package_io.py")
        ]
        for py_file in core_files + list((PLUGIN_ROOT / "server").glob("*.py")):
            lines = len(py_file.read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(lines, 650, f"{py_file} exceeds 650-line architecture limit ({lines})")

    def test_tools_resources_and_prompts(self) -> None:
        caps = self.init_resp["result"]["capabilities"]
        self.assertIn("tools", caps)
        self.assertIn("resources", caps)
        self.assertIn("prompts", caps)

        tools = self._rpc(1, "tools/list")["result"]["tools"]
        names = {t["name"] for t in tools}
        for req in (
            "spike_package_inspect", "spike_package_verify", "spike_package_create",
            "spike_engine_catalog", "spike_engine_probe",
            "spike_gmsh_probe", "spike_gmsh_mesh_pcb",
            "spike_elmer_probe", "spike_elmer_thermal",
            "spike_emerge_probe", "spike_emerge_antenna",
            "spike_optycal_probe", "spike_optycal_radiation",
            "spike_multiboard_autolink_discover", "spike_multiboard_autolink_solve",
            "spike_librarian_audit", "spike_librarian_search", "spike_librarian_derive",
            "spike_librarian_stage", "spike_librarian_admit",
            "spike_librarian_bom_gaps", "spike_librarian_import_s2p", "spike_librarian_scan_kicad",
            "spike_open_inspector", "spike_app_list_packages", "spike_app_inspect_package", "spike_app_probe_engines",
        ):
            self.assertIn(req, names)

        resources = self._rpc(2, "resources/list")["result"]["resources"]
        uris = [r["uri"] for r in resources]
        self.assertEqual(uris[0], INSPECTOR_URI)
        self.assertIn("spike://engines", uris)
        self.assertIn("spike://examples", uris)
        self.assertTrue(any(u.startswith("spike://package/") for u in uris))

        eng_res = self._rpc(3, "resources/read", {"uri": "spike://engines"})["result"]["contents"][0]
        self.assertEqual(len(json.loads(eng_res["text"])["engines"]), 4)

        prompts = self._rpc(4, "prompts/list")["result"]["prompts"]
        p_names = {p["name"] for p in prompts}
        self.assertEqual(p_names, {"pi-ir-audit", "antenna-structural-interference", "multiboard-autolink-power-si", "thermal-airflow-study"})
        got = self._rpc(5, "prompts/get", {"name": "pi-ir-audit", "arguments": {"design_path": "board.kicad_pcb", "net_name": "VCC"}})["result"]
        self.assertIn("board.kicad_pcb", got["messages"][0]["content"]["text"])

    def test_live_v3_packages_and_engine_catalog(self) -> None:
        self.assertTrue(SPIKE_FORMAT_PACKAGES.is_dir())
        pkgs = sorted(SPIKE_FORMAT_PACKAGES.glob("*.spike"))
        self.assertEqual(len(pkgs), 6)
        for idx, pkg in enumerate(pkgs, start=10):
            res = self._rpc(idx, "tools/call", {"name": "spike_package_verify", "arguments": {"path": str(pkg), "require_results": True}})["result"]
            self.assertFalse(res["isError"], f"Failed verifying {pkg.name}: {res}")
            self.assertTrue(res["structuredContent"]["ok"])

        eng = self._rpc(20, "tools/call", {"name": "spike_engine_catalog", "arguments": {}})["result"]
        self.assertFalse(eng["isError"])
        ids = [e["id"] for e in eng["structuredContent"]["engines"]]
        self.assertEqual(ids, ["gmsh", "elmer", "emerge", "optycal"])

        probe = self._rpc(21, "tools/call", {"name": "spike_engine_probe", "arguments": {"engine": "all"}})["result"]
        self.assertFalse(probe["isError"])
        self.assertEqual(probe["structuredContent"]["engine_count"], 4)

    def test_app_inspector_and_offline_html(self) -> None:
        opened = self._rpc(30, "tools/call", {"name": "spike_open_inspector", "arguments": {}})["result"]
        self.assertFalse(opened["isError"])
        pkgs = opened["structuredContent"]["packages"]
        self.assertGreaterEqual(len(pkgs), 6)

        view = self._rpc(31, "tools/call", {"name": "spike_app_inspect_package", "arguments": {"path": pkgs[0]["path"]}})["result"]
        self.assertFalse(view["isError"])
        self.assertTrue(view["structuredContent"]["verified"]["ok"])

        html_path = PLUGIN_ROOT / "app" / "dist" / "index.html"
        if html_path.is_file():
            res = self._rpc(32, "resources/read", {"uri": INSPECTOR_URI})["result"]["contents"][0]
            self.assertEqual(res["mimeType"], INSPECTOR_MIME)
            html = res["text"]
            self.assertLess(len(html.encode("utf-8")), 10 * 1024 * 1024)
            self.assertIsNone(re.search(r'(?:src|href)=["\']https?://', html, re.I))

    def test_cli_refined_smoke(self) -> None:
        pkg = sorted(SPIKE_FORMAT_PACKAGES.glob("*.spike"))[0]
        self.assertEqual(cli_refined_main(["--repo-root", str(PUBLIC_SPIKE_ROOT), "package", "inspect", str(pkg)]), 0)
        self.assertEqual(cli_refined_main(["--repo-root", str(PUBLIC_SPIKE_ROOT), "package", "verify", str(pkg), "--require-results"]), 0)
        self.assertEqual(cli_refined_main(["--repo-root", str(PUBLIC_SPIKE_ROOT), "--summary", "engine", "list"]), 0)

    def test_stdio_subprocess_handshake(self) -> None:
        reqs = (
            '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"stdio","version":"1.0"}}}\n'
            '{"jsonrpc":"2.0","id":2,"method":"prompts/list","params":{}}\n'
        )
        proc = subprocess.run(
            [sys.executable, "-B", str(PLUGIN_ROOT / "server" / "spike_public_mcp.py"), "--repo-root", str(PUBLIC_SPIKE_ROOT), "--package-dir", str(SPIKE_FORMAT_PACKAGES)],
            input=reqs.encode("utf-8"),
            capture_output=True,
            timeout=30,
            check=True,
        )
        lines = [line for line in proc.stdout.decode("utf-8").splitlines() if line.strip()]
        self.assertEqual(len(lines), 2)
        self.assertEqual(json.loads(lines[0])["result"]["serverInfo"]["name"], "spike-public")
        self.assertEqual(len(json.loads(lines[1])["result"]["prompts"]), 4)

    def test_quick_suite_parity_and_trace_z0_references(self) -> None:
        # RFsim microstrip reference: 2.9/1.53/0.035 mm, Er 4.5 -> ~49.8 Ohm
        ms = self._rpc(40, "tools/call", {"name": "spike_quick_trace_z0", "arguments": {"topology": "microstrip", "width_mm": 2.9, "height_mm": 1.53, "thickness_mm": 0.035, "er": 4.5}})["result"]
        self.assertFalse(ms["isError"])
        self.assertAlmostEqual(ms["structuredContent"]["z0_ohm"], 49.8, delta=1.0)
        # RFsim centered stripline reference: 0.6/1.53/0.035 mm, Er 4.5 -> ~50.25 Ohm
        sl = self._rpc(41, "tools/call", {"name": "spike_quick_trace_z0", "arguments": {"topology": "stripline", "width_mm": 0.6, "plane_spacing_mm": 1.53, "thickness_mm": 0.035, "er": 4.5}})["result"]
        self.assertFalse(sl["isError"])
        self.assertAlmostEqual(sl["structuredContent"]["z0_ohm"], 50.25, delta=1.5)
        # Honest unsupported rejection for differential microstrip
        unsup = self._rpc(42, "tools/call", {"name": "spike_quick_trace_z0", "arguments": {"topology": "diff_microstrip", "width_mm": 0.2, "er": 4.2}})["result"]
        self.assertFalse(unsup["isError"])
        self.assertEqual(unsup["structuredContent"]["status"], "unsupported")
        # Protocol profiles (32 profiles)
        prof = self._rpc(43, "tools/call", {"name": "spike_quick_si", "arguments": {"mode": "protocol_profiles"}})["result"]
        self.assertFalse(prof["isError"])
        self.assertGreaterEqual(prof["structuredContent"]["profile_count"], 30)
        # Quick PI / Therm capabilities
        qpi = self._rpc(44, "tools/call", {"name": "spike_quick_pi", "arguments": {"mode": "capabilities"}})["result"]
        self.assertFalse(qpi["isError"])
        qth = self._rpc(45, "tools/call", {"name": "spike_quick_therm", "arguments": {"mode": "capabilities"}})["result"]
        self.assertFalse(qth["isError"])

    def test_autodetect_and_gmsh_frozen_root(self) -> None:
        found = discover_spike_installation(cli_install_dir="D:/Applications/SPIKE")
        if Path("D:/Applications/SPIKE/bundled/spike-worker/spike-worker.exe").is_file():
            self.assertIsNotNone(found["worker_bin"])
            self.assertEqual(found["install_dir"], Path("D:/Applications/SPIKE").resolve())

        staged_gmsh = PLUGIN_ROOT.parents[1] / "python" / "spike_core" / "gmsh_extension_runtime.py"
        if staged_gmsh.is_file():
            import importlib.util
            spec = importlib.util.spec_from_file_location("python.spike_core._staged_gmsh_rt", staged_gmsh)
            assert spec and spec.loader
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            prev = os.environ.get("SPIKE_HOME")
            try:
                os.environ["SPIKE_HOME"] = str(PUBLIC_SPIKE_ROOT)
                self.assertEqual(mod._resolve_source_root(), PUBLIC_SPIKE_ROOT)
            finally:
                if prev is None:
                    os.environ.pop("SPIKE_HOME", None)
                else:
                    os.environ["SPIKE_HOME"] = prev


if __name__ == "__main__":
    unittest.main()
