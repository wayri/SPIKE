# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
"""External engine catalog facade (OpenEMS extension retired in SPIKE 0.5.0)."""

from __future__ import annotations

from .external_engine_discovery import discover_adapter_pending_engines


def external_engine_catalog(*, refresh: bool = False) -> dict:
    """Return discovered optional external engines without importing retired OpenEMS."""
    engines = discover_adapter_pending_engines(refresh=refresh)
    return {"contract": "spike/external-engines/v1", "engines": engines, "count": len(engines)}


def prepare_openems_case(*args, **kwargs):
    raise RuntimeError("OpenEMS extension is not included in SPIKE 0.5.0; use EMerge.")


def run_openems_case(*args, **kwargs):
    raise RuntimeError("OpenEMS extension is not included in SPIKE 0.5.0; use EMerge.")


__all__ = ["external_engine_catalog", "prepare_openems_case", "run_openems_case"]
