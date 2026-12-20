# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
"""Fail-closed stubs after OpenEMS extension removal in SPIKE 0.5.0."""


def evaluate_mesh_convergence(*args, **kwargs):
    raise RuntimeError("OpenEMS benchmark runner is not included in SPIKE 0.5.0; use EMerge.")


def run_patch_antenna_benchmark(*args, **kwargs):
    raise RuntimeError("OpenEMS benchmark runner is not included in SPIKE 0.5.0; use EMerge.")
