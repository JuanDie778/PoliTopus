"""Tests del cargador con cuarentena load_for_gate('G2') y sello SHA-256 de splits_manifest.json."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from etl.core.splits import (
    QuarantineViolationError,
    evaluate_tensor_quarantine,
    load_for_gate,
    verify_splits_manifest_seal,
    write_splits_manifest_with_seal,
)
from etl.core.tensor import save_poli_state_tensor_v1


def _make_dummy_tensor(
    out_path: Path,
    *,
    iso: str,
    years: np.ndarray,
    is_agg: bool = False,
) -> dict:
    t = years.astype(np.float64) + 0.5
    x = np.column_stack([np.linspace(-0.5, 0.5, len(t)), np.linspace(0.2, 0.6, len(t))])
    se = np.full_like(x, 0.05)
    fl = np.zeros(len(t), dtype=np.uint8)
    q_info = evaluate_tensor_quarantine(iso, years, is_aggregate=is_agg)
    meta = {
        "spell_id": out_path.stem,
        "country_iso3": iso,
        "tensor_family": "VDEM_IDEOL",
        "clock_type": "annual",
        "ideology_kind": "dynamic",
        "is_ideology_primary": True,
        "is_aggregate": is_agg,
        "split_visibility": q_info["split_visibility"],
        "allowed_in_gate2": q_info["allowed_in_gate2"],
        "quality": {"verdict": "PANEL"},
    }
    rec = save_poli_state_tensor_v1(
        out_path,
        t_years=t,
        year_ref=years.astype(np.int32),
        state_raw=x,
        state_unbounded=x.copy(),
        state_se=se,
        exog_shock_flag=fl,
        metadata=meta,
    )
    rec["relpath"] = out_path.relative_to(out_path.parents[1]).as_posix()
    return rec


def test_quarantine_blocks_esp_col_cee_post1995_aggregates_and_tampering(tmp_path: Path) -> None:
    canon_dir = tmp_path / "canonical"
    yrs_s1 = np.arange(1955, 1996, dtype=np.int32)
    yrs_modern = np.arange(1960, 2025, dtype=np.int32)

    rec_cri_s1 = _make_dummy_tensor(canon_dir / "CRI_S1.npz", iso="CRI", years=yrs_s1)
    rec_esp = _make_dummy_tensor(canon_dir / "ESP_S1.npz", iso="ESP", years=yrs_s1)
    rec_col = _make_dummy_tensor(canon_dir / "COL_S1.npz", iso="COL", years=yrs_s1)
    rec_pol = _make_dummy_tensor(canon_dir / "POL_S1.npz", iso="POL", years=yrs_s1)
    rec_usa_modern = _make_dummy_tensor(canon_dir / "USA_FULL.npz", iso="USA", years=yrs_modern)
    rec_agg = _make_dummy_tensor(canon_dir / "WEST_DEM.npz", iso="WEST_DEM", years=yrs_s1, is_agg=True)

    manifest_path = canon_dir / "splits_manifest.json"
    write_splits_manifest_with_seal(
        manifest_path,
        [rec_cri_s1, rec_esp, rec_col, rec_pol, rec_usa_modern, rec_agg],
    )
    verify_splits_manifest_seal(manifest_path)

    # CRI en 1955–1995 pertenece a S1_DEV -> permitido en G2
    loaded = load_for_gate("G2", canon_dir / "CRI_S1.npz", manifest_path=manifest_path, project_root=tmp_path)
    assert loaded["metadata"]["country_iso3"] == "CRI"

    # ESP, COL, POL (CEE_8), USA con años >= 1996 y agregado WEST_DEM -> todos bloqueados en G2
    for blocked_name in ("ESP_S1.npz", "COL_S1.npz", "POL_S1.npz", "USA_FULL.npz", "WEST_DEM.npz"):
        with pytest.raises(QuarantineViolationError):
            load_for_gate("G2", canon_dir / blocked_name, manifest_path=manifest_path, project_root=tmp_path)
        # En Gate 3 sí son legibles
        g3 = load_for_gate("G3", canon_dir / blocked_name, manifest_path=manifest_path, project_root=tmp_path)
        assert "state_raw" in g3["arrays"]

    # Adulterar 1 byte de splits_manifest.json invalida el sello SHA-256 y bloquea G2
    manifest_path.write_text(manifest_path.read_text(encoding="utf-8") + " ", encoding="utf-8")
    with pytest.raises(QuarantineViolationError, match="SHA-256"):
        load_for_gate("G2", canon_dir / "CRI_S1.npz", manifest_path=manifest_path, project_root=tmp_path)
