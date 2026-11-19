"""Parsers por fuente hacia formato largo de staging y ensamblaje de canales por reloj."""

from __future__ import annotations

import datetime as dt_mod
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import pyreadr

from etl.pilot.download import compute_sha256
from etl.pilot.sources import PILOT_COUNTRIES


def date_to_fractional_year(d_val: dt_mod.date) -> float:
    yr = int(d_val.year)
    is_leap = (yr % 4 == 0 and yr % 100 != 0) or (yr % 400 == 0)
    days_in_yr = 366.0 if is_leap else 365.0
    doy = float(d_val.timetuple().tm_yday)
    return float(yr) + (doy - 0.5) / days_in_yr


def parse_iso_date_str(s_val: Any, fallback_year: Optional[int] = None) -> Tuple[float, bool]:
    if isinstance(s_val, dt_mod.datetime):
        d_obj = s_val.date()
        return date_to_fractional_year(d_obj), False
    if isinstance(s_val, dt_mod.date):
        return date_to_fractional_year(s_val), False
    if isinstance(s_val, str) and len(s_val.strip()) >= 10:
        d_obj = dt_mod.date.fromisoformat(s_val.strip()[:10])
        return date_to_fractional_year(d_obj), False
    if fallback_year is not None:
        return float(fallback_year) + 0.5, True
    raise ValueError(f"No se pudo convertir fecha '{s_val}' sin año de respaldo.")


def congress_start_fractional_year(congress_num: int) -> float:
    start_yr = 1789 + 2 * (int(congress_num) - 1)
    # Vigésima Enmienda EE. UU.: desde el 74.º Congreso (1935) inicia el 3 de enero; antes el 4 de marzo
    if int(congress_num) <= 73:
        d_obj = dt_mod.date(start_yr, 3, 4)
    else:
        d_obj = dt_mod.date(start_yr, 1, 3)
    return date_to_fractional_year(d_obj)


def extract_vdem_and_regime_lookup(
    raw_root: Path,
) -> Tuple[List[Dict[str, Any]], Dict[Tuple[str, int], float], Dict[str, Any]]:
    vdem_path = raw_root / "vdem" / "vdem.RData"
    cb_path = raw_root / "vdem" / "codebook.RData"

    vd = list(pyreadr.read_r(str(vdem_path)).values())[0]
    cb = list(pyreadr.read_r(str(cb_path)).values())[0]

    sub = vd[vd["country_text_id"].isin(PILOT_COUNTRIES)].copy()
    sub["year_int"] = sub["year"].astype(int)

    regime_lookup: Dict[Tuple[str, int], float] = {}
    for row in sub[["country_text_id", "year_int", "v2x_regime"]].itertuples(index=False):
        val = float(row.v2x_regime) if pd.notna(row.v2x_regime) else math.nan
        regime_lookup[(str(row.country_text_id), int(row.year_int))] = val

    # Cobertura cruda por país en V-Dem
    cov_summary: Dict[str, Any] = {}
    for iso in PILOT_COUNTRIES:
        g = sub[sub["country_text_id"] == iso]
        g_pol = g.dropna(subset=["v2x_polyarchy"])
        g_both = g.dropna(subset=["v2cacamps", "v2x_polyarchy"])
        cov_summary[iso] = {
            "total_rows": int(len(g)),
            "polyarchy_years": f"{int(g_pol['year_int'].min())}–{int(g_pol['year_int'].max())}" if len(g_pol) else "N/A",
            "polyarchy_n": int(len(g_pol)),
            "joint_cacamps_polyarchy_years": (
                f"{int(g_both['year_int'].min())}–{int(g_both['year_int'].max())}" if len(g_both) else "N/A"
            ),
            "joint_cacamps_polyarchy_n": int(len(g_both)),
        }

    cb_rel = cb[cb["tag"] == "v2x_polyarchy"]["datarelease"].iloc[0] if "datarelease" in cb.columns else "unknown"

    rows_long: List[Dict[str, Any]] = []
    valid = sub.dropna(subset=["v2cacamps", "v2x_polyarchy"]).sort_values(["country_text_id", "year_int"])
    for r in valid.itertuples(index=False):
        iso = str(r.country_text_id)
        yr = int(r.year_int)
        t_yr, imp = parse_iso_date_str(getattr(r, "historical_date", None), fallback_year=yr)
        reg_val = float(r.v2x_regime) if pd.notna(r.v2x_regime) else math.nan

        for var_name, val, sd_val, lo_val, hi_val in (
            ("v2cacamps", r.v2cacamps, r.v2cacamps_sd, r.v2cacamps_codelow, r.v2cacamps_codehigh),
            ("v2x_polyarchy", r.v2x_polyarchy, r.v2x_polyarchy_sd, r.v2x_polyarchy_codelow, r.v2x_polyarchy_codehigh),
        ):
            rows_long.append(
                {
                    "country_iso3": iso,
                    "tensor_family": "VDEM_ANNUAL",
                    "source_id": "vdem_annual",
                    "variable": var_name,
                    "year_ref": yr,
                    "t_years": float(t_yr),
                    "value": float(val),
                    "se": float(sd_val) if pd.notna(sd_val) else math.nan,
                    "ci_low": float(lo_val) if pd.notna(lo_val) else math.nan,
                    "ci_high": float(hi_val) if pd.notna(hi_val) else math.nan,
                    "v2x_regime": reg_val,
                    "date_imputed": bool(imp),
                    "se_kind": "posterior_sd",
                }
            )

    meta_info = {
        "vdem_datarelease": str(cb_rel),
        "coverage_by_country": cov_summary,
    }
    return rows_long, regime_lookup, meta_info


def extract_vparty_elections(
    raw_root: Path,
    regime_lookup: Dict[Tuple[str, int], float],
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    vp_path = raw_root / "vparty" / "vparty.RData"
    vp = list(pyreadr.read_r(str(vp_path)).values())[0]
    sub = vp[vp["country_text_id"].isin(PILOT_COUNTRIES)].copy()

    cov_summary: Dict[str, Any] = {}
    rows_long: List[Dict[str, Any]] = []

    for iso in PILOT_COUNTRIES:
        g_iso = sub[sub["country_text_id"] == iso].copy()
        if g_iso.empty:
            cov_summary[iso] = {"party_rows": 0, "competitive_elections": 0, "years": "N/A"}
            continue

        elec_dates_kept: List[int] = []
        skipped_single_party = 0

        for (_, h_date), grp in g_iso.groupby(["year", "historical_date"], dropna=False):
            yr = int(grp["year"].iloc[0])
            # Peso electoral: v2pavote primario, con respaldo limpio a v2paseatshare en coaliciones
            weights = []
            vals = []
            sds = []
            for pr in grp.itertuples(index=False):
                lr = getattr(pr, "v2pariglef", math.nan)
                if pd.isna(lr):
                    continue
                vt = getattr(pr, "v2pavote", math.nan)
                st = getattr(pr, "v2paseatshare", math.nan)
                w_val = float(vt) if (pd.notna(vt) and float(vt) > 0.0) else (
                    float(st) if (pd.notna(st) and float(st) > 0.0) else 0.0
                )
                if w_val <= 0.0:
                    continue
                sd_v = getattr(pr, "v2pariglef_sd", math.nan)
                weights.append(w_val)
                vals.append(float(lr))
                sds.append(float(sd_v) if pd.notna(sd_v) else math.nan)

            if len(vals) < 2:
                skipped_single_party += 1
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

            t_yr, imp = parse_iso_date_str(h_date, fallback_year=yr)
            # Detectar marcadores 31-dic usados por V-Party cuando el día exacto no estaba codificado
            if isinstance(h_date, (dt_mod.date, dt_mod.datetime)) and h_date.month == 12 and h_date.day == 31:
                imp = True
            elif isinstance(h_date, str) and h_date.strip().endswith("-12-31"):
                imp = True

            reg_val = regime_lookup.get((iso, yr), math.nan)
            elec_dates_kept.append(yr)

            for var_name, val_out, se_out in (
                ("vparty_lr_center", center, se_center),
                ("vparty_lr_dispersion", disp, se_disp),
            ):
                rows_long.append(
                    {
                        "country_iso3": iso,
                        "tensor_family": "VPARTY_ELECTION",
                        "source_id": "vparty_election",
                        "variable": var_name,
                        "year_ref": yr,
                        "t_years": float(t_yr),
                        "value": float(val_out),
                        "se": float(se_out),
                        "ci_low": math.nan,
                        "ci_high": math.nan,
                        "v2x_regime": reg_val,
                        "date_imputed": bool(imp),
                        "se_kind": "posterior_propagated",
                    }
                )

        cov_summary[iso] = {
            "party_rows": int(len(g_iso)),
            "competitive_elections": int(len(elec_dates_kept)),
            "skipped_non_multiparty_events": int(skipped_single_party),
            "years": f"{min(elec_dates_kept)}–{max(elec_dates_kept)}" if elec_dates_kept else "N/A",
        }

    return rows_long, cov_summary


def extract_parlgov_elections(
    raw_root: Path,
    regime_lookup: Dict[Tuple[str, int], float],
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    pe_path = raw_root / "parlgov" / "view_election.csv"
    pe = pd.read_csv(pe_path)
    pe_parl = pe[
        pe["country_name_short"].isin(PILOT_COUNTRIES) & (pe["election_type"] == "parliament")
    ].copy()

    cov_summary: Dict[str, Any] = {}
    rows_long: List[Dict[str, Any]] = []

    for iso in PILOT_COUNTRIES:
        g_iso = pe_parl[pe_parl["country_name_short"] == iso].copy()
        if g_iso.empty:
            cov_summary[iso] = {"party_rows": 0, "parliament_elections": 0, "years": "N/A"}
            continue

        yrs_kept: List[int] = []
        for e_date, grp in g_iso.groupby("election_date"):
            weights = []
            lrs = []
            for pr in grp.itertuples(index=False):
                lr = getattr(pr, "left_right", math.nan)
                if pd.isna(lr):
                    continue
                vs = getattr(pr, "vote_share", math.nan)
                seats = getattr(pr, "seats", math.nan)
                s_tot = getattr(pr, "seats_total", math.nan)
                w_val = float(vs) if (pd.notna(vs) and float(vs) > 0.0) else (
                    100.0 * float(seats) / float(s_tot)
                    if (pd.notna(seats) and pd.notna(s_tot) and float(s_tot) > 0.0 and float(seats) > 0.0)
                    else 0.0
                )
                if w_val <= 0.0:
                    continue
                weights.append(w_val)
                lrs.append(float(lr))

            if len(lrs) < 2:
                continue

            w_arr = np.asarray(weights, dtype=np.float64)
            w_norm = w_arr / float(np.sum(w_arr))
            x_arr = np.asarray(lrs, dtype=np.float64)

            center = float(np.sum(w_norm * x_arr))
            # Índice de polarización de Dalton (2008) sobre escala [0, 10] -> acotado en [0, 1]
            dalton = math.sqrt(float(np.sum(w_norm * (((x_arr - center) / 5.0) ** 2))))

            t_yr, imp = parse_iso_date_str(str(e_date))
            yr = int(str(e_date)[:4])
            reg_val = regime_lookup.get((iso, yr), math.nan)
            yrs_kept.append(yr)

            for var_name, val_out in (
                ("parlgov_lr_center", center),
                ("parlgov_dalton_pol", dalton),
            ):
                rows_long.append(
                    {
                        "country_iso3": iso,
                        "tensor_family": "PARLGOV_ELECTION",
                        "source_id": "parlgov_election",
                        "variable": var_name,
                        "year_ref": yr,
                        "t_years": float(t_yr),
                        "value": float(val_out),
                        "se": math.nan,
                        "ci_low": math.nan,
                        "ci_high": math.nan,
                        "v2x_regime": reg_val,
                        "date_imputed": bool(imp),
                        "se_kind": "none",
                    }
                )

        cov_summary[iso] = {
            "party_rows": int(len(g_iso)),
            "parliament_elections": int(len(yrs_kept)),
            "years": f"{min(yrs_kept)}–{max(yrs_kept)}" if yrs_kept else "N/A",
        }

    return rows_long, cov_summary


def extract_voteview_house(
    raw_root: Path,
    regime_lookup: Dict[Tuple[str, int], float],
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    vv_path = raw_root / "voteview" / "HSall_members.csv"
    vv = pd.read_csv(vv_path)
    house = vv[(vv["chamber"] == "House") & vv["nominate_dim1"].notna()].copy()

    all_c_min = int(house["congress"].min())
    all_c_max = int(house["congress"].max())

    # Sistema bipartidista moderno Demócrata (100) vs Republicano (200): Congreso 35 (1857) en adelante
    modern = house[(house["congress"] >= 35) & (house["party_code"].isin([100, 200]))].copy()
    rows_long: List[Dict[str, Any]] = []
    kept_congresses: List[int] = []

    for c_num, grp in modern.groupby("congress"):
        dem = grp[grp["party_code"] == 100]["nominate_dim1"].to_numpy(dtype=np.float64)
        rep = grp[grp["party_code"] == 200]["nominate_dim1"].to_numpy(dtype=np.float64)
        if len(dem) < 5 or len(rep) < 5:
            continue

        dem_med = float(np.median(dem))
        rep_med = float(np.median(rep))
        dem_mad_se = float(1.4826 * np.median(np.abs(dem - dem_med)) / math.sqrt(len(dem)))
        rep_mad_se = float(1.4826 * np.median(np.abs(rep - rep_med)) / math.sqrt(len(rep)))

        c_int = int(c_num)
        yr = 1789 + 2 * (c_int - 1)
        t_yr = congress_start_fractional_year(c_int)

        # Antes de 1900 V-Dem RoW es NaN; EE. UU. tuvo elecciones competitivas bipartidistas (R=1.0) pero sufragio restringido (<2)
        raw_reg = regime_lookup.get(("USA", yr), math.nan)
        reg_val = raw_reg if math.isfinite(raw_reg) else (1.0 if yr < 1900 else math.nan)
        kept_congresses.append(c_int)

        for var_name, val_out, se_out in (
            ("dem_median_dim1", dem_med, dem_mad_se),
            ("rep_median_dim1", rep_med, rep_mad_se),
        ):
            rows_long.append(
                {
                    "country_iso3": "USA",
                    "tensor_family": "VOTEVIEW_HOUSE",
                    "source_id": "voteview_members",
                    "variable": var_name,
                    "year_ref": yr,
                    "t_years": float(t_yr),
                    "value": float(val_out),
                    "se": float(se_out),
                    "ci_low": math.nan,
                    "ci_high": math.nan,
                    "v2x_regime": float(reg_val),
                    "date_imputed": False,
                    "se_kind": "derived_mad_se",
                }
            )

    cov_summary = {
        "USA": {
            "all_house_congresses": f"{all_c_min}–{all_c_max} ({1789 + 2*(all_c_min-1)}–{1789 + 2*(all_c_max-1)})",
            "dem_rep_bipartisan_congresses": f"{min(kept_congresses)}–{max(kept_congresses)} (n={len(kept_congresses)}, 1857–{1789 + 2*(max(kept_congresses)-1)})",
        },
        "GBR": {"dem_rep_bipartisan_congresses": "N/A (fuente exclusiva EE. UU.)"},
        "ESP": {"dem_rep_bipartisan_congresses": "N/A (fuente exclusiva EE. UU.)"},
        "COL": {"dem_rep_bipartisan_congresses": "N/A (fuente exclusiva EE. UU.)"},
    }
    return rows_long, cov_summary


def build_pilot_staging(project_root: Path) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    raw_root = project_root / "data" / "raw"
    staging_dir = project_root / "data" / "staging"
    staging_dir.mkdir(parents=True, exist_ok=True)

    vdem_rows, regime_lookup, vdem_meta = extract_vdem_and_regime_lookup(raw_root)
    vparty_rows, vparty_cov = extract_vparty_elections(raw_root, regime_lookup)
    parlgov_rows, parlgov_cov = extract_parlgov_elections(raw_root, regime_lookup)
    voteview_rows, voteview_cov = extract_voteview_house(raw_root, regime_lookup)

    all_rows = vdem_rows + vparty_rows + parlgov_rows + voteview_rows
    df_long = pd.DataFrame(all_rows)
    # Deduplicar posibles colisiones exactas de fecha en el mismo año (ej. dos elecciones el mismo día no existen;
    # si hubiera dos elecciones en el mismo año con fechas distintas, t_years ya es distinto y se conservan ambas)
    df_long = df_long.sort_values(["tensor_family", "country_iso3", "t_years", "variable"]).reset_index(drop=True)

    parquet_path = staging_dir / "pilot_long.parquet"
    df_long.to_parquet(parquet_path, index=False)

    staging_manifest = {
        "manifest_version": "pilot_staging_v0.1",
        "parquet_relpath": parquet_path.relative_to(project_root).as_posix(),
        "parquet_bytes": parquet_path.stat().st_size,
        "parquet_sha256": compute_sha256(parquet_path),
        "total_rows": int(len(df_long)),
        "vdem_release": vdem_meta["vdem_datarelease"],
        "coverage": {
            "VDEM_ANNUAL": vdem_meta["coverage_by_country"],
            "VPARTY_ELECTION": vparty_cov,
            "PARLGOV_ELECTION": parlgov_cov,
            "VOTEVIEW_HOUSE": voteview_cov,
        },
    }
    (staging_dir / "pilot_staging_manifest.json").write_text(
        json.dumps(staging_manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return df_long, staging_manifest
