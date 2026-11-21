"""Conector Voteview v1.0 (USA House): centro ideológico de cámara y polarización bipartidista."""

from __future__ import annotations

import datetime as dt_mod
import math
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

import numpy as np
import pandas as pd

from etl.connectors.exec_calendar import integrate_wh_exp_stock_zoh, wh_party_for_congress_opening
from etl.core.io import fetch_open_url_cached
from etl.core.timeaxis import congress_start_timeaxis

VOTEVIEW_MEMBERS_URL = "https://voteview.com/static/data/out/members/HSall_members.csv"
VOTEVIEW_PARTIES_URL = "https://voteview.com/static/data/out/parties/HSall_parties.csv"

NON_VOTING_TERRITORIES = {"DC", "PR", "VI", "GU", "AS", "MP", "PI"}


def fetch_voteview(project_root: Path) -> List[Dict[str, Any]]:
    raw_dir = project_root / "data" / "raw" / "voteview"
    e1 = fetch_open_url_cached(
        source_id="voteview_members",
        group_id="voteview",
        title="Voteview HSall Members (DW-NOMINATE Congress 1–present)",
        url=VOTEVIEW_MEMBERS_URL,
        dest_file=raw_dir / "HSall_members.csv",
        project_root=project_root,
    )
    e2 = fetch_open_url_cached(
        source_id="voteview_parties",
        group_id="voteview",
        title="Voteview HSall Parties Summary",
        url=VOTEVIEW_PARTIES_URL,
        dest_file=raw_dir / "HSall_parties.csv",
        project_root=project_root,
    )
    return [e1, e2]


def extract_voteview_long(
    project_root: Path,
    countries: Sequence[str],
) -> pd.DataFrame:
    """
    Extrae `VOTEVIEW_HOUSE` (solo si `"USA"` pertenece a `countries`):
      - `house_lr_center`: centro ideológico ponderado por escaños Dem/Rep en la Cámara (`[-1, +1]`,
        `< 0` liberal/izquierda, `> 0` conservador/derecha).
      - `house_polarization`: distancia entre medianas partidistas `rep_median - dem_median` (`[0, 2]`).
    """
    if "USA" not in set(countries):
        return pd.DataFrame()

    vv_path = project_root / "data" / "raw" / "voteview" / "HSall_members.csv"
    if not vv_path.exists():
        return pd.DataFrame()

    vv = pd.read_csv(vv_path)
    modern = vv[
        (vv["chamber"] == "House")
        & (vv["congress"] >= 35)
        & (vv["party_code"].isin([100, 200]))
        & vv["nominate_dim1"].notna()
    ].copy()

    rows: List[Dict[str, Any]] = []
    for c_num, grp in modern.groupby("congress"):
        dem = grp[grp["party_code"] == 100]["nominate_dim1"].to_numpy(dtype=np.float64)
        rep = grp[grp["party_code"] == 200]["nominate_dim1"].to_numpy(dtype=np.float64)
        if len(dem) < 5 or len(rep) < 5:
            continue

        dem_med = float(np.median(dem))
        rep_med = float(np.median(rep))
        dem_se = float(1.4826 * np.median(np.abs(dem - dem_med)) / math.sqrt(len(dem)))
        rep_se = float(1.4826 * np.median(np.abs(rep - rep_med)) / math.sqrt(len(rep)))

        tot = float(len(dem) + len(rep))
        w_dem = float(len(dem)) / tot
        w_rep = float(len(rep)) / tot

        center = w_dem * dem_med + w_rep * rep_med
        se_center = math.sqrt((w_dem * w_dem) * (dem_se * dem_se) + (w_rep * w_rep) * (rep_se * rep_se))

        pol_gap = rep_med - dem_med
        se_pol = math.sqrt(dem_se * dem_se + rep_se * rep_se)

        t_yr, yr_ref = congress_start_timeaxis(int(c_num))

        for var_name, val_out, se_out in (
            ("house_lr_center", center, se_center),
            ("house_polarization", pol_gap, se_pol),
        ):
            rows.append(
                {
                    "country_iso3": "USA",
                    "tensor_family": "VOTEVIEW_HOUSE",
                    "source_id": "voteview_members",
                    "clock": "biennial",
                    "variable": var_name,
                    "year_ref": int(yr_ref),
                    "t_years": float(t_yr),
                    "value": float(val_out),
                    "se": float(se_out),
                    "n_parties": 2,
                    "date_imputed": False,
                    "se_kind": "derived_mad_se",
                }
            )

    return pd.DataFrame(rows)


def dedup_house_seats(df_h: pd.DataFrame) -> pd.DataFrame:
    """
    Regla obligatoria de deduplicación de escaños en Cámara (Spec v1.2 §3.4):
      - Excluir delegados territoriales sin voto (`DC, PR, VI, GU, AS, MP, PI`).
      - Excluir reemplazos con `occupancy >= 2`.
      - Deduplicar `(congress, icpsr)` conservando el primer registro.
      - En distritos uninominales (`district_code < 98`), deduplicar `(congress, state_icpsr, district_code)`
        ordenando por `(occupancy fillna 99, icpsr)`; preservar distritos plurinominales `at-large >= 98`.
    """
    sub = df_h[
        df_h["party_code"].isin([100, 200])
        & ~df_h["state_abbrev"].isin(NON_VOTING_TERRITORIES)
    ].copy()
    sub = sub[~sub["occupancy"].isin([2.0, 3.0, 4.0, 5.0, 6.0, 7.0])].copy()
    sub["_occ_ord"] = sub["occupancy"].fillna(99.0)
    sub = sub.sort_values(["congress", "_occ_ord", "icpsr"]).drop_duplicates(
        ["congress", "icpsr"], keep="first"
    )
    sm = sub[sub["district_code"] < 98].drop_duplicates(
        ["congress", "state_icpsr", "district_code"], keep="first"
    )
    al = sub[sub["district_code"] >= 98]
    return (
        pd.concat([sm, al], ignore_index=True)
        .sort_values(["congress", "state_icpsr", "district_code", "icpsr"])
        .drop(columns=["_occ_ord"])
        .reset_index(drop=True)
    )


def dedup_senate_seats(df_s: pd.DataFrame) -> pd.DataFrame:
    """
    Regla obligatoria de deduplicación de escaños en Senado (Spec v1.2 §3.4):
      - Excluir `occupancy >= 2`, deduplicar `(congress, icpsr)`, ordenar por `(occupancy fillna 99, last_means != 1, icpsr)`
        y conservar como máximo `2` senadores iniciales por `(congress, state_icpsr)`.
    """
    sub = df_s[df_s["party_code"].isin([100, 200])].copy()
    sub = sub[~sub["occupancy"].isin([2.0, 3.0, 4.0, 5.0, 6.0, 7.0])].copy()
    sub["_occ_ord"] = sub["occupancy"].fillna(99.0)
    sub["_lm_pref"] = np.where(sub["last_means"] == 1.0, 0, 1)
    sub = sub.sort_values(["congress", "_occ_ord", "_lm_pref", "icpsr"]).drop_duplicates(
        ["congress", "icpsr"], keep="first"
    )
    return (
        sub.groupby(["congress", "state_icpsr"], group_keys=False)
        .head(2)
        .sort_values(["congress", "state_icpsr", "icpsr"])
        .drop(columns=["_occ_ord", "_lm_pref"])
        .reset_index(drop=True)
    )


def _mad_se(arr: np.ndarray, scale_mult: float = 1.0) -> float:
    n = len(arr)
    if n < 2:
        return 0.0
    med = float(np.median(arr))
    mad_sigma = 1.4826 * float(np.median(np.abs(arr - med)))
    return float(scale_mult * mad_sigma / math.sqrt(float(n)))


def extract_usa_voteview_v12a_long(
    project_root: Path,
    countries: Sequence[str],
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Emite las 5 familias legislativas/ejecutivas de EE. UU. en `Oleada v1.2a` sobre escaños deduplicados
    (manteniendo `VOTEVIEW_HOUSE` legado 100% intacto por separado):
      - `F1`: `USA_EXEC_COMPETITION_BIENNIAL` (`1857–2025`, `Tipo A`, `ideology_kind='none'`)
      - `F2a`: `USA_VOTEVIEW_BICAMERAL_BIENNIAL` (`1857–2025`, `Tipo B`)
      - `F2b`: `USA_VOTEVIEW_TRIFECTA_BIENNIAL` (`1933–2025`, `C73+`, `Tipo B`, cero reponderación silenciosa)
      - `F3a`: `USA_PARTY_POLES_HOUSE` (`1857–2025`, `Tipo B`, 6 canales)
      - `F3b`: `USA_PARTY_POLES_SENATE` (`1857–2025`, `Tipo B`, 6 canales)
    """
    if "USA" not in set(countries):
        return pd.DataFrame(), {"present": False}

    vv_path = project_root / "data" / "raw" / "voteview" / "HSall_members.csv"
    if not vv_path.exists():
        return pd.DataFrame(), {"present": False}

    vv = pd.read_csv(vv_path)
    vv35 = vv[vv["congress"] >= 35].copy()

    raw_h = vv35[(vv35["chamber"] == "House") & vv35["party_code"].isin([100, 200])].copy()
    raw_s = vv35[(vv35["chamber"] == "Senate") & vv35["party_code"].isin([100, 200])].copy()
    clean_h = dedup_house_seats(raw_h)
    clean_s = dedup_senate_seats(raw_s)
    pres_df = vv35[vv35["chamber"] == "President"].sort_values(["congress", "icpsr"]).copy()

    congresses = sorted(set(clean_h["congress"].unique()) & set(clean_s["congress"].unique()))
    rows: List[Dict[str, Any]] = []

    t_list = [congress_start_timeaxis(int(c))[0] for c in congresses]
    bipartisan_stock_all = integrate_wh_exp_stock_zoh(
        np.asarray(t_list, dtype=np.float64),
        seed_date=dt_mod.date(1853, 3, 4),
        half_life_yr=8.0,
    )

    nokken_house_le1995: List[Tuple[float, int, float]] = []
    nokken_senate_le1995: List[Tuple[float, int, float]] = []
    nokken_dem_med_house_le1995: List[Tuple[float, int, float]] = []
    f1_seat_margin_by_cong_le1995: Dict[int, Dict[str, Any]] = {}

    for idx_c, c_raw in enumerate(congresses):
        c_num = int(c_raw)
        t_yr, yr_ref = congress_start_timeaxis(c_num)
        hc = clean_h[clean_h["congress"] == c_num]
        sc = clean_s[clean_s["congress"] == c_num]

        d_hc = int((hc["party_code"] == 100).sum())
        r_hc = int((hc["party_code"] == 200).sum())
        d_sc = int((sc["party_code"] == 100).sum())
        r_sc = int((sc["party_code"] == 200).sum())
        if (d_hc + r_hc) < 10 or (d_sc + r_sc) < 10:
            continue

        # --- F1: USA_EXEC_COMPETITION_BIENNIAL ---
        p_wh, wh_ten = wh_party_for_congress_opening(c_num)
        inc_hc = r_hc if p_wh == 200 else d_hc
        opp_hc = d_hc if p_wh == 200 else r_hc
        h_margin = (inc_hc - opp_hc) / float(d_hc + r_hc)

        inc_sc = r_sc if p_wh == 200 else d_sc
        opp_sc = d_sc if p_wh == 200 else r_sc
        s_margin = (inc_sc - opp_sc) / float(d_sc + r_sc)

        for v_name, val_f1 in (
            ("bipartisan_exec_stock_d8yr", float(bipartisan_stock_all[idx_c])),
            ("incumbent_wh_tenure_yr", float(wh_ten)),
            ("incumbent_wh_house_seat_margin", float(h_margin)),
            ("incumbent_wh_senate_seat_margin", float(s_margin)),
        ):
            rows.append(
                {
                    "country_iso3": "USA",
                    "tensor_family": "USA_EXEC_COMPETITION_BIENNIAL",
                    "source_id": "exec_calendar_usa",
                    "clock": "biennial",
                    "variable": v_name,
                    "year_ref": int(yr_ref),
                    "t_years": float(t_yr),
                    "value": val_f1,
                    "se": math.nan,
                    "n_parties": 2,
                    "date_imputed": False,
                    "se_kind": "hybrid_exact_count_and_none",
                }
            )

        if yr_ref <= 1995:
            f1_seat_margin_by_cong_le1995[c_num] = {
                "d_seats": d_hc,
                "r_seats": r_hc,
                "inc_margin_opening": float(h_margin),
                "year_ref": int(yr_ref),
                "t_years": float(t_yr),
            }

        # --- F2a: USA_VOTEVIEW_BICAMERAL_BIENNIAL ---
        h1 = hc["nominate_dim1"].dropna().to_numpy(dtype=np.float64)
        h2 = hc["nominate_dim2"].dropna().to_numpy(dtype=np.float64)
        s1 = sc["nominate_dim1"].dropna().to_numpy(dtype=np.float64)
        s2 = sc["nominate_dim2"].dropna().to_numpy(dtype=np.float64)
        if len(h1) >= 10 and len(s1) >= 10 and len(h2) >= 10 and len(s2) >= 10:
            h_c1, h_se1 = float(np.mean(h1)), _mad_se(h1, 1.0)
            s_c1, s_se1 = float(np.mean(s1)), _mad_se(s1, 1.0)
            h_c2, h_se2 = float(np.mean(h2)), _mad_se(h2, 1.0)
            s_c2, s_se2 = float(np.mean(s2)), _mad_se(s2, 1.0)

            for v_name, v_val, v_se in (
                ("house_lr_center", h_c1, h_se1),
                ("senate_lr_center", s_c1, s_se1),
                ("house_center_dim2", h_c2, h_se2),
                ("senate_center_dim2", s_c2, s_se2),
            ):
                rows.append(
                    {
                        "country_iso3": "USA",
                        "tensor_family": "USA_VOTEVIEW_BICAMERAL_BIENNIAL",
                        "source_id": "voteview_members",
                        "clock": "biennial",
                        "variable": v_name,
                        "year_ref": int(yr_ref),
                        "t_years": float(t_yr),
                        "value": v_val,
                        "se": v_se,
                        "n_parties": 2,
                        "date_imputed": False,
                        "se_kind": "sampling_error",
                    }
                )

            if yr_ref <= 1995 and "nokken_poole_dim1" in hc.columns:
                np_h = hc["nokken_poole_dim1"].dropna()
                np_s = sc["nokken_poole_dim1"].dropna()
                np_h_dem = hc[hc["party_code"] == 100]["nokken_poole_dim1"].dropna()
                if len(np_h) >= 10:
                    nokken_house_le1995.append((float(t_yr), int(yr_ref), float(np_h.mean())))
                if len(np_s) >= 10:
                    nokken_senate_le1995.append((float(t_yr), int(yr_ref), float(np_s.mean())))
                if len(np_h_dem) >= 5:
                    nokken_dem_med_house_le1995.append((float(t_yr), int(yr_ref), float(np_h_dem.median())))

            # --- F2b: USA_VOTEVIEW_TRIFECTA_BIENNIAL (estrictamente C >= 73, cero reponderación) ---
            if c_num >= 73:
                p_rows = pres_df[(pres_df["congress"] == c_num) & pres_df["nominate_dim1"].notna()].sort_values("icpsr")
                if len(p_rows) >= 1:
                    p_dim1 = float(p_rows.iloc[0]["nominate_dim1"])
                    fed_sup = 0.50 * p_dim1 + 0.25 * s_c1 + 0.25 * h_c1
                    fed_se = math.sqrt((0.25 * s_se1) ** 2 + (0.25 * h_se1) ** 2)
                    for v_name, v_val, v_se in (
                        ("federal_supply_dim1", fed_sup, fed_se),
                        ("pres_nominate_dim1", p_dim1, math.nan),
                        ("senate_lr_center", s_c1, s_se1),
                        ("house_lr_center", h_c1, h_se1),
                    ):
                        rows.append(
                            {
                                "country_iso3": "USA",
                                "tensor_family": "USA_VOTEVIEW_TRIFECTA_BIENNIAL",
                                "source_id": "voteview_members",
                                "clock": "biennial",
                                "variable": v_name,
                                "year_ref": int(yr_ref),
                                "t_years": float(t_yr),
                                "value": v_val,
                                "se": v_se,
                                "n_parties": 2,
                                "date_imputed": False,
                                "se_kind": "hybrid_sampling_error_and_none",
                            }
                        )

        # --- F3a / F3b: USA_PARTY_POLES_HOUSE y USA_PARTY_POLES_SENATE ---
        for fam_poles, ch_df in (
            ("USA_PARTY_POLES_HOUSE", hc),
            ("USA_PARTY_POLES_SENATE", sc),
        ):
            d1 = ch_df[(ch_df["party_code"] == 100) & ch_df["nominate_dim1"].notna()]["nominate_dim1"].to_numpy(dtype=np.float64)
            r1 = ch_df[(ch_df["party_code"] == 200) & ch_df["nominate_dim1"].notna()]["nominate_dim1"].to_numpy(dtype=np.float64)
            d2 = ch_df[(ch_df["party_code"] == 100) & ch_df["nominate_dim2"].notna()]["nominate_dim2"].to_numpy(dtype=np.float64)
            r2 = ch_df[(ch_df["party_code"] == 200) & ch_df["nominate_dim2"].notna()]["nominate_dim2"].to_numpy(dtype=np.float64)
            if len(d1) < 5 or len(r1) < 5 or len(d2) < 5 or len(r2) < 5:
                continue
            pole_items = (
                ("dem_median_dim1", float(np.median(d1)), _mad_se(d1, 1.2533)),
                ("rep_median_dim1", float(np.median(r1)), _mad_se(r1, 1.2533)),
                ("dem_p10_dim1", float(np.percentile(d1, 10.0)), _mad_se(d1, 1.7094)),
                ("rep_p90_dim1", float(np.percentile(r1, 90.0)), _mad_se(r1, 1.7094)),
                ("dem_iqr_dim2", float(np.percentile(d2, 75.0) - np.percentile(d2, 25.0)), _mad_se(d2, 1.573)),
                ("rep_iqr_dim2", float(np.percentile(r2, 75.0) - np.percentile(r2, 25.0)), _mad_se(r2, 1.573)),
            )
            for v_name, v_val, v_se in pole_items:
                rows.append(
                    {
                        "country_iso3": "USA",
                        "tensor_family": fam_poles,
                        "source_id": "voteview_members",
                        "clock": "biennial",
                        "variable": v_name,
                        "year_ref": int(yr_ref),
                        "t_years": float(t_yr),
                        "value": v_val,
                        "se": v_se,
                        "n_parties": 2,
                        "date_imputed": False,
                        "se_kind": "sampling_error",
                    }
                )

    c70_104_h = clean_h[(clean_h["congress"] >= 70) & (clean_h["congress"] <= 104)].groupby("congress").size()
    c70_104_s = clean_s[(clean_s["congress"] >= 70) & (clean_s["congress"] <= 104)].groupby("congress").size()
    pres_valid_c35_104 = set(
        int(c)
        for c in pres_df[(pres_df["congress"] >= 35) & (pres_df["congress"] <= 104) & pres_df["nominate_dim1"].notna()]["congress"].unique()
    )

    meta_v12 = {
        "present": True,
        "house_c70_c104_dedup_min_med_max": [
            int(c70_104_h.min()),
            int(c70_104_h.median()),
            int(c70_104_h.max()),
        ],
        "senate_c70_c104_dedup_min_med_max": [
            int(c70_104_s.min()),
            int(c70_104_s.median()),
            int(c70_104_s.max()),
        ],
        "president_missing_c35_c104": sorted(set(range(35, 105)) - pres_valid_c35_104),
        "president_missing_c73_c104": sorted(set(range(73, 105)) - pres_valid_c35_104),
        "nokken_poole_house_le1995": nokken_house_le1995,
        "nokken_poole_senate_le1995": nokken_senate_le1995,
        "nokken_poole_dem_med_house_le1995": nokken_dem_med_house_le1995,
        "f1_seat_margin_by_cong_le1995": f1_seat_margin_by_cong_le1995,
    }
    return pd.DataFrame(rows), meta_v12
