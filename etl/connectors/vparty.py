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
