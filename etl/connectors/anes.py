"""Conector ANES Time Series Cumulative Data File (CDF 1948–2024): familias F10 y F10b (Oleada v1.2b)."""

from __future__ import annotations

from datetime import datetime, timezone
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from etl.core.io import compute_sha256, find_manual_files
from etl.core.timeaxis import parse_date_to_timeaxis

ANES_USECOLS: Tuple[str, ...] = (
    "VCF0004",
    "VCF0009x",
    "VCF0009z",
    "VCF0218",
    "VCF0224",
    "VCF0301",
    "VCF0305",
    "VCF0314",
    "VCF0315",
    "VCF0316",
    "VCF0318",
    "VCF0319",
    "VCF0320",
    "VCF0322",
    "VCF0803",
)

MIN_RESPONDENTS_PER_WAVE: int = 200


def discover_anes_cdf_csv(project_root: Path) -> Optional[Path]:
    manual_dir = project_root / "data" / "raw" / "manual"
    matches = [
        p
        for p in find_manual_files(manual_dir, "*anes*cdf*.csv")
        if p.suffix.lower() == ".csv"
    ]
    return sorted(matches)[-1] if matches else None


def probe_anes_cdf(project_root: Path) -> List[Dict[str, Any]]:
    """Registra `anes_cdf` en `gate1_raw_manifest.json` desde `data/raw/manual/`."""
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    csv_path = discover_anes_cdf_csv(project_root)
    url = "https://electionstudies.org/data-center/anes-time-series-cumulative-data-file/"
    title = "ANES Time Series Cumulative Data File (1948–2024)"

    if csv_path is not None and csv_path.exists():
        return [
            {
                "source_id": "anes_cdf",
                "group_id": "anes",
                "title": title,
                "access_mode": "manual",
                "status": "ingested_manual",
                "http_status": None,
                "url": url,
                "local_relpath": csv_path.relative_to(project_root).as_posix(),
                "bytes": csv_path.stat().st_size,
                "sha256": compute_sha256(csv_path),
                "checked_at_utc": now_iso,
                "cache_reused": True,
                "note": f"ANES CDF depositado manualmente ({csv_path.name}) verificado con SHA-256.",
            }
        ]
    return [
        {
            "source_id": "anes_cdf",
            "group_id": "anes",
            "title": title,
            "access_mode": "manual",
            "status": "blocked_manual_required",
            "http_status": None,
            "url": url,
            "local_relpath": None,
            "bytes": 0,
            "sha256": None,
            "checked_at_utc": now_iso,
            "cache_reused": False,
            "note": "Descarga sujeta a registro académico en electionstudies.org; depositar CSV en data/raw/manual/.",
        }
    ]


def _weighted_mean_se_kish(x: np.ndarray, w: np.ndarray) -> Tuple[float, float, float]:
    """Media ponderada y error estándar muestral con tamaño efectivo `n_eff` de Kish."""
    w_sum = float(np.sum(w))
    w_sq_sum = float(np.sum(w * w))
    if w_sum <= 0.0 or w_sq_sum <= 0.0:
        return math.nan, math.nan, 0.0
    mean_val = float(np.sum(w * x) / w_sum)
    n_eff = (w_sum * w_sum) / w_sq_sum
    var_val = float(np.sum(w * ((x - mean_val) ** 2)) / w_sum)
    sd_val = math.sqrt(max(var_val, 0.0))
    se_val = sd_val / math.sqrt(max(n_eff, 1.0))
    return mean_val, se_val, n_eff


def _weighted_abs_corr_se_kish(x: np.ndarray, y: np.ndarray, w: np.ndarray) -> Tuple[float, float, float]:
    """Correlación absoluta ponderada `|corr_w(x, y)|` y error estándar delta con `n_eff` de Kish."""
    w_sum = float(np.sum(w))
    w_sq_sum = float(np.sum(w * w))
    if w_sum <= 0.0 or w_sq_sum <= 0.0:
        return math.nan, math.nan, 0.0
    n_eff = (w_sum * w_sum) / w_sq_sum
    mx = float(np.sum(w * x) / w_sum)
    my = float(np.sum(w * y) / w_sum)
    dx = x - mx
    dy = y - my
    vx = float(np.sum(w * dx * dx) / w_sum)
    vy = float(np.sum(w * dy * dy) / w_sum)
    if vx <= 1e-15 or vy <= 1e-15:
        return 0.0, 0.0, n_eff
    cov = float(np.sum(w * dx * dy) / w_sum)
    r_abs = min(1.0, abs(cov / math.sqrt(vx * vy)))
    se_r = (1.0 - r_abs * r_abs) / math.sqrt(max(n_eff - 3.0, 1.0))
    return float(r_abs), float(max(se_r, 1e-6)), n_eff


def extract_anes_cdf_long(
    project_root: Path,
    countries: Optional[Sequence[str]] = None,
    *,
    min_respondents: int = MIN_RESPONDENTS_PER_WAVE,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Extrae sin interpolar desde `anes_timeseries_cdf_csv_*.csv`:
      1. `F10` (`USA_ANES_AFFECT_BIENNIAL`, `1978–2024`, 18 olas):
         - `affective_polarization_in_minus_out` (termómetro propio - ajeno, excluyendo independientes puros `VCF0301==4`).
         - `mean_lr_selfplacement` (`VCF0803 - 4.0` en `[-3, +3]`).
         - `ideological_sorting` (`|corr_w(VCF0301, VCF0803)|` en `[0, 1]`).
      2. `F10b` (`USA_ANES_PARTY_AFFECT_LIKES`, `1952–2004`, 20 olas; 17 olas `<= 1995` `PANEL`):
         - `net_party_affect_dem_minus_rep` (`VCF0322` en `[-10, +10]`).
         - `affective_polarization_likes` (afecto propio - ajeno sobre likes/dislikes en `[-10, +10]`).
         - `partisan_strength_mean` (`VCF0305 - 1.0` en `[0, 3]`).
    """
    if countries is not None and "USA" not in set(countries):
        return pd.DataFrame(), {"present": False}

    csv_path = discover_anes_cdf_csv(project_root)
    if csv_path is None or not csv_path.exists():
        return pd.DataFrame(), {"present": False}

    df = pd.read_csv(csv_path, usecols=list(ANES_USECOLS), low_memory=False).apply(
        pd.to_numeric, errors="coerce"
    )
    df = df[df["VCF0004"].notna() & df["VCF0004"].between(1948, 2100)].copy()
    df["year_int"] = df["VCF0004"].astype(int)

    # Verificación empírica de semántica de VCF0322 por PID7 y contra componentes VCF0314..0319 (Q2=A: estrictamente <= 1995)
    df_le1995 = df[df["year_int"] <= 1995]
    valid_sem = df_le1995[
        df_le1995["VCF0322"].between(-10.0, 10.0) & df_le1995["VCF0301"].isin([1, 2, 3, 4, 5, 6, 7])
    ]
    pid7_means: Dict[str, float] = {}
    for pid_val in range(1, 8):
        sub_p = valid_sem[valid_sem["VCF0301"] == pid_val]["VCF0322"]
        if len(sub_p) > 0:
            pid7_means[str(pid_val)] = round(float(sub_p.mean()), 4)

    valid_comp = df_le1995[
        df_le1995["VCF0322"].between(-10.0, 10.0)
        & df_le1995["VCF0314"].between(0.0, 5.0)
        & df_le1995["VCF0315"].between(0.0, 5.0)
        & df_le1995["VCF0318"].between(0.0, 5.0)
        & df_le1995["VCF0319"].between(0.0, 5.0)
    ]
    if len(valid_comp) > 0:
        reconstructed = (valid_comp["VCF0314"] - valid_comp["VCF0315"]) - (
            valid_comp["VCF0318"] - valid_comp["VCF0319"]
        )
        max_comp_diff = float(np.max(np.abs(valid_comp["VCF0322"].to_numpy() - reconstructed.to_numpy())))
    else:
        max_comp_diff = math.nan

    rows: List[Dict[str, Any]] = []
    weight_var_by_wave: Dict[str, str] = {}
    f10_waves_emitted: List[int] = []
    f10b_waves_emitted: List[int] = []
    f10_min_n_resp_by_wave: Dict[str, int] = {}
    f10b_min_n_resp_by_wave: Dict[str, int] = {}
    f10_le1995_records: List[Dict[str, Any]] = []
    f10b_le1995_records: List[Dict[str, Any]] = []

    for yr_val, grp in df.groupby("year_int", sort=True):
        yr_i = int(yr_val)
        wx = grp["VCF0009x"].to_numpy(dtype=np.float64)
        wz = grp["VCF0009z"].to_numpy(dtype=np.float64)
        wx_valid_share = float(np.mean(np.isfinite(wx) & (wx > 0.0))) if len(wx) > 0 else 0.0
        if wx_valid_share >= 0.90:
            w_col = "VCF0009x"
            w_base = wx
        else:
            w_col = "VCF0009z"
            w_base = wz
        weight_var_by_wave[str(yr_i)] = w_col
        w_ok = np.isfinite(w_base) & (w_base > 0.0)

        t_yr, yr_ref, _ = parse_date_to_timeaxis(f"{yr_i:04d}-10-15")

        pid7 = grp["VCF0301"].to_numpy(dtype=np.float64)
        is_dem = np.isin(pid7, [1.0, 2.0, 3.0])
        is_rep = np.isin(pid7, [5.0, 6.0, 7.0])
        is_part = is_dem | is_rep

        # --- Familia F10: USA_ANES_AFFECT_BIENNIAL ---
        th_dem = grp["VCF0218"].to_numpy(dtype=np.float64)
        th_rep = grp["VCF0224"].to_numpy(dtype=np.float64)
        lr7 = grp["VCF0803"].to_numpy(dtype=np.float64)

        m_f10_aff = w_ok & is_part & np.isfinite(th_dem) & (th_dem >= 0.0) & (th_dem <= 97.0) & np.isfinite(th_rep) & (th_rep >= 0.0) & (th_rep <= 97.0)
        m_f10_lr = w_ok & np.isfinite(lr7) & (lr7 >= 1.0) & (lr7 <= 7.0)
        m_f10_sort = m_f10_lr & np.isfinite(pid7) & (pid7 >= 1.0) & (pid7 <= 7.0)

        n_aff = int(np.sum(m_f10_aff))
        n_lr = int(np.sum(m_f10_lr))
        n_sort = int(np.sum(m_f10_sort))

        if min(n_aff, n_lr, n_sort) >= min_respondents:
            in_minus_out_th = np.where(is_dem[m_f10_aff], th_dem[m_f10_aff] - th_rep[m_f10_aff], th_rep[m_f10_aff] - th_dem[m_f10_aff])
            aff_val, aff_se, _ = _weighted_mean_se_kish(in_minus_out_th, w_base[m_f10_aff])
            lr_val, lr_se, _ = _weighted_mean_se_kish(lr7[m_f10_lr] - 4.0, w_base[m_f10_lr])
            sort_val, sort_se, _ = _weighted_abs_corr_se_kish(pid7[m_f10_sort], lr7[m_f10_sort], w_base[m_f10_sort])

            f10_waves_emitted.append(yr_i)
            f10_min_n_resp_by_wave[str(yr_i)] = int(min(n_aff, n_lr, n_sort))
            if yr_i <= 1995:
                f10_le1995_records.append(
                    {
                        "year": yr_i,
                        "t_years": float(t_yr),
                        "affective_polarization_in_minus_out": aff_val,
                        "mean_lr_selfplacement": lr_val,
                        "ideological_sorting": sort_val,
                    }
                )
            for v_name, v_val, v_se in (
                ("affective_polarization_in_minus_out", aff_val, aff_se),
                ("mean_lr_selfplacement", lr_val, lr_se),
                ("ideological_sorting", sort_val, sort_se),
            ):
                rows.append(
                    {
                        "country_iso3": "USA",
                        "tensor_family": "USA_ANES_AFFECT_BIENNIAL",
                        "source_id": "anes_cdf",
                        "clock": "biennial",
                        "variable": v_name,
                        "year_ref": int(yr_ref),
                        "t_years": float(t_yr),
                        "value": float(v_val),
                        "se": float(v_se),
                        "n_parties": 2,
                        "date_imputed": True,
                        "se_kind": "sampling_error",
                    }
                )

        # --- Familia F10b: USA_ANES_PARTY_AFFECT_LIKES ---
        net_likes = grp["VCF0322"].to_numpy(dtype=np.float64)
        p_str = grp["VCF0305"].to_numpy(dtype=np.float64)

        m_likes_net = w_ok & np.isfinite(net_likes) & (net_likes >= -10.0) & (net_likes <= 10.0)
        m_likes_pol = m_likes_net & is_part
        m_p_str = w_ok & np.isfinite(p_str) & np.isin(p_str, [1.0, 2.0, 3.0, 4.0])

        n_lnet = int(np.sum(m_likes_net))
        n_lpol = int(np.sum(m_likes_pol))
        n_pstr = int(np.sum(m_p_str))

        if min(n_lnet, n_lpol, n_pstr) >= min_respondents:
            lnet_val, lnet_se, _ = _weighted_mean_se_kish(net_likes[m_likes_net], w_base[m_likes_net])
            in_minus_out_likes = np.where(is_dem[m_likes_pol], net_likes[m_likes_pol], -net_likes[m_likes_pol])
            lpol_val, lpol_se, _ = _weighted_mean_se_kish(in_minus_out_likes, w_base[m_likes_pol])
            pstr_val, pstr_se, _ = _weighted_mean_se_kish(p_str[m_p_str] - 1.0, w_base[m_p_str])

            f10b_waves_emitted.append(yr_i)
            f10b_min_n_resp_by_wave[str(yr_i)] = int(min(n_lnet, n_lpol, n_pstr))
            if yr_i <= 1995:
                f10b_le1995_records.append(
                    {
                        "year": yr_i,
                        "t_years": float(t_yr),
                        "net_party_affect_dem_minus_rep": lnet_val,
                        "affective_polarization_likes": lpol_val,
                        "partisan_strength_mean": pstr_val,
                    }
                )
            for v_name, v_val, v_se in (
                ("net_party_affect_dem_minus_rep", lnet_val, lnet_se),
                ("affective_polarization_likes", lpol_val, lpol_se),
                ("partisan_strength_mean", pstr_val, pstr_se),
            ):
                rows.append(
                    {
                        "country_iso3": "USA",
                        "tensor_family": "USA_ANES_PARTY_AFFECT_LIKES",
                        "source_id": "anes_cdf",
                        "clock": "biennial",
                        "variable": v_name,
                        "year_ref": int(yr_ref),
                        "t_years": float(t_yr),
                        "value": float(v_val),
                        "se": float(v_se),
                        "n_parties": 2,
                        "date_imputed": True,
                        "se_kind": "sampling_error",
                    }
                )

    df_out = pd.DataFrame(rows)
    if not df_out.empty:
        df_out = df_out.sort_values(["tensor_family", "t_years", "variable"]).reset_index(drop=True)

    meta: Dict[str, Any] = {
        "present": True,
        "filename": csv_path.name,
        "min_respondents_rule": min_respondents,
        "weight_var_by_wave": weight_var_by_wave,
        "fallback_waves_vcf0009z": sorted(int(k) for k, v in weight_var_by_wave.items() if v != "VCF0009x"),
        "pid7_mean_vcf0322": pid7_means,
        "vcf0322_component_max_abs_diff": max_comp_diff,
        "f10_waves_total": len(f10_waves_emitted),
        "f10_waves_le1995": sum(1 for y in f10_waves_emitted if y <= 1995),
        "f10_years": f10_waves_emitted,
        "f10_min_n_resp_by_wave": f10_min_n_resp_by_wave,
        "f10b_waves_total": len(f10b_waves_emitted),
        "f10b_waves_le1995": sum(1 for y in f10b_waves_emitted if y <= 1995),
        "f10b_years": f10b_waves_emitted,
        "f10b_min_n_resp_by_wave": f10b_min_n_resp_by_wave,
        "f10_le1995_records": f10_le1995_records,
        "f10b_le1995_records": f10b_le1995_records,
    }
    return df_out, meta
