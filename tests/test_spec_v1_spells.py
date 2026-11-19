"""Tests de la regla compuesta RC, respaldo pre-1900 y corte de spells (Spec v1.0 §4.1)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pyreadr

from etl.core.spells import (
    build_country_year_regime_masks,
    is_year_eligible_rc,
    split_spells_v1,
)


def test_rc_cuts_col_rojas_pinilla_and_esp_franco_on_real_vdem() -> None:
    vdem_path = Path(__file__).resolve().parents[1] / "data" / "raw" / "vdem" / "vdem.RData"
    vd = list(pyreadr.read_r(str(vdem_path)).values())[0]
    sub = vd[vd["country_text_id"].isin(["COL", "ESP", "USA", "GBR"])].copy()
    sub["year_int"] = sub["year"].astype(int)

    tuples = [
        (
            str(r.country_text_id),
            int(r.year_int),
            float(r.v2x_regime) if r.v2x_regime == r.v2x_regime else float("nan"),
            float(r.v2x_polyarchy) if r.v2x_polyarchy == r.v2x_polyarchy else float("nan"),
            float(r.e_lexical_index) if r.e_lexical_index == r.e_lexical_index else float("nan"),
        )
        for r in sub.itertuples(index=False)
    ]
    rc_map, _, _ = build_country_year_regime_masks(tuples)

    # Colombia: cierre del Congreso / dictadura 1949–1957 cortado; tramo principal continuo 1959–2025
    for yr_dict in range(1949, 1958):
        assert rc_map[("COL", yr_dict)] is False, f"COL {yr_dict} debía quedar cortado por RC"
    for yr_dem in range(1959, 2026):
        assert rc_map[("COL", yr_dem)] is True, f"COL {yr_dem} debía ser elegible en RC"

    # España: franquismo y tardofranquismo 1939–1976 cortados; democracia 1977–2025 íntegra
    for yr_fr in range(1939, 1977):
        assert rc_map[("ESP", yr_fr)] is False, f"ESP {yr_fr} debía quedar cortado por RC"
    for yr_es in range(1977, 2026):
        assert rc_map[("ESP", yr_es)] is True, f"ESP {yr_es} debía ser elegible en RC"

    # EE. UU. y Reino Unido: respaldo pre-1900 e_lexical_index >= 3 continuo desde 1789 / 1790
    for yr_us in range(1789, 2026):
        assert rc_map[("USA", yr_us)] is True, f"USA {yr_us} debía ser continuo bajo RC"
    for yr_uk in range(1790, 2026):
        assert rc_map[("GBR", yr_uk)] is True, f"GBR {yr_uk} debía ser continuo bajo RC"


def test_split_spells_enforces_multiparty_and_intermediate_annual_interruption() -> None:
    t = np.array([1946.4, 1949.8, 1958.3, 1962.3, 1966.3], dtype=np.float64)
    y = np.array([1946, 1949, 1958, 1962, 1966], dtype=np.int32)
    ok = np.array([True, True, True, True, True], dtype=bool)
    n_parties = np.array([3, 1, 2, 2, 3], dtype=np.int32)  # 1949 unipartidista -> inválido
    ann_lookup = {yr: (yr not in range(1950, 1958)) for yr in range(1945, 1970)}

    spells = split_spells_v1(
        t,
        y,
        clock="electoral",
        regime_ok_mask=ok,
        annual_regime_lookup=ann_lookup,
        n_parties=n_parties,
        min_points=2,
    )
    assert len(spells) == 1
    assert list(y[spells[0]]) == [1958, 1962, 1966]
    assert is_year_eligible_rc(1880, float("nan"), 0.40, 4.0) is True
    assert is_year_eligible_rc(1880, float("nan"), 0.40, 2.0) is False
