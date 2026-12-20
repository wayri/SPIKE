# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
"""Typed geometry-only Gmsh extension entrypoint (4.15.2 pinned + 5.0.0 opt-in v2)."""
import argparse
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from extension_sdk.python.spike_extension_sdk import read_request, write_result
from python.spike_core.gmsh_extension_runtime import dispatch


def execute_v2(request):
    contribution = request.get("contribution_id")
    params = request.get("context", {}).get("parameters", {})
    if contribution == "gmsh-probe-v2":
        from extensions.gmsh_suite.profile_v2 import probe_gmsh_profiles
        return {
            "contract": "spike/extension-result/v1",
            "status": "completed",
            "title": "Gmsh dual-profile runtime probe",
            "data": {**probe_gmsh_profiles(), "solved": False, "production_qualified": False},
        }
    return dispatch(request)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--request', required=True)
    parser.add_argument('--result', required=True)
    args = parser.parse_args()
    write_result(args.result, execute_v2(read_request(args.request)))


if __name__ == '__main__':
    main()
