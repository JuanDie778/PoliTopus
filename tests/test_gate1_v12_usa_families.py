"""Tests unitarios de Fase D (Gate 1 v1.2a): conectores USA Gold-Standard Lab (F1–F9), Anti-Tony-Blair y deduplicación."""

from __future__ import annotations

import datetime as dt_mod
import math
from pathlib import Path

import numpy as np
import pytest

from etl.connectors.exec_calendar import (
    integrate_wh_exp_stock_zoh,
    wh_party_for_congress_opening,
    wh_status_at_date,
)
from etl.connectors.stimson import extract_stimson_v12a_long
from etl.connectors.ucsb_app import (
    extract_ucsb_gallup_quarterly_long,
    extract_ucsb_pres_elections_long,
)
from etl.connectors.vdem import extract_vdem_long_and_lookups
from etl.connectors.voteview import extract_usa_voteview_v12a_long
from etl.connectors.vparty import extract_usa_house_popvote_long
from etl.core.quality import m6_boundary_1d_v1
from etl.core.registry import V12A_TENSOR_FAMILIES

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_exec_calendar_zoh_exactness_and_party_transitions() -> None:
    # Semilla en 1933-03-04: D(t_seed) == 0.0 exacto; tras 8.0 años continuos Dem (-1), D == -0.5 exacto
    seed = dt_mod.date(1933, 3, 4)
    from etl.core.timeaxis import date_to_fractional_year

    t0 = date_to_fractional_year(seed)
    vals = integrate_wh_exp_stock_zoh(np.array([t0, t0 + 8.0], dtype=np.float64), seed_date=seed, half_life_yr=8.0)
    assert vals[0] == pytest.approx(0.0, abs=1e-12)
    assert vals[1] == pytest.approx(-0.5, abs=1e-12)

    # Apertura C83 (1953): Eisenhower (Rep=200) investido 1953-01-20 con tenure 0.0
    p83, ten83 = wh_party_for_congress_opening(83)
    assert p83 == 200 and ten83 == pytest.approx(0.0, abs=1e-9)

    # Elección nov-1912: Taft (REP) lleva ~15.67 años de racha republicana desde McKinley 1897-03-04
    st_1912 = wh_status_at_date(dt_mod.date(1912, 11, 5))
    assert st_1912["coalition_key"] == "REP"
    assert 15.6 < float(st_1912["tenure_yr"]) < 15.8


def test_voteview_deduplication_no_silent_reweight_and_anti_blair() -> None:
    df_vv, meta = extract_usa_voteview_v12a_long(REPO_ROOT, ["USA"])
    assert not df_vv.empty

    # Impacto constitucional verificado en C70..C104: mediana Cámara 434, máx 437; Senado máx 100
    assert meta["house_c70_c104_dedup_min_med_max"][1] == 434
    assert meta["house_c70_c104_dedup_min_med_max"][2] == 437
    assert meta["senate_c70_c104_dedup_min_med_max"][2] == 100

    # F2b jamás imputa ni incluye C40 (1867), C45 (1877), C46 (1879), C71 (1929), C72 (1931)
    assert meta["president_missing_c35_c104"] == [40, 45, 46, 71, 72]
    assert meta["president_missing_c73_c104"] == []
    f2b = df_vv[df_vv["tensor_family"] == "USA_VOTEVIEW_TRIFECTA_BIENNIAL"]
    assert int(f2b["year_ref"].min()) == 1933
    assert len(f2b[f2b["year_ref"] <= 1995]["year_ref"].unique()) == 32

    # Regla Anti-Tony-Blair pre-1933: F1, F6 y F9 declaran ideology_kind == "none" en 100% de sus canales
    for fid in (
        "USA_EXEC_COMPETITION_BIENNIAL",
        "USA_HOUSE_POPVOTE_BIENNIAL",
        "USA_PRES_ELECTION_INCUMBENCY",
    ):
        spec = V12A_TENSOR_FAMILIES[fid]
        assert spec.causal_class == "A"
        assert spec.ideology_kind == "none"
        assert spec.channel_ideology_kinds is not None
        assert all(k == "none" for k in spec.channel_ideology_kinds)


def test_stimson_f4_f5_vparty_f6_vdem_f7_and_ucsb_f8_f9() -> None:
    # F4 y F5: descarte estricto de fila 'Average'
    df_st, st_meta = extract_stimson_v12a_long(REPO_ROOT, ["USA"])
    f4_95 = df_st[(df_st["tensor_family"] == "USA_MACRO_POLITY_ANNUAL") & (df_st["year_ref"] <= 1995)]
    f5_95 = df_st[(df_st["tensor_family"] == "USA_MOOD_QUARTERLY") & (df_st["year_ref"] <= 1995)]
    assert len(f4_95[f4_95["variable"] == "stimson_mood_annual_lr"]) == 44
    assert len(f5_95[f5_95["variable"] == "stimson_mood_qtr_lr"]) == 149
    assert st_meta["present"] is True

    # F6: 48 elecciones legislativas 1900..1994 sin depender de v2pariglef
    df_f6, recs_95 = extract_usa_house_popvote_long(REPO_ROOT, ["USA"])
    assert len(recs_95) == 48
    assert recs_95[0]["year_ref"] == 1900 and recs_95[-1]["year_ref"] == 1994
    assert not df_f6.empty

    # F7: v2x_horacc en USA 1900..1995 supera 1.0 y JAMÁS recibe logit M6
    df_vd, _ = extract_vdem_long_and_lookups(REPO_ROOT, ["USA"])
    f7_hor = df_vd[
        (df_vd["tensor_family"] == "USA_INST_EROSION_ANNUAL")
        & (df_vd["variable"] == "v2x_horacc")
        & (df_vd["year_ref"] <= 1995)
    ]["value"].to_numpy(dtype=np.float64)
    assert len(f7_hor) == 96
    assert float(np.min(f7_hor)) > 1.0
    m6_info, u_hor = m6_boundary_1d_v1(f7_hor, V12A_TENSOR_FAMILIES["USA_INST_EROSION_ANNUAL"].channel_bounds[0])
    assert m6_info["is_bounded"] is False and m6_info["logit_applied"] is False
    assert np.array_equal(u_hor, f7_hor)

    # F8 y F9: UCSB APP cacheadas con 42/42 elecciones <=1992 (0 excluidas, incluyendo 1860, 1912 y 1984)
    df_f8, m8 = extract_ucsb_gallup_quarterly_long(REPO_ROOT, ["USA"])
    df_f9, m9 = extract_ucsb_pres_elections_long(REPO_ROOT, ["USA"])
    assert not df_f8.empty and m8["quarters_total"] >= 300
    assert not df_f9.empty
    assert m9["excluded_elections"] == []
    assert m9["elections_le1995"] == 42
    years_f9_95 = [r["year_ref"] for r in m9["f9_le1995_records"]]
    assert 1860 in years_f9_95 and 1912 in years_f9_95 and 1984 in years_f9_95
    rec_1912 = next(r for r in m9["f9_le1995_records"] if r["year_ref"] == 1912)
    # En 1912 Taft (incumbente REP, 23.2%) perdió claramente frente a Wilson (41.8%) -> margen negativo
    assert rec_1912["inc_pop_margin_2p"] < -20.0
    assert math.isfinite(rec_1912["inc_ev_share"]) and rec_1912["inc_ev_share"] < 5.0
