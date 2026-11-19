"""Tests de la Regla Anti-Tony-Blair (Spec v1.0 §3.1): bloqueo total de static_party como ideología primaria."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from etl.connectors.parlgov import extract_parlgov_competition_long
from etl.core.quality import evaluate_spell_quality_v1
from etl.core.registry import TENSOR_FAMILIES
from etl.core.tensor import save_poli_state_tensor_v1


def test_registry_has_no_static_party_ideology_primary() -> None:
    for fam_id, spec in TENSOR_FAMILIES.items():
        if spec.is_ideology_primary:
            assert spec.ideology_kind == "dynamic", f"{fam_id} viola Regla Anti-Tony-Blair"


def test_quality_and_tensor_reject_static_party_primary(tmp_path: Path) -> None:
    t = np.linspace(1970.0, 2018.0, 14, dtype=np.float64)
    y = np.linspace(1970, 2018, 14, dtype=np.int32)
    x = np.column_stack([np.sin(np.linspace(0, 5, 14)), np.cos(np.linspace(0, 5, 14))])
    se = np.full_like(x, 0.1)
    fl = np.zeros(14, dtype=np.uint8)

    metrics, arrays = evaluate_spell_quality_v1(
        t,
        y,
        x,
        se,
        fl,
        clock="electoral",
        step_hold_by_design=False,
        channel_names=("parlgov_static_lr", "dalton"),
        channel_bounds=((-5.0, 5.0), (0.0, 1.0)),
        causal_class="B",
        causal_note="static test",
        ideology_kind="static_party",
        is_ideology_primary=True,
        se_kind="none",
    )
    assert metrics["m4"]["anti_blair_pass"] is False
    assert metrics["verdict"] == "RECHAZADO"

    with pytest.raises(ValueError, match="Anti-Tony-Blair"):
        save_poli_state_tensor_v1(
            tmp_path / "bad_static.npz",
            t_years=arrays["t_years"],
            year_ref=arrays["year_ref"],
            state_raw=arrays["state_raw"],
            state_unbounded=arrays["state_unbounded"],
            state_se=arrays["state_se"],
            exog_shock_flag=arrays["exog_shock_flag"],
            metadata={
                "spell_id": "GBR_BAD_S1",
                "country_iso3": "GBR",
                "tensor_family": "BAD_STATIC",
                "clock_type": "electoral",
                "ideology_kind": "static_party",
                "is_ideology_primary": True,
                "split_visibility": "S1_DEV",
                "allowed_in_gate2": True,
                "quality": metrics,
            },
        )


def test_parlgov_connector_excludes_static_left_right() -> None:
    root = Path(__file__).resolve().parents[1]
    df = extract_parlgov_competition_long(root, ["GBR"])
    assert not df.empty
    assert "parlgov_lr_center" not in set(df["variable"].unique())
    assert set(df["variable"].unique()) == {"enp_votes", "top2_concentration"}
