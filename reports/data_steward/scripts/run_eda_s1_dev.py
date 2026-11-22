"""
EDA Visual y Cuantitativo Nivel 2 — S1_DEV Exclusivo (`1945-1995`, `load_for_gate("G2")`)
=========================================================================================
Proyecto: PoliTopus — Data Steward Independiente
Reglas estrictas:
  - Carga exclusivamente los 16 tensores `.npz` autorizados de `S1_DEV` vía `etl.core.splits.load_for_gate("G2", ...)`.
  - Cero acceso a `S2_OOS`, `S3_ERA` (<1945 o >=1996), agregados regionales o `gate1_long.parquet`.
  - Genera `reports/data_steward/artifacts/eda_s1_dev_v1_1.json` y 4 figuras vectoriales SVG en `reports/data_steward/figures/`.
"""

from __future__ import annotations

import datetime as dt_mod
import hashlib
import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from etl.core.splits import S1_DEV_COUNTRIES, S1_DEV_YEAR_MAX, S1_DEV_YEAR_MIN, load_for_gate

S1_DEV_SET = set(S1_DEV_COUNTRIES)


# =============================================================================
# Utilidades Generales y JSON Estricto
# =============================================================================
def sha256_file(path: Path) -> str:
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
        return None if not math.isfinite(v) else v
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, Path):
        return obj.as_posix()
    if isinstance(obj, dict):
        return {str(k): _sanitize_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize_json(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return [_sanitize_json(v) for v in obj.tolist()]
    return str(obj)


def write_strict_json(path: Path, payload: Dict[str, Any]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    clean = _sanitize_json(payload)
    text = json.dumps(clean, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"
    path.write_text(text, encoding="utf-8")
    return sha256_file(path)


def _pearson_r(x: np.ndarray, y: np.ndarray) -> Optional[float]:
    if len(x) < 2 or len(y) != len(x):
        return None
    xc = x - float(np.mean(x))
    yc = y - float(np.mean(y))
    den = math.sqrt(float(np.dot(xc, xc) * np.dot(yc, yc)))
    if den <= 1e-15:
        return 0.0
    return float(np.dot(xc, yc) / den)


def _excess_kurtosis(arr: np.ndarray) -> Optional[float]:
    a = np.asarray(arr, dtype=np.float64)
    if len(a) < 4:
        return None
    c = a - float(np.mean(a))
    m2 = float(np.mean(c * c))
    if m2 <= 1e-24:
        return None
    m4 = float(np.mean(c ** 4))
    return float(m4 / (m2 * m2) - 3.0)


def _weak_c2_derivative(
    t_years: np.ndarray,
    x: np.ndarray,
    width_yr: float,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Derivada en forma débil (WSINDy) usando kernel C^2 compacto phi(u) = (1 - u^2)^2 en [-1, 1]:
      dx_weak/dt(t_c) = - integral[(x(t) - x(t_c)) * phi'((t - t_c)/W) / W dt] / integral[phi((t - t_c)/W) dt]
    Restar x(t_c) preserva exactitud en mesetas constantes incluso con pasos irregulares/bisiestos.
    """
    t = np.asarray(t_years, dtype=np.float64)
    vals = np.asarray(x, dtype=np.float64)
    n = len(t)
    if n < 4:
        return np.array([], dtype=np.float64), np.array([], dtype=np.float64)

    t_min = float(t[0]) + float(width_yr)
    t_max = float(t[-1]) - float(width_yr)
    centers_t: List[float] = []
    weak_vals: List[float] = []

    for i in range(n):
        tc = float(t[i])
        if tc < t_min - 1e-9 or tc > t_max + 1e-9:
            continue
        mask = (t >= tc - width_yr - 1e-9) & (t <= tc + width_yr + 1e-9)
        t_loc = t[mask]
        x_loc = vals[mask]
        if len(t_loc) < 3:
            continue
        u = np.clip((t_loc - tc) / float(width_yr), -1.0, 1.0)
        phi = (1.0 - u * u) ** 2
        dphi_du = -4.0 * u * (1.0 - u * u)
        num = -float(np.trapezoid((x_loc - float(vals[i])) * (dphi_du / float(width_yr)), t_loc))
        den = float(np.trapezoid(phi, t_loc))
        if den > 1e-12:
            centers_t.append(tc)
            weak_vals.append(num / den)

    return np.asarray(centers_t, dtype=np.float64), np.asarray(weak_vals, dtype=np.float64)


# =============================================================================
# Diagnóstico por Canal en S1_DEV
# =============================================================================
def analyze_channel_s1(
    t_years: np.ndarray,
    year_ref: np.ndarray,
    x_raw: np.ndarray,
    x_unb: np.ndarray,
    se: np.ndarray,
    exog_flags: np.ndarray,
    ch_name: str,
    m5_meta: Dict[str, Any],
    m6_meta: Dict[str, Any],
) -> Dict[str, Any]:
    n = len(t_years)
    dt = np.diff(t_years)
    dx = np.diff(x_raw)
    dxdt = dx / dt
    central_dxdt = (x_raw[2:] - x_raw[:-2]) / (t_years[2:] - t_years[:-2])

    flat_mask = np.abs(dx) <= 1e-12
    n_zero_steps = int(np.sum(flat_mask))
    n_nonzero_jumps = int(len(dx) - n_zero_steps)
    flat_ratio = float(n_zero_steps / len(dx)) if len(dx) else 0.0

    # Meseta continua máxima (en pasos y en años)
    max_flat_steps = 0
    max_flat_yr = 0.0
    cur_start: Optional[int] = None
    for idx, is_fl in enumerate(flat_mask):
        if is_fl:
            if cur_start is None:
                cur_start = idx
            run_steps = idx - cur_start + 1
            run_yr = float(t_years[idx + 1] - t_years[cur_start])
            if run_steps > max_flat_steps:
                max_flat_steps = run_steps
            if run_yr > max_flat_yr:
                max_flat_yr = run_yr
        else:
            cur_start = None

    # Concentración de energía en dxdt y L1 en |dx|
    energy = dxdt * dxdt
    e_sum = float(np.sum(energy))
    e_sorted = np.sort(energy)[::-1]
    top1_e_pct = 100.0 * float(e_sorted[0]) / e_sum if e_sum > 1e-24 and len(e_sorted) >= 1 else 0.0
    top3_e_pct = 100.0 * float(np.sum(e_sorted[:3])) / e_sum if e_sum > 1e-24 and len(e_sorted) >= 1 else 0.0

    abs_dx = np.abs(dx)
    l1_sum = float(np.sum(abs_dx))
    a_sorted = np.sort(abs_dx)[::-1]
    top3_l1_pct = 100.0 * float(np.sum(a_sorted[:3])) / l1_sum if l1_sum > 1e-24 and len(a_sorted) >= 1 else 0.0

    raw_kurt = _excess_kurtosis(dxdt)
    nonzero_abs_dx = abs_dx[~flat_mask]
    max_abs_jump = float(np.max(abs_dx)) if len(abs_dx) else 0.0
    med_nz_jump = float(np.median(nonzero_abs_dx)) if len(nonzero_abs_dx) else 0.0

    # Incertidumbre
    se_fin = se[np.isfinite(se)]
    se_fin_pct = round(100.0 * len(se_fin) / n, 2) if n else 0.0
    mean_se = float(np.mean(se_fin)) if len(se_fin) else None
    std_val = float(np.std(x_raw, ddof=1)) if n >= 2 else 0.0
    rng_val = float(np.max(x_raw) - np.min(x_raw))

    # Derivada débil WSINDy (W = 3, 5, 7 años)
    weak_stats: Dict[str, Any] = {}
    w5_t_list: List[float] = []
    w5_d_list: List[float] = []
    for w in (3.0, 5.0, 7.0):
        wt, wd = _weak_c2_derivative(t_years, x_raw, w)
        wk_kurt = _excess_kurtosis(wd)
        we = wd * wd
        we_sum = float(np.sum(we))
        we_sorted = np.sort(we)[::-1]
        w_top3 = 100.0 * float(np.sum(we_sorted[:3])) / we_sum if we_sum > 1e-24 and len(we_sorted) >= 1 else 0.0
        w_zero_frac = float(np.mean(np.abs(wd) <= 1e-12)) if len(wd) else None
        weak_stats[f"w{int(w)}"] = {
            "n_centers": int(len(wd)),
            "zero_frac": round(w_zero_frac, 4) if w_zero_frac is not None else None,
            "excess_kurtosis": round(wk_kurt, 3) if wk_kurt is not None else None,
            "top3_energy_pct": round(w_top3, 2),
            "std": round(float(np.std(wd, ddof=1)), 6) if len(wd) >= 2 else None,
        }
        if w == 5.0:
            w5_t_list = [round(float(v), 4) for v in wt]
            w5_d_list = [round(float(v), 6) for v in wd]

    w5_kurt = weak_stats["w5"]["excess_kurtosis"]
    kurt_ratio = (
        round(raw_kurt / max(abs(w5_kurt), 0.1), 2)
        if (raw_kurt is not None and w5_kurt is not None)
        else None
    )

    # Coincidencia de saltos con shocks exógenos (±1 año de algún bit activo)
    shock_years = set(int(year_ref[i]) for i in range(n) if int(exog_flags[i]) > 0)
    nz_jump_indices = [int(i) for i in range(len(dx)) if not flat_mask[i]]
    jumps_near_shock = 0
    jump_years_list = []
    for idx in nz_jump_indices:
        yr_to = int(year_ref[idx + 1])
        jump_years_list.append(yr_to)
        if any(abs(yr_to - sy) <= 1 for sy in shock_years):
            jumps_near_shock += 1

    return {
        "channel_name": ch_name,
        "min": round(float(np.min(x_raw)), 6),
        "max": round(float(np.max(x_raw)), 6),
        "mean": round(float(np.mean(x_raw)), 6),
        "std": round(std_val, 6),
        "iqr": round(float(np.quantile(x_raw, 0.75) - np.quantile(x_raw, 0.25)), 6),
        "range": round(rng_val, 6),
        "n_unique_values": int(len(np.unique(np.round(x_raw, 9)))),
        "se_finite_pct": se_fin_pct,
        "mean_se": round(mean_se, 6) if mean_se is not None else None,
        "std_to_mean_se_ratio": round(std_val / mean_se, 3) if (mean_se and mean_se > 1e-12) else None,
        "range_to_mean_se_ratio": round(rng_val / mean_se, 3) if (mean_se and mean_se > 1e-12) else None,
        "m5_snr_db": m5_meta.get("snr_db"),
        "m5_snr_method": m5_meta.get("snr_method"),
        "m5_n_eff_raw": m5_meta.get("n_eff_raw"),
        "m5_n_eff_used": m5_meta.get("n_eff_used"),
        "m6_boundary_mass": m6_meta.get("boundary_mass"),
        "m6_logit_applied": bool(m6_meta.get("logit_applied", False)),
        "raw_vs_unbounded_max_abs_diff": round(float(np.max(np.abs(x_unb - x_raw))), 6),
        "n_steps": int(len(dx)),
        "n_zero_steps": n_zero_steps,
        "n_nonzero_jumps": n_nonzero_jumps,
        "flatline_ratio": round(flat_ratio, 4),
        "max_consecutive_flat_steps": int(max_flat_steps),
        "max_plateau_run_yr": round(max_flat_yr, 3),
        "central_diff_zero_frac": round(float(np.mean(np.abs(central_dxdt) <= 1e-12)), 4) if len(central_dxdt) else None,
        "jump_energy_top1_pct": round(top1_e_pct, 2),
        "jump_energy_top3_pct": round(top3_e_pct, 2),
        "jump_l1_top3_pct": round(top3_l1_pct, 2),
        "dxdt_excess_kurtosis": round(raw_kurt, 3) if raw_kurt is not None else None,
        "max_abs_jump": round(max_abs_jump, 6),
        "median_nonzero_jump": round(med_nz_jump, 6),
        "max_jump_to_mean_se_ratio": round(max_abs_jump / mean_se, 3) if (mean_se and mean_se > 1e-12) else None,
        "median_nonzero_jump_to_mean_se_ratio": round(med_nz_jump / mean_se, 3) if (mean_se and mean_se > 1e-12) else None,
        "weak_form_wsindy": weak_stats,
        "kurtosis_reduction_w5_ratio": kurt_ratio,
        "nonzero_jump_years": jump_years_list,
        "jumps_within_1yr_of_shock_count": int(jumps_near_shock),
        "jumps_within_1yr_of_shock_pct": round(100.0 * jumps_near_shock / len(nz_jump_indices), 1) if nz_jump_indices else None,
        "series": {
            "raw": [round(float(v), 6) for v in x_raw],
            "unbounded": [round(float(v), 6) for v in x_unb],
            "se": [round(float(v), 6) if math.isfinite(float(v)) else None for v in se],
            "dxdt": [round(float(v), 6) for v in dxdt],
            "weak_w5_t": w5_t_list,
            "weak_w5_dxdt": w5_d_list,
        },
    }


# =============================================================================
# Estudio Profundo Termostato USA + Voteview en S1_DEV
# =============================================================================
def analyze_usa_thermostat(tensors_by_id: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    th = tensors_by_id["USA_USA_THERMOSTAT_BIENNIAL_S1DEV_S1"]
    vv = tensors_by_id["USA_VOTEVIEW_HOUSE_S1DEV_S1"]
    vd = tensors_by_id["USA_VDEM_IDEOL_S1DEV_S1"]

    th_t = th["t_years"]
    th_y = th["year_ref"]
    mood = th["state_raw"][:, 0]       # stimson_mood_lr (50 - Mood)
    house_th = th["state_raw"][:, 1]   # house_lr_center
    th_se = th["state_se"]
    th_fl = th["exog_shock_flag"]

    z_mood = (mood - float(np.mean(mood))) / float(np.std(mood, ddof=1))
    z_house = (house_th - float(np.mean(house_th))) / float(np.std(house_th, ddof=1))

    # CCF(k) = corr(Mood_t, House_{t+k}), k > 0 => Mood lidera a House
    ccf = []
    n_th = len(mood)
    for k in range(-4, 5):
        if k >= 0:
            xm = mood[: n_th - k]
            xh = house_th[k:]
        else:
            xm = mood[-k:]
            xh = house_th[: n_th + k]
        r_k = _pearson_r(xm, xh)
        ccf.append(
            {
                "lag_biennia": int(k),
                "lag_years": int(2 * k),
                "n_pairs": int(len(xm)),
                "pearson_r": round(r_k, 4) if r_k is not None else None,
                "interpretation": (
                    "Mood leads House (oferta sigue demanda)" if k > 0
                    else ("Contemporaneous" if k == 0 else "House leads Mood (reacción termostática)")
                ),
            }
        )

    # Momento angular paso a paso L_z en (z_mood, z_house)
    lz_steps = []
    for i in range(n_th - 1):
        dm = float(z_mood[i + 1] - z_mood[i])
        dh = float(z_house[i + 1] - z_house[i])
        lz = float(z_mood[i] * dh - z_house[i] * dm)
        c_num = (int(th_y[i]) - 1789) // 2 + 1
        lz_steps.append(
            {
                "from_year": int(th_y[i]),
                "to_year": int(th_y[i + 1]),
                "from_congress": int(c_num),
                "lz": round(lz, 5),
                "direction": "CCW (+)" if lz > 0 else ("CW (-)" if lz < 0 else "0"),
            }
        )

    lz_vals = np.asarray([s["lz"] for s in lz_steps], dtype=np.float64)
    total_lz = float(np.sum(lz_vals))
    mean_lz = float(np.mean(lz_vals))
    signed_area = 0.5 * total_lz
    frac_pos = float(np.mean(lz_vals > 0.0))
    frac_neg = float(np.mean(lz_vals < 0.0))

    # Puntos del retrato de fase 2D con etiquetas de Congreso y shocks
    phase_points = []
    for i in range(n_th):
        c_num = (int(th_y[i]) - 1789) // 2 + 1
        phase_points.append(
            {
                "year_ref": int(th_y[i]),
                "congress": int(c_num),
                "stimson_mood_lr": round(float(mood[i]), 4),
                "house_lr_center": round(float(house_th[i]), 4),
                "house_se": round(float(th_se[i, 1]), 5) if math.isfinite(float(th_se[i, 1])) else None,
                "z_mood": round(float(z_mood[i]), 4),
                "z_house": round(float(z_house[i]), 4),
                "exog_shock_flag": int(th_fl[i]),
            }
        )

    # Cruces exactos en años comunes con USA_VDEM_IDEOL_S1DEV_S1 (cero interpolación)
    vd_by_yr = {
        int(vd["year_ref"][j]): (float(vd["state_raw"][j, 0]), float(vd["state_raw"][j, 1]))
        for j in range(len(vd["year_ref"]))
    }
    vv_y = vv["year_ref"]
    vv_center = vv["state_raw"][:, 0]
    vv_pol = vv["state_raw"][:, 1]

    common_vv_vd = [i for i, yr in enumerate(vv_y) if int(yr) in vd_by_yr]
    r_house_vdem_econ = _pearson_r(
        np.asarray([vv_center[i] for i in common_vv_vd], dtype=np.float64),
        np.asarray([vd_by_yr[int(vv_y[i])][0] for i in common_vv_vd], dtype=np.float64),
    )
    r_pol_vdem_camps = _pearson_r(
        np.asarray([vv_pol[i] for i in common_vv_vd], dtype=np.float64),
        np.asarray([vd_by_yr[int(vv_y[i])][1] for i in common_vv_vd], dtype=np.float64),
    )

    common_th_vd = [i for i, yr in enumerate(th_y) if int(yr) in vd_by_yr]
    r_mood_vdem_econ = _pearson_r(
        np.asarray([mood[i] for i in common_th_vd], dtype=np.float64),
        np.asarray([vd_by_yr[int(th_y[i])][0] for i in common_th_vd], dtype=np.float64),
    )
    r_house_pol_center_vv = _pearson_r(vv_center, vv_pol)

    return {
        "thermostat_n_biennia": int(n_th),
        "thermostat_years": [int(th_y[0]), int(th_y[-1])],
        "thermostat_congresses": [83, 104],
        "same_year_corr_mood_vs_house": round(float(_pearson_r(mood, house_th) or 0.0), 4),
        "lagged_ccf_mood_to_house": ccf,
        "phase_chirality_standardized": {
            "total_lz_sum": round(total_lz, 4),
            "mean_lz_per_step": round(mean_lz, 4),
            "signed_area_05_sum": round(signed_area, 4),
            "frac_steps_ccw_pos": round(frac_pos, 4),
            "frac_steps_cw_neg": round(frac_neg, 4),
            "dominant_sense": "Clockwise (-Lz)" if total_lz < 0 else "Counter-clockwise (+Lz)",
            "steps": lz_steps,
        },
        "phase_points": phase_points,
        "voteview_full_s1_1945_1995": {
            "n_congresses": int(len(vv_y)),
            "corr_house_center_vs_polarization": round(float(r_house_pol_center_vv or 0.0), 4),
            "corr_house_center_vs_vdem_econ_lr": round(float(r_house_vdem_econ or 0.0), 4),
            "corr_house_pol_vs_vdem_camps": round(float(r_pol_vdem_camps or 0.0), 4),
            "n_common_years_vv_vdem": int(len(common_vv_vd)),
        },
        "corr_stimson_mood_vs_vdem_econ_lr": round(float(r_mood_vdem_econ or 0.0), 4),
        "n_common_years_mood_vdem": int(len(common_th_vd)),
    }


# =============================================================================
# Generador Vectorial SVG Puro en Python (sin matplotlib)
# =============================================================================
def _esc(txt: Any) -> str:
    return (
        str(txt)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _linear_mapper(d0: float, d1: float, r0: float, r1: float):
    span = d1 - d0 if abs(d1 - d0) > 1e-12 else 1.0
    def fn(val: float) -> float:
        return r0 + (float(val) - d0) / span * (r1 - r0)
    return fn


def _nice_ticks(vmin: float, vmax: float, count: int = 5) -> List[float]:
    if abs(vmax - vmin) <= 1e-12:
        return [vmin]
    raw_step = (vmax - vmin) / max(count - 1, 1)
    mag = 10.0 ** math.floor(math.log10(raw_step))
    norm = raw_step / mag
    step = (1.0 if norm <= 1.2 else (2.0 if norm <= 2.5 else (5.0 if norm <= 6.0 else 10.0))) * mag
    t0 = math.floor(vmin / step) * step
    t1 = math.ceil(vmax / step) * step
    ticks = []
    cur = t0
    while cur <= t1 + 1e-9 * step:
        if cur >= vmin - 0.15 * step and cur <= vmax + 0.15 * step:
            ticks.append(round(cur, 6))
        cur += step
    return ticks if ticks else [vmin, vmax]


def _fmt_num(v: float) -> str:
    if abs(v) < 1e-9:
        return "0"
    if abs(v) >= 100 or abs(v - round(v)) < 1e-6:
        return f"{v:.0f}"
    if abs(v) >= 1:
        return f"{v:.2f}".rstrip("0").rstrip(".")
    return f"{v:.3f}".rstrip("0").rstrip(".")


def _svg_polyline(pts: Sequence[Tuple[float, float]], stroke: str, width: float = 2.0, dash: str = "", opacity: float = 1.0) -> str:
    if len(pts) < 2:
        return ""
    pstr = " ".join(f"{x:.2f},{y:.2f}" for x, y in pts)
    d_attr = f' stroke-dasharray="{dash}"' if dash else ""
    op_attr = f' stroke-opacity="{opacity:.2f}"' if opacity < 1.0 else ""
    return f'<polyline fill="none" stroke="{stroke}" stroke-width="{width:.2f}"{d_attr}{op_attr} stroke-linejoin="round" stroke-linecap="round" points="{pstr}"/>'


def _svg_ribbon(upper_pts: Sequence[Tuple[float, float]], lower_pts: Sequence[Tuple[float, float]], fill: str, opacity: float = 0.18) -> str:
    if len(upper_pts) < 2 or len(lower_pts) < 2:
        return ""
    poly = list(upper_pts) + list(reversed(lower_pts))
    pstr = " ".join(f"{x:.2f},{y:.2f}" for x, y in poly)
    return f'<polygon fill="{fill}" fill-opacity="{opacity:.2f}" stroke="none" points="{pstr}"/>'


def _write_svg_checked(path: Path, svg_text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ET.fromstring(svg_text)  # Valida XML bien formado
    path.write_text(svg_text, encoding="utf-8")


# Paleta limpia de publicación científica
PAL = {
    "bg": "#ffffff",
    "panel": "#f8fafc",
    "grid": "#e2e8f0",
    "axis": "#64748b",
    "text": "#0f172a",
    "muted": "#475569",
    "blue": "#1d4ed8",
    "orange": "#ea580c",
    "teal": "#0d9488",
    "purple": "#7c3aed",
    "red": "#dc2626",
    "green": "#16a34a",
    "amber": "#d97706",
    "shock": "#fef3c7",
}


def build_fig1_usa_thermostat(out_path: Path, eda: Dict[str, Any]) -> None:
    usa = eda["usa_thermostat_analysis"]
    th_t = eda["tensors"]["USA_USA_THERMOSTAT_BIENNIAL_S1DEV_S1"]
    vv_t = eda["tensors"]["USA_VOTEVIEW_HOUSE_S1DEV_S1"]

    W, H = 1280, 820
    el: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Segoe UI, Arial, sans-serif">',
        f'<rect width="{W}" height="{H}" fill="{PAL["bg"]}"/>',
        f'<text x="40" y="34" font-size="18" font-weight="700" fill="{PAL["text"]}">Fig. 1 — Termostato EE. UU. (Stimson Mood vs. Voteview House) en S1_DEV (1945–1995)</text>',
        f'<text x="40" y="56" font-size="12.5" fill="{PAL["muted"]}">Datos cargados vía load_for_gate("G2") | Convención: &lt;0 izquierda/liberal, &gt;0 derecha/conservador | CCF(k=0) r = {usa["same_year_corr_mood_vs_house"]:+.3f} | Sum L_z = {usa["phase_chirality_standardized"]["total_lz_sum"]:+.2f}</text>',
    ]

    # PANEL A (Top Left): Trayectorias estandarizadas 1953-1995
    ax0, ay0, ax1, ay1 = 75, 95, 760, 385
    el.append(f'<rect x="{ax0}" y="{ay0}" width="{ax1-ax0}" height="{ay1-ay0}" fill="{PAL["panel"]}" stroke="{PAL["grid"]}"/>')
    el.append(f'<text x="{ax0+8}" y="{ay0+20}" font-size="13" font-weight="700" fill="{PAL["text"]}">A. Termostato Bienal Estandarizado (1953–1995, n=22 Congresos 83–104)</text>')

    pts = usa["phase_points"]
    years = [p["year_ref"] for p in pts]
    zm = [p["z_mood"] for p in pts]
    zh = [p["z_house"] for p in pts]
    mx = _linear_mapper(1952.0, 1996.0, ax0 + 25, ax1 - 20)
    my = _linear_mapper(-2.4, 2.4, ay1 - 28, ay0 + 38)

    # Bandas de shock exógeno
    for p in pts:
        if p["exog_shock_flag"] > 0:
            sx = mx(p["year_ref"])
            el.append(f'<rect x="{sx-7:.1f}" y="{ay0+30}" width="14" height="{ay1-ay0-55}" fill="{PAL["shock"]}" opacity="0.8"/>')

    # Rejilla Y y X
    for yv in [-2.0, -1.0, 0.0, 1.0, 2.0]:
        yp = my(yv)
        sw = 1.4 if yv == 0.0 else 0.8
        col = PAL["axis"] if yv == 0.0 else PAL["grid"]
        el.append(f'<line x1="{ax0+20}" y1="{yp:.1f}" x2="{ax1-15}" y2="{yp:.1f}" stroke="{col}" stroke-width="{sw}"/>')
        el.append(f'<text x="{ax0-6}" y="{yp+4:.1f}" font-size="10.5" text-anchor="end" fill="{PAL["muted"]}">{yv:+.1f}</text>')
    for yr_tick in range(1955, 1996, 5):
        xp = mx(yr_tick)
        el.append(f'<line x1="{xp:.1f}" y1="{ay0+30}" x2="{xp:.1f}" y2="{ay1-25}" stroke="{PAL["grid"]}" stroke-width="0.8"/>')
        el.append(f'<text x="{xp:.1f}" y="{ay1-8}" font-size="10.5" text-anchor="middle" fill="{PAL["muted"]}">{yr_tick}</text>')

    pm = [(mx(y), my(v)) for y, v in zip(years, zm)]
    ph = [(mx(y), my(v)) for y, v in zip(years, zh)]
    el.append(_svg_polyline(pm, PAL["blue"], 2.4))
    el.append(_svg_polyline(ph, PAL["orange"], 2.4))
    for (x, y) in pm:
        el.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.2" fill="{PAL["blue"]}"/>')
    for (x, y) in ph:
        el.append(f'<rect x="{x-3:.1f}" y="{y-3:.1f}" width="6" height="6" fill="{PAL["orange"]}"/>')

    # Leyenda panel A
    el.append(f'<line x1="{ax0+370}" y1="{ay0+16}" x2="{ax0+395}" y2="{ay0+16}" stroke="{PAL["blue"]}" stroke-width="2.5"/>')
    el.append(f'<text x="{ax0+400}" y="{ay0+20}" font-size="11" fill="{PAL["text"]}">z(50 − Mood) [Demanda]</text>')
    el.append(f'<line x1="{ax0+535}" y1="{ay0+16}" x2="{ax0+560}" y2="{ay0+16}" stroke="{PAL["orange"]}" stroke-width="2.5"/>')
    el.append(f'<text x="{ax0+565}" y="{ay0+20}" font-size="11" fill="{PAL["text"]}">z(House) [Élite]</text>')

    # PANEL B (Top Right): Retrato de Fases 2D (z_mood, z_house)
    bx0, by0, bx1, by1 = 805, 95, 1245, 455
    el.append(f'<rect x="{bx0}" y="{by0}" width="{bx1-bx0}" height="{by1-by0}" fill="{PAL["panel"]}" stroke="{PAL["grid"]}"/>')
    el.append(f'<text x="{bx0+10}" y="{by0+20}" font-size="13" font-weight="700" fill="{PAL["text"]}">B. Retrato de Fases 2D (z_Mood vs. z_House)</text>')
    px_m = _linear_mapper(-2.3, 2.3, bx0 + 42, bx1 - 20)
    py_h = _linear_mapper(-2.3, 2.3, by1 - 35, by0 + 38)

    for gv in [-2, -1, 0, 1, 2]:
        gx, gy = px_m(gv), py_h(gv)
        col = PAL["axis"] if gv == 0 else PAL["grid"]
        sw = 1.2 if gv == 0 else 0.7
        el.append(f'<line x1="{gx:.1f}" y1="{by0+32}" x2="{gx:.1f}" y2="{by1-30}" stroke="{col}" stroke-width="{sw}"/>')
        el.append(f'<line x1="{bx0+38}" y1="{gy:.1f}" x2="{bx1-15}" y2="{gy:.1f}" stroke="{col}" stroke-width="{sw}"/>')
        el.append(f'<text x="{gx:.1f}" y="{by1-14}" font-size="10" text-anchor="middle" fill="{PAL["muted"]}">{gv}</text>')
        el.append(f'<text x="{bx0+32}" y="{gy+4:.1f}" font-size="10" text-anchor="end" fill="{PAL["muted"]}">{gv}</text>')

    el.append(f'<text x="{(bx0+bx1)/2:.0f}" y="{by1-2}" font-size="10.5" text-anchor="middle" fill="{PAL["muted"]}">z(Stimson Mood LR) → +Conservador</text>')

    # Segmentos coloreados por década con flechas
    dec_cols = [(1953, 1968, "#2563eb"), (1969, 1980, "#0d9488"), (1981, 1995, "#dc2626")]
    for i in range(len(pts) - 1):
        p0, p1 = pts[i], pts[i + 1]
        col = next((c for a, b, c in dec_cols if a <= p0["year_ref"] <= b), PAL["text"])
        x_a, y_a = px_m(p0["z_mood"]), py_h(p0["z_house"])
        x_b, y_b = px_m(p1["z_mood"]), py_h(p1["z_house"])
        el.append(f'<line x1="{x_a:.1f}" y1="{y_a:.1f}" x2="{x_b:.1f}" y2="{y_b:.1f}" stroke="{col}" stroke-width="2.0" opacity="0.85"/>')

    for i, p in enumerate(pts):
        col = next((c for a, b, c in dec_cols if a <= p["year_ref"] <= b), PAL["text"])
        xp, yp = px_m(p["z_mood"]), py_h(p["z_house"])
        r = 4.2 if i in (0, len(pts) - 1) else 3.0
        el.append(f'<circle cx="{xp:.1f}" cy="{yp:.1f}" r="{r:.1f}" fill="{col}" stroke="#ffffff" stroke-width="0.8"/>')
        if p["year_ref"] in (1953, 1965, 1973, 1981, 1987, 1993, 1995):
            el.append(f'<text x="{xp+5:.1f}" y="{yp-4:.1f}" font-size="9.5" font-weight="600" fill="{col}">{str(p["year_ref"])[2:]}</text>')

    chir = usa["phase_chirality_standardized"]
    el.append(f'<rect x="{bx0+44}" y="{by0+34}" width="215" height="46" rx="4" fill="#ffffff" fill-opacity="0.9" stroke="{PAL["grid"]}"/>')
    el.append(f'<text x="{bx0+52}" y="{by0+50}" font-size="10.5" font-weight="700" fill="{PAL["text"]}">Quiralidad: {chir["dominant_sense"]}</text>')
    el.append(f'<text x="{bx0+52}" y="{by0+67}" font-size="10" fill="{PAL["muted"]}">ΣLz={chir["total_lz_sum"]:+.2f} | CW={chir["frac_steps_cw_neg"]*100:.0f}% | Área={chir["signed_area_05_sum"]:+.2f}</text>')

    # PANEL C (Bottom Left): Voteview House 1945-1995 (Center + Polarization ±1 SE)
    cx0, cy0, cx1, cy1 = 75, 430, 760, 775
    el.append(f'<rect x="{cx0}" y="{cy0}" width="{cx1-cx0}" height="{cy1-cy0}" fill="{PAL["panel"]}" stroke="{PAL["grid"]}"/>')
    el.append(f'<text x="{cx0+8}" y="{cy0+20}" font-size="13" font-weight="700" fill="{PAL["text"]}">C. Voteview Cámara USA (1945–1995, n=26): Centro DW-NOMINATE vs. Polarización (±1 SE)</text>')
    vv_yrs = vv_t["year_ref"]
    vv_c = vv_t["channels"]["house_lr_center"]["series"]["raw"]
    vv_c_se = vv_t["channels"]["house_lr_center"]["series"]["se"]
    vv_p = vv_t["channels"]["house_polarization"]["series"]["raw"]
    vv_p_se = vv_t["channels"]["house_polarization"]["series"]["se"]

    cmx = _linear_mapper(1944.0, 1996.0, cx0 + 25, cx1 - 25)
    cmy = _linear_mapper(-0.20, 0.85, cy1 - 30, cy0 + 40)
    for yv in [-0.2, 0.0, 0.2, 0.4, 0.6, 0.8]:
        yp = cmy(yv)
        el.append(f'<line x1="{cx0+20}" y1="{yp:.1f}" x2="{cx1-15}" y2="{yp:.1f}" stroke="{PAL["axis"] if yv==0 else PAL["grid"]}" stroke-width="{1.2 if yv==0 else 0.8}"/>')
        el.append(f'<text x="{cx0-6}" y="{yp+4:.1f}" font-size="10.5" text-anchor="end" fill="{PAL["muted"]}">{yv:.1f}</text>')
    for yr_tick in range(1945, 1996, 5):
        xp = cmx(yr_tick)
        el.append(f'<line x1="{xp:.1f}" y1="{cy0+32}" x2="{xp:.1f}" y2="{cy1-28}" stroke="{PAL["grid"]}" stroke-width="0.8"/>')
        el.append(f'<text x="{xp:.1f}" y="{cy1-10}" font-size="10.5" text-anchor="middle" fill="{PAL["muted"]}">{yr_tick}</text>')

    el.append(_svg_ribbon([(cmx(y), cmy(v + s)) for y, v, s in zip(vv_yrs, vv_c, vv_c_se)], [(cmx(y), cmy(v - s)) for y, v, s in zip(vv_yrs, vv_c, vv_c_se)], PAL["teal"], 0.20))
    el.append(_svg_ribbon([(cmx(y), cmy(v + s)) for y, v, s in zip(vv_yrs, vv_p, vv_p_se)], [(cmx(y), cmy(v - s)) for y, v, s in zip(vv_yrs, vv_p, vv_p_se)], PAL["purple"], 0.20))
    el.append(_svg_polyline([(cmx(y), cmy(v)) for y, v in zip(vv_yrs, vv_c)], PAL["teal"], 2.3))
    el.append(_svg_polyline([(cmx(y), cmy(v)) for y, v in zip(vv_yrs, vv_p)], PAL["purple"], 2.3))
    el.append(f'<text x="{cx0+20}" y="{cy0+38}" font-size="11" fill="{PAL["teal"]}" font-weight="600">— house_lr_center (r vs V-Dem econ = {usa["voteview_full_s1_1945_1995"]["corr_house_center_vs_vdem_econ_lr"]:+.2f})</text>')
    el.append(f'<text x="{cx0+385}" y="{cy0+38}" font-size="11" fill="{PAL["purple"]}" font-weight="600">— house_polarization (r vs v2cacamps = {usa["voteview_full_s1_1945_1995"]["corr_house_pol_vs_vdem_camps"]:+.2f})</text>')

    # PANEL D (Bottom Right): Correlación Cruzada con Rezagos CCF(k)
    dx0, dy0, dx1, dy1 = 805, 480, 1245, 775
    el.append(f'<rect x="{dx0}" y="{dy0}" width="{dx1-dx0}" height="{dy1-dy0}" fill="{PAL["panel"]}" stroke="{PAL["grid"]}"/>')
    el.append(f'<text x="{dx0+10}" y="{dy0+20}" font-size="13" font-weight="700" fill="{PAL["text"]}">D. CCF(k): corr(Mood_t, House_{{t+k}}) [Rezagos bienales]</text>')
    dmy = _linear_mapper(-0.70, 0.70, dy1 - 45, dy0 + 45)
    for yv in [-0.6, -0.3, 0.0, 0.3, 0.6]:
        yp = dmy(yv)
        el.append(f'<line x1="{dx0+38}" y1="{yp:.1f}" x2="{dx1-15}" y2="{yp:.1f}" stroke="{PAL["axis"] if yv==0 else PAL["grid"]}" stroke-width="{1.2 if yv==0 else 0.8}"/>')
        el.append(f'<text x="{dx0+32}" y="{yp+4:.1f}" font-size="10" text-anchor="end" fill="{PAL["muted"]}">{yv:+.1f}</text>')

    ccf_rows = usa["lagged_ccf_mood_to_house"]
    bar_w = 32
    y_zero = dmy(0.0)
    for idx, row in enumerate(ccf_rows):
        bx = dx0 + 52 + idx * 42
        rv = row["pearson_r"] or 0.0
        by = dmy(rv)
        top = min(y_zero, by)
        bh = max(abs(y_zero - by), 2.0)
        bcol = PAL["blue"] if rv >= 0 else PAL["red"]
        el.append(f'<rect x="{bx}" y="{top:.1f}" width="{bar_w}" height="{bh:.1f}" fill="{bcol}" opacity="0.85" rx="2"/>')
        lbl_y = top - 5 if rv >= 0 else top + bh + 12
        el.append(f'<text x="{bx+bar_w/2:.1f}" y="{lbl_y:.1f}" font-size="9.5" text-anchor="middle" font-weight="600" fill="{PAL["text"]}">{rv:+.2f}</text>')
        el.append(f'<text x="{bx+bar_w/2:.1f}" y="{dy1-24}" font-size="10" text-anchor="middle" fill="{PAL["muted"]}">{row["lag_biennia"]:+d}</text>')
    el.append(f'<text x="{(dx0+dx1)/2:.0f}" y="{dy1-7}" font-size="10" text-anchor="middle" fill="{PAL["muted"]}">k &lt; 0: House lidera Mood (termostato) | k &gt; 0: Mood lidera House (años = 2k)</text>')

    el.append("</svg>")
    _write_svg_checked(out_path, "\n".join(el))


def build_fig2_vdem_plateaus_and_derivatives(out_path: Path, eda: Dict[str, Any]) -> None:
    isos = ["USA", "CRI", "SWE", "NLD", "DEU"]
    W, H = 1320, 1180
    el: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Segoe UI, Arial, sans-serif">',
        f'<rect width="{W}" height="{H}" fill="{PAL["bg"]}"/>',
        f'<text x="40" y="34" font-size="18" font-weight="700" fill="{PAL["text"]}">Fig. 2 — Mesetas de VDEM_IDEOL (vdem_econ_lr) y Ruptura de Derivadas en S1_DEV (1945–1995)</text>',
        f'<text x="40" y="56" font-size="12.5" fill="{PAL["muted"]}">Izquierda: trayectoria escalonada IRT con banda ±1 se_t | Derecha: derivada finita cruda dx/dt (barras) vs. derivada forma débil WSINDy C² (W=5 años, curva azul)</text>',
    ]

    row_h = 205
    top0 = 78
    for r_idx, iso in enumerate(isos):
        tid = next(k for k in eda["tensors"] if k.startswith(f"{iso}_VDEM_IDEOL_S1DEV"))
        t_obj = eda["tensors"][tid]
        yrs = t_obj["year_ref"]
        t_arr = t_obj["t_years"]
        ch = t_obj["channels"]["vdem_econ_lr"]
        raw = ch["series"]["raw"]
        se = ch["series"]["se"]
        dxdt = ch["series"]["dxdt"]
        wt = ch["series"]["weak_w5_t"]
        wd = ch["series"]["weak_w5_dxdt"]

        y_top = top0 + r_idx * (row_h + 12)
        y_bot = y_top + row_h

        # Left Panel: Trajectory + ±1 se_t
        lx0, lx1 = 68, 635
        el.append(f'<rect x="{lx0}" y="{y_top}" width="{lx1-lx0}" height="{row_h}" fill="{PAL["panel"]}" stroke="{PAL["grid"]}"/>')
        lo_y = min(v - (s or 0) for v, s in zip(raw, se))
        hi_y = max(v + (s or 0) for v, s in zip(raw, se))
        pad_y = max(0.15 * (hi_y - lo_y), 0.15)
        mx = _linear_mapper(1944.5, 1996.0, lx0 + 18, lx1 - 16)
        my = _linear_mapper(lo_y - pad_y, hi_y + pad_y, y_bot - 22, y_top + 28)

        # Shocks
        for idx, fl in enumerate(t_obj["exog_shock_flag"]):
            if fl > 0:
                sx = mx(t_arr[idx])
                el.append(f'<rect x="{sx-4:.1f}" y="{y_top+24}" width="8" height="{row_h-44}" fill="{PAL["shock"]}" opacity="0.85"/>')

        for yt in _nice_ticks(lo_y - pad_y * 0.5, hi_y + pad_y * 0.5, 4):
            yp = my(yt)
            el.append(f'<line x1="{lx0+12}" y1="{yp:.1f}" x2="{lx1-10}" y2="{yp:.1f}" stroke="{PAL["grid"]}" stroke-width="0.8"/>')
            el.append(f'<text x="{lx0-5}" y="{yp+3.5:.1f}" font-size="9.5" text-anchor="end" fill="{PAL["muted"]}">{_fmt_num(yt)}</text>')

        up_pts = [(mx(t), my(v + (s or 0))) for t, v, s in zip(t_arr, raw, se)]
        dn_pts = [(mx(t), my(v - (s or 0))) for t, v, s in zip(t_arr, raw, se)]
        ln_pts = [(mx(t), my(v)) for t, v in zip(t_arr, raw)]
        el.append(_svg_ribbon(up_pts, dn_pts, PAL["teal"], 0.22))
        el.append(_svg_polyline(ln_pts, PAL["teal"], 2.3))
        el.append(f'<text x="{lx0+10}" y="{y_top+17}" font-size="12" font-weight="700" fill="{PAL["text"]}">{iso} ({t_obj["year_start"]}–{t_obj["year_end"]}, n={t_obj["n_obs"]}) — Flatline={ch["flatline_ratio"]*100:.1f}% | N_saltos={ch["n_nonzero_jumps"]} | Meseta máx={ch["max_plateau_run_yr"]:.0f}a</text>')

        # Right Panel: Raw dx/dt stems vs Weak-form WSINDy W=5
        rx0, rx1 = 695, 1280
        el.append(f'<rect x="{rx0}" y="{y_top}" width="{rx1-rx0}" height="{row_h}" fill="{PAL["panel"]}" stroke="{PAL["grid"]}"/>')
        all_d = list(dxdt) + list(wd)
        dmax = max(abs(min(all_d)), abs(max(all_d)), 0.05) * 1.15
        rmx = _linear_mapper(1944.5, 1996.0, rx0 + 18, rx1 - 16)
        rmy = _linear_mapper(-dmax, dmax, y_bot - 22, y_top + 28)
        y_z = rmy(0.0)
        el.append(f'<line x1="{rx0+12}" y1="{y_z:.1f}" x2="{rx1-10}" y2="{y_z:.1f}" stroke="{PAL["axis"]}" stroke-width="1.0"/>')
        el.append(f'<text x="{rx0-5}" y="{rmy(dmax*0.75)+3:.1f}" font-size="9.5" text-anchor="end" fill="{PAL["muted"]}">+{dmax*0.75:.2f}</text>')
        el.append(f'<text x="{rx0-5}" y="{y_z+3:.1f}" font-size="9.5" text-anchor="end" fill="{PAL["muted"]}">0</text>')
        el.append(f'<text x="{rx0-5}" y="{rmy(-dmax*0.75)+3:.1f}" font-size="9.5" text-anchor="end" fill="{PAL["muted"]}">-{dmax*0.75:.2f}</text>')

        for i, dv in enumerate(dxdt):
            xp = rmx(t_arr[i + 1])
            yp = rmy(dv)
            if abs(dv) > 1e-12:
                el.append(f'<line x1="{xp:.1f}" y1="{y_z:.1f}" x2="{xp:.1f}" y2="{yp:.1f}" stroke="{PAL["orange"]}" stroke-width="3.0" opacity="0.85"/>')
                el.append(f'<circle cx="{xp:.1f}" cy="{yp:.1f}" r="3.2" fill="{PAL["orange"]}"/>')
            else:
                el.append(f'<circle cx="{xp:.1f}" cy="{y_z:.1f}" r="1.7" fill="{PAL["axis"]}" opacity="0.45"/>')

        w_pts = [(rmx(t), rmy(v)) for t, v in zip(wt, wd)]
        el.append(_svg_polyline(w_pts, PAL["blue"], 2.3))

        kurt_r = ch["dxdt_excess_kurtosis"]
        kurt_w = ch["weak_form_wsindy"]["w5"]["excess_kurtosis"]
        el.append(f'<text x="{rx0+10}" y="{y_top+17}" font-size="11.5" font-weight="700" fill="{PAL["text"]}">Kurtosis dx/dt={kurt_r} → Weak W5={kurt_w} | Top-3 Energía={ch["jump_energy_top3_pct"]:.1f}% → {ch["weak_form_wsindy"]["w5"]["top3_energy_pct"]:.1f}%</text>')

        if r_idx == len(isos) - 1:
            for yr_tick in range(1945, 1996, 5):
                el.append(f'<text x="{mx(yr_tick):.1f}" y="{y_bot+14}" font-size="10.5" text-anchor="middle" fill="{PAL["muted"]}">{yr_tick}</text>')
                el.append(f'<text x="{rmx(yr_tick):.1f}" y="{y_bot+14}" font-size="10.5" text-anchor="middle" fill="{PAL["muted"]}">{yr_tick}</text>')

    el.append("</svg>")
    _write_svg_checked(out_path, "\n".join(el))


def build_fig3_stock_vs_flow_and_parlgov(out_path: Path, eda: Dict[str, Any]) -> None:
    W, H = 1280, 780
    el: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Segoe UI, Arial, sans-serif">',
        f'<rect width="{W}" height="{H}" fill="{PAL["bg"]}"/>',
        f'<text x="40" y="34" font-size="18" font-weight="700" fill="{PAL["text"]}">Fig. 3 — Flujo Electoral Tipo A (ParlGov) vs. Stock IRT y Descompresión M6 Logit en S1_DEV</text>',
        f'<text x="40" y="56" font-size="12.5" fill="{PAL["muted"]}">Contraste entre series electorales suaves (ParlGov / Voteview, Flatline=0%) y mesetas V-Dem + efecto de M6 Smithson-Verkuilen en SWE_VDEM_INST</text>',
    ]

    # Panel A: ParlGov ENP_votes en DEU, GBR, NLD, SWE
    ax0, ay0, ax1, ay1 = 70, 90, 625, 405
    el.append(f'<rect x="{ax0}" y="{ay0}" width="{ax1-ax0}" height="{ay1-ay0}" fill="{PAL["panel"]}" stroke="{PAL["grid"]}"/>')
    el.append(f'<text x="{ax0+10}" y="{ay0+20}" font-size="13" font-weight="700" fill="{PAL["text"]}">A. PARLGOV_COMPETITION (Tipo A): ENP_votes (Flatline=0%)</text>')
    pg_cols = [("DEU", PAL["orange"]), ("GBR", PAL["blue"]), ("NLD", PAL["teal"]), ("SWE", PAL["purple"])]
    mx_a = _linear_mapper(1944.0, 1996.0, ax0 + 18, ax1 - 18)
    my_a = _linear_mapper(1.5, 7.5, ay1 - 28, ay0 + 42)
    for yv in [2, 3, 4, 5, 6, 7]:
        yp = my_a(yv)
        el.append(f'<line x1="{ax0+14}" y1="{yp:.1f}" x2="{ax1-14}" y2="{yp:.1f}" stroke="{PAL["grid"]}" stroke-width="0.8"/>')
        el.append(f'<text x="{ax0-6}" y="{yp+3.5:.1f}" font-size="10" text-anchor="end" fill="{PAL["muted"]}">{yv}</text>')
    for yr in range(1945, 1996, 5):
        el.append(f'<text x="{mx_a(yr):.1f}" y="{ay1-10}" font-size="10" text-anchor="middle" fill="{PAL["muted"]}">{yr}</text>')
    for idx_c, (iso, col) in enumerate(pg_cols):
        tid = next(k for k in eda["tensors"] if k.startswith(f"{iso}_PARLGOV_COMPETITION"))
        tobj = eda["tensors"][tid]
        pts = [(mx_a(t), my_a(v)) for t, v in zip(tobj["t_years"], tobj["channels"]["enp_votes"]["series"]["raw"])]
        el.append(_svg_polyline(pts, col, 2.2))
        for x, y in pts:
            el.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.8" fill="{col}"/>')
        el.append(f'<text x="{ax0+18+idx_c*95}" y="{ay0+38}" font-size="11" font-weight="700" fill="{col}">● {iso} (n={tobj["n_obs"]})</text>')

    # Panel B: USA Stock vs Flow (z_Voteview House vs z_VDEM_IDEOL vdem_econ_lr)
    bx0, by0, bx1, by1 = 675, 90, 1245, 405
    el.append(f'<rect x="{bx0}" y="{by0}" width="{bx1-bx0}" height="{by1-by0}" fill="{PAL["panel"]}" stroke="{PAL["grid"]}"/>')
    vv = eda["tensors"]["USA_VOTEVIEW_HOUSE_S1DEV_S1"]
    vd = eda["tensors"]["USA_VDEM_IDEOL_S1DEV_S1"]
    r_vv_vd = eda["usa_thermostat_analysis"]["voteview_full_s1_1945_1995"]["corr_house_center_vs_vdem_econ_lr"]
    el.append(f'<text x="{bx0+10}" y="{by0+20}" font-size="13" font-weight="700" fill="{PAL["text"]}">B. USA Flujo (Voteview) vs. Stock (VDEM_IDEOL), r={r_vv_vd:+.2f}</text>')
    vv_x = np.asarray(vv["channels"]["house_lr_center"]["series"]["raw"], dtype=float)
    vd_x = np.asarray(vd["channels"]["vdem_econ_lr"]["series"]["raw"], dtype=float)
    zv = (vv_x - np.mean(vv_x)) / np.std(vv_x, ddof=1)
    zd = (vd_x - np.mean(vd_x)) / np.std(vd_x, ddof=1)
    mx_b = _linear_mapper(1944.0, 1996.0, bx0 + 18, bx1 - 18)
    my_b = _linear_mapper(-2.5, 2.5, by1 - 28, by0 + 42)
    for yv in [-2, -1, 0, 1, 2]:
        yp = my_b(yv)
        el.append(f'<line x1="{bx0+14}" y1="{yp:.1f}" x2="{bx1-14}" y2="{yp:.1f}" stroke="{PAL["axis"] if yv==0 else PAL["grid"]}" stroke-width="{1.1 if yv==0 else 0.8}"/>')
        el.append(f'<text x="{bx0-6}" y="{yp+3.5:.1f}" font-size="10" text-anchor="end" fill="{PAL["muted"]}">{yv:+d}</text>')
    for yr in range(1945, 1996, 5):
        el.append(f'<text x="{mx_b(yr):.1f}" y="{by1-10}" font-size="10" text-anchor="middle" fill="{PAL["muted"]}">{yr}</text>')
    el.append(_svg_polyline([(mx_b(t), my_b(v)) for t, v in zip(vv["t_years"], zv)], PAL["orange"], 2.3))
    el.append(_svg_polyline([(mx_b(t), my_b(v)) for t, v in zip(vd["t_years"], zd)], PAL["teal"], 2.3))
    el.append(f'<text x="{bx0+18}" y="{by0+38}" font-size="11" font-weight="700" fill="{PAL["orange"]}">— Voteview House (Flat=0%, 26 únicos)</text>')
    el.append(f'<text x="{bx0+275}" y="{by0+38}" font-size="11" font-weight="700" fill="{PAL["teal"]}">— V-Dem econ_lr (Flat=90%, 6 únicos)</text>')

    # Panel C (Bottom Left): SWE_VDEM_INST M6 Logit raw vs unbounded
    cx0, cy0, cx1, cy1 = 70, 445, 625, 745
    el.append(f'<rect x="{cx0}" y="{cy0}" width="{cx1-cx0}" height="{cy1-cy0}" fill="{PAL["panel"]}" stroke="{PAL["grid"]}"/>')
    sw = eda["tensors"]["SWE_VDEM_INST_S1DEV_S1"]
    sw_ch = sw["channels"]["v2x_polyarchy"]
    el.append(f'<text x="{cx0+10}" y="{cy0+20}" font-size="13" font-weight="700" fill="{PAL["text"]}">C. Descompresión M6 Logit en SWE_VDEM_INST (Boundary_Mass={sw_ch["m6_boundary_mass"]*100:.1f}%)</text>')
    mx_c = _linear_mapper(1944.0, 1996.0, cx0 + 18, cx1 - 18)
    raw_s = np.asarray(sw_ch["series"]["raw"], dtype=float)
    unb_s = np.asarray(sw_ch["series"]["unbounded"], dtype=float)
    z_sr = (raw_s - np.min(raw_s)) / max(np.max(raw_s) - np.min(raw_s), 1e-9)
    z_su = (unb_s - np.min(unb_s)) / max(np.max(unb_s) - np.min(unb_s), 1e-9)
    my_c = _linear_mapper(-0.1, 1.1, cy1 - 28, cy0 + 44)
    for yr in range(1945, 1996, 5):
        el.append(f'<text x="{mx_c(yr):.1f}" y="{cy1-10}" font-size="10" text-anchor="middle" fill="{PAL["muted"]}">{yr}</text>')
    el.append(_svg_polyline([(mx_c(t), my_c(v)) for t, v in zip(sw["t_years"], z_sr)], PAL["axis"], 2.0, "5,3"))
    el.append(_svg_polyline([(mx_c(t), my_c(v)) for t, v in zip(sw["t_years"], z_su)], PAL["purple"], 2.3))
    el.append(f'<text x="{cx0+18}" y="{cy0+38}" font-size="11" fill="{PAL["muted"]}">--- Raw [0,1] normalizado ([{sw_ch["min"]:.3f}, {sw_ch["max"]:.3f}])</text>')
    el.append(f'<text x="{cx0+305}" y="{cy0+38}" font-size="11" font-weight="700" fill="{PAL["purple"]}">— Unbounded Logit (descomprime frontera)</text>')

    # Panel D (Bottom Right): Comparación Range/mean_SE y SNR en canales S1_DEV
    dx0, dy0, dx1, dy1 = 675, 445, 1245, 745
    el.append(f'<rect x="{dx0}" y="{dy0}" width="{dx1-dx0}" height="{dy1-dy0}" fill="{PAL["panel"]}" stroke="{PAL["grid"]}"/>')
    el.append(f'<text x="{dx0+10}" y="{dy0+20}" font-size="13" font-weight="700" fill="{PAL["text"]}">D. Amplitud vs. Incertidumbre: Range / mean(se_t) en canales con SE</text>')
    bars = []
    for tid in sorted(eda["tensors"].keys()):
        tobj = eda["tensors"][tid]
        for chn, chd in tobj["channels"].items():
            if chd["range_to_mean_se_ratio"] is not None:
                short = f"{tobj['country_iso3']} {chn.replace('house_','VV:').replace('vdem_','VD:').replace('v2x_','VD:').replace('v2cacamps','VD:camps')}"
                bars.append((short, chd["range_to_mean_se_ratio"], tobj["tensor_family"]))
    bars.sort(key=lambda x: x[1], reverse=True)
    bmx = _linear_mapper(0.0, max(b[1] for b in bars) * 1.1, dx0 + 145, dx1 - 45)
    for i, (lbl, val, fam) in enumerate(bars):
        by = dy0 + 38 + i * 19
        bw = bmx(val) - (dx0 + 145)
        col = PAL["orange"] if "VOTEVIEW" in fam or "THERMOSTAT" in fam else PAL["teal"]
        el.append(f'<text x="{dx0+138}" y="{by+10}" font-size="9.5" text-anchor="end" fill="{PAL["text"]}">{lbl}</text>')
        el.append(f'<rect x="{dx0+145}" y="{by}" width="{bw:.1f}" height="13" fill="{col}" opacity="0.85" rx="2"/>')
        el.append(f'<text x="{dx0+150+bw:.1f}" y="{by+10}" font-size="9.5" font-weight="600" fill="{PAL["muted"]}">{val:.1f}x</text>')

    el.append("</svg>")
    _write_svg_checked(out_path, "\n".join(el))


def build_fig4_diagnostic_matrix(out_path: Path, eda: Dict[str, Any]) -> None:
    rows = []
    for tid in sorted(eda["tensors"].keys()):
        t = eda["tensors"][tid]
        cnames = list(t["channels"].keys())
        ch0 = t["channels"][cnames[0]]
        ch1 = t["channels"][cnames[1]]
        rows.append((tid, t, ch0, ch1))

    W, H = 1280, 620
    el: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Segoe UI, Arial, sans-serif">',
        f'<rect width="{W}" height="{H}" fill="{PAL["bg"]}"/>',
        f'<text x="35" y="32" font-size="18" font-weight="700" fill="{PAL["text"]}">Fig. 4 — Matriz Diagnóstica Completa de los 16 Tensores S1_DEV (Gate 1 v1.1)</text>',
        f'<text x="35" y="53" font-size="12" fill="{PAL["muted"]}">Comparación directa de tamaño muestral (N_obs), saltos reales (N_saltos ch0/ch1), grados de libertad (N_eff), Flatline % y Kurtosis de derivadas (Raw → Weak W5)</text>',
    ]

    cols_x = [35, 345, 425, 505, 600, 695, 795, 925, 1075, 1185]
    headers = ["spell_id", "Veredicto", "N_obs", "N_eff_raw", "Flat ch0/ch1", "Saltos ch0/ch1", "Kurt ch0 (Raw→W5)", "Kurt ch1 (Raw→W5)", "Top3 E% ch0", "Shocks"]
    hy = 82
    el.append(f'<rect x="30" y="{hy-16}" width="{W-60}" height="24" fill="#e2e8f0" rx="3"/>')
    for hx, htxt in zip(cols_x, headers):
        el.append(f'<text x="{hx}" y="{hy}" font-size="11" font-weight="700" fill="{PAL["text"]}">{htxt}</text>')

    for idx, (tid, t, c0, c1) in enumerate(rows):
        ry = 112 + idx * 30
        if idx % 2 == 1:
            el.append(f'<rect x="30" y="{ry-16}" width="{W-60}" height="26" fill="#f8fafc"/>')
        vcol = PAL["green"] if t["verdict"] == "ESPECTRAL" else PAL["amber"]
        k0_r = _fmt_num(c0["dxdt_excess_kurtosis"]) if c0["dxdt_excess_kurtosis"] is not None else "—"
        k0_w = _fmt_num(c0["weak_form_wsindy"]["w5"]["excess_kurtosis"]) if c0["weak_form_wsindy"]["w5"]["excess_kurtosis"] is not None else "—"
        k1_r = _fmt_num(c1["dxdt_excess_kurtosis"]) if c1["dxdt_excess_kurtosis"] is not None else "—"
        k1_w = _fmt_num(c1["weak_form_wsindy"]["w5"]["excess_kurtosis"]) if c1["weak_form_wsindy"]["w5"]["excess_kurtosis"] is not None else "—"
        vals = [
            tid.replace("_S1DEV", ""),
            t["verdict"],
            str(t["n_obs"]),
            f"{t['min_n_eff_raw']:.2f}",
            f"{c0['flatline_ratio']*100:.0f}% / {c1['flatline_ratio']*100:.0f}%",
            f"{c0['n_nonzero_jumps']} / {c1['n_nonzero_jumps']}",
            f"{k0_r} → {k0_w}",
            f"{k1_r} → {k1_w}",
            f"{c0['jump_energy_top3_pct']:.1f}%",
            f"{t['shocks']['any_shock_obs_n']} ({len(t['shocks']['shock_years'])})",
        ]
        for j, (cx, val) in enumerate(zip(cols_x, vals)):
            fc = vcol if j == 1 else (PAL["red"] if j == 4 and (c0["flatline_ratio"] >= 0.75 or c1["flatline_ratio"] >= 0.75) else PAL["text"])
            fw = "700" if j in (0, 1) else "400"
            el.append(f'<text x="{cx}" y="{ry}" font-size="10.5" font-weight="{fw}" fill="{fc}">{_esc(val)}</text>')

    el.append("</svg>")
    _write_svg_checked(out_path, "\n".join(el))


def main() -> None:
    root = Path(__file__).resolve().parents[3]
    splits_manifest_path = root / "data" / "canonical" / "splits_manifest.json"
    splits_sha_path = root / "data" / "canonical" / "splits_manifest.sha256"

    sha_line = splits_sha_path.read_text(encoding="utf-8").strip().split()[0]
    if not sha_line.startswith("376d2150"):
        raise RuntimeError(f"splits_manifest.sha256 inesperado: {sha_line}")

    manifest = json.loads(splits_manifest_path.read_text(encoding="utf-8"))
    npz_rels = sorted([r for r in manifest.get("s1_dev_relpaths", []) if r.endswith(".npz")])
    if len(npz_rels) != 16:
        raise RuntimeError(f"Se esperaban 16 tensores S1_DEV, encontrados {len(npz_rels)}")

    loaded_raw: Dict[str, Dict[str, Any]] = {}
    tensor_reports: Dict[str, Any] = {}

    for rel in npz_rels:
        bundle = load_for_gate(
            "G2",
            root / rel,
            manifest_path=splits_manifest_path,
            project_root=root,
        )
        meta = bundle["metadata"]
        arr = bundle["arrays"]
        iso = str(meta["country_iso3"])
        yr = np.asarray(arr["year_ref"], dtype=np.int32)
        t_y = np.asarray(arr["t_years"], dtype=np.float64)
        s_raw = np.asarray(arr["state_raw"], dtype=np.float64)
        s_unb = np.asarray(arr["state_unbounded"], dtype=np.float64)
        s_se = np.asarray(arr["state_se"], dtype=np.float64)
        flags = np.asarray(arr["exog_shock_flag"], dtype=np.uint8)

        # Aserciones estrictas anti-contaminación
        assert iso in S1_DEV_SET, f"ISO prohibido: {iso}"
        assert len(yr) > 0 and int(np.min(yr)) >= S1_DEV_YEAR_MIN and int(np.max(yr)) <= S1_DEV_YEAR_MAX
        assert np.all(np.diff(t_y) > 0.0), f"t_years no creciente en {rel}"
        assert np.all(np.isfinite(s_raw)) and np.all(np.isfinite(s_unb))

        sid = str(meta["spell_id"])
        loaded_raw[sid] = {
            "meta": meta,
            "t_years": t_y,
            "year_ref": yr,
            "state_raw": s_raw,
            "state_unbounded": s_unb,
            "state_se": s_se,
            "exog_shock_flag": flags,
        }

        q = meta["quality"]
        ch_names = list(meta["channel_names"])
        ch_dict: Dict[str, Any] = {}
        for j, cname in enumerate(ch_names):
            ch_dict[cname] = analyze_channel_s1(
                t_y, yr, s_raw[:, j], s_unb[:, j], s_se[:, j], flags,
                cname, q["m5"]["by_channel"][cname], q["m6"]["by_channel"][cname],
            )

        shock_years = [int(yr[i]) for i in range(len(yr)) if int(flags[i]) > 0]
        tensor_reports[sid] = {
            "relpath": rel,
            "country_iso3": iso,
            "tensor_family": meta["tensor_family"],
            "clock_type": meta["clock_type"],
            "causal_class": meta["causal_class"],
            "is_ideology_primary": bool(meta["is_ideology_primary"]),
            "convergence_status": meta["convergence_status"],
            "year_start": int(meta["year_start"]),
            "year_end": int(meta["year_end"]),
            "n_obs": int(q["m1"]["n_obs"]),
            "span_yr": float(q["m1"]["span_yr"]),
            "verdict": q["verdict"],
            "min_snr_db": q["m5"]["min_snr_db"],
            "min_n_eff_raw": q["m5"]["min_n_eff_raw"],
            "min_n_eff_used": q["m5"]["min_n_eff_used"],
            "t_years": [round(float(v), 5) for v in t_y],
            "year_ref": [int(v) for v in yr],
            "exog_shock_flag": [int(v) for v in flags],
            "shocks": {
                "any_shock_obs_n": int(np.sum(flags > 0)),
                "bit0_global_n": int(np.sum((flags & 1) > 0)),
                "bit1_recession_n": int(np.sum((flags & 2) > 0)),
                "bit2_conflict_n": int(np.sum((flags & 4) > 0)),
                "bit3_rc_transition_n": int(np.sum((flags & 8) > 0)),
                "shock_years": shock_years,
            },
            "channels": ch_dict,
        }

    usa_thermostat = analyze_usa_thermostat(loaded_raw)

    eda_payload = {
        "generated_at_utc": dt_mod.datetime.now(dt_mod.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "gate_loader": "etl.core.splits.load_for_gate('G2')",
        "splits_manifest_sha256": sha_line,
        "s1_dev_tensors_loaded_n": len(tensor_reports),
        "s1_dev_countries": sorted(S1_DEV_SET),
        "s1_dev_year_bounds": [S1_DEV_YEAR_MIN, S1_DEV_YEAR_MAX],
        "tensors": tensor_reports,
        "usa_thermostat_analysis": usa_thermostat,
    }

    out_json = root / "reports" / "data_steward" / "artifacts" / "eda_s1_dev_v1_1.json"
    eda_sha = write_strict_json(out_json, eda_payload)

    fig_dir = root / "reports" / "data_steward" / "figures"
    build_fig1_usa_thermostat(fig_dir / "fig1_usa_thermostat_and_voteview.svg", eda_payload)
    build_fig2_vdem_plateaus_and_derivatives(fig_dir / "fig2_vdem_ideol_plateaus_and_derivatives.svg", eda_payload)
    build_fig3_stock_vs_flow_and_parlgov(fig_dir / "fig3_s1_dev_stock_vs_flow_and_parlgov.svg", eda_payload)
    build_fig4_diagnostic_matrix(fig_dir / "fig4_s1_dev_16tensors_diagnostic_matrix.svg", eda_payload)

    print(f"OK: EDA S1_DEV JSON ({eda_sha[:12]}...) + 4 SVGs written.")


if __name__ == "__main__":
    main()
