"""Resolve optional solver runtimes without importing solver adapters."""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, List


def app_root() -> Path:
    configured = os.environ.get("SPIKE_HOME", "").strip()
    if configured:
        return Path(configured).expanduser().resolve()
    return Path(__file__).resolve().parents[2]


def spike_state_root() -> Path:
    """Return SPIKE's private state directory, honoring SPIKE_STATE_HOME."""
    configured = os.environ.get("SPIKE_STATE_HOME", "").strip()
    if configured:
        return Path(configured).expanduser().resolve()
    root = app_root()
    if os.name == "nt":
        drive = os.path.splitdrive(str(root))[0].upper()
        if drive and drive != "C:":
            return (root / ".local" / "state").resolve()
        if os.environ.get("LOCALAPPDATA"):
            return (Path(os.environ["LOCALAPPDATA"]) / "SPIKE" / "state").resolve()
    if sys.platform == "darwin":
        return (Path.home() / "Library" / "Application Support" / "SPIKE" / "state").resolve()
    xdg = os.environ.get("XDG_STATE_HOME", "").strip()
    return ((Path(xdg).expanduser() if xdg else Path.home() / ".local" / "state") / "spike").resolve()


def spike_scratch_root() -> Path:
    """Return a scratch/job directory root preferring non-C: fixed drives on Windows."""
    configured = os.environ.get("SPIKE_SCRATCH_ROOT", "").strip()
    if configured:
        root = Path(configured).expanduser().resolve()
    elif os.environ.get("SPIKE_STATE_HOME", "").strip():
        root = (Path(os.environ["SPIKE_STATE_HOME"]).expanduser().resolve() / "jobs").resolve()
    else:
        repo = app_root()
        drive = os.path.splitdrive(str(repo))[0].upper()
        if os.name == "nt" and drive and drive != "C:":
            root = (repo / ".local" / "tmp" / "jobs").resolve()
        else:
            root = (spike_state_root() / "jobs").resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


@contextmanager
def temporary_job_dir(prefix: str = "spike-job-") -> Iterator[Path]:
    """Create an isolated temporary job directory inside SPIKE's configured scratch root."""
    root = spike_scratch_root()
    with tempfile.TemporaryDirectory(prefix=prefix, dir=str(root)) as directory:
        yield Path(directory)


def spike_runtime_root() -> Path:
    """Return the shared external runtime root (avoiding per-extension duplication)."""
    configured = os.environ.get("SPIKE_RUNTIME_ROOT", "").strip()
    if configured:
        return Path(configured).expanduser().resolve()
    return (app_root() / "runtime" / "external").resolve()


def external_solvers_root() -> Path | None:
    """Return the configured SPIKE_EXTERNAL_SOLVERS_ROOT directory, if set."""
    configured = os.environ.get("SPIKE_EXTERNAL_SOLVERS_ROOT", "").strip()
    if configured:
        return Path(configured).expanduser().resolve()
    return None


def registered_engine_path(engine_id: str) -> str:
    try:
        from .solver_state import registered_solver_path

        return registered_solver_path(engine_id).strip()
    except (OSError, TypeError, ValueError):
        return ""


def registered_engine_record(engine_id: str) -> dict:
    try:
        from .solver_state import registered_solver_record

        return registered_solver_record(engine_id)
    except ImportError:
        path = registered_engine_path(engine_id)
        return {"path": path} if path else {}
    except (OSError, TypeError, ValueError):
        return {}


def gmsh_runtime_candidates() -> List[dict]:
    """Return ordered Gmsh runtime search roots without importing or executing Gmsh."""
    candidates: List[dict] = []
    seen: set[str] = set()

    def add(source: str, path_value: str | Path) -> None:
        if not path_value:
            return
        raw = str(path_value).strip()
        if not raw:
            return
        norm = os.path.normcase(os.path.abspath(raw))
        if norm in seen:
            return
        seen.add(norm)
        candidates.append({"source": source, "path": str(Path(raw).expanduser())})

    record = registered_engine_record("external.gmsh")
    if record.get("path"):
        add("registered", str(record["path"]))
    for env_key in ("SPIKE_GMSH_HOME", "SPIKE_GMSH_PATH", "GMSH_HOME"):
        if os.environ.get(env_key):
            add(f"env:{env_key}", os.environ[env_key])
    runtime_base = spike_runtime_root()
    for sub in ("gmsh", "gmsh-5.0.0", "gmsh-5.0", "gmsh-4.15.2"):
        add("runtime_pool", runtime_base / sub)
    if runtime_base.is_dir():
        for match in sorted(runtime_base.glob("gmsh*"), reverse=True):
            add("runtime_pool", match)
    ext_root = external_solvers_root()
    if ext_root is not None:
        for sub in ("gmsh", "gmsh-5.0.0", "gmsh-5.0", "gmsh-4.15.2"):
            add("env:SPIKE_EXTERNAL_SOLVERS_ROOT", ext_root / sub)
        if ext_root.is_dir():
            for match in sorted(ext_root.glob("gmsh*"), reverse=True):
                add("env:SPIKE_EXTERNAL_SOLVERS_ROOT", match)
    if os.name == "nt":
        add("external_solvers_fallback", Path("D:/external-solvers/gmsh-5.0.0"))
    which_gmsh = shutil.which("gmsh") or shutil.which("gmsh.exe")
    if which_gmsh:
        add("path", Path(which_gmsh).resolve().parent.parent)
    return candidates


def elmer_runtime_candidates() -> List[Path]:
    """Return ordered ElmerSolver candidate paths preferring registered and configured paths."""
    names = ("ElmerSolver", "ElmerSolver.exe", "elmersolver", "elmersolver.exe")
    candidates: List[Path] = []
    seen: set[str] = set()

    def add_path(path: Path) -> None:
        key = os.path.normcase(os.path.abspath(path))
        if key not in seen:
            seen.add(key)
            candidates.append(path)

    reg = registered_engine_path("external.elmer")
    env = os.environ.get("SPIKE_ELMER_HOME", "").strip()
    for configured in (reg, env):
        if not configured:
            continue
        p = Path(configured).expanduser()
        if p.is_file():
            add_path(p)
        elif p.is_dir():
            for name in names:
                add_path(p / name)
                add_path(p / "bin" / name)
    for root in (
        app_root() / "runtime" / "external" / "elmer",
        spike_runtime_root() / "elmer",
    ):
        for name in names:
            add_path(root / name)
            add_path(root / "bin" / name)
    if spike_runtime_root().is_dir():
        for match in sorted(spike_runtime_root().glob("elmer*"), reverse=True):
            for name in names:
                add_path(match / name)
                add_path(match / "bin" / name)
    ext_root = external_solvers_root()
    if ext_root is not None:
        for sub in ("ElmerFEM", "elmer"):
            for name in names:
                add_path(ext_root / sub / name)
                add_path(ext_root / sub / "bin" / name)
        if ext_root.is_dir():
            for match in sorted(ext_root.glob("[Ee]lmer*"), reverse=True):
                for name in names:
                    add_path(match / name)
                    add_path(match / "bin" / name)
    if os.name == "nt":
        fallback = Path("D:/external-solvers/ElmerFEM")
        for name in names:
            add_path(fallback / name)
            add_path(fallback / "bin" / name)
    for name in names:
        found = shutil.which(name)
        if found:
            add_path(Path(found))
    return candidates


def openems_install_root() -> str:
    return os.environ.get("OPENEMS_INSTALL_PATH", "").strip()


def openems_python() -> str:
    return ""


__all__ = [
    "app_root",
    "elmer_runtime_candidates",
    "external_solvers_root",
    "gmsh_runtime_candidates",
    "openems_install_root",
    "openems_python",
    "registered_engine_path",
    "registered_engine_record",
    "spike_runtime_root",
    "spike_scratch_root",
    "spike_state_root",
    "temporary_job_dir",
]
