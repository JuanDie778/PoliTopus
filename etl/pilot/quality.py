"""Auditoría automática de las métricas de calidad M1–M6 (DATA_QUALITY_SPEC v0.1)."""

from __future__ import annotations

import math
from typing import Any, Dict, Optional, Sequence, Tuple

import numpy as np


def collapse_joint_locf(
    t_years: np.ndarray,
    state_raw: np.ndarray,
    state_se: Optional[np.ndarray] = None,
    exog_flags: Optional[np.ndarray] = None,
    *,
    tol: float = 1e-12,
    trigger_ratio: float = 0.25,
) -> Dict[str, Any]:
    """
    Evalúa M3 sobre un tensor multicanal `(N, D)` y aplica colapso de escalones LOCF
    ÚNICAMENTE en los instantes donde TODOS los canales permanecen simultáneamente
    planos (`|ΔX_{i,j}| <= tol` para todo `j`), preservando la alineación exacta de `t_years`.
    """
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    x = np.ascontiguousarray(state_raw, dtype=np.float64)
    if x.ndim == 1:
        x = x.reshape(-1, 1)

    n_raw, n_ch = x.shape
    if len(t) != n_raw:
        raise ValueError("Longitud incompatible entre t_years y state_raw.")

    se_arr = (
        np.ascontiguousarray(state_se, dtype=np.float64)
        if state_se is not None
        else np.full_like(x, np.nan, dtype=np.float64)
    )
    fl_arr = (
        np.ascontiguousarray(exog_flags, dtype=np.uint8)
        if exog_flags is not None
        else np.zeros(n_raw, dtype=np.uint8)
    )

    if n_raw < 2:
        return {
            "t_years": t,
            "state_raw": x,
            "state_se": se_arr,
            "exog_flags": fl_arr,
            "n_raw": int(n_raw),
            "n_after_collapse": int(n_raw),
            "collapsed_count": 0,
            "collapse_applied": False,
            "flatline_ratio_by_channel": [0.0] * n_ch,
            "joint_flatline_ratio": 0.0,
        }

    dx = np.abs(np.diff(x, axis=0))
    flat_by_ch = dx <= float(tol)
    ch_ratios = [float(np.mean(flat_by_ch[:, j])) for j in range(n_ch)]
    joint_flat = np.all(flat_by_ch, axis=1)
    joint_ratio = float(np.mean(joint_flat))

    # Se activa el colapso cuando hay arrastre LOCF relevante (> 0.25) y existen filas conjuntamente planas
    should_collapse = (max(ch_ratios) > float(trigger_ratio) or joint_ratio > float(trigger_ratio)) and bool(
        np.any(joint_flat)
    )

    if should_collapse:
        keep_mask = np.concatenate(([True], ~joint_flat))
        t_out = np.ascontiguousarray(t[keep_mask], dtype=np.float64)
        x_out = np.ascontiguousarray(x[keep_mask], dtype=np.float64)
        se_out = np.ascontiguousarray(se_arr[keep_mask], dtype=np.float64)
        fl_out = np.ascontiguousarray(fl_arr[keep_mask], dtype=np.uint8)
    else:
        t_out = t
        x_out = x
        se_out = se_arr
        fl_out = fl_arr

    return {
        "t_years": t_out,
        "state_raw": x_out,
        "state_se": se_out,
        "exog_flags": fl_out,
        "n_raw": int(n_raw),
        "n_after_collapse": int(len(t_out)),
        "collapsed_count": int(n_raw - len(t_out)),
        "collapse_applied": bool(should_collapse),
        "flatline_ratio_by_channel": ch_ratios,
        "joint_flatline_ratio": joint_ratio,
    }


def m1_length(t_years: np.ndarray, *, t_ref_yr: float = 25.0) -> Dict[str, Any]:
    """M1: Longitud efectiva y resolución orbital respecto a escala de referencia `t_ref_yr`."""
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    n_obs = int(len(t))
    span_yr = float(t[-1] - t[0]) if n_obs >= 2 else 0.0
    r_cycles = float(span_yr / max(t_ref_yr, 1e-12))

    if span_yr >= 50.0 and n_obs >= 20:
        tier = "ESPECTRAL"
    elif span_yr >= 25.0 and n_obs >= 12:
        tier = "PANEL"
    else:
        tier = "RECHAZADO"

    return {
        "n_obs": n_obs,
        "span_yr": round(span_yr, 4),
        "r_cycles_25yr": round(r_cycles, 4),
        "m1_tier": tier,
    }


def m2_clock(t_years: np.ndarray) -> Dict[str, Any]:
    """M2: Regularidad temporal `CV_dt` y brecha máxima interna `Max_Gap_yr`."""
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    if len(t) < 2:
        return {
            "mean_dt_yr": 0.0,
            "std_dt_yr": 0.0,
            "cv_dt": 0.0,
            "max_gap_yr": 0.0,
            "grid_class": "degenerate",
        }
    dt = np.diff(t)
    mean_dt = float(np.mean(dt))
    std_dt = float(np.std(dt))
    cv_dt = float(std_dt / max(mean_dt, 1e-12))
    max_gap = float(np.max(dt))
    grid_class = "uniform" if cv_dt < 0.05 else "irregular"
    return {
        "mean_dt_yr": round(mean_dt, 4),
        "std_dt_yr": round(std_dt, 4),
        "cv_dt": round(cv_dt, 4),
        "max_gap_yr": round(max_gap, 4),
        "grid_class": grid_class,
    }


def compute_linear_artifact_ratio_1d(
    t_years: np.ndarray,
    values: np.ndarray,
    *,
    flat_tol: float = 1e-12,
    slope_tol: float = 1e-10,
) -> float:
    """Fracción de ternas consecutivas colineales no planas (delator de interpolación lineal)."""
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    x = np.ascontiguousarray(values, dtype=np.float64)
    n = len(t)
    if n < 3:
        return 0.0

    dt_left = t[1:-1] - t[:-2]
    dt_right = t[2:] - t[1:-1]
    dx_left = x[1:-1] - x[:-2]
    dx_right = x[2:] - x[1:-1]

    both_flat = (np.abs(dx_left) <= flat_tol) & (np.abs(dx_right) <= flat_tol)
    s_left = dx_left / np.maximum(dt_left, 1e-12)
    s_right = dx_right / np.maximum(dt_right, 1e-12)

    is_linear_ramp = (~both_flat) & (np.abs(s_right - s_left) <= slope_tol)
    return float(np.mean(is_linear_ramp))


def m3_purity(t_raw: np.ndarray, x_raw: np.ndarray) -> Dict[str, Any]:
    """M3: Pureza observacional antes y después del colapso conjunto de escalones LOCF."""
    col = collapse_joint_locf(t_raw, x_raw)
    x_mat = np.ascontiguousarray(x_raw, dtype=np.float64)
    if x_mat.ndim == 1:
        x_mat = x_mat.reshape(-1, 1)

    lin_ratios = [
        round(compute_linear_artifact_ratio_1d(t_raw, x_mat[:, j]), 6)
        for j in range(x_mat.shape[1])
    ]
    max_lin = max(lin_ratios) if lin_ratios else 0.0

    # Tras colapso conjunto, volver a medir flatline residual por canal (si solo 1 canal era escalón)
    x_post = col["state_raw"]
    if len(x_post) >= 2:
        post_flat = [
            round(float(np.mean(np.abs(np.diff(x_post[:, j])) <= 1e-12)), 4)
            for j in range(x_post.shape[1])
        ]
    else:
        post_flat = [0.0] * x_post.shape[1]

    return {
        "n_raw": col["n_raw"],
        "n_obs_post_m3": col["n_after_collapse"],
        "collapsed_count": col["collapsed_count"],
        "collapse_applied": col["collapse_applied"],
        "flatline_ratio_raw_by_ch": [round(v, 4) for v in col["flatline_ratio_by_channel"]],
        "joint_flatline_ratio_raw": round(col["joint_flatline_ratio"], 4),
        "flatline_ratio_post_by_ch": post_flat,
        "linear_artifact_ratio_by_ch": lin_ratios,
        "m3_pass": bool(max_lin <= 0.05),
    }


def m5_snr_neff_1d(t_years: np.ndarray, values: np.ndarray) -> Dict[str, float]:
    """
    M5 univariante:
      - Varianza de ruido por diferencias de segundo orden en malla arbitraria (GSJS 1986).
      - Grados de libertad efectivos de Bretherton: `N_eff = N * (1 - rho1) / (1 + rho1)`.
    """
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    x = np.ascontiguousarray(values, dtype=np.float64)
    n = len(x)
    if n < 4:
        return {"snr_db": 0.0, "rho1": 0.0, "n_eff": float(n), "var_total": 0.0, "var_noise": 0.0}

    var_total = float(np.var(x, ddof=1))
    span_2 = np.maximum(t[2:] - t[:-2], 1e-12)
    a_w = (t[2:] - t[1:-1]) / span_2
    b_w = (t[1:-1] - t[:-2]) / span_2
    pseudo_res = a_w * x[:-2] + b_w * x[2:] - x[1:-1]
    norm_denom = a_w * a_w + b_w * b_w + 1.0
    var_noise = float(np.mean((pseudo_res * pseudo_res) / norm_denom))

    sig_struct = max(var_total - var_noise, 1e-12)
    snr_db = 10.0 * math.log10(sig_struct / max(var_noise, 1e-12))

    x_prev = x[:-1] - float(np.mean(x[:-1]))
    x_next = x[1:] - float(np.mean(x[1:]))
    denom_r = math.sqrt(float(np.dot(x_prev, x_prev) * np.dot(x_next, x_next)))
    raw_rho1 = float(np.dot(x_prev, x_next) / denom_r) if denom_r > 1e-15 else 0.0
    rho1_eff = float(np.clip(raw_rho1, 0.0, 0.98))
    n_eff = float(n) * (1.0 - rho1_eff) / (1.0 + rho1_eff)

    return {
        "snr_db": round(snr_db, 3),
        "rho1": round(raw_rho1, 4),
        "n_eff": round(n_eff, 2),
        "var_total": round(var_total, 6),
        "var_noise": round(var_noise, 6),
    }


def smithson_verkuilen_logit(
    values: np.ndarray,
    lower: float,
    upper: float,
) -> np.ndarray:
    """Transformación logit reescalada de Smithson-Verkuilen hacia R sin infinitos en {a, b}."""
    x = np.ascontiguousarray(values, dtype=np.float64)
    n = max(len(x), 2)
    span = float(upper - lower)
    if span <= 0.0:
        raise ValueError("El soporte [lower, upper] requiere upper > lower.")
    p_unit = np.clip((x - float(lower)) / span, 0.0, 1.0)
    p_shrunk = ((n - 1.0) / float(n)) * p_unit + 1.0 / (2.0 * float(n))
    return np.ascontiguousarray(np.log(p_shrunk / (1.0 - p_shrunk)), dtype=np.float64)


def m6_boundary_1d(
    values: np.ndarray,
    bounds: Optional[Tuple[float, float]],
) -> Tuple[Dict[str, Any], np.ndarray]:
    """Evalúa M6 sobre un canal y devuelve su metadato más la serie en soporte libre R."""
    x = np.ascontiguousarray(values, dtype=np.float64)
    if bounds is None:
        return (
            {
                "is_bounded": False,
                "bounds": None,
                "boundary_mass": None,
                "logit_applied": False,
            },
            x.copy(),
        )

    lo, hi = float(bounds[0]), float(bounds[1])
    span = hi - lo
    low_cut = lo + 0.05 * span
    high_cut = hi - 0.05 * span
    b_mass = float(np.mean((x <= low_cut) | (x >= high_cut))) if len(x) > 0 else 0.0
    apply_logit = bool(b_mass > 0.10)
    u_out = smithson_verkuilen_logit(x, lo, hi) if apply_logit else x.copy()
    return (
        {
            "is_bounded": True,
            "bounds": [lo, hi],
            "boundary_mass": round(b_mass, 4),
            "logit_applied": apply_logit,
        },
        u_out,
    )


def evaluate_spell_quality(
    t_raw: np.ndarray,
    state_raw: np.ndarray,
    state_se: np.ndarray,
    exog_flags: np.ndarray,
    *,
    channel_names: Sequence[str],
    channel_bounds: Sequence[Optional[Tuple[float, float]]],
    causal_class: str,
    causal_note: str,
    se_kind: str,
) -> Tuple[Dict[str, Any], Dict[str, np.ndarray]]:
    """
    Ejecuta la batería completa M1–M6 sobre un spell de D canales:
      1. Evalúa M3 y colapsa escalones conjuntos (solo si ambos canales están planos a la vez).
      2. Calcula M1, M2, M4, M5 y M6 sobre el tensor saneado.
      3. Determina el veredicto global del spell (`ESPECTRAL | PANEL | RECHAZADO`).
    """
    col = collapse_joint_locf(t_raw, state_raw, state_se, exog_flags)
    t_clean = col["t_years"]
    x_clean = col["state_raw"]
    se_clean = col["state_se"]
    fl_clean = col["exog_flags"]

    m3_info = m3_purity(t_raw, state_raw)
    m1_info = m1_length(t_clean)
    m2_info = m2_clock(t_clean)

    n_ch = x_clean.shape[1]
    m5_by_ch: Dict[str, Any] = {}
    m6_by_ch: Dict[str, Any] = {}
    u_cols = []
    min_snr = math.inf
    min_neff = math.inf

    for j in range(n_ch):
        ch_name = channel_names[j]
        s5 = m5_snr_neff_1d(t_clean, x_clean[:, j])
        m5_by_ch[ch_name] = s5
        min_snr = min(min_snr, s5["snr_db"])
        min_neff = min(min_neff, s5["n_eff"])

        s6, u_col = m6_boundary_1d(x_clean[:, j], channel_bounds[j])
        m6_by_ch[ch_name] = s6
        u_cols.append(u_col)

    u_clean = np.ascontiguousarray(np.column_stack(u_cols), dtype=np.float64)
    se_avail_pct = [
        round(float(np.mean(np.isfinite(se_clean[:, j]))) * 100.0, 1) if len(se_clean) > 0 else 0.0
        for j in range(n_ch)
    ]

    # Veredicto global combinando M1, M3 y M5 (SNR >= 0 dB)
    if not m3_info["m3_pass"] or min_snr < 0.0 or m1_info["m1_tier"] == "RECHAZADO":
        verdict = "RECHAZADO"
    else:
        verdict = m1_info["m1_tier"]

    metrics = {
        "m1": m1_info,
        "m2": m2_info,
        "m3": m3_info,
        "m4": {
            "causal_class": causal_class,
            "causal_note": causal_note,
        },
        "m5": {
            "by_channel": m5_by_ch,
            "min_snr_db": round(float(min_snr), 3),
            "min_n_eff": round(float(min_neff), 2),
        },
        "m6": {
            "by_channel": m6_by_ch,
        },
        "uncertainty": {
            "se_kind": se_kind,
            "se_finite_pct_by_ch": se_avail_pct,
        },
        "verdict": verdict,
    }
    arrays = {
        "t_years": t_clean,
        "state_raw": x_clean,
        "state_unbounded": u_clean,
        "state_se": se_clean,
        "exog_shock_flag": fl_clean,
    }
    return metrics, arrays
