"""Tests unitarios y de integración `Gate 1 v2.0b_marpor` (MARPOR MPDS2025a + ESP CIS + Red Team V16–V20)."""

from __future__ import annotations

import datetime as dt_mod
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from etl.connectors.col_kit import extract_col_electoral_competition_long
from etl.connectors.ead_approval import SEMI_PRES_COUNTRY_SERIES
from etl.connectors.esp_cis import (
    CIS_ESP_PARTY_TO_MARPOR_CODE,
    extract_esp_cis_sympathy_long,
    lookup_esp_party_causal_rile,
    probe_esp_cis,
)
from etl.connectors.garzia_ap import extract_garzia_staging_and_tensor
from etl.connectors.gbr_mood import extract_gbr_policy_mood_long
from etl.connectors.marpor import (
    GALTAN_GAL_COLS,
    GALTAN_TAN_COLS,
    MARPOR_COUNTRY_TO_ISO3,
    RILE_LEFT_COLS,
    RILE_RIGHT_COLS,
    extract_marpor_cabinet_supply_v2,
    extract_party_poles_marpor_v2,
    fetch_marpor_v2,
    load_mpds_dataframe,
    lookup_causal_party_manifesto,
    resolve_parlgov_cabinet_marpor_rile,
)
from etl.core.bloc_sign import (
    LookAheadViolationError,
    integrate_piecewise_zoh_stock,
    resolve_dynamic_bloc_sign,
)
from etl.core.redteam_v2 import run_redteam_v2_suite
from etl.core.splits import (
    S1_DEV_COUNTRIES,
    QuarantineViolationError,
    load_for_gate,
    verify_splits_manifest_seal,
)
from etl.core.timeaxis import quarter_midpoint_timeaxis

REPO_ROOT = Path(__file__).resolve().parents[1]


def _write_synthetic_mpds_csv(csv_path: Path) -> Path:
    """Crea un CSV sintético MPDS realista (GBR + ESP + COL) con columnas per* para RILE y GALTAN."""
    # Partidos reales ParlGov GBR: cmp 51320 (Labour), 51620 (Conservative), 51421 (LibDem)
    # Partidos reales ParlGov ESP: cmp 33320 (PSOE), 33610 (PP)
    # Partidos COL (country=152)
    base_cols = {c: 0.0 for c in set(RILE_RIGHT_COLS) | set(RILE_LEFT_COLS) | set(GALTAN_TAN_COLS) | set(GALTAN_GAL_COLS)}
    rows = []

    def _mk(country_code: int, edate: str, date_int: int, party_id: int, pervote: float, rile: float, tan: float, gal: float, total: int = 400, presvote: float = math.nan):
        r = dict(base_cols)
        if rile >= 0:
            r["per401"] = abs(rile)
        else:
            r["per404"] = abs(rile)
        r["per601"] = tan
        r["per501"] = gal
        r.update(
            {
                "country": country_code,
                "edate": edate,
                "date": date_int,
                "party": party_id,
                "pervote": pervote,
                "presvote": presvote,
                "absseat": int(round(pervote * 6.0)),
                "totseats": 600,
                "rile": rile,
                "total": total,
            }
        )
        return r

    # GBR 1979, 1983, 1987, 1992, 1997 (incluye giro centrista New Labour 1997 para Anti-Tony-Blair!)
    gbr_spec = [
        ("03/05/1979", 197905, -24.0, 26.0, -5.0),
        ("09/06/1983", 198306, -32.0, 28.0, -4.0),
        ("11/06/1987", 198706, -18.0, 25.0, -2.0),
        ("09/04/1992", 199204, -12.0, 22.0, -1.0),
        ("01/05/1997", 199705, 4.0, 20.0, -3.0),
    ]
    for ed, di, r_lab, r_con, r_lib in gbr_spec:
        rows.append(_mk(51, ed, di, 51320, 38.0, r_lab, tan=4.0, gal=16.0))
        rows.append(_mk(51, ed, di, 51620, 42.0, r_con, tan=18.0, gal=3.0))
        rows.append(_mk(51, ed, di, 51421, 18.0, r_lib, tan=5.0, gal=14.0))

    # ESP 1982, 1986, 1989, 1993, 1996
    for ed, di, r_psoe, r_pp in [
        ("28/10/1982", 198210, -22.0, 24.0),
        ("22/06/1986", 198606, -15.0, 22.0),
        ("29/10/1989", 198910, -12.0, 20.0),
        ("06/06/1993", 199306, -10.0, 18.0),
        ("03/03/1996", 199603, -8.0, 16.0),
    ]:
        rows.append(_mk(33, ed, di, 33320, 44.0, r_psoe, tan=3.0, gal=15.0))
        rows.append(_mk(33, ed, di, 33610, 35.0, r_pp, tan=16.0, gal=4.0))

    # COL presidencial 1994, 1998, 2002 (post-Constitución 1991, fuera Frente Nacional)
    for ed, di, r_lib, r_con in [
        ("29/05/1994", 199405, -8.0, 18.0),
        ("31/05/1998", 199805, -5.0, 22.0),
        ("26/05/2002", 200205, -10.0, 32.0),
    ]:
        rows.append(_mk(152, ed, di, 152001, 45.0, r_lib, tan=5.0, gal=10.0, presvote=45.0))
        rows.append(_mk(152, ed, di, 152002, 52.0, r_con, tan=20.0, gal=4.0, presvote=52.0))

    pd.DataFrame(rows).to_csv(csv_path, index=False)
    return csv_path


def test_dynamic_bloc_sign_cascade_and_anti_tony_blair_guards() -> None:
    # 1. Prioridad 1: MARPOR tanh(R_cab / 25.0) -> Tipo A
    r1 = resolve_dynamic_bloc_sign(
        "GBR",
        1983.5,
        year_ref=1983,
        marpor_cab_rile=25.0,
        marpor_manifesto_t=1983.44,
        dpi_execrlc=-1.0,
        vparty_cab_lr=-2.0,
    )
    assert r1.bloc_sign == pytest.approx(math.tanh(1.0), abs=1e-12)
    assert r1.bloc_sign_source == "marpor_rile"
    assert r1.channel_causal_class == "A"
    assert r1.ideology_kind == "dynamic"

    # 2. Prioridad 2: DPI execrlc -> Tipo A cuando falta MARPOR
    r2 = resolve_dynamic_bloc_sign("ESP", 1984.5, year_ref=1984, dpi_execrlc=-1.0, vparty_cab_lr=2.0)
    assert r2.bloc_sign == -1.0
    assert r2.bloc_sign_source == "dpi_execrlc"
    assert r2.channel_causal_class == "A"

    # 3. Prioridad 3: V-Party tanh(v2pariglef / 1.5) -> degrada a Tipo B
    r3 = resolve_dynamic_bloc_sign("SWE", 1971.5, year_ref=1971, vparty_cab_lr=-1.5, vparty_election_t=1970.72)
    assert r3.bloc_sign == pytest.approx(math.tanh(-1.0), abs=1e-12)
    assert r3.bloc_sign_source == "vparty_irt"
    assert r3.channel_causal_class == "B"

    # 4. Guardas duras Anti-Tony-Blair (prevalecen sobre cualquier fuente)
    r_col = resolve_dynamic_bloc_sign("COL", dt_mod.date(1966, 8, 7), marpor_cab_rile=25.0, dpi_execrlc=1.0)
    assert r_col.bloc_sign is None and r_col.ideology_kind == "none"

    r_gbr = resolve_dynamic_bloc_sign("GBR", 1938.5, year_ref=1938, marpor_cab_rile=30.0, dpi_execrlc=1.0)
    assert r_gbr.bloc_sign is None and r_gbr.ideology_kind == "none"

    r_usa = resolve_dynamic_bloc_sign("USA", 1928.5, year_ref=1928, marpor_cab_rile=20.0, dpi_execrlc=1.0)
    assert r_usa.bloc_sign is None and r_usa.ideology_kind == "none"

    # 5. Anti-look-ahead estricto: manifiesto futuro dispara LookAheadViolationError
    with pytest.raises(LookAheadViolationError):
        resolve_dynamic_bloc_sign("GBR", 1989.92, marpor_cab_rile=20.0, marpor_manifesto_t=1990.42)

    # 6. Integración exacta ZOH
    st = integrate_piecewise_zoh_stock(np.array([0.0, 8.0]), [(0.0, 10.0, -1.0)], half_life_yr=8.0, seed_t=0.0)
    assert st[0] == pytest.approx(0.0, abs=1e-12)
    assert st[1] == pytest.approx(-0.5, abs=1e-12)


def test_marpor_v2_full_contract_with_synthetic_mpds_and_offline_graceful_status(tmp_path: Path) -> None:
    # 1. Sin CSV local -> deferred_network_timeout sin fallar
    empty_root = tmp_path / "empty_proj"
    (empty_root / "data" / "raw" / "manual").mkdir(parents=True)
    probe_empty = fetch_marpor_v2(empty_root, timeout_sec=1)
    assert probe_empty[0]["status"] == "deferred_network_timeout"

    # 2. Con CSV sintético MPDS -> activación 100 % extremo a extremo
    mpds_csv = _write_synthetic_mpds_csv(tmp_path / "MPDataset_MPDS2025a_synth.csv")

    # 2a. PARTY_POLES_MARPOR (D=6, Tipo A, galtan + p10/p90)
    df_poles = extract_party_poles_marpor_v2(REPO_ROOT, ["GBR", "ESP", "COL"], explicit_file=mpds_csv)
    assert not df_poles.empty
    assert set(df_poles["variable"].unique()) == {
        "marpor_rile_center",
        "marpor_rile_dispersion",
        "marpor_rile_p10",
        "marpor_rile_p90",
        "marpor_galtan_p10",
        "marpor_galtan_p90",
    }
    gbr_p = df_poles[df_poles["country_iso3"] == "GBR"]
    assert gbr_p[gbr_p["variable"] == "marpor_galtan_p90"]["value"].min() > gbr_p[gbr_p["variable"] == "marpor_galtan_p10"]["value"].max()

    # 2b. MARPOR_CABINET_SUPPLY (D=5, puente ParlGov × PartyFacts × MARPOR >= 70% + presidencial COL)
    df_supply = extract_marpor_cabinet_supply_v2(REPO_ROOT, ["GBR", "ESP", "COL"], explicit_file=mpds_csv)
    assert not df_supply.empty
    assert set(df_supply["variable"].unique()) == {
        "composite_supply_rile",
        "cab_rile_weighted",
        "parl_rile_weighted",
        "cab_exp_stock_d3yr",
        "cab_exp_stock_d8yr",
    }
    assert {"GBR", "ESP", "COL"}.issubset(set(df_supply["country_iso3"].unique()))

    # 2c. Umbral >= 70% de escaños del gabinete y bloqueo estricto look-ahead
    party_lu = {51320: [(1992.27, 1992, -12.0, 1.2)]}
    cab_ok, _, _, frac_ok = resolve_parlgov_cabinet_marpor_rile([(1, 51320, 75.0), (2, 99999, 25.0)], 1992.5, party_lu)
    assert cab_ok == pytest.approx(-12.0) and frac_ok == pytest.approx(0.75)
    cab_low, _, _, frac_low = resolve_parlgov_cabinet_marpor_rile([(1, 51320, 60.0), (2, 99999, 40.0)], 1992.5, party_lu)
    assert cab_low is None and frac_low == pytest.approx(0.60)
    with pytest.raises(LookAheadViolationError):
        lookup_causal_party_manifesto(51320, 1991.5, party_lu, forbid_future_only_strict=True)

    # 2d. Auto-ensamblaje 3 canales GARZIA_AFFECT_ELECTION cuando MARPOR existe (y 0 contaminación sin MARPOR)
    df_st_no_mp, df_3ch_no_mp, meta_no_mp = extract_garzia_staging_and_tensor(REPO_ROOT, ["GBR", "ESP"], marpor_poles_or_election_df=None)
    assert not df_st_no_mp.empty and df_3ch_no_mp.empty
    assert meta_no_mp["vparty_contamination"] is False

    _, df_3ch_mp, meta_mp = extract_garzia_staging_and_tensor(REPO_ROOT, ["GBR", "ESP"], marpor_poles_or_election_df=df_poles)
    assert not df_3ch_mp.empty
    assert set(df_3ch_mp["variable"].unique()) == {"marpor_rile_center", "pap_electorate", "lap_electorate"}
    assert meta_mp["status"] == "assembled_3ch_tipo_a_with_marpor"


def test_esp_cis_sympathy_parser_synthetic_causal_and_anti_lookahead(tmp_path: Path) -> None:
    """Test sintético aislado en `tmp_path` del parser ciego `etl/connectors/esp_cis.py` (0 lectura ESP real)."""
    # 1. Sin archivo manual -> OPTIONAL_DEFERRED_NO_MANUAL_FILE
    empty_root = tmp_path / "empty_cis"
    (empty_root / "data" / "raw" / "manual").mkdir(parents=True)
    assert probe_esp_cis(empty_root)[0]["status"] == "OPTIONAL_DEFERRED_NO_MANUAL_FILE"

    # 2. Fixture sintético CIS (comas decimales españolas, paréntesis en (N), guiones, 2 oleadas en 1993Q1, hueco 1993Q3)
    cis_root = tmp_path / "synth_cis"
    manual_dir = cis_root / "data" / "raw" / "manual"
    manual_dir.mkdir(parents=True)
    cis_csv = manual_dir / "esp_cis_official_series_synth.csv"

    def _vi_wave(scode: str, st: str, d_raw: str, n_val: str, psoe: str, pp: str, iu: str, vox: str = "-") -> list[dict]:
        rows_w = []
        for idx, (lbl, vraw) in enumerate(
            [("PSOE", psoe), ("PP", pp), ("IU", iu), ("VOX", vox), ("No sabe", "20,0"), ("(N)", n_val)]
        ):
            rows_w.append(
                {
                    "series_group": "vote_intention",
                    "series_code": scode,
                    "study_code": st,
                    "date_raw": d_raw,
                    "category_label": lbl,
                    "value_raw": vraw,
                }
            )
        return rows_w

    def _id_wave(st: str, d_raw: str, n_tot: str, n_val: str, ext_each: str, mid_each: str) -> list[dict]:
        # 1 Izquierda, 2, 9, 10 Derecha = ext_each; 3..8 = mid_each
        labels = ["1 Izquierda", "2", "3", "4", "5", "6", "7", "8", "9", "10 Derecha", "N.S.", "N.C.", "N", "(N)"]
        vals = [ext_each, ext_each, mid_each, mid_each, mid_each, mid_each, mid_each, mid_each, ext_each, ext_each, "5,0", "5,0", n_val, n_tot]
        return [
            {
                "series_group": "ideology_scale_1_10",
                "series_code": "A.3.06.01.087",
                "study_code": st,
                "date_raw": d_raw,
                "category_label": lbl,
                "value_raw": vraw,
            }
            for lbl, vraw in zip(labels, vals)
        ]

    cis_rows = []
    # 1993Q1: 2 oleadas (01-1993 N=1000 y 03-1993 N=3000) para probar ponderación por (N)
    cis_rows.extend(_vi_wave("B.6.06.05.066", "2040", "01-1993", "(1000)", "40,0", "20,0", "10,0", "5,0"))
    cis_rows.extend(_vi_wave("B.6.06.05.066", "2042", "03-1993", "(3000)", "30,0", "30,0", "10,0", "-"))
    # 1993Q2: 1 oleada (05-1993)
    cis_rows.extend(_vi_wave("B.6.06.05.066", "2045", "05-1993", "2500", "20,0", "40,0", "10,0", "-"))
    # 1993Q3 ausente en vote_intention -> NO debe interpolarse
    # 1993Q4: 1 oleada (11-1993) tras elección ficticia de junio 1993
    cis_rows.extend(_vi_wave("B.6.06.05.055", "2060", "11-1993", "(2000)", "35,0", "35,0", ",5", "-"))

    # Ideology scale 1..10 (1993Q1, 1993Q2, 1993Q3, 1993Q4) -> 1993Q3 debe quedar fuera por falta de vote_intention
    cis_rows.extend(_id_wave("2040", "01-1993", "(1000)", "(900)", "4,5", "12,0"))  # ext = 18 / 90 = 20.0%
    cis_rows.extend(_id_wave("2042", "03-1993", "(3000)", "(2700)", "9,0", "9,0"))  # ext = 36 / 90 = 40.0%
    cis_rows.extend(_id_wave("2045", "05-1993", "(2500)", "(2250)", "6,75", "10,5"))  # ext = 27 / 90 = 30.0%
    cis_rows.extend(_id_wave("2050", "08-1993", "(2500)", "(2250)", "6,75", "10,5"))  # sin par en vote_intention
    cis_rows.extend(_id_wave("2060", "11-1993", "(2000)", "(1800)", "4,5", "12,0"))  # ext = 18 / 90 = 20.0%
    pd.DataFrame(cis_rows).to_csv(cis_csv, index=False, lineterminator="\n")

    assert probe_esp_cis(cis_root)[0]["status"] == "ingested_manual"
    assert CIS_ESP_PARTY_TO_MARPOR_CODE["PSOE"] == 33320
    assert CIS_ESP_PARTY_TO_MARPOR_CODE["PP"] == 33610

    # MARPOR sintético ESP: elecciones 1989-10-29, 1993-06-06 y manifiesto FUTURO de VOX en 2019-04-28
    marpor_synth = pd.DataFrame(
        [
            {"country": 33, "edate": "29/10/1989", "date": 198910, "party": 33320, "rile": -25.0},
            {"country": 33, "edate": "29/10/1989", "date": 198910, "party": 33610, "rile": 25.0},
            {"country": 33, "edate": "29/10/1989", "date": 198910, "party": 33220, "rile": -50.0},
            {"country": 33, "edate": "06/06/1993", "date": 199306, "party": 33320, "rile": -10.0},
            {"country": 33, "edate": "06/06/1993", "date": 199306, "party": 33610, "rile": 20.0},
            {"country": 33, "edate": "06/06/1993", "date": 199306, "party": 33220, "rile": -40.0},
            {"country": 33, "edate": "28/04/2019", "date": 201904, "party": 33710, "rile": 55.0},
        ]
    )

    # Anti-look-ahead estricto: VOX solo tiene manifiesto 2019 > 1993.5 -> LookAheadViolationError
    with pytest.raises(LookAheadViolationError):
        lookup_esp_party_causal_rile(
            "VOX",
            1993.5,
            {33710: [(2019.32, 2019, 55.0, math.nan)]},
            forbid_future_only_strict=True,
        )

    exec_tl = [
        {
            "start_t_years": 1989.9,
            "end_t_years": 1993.5,
            "cabinet_ideology_bloc_sign": -0.75,
            "bloc_sign_source": "marpor_rile",
            "bloc_sign_causal_class": "A",
        },
        {
            "start_t_years": 1993.5,
            "end_t_years": 1996.3,
            "cabinet_ideology_bloc_sign": -0.40,
            "bloc_sign_source": "marpor_rile",
            "bloc_sign_causal_class": "A",
        },
    ]

    df_cis, meta_cis = extract_esp_cis_sympathy_long(cis_root, exec_tl, marpor_df=marpor_synth)
    assert meta_cis["status"] == "ingested_tipo_a_with_marpor"
    assert meta_cis["zero_interpolation"] is True
    assert meta_cis["stock_causal_class"] == "A"
    # Exactamente 3 trimestres (1993Q1, 1993Q2, 1993Q4 -> 1993Q3 NO interpolado)
    assert meta_cis["emitted_quarters_within_exec_timeline"] == 3
    assert set(df_cis["variable"].unique()) == {
        "net_bloc_sympathy_right_minus_left",
        "bloc_polarization_intensity",
        "exec_exp_stock_qtr_d3yr",
    }

    # Verificar agregación ponderada por (N) en 1993Q1 para ch1: (1000*20 + 3000*40) / 4000 = 35.0
    t_93q1 = quarter_midpoint_timeaxis(1993, 1)[0]
    q1_ch1 = df_cis[np.isclose(df_cis["t_years"], t_93q1) & (df_cis["variable"] == "bloc_polarization_intensity")].iloc[0]
    assert float(q1_ch1["value"]) == pytest.approx(35.0, abs=1e-6)
    assert float(q1_ch1["se"]) > 0.0 and math.isfinite(float(q1_ch1["se"]))

    # Verificar ch0 en 1993Q1 NO usó el manifiesto futuro 2019 de VOX y produce valor finito en [-100, +100]
    q1_ch0 = df_cis[np.isclose(df_cis["t_years"], t_93q1) & (df_cis["variable"] == "net_bloc_sympathy_right_minus_left")].iloc[0]
    assert -100.0 <= float(q1_ch0["value"]) <= 100.0
    assert float(q1_ch0["value"]) < 0.0  # predominio PSOE+IU sobre PP en 1993Q1 sin fuga VOX 2019
    assert float(q1_ch0["se"]) > 0.0

    # Verificar ch2 (stock ZOH d3yr) en [-1, +1] con se=NaN (exact_count)
    ch2_rows = df_cis[df_cis["variable"] == "exec_exp_stock_qtr_d3yr"]
    assert (ch2_rows["value"] >= -1.0).all() and (ch2_rows["value"] <= 1.0).all()
    assert ch2_rows["se"].isna().all()


def test_gate1_v20b_real_artifacts_panels_and_redteam_v16_v20(tmp_path: Path) -> None:
    man_v2_path = REPO_ROOT / "data" / "canonical" / "splits_manifest_v2_0.json"
    assert man_v2_path.is_file()
    man_v2 = verify_splits_manifest_seal(man_v2_path)
    assert man_v2["manifest_version"] == "gate1_splits_v2.0"
    assert man_v2["wave"] == "v2.0b_marpor"
    assert man_v2["usa_stage2_role"] == "BENCHMARK_CALIBRADO_POST_STAGE1"
    assert man_v2["v12b_preserved_npz_count"] == 375

    # Todos los registros USA llevan stage2_role == BENCHMARK_CALIBRADO_POST_STAGE1
    usa_entries = [e for e in man_v2["tensors"] if e.get("country_iso3") == "USA"]
    assert len(usa_entries) > 0
    assert all(e.get("stage2_role") == "BENCHMARK_CALIBRADO_POST_STAGE1" for e in usa_entries)

    # Panel WDI v2.0 + espejo S1_DEV
    wdi_full = pd.read_parquet(REPO_ROOT / "data/canonical/panels/wdi_macro_controls_v2_0.parquet")
    wdi_req = {
        "country_iso3",
        "year_ref",
        "wdi_gdp_growth_pct",
        "wdi_cpi_inflation_pct",
        "wdi_cpi_asinh",
        "wdi_unemp_ilo_pct",
        "wdi_unemp_nat_pct",
        "global_mean_cpi_asinh",
        "global_mean_gdp_growth_pct",
    }
    assert wdi_req.issubset(wdi_full.columns)
    assert int(wdi_full["country_iso3"].nunique()) == 48
    assert int(wdi_full.loc[wdi_full["year_ref"] < 1991, "wdi_unemp_ilo_pct"].notna().sum()) == 0
    wdi_s1_loaded = load_for_gate(
        "G2",
        REPO_ROOT / "data/canonical/panels/s1_dev/wdi_macro_s1_dev.parquet",
        manifest_path=man_v2_path,
        project_root=REPO_ROOT,
    )["dataframe"]
    assert set(wdi_s1_loaded["country_iso3"].unique()).issubset(set(S1_DEV_COUNTRIES))
    assert int(wdi_s1_loaded["year_ref"].max()) <= 1995

    # Panel cabinet_episodes_v2_0.parquet + espejo S1_DEV + verificación MARPOR activo (0 fallback post primera elección MARPOR)
    cab_full = pd.read_parquet(
        REPO_ROOT / "data/canonical/panels/cabinet_episodes_v2_0.parquet",
        columns=[
            "country_iso3",
            "episode_id",
            "source_kind",
            "start_year",
            "end_year",
            "start_t_years",
            "episode_duration_yr",
            "turnover_or_termination_event",
            "era_post1996_flag",
            "enp_parliament_seats",
            "minority_cabinet_flag",
            "coalition_cabinet_flag",
            "cabinet_ideology_bloc_sign",
            "bloc_sign_source",
            "caretaker_flag",
            "constitutional_pact_turnover",
        ],
    )
    assert int(cab_full["country_iso3"].nunique()) == 48
    assert set(cab_full["source_kind"].unique()) == {"PARLGOV", "DPI"}
    assert int(cab_full["caretaker_flag"].sum()) >= 100
    assert int(cab_full["constitutional_pact_turnover"].sum()) == 3
    assert int((cab_full["bloc_sign_source"] == "marpor_rile").sum()) >= 800

    # Verificar 0 filas parlgov_family_pre1975_offline_fallback en episodios cubiertos causalmente por MARPOR (start_t >= first_marpor_edate)
    mp_dates = load_mpds_dataframe(REPO_ROOT / "data/raw/manual/MPDataset_MPDS2025a_stata14.dta")[["country", "edate"]].copy()
    mp_dates["iso3"] = mp_dates["country"].map(MARPOR_COUNTRY_TO_ISO3)
    mp_dates["ed_dt"] = pd.to_datetime(mp_dates["edate"])
    first_mp_t = {
        iso: float(dt.year) + (float(dt.day_of_year) - 1.0) / 365.25
        for iso, dt in mp_dates.groupby("iso3")["ed_dt"].min().items()
        if pd.notna(dt)
    }
    fb_rows = cab_full[cab_full["bloc_sign_source"] == "parlgov_family_pre1975_offline_fallback"]
    fb_covered_by_marpor = [
        (r.country_iso3, r.episode_id)
        for r in fb_rows.itertuples(index=False)
        if r.country_iso3 in first_mp_t and float(r.start_t_years) >= first_mp_t[r.country_iso3]
    ]
    assert fb_covered_by_marpor == [], f"Fallback ilegal en gabinetes ya cubiertos por MARPOR: {fb_covered_by_marpor}"

    cab_s1_loaded = load_for_gate(
        "G2",
        REPO_ROOT / "data/canonical/panels/s1_dev/cabinet_episodes_s1_dev.parquet",
        manifest_path=man_v2_path,
        project_root=REPO_ROOT,
    )["dataframe"]
    assert int(cab_s1_loaded["start_year"].min()) >= 1945
    assert int(cab_s1_loaded["end_year"].max()) <= 1995

    # GBR_POLICY_MOOD_ANNUAL en S1_DEV tiene exactamente N=51 años (1945..1995) y es Tipo B bloqueado en Q6
    gbr_s1 = load_for_gate(
        "G2",
        REPO_ROOT / "data/canonical/panels/s1_dev/GBR_GBR_POLICY_MOOD_ANNUAL_S1DEV_S1.npz",
        manifest_path=man_v2_path,
        project_root=REPO_ROOT,
    )
    assert len(gbr_s1["arrays"]["year_ref"]) == 51
    assert int(gbr_s1["arrays"]["year_ref"][0]) == 1945
    assert int(gbr_s1["arrays"]["year_ref"][-1]) == 1995
    assert gbr_s1["metadata"]["causal_class"] == "B"
    assert gbr_s1["metadata"]["q6_eligible"] is False
    assert gbr_s1["metadata"]["smoothing_causality"] == "BILATERAL_DYAD_RATIOS_UNSMOOTHED_BACKWARD_PASS"

    # INST_EROSION_ANNUAL: >= 44/48 países con M1-M6 estricto
    f7_isos = {
        e["country_iso3"]
        for e in man_v2["tensors"]
        if e.get("tensor_family") in {"INST_EROSION_ANNUAL", "USA_INST_EROSION_ANNUAL"}
        and not bool(e.get("allowed_in_gate2", False))
    }
    assert len(f7_isos) >= 44
    assert {"USA", "GBR", "ESP", "COL", "DEU", "SWE", "NLD", "CRI"}.issubset(f7_isos)
    f7_s1_isos = {
        e["country_iso3"]
        for e in man_v2["tensors"]
        if e.get("tensor_family") == "INST_EROSION_ANNUAL"
        and e.get("gate2_bucket") == "s1_dev_v20_ext"
    }
    assert f7_s1_isos == {"CRI", "DEU", "GBR", "NLD", "SWE"}

    # Verificación real Nivel 1 (sin abrir arrays S2_OOS) de MARPOR_CABINET_SUPPLY, PARTY_POLES_MARPOR,
    # GARZIA_AFFECT_ELECTION (3ch Tipo A sin V-Party) y ESP_CIS_SYMPATHY_QUARTERLY (Tipo A q6_eligible=True)
    mp_sup_rc = [
        e for e in man_v2["tensors"]
        if e.get("tensor_family") == "MARPOR_CABINET_SUPPLY" and not bool(e.get("allowed_in_gate2", False))
    ]
    assert len(mp_sup_rc) >= 24
    assert all(e.get("causal_class") == "A" and e.get("q6_eligible") is True for e in mp_sup_rc)

    mp_pol_rc = [
        e for e in man_v2["tensors"]
        if e.get("tensor_family") == "PARTY_POLES_MARPOR" and not bool(e.get("allowed_in_gate2", False))
    ]
    assert len(mp_pol_rc) >= 22
    assert all(e.get("causal_class") == "A" and e.get("q6_eligible") is True for e in mp_pol_rc)

    garzia_rc = [
        e for e in man_v2["tensors"]
        if e.get("tensor_family") == "GARZIA_AFFECT_ELECTION" and not bool(e.get("allowed_in_gate2", False))
    ]
    assert len(garzia_rc) >= 5
    assert all(e.get("causal_class") == "A" and e.get("q6_eligible") is True for e in garzia_rc)
    audit_v2 = json.loads((REPO_ROOT / "reports/gate1_audit/v2_0/gate1_v2_0_audit.json").read_text(encoding="utf-8"))
    assert audit_v2["wave"] == "v2.0b_marpor"
    assert audit_v2["connectors_level1"]["garzia_ap"]["status"] == "assembled_3ch_tipo_a_with_marpor"
    assert audit_v2["connectors_level1"]["garzia_ap"]["vparty_contamination"] is False

    esp_cis_rc = [
        e for e in man_v2["tensors"]
        if e.get("tensor_family") == "ESP_CIS_SYMPATHY_QUARTERLY"
    ]
    assert len(esp_cis_rc) == 1
    assert esp_cis_rc[0]["country_iso3"] == "ESP"
    assert esp_cis_rc[0]["causal_class"] == "A"
    assert esp_cis_rc[0]["q6_eligible"] is True
    assert esp_cis_rc[0]["smoothing_causality"] == "PURE_FORWARD_OR_CONTEMPORANEOUS"
    assert esp_cis_rc[0]["allowed_in_gate2"] is False
    # Bloqueo estricto S2_OOS en Gate 2 para ESP_CIS_SYMPATHY_QUARTERLY
    with pytest.raises(QuarantineViolationError):
        load_for_gate("G2", REPO_ROOT / esp_cis_rc[0]["relpath"], manifest_path=man_v2_path, project_root=REPO_ROOT)

    # COL_ELECTORAL_COMPETITION presente (Tipo A, q6_eligible=True, ideology_kind='none')
    col_entries = [
        e
        for e in man_v2["tensors"]
        if e.get("tensor_family") == "COL_ELECTORAL_COMPETITION"
    ]
    assert len(col_entries) == 1
    assert col_entries[0].get("causal_class") == "A"
    assert col_entries[0].get("q6_eligible") is True
    df_col, col_meta = extract_col_electoral_competition_long(REPO_ROOT, ["COL"])
    assert not df_col.empty and col_meta["ideology_kind"] == "none"
    assert probe_esp_cis(tmp_path)[0]["status"] == "OPTIONAL_DEFERRED_NO_MANUAL_FILE"
    assert probe_esp_cis(REPO_ROOT)[0]["status"] == "ingested_manual"

    # Red Team V16–V20 + 15/15 base = 20/20 PASS_ZERO_LEAKS
    rt_v2 = run_redteam_v2_suite(
        project_root=REPO_ROOT,
        manifest_v2_path=man_v2_path,
    )
    assert rt_v2["verdict"] == "PASS_ZERO_LEAKS"
    assert rt_v2["v16_v20_passed"] == 5
    assert rt_v2["combined_passed"] == 20
