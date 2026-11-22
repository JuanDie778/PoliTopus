"""Tripwire en tiempo de ejecución y pruebas de sellado autorizado en copia aislada (`tmp_path`)."""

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
from politopus.runners.run_gate2c_v12 import execute_gate2c_v12
from politopus.runners.seal_prereg import (
    FROZEN_ENGINE_MODULES,
    PreregSealError,
    seal_preregistro_v1,
    seal_preregistro_v12,
    verify_preregistro_v12,
    write_prereg_draft,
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

    calls_seen.clear()
    res_v12 = execute_gate2c_v12(quick=True, write_outputs=False)
    assert res_v12["summary"]["n_tensors_loaded"] == 28
    assert len(calls_seen) == 28
    for p_str in calls_seen:
        norm_p = p_str.replace("\\", "/")
        assert ("/panels/s1_dev/" in norm_p) or ("/panels/s1_long_dev/" in norm_p)


def test_redteam_gate2_all_eleven_vectors_blocked() -> None:
    rep = run_gate2_redteam(target="v1.2", write_report=False)
    assert rep["verdict"] == "PASS_ZERO_LEAKS"
    assert rep["blocked_count"] == 11
    assert rep["total_vectors"] == 11


def test_prereg_v12_seal_authorization_and_tamper_detection_in_isolated_tmp(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    (tmp_path / "docs").mkdir(parents=True)
    (tmp_path / "data" / "canonical").mkdir(parents=True)
    (tmp_path / "etl" / "contracts").mkdir(parents=True)
    (tmp_path / "politopus").mkdir(parents=True)
    (tmp_path / "reports" / "gate2" / "v1_2").mkdir(parents=True)

    for rel_mod in FROZEN_ENGINE_MODULES:
        shutil.copy2(repo_root / rel_mod, tmp_path / rel_mod)

    shutil.copy2(repo_root / "docs" / "DATA_QUALITY_SPEC.md", tmp_path / "docs" / "DATA_QUALITY_SPEC.md")
    shutil.copy2(
        repo_root / "data" / "canonical" / "splits_manifest.json",
        tmp_path / "data" / "canonical" / "splits_manifest.json",
    )
    shutil.copy2(
        repo_root / "data" / "canonical" / "gate1_canonical_manifest.json",
        tmp_path / "data" / "canonical" / "gate1_canonical_manifest.json",
    )
    shutil.copy2(
        repo_root / "etl" / "contracts" / "gate1_v1_2_family_contracts.json",
        tmp_path / "etl" / "contracts" / "gate1_v1_2_family_contracts.json",
    )
    shutil.copy2(
        repo_root / "etl" / "contracts" / "gate1_v1_2b_addendum.json",
        tmp_path / "etl" / "contracts" / "gate1_v1_2b_addendum.json",
    )

    (tmp_path / "reports" / "gate2" / "v1_2" / "oracle_battery_v12.json").write_text(
        json.dumps(
            {
                "summary": {
                    "all_nulls_fpr_le_005": True,
                    "max_cycle_fpr": 0.03,
                    "max_chirality_fpr": 0.03,
                    "max_horseshoe_fpr": 0.04,
                    "max_drift_fpr": 0.03,
                    "max_panel_independent_fpr": 0.03,
                    "failing_null_cells": [],
                }
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "reports" / "gate2" / "v1_2" / "s1dev_v12_calibration.json").write_text(
        json.dumps(
            {
                "summary": {
                    "n_tensors_loaded": 28,
                    "n_stable_tensors": 26,
                    "n_regime_concordant": 25,
                    "legacy_16_verdict_parity_count": 16,
                    "n_tipo_a_seismograph_evaluated": 9,
                    "n_tipo_a_single_channel_not_evaluable": 2,
                }
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "reports" / "gate2" / "v1_2" / "redteam_gate2_v12.json").write_text(
        json.dumps({"verdict": "PASS_ZERO_LEAKS", "blocked_count": 11, "total_vectors": 11}),
        encoding="utf-8",
    )

    # 1. Sellado v1 legado bloqueado permanentemente incluso en tmp_path
    with pytest.raises(PreregSealError, match="superseded by v1.2"):
        seal_preregistro_v1(project_root=tmp_path)

    # 2. Preview genera borrador preregistro_v1_2_usa_draft.json + .md sin crear archivo en docs/
    draft = write_prereg_draft(project_root=tmp_path, target="v1.2")
    assert Path(draft["draft_path"]).name == "preregistro_v1_2_usa_draft.json"
    assert (tmp_path / "reports" / "gate2" / "v1_2" / "preregistro_v1_2_usa_draft.md").is_file()
    assert list((tmp_path / "docs").glob("PREREGISTRO_v1*")) == []

    # 3. Sellado sin --authorize-draft-sha o con SHA erróneo falla
    with pytest.raises(PreregSealError, match="authorize-draft-sha"):
        seal_preregistro_v12(project_root=tmp_path, authorize_draft_sha="")
    with pytest.raises(PreregSealError, match="authorize-draft-sha"):
        seal_preregistro_v12(project_root=tmp_path, authorize_draft_sha="f" * 64)

    # 4. Con el SHA exacto del borrador, sella PREREGISTRO_v1.2_USA.json + .sha256 y verifica
    sealed = seal_preregistro_v12(project_root=tmp_path, authorize_draft_sha=draft["sha256"])
    p_json = tmp_path / "docs" / "PREREGISTRO_v1.2_USA.json"
    p_sha = tmp_path / "docs" / "PREREGISTRO_v1.2_USA.sha256"
    assert p_json.is_file() and p_sha.is_file()
    ver = verify_preregistro_v12(project_root=tmp_path)
    assert ver["verified"] is True
    assert ver["sha256"] == sealed["sha256"]

    # 5. Adulterar 1 byte de un módulo matemático en politopus/*.py dispara PreregSealError
    ws_copy = tmp_path / "politopus" / "wsindy.py"
    orig_ws_bytes = ws_copy.read_bytes()
    ws_copy.write_bytes(orig_ws_bytes + b"# drift\n")
    with pytest.raises(PreregSealError, match="frozen_engine_sha256"):
        verify_preregistro_v12(project_root=tmp_path)
    ws_copy.write_bytes(orig_ws_bytes)
    assert verify_preregistro_v12(project_root=tmp_path)["verified"] is True

    # 6. Adulterar 1 byte de PREREGISTRO_v1.2_USA.json dispara PreregSealError
    p_json.write_bytes(p_json.read_bytes() + b" ")
    with pytest.raises(PreregSealError):
        verify_preregistro_v12(project_root=tmp_path)
