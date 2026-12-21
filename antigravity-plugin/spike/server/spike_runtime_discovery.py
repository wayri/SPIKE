# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 wayri
"""Pure-stdlib cross-platform discovery and frozen-worker relay for Public SPIKE."""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Sequence

RELEASE_URL = "https://github.com/wayri/SPIKE/releases"


def worker_binary_in(root: Path) -> Path | None:
    if not root.is_dir():
        return None
    names = ("spike-worker.exe", "spike-worker") if os.name == "nt" else ("spike-worker", "spike-worker.exe")
    for rel in (
        Path("bundled") / "spike-worker",
        Path("resources") / "worker" / "spike-worker",
        Path("worker") / "spike-worker",
        Path("."),
    ):
        for name in names:
            cand = root / rel / name
            if cand.is_file():
                return cand.resolve()
    return None


def is_source_root(root: Path) -> bool:
    return root.is_dir() and (root / "python" / "spike_core" / "mcp_server.py").is_file()


def _windows_registry_install_dirs() -> list[Path]:
    if os.name != "nt":
        return []
    found: list[Path] = []
    try:
        import winreg
    except ImportError:
        return found
    hives = (
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
    )
    for hive, subkey_root in hives:
        try:
            with winreg.OpenKey(hive, f"{subkey_root}\\SPIKE") as key:
                loc, _ = winreg.QueryValueEx(key, "InstallLocation")
                if loc:
                    found.append(Path(str(loc)).expanduser())
        except OSError:
            pass
        try:
            with winreg.OpenKey(hive, subkey_root) as root_key:
                idx = 0
                while True:
                    try:
                        name = winreg.EnumKey(root_key, idx)
                    except OSError:
                        break
                    idx += 1
                    try:
                        with winreg.OpenKey(root_key, name) as sk:
                            display, _ = winreg.QueryValueEx(sk, "DisplayName")
                            if "spike" not in str(display).lower():
                                continue
                            loc, _ = winreg.QueryValueEx(sk, "InstallLocation")
                            if loc:
                                found.append(Path(str(loc)).expanduser())
                    except OSError:
                        continue
        except OSError:
            continue
    return found


def discover_spike_installation(
    *,
    plugin_root: Path,
    cli_repo_root: str | None = None,
    cli_install_dir: str | None = None,
    cli_worker_bin: str | None = None,
) -> dict[str, Path | None]:
    """Auto-discover Public SPIKE source root, install dir, and frozen worker binary."""
    explicit_worker = cli_worker_bin or os.environ.get("SPIKE_WORKER_BIN")
    worker_bin: Path | None = None
    if explicit_worker:
        p = Path(explicit_worker).expanduser().resolve()
        if p.is_file():
            worker_bin = p

    candidates: list[Path] = []
    explicit_vals = (
        cli_repo_root,
        cli_install_dir,
        os.environ.get("SPIKE_REPO_ROOT"),
        os.environ.get("SPIKE_INSTALL_DIR"),
        os.environ.get("SPIKE_HOME"),
    )
    for val in explicit_vals:
        if val and str(val).strip():
            candidates.append(Path(str(val)).expanduser())

    for parent in plugin_root.parents:
        if is_source_root(parent):
            candidates.append(parent)
            break

    if os.name == "nt":
        candidates.extend(_windows_registry_install_dirs())
        for env_key in ("LOCALAPPDATA", "ProgramFiles", "ProgramFiles(x86)"):
            base = os.environ.get(env_key)
            if base:
                candidates.append(Path(base) / "SPIKE")
        candidates.append(Path("D:/Applications/SPIKE"))
        for exe in ("spike.cmd", "spike.exe", "spike"):
            which = shutil.which(exe)
            if which:
                candidates.append(Path(which).resolve().parent)
    elif sys.platform == "darwin":
        candidates.extend([
            Path("/Applications/SPIKE.app/Contents/Resources"),
            Path.home() / "Applications" / "SPIKE.app" / "Contents" / "Resources",
        ])
        which = shutil.which("spike")
        if which:
            candidates.append(Path(which).resolve().parent)
    else:
        candidates.extend([
            Path("/app/share/spike"),
            Path("/usr/share/spike"),
            Path.home() / ".local" / "share" / "spike",
        ])
        which = shutil.which("spike")
        if which:
            candidates.append(Path(which).resolve().parent)

    valid_dirs: list[Path] = []
    seen: set[Path] = set()
    for raw in candidates:
        try:
            cand = raw.resolve()
        except OSError:
            continue
        if cand in seen or not cand.is_dir():
            continue
        seen.add(cand)
        valid_dirs.append(cand)

    def _score(cand: Path) -> tuple[int, int, int]:
        has_refined = int((cand / "python" / "spike_core" / "mcp_refined_tools.py").is_file())
        has_worker = int(worker_binary_in(cand) is not None)
        has_src = int(is_source_root(cand))
        return (has_refined, has_worker, has_src)

    explicit_count = sum(1 for val in explicit_vals if val and str(val).strip())
    ordered = valid_dirs[:explicit_count] + sorted(valid_dirs[explicit_count:], key=_score, reverse=True)

    repo_root: Path | None = None
    install_dir: Path | None = None
    for cand in ordered:
        if worker_bin is None:
            wb = worker_binary_in(cand)
            if wb is not None:
                worker_bin = wb
                if install_dir is None:
                    install_dir = cand
        if repo_root is None and is_source_root(cand):
            repo_root = cand
            if install_dir is None and worker_binary_in(cand) is not None:
                install_dir = cand

    if install_dir is None and worker_bin is not None:
        for parent in worker_bin.parents:
            if is_source_root(parent) or (parent / "extensions").is_dir():
                install_dir = parent
                if repo_root is None and is_source_root(parent):
                    repo_root = parent
                break

    return {"repo_root": repo_root, "install_dir": install_dir, "worker_bin": worker_bin}


def runtime_deps_available(repo_root: Path | None) -> bool:
    if repo_root is None:
        return False
    for mod in ("jsonschema", "numpy", "scipy"):
        if importlib.util.find_spec(mod) is None:
            return False
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    try:
        return importlib.util.find_spec("python.spike_core.mcp_server") is not None
    except (ImportError, ValueError):
        return False


def relay_to_frozen_worker(
    worker_bin: Path,
    *,
    plugin_root: Path,
    script_path: Path,
    install_dir: Path | None,
    repo_root: Path | None,
    package_dirs: Sequence[str],
    app_html: str | None,
) -> int:
    """Delegate stdio byte-for-byte to the bundled frozen spike-worker binary."""
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if install_dir is not None:
        env.setdefault("SPIKE_HOME", str(install_dir))
    if repo_root is not None:
        env.setdefault("SPIKE_REPO_ROOT", str(repo_root))
    extra: list[str] = ["--plugin-root", str(plugin_root)]
    if repo_root is not None:
        extra.extend(["--repo-root", str(repo_root)])
    for pdir in package_dirs:
        extra.extend(["--package-dir", str(pdir)])
    if app_html:
        extra.extend(["--app-html", str(app_html)])

    use_ext_host = os.environ.get("SPIKE_WORKER_RELAY_MODE", "").strip().lower() == "extension-host"
    if not use_ext_host:
        probe = subprocess.run(
            [str(worker_bin), "--public-mcp", "--check"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=15,
            env=env,
        )
        use_ext_host = not (probe.returncode == 0 and b"SPIKE_PUBLIC_MCP_OK" in probe.stdout)

    if use_ext_host:
        cmd = [str(worker_bin), "--extension-host", str(script_path.resolve()), "--in-worker", *extra]
    else:
        cmd = [str(worker_bin), "--public-mcp", *extra]

    proc = subprocess.Popen(cmd, stdin=sys.stdin.buffer, stdout=sys.stdout.buffer, stderr=sys.stderr.buffer, env=env)
    return int(proc.wait())
