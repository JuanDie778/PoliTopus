"""Tests del contrato PoliStateTensor v1.0: C_CONTIGUOUS, máscara exog de 4 bits y cero interpolación."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from etl.core.tensor import (
    BIT_GLOBAL_SHOCK,
    BIT_INTERNAL_CONFLICT,
    BIT_NATIONAL_RECESSION,
    BIT_REGIME_TRANSITION,
    build_exog_shock_mask_v1,
    save_poli_state_tensor_v1,
    verify_poli_state_tensor_v1,
)


def test_exog_bitmask_and_tensor_v1_invariants(tmp_path: Path) -> None:
    years = np.array([2007, 2008, 2009, 2010], dtype=np.int32)
    t = years.astype(np.float64) + 0.5

    mask = build_exog_shock_mask_v1(
        years,
        country_iso3="CRI",
        gdp_growth_lookup={("CRI", 2009): -2.5, ("CRI", 2010): 3.1},
        conflict_lookup={("CRI", 2007): True},
        transition_lookup={("CRI", 2010): True},
    )
    assert mask[0] == BIT_INTERNAL_CONFLICT
    assert mask[1] == BIT_GLOBAL_SHOCK
    assert mask[2] == (BIT_GLOBAL_SHOCK | BIT_NATIONAL_RECESSION)
    assert mask[3] == BIT_REGIME_TRANSITION

    x = np.asfortranarray(np.column_stack([t - 2008.0, np.ones_like(t)]))  # forzar entrada F-order para probar conversión a C
    se = np.full_like(x, 0.04)
    out_file = tmp_path / "CRI_VDEM_IDEOL_RC_S1.npz"

    save_poli_state_tensor_v1(
        out_file,
        t_years=t,
        year_ref=years,
        state_raw=x,
        state_unbounded=x,
        state_se=se,
        exog_shock_flag=mask,
        metadata={
            "spell_id": "CRI_VDEM_IDEOL_RC_S1",
            "country_iso3": "CRI",
            "tensor_family": "VDEM_IDEOL",
            "clock_type": "annual",
            "ideology_kind": "dynamic",
            "is_ideology_primary": True,
            "split_visibility": "S3_ERA",
            "allowed_in_gate2": False,
            "quality": {"verdict": "PANEL"},
        },
        allowed_timestamps=set(t.tolist()),
    )

    meta = verify_poli_state_tensor_v1(out_file)
    assert meta["year_start"] == 2007 and meta["year_end"] == 2010

    # Intentar guardar un timestamp interpolado no presente en staging debe lanzar ValueError
    with pytest.raises(ValueError, match="cero interpolación"):
        save_poli_state_tensor_v1(
            tmp_path / "bad_interp.npz",
            t_years=np.array([2007.5, 2008.0], dtype=np.float64),
            year_ref=np.array([2007, 2008], dtype=np.int32),
            state_raw=x[:2],
            state_unbounded=x[:2],
            state_se=se[:2],
            exog_shock_flag=mask[:2],
            metadata=meta,
            allowed_timestamps=set(t.tolist()),
        )
