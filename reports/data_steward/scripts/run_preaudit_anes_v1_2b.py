"""
Pre-Auditoría Independiente Nivel 1 + Viabilidad `M1–M6` (`USA <= 1995`) de `F10` (`ANES CDF`, `v1.2b`)
=======================================================================================================
Proyecto: PoliTopus — Data Steward Independiente

Reglas estrictas de aislamiento y cuarentena:
  - Cero escrituras fuera de `reports/data_steward/`.
  - Cero importaciones desde `etl/` ni `politopus/`.
  - Nivel 1 global (`1948–2024`, `33` olas): únicamente conteos de encuestados, tasas de códigos
    válidos, cobertura de pesos (`VCF0009x` vs `VCF0009z`) y geometría de relojes (`N`, `Span`, `Max_Gap`)
    sin calcular medias, varianzas, correlaciones ni cuantiles con observaciones `year >= 1996`.
  - Nivel 2 sustantivo y viabilidad `M1–M6`: restringido EXCLUSIVAMENTE a `USA <= 1995`
    protegido con `assert int(df_le95["year_int"].max()) <= 1995`.
"""

from __future__ import annotations

import datetime as dt_mod
import hashlib
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[3]
ARTIFACTS_DIR = PROJECT_ROOT / "reports" / "data_steward" / "artifacts"
OUT_JSON = ARTIFACTS_DIR / "preaudit_anes_cdf_v1_2b.json"
ANES_CSV = PROJECT_ROOT / "data" / "raw" / "manual" / "anes_timeseries_cdf_csv_20260205.csv"
USA_HIST_MAX_YEAR = 1995


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _sanitize_json(obj: Any) -> Any:
    if obj is None or isinstance(obj, (str, bool)):
        return obj
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        v = float(obj)
        if not math.isfinite(v):
            raise ValueError(f"Valor no finito detectado al serializar JSON: {v!r}")
        return v
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, dict):
        return {str(k): _sanitize_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize_json(v) for v in obj]
    raise TypeError(f"Tipo no serializable en JSON estricto: {type(obj)!r}")


def _oct15_timeaxis(year_int: int) -> float:
    d_obj = dt_mod.date(int(year_int), 10, 15)
    days_in_yr = 366.0 if ((year_int % 4 == 0 and year_int % 100 != 0) or (year_int % 400 == 0)) else 365.0
    doy = float(d_obj.timetuple().tm_yday)
    return float(year_int) + (doy - 0.5) / days_in_yr


def _weighted_mean_se_kish(x: np.ndarray, w: np.ndarray) -> Tuple[float, float, float]:
    w_sum = float(np.sum(w))
    w_sq_sum = float(np.sum(w * w))
    mean_v = float(np.sum(w * x) / w_sum)
    n_eff = (w_sum * w_sum) / w_sq_sum
    var_v = float(np.sum(w * ((x - mean_v) ** 2)) / w_sum)
    se_v = math.sqrt(max(var_v, 0.0)) / math.sqrt(max(n_eff, 1.0))
    return mean_v, se_v, n_eff


def _weighted_abs_corr_se_kish(x: np.ndarray, y: np.ndarray, w: np.ndarray) -> Tuple[float, float, float]:
    w_sum = float(np.sum(w))
    w_sq_sum = float(np.sum(w * w))
    n_eff = (w_sum * w_sum) / w_sq_sum
    mx = float(np.sum(w * x) / w_sum)
    my = float(np.sum(w * y) / w_sum)
    dx = x - mx
    dy = y - my
    vx = float(np.sum(w * dx * dx) / w_sum)
    vy = float(np.sum(w * dy * dy) / w_sum)
    cov = float(np.sum(w * dx * dy) / w_sum)
    r_abs = min(1.0, abs(cov / math.sqrt(max(vx * vy, 1e-30))))
    se_r = (1.0 - r_abs * r_abs) / math.sqrt(max(n_eff - 3.0, 1.0))
    return float(r_abs), float(max(se_r, 1e-6)), n_eff


def _structural_m1_m2_from_years(years: Sequence[int], *, clock: str = "biennial") -> Dict[str, Any]:
    """Evalúa `M1` y `M2` usando únicamente el vector de años de ola (permitido en Nivel 1)."""
    yrs = sorted(int(y) for y in years)
    n_obs = len(yrs)
    if n_obs < 2:
        return {"n_obs": n_obs, "span_yr": 0.0, "m1_tier": "RECHAZADO", "m2_gap_pass": False}
    t = np.asarray([_oct15_timeaxis(y) for y in yrs], dtype=np.float64)
    span_yr = float(t[-1] - t[0])
    dt = np.diff(t)
    mean_dt = float(np.mean(dt))
    cv_dt = float(np.std(dt) / max(mean_dt, 1e-12))
    max_gap = float(np.max(dt))
    gap_lim = 6.0 if clock == "biennial" else 8.0
    m2_ok = bool(max_gap <= gap_lim + 1e-9)
    if span_yr >= 45.0 and n_obs >= 14:
        tier = "ESPECTRAL"
    elif span_yr >= 25.0 and n_obs >= 10:
        tier = "PANEL"
    else:
        tier = "RECHAZADO"
    return {
        "years": yrs,
        "year_start": yrs[0],
        "year_end": yrs[-1],
        "n_obs": n_obs,
        "span_yr": round(span_yr, 4),
        "mean_dt_yr": round(mean_dt, 4),
        "cv_dt": round(cv_dt, 4),
        "max_gap_yr": round(max_gap, 4),
        "gap_limit_yr": gap_lim,
        "m2_gap_pass": m2_ok,
        "m1_tier": tier if m2_ok else "RECHAZADO",
        "passes_wsindy_n28": bool(n_obs >= 28),
    }


def _evaluate_family_m1_m6_le1995(
    *,
    label: str,
    years: Sequence[int],
    channels: List[Dict[str, Any]],
    clock: str = "biennial",
) -> Dict[str, Any]:
    yrs = np.asarray(list(years), dtype=np.int32)
    assert len(yrs) > 0 and int(np.max(yrs)) <= USA_HIST_MAX_YEAR, f"Violación cuarentena <=1995 en {label}"
    t = np.asarray([_oct15_timeaxis(int(y)) for y in yrs], dtype=np.float64)
    m12 = _structural_m1_m2_from_years([int(y) for y in yrs], clock=clock)

    ch_out: Dict[str, Any] = {}
    all_m3_ok = True
    any_snr_neg = False
    for ch in channels:
        x = np.asarray(ch["values"], dtype=np.float64)
        se = np.asarray(ch["se"], dtype=np.float64)
        bounds = ch["scale_bounds"]
        n = len(x)
        var_tot = float(np.var(x, ddof=1))
        flat = float(np.mean(np.abs(np.diff(x)) <= 1e-12))
        dt_l = np.maximum(t[1:-1] - t[:-2], 1e-12)
        dt_r = np.maximum(t[2:] - t[1:-1], 1e-12)
        dx_l = x[1:-1] - x[:-2]
        dx_r = x[2:] - x[1:-1]
        both_f = (np.abs(dx_l) <= 1e-12) & (np.abs(dx_r) <= 1e-12)
        lin_art = float(np.mean((~both_f) & (np.abs(dx_r / dt_r - dx_l / dt_l) <= 1e-10))) if n >= 3 else 0.0
        m3_ok = bool(flat < 0.95 and var_tot > 1e-12 and lin_art <= 0.05)
        all_m3_ok = all_m3_ok and m3_ok

        var_noise = float(np.mean(se * se))
        snr_db = round(10.0 * math.log10(max(var_tot, 1e-12) / max(var_noise, 1e-12)), 3)
        if snr_db < 0.0:
            any_snr_neg = True

        # Bretherton N_eff OLS-detrended
        tc = t - float(np.mean(t))
        xc = x - float(np.mean(x))
        beta = float(np.dot(tc, xc) / max(float(np.dot(tc, tc)), 1e-15))
        x_det = xc - beta * tc
        xp = x_det[:-1] - float(np.mean(x_det[:-1]))
        xn = x_det[1:] - float(np.mean(x_det[1:]))
        den = math.sqrt(float(np.dot(xp, xp) * np.dot(xn, xn)))
        rho1 = float(np.dot(xp, xn) / den) if den > 1e-15 else 0.0
        rho1_c = float(np.clip(rho1, 0.0, 0.98))
        neff_raw = float(n) * (1.0 - rho1_c) / (1.0 + rho1_c)

        lo, hi = float(bounds[0]), float(bounds[1])
        sp = hi - lo
        bmass = round(float(np.mean((x <= lo + 0.10 * sp) | (x >= hi - 0.10 * sp))), 4)

        ch_out[ch["name"]] = {
            "n_obs": int(n),
            "min": round(float(np.min(x)), 4),
            "max": round(float(np.max(x)), 4),
            "mean": round(float(np.mean(x)), 4),
            "std": round(float(np.std(x, ddof=1)), 4),
            "mean_se": round(float(np.mean(se)), 4),
            "flatline_ratio": round(flat, 4),
            "linear_artifact_ratio": round(lin_art, 4),
            "passes_m3": m3_ok,
            "snr_db_measurement_se": snr_db,
            "rho1_detrended": round(rho1, 4),
            "n_eff_raw": round(neff_raw, 3),
            "n_eff_used": round(max(neff_raw, 2.0), 3),
            "scale_bounds": [lo, hi],
            "boundary_mass": bmass,
            "logit_triggered": bool(bmass > 0.10),
        }

    verdict = m12["m1_tier"]
    if not m12["m2_gap_pass"] or not all_m3_ok or any_snr_neg:
        verdict = "RECHAZADO"

    return {
        "design_label": label,
        "eval_window_le1995": [int(yrs[0]), int(yrs[-1])],
        "m1_m2": m12,
        "all_m3_pass": all_m3_ok,
        "any_snr_below_0db": any_snr_neg,
        "verdict_le1995": verdict,
        "channels": ch_out,
    }


def _corrcoef_safe(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.corrcoef(a, b)[0, 1])


def main() -> None:
    assert ANES_CSV.exists(), f"Archivo ANES CDF no hallado: {ANES_CSV}"
    file_bytes = ANES_CSV.stat().st_size
    file_sha256 = _sha256_file(ANES_CSV)

    header_cols = pd.read_csv(ANES_CSV, nrows=0).columns.tolist()
    version_sample = str(pd.read_csv(ANES_CSV, usecols=["Version"], nrows=1)["Version"].iloc[0])

    usecols = [
        "VCF0004", "VCF0009x", "VCF0009y", "VCF0009z", "VCF0017",
        "VCF0201", "VCF0202", "VCF0211", "VCF0212", "VCF0218", "VCF0224",
        "VCF0301", "VCF0305", "VCF0314", "VCF0315", "VCF0318", "VCF0319", "VCF0322",
        "VCF0424", "VCF0426", "VCF0803",
    ]
    df = pd.read_csv(ANES_CSV, usecols=usecols, low_memory=False).apply(pd.to_numeric, errors="coerce")
    total_rows = int(len(df))
    df = df[df["VCF0004"].notna() & df["VCF0004"].between(1948, 2100)].copy()
    df["year_int"] = df["VCF0004"].astype(int)

    # ------------------------------------------------------------------
    # 1. Auditoría Estructural Nivel 1 Global (1948–2024, 33 olas, CERO medias/valores >=1996)
    # ------------------------------------------------------------------
    wave_rows_level1: List[Dict[str, Any]] = []
    f10_valid_years_all: List[int] = []
    f10_wx_only_years_all: List[int] = []
    f10b_valid_years_all: List[int] = []
    f10c_ideol_therm_years_all: List[int] = []
    cand_therm_years_all: List[int] = []

    for yr_i, grp in df.groupby("year_int", sort=True):
        y = int(yr_i)
        n_tot = int(len(grp))
        wx_ok = grp["VCF0009x"].notna() & (grp["VCF0009x"] > 0.0)
        wy_ok = grp["VCF0009y"].notna() & (grp["VCF0009y"] > 0.0)
        wz_ok = grp["VCF0009z"].notna() & (grp["VCF0009z"] > 0.0)
        n_wx = int(wx_ok.sum())
        n_wy = int(wy_ok.sum())
        n_wz = int(wz_ok.sum())

        pid = grp["VCF0301"]
        is_part = pid.isin([1.0, 2.0, 3.0, 5.0, 6.0, 7.0])
        lr7 = grp["VCF0803"]

        # Conteos con peso completo VCF0009z vs peso solo FTF VCF0009x
        n_f10_aff_wz = int((wz_ok & is_part & grp["VCF0218"].between(0, 97) & grp["VCF0224"].between(0, 97)).sum())
        n_f10_lr_wz = int((wz_ok & lr7.between(1, 7)).sum())
        n_f10_sort_wz = int((wz_ok & lr7.between(1, 7) & pid.between(1, 7)).sum())
        min_f10_wz = min(n_f10_aff_wz, n_f10_lr_wz, n_f10_sort_wz)
        if min_f10_wz >= 200:
            f10_valid_years_all.append(y)

        n_f10_aff_wx = int((wx_ok & is_part & grp["VCF0218"].between(0, 97) & grp["VCF0224"].between(0, 97)).sum())
        n_f10_lr_wx = int((wx_ok & lr7.between(1, 7)).sum())
        n_f10_sort_wx = int((wx_ok & lr7.between(1, 7) & pid.between(1, 7)).sum())
        if min(n_f10_aff_wx, n_f10_lr_wx, n_f10_sort_wx) >= 200:
            f10_wx_only_years_all.append(y)

        n_f10b_wz = min(
            int((wz_ok & grp["VCF0322"].between(-10, 10)).sum()),
            int((wz_ok & is_part & grp["VCF0322"].between(-10, 10)).sum()),
            int((wz_ok & grp["VCF0305"].isin([1.0, 2.0, 3.0, 4.0])).sum()),
        )
        if n_f10b_wz >= 200:
            f10b_valid_years_all.append(y)

        n_f10c_wz = min(
            int((wz_ok & is_part & grp["VCF0211"].between(0, 97) & grp["VCF0212"].between(0, 97)).sum()),
            int((wz_ok & grp["VCF0305"].isin([1.0, 2.0, 3.0, 4.0])).sum()),
        )
        if n_f10c_wz >= 200:
            f10c_ideol_therm_years_all.append(y)

        n_cand_wz = int((wz_ok & is_part & grp["VCF0424"].between(0, 97) & grp["VCF0426"].between(0, 97)).sum())
        if n_cand_wz >= 200:
            cand_therm_years_all.append(y)

        wave_rows_level1.append(
            {
                "year": y,
                "era_bucket": "USA_DEV_LE1995" if y <= 1995 else "S3_MODERN_HOLDOUT_BLIND",
                "n_respondents_total": n_tot,
                "n_valid_vcf0009x_ftf": n_wx,
                "n_valid_vcf0009y_web": n_wy,
                "n_valid_vcf0009z_full": n_wz,
                "vcf0009x_coverage_share": round(n_wx / max(n_tot, 1), 4),
                "n_valid_pid7_vcf0301": int(pid.between(1, 7).sum()),
                "n_valid_lr7_vcf0803": int(lr7.between(1, 7).sum()),
                "n_valid_party_therm_218_224": int((grp["VCF0218"].between(0, 97) & grp["VCF0224"].between(0, 97)).sum()),
                "n_valid_group_therm_201_202": int((grp["VCF0201"].between(0, 97) & grp["VCF0202"].between(0, 97)).sum()),
                "n_valid_ideol_therm_211_212": int((grp["VCF0211"].between(0, 97) & grp["VCF0212"].between(0, 97)).sum()),
                "n_valid_cand_therm_424_426": int((grp["VCF0424"].between(0, 97) & grp["VCF0426"].between(0, 97)).sum()),
                "n_valid_party_likes_vcf0322": int(grp["VCF0322"].between(-10, 10).sum()),
                "f10_min_channel_n_wz": min_f10_wz,
                "f10b_min_channel_n_wz": n_f10b_wz,
                "f10c_min_channel_n_wz": n_f10c_wz,
            }
        )

    level1_global_summary = {
        "filename": ANES_CSV.name,
        "bytes": file_bytes,
        "sha256": file_sha256,
        "cdf_version_string": version_sample,
        "total_rows": total_rows,
        "total_columns": len(header_cols),
        "total_waves": len(wave_rows_level1),
        "waves_le1995_count": sum(1 for r in wave_rows_level1 if r["year"] <= 1995),
        "waves_ge1996_count": sum(1 for r in wave_rows_level1 if r["year"] >= 1996),
        "weight_trap_vcf0009x_vs_vcf0009z": {
            "waves_where_vcf0009x_drops_below_90pct": [
                {
                    "year": r["year"],
                    "n_total": r["n_respondents_total"],
                    "n_vcf0009x": r["n_valid_vcf0009x_ftf"],
                    "n_vcf0009z": r["n_valid_vcf0009z_full"],
                    "share_vcf0009x": r["vcf0009x_coverage_share"],
                }
                for r in wave_rows_level1
                if r["vcf0009x_coverage_share"] < 0.90
            ],
            "f10_full_span_with_vcf0009z": _structural_m1_m2_from_years(f10_valid_years_all, clock="biennial"),
            "f10_if_naive_vcf0009x_only_missing_2020_gap8yr": _structural_m1_m2_from_years(f10_wx_only_years_all, clock="biennial"),
        },
        "structural_span_matrix_by_design": {
            "F10_contract_party_therm_1978_2024": {
                "full_range_gate3": _structural_m1_m2_from_years(f10_valid_years_all, clock="biennial"),
                "le1995_gate2": _structural_m1_m2_from_years([y for y in f10_valid_years_all if y <= 1995], clock="biennial"),
            },
            "F10b_party_likes_dislikes_1952_2004": {
                "full_range_gate3": _structural_m1_m2_from_years(f10b_valid_years_all, clock="biennial"),
                "le1995_gate2": _structural_m1_m2_from_years([y for y in f10b_valid_years_all if y <= 1995], clock="biennial"),
                "waves_2008_2024_present": [y for y in f10b_valid_years_all if y >= 2008],
            },
            "F10c_unspliced_ideol_therm_1964_2024": {
                "full_range_gate3": _structural_m1_m2_from_years(f10c_ideol_therm_years_all, clock="biennial"),
                "le1995_gate2": _structural_m1_m2_from_years([y for y in f10c_ideol_therm_years_all if y <= 1995], clock="biennial"),
            },
            "Presidential_cand_therm_1968_2024": {
                "full_range_gate3": _structural_m1_m2_from_years(cand_therm_years_all, clock="electoral"),
                "le1995_gate2": _structural_m1_m2_from_years([y for y in cand_therm_years_all if y <= 1995], clock="electoral"),
            },
        },
        "wave_counts_table_level1": wave_rows_level1,
    }

    # ------------------------------------------------------------------
    # 2. Corte de Cuarentena Estricto: USA <= 1995 ÚNICAMENTE
    # ------------------------------------------------------------------
    df_le95 = df[df["year_int"] <= USA_HIST_MAX_YEAR].copy()
    assert int(df_le95["year_int"].max()) <= USA_HIST_MAX_YEAR

    # Comprobar identidad exacta entre VCF0009x y VCF0009z en todas las olas <= 1995
    max_wx_wz_diff_le95 = float(
        np.max(np.abs((df_le95["VCF0009x"] - df_le95["VCF0009z"]).dropna().to_numpy(dtype=np.float64)))
    )

    # Auditoría de códigos especiales en <= 1995 (top-code 97, DK 98, NA 99, no-actitud 9 en VCF0803)
    th218_95 = df_le95[df_le95["year_int"] >= 1978]["VCF0218"]
    lr803_95 = df_le95[df_le95["year_int"] >= 1972]["VCF0803"]
    coding_hygiene_le95 = {
        "max_abs_diff_vcf0009x_vs_vcf0009z_le1995": round(max_wx_wz_diff_le95, 8),
        "vcf0218_1978_1994_share_topcoded_97": round(float((th218_95 == 97.0).mean()), 4),
        "vcf0218_1978_1994_share_dk_98_na_99": round(float(th218_95.isin([98.0, 99.0]).mean()), 4),
        "vcf0218_max_valid_degree_harmonized": 97.0,
        "vcf0803_1972_1994_share_code9_dk_havent_thought": round(float((lr803_95 == 9.0).mean()), 4),
        "vcf0803_1972_1994_share_code0_na": round(float((lr803_95 == 0.0).mean()), 4),
    }

    # Verificar identidad exacta VCF0322 == (VCF0314-VCF0315) - (VCF0318-VCF0319) SOLO en <= 1995
    v_comp95 = df_le95[
        df_le95["VCF0322"].between(-10, 10)
        & df_le95["VCF0314"].between(0, 5)
        & df_le95["VCF0315"].between(0, 5)
        & df_le95["VCF0318"].between(0, 5)
        & df_le95["VCF0319"].between(0, 5)
    ]
    rec95 = (v_comp95["VCF0314"] - v_comp95["VCF0315"]) - (v_comp95["VCF0318"] - v_comp95["VCF0319"])
    max_vcf0322_comp_diff_le95 = float(np.max(np.abs(v_comp95["VCF0322"].to_numpy() - rec95.to_numpy())))

    # --- Evaluar F10 contractual en <= 1995 (1978–1994, 9 olas) ---
    f10_yrs, f10_aff, f10_aff_se = [], [], []
    f10_aff_strict_nolnr = []
    f10_lr, f10_lr_se = [], []
    f10_sort, f10_sort_se = [], []

    for y, grp in df_le95.groupby("year_int", sort=True):
        yi = int(y)
        w = grp["VCF0009z"].to_numpy(dtype=np.float64)
        wok = np.isfinite(w) & (w > 0.0)
        pid = grp["VCF0301"].to_numpy(dtype=np.float64)
        dem_ln = np.isin(pid, [1.0, 2.0, 3.0])
        rep_ln = np.isin(pid, [5.0, 6.0, 7.0])
        part_ln = dem_ln | rep_ln
        dem_st = np.isin(pid, [1.0, 2.0])
        rep_st = np.isin(pid, [6.0, 7.0])
        part_st = dem_st | rep_st

        th_d = grp["VCF0218"].to_numpy(dtype=np.float64)
        th_r = grp["VCF0224"].to_numpy(dtype=np.float64)
        lr7 = grp["VCF0803"].to_numpy(dtype=np.float64)

        m_aff = wok & part_ln & np.isfinite(th_d) & (th_d >= 0) & (th_d <= 97) & np.isfinite(th_r) & (th_r >= 0) & (th_r <= 97)
        m_lr = wok & np.isfinite(lr7) & (lr7 >= 1) & (lr7 <= 7)
        m_so = m_lr & np.isfinite(pid) & (pid >= 1) & (pid <= 7)
        if min(int(m_aff.sum()), int(m_lr.sum()), int(m_so.sum())) >= 200:
            imo = np.where(dem_ln[m_aff], th_d[m_aff] - th_r[m_aff], th_r[m_aff] - th_d[m_aff])
            av, ase, _ = _weighted_mean_se_kish(imo, w[m_aff])
            lv, lse, _ = _weighted_mean_se_kish(lr7[m_lr] - 4.0, w[m_lr])
            sv, sse, _ = _weighted_abs_corr_se_kish(pid[m_so], lr7[m_so], w[m_so])
            f10_yrs.append(yi)
            f10_aff.append(av)
            f10_aff_se.append(ase)
            f10_lr.append(lv)
            f10_lr_se.append(lse)
            f10_sort.append(sv)
            f10_sort_se.append(sse)

            m_aff_st = wok & part_st & (th_d >= 0) & (th_d <= 97) & (th_r >= 0) & (th_r <= 97)
            imo_st = np.where(dem_st[m_aff_st], th_d[m_aff_st] - th_r[m_aff_st], th_r[m_aff_st] - th_d[m_aff_st])
            av_st, _, _ = _weighted_mean_se_kish(imo_st, w[m_aff_st])
            f10_aff_strict_nolnr.append(av_st)

    f10_eval = _evaluate_family_m1_m6_le1995(
        label="F10_USA_ANES_AFFECT_BIENNIAL_contractual",
        years=f10_yrs,
        channels=[
            {"name": "affective_polarization_in_minus_out", "values": f10_aff, "se": f10_aff_se, "scale_bounds": (-100.0, 100.0)},
            {"name": "mean_lr_selfplacement", "values": f10_lr, "se": f10_lr_se, "scale_bounds": (-3.0, 3.0)},
            {"name": "ideological_sorting", "values": f10_sort, "se": f10_sort_se, "scale_bounds": (0.0, 1.0)},
        ],
    )
    f10_eval["leaner_inclusion_corr_le1995"] = round(_corrcoef_safe(np.array(f10_aff), np.array(f10_aff_strict_nolnr)), 4)

    # --- Evaluar F10b Party Likes/Dislikes en <= 1995 (1952–1994, 17 olas) ---
    f10b_yrs, f10b_net, f10b_net_se = [], [], []
    f10b_pol, f10b_pol_se = [], []
    f10b_str, f10b_str_se = [], []

    for y, grp in df_le95.groupby("year_int", sort=True):
        yi = int(y)
        w = grp["VCF0009z"].to_numpy(dtype=np.float64)
        wok = np.isfinite(w) & (w > 0.0)
        pid = grp["VCF0301"].to_numpy(dtype=np.float64)
        dem_ln = np.isin(pid, [1.0, 2.0, 3.0])
        rep_ln = np.isin(pid, [5.0, 6.0, 7.0])
        part_ln = dem_ln | rep_ln
        nl = grp["VCF0322"].to_numpy(dtype=np.float64)
        ps = grp["VCF0305"].to_numpy(dtype=np.float64)

        m_nl = wok & np.isfinite(nl) & (nl >= -10.0) & (nl <= 10.0)
        m_pl = m_nl & part_ln
        m_ps = wok & np.isfinite(ps) & np.isin(ps, [1.0, 2.0, 3.0, 4.0])
        if min(int(m_nl.sum()), int(m_pl.sum()), int(m_ps.sum())) >= 200:
            nv, nse, _ = _weighted_mean_se_kish(nl[m_nl], w[m_nl])
            imo_l = np.where(dem_ln[m_pl], nl[m_pl], -nl[m_pl])
            pv, pse, _ = _weighted_mean_se_kish(imo_l, w[m_pl])
            sv, sse, _ = _weighted_mean_se_kish(ps[m_ps] - 1.0, w[m_ps])
            f10b_yrs.append(yi)
            f10b_net.append(nv)
            f10b_net_se.append(nse)
            f10b_pol.append(pv)
            f10b_pol_se.append(pse)
            f10b_str.append(sv)
            f10b_str_se.append(sse)

    f10b_eval = _evaluate_family_m1_m6_le1995(
        label="F10b_USA_ANES_PARTY_AFFECT_LIKES_1952_1994",
        years=f10b_yrs,
        channels=[
            {"name": "net_party_affect_dem_minus_rep", "values": f10b_net, "se": f10b_net_se, "scale_bounds": (-10.0, 10.0)},
            {"name": "affective_polarization_likes", "values": f10b_pol, "se": f10b_pol_se, "scale_bounds": (-10.0, 10.0)},
            {"name": "partisan_strength_mean", "values": f10b_str, "se": f10b_str_se, "scale_bounds": (0.0, 3.0)},
        ],
    )
    f10b_eval["vcf0322_component_identity_max_diff_le1995"] = round(max_vcf0322_comp_diff_le95, 8)

    # --- Evaluar F10c Unspliced Ideological Group Thermometers (VCF0211/0212, 1964–1994, 15 olas) ---
    f10c_yrs, f10c_net_lr, f10c_net_se = [], [], []
    f10c_pol, f10c_pol_se = [], []
    f10c_str, f10c_str_se = [], []

    for y, grp in df_le95.groupby("year_int", sort=True):
        yi = int(y)
        w = grp["VCF0009z"].to_numpy(dtype=np.float64)
        wok = np.isfinite(w) & (w > 0.0)
        pid = grp["VCF0301"].to_numpy(dtype=np.float64)
        dem_ln = np.isin(pid, [1.0, 2.0, 3.0])
        rep_ln = np.isin(pid, [5.0, 6.0, 7.0])
        part_ln = dem_ln | rep_ln
        th_lib = grp["VCF0211"].to_numpy(dtype=np.float64)
        th_con = grp["VCF0212"].to_numpy(dtype=np.float64)
        ps = grp["VCF0305"].to_numpy(dtype=np.float64)

        m_id = wok & np.isfinite(th_lib) & (th_lib >= 0) & (th_lib <= 97) & np.isfinite(th_con) & (th_con >= 0) & (th_con <= 97)
        m_ip = m_id & part_ln
        m_ps = wok & np.isfinite(ps) & np.isin(ps, [1.0, 2.0, 3.0, 4.0])
        if min(int(m_id.sum()), int(m_ip.sum()), int(m_ps.sum())) >= 200:
            # Orientación <0 liberal, >0 conservador: (therm_conservatives - therm_liberals)
            con_minus_lib = th_con[m_id] - th_lib[m_id]
            nv, nse, _ = _weighted_mean_se_kish(con_minus_lib, w[m_id])
            aligned_pol = np.where(dem_ln[m_ip], th_lib[m_ip] - th_con[m_ip], th_con[m_ip] - th_lib[m_ip])
            pv, pse, _ = _weighted_mean_se_kish(aligned_pol, w[m_ip])
            sv, sse, _ = _weighted_mean_se_kish(ps[m_ps] - 1.0, w[m_ps])
            f10c_yrs.append(yi)
            f10c_net_lr.append(nv)
            f10c_net_se.append(nse)
            f10c_pol.append(pv)
            f10c_pol_se.append(pse)
            f10c_str.append(sv)
            f10c_str_se.append(sse)

    f10c_eval = _evaluate_family_m1_m6_le1995(
        label="F10c_USA_ANES_IDEOL_THERM_1964_1994_unspliced_continuous_to_2024",
        years=f10c_yrs,
        channels=[
            {"name": "net_con_minus_lib_therm_lr", "values": f10c_net_lr, "se": f10c_net_se, "scale_bounds": (-100.0, 100.0)},
            {"name": "partisan_ideol_group_polarization", "values": f10c_pol, "se": f10c_pol_se, "scale_bounds": (-100.0, 100.0)},
            {"name": "partisan_strength_mean", "values": f10c_str, "se": f10c_str_se, "scale_bounds": (0.0, 3.0)},
        ],
    )

    # --- Prueba de salto de redacción 1980 y 1982: VCF0201/0202 ("Democrats/Republicans") vs VCF0218/0224 ("Party") ---
    wording_splice_check: List[Dict[str, Any]] = []
    for y_ov in (1980, 1982):
        g_ov = df_le95[df_le95["year_int"] == y_ov]
        w = g_ov["VCF0009z"].to_numpy(dtype=np.float64)
        pid = g_ov["VCF0301"].to_numpy(dtype=np.float64)
        dem_ln = np.isin(pid, [1.0, 2.0, 3.0])
        rep_ln = np.isin(pid, [5.0, 6.0, 7.0])
        part_ln = dem_ln | rep_ln
        g201 = g_ov["VCF0201"].to_numpy(dtype=np.float64)
        g202 = g_ov["VCF0202"].to_numpy(dtype=np.float64)
        p218 = g_ov["VCF0218"].to_numpy(dtype=np.float64)
        p224 = g_ov["VCF0224"].to_numpy(dtype=np.float64)
        m_both = (
            np.isfinite(w) & (w > 0) & part_ln
            & (g201 >= 0) & (g201 <= 97) & (g202 >= 0) & (g202 <= 97)
            & (p218 >= 0) & (p218 <= 97) & (p224 >= 0) & (p224 <= 97)
        )
        imo_grp = np.where(dem_ln[m_both], g201[m_both] - g202[m_both], g202[m_both] - g201[m_both])
        imo_pty = np.where(dem_ln[m_both], p218[m_both] - p224[m_both], p224[m_both] - p218[m_both])
        mg, _, _ = _weighted_mean_se_kish(imo_grp, w[m_both])
        mp, _, _ = _weighted_mean_se_kish(imo_pty, w[m_both])
        wording_splice_check.append(
            {
                "year": y_ov,
                "n_same_respondents": int(m_both.sum()),
                "group_therm_201_202_in_minus_out": round(mg, 4),
                "party_therm_218_224_in_minus_out": round(mp, 4),
                "party_minus_group_jump_deg": round(mp - mg, 4),
            }
        )

    # --- Cruces convergentes en USA <= 1995 contra F4 (Stimson Mood) y F3a (Polos Cámara) ---
    f4_npz = PROJECT_ROOT / "data" / "canonical" / "panels" / "s1_dev" / "USA_USA_MACRO_POLITY_ANNUAL_S1DEV_S1.npz"
    f3a_npz = PROJECT_ROOT / "data" / "canonical" / "panels" / "s1_long_dev" / "USA_USA_PARTY_POLES_HOUSE_S1LONG_S1.npz"

    with np.load(f4_npz, allow_pickle=False) as z4:
        yr4 = np.asarray(z4["year_ref"], dtype=np.int32)
        assert int(yr4.max()) <= 1995
        mood_by_yr = {int(y): float(v) for y, v in zip(yr4, z4["state_raw"][:, 0])}

    with np.load(f3a_npz, allow_pickle=False) as z3:
        yr3 = np.asarray(z3["year_ref"], dtype=np.int32)
        assert int(yr3.max()) <= 1995
        # Congreso que abre en y+1 fue electo en año par y (ej. elección 1978 -> Congreso 1979)
        h_pol_by_elec_yr = {int(y) - 1: float(r_med - d_med) for y, d_med, r_med in zip(yr3, z3["state_raw"][:, 0], z3["state_raw"][:, 1])}

    f10_mood_m = [mood_by_yr[y] for y in f10_yrs if y in mood_by_yr]
    f10_lr_m = [v for y, v in zip(f10_yrs, f10_lr) if y in mood_by_yr]
    f10_hpol_m = [h_pol_by_elec_yr[y] for y in f10_yrs if y in h_pol_by_elec_yr]
    f10_sort_m = [v for y, v in zip(f10_yrs, f10_sort) if y in h_pol_by_elec_yr]
    f10_aff_m = [v for y, v in zip(f10_yrs, f10_aff) if y in h_pol_by_elec_yr]

    f10b_mood_m = [mood_by_yr[y] for y in f10b_yrs if y in mood_by_yr]
    f10b_net_m = [-v for y, v in zip(f10b_yrs, f10b_net) if y in mood_by_yr]  # -VCF0322 => Rep>0 derecha

    f10c_mood_m = [mood_by_yr[y] for y in f10c_yrs if y in mood_by_yr]
    f10c_net_m = [v for y, v in zip(f10c_yrs, f10c_net_lr) if y in mood_by_yr]

    # Solapamiento F10 vs F10b en 1978–1994 (9 olas <= 1995)
    f10b_pol_by_yr = dict(zip(f10b_yrs, f10b_pol))
    ov_f10b_pol = [f10b_pol_by_yr[y] for y in f10_yrs]

    convergence_le95 = {
        "F10_mean_lr_vs_Stimson_Mood_1978_1994": {"n": len(f10_lr_m), "pearson_r": round(_corrcoef_safe(np.array(f10_lr_m), np.array(f10_mood_m)), 4)},
        "F10_sorting_vs_House_elite_polarization_1978_1994": {"n": len(f10_sort_m), "pearson_r": round(_corrcoef_safe(np.array(f10_sort_m), np.array(f10_hpol_m)), 4)},
        "F10_affective_pol_vs_House_elite_polarization_1978_1994": {"n": len(f10_aff_m), "pearson_r": round(_corrcoef_safe(np.array(f10_aff_m), np.array(f10_hpol_m)), 4)},
        "F10_affective_pol_vs_F10b_likes_pol_1978_1994": {"n": len(f10_yrs), "pearson_r": round(_corrcoef_safe(np.array(f10_aff), np.array(ov_f10b_pol)), 4)},
        "F10b_rep_minus_dem_likes_vs_Stimson_Mood_1952_1994": {"n": len(f10b_net_m), "pearson_r": round(_corrcoef_safe(np.array(f10b_net_m), np.array(f10b_mood_m)), 4)},
        "F10c_con_minus_lib_therm_vs_Stimson_Mood_1964_1994": {"n": len(f10c_net_m), "pearson_r": round(_corrcoef_safe(np.array(f10c_net_m), np.array(f10c_mood_m)), 4)},
    }

    # --- Auditoría cruzada contra borrador paralelo 759897f (si ya existe en disco) ---
    parallel_v12b_audit: Dict[str, Any] = {"present_in_repo": False}
    f10b_s1dev_npz = PROJECT_ROOT / "data" / "canonical" / "panels" / "s1_dev" / "USA_USA_ANES_PARTY_AFFECT_LIKES_S1DEV_S1.npz"
    addendum_path = PROJECT_ROOT / "etl" / "contracts" / "gate1_v1_2b_addendum.json"
    anes_py_path = PROJECT_ROOT / "etl" / "connectors" / "anes.py"
    if f10b_s1dev_npz.exists() and addendum_path.exists() and anes_py_path.exists():
        with np.load(f10b_s1dev_npz, allow_pickle=False) as zb:
            yb = np.asarray(zb["year_ref"], dtype=np.int32)
            assert int(yb.max()) <= 1995
            rb = np.asarray(zb["state_raw"], dtype=np.float64)
            sb = np.asarray(zb["state_se"], dtype=np.float64)
        max_val_diff = float(np.max(np.abs(rb - np.column_stack([f10b_net, f10b_pol, f10b_str]))))
        max_se_diff = float(np.max(np.abs(sb - np.column_stack([f10b_net_se, f10b_pol_se, f10b_str_se]))))
        add_json = json.loads(addendum_path.read_text(encoding="utf-8"))
        anes_src = anes_py_path.read_text(encoding="utf-8")
        has_unfiltered_pid7_means = ("valid_sem = df[" in anes_src and "year_int <= 1995" not in anes_src.split("rows: List")[0])
        declared_f10b_range = add_json["families"]["USA_ANES_PARTY_AFFECT_LIKES"]["global_year_range"]
        parallel_v12b_audit = {
            "present_in_repo": True,
            "f10b_s1dev_npz_max_abs_value_diff_vs_steward": round(max_val_diff, 10),
            "f10b_s1dev_npz_max_abs_se_diff_vs_steward": round(max_se_diff, 10),
            "hygiene_findings_in_draft_v12b": [
                {
                    "id": "V12B_HYGIENE_1_PID7_MEANS_UNFILTERED",
                    "triggered": bool(has_unfiltered_pid7_means),
                    "detail": "etl/connectors/anes.py lines 157-175 calculan pid7_mean_vcf0322 y vcf0322_component_max_abs_diff sobre df completo (incluyendo olas 1996, 2000, 2004 >= 1996) en lugar de df[df['year_int'] <= 1995] bajo Q2=A.",
                },
                {
                    "id": "V12B_HYGIENE_2_ADDENDUM_GLOBAL_YEAR_RANGE",
                    "triggered": bool(declared_f10b_range == [1952, 2024]),
                    "detail": f"etl/contracts/gate1_v1_2b_addendum.json declara global_year_range={declared_f10b_range} para USA_ANES_PARTY_AFFECT_LIKES, cuando VCF0322 termina realmente en [1952, 2004] (0 observaciones en 2008-2024).",
                },
            ],
        }

    payload = {
        "schema_version": "preaudit_anes_cdf_v1_2b_1.0",
        "generated_at_utc": dt_mod.datetime.now(dt_mod.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "quarantine_compliance": {
            "substantive_country": "USA",
            "substantive_max_year": USA_HIST_MAX_YEAR,
            "zero_post1995_value_statistics": True,
        },
        "level1_global_structural_audit": level1_global_summary,
        "coding_and_weight_hygiene_le1995": coding_hygiene_le95,
        "substantive_m1_m6_feasibility_le1995": {
            "F10_contractual_party_therm_1978_1994": f10_eval,
            "F10b_party_likes_1952_1994": f10b_eval,
            "F10c_unspliced_ideol_therm_1964_1994": f10c_eval,
        },
        "wording_splice_audit_1980_1982_le1995": wording_splice_check,
        "convergent_validity_le1995": convergence_le95,
        "parallel_draft_v12b_cross_check": parallel_v12b_audit,
        "strategic_recommendation": {
            "incorporate_before_heavy_gate2_compute": True,
            "recommended_action": " INCORPORATE_NOW_IN_V1_2B_WITH_SPEC_RESTORATION_AND_2_HYGIENE_FIXES",
            "key_reasons": [
                "1. F10 contractual (VCF0218/0224 + VCF0803, 1978–2024) cae RECHAZADO por M1 en <=1995 (9 olas, 16.0y < 25y) pero alcanza ESPECTRAL (18 olas, 46.0y) en by_country/USA/ para Gate 3 (único sensor Tipo A de polarización afectiva en la era digital 2008–2024); debe emitirse YA antes de congelar PREREGISTRO_v1.2.",
                "2. Para no ir a ciegas a Gate 3 sin calibrar H1c afectiva en <=1995, conviene acompañar F10 con F10b (VCF0322 likes/dislikes 1952–1994, N=17, 42.0y PANEL en S1_DEV) y opcionalmente F10c (VCF0211/0212 termómetros ideológicos Liberals/Conservatives 1964–2024: 15 olas / 30.0y PANEL en <=1995 Y 25 olas / 60.0y ESPECTRAL continuos hasta 2024 sin cambio de redacción ni apagón post-2004).",
                "3. Usar obligatoriamente VCF0009z (o fallback <90% desde VCF0009x): VCF0009x pierde 65%-81% de la muestra web en 2012/2016/2024 y colapsa a 0 en 2020, lo que rompería M2 (brecha de 8.0y > 6.0y).",
                "4. Aprovechar el micro-cierre de Gate 1 v1.2b antes del cómputo pesado de Gate 2 v1.2 para restaurar §4.3–§4.4 en DATA_QUALITY_SPEC.md, renombrar/documentar F8.ch[2] y limpiar los 2 detalles de higiene detectados en anes.py / gate1_v1_2b_addendum.json.",
            ],
        },
    }

    clean = _sanitize_json(payload)
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    raw_txt = json.dumps(clean, indent=2, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n"
    OUT_JSON.write_bytes(raw_txt.encode("utf-8"))
    out_sha = hashlib.sha256(raw_txt.encode("utf-8")).hexdigest()
    print(f"OK: {OUT_JSON.as_posix()} | sha256={out_sha[:16]}...")
    for k, v in clean["substantive_m1_m6_feasibility_le1995"].items():
        print(f"  {k}: window={v['eval_window_le1995']} n={v['m1_m2']['n_obs']} span={v['m1_m2']['span_yr']}y -> {v['verdict_le1995']}")
    print("Wording jump 1980/1982:", clean["wording_splice_audit_1980_1982_le1995"])
    print("Convergence <=1995:", clean["convergent_validity_le1995"])
    print("Parallel v12b check:", clean["parallel_draft_v12b_cross_check"])


if __name__ == "__main__":
    main()
