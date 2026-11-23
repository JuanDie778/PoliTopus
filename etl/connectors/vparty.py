"""Conector V-Party electoral v1.0: centro ideológico dinámico y dispersión multipartidista."""

from __future__ import annotations

import datetime as dt_mod
import math
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

import numpy as np
import pandas as pd
import pyreadr

from etl.connectors.exec_calendar import wh_status_at_date
from etl.core.io import fetch_open_url_cached
from etl.core.timeaxis import parse_date_to_timeaxis, presidential_election_date

VPARTY_RDATA_URL = "https://github.com/vdeminstitute/vdemdata/raw/master/data/vparty.RData"


def fetch_vparty(project_root: Path) -> List[Dict[str, Any]]:
    raw_dir = project_root / "data" / "raw" / "vparty"
    entry = fetch_open_url_cached(
        source_id="vparty_election",
        group_id="vparty",
        title="V-Party Country-Party-Election Dataset (vdeminstitute/vdemdata oficial)",
        url=VPARTY_RDATA_URL,
        dest_file=raw_dir / "vparty.RData",
        project_root=project_root,
    )
    return [entry]


def extract_vparty_long(
    project_root: Path,
    countries: Sequence[str],
) -> pd.DataFrame:
    """
    Extrae `VPARTY_ELECTION`: `(vparty_lr_center, vparty_lr_dispersion)` ponderando por `v2pavote`
    (con respaldo a `v2paseatshare`), exigiendo `n_parties >= 2` y propagando `v2pariglef_sd`.
    Orientación nativa: `< 0` izquierda económica, `> 0` derecha económica.
    """
    vp_path = project_root / "data" / "raw" / "vparty" / "vparty.RData"
    vp = list(pyreadr.read_r(str(vp_path)).values())[0]
    sub = vp[vp["country_text_id"].isin(set(countries))].copy()

    rows: List[Dict[str, Any]] = []
    for iso in sorted(set(countries)):
        g_iso = sub[sub["country_text_id"] == iso]
        if g_iso.empty:
            continue

        for (_, h_date), grp in g_iso.groupby(["year", "historical_date"], dropna=False):
            yr = int(grp["year"].iloc[0])
            weights: List[float] = []
            vals: List[float] = []
            sds: List[float] = []

            for pr in grp.itertuples(index=False):
                lr = getattr(pr, "v2pariglef", math.nan)
                if pd.isna(lr):
                    continue
                vt = getattr(pr, "v2pavote", math.nan)
                st = getattr(pr, "v2paseatshare", math.nan)
                w_val = (
                    float(vt)
                    if (pd.notna(vt) and float(vt) > 0.0)
                    else (float(st) if (pd.notna(st) and float(st) > 0.0) else 0.0)
                )
                if w_val <= 0.0:
                    continue
                sd_v = getattr(pr, "v2pariglef_sd", math.nan)
                weights.append(w_val)
                vals.append(float(lr))
                sds.append(float(sd_v) if pd.notna(sd_v) else math.nan)

            n_p = len(vals)
            if n_p < 2:
                continue

            w_arr = np.asarray(weights, dtype=np.float64)
            w_norm = w_arr / float(np.sum(w_arr))
            x_arr = np.asarray(vals, dtype=np.float64)
            sd_arr = np.asarray(sds, dtype=np.float64)

            center = float(np.sum(w_norm * x_arr))
            disp_var = float(np.sum(w_norm * ((x_arr - center) ** 2)))
            disp = math.sqrt(max(disp_var, 0.0))

            if np.all(np.isfinite(sd_arr)):
                se_center = float(math.sqrt(float(np.sum((w_norm * w_norm) * (sd_arr * sd_arr)))))
                if disp > 1e-8:
                    d_dx = w_norm * (x_arr - center) / disp
                    se_disp = float(math.sqrt(float(np.sum((d_dx * d_dx) * (sd_arr * sd_arr)))))
                else:
                    se_disp = float(np.mean(sd_arr))
            else:
                se_center = math.nan
                se_disp = math.nan

            t_yr, yr_ref, imp = parse_date_to_timeaxis(h_date, fallback_year=yr)
            if isinstance(h_date, (dt_mod.date, dt_mod.datetime)) and h_date.month == 12 and h_date.day == 31:
                imp = True
            elif isinstance(h_date, str) and h_date.strip().endswith("-12-31"):
                imp = True

            for var_name, val_out, se_out in (
                ("vparty_lr_center", center, se_center),
                ("vparty_lr_dispersion", disp, se_disp),
            ):
                rows.append(
                    {
                        "country_iso3": iso,
                        "tensor_family": "VPARTY_ELECTION",
                        "source_id": "vparty_election",
                        "clock": "electoral",
                        "variable": var_name,
                        "year_ref": int(yr),
                        "t_years": float(t_yr),
                        "value": float(val_out),
                        "se": float(se_out),
                        "n_parties": int(n_p),
                        "date_imputed": bool(imp),
                        "se_kind": "posterior_propagated",
                    }
                )

    df = pd.DataFrame(rows)
    if df.empty:
        return df
    # Si en un mismo año hubo colisión exacta de fecha imputada (raro), promediar preservando unicidad temporal
    df = (
        df.groupby(
            ["country_iso3", "tensor_family", "source_id", "clock", "variable", "year_ref", "t_years", "se_kind"],
            as_index=False,
        )
        .agg({"value": "mean", "se": "mean", "n_parties": "max", "date_imputed": "any"})
        .sort_values(["country_iso3", "t_years", "variable"])
        .reset_index(drop=True)
    )
    return df


def extract_usa_house_popvote_long(
    project_root: Path,
    countries: Sequence[str],
) -> Tuple[pd.DataFrame, List[Dict[str, Any]]]:
    """
    Extrae `F6` (`USA_HOUSE_POPVOTE_BIENNIAL`, `1900–2018`, `Tipo A`, `ideology_kind='none'`):
      Usa `v2pavote` de `vparty.RData` sin depender de `v2pariglef` (que inicia en 1970),
      expresando el margen popular bipartidista relativo al partido incumbente en la Casa Blanca
      en la fecha del comicio legislativo (cumplimiento estricto Regla Anti-Tony-Blair pre-1933).
    """
    if "USA" not in set(countries):
        return pd.DataFrame(), []

    vp_path = project_root / "data" / "raw" / "vparty" / "vparty.RData"
    if not vp_path.exists():
        return pd.DataFrame(), []

    vp = list(pyreadr.read_r(str(vp_path)).values())[0]
    sub = vp[vp["country_text_id"] == "USA"].copy()
    if sub.empty:
        return pd.DataFrame(), []

    rows: List[Dict[str, Any]] = []
    le1995_records: List[Dict[str, Any]] = []

    for yr_val, grp in sorted(sub.groupby("year"), key=lambda kv: int(kv[0])):
        yr = int(yr_val)
        dem_rows = grp[grp["v2pashname"] == "Dem"]["v2pavote"].dropna()
        rep_rows = grp[grp["v2pashname"] == "Rep"]["v2pavote"].dropna()
        if dem_rows.empty or rep_rows.empty:
            continue

        dem_v = float(dem_rows.iloc[0])
        rep_v = float(rep_rows.iloc[0])
        tot_2p = dem_v + rep_v
        if tot_2p <= 0.0:
            continue

        shares = pd.to_numeric(grp["v2pavote"], errors="coerce").dropna().to_numpy(dtype=np.float64) / 100.0
        shares_pos = shares[shares > 0.0]
        if len(shares_pos) < 2:
            continue
        enp_v = 1.0 / float(np.sum(shares_pos * shares_pos))

        h_date = grp["historical_date"].dropna().iloc[0] if grp["historical_date"].notna().any() else None
        if isinstance(h_date, dt_mod.datetime):
            d_elec = h_date.date()
        elif isinstance(h_date, dt_mod.date):
            d_elec = h_date
        elif isinstance(h_date, str) and len(h_date.strip()) >= 10:
            d_elec = dt_mod.date.fromisoformat(h_date.strip()[:10])
        else:
            d_elec = presidential_election_date(yr)

        t_yr, yr_ref, imp = parse_date_to_timeaxis(d_elec, fallback_year=yr)
        wh_st = wh_status_at_date(d_elec)
        wh_p = int(wh_st["party_code"])
        inc_v = rep_v if wh_p == 200 else dem_v
        opp_v = dem_v if wh_p == 200 else rep_v

        inc_margin_2p = (inc_v - opp_v) / tot_2p
        rep_minus_dem_2p = (rep_v - dem_v) / tot_2p

        if yr_ref <= 1995:
            le1995_records.append(
                {
                    "year_ref": int(yr_ref),
                    "t_years": float(t_yr),
                    "elected_congress": (yr - 1788) // 2 + 1,
                    "wh_party_code_at_elec": wh_p,
                    "incumbent_wh_house_vote_margin_2p": float(inc_margin_2p),
                }
            )

        for v_name, v_val in (
            ("incumbent_wh_house_vote_margin_2p", float(inc_margin_2p)),
            ("bipartisan_rep_minus_dem_vote_margin_2p", float(rep_minus_dem_2p)),
            ("enp_votes", float(enp_v)),
        ):
            rows.append(
                {
                    "country_iso3": "USA",
                    "tensor_family": "USA_HOUSE_POPVOTE_BIENNIAL",
                    "source_id": "vparty_election",
                    "clock": "biennial",
                    "variable": v_name,
                    "year_ref": int(yr_ref),
                    "t_years": float(t_yr),
                    "value": v_val,
                    "se": math.nan,
                    "n_parties": int(len(shares_pos)),
                    "date_imputed": bool(imp),
                    "se_kind": "none",
                }
            )

    df_out = pd.DataFrame(rows)
    if not df_out.empty:
        df_out = df_out.sort_values(["t_years", "variable"]).reset_index(drop=True)
    return df_out, le1995_records


def _weighted_quantile(values: np.ndarray, weights: np.ndarray, q: float) -> float:
    order = np.argsort(values)
    v = values[order]
    w = weights[order]
    cdf = np.cumsum(w) / max(float(np.sum(w)), 1e-12)
    return float(np.interp(float(q), cdf, v))


def extract_vparty_cabinet_lookup(
    project_root: Path,
    countries: Sequence[str],
) -> Dict[str, List[Tuple[float, int, float]]]:
    """
    Construye el índice causal de respaldo `Tipo B` (Prioridad 3 en `resolve_dynamic_bloc_sign()`):
    `{ISO3: [(t_elec, year_ref, v2pariglef_cab), ...]}` ponderando partidos en gobierno
    (`v2pagovsup in {0, 1}`, i.e. jefe de gobierno y socio junior en gabinete) por `v2paseatshare`
    (con respaldo a `v2pavote`). Ordenado cronológicamente.
    """
    vp_path = project_root / "data" / "raw" / "vparty" / "vparty.RData"
    if not vp_path.exists():
        return {}
    vp = list(pyreadr.read_r(str(vp_path)).values())[0]
    sub = vp[vp["country_text_id"].isin(set(countries))].copy()
    if sub.empty:
        return {}

    out: Dict[str, List[Tuple[float, int, float]]] = {}
    for iso in sorted(set(countries)):
        g_iso = sub[sub["country_text_id"] == iso]
        if g_iso.empty:
            continue
        pts: List[Tuple[float, int, float]] = []
        for (_, h_date), grp in g_iso.groupby(["year", "historical_date"], dropna=False):
            yr = int(grp["year"].iloc[0])
            gov_w: List[float] = []
            gov_lr: List[float] = []
            for pr in grp.itertuples(index=False):
                lr = getattr(pr, "v2pariglef", math.nan)
                gs = getattr(pr, "v2pagovsup", math.nan)
                if pd.isna(lr) or pd.isna(gs):
                    continue
                if float(gs) not in (0.0, 1.0):
                    continue
                st = getattr(pr, "v2paseatshare", math.nan)
                vt = getattr(pr, "v2pavote", math.nan)
                w_val = (
                    float(st)
                    if (pd.notna(st) and float(st) > 0.0)
                    else (float(vt) if (pd.notna(vt) and float(vt) > 0.0) else 1.0)
                )
                gov_w.append(w_val)
                gov_lr.append(float(lr))
            if not gov_lr:
                continue
            w_arr = np.asarray(gov_w, dtype=np.float64)
            lr_arr = np.asarray(gov_lr, dtype=np.float64)
            cab_lr = float(np.sum(w_arr * lr_arr) / max(float(np.sum(w_arr)), 1e-12))
            t_yr, _, _ = parse_date_to_timeaxis(h_date, fallback_year=yr)
            pts.append((float(t_yr), int(yr), cab_lr))
        if pts:
            pts.sort(key=lambda x: x[0])
            out[str(iso)] = pts
    return out


def extract_vparty_v2_supply_and_poles_long(
    project_root: Path,
    countries: Sequence[str],
) -> pd.DataFrame:
    """
    Emite familias de respaldo `v2.0a` (`Tipo B`, `q6_eligible = False`) para cobertura `48/48`
    mientras `MARPOR` está offline:
      1. `VPARTY_CABINET_SUPPLY` (`D = 5`):
         `(vparty_composite_supply_lr, vparty_cab_lr_weighted, vparty_parl_lr_weighted,
           vparty_cab_exp_stock_d3yr, vparty_cab_exp_stock_d8yr)`
      2. `VPARTY_POLES` (`D = 4`):
         `(vparty_lr_center, vparty_lr_dispersion, vparty_lr_p10, vparty_lr_p90)` ponderados por `v2pavote`.
    Respeta estrictamente las guardas Anti-Tony-Blair (`COL 1958–1974`, `GBR <= 1944`, `USA <= 1932`).
    """
    from etl.core.bloc_sign import (
        integrate_piecewise_zoh_stock,
        is_col_frente_nacional,
        is_gbr_pre_1945,
        is_usa_pre_1933,
    )

    vp_path = project_root / "data" / "raw" / "vparty" / "vparty.RData"
    if not vp_path.exists():
        return pd.DataFrame()
    vp = list(pyreadr.read_r(str(vp_path)).values())[0]
    sub = vp[vp["country_text_id"].isin(set(countries))].copy()
    if sub.empty:
        return pd.DataFrame()

    rows: List[Dict[str, Any]] = []
    for iso in sorted(set(countries)):
        g_iso = sub[sub["country_text_id"] == iso]
        if g_iso.empty:
            continue

        supply_elec_records: List[Dict[str, Any]] = []

        for (_, h_date), grp in g_iso.groupby(["year", "historical_date"], dropna=False):
            yr = int(grp["year"].iloc[0])
            t_yr, _, imp = parse_date_to_timeaxis(h_date, fallback_year=yr)
            if isinstance(h_date, (dt_mod.date, dt_mod.datetime)) and h_date.month == 12 and h_date.day == 31:
                imp = True
            elif isinstance(h_date, str) and h_date.strip().endswith("-12-31"):
                imp = True

            # Guardas duras Anti-Tony-Blair
            if iso == "COL" and is_col_frente_nacional(t_yr, year_ref=yr):
                continue
            if iso == "GBR" and is_gbr_pre_1945(t_yr, year_ref=yr):
                continue
            if iso == "USA" and is_usa_pre_1933(t_yr, year_ref=yr):
                continue

            weights: List[float] = []
            seat_weights: List[float] = []
            vals: List[float] = []
            sds: List[float] = []
            gov_w: List[float] = []
            gov_vals: List[float] = []
            gov_sds: List[float] = []

            for pr in grp.itertuples(index=False):
                lr = getattr(pr, "v2pariglef", math.nan)
                if pd.isna(lr):
                    continue
                vt = getattr(pr, "v2pavote", math.nan)
                st = getattr(pr, "v2paseatshare", math.nan)
                w_vote = (
                    float(vt)
                    if (pd.notna(vt) and float(vt) > 0.0)
                    else (float(st) if (pd.notna(st) and float(st) > 0.0) else 0.0)
                )
                w_seat = (
                    float(st)
                    if (pd.notna(st) and float(st) > 0.0)
                    else (float(vt) if (pd.notna(vt) and float(vt) > 0.0) else 0.0)
                )
                if w_vote <= 0.0 and w_seat <= 0.0:
                    continue
                sd_v = getattr(pr, "v2pariglef_sd", math.nan)
                sd_f = float(sd_v) if pd.notna(sd_v) else math.nan

                weights.append(w_vote if w_vote > 0.0 else w_seat)
                seat_weights.append(w_seat if w_seat > 0.0 else w_vote)
                vals.append(float(lr))
                sds.append(sd_f)

                gs = getattr(pr, "v2pagovsup", math.nan)
                if pd.notna(gs) and float(gs) in (0.0, 1.0):
                    gov_w.append(w_seat if w_seat > 0.0 else max(w_vote, 1.0))
                    gov_vals.append(float(lr))
                    gov_sds.append(sd_f)

            n_p = len(vals)
            if n_p < 2:
                continue

            w_arr = np.asarray(weights, dtype=np.float64)
            w_norm = w_arr / float(np.sum(w_arr))
            ws_arr = np.asarray(seat_weights, dtype=np.float64)
            ws_norm = ws_arr / float(np.sum(ws_arr))
            x_arr = np.asarray(vals, dtype=np.float64)
            sd_arr = np.asarray(sds, dtype=np.float64)

            center = float(np.sum(w_norm * x_arr))
            disp = math.sqrt(max(float(np.sum(w_norm * ((x_arr - center) ** 2))), 0.0))
            p10 = _weighted_quantile(x_arr, w_norm, 0.10)
            p90 = _weighted_quantile(x_arr, w_norm, 0.90)

            if np.all(np.isfinite(sd_arr)):
                se_center = math.sqrt(float(np.sum((w_norm * w_norm) * (sd_arr * sd_arr))))
                se_disp = (
                    math.sqrt(float(np.sum(((w_norm * (x_arr - center) / disp) ** 2) * (sd_arr * sd_arr))))
                    if disp > 1e-8
                    else float(np.mean(sd_arr))
                )
                se_pole = float(np.median(sd_arr))
            else:
                se_center = se_disp = se_pole = math.nan

            for var_name, val_out, se_out in (
                ("vparty_lr_center", center, se_center),
                ("vparty_lr_dispersion", disp, se_disp),
                ("vparty_lr_p10", p10, se_pole),
                ("vparty_lr_p90", p90, se_pole),
            ):
                rows.append(
                    {
                        "country_iso3": str(iso),
                        "tensor_family": "VPARTY_POLES",
                        "source_id": "vparty_election",
                        "clock": "electoral",
                        "variable": var_name,
                        "year_ref": int(yr),
                        "t_years": float(t_yr),
                        "value": float(val_out),
                        "se": float(se_out),
                        "n_parties": int(n_p),
                        "date_imputed": bool(imp),
                        "se_kind": "posterior_propagated",
                    }
                )

            if gov_vals:
                gw_arr = np.asarray(gov_w, dtype=np.float64)
                gw_norm = gw_arr / float(np.sum(gw_arr))
                gx_arr = np.asarray(gov_vals, dtype=np.float64)
                gsd_arr = np.asarray(gov_sds, dtype=np.float64)
                cab_lr = float(np.sum(gw_norm * gx_arr))
                parl_lr = float(np.sum(ws_norm * x_arr))
                comp_lr = 0.5 * (cab_lr + parl_lr)
                se_parl = (
                    math.sqrt(float(np.sum((ws_norm * ws_norm) * (sd_arr * sd_arr))))
                    if np.all(np.isfinite(sd_arr))
                    else math.nan
                )
                se_cab = (
                    math.sqrt(float(np.sum((gw_norm * gw_norm) * (gsd_arr * gsd_arr))))
                    if np.all(np.isfinite(gsd_arr))
                    else math.nan
                )
                se_comp = (
                    0.5 * math.sqrt(se_cab * se_cab + se_parl * se_parl)
                    if (math.isfinite(se_cab) and math.isfinite(se_parl))
                    else math.nan
                )
                supply_elec_records.append(
                    {
                        "t_years": float(t_yr),
                        "year_ref": int(yr),
                        "comp_lr": comp_lr,
                        "cab_lr": cab_lr,
                        "parl_lr": parl_lr,
                        "se_comp": se_comp,
                        "se_cab": se_cab,
                        "se_parl": se_parl,
                        "n_parties": int(n_p),
                        "date_imputed": bool(imp),
                    }
                )

        if len(supply_elec_records) >= 2:
            supply_elec_records.sort(key=lambda d: d["t_years"])
            # Deduplicar tiempos idénticos preservando media
            dedup: List[Dict[str, Any]] = []
            for rec in supply_elec_records:
                if dedup and abs(rec["t_years"] - dedup[-1]["t_years"]) < 1e-6:
                    for k in ("comp_lr", "cab_lr", "parl_lr"):
                        dedup[-1][k] = 0.5 * (dedup[-1][k] + rec[k])
                else:
                    dedup.append(rec)

            t_vec = np.asarray([d["t_years"] for d in dedup], dtype=np.float64)
            spells: List[Tuple[float, float, float]] = []
            for i, rec in enumerate(dedup):
                ta = rec["t_years"]
                tb = dedup[i + 1]["t_years"] if (i + 1 < len(dedup)) else (ta + 4.0)
                u_sign = math.tanh(float(rec["cab_lr"]) / 1.5)
                spells.append((ta, tb, u_sign))

            stock_d3 = integrate_piecewise_zoh_stock(t_vec, spells, half_life_yr=3.0, seed_t=float(t_vec[0]))
            stock_d8 = integrate_piecewise_zoh_stock(t_vec, spells, half_life_yr=8.0, seed_t=float(t_vec[0]))

            for i, rec in enumerate(dedup):
                for var_name, val_out, se_out in (
                    ("vparty_composite_supply_lr", rec["comp_lr"], rec["se_comp"]),
                    ("vparty_cab_lr_weighted", rec["cab_lr"], rec["se_cab"]),
                    ("vparty_parl_lr_weighted", rec["parl_lr"], rec["se_parl"]),
                    ("vparty_cab_exp_stock_d3yr", float(stock_d3[i]), math.nan),
                    ("vparty_cab_exp_stock_d8yr", float(stock_d8[i]), math.nan),
                ):
                    rows.append(
                        {
                            "country_iso3": str(iso),
                            "tensor_family": "VPARTY_CABINET_SUPPLY",
                            "source_id": "vparty_election",
                            "clock": "electoral",
                            "variable": var_name,
                            "year_ref": int(rec["year_ref"]),
                            "t_years": float(rec["t_years"]),
                            "value": float(val_out),
                            "se": float(se_out),
                            "n_parties": int(rec["n_parties"]),
                            "date_imputed": bool(rec["date_imputed"]),
                            "se_kind": "posterior_propagated",
                        }
                    )

    df_out = pd.DataFrame(rows)
    if df_out.empty:
        return df_out
    df_out = (
        df_out.groupby(
            ["country_iso3", "tensor_family", "source_id", "clock", "variable", "year_ref", "t_years", "se_kind"],
            as_index=False,
        )
        .agg({"value": "mean", "se": "mean", "n_parties": "max", "date_imputed": "any"})
        .sort_values(["country_iso3", "tensor_family", "t_years", "variable"])
        .reset_index(drop=True)
    )
    return df_out
