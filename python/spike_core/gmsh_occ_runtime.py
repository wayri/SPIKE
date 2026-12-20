# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
"""Pinned local-development Gmsh 4.15.2 / 5.0.0 OCC process, never a packaged solver claim.

Discovers registered D:-hosted or administrator-installed Gmsh API/DLL runtimes
without copying vendor code. Entry artifacts are hash-admitted; this is not a
complete transitive-DLL allowlist or redistributable dependency qualification.
"""
from __future__ import annotations

import ctypes.util
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import sysconfig

from .runtime_locations import app_root, gmsh_runtime_candidates, registered_engine_record
from .sparselizard_process import run_adapter_process

GMSH5_MANIFEST_ENV = "SPIKE_GMSH5_MANIFEST"
API = Path("C:/msys64/ucrt64/lib/gmsh.py")
DLL = Path("C:/msys64/ucrt64/bin/libgmsh.dll")
_LEGACY_415_ARTIFACTS = {
    API: "f4b0935cebde899750293d87a643090e5ea33c9b18d249267f507db68a0e01c3",
    DLL: "a43b4c96644b3c7dc57f79285cd68814ecb3995e582939378a27d238533ed599",
}
ARTIFACTS = dict(_LEGACY_415_ARTIFACTS)
_DEFAULT_ARTIFACTS = dict(ARTIFACTS)
KNOWN_GMSH_PINS = {
    "5.0.0": {
        "api": "0cf10ca82441b39fed84dd94d35d95c420a138ed3085d2de392e2c7d33c50a31",
        "dll": "acc233a368982d54594cdde166fe39056bbc0f01dfde23b9786b6cc08b85482b",
    },
    "4.15.2": {
        "api": "f4b0935cebde899750293d87a643090e5ea33c9b18d249267f507db68a0e01c3",
        "dll": "a43b4c96644b3c7dc57f79285cd68814ecb3995e582939378a27d238533ed599",
    },
}
SUPPORTED_VERSIONS = ("5.0.0", "4.15.2")
MAX_REQUEST = 8 * 1024**2
MAX_RESULT = 256 * 1024**2


def _sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024**2), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _detect_api_version(api_path: Path) -> str:
    try:
        head = api_path.read_text(encoding="utf-8", errors="ignore")[:8192]
    except OSError:
        return ""
    for pattern in (
        r'GMSH_API_VERSION\s*=\s*["\']([0-9]+\.[0-9]+\.[0-9]+)["\']',
        r'__version__\s*=\s*["\']([0-9]+\.[0-9]+\.[0-9]+)["\']',
    ):
        match = re.search(pattern, head)
        if match:
            return match.group(1)
    return ""


def _resolve_root_artifacts(root: Path) -> tuple[Path, Path] | None:
    if not root.exists() or root.is_symlink():
        return None
    if root.is_file() and root.name == "gmsh.py":
        api_path = root
        base = root.parent.parent if root.parent.name in {"lib", "gmsh"} else root.parent
    elif root.is_file() and root.suffix.lower() in {".dll", ".so", ".dylib"}:
        base = root.parent.parent if root.parent.name == "bin" else root.parent
        api_path = next((p for p in (base / "lib" / "gmsh.py", root.parent / "gmsh.py") if p.is_file()), Path())
        if api_path.is_file():
            return api_path, root
        return None
    else:
        base = root
        api_path = next(
            (p for p in (base / "lib" / "gmsh.py", base / "gmsh.py", base / "Lib" / "site-packages" / "gmsh.py") if p.is_file()),
            Path(),
        )
    if not api_path.is_file() or api_path.is_symlink():
        return None
    dll_candidates = (
        base / "bin" / "libgmsh.dll",
        base / "bin" / "gmsh-5.0.dll",
        base / "bin" / "gmsh.dll",
        base / "bin" / "gmsh-4.15.dll",
        base / "lib" / "libgmsh.dll",
        base / "lib" / "gmsh-5.0.dll",
        base / "lib" / "gmsh.dll",
        api_path.parent / "libgmsh.dll",
        api_path.parent / "gmsh-5.0.dll",
        api_path.parent / "gmsh.dll",
        base / "lib" / "libgmsh.so",
    )
    dll_path = next((p for p in dll_candidates if p.is_file() and not p.is_symlink()), None)
    if dll_path is None:
        return None
    return api_path, dll_path


def _resolve_gmsh5_manifest() -> dict | None:
    """Resolve and SHA-256-verify Gmsh 5.0.0 from SPIKE_GMSH5_MANIFEST or <repo>/runtime/external/gmsh/gmsh5-manifest.json."""
    env_manifest = os.environ.get(GMSH5_MANIFEST_ENV, "").strip()
    if env_manifest:
        manifest_path = Path(env_manifest).expanduser()
        source = f"env:{GMSH5_MANIFEST_ENV}"
        required = True
    else:
        manifest_path = app_root() / "runtime" / "external" / "gmsh" / "gmsh5-manifest.json"
        source = "gmsh5_manifest"
        required = False
    if not manifest_path.exists():
        if required:
            raise ValueError("GMSH_HASH: configured SPIKE_GMSH5_MANIFEST does not exist: " + str(manifest_path))
        return None
    if manifest_path.is_symlink() or not manifest_path.is_file() or manifest_path.stat().st_size > 65536:
        raise ValueError("GMSH_HASH: invalid Gmsh 5.0.0 manifest file: " + str(manifest_path))
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"), object_pairs_hook=_unique)
    except (OSError, ValueError) as exc:
        raise ValueError("GMSH_HASH: unreadable Gmsh 5.0.0 manifest: " + str(manifest_path)) from exc
    if not isinstance(manifest, dict) or manifest.get("contract") != "spike/gmsh-runtime-manifest/v1":
        raise ValueError("GMSH_HASH: unsupported Gmsh 5.0.0 manifest contract: " + str(manifest_path))
    version = str(manifest.get("version", "")).strip()
    if version != "5.0.0":
        raise ValueError(f"GMSH_HASH: expected Gmsh 5.0.0 manifest version, got {version!r}")
    api_raw = str(manifest.get("api_path", "")).strip()
    dll_raw = str(manifest.get("dll_path", "")).strip()
    expected_api_sha = str(manifest.get("api_sha256", "")).strip().lower()
    expected_dll_sha = str(manifest.get("dll_sha256", "")).strip().lower()
    if not api_raw or not dll_raw or not expected_api_sha or not expected_dll_sha:
        raise ValueError("GMSH_HASH: incomplete Gmsh 5.0.0 manifest fields: " + str(manifest_path))
    api_path = Path(api_raw).expanduser()
    dll_path = Path(dll_raw).expanduser()
    if not api_path.is_file() or api_path.is_symlink():
        raise ValueError("GMSH_HASH: Gmsh 5.0.0 entry artifact missing or linked: " + str(api_path))
    if not dll_path.is_file() or dll_path.is_symlink():
        raise ValueError("GMSH_HASH: Gmsh 5.0.0 entry artifact missing or linked: " + str(dll_path))
    api_sha = _sha(api_path)
    dll_sha = _sha(dll_path)
    pin = KNOWN_GMSH_PINS["5.0.0"]
    if expected_api_sha != pin["api"] or api_sha != expected_api_sha:
        raise ValueError("GMSH_HASH: Gmsh 5.0.0 gmsh.py digest does not match pin: " + str(api_path))
    if expected_dll_sha != pin["dll"] or dll_sha != expected_dll_sha:
        raise ValueError("GMSH_HASH: Gmsh 5.0.0 DLL digest does not match pin: " + str(dll_path))
    detected_version = _detect_api_version(api_path)
    if detected_version and detected_version != "5.0.0":
        raise ValueError(f"GMSH_HASH: Gmsh 5.0.0 API header mismatch ({detected_version!r}): {api_path}")
    return {
        "api_path": api_path,
        "dll_path": dll_path,
        "version": "5.0.0",
        "source": source,
        "manifest_path": str(manifest_path.resolve()),
        "entry_artifacts": {str(api_path): api_sha, str(dll_path): dll_sha},
    }


def _check_python_for_version(version: str) -> None:
    if sys.platform != "win32" or sys.version_info[:2] < (3, 11):
        raise ValueError("GMSH_RUNTIME: this local development runner supports Windows CPython >= 3.11 only")
    if not str(version).startswith("5.") and sys.version_info[:2] not in {(3, 11), (3, 12)}:
        raise ValueError("GMSH_RUNTIME: legacy Gmsh 4.15.2 supports Windows CPython 3.11/3.12 only")


def _verify_artifacts_map(artifacts: dict[Path, str], *, source: str) -> dict:
    for path, expected in artifacts.items():
        if not path.is_file() or path.is_symlink() or _sha(path) != expected:
            raise ValueError("GMSH_HASH: installed entry artifact does not match the development pin: " + str(path))
    api_path = next((p for p in artifacts if p.name == "gmsh.py"), API)
    dll_path = next((p for p in artifacts if p.name != "gmsh.py"), DLL)
    version = _detect_api_version(api_path) or ("5.0.0" if "5.0" in str(dll_path) else "4.15.2")
    _check_python_for_version(version)
    return {
        "api_path": api_path,
        "dll_path": dll_path,
        "version": version,
        "source": source,
        "entry_artifacts": {str(p): h for p, h in artifacts.items()},
    }


def resolve_gmsh_artifacts() -> dict:
    """Resolve and hash-verify the active Gmsh 5.0.0 default (or 4.15.2 fallback) entry artifacts."""
    if sys.platform != "win32" or sys.version_info[:2] < (3, 11):
        raise ValueError("GMSH_RUNTIME: this local development runner supports Windows CPython >= 3.11 only")

    # 1. Explicit test/caller ARTIFACTS override takes precedence when patched away from default.
    if ARTIFACTS != _DEFAULT_ARTIFACTS and ARTIFACTS:
        existing = [p for p in ARTIFACTS if p.exists()]
        if existing:
            return _verify_artifacts_map(ARTIFACTS, source="pinned_artifacts")

    reg_record = registered_engine_record("external.gmsh")
    reg_sha = str(reg_record.get("sha256", "")).lower()
    reg_version = str(reg_record.get("version", "")).strip()

    def _from_candidate(candidate: dict[str, str]) -> dict | None:
        pair = _resolve_root_artifacts(Path(candidate["path"]))
        if pair is None:
            return None
        api_path, dll_path = pair
        api_sha = _sha(api_path)
        dll_sha = _sha(dll_path)
        version = _detect_api_version(api_path) or reg_version or ("5.0.0" if "5.0" in dll_path.name or "5.0" in str(candidate["path"]) else "4.15.2")
        if candidate["source"] == "registered" and reg_sha:
            if dll_sha != reg_sha and api_sha != reg_sha:
                raise ValueError("GMSH_HASH: registered Gmsh artifact does not match its pinned sha256: " + str(dll_path))
        elif version in KNOWN_GMSH_PINS:
            pin = KNOWN_GMSH_PINS[version]
            if api_sha != pin["api"] or dll_sha != pin["dll"]:
                raise ValueError("GMSH_HASH: installed entry artifact does not match the development pin: " + str(api_path))
        _check_python_for_version(version)
        return {
            "api_path": api_path,
            "dll_path": dll_path,
            "version": version,
            "source": candidate["source"],
            "entry_artifacts": {str(api_path): api_sha, str(dll_path): dll_sha},
        }

    candidates = gmsh_runtime_candidates()
    # 2. Explicitly registered external.gmsh installation.
    for candidate in candidates:
        if candidate["source"] == "registered":
            resolved = _from_candidate(candidate)
            if resolved is not None:
                return resolved

    # 3. Primary default: SHA-256-admitted Gmsh 5.0.0 manifest (SPIKE_GMSH5_MANIFEST -> <repo>/runtime/external/gmsh/gmsh5-manifest.json).
    manifest_resolved = _resolve_gmsh5_manifest()
    if manifest_resolved is not None:
        _check_python_for_version(manifest_resolved["version"])
        return manifest_resolved

    # 4. Non-legacy runtime candidates before falling back to 4.15.2 when 5.0.0 is absent.
    for include_legacy in (False, True):
        for candidate in candidates:
            is_legacy = candidate["source"] == "msys64_legacy"
            if is_legacy != include_legacy or candidate["source"] == "registered":
                continue
            resolved = _from_candidate(candidate)
            if resolved is not None:
                return resolved

    if ARTIFACTS and all(p.exists() for p in ARTIFACTS):
        return _verify_artifacts_map(ARTIFACTS, source="pinned_artifacts")

    missing_target = next(iter(ARTIFACTS), API)
    raise ValueError("GMSH_HASH: installed entry artifact does not match the development pin: " + str(missing_target))


def _provenance_from_resolved(resolved: dict) -> dict:
    info = {
        "version": resolved["version"],
        "default_version": "5.0.0",
        "supported_versions": list(SUPPORTED_VERSIONS),
        "source": resolved["source"],
        "entry_artifacts": resolved["entry_artifacts"],
        "approval": "local-development-only",
        "redistribution_approved": False,
        "transitive_dll_admission": "not_qualified",
    }
    if resolved.get("manifest_path"):
        info["manifest_path"] = resolved["manifest_path"]
    return info


def verify_installation():
    return _provenance_from_resolved(resolve_gmsh_artifacts())


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate control-file key")
        result[key] = value
    return result


def _worker_interpreter():
    """Bypass the Windows venv redirector, retaining a one-process Job limit.

    Paths come solely from the running trusted interpreter configuration.
    Package directories are inserted, not processed with site.addsitedir:
    their .pth files are never executed by this bootstrap.
    """
    executable = Path(sys.executable).resolve()
    packages = list(dict.fromkeys(str(Path(sysconfig.get_path(kind)).resolve())
                                 for kind in ('purelib', 'platlib')))
    if sys.platform == 'win32' and sys.prefix != sys.base_prefix:
        executable = Path(sys._base_executable).resolve()
        configuration = Path(sys.prefix)/'pyvenv.cfg'
        if configuration.is_symlink():
            raise ValueError('GMSH_RUNTIME: linked virtual environment configuration is not admitted')
        if configuration.is_file():
            if configuration.stat().st_size > 8192:
                raise ValueError('GMSH_RUNTIME: oversized virtual environment configuration')
            flags = [line.split('=', 1)[1].strip().lower()
                     for line in configuration.read_text(encoding='utf-8').splitlines()
                     if '=' in line and line.split('=', 1)[0].strip().lower() == 'include-system-site-packages']
            if len(flags) > 1 or any(flag not in ('true', 'false') for flag in flags):
                raise ValueError('GMSH_RUNTIME: ambiguous package inheritance declaration')
            if flags == ['true']:
                packages = list(dict.fromkeys(packages + [
                    str(Path(sysconfig.get_path(kind, vars={'base': sys.base_prefix,
                                                          'platbase': sys.base_exec_prefix})).resolve())
                    for kind in ('purelib', 'platlib')]))
    if not executable.is_file() or any(not Path(path).is_dir() for path in packages):
        raise ValueError('GMSH_RUNTIME: trusted interpreter or package directories unavailable')
    return executable, packages


def worker(request_sha256, *, measure=False):
    """Only called inside the fixed-argument isolated process."""
    from .gmsh_occ_mesher import build_occ_mesh, validate_request
    resolved = resolve_gmsh_artifacts()
    api_path: Path = resolved["api_path"]
    dll_path: Path = resolved["dll_path"]
    provenance = _provenance_from_resolved(resolved)
    path = Path("request.json")
    if path.is_symlink() or path.stat().st_size > MAX_REQUEST:
        raise ValueError("GMSH_REQUEST: invalid request file")
    payload = path.read_bytes()
    if hashlib.sha256(payload).hexdigest() != request_sha256:
        raise ValueError("GMSH_REQUEST_HASH: control file changed after admission")
    request = json.loads(payload, object_pairs_hook=_unique)
    validate_request(request)
    # Accommodate this installation's libgmsh/gmsh-5.0 DLL without changing gmsh.py,
    # and prevent unrelated PATH entries (e.g. FreeFem++ gmsh.dll) from hijacking LoadLibrary.
    with os.add_dll_directory(str(dll_path.parent)):
        previous = ctypes.util.find_library
        previous_path = os.environ.get("PATH", "")
        filtered_path = os.pathsep.join(
            entry for entry in previous_path.split(os.pathsep)
            if entry and "freefem" not in entry.lower()
        )
        os.environ["PATH"] = f"{dll_path.parent}{os.pathsep}{filtered_path}" if filtered_path else str(dll_path.parent)
        try:
            ctypes.util.find_library = lambda name: str(dll_path) if name and name.startswith("gmsh") else previous(name)
            spec = importlib.util.spec_from_file_location("gmsh", api_path)
            gmsh = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(gmsh)
        finally:
            ctypes.util.find_library = previous
            os.environ["PATH"] = previous_path
        gmsh.initialize(["gmsh", "-nopopup"], readConfigFiles=False)
        try:
            if measure:
                from time import perf_counter_ns
                from .process_memory_observation import observe_process_memory
                started = perf_counter_ns()
            result = build_occ_mesh(gmsh, request)
            if measure:
                metrics = {"build_ns": perf_counter_ns() - started, "memory": observe_process_memory()}
                Path("mesh-performance.json").write_text(json.dumps(metrics), encoding="utf-8")
            result["runtime_provenance"] = provenance
            result["request_sha256"] = request_sha256
            gmsh.write("mesh.msh")
        finally:
            gmsh.finalize()
    encoded = json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    if len(encoded) > MAX_RESULT:
        raise ValueError("GMSH_RESULT: result control limit exceeded")
    Path("result.tmp").write_bytes(encoded)
    os.replace("result.tmp", "result.json")


def run_occ_case(request, output_dir, *, timeout_s=180, memory_limit_mb=2048, cancellation_event=None,
                 measure=False):
    """Run a typed OCC mesh job in an OS resource-limited separate process.

    No caller-supplied executable, Python, GEO text, CAD path or shell argument
    is accepted. Existing output directories are refused. Not a filesystem or
    network sandbox, and not a general signed release worker.
    """
    from .gmsh_occ_mesher import validate_request
    if type(measure) is not bool:
        raise ValueError("GMSH_RESOURCE: measure must be boolean")
    validate_request(request)
    provenance = verify_installation()
    if type(timeout_s) is not int or not 1 <= timeout_s <= 600:
        raise ValueError("GMSH_RESOURCE: timeout must be 1..600 seconds")
    if type(memory_limit_mb) is not int or not 256 <= memory_limit_mb <= 8192:
        raise ValueError("GMSH_RESOURCE: memory must be 256..8192 MiB")
    payload = json.dumps(request, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    if len(payload) > MAX_REQUEST:
        raise ValueError("GMSH_RESOURCE: request exceeds 8 MiB")
    executable, packages = _worker_interpreter()
    output = Path(output_dir).resolve()
    output.mkdir(parents=True, exist_ok=False)
    (output/"request.json").write_bytes(payload)
    digest = hashlib.sha256(payload).hexdigest()
    root = Path(__file__).resolve().parents[2]
    from .gmsh_environment import isolated_preflight_source
    source = isolated_preflight_source(root, packages) + (
              "\nfrom python.spike_core.gmsh_occ_runtime import worker\n"
              f"worker({digest!r}, measure={measure!r})\n")
    process = run_adapter_process([str(executable), "-I", "-B", "-S", "-"], cwd=output,
        timeout_s=timeout_s, memory_limit_mb=memory_limit_mb, output_limit_bytes=512*1024**2,
        stream_limit_bytes=4*1024**2, cancellation_event=cancellation_event,
        stdin_payload=source.encode(), windows_active_process_limit=1)
    (output/"worker.log").write_text(process["stdout"]+process["stderr"], encoding="utf-8")
    (output/"process.json").write_text(json.dumps({
        "return_code": process["return_code"], "timeout_s": timeout_s,
        "memory_limit_mb": memory_limit_mb,
        "memory_limit_enforced": process.get("memory_limit_enforced", False),
        "job_assignment_race_closed": process.get("job_assignment_race_closed", False),
        "filesystem_sandbox": False, "redistribution_approved": False,
        "worker_interpreter": str(executable), "worker_interpreter_sha256": _sha(executable),
        "configured_package_directories": packages,
        "dependency_preflight": json.loads((output/'environment.json').read_text(encoding='utf-8'))
            if (output/'environment.json').is_file() else {'status': 'missing'},
    }, indent=2), encoding="utf-8")
    if process["return_code"] != 0:
        raise RuntimeError("GMSH_EXECUTION: mesher failed; inspect " + str(output/"worker.log"))
    environment_path = output/'environment.json'
    if not environment_path.is_file() or environment_path.is_symlink() or environment_path.stat().st_size > 65536:
        raise ValueError('GMSH_DEPENDENCY: missing or invalid isolated environment evidence')
    environment = json.loads(environment_path.read_text(encoding='utf-8'), object_pairs_hook=_unique)
    if environment.get('status') != 'passed' or environment.get('isolated') is not True or environment.get('site_disabled') is not True:
        raise ValueError('GMSH_DEPENDENCY: isolated dependency preflight did not pass')
    result_path = output/"result.json"
    if result_path.is_symlink() or not result_path.is_file() or result_path.stat().st_size > MAX_RESULT:
        raise ValueError("GMSH_RESULT: invalid result artifact")
    result = json.loads(result_path.read_bytes(), object_pairs_hook=_unique)
    if result.get("request_sha256") != digest or result.get("runtime_provenance") != provenance:
        raise ValueError("GMSH_RESULT: provenance binding mismatch")
    result['runtime_environment'] = environment
    manifest = {p.name: _sha(p) for p in output.iterdir() if p.is_file()}
    (output/"SHA256.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return result
