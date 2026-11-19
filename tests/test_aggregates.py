"""Tests de agregados macro-regionales: exclusión de CEE_8, pesos=1 y canasta fija contra sesgo de composición."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from etl.core.aggregates import compute_annual_regional_aggregate


def test_balanced_basket_eliminates_entry_composition_jump_and_excludes_cee8() -> None:
    rows = []
    rc_map = {}
    pop_map = {}

    # USA y GBR continuos 1950–2025 en valor 0.0; ESP entra en 1977 en -1.5; POL (CEE_8) entra en 1990 en +4.0
    for yr in range(1950, 2026):
        for iso, val, start_yr, pop in (
            ("USA", 0.0, 1950, 200_000_000.0),
            ("GBR", 0.0, 1950, 55_000_000.0),
            ("ESP", -1.5, 1977, 40_000_000.0),
            ("POL", 4.0, 1990, 38_000_000.0),
        ):
            rc_map[(iso, yr)] = yr >= start_yr
            pop_map[(iso, yr)] = pop
            for var, v in (("v2clstown", val), ("v2cacamps", 0.3)):
                rows.append(
                    {
                        "country_iso3": iso,
                        "year_ref": yr,
                        "t_years": float(yr) + 0.5,
                        "variable": var,
                        "value": v,
                        "se": 0.10,
                    }
                )

    df = pd.DataFrame(rows)

    # 1. UNBALANCED_RC incluye USA+GBR antes de 1977 (media 0.0), incorpora ESP desde 1977 (-0.5 EQW),
    #    y JAMÁS incluye POL (CEE_8) aunque esté en el DataFrame con RC=True desde 1990.
    unb = compute_annual_regional_aggregate(
        df,
        region_id="WEST_DEM",
        channel_vars=("v2clstown", "v2cacamps"),
        rc_lookup=rc_map,
        weighting="EQW",
        basket_mode="UNBALANCED_RC",
    )
    idx_1970 = int(np.where(unb["year_ref"] == 1970)[0][0])
    idx_1995 = int(np.where(unb["year_ref"] == 1995)[0][0])
    assert unb["n_countries"][idx_1970] == 2
    assert unb["n_countries"][idx_1995] == 3  # USA, GBR, ESP (POL excluido)
    assert math.isclose(float(unb["state_raw"][idx_1970, 0]), 0.0, abs_tol=1e-12)
    assert math.isclose(float(unb["state_raw"][idx_1995, 0]), -0.5, abs_tol=1e-12)

    # 2. BALANCED_POST1950 retiene solo la canasta fija {GBR, USA} -> cero salto artificial en 1977
    bal50 = compute_annual_regional_aggregate(
        df,
        region_id="WEST_DEM",
        channel_vars=("v2clstown", "v2cacamps"),
        rc_lookup=rc_map,
        pop_lookup=pop_map,
        weighting="POPW",
        basket_mode="BALANCED_POST1950",
    )
    assert bal50["fixed_basket_members"] == ["GBR", "USA"]
    assert np.all(bal50["n_countries"] == 2)
    assert np.allclose(bal50["state_raw"][:, 0], 0.0)

    # Verificación de propagación analítica SE para POPW: w = [55/255, 200/255], se_i = 0.10
    w_uk = 55.0 / 255.0
    w_us = 200.0 / 255.0
    expected_se = math.sqrt((w_uk**2 + w_us**2) * (0.10**2))
    assert np.allclose(bal50["state_se"][:, 0], expected_se)
