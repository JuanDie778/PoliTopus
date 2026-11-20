"""Tripwire en tiempo de ejecución y pruebas de sellado en copia aislada (`tmp_path`)."""

from __future__ import annotations

import inspect
import json
import shutil
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest

from politopus.runners.redteam_gate2 import run_gate2_redteam
from politopus.runners.run_gate2c import execute_gate2c
from politopus.runners.seal_prereg import (
    PreregSealError,
    seal_preregistro_v1,
    verify_preregistro_v1,
)


def test_runtime_tripwire_all_loads_go_exclusively_through_splits_py(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orig_np_load = np.load
    orig_read_parquet = pd.read_parquet
    calls_seen = []

    def _guarded_np_load(*args: Any, **kwargs: Any) -> Any:
        caller_files = [
            Path(frame.filename).as_posix() for frame in inspect.stack()[1:4]
        ]
        if not any(cf.endswith("etl/core/splits.py") for cf in caller_files):
            raise AssertionError(
                f"Tripwire violado: np.load invocado fuera de etl/core/splits.py: {caller_files}"
            )
        calls_seen.append(str(args[0]))
        return orig_np_load(*args, **kwargs)

    def _guarded_read_parquet(*args: Any, **kwargs: Any) -> Any:
        caller_files = [
            Path(frame.filename).as_posix() for frame in inspect.stack()[1:4]
        ]
        if not any(cf.endswith("etl/core/splits.py") for cf in caller_files):
            raise AssertionError(
                f"Tripwire violado: pd.read_parquet invocado fuera de etl/core/splits.py: {caller_files}"
            )
        return orig_read_parquet(*args, **kwargs)

    monkeypatch.setattr(np, "load", _guarded_np_load)
    monkeypatch.setattr(pd, "read_parquet", _guarded_read_parquet)

    res = execute_gate2c(quick=True, write_outputs=False)
    assert res["summary"]["n_tensors_loaded"] == 16
    assert len(calls_seen) == 16
    for p_str in calls_seen:
        norm_p = p_str.replace("\\", "/")
        assert "/panels/s1_dev/" in norm_p


def test_redteam_gate2_all_eight_vectors_blocked() -> None:
    rep = run_gate2_redteam(write_report=False)
    assert rep["verdict"] == "PASS_ZERO_LEAKS"
    assert rep["blocked_count"] == 8
    assert rep["total_vectors"] == 8


def test_prereg_seal_and_tamper_detection_in_isolated_tmp(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    (tmp_path / "docs").mkdir(parents=True)
    (tmp_path / "data" / "canonical").mkdir(parents=True)
    (tmp_path / "reports" / "gate2").mkdir(parents=True)

    shutil.copy2(repo_root / "docs" / "DATA_QUALITY_SPEC.md", tmp_path / "docs" / "DATA_QUALITY_SPEC.md")
    shutil.copy2(
        repo_root / "data" / "canonical" / "splits_manifest.json",
        tmp_path / "data" / "canonical" / "splits_manifest.json",
    )
    shutil.copy2(
        repo_root / "data" / "canonical" / "gate1_canonical_manifest.json",
        tmp_path / "data" / "canonical" / "gate1_canonical_manifest.json",
    )

    # Poblar reportes sintéticos válidos en tmp_path
    (tmp_path / "reports" / "gate2" / "oracle_battery.json").write_text(
        json.dumps(
            {
                "summary": {
                    "all_nulls_fpr_le_005": True,
                    "max_cycle_fpr": 0.03,
                    "max_horseshoe_fpr": 0.04,
                    "max_panel_independent_fpr": 0.03,
                    "failing_null_cells": [],
                }
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "reports" / "gate2" / "s1dev_calibration.json").write_text(
        json.dumps({"summary": {"n_tensors_loaded": 16, "n_stable_tensors": 15, "n_regime_concordant": 15}}),
        encoding="utf-8",
    )
    (tmp_path / "reports" / "gate2" / "redteam_gate2.json").write_text(
        json.dumps({"verdict": "PASS_ZERO_LEAKS", "blocked_count": 8, "total_vectors": 8}),
        encoding="utf-8",
    )

    sealed = seal_preregistro_v1(project_root=tmp_path)
    ver = verify_preregistro_v1(project_root=tmp_path)
    assert ver["verified"] is True
    assert ver["sha256"] == sealed["sha256"]

    # Alterar 1 byte en PREREGISTRO_v1.json -> verify_preregistro_v1 debe lanzar PreregSealError
    p_json = tmp_path / "docs" / "PREREGISTRO_v1.json"
    p_json.write_bytes(p_json.read_bytes() + b" ")
    with pytest.raises(PreregSealError):
        verify_preregistro_v1(project_root=tmp_path)
