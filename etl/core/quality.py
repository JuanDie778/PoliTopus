"""Auditoría automática de las métricas de calidad M1–M6 (DATA_QUALITY_SPEC v1.1)."""

from __future__ import annotations

import math
from typing import Any, Dict, Optional, Sequence, Tuple

import numpy as np

from etl.core.spells import GAP_LIMIT_BY_CLOCK


def collapse_joint_locf_v1(
    t_years: np.ndarray,
    year_ref: np.ndarray,
    state_raw: np.ndarray,
    state_se: Optional[np.ndarray] = None,
    exog_flags: Optional[np.ndarray] = None,
    *,
    step_hold_by_design: bool,
    tol: float = 1e-12,
    trigger_ratio: float = 0.25,
) -> Dict[str, Any]:
    """
    Evalúa M3 v1.0:
      - Calcula siempre `flatline_ratio` por canal y conjunto.
      - Solo aplica colapso conjunto LOCF cuando `step_hold_by_design=True` y todos los canales
        están simultáneamente planos (`max_j |ΔX_{i,j}| <= tol`), preservando alineación.
      - Si `step_hold_by_design=False` (ej. V-Dem anual), preserva mesetas genuinas y activa
        `channel_step_warning=True` cuando algún canal supera `Flatline_Ratio > 0.25`.
    """
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    y = np.ascontiguousarray(year_ref, dtype=np.int32)
    x = np.ascontiguousarray(state_raw, dtype=np.float64)
    if x.ndim == 1:
        x = x.reshape(-1, 1)

    n_raw, n_ch = x.shape
    if len(t) != n_raw or len(y) != n_raw:
        raise ValueError("Longitud incompatible entre t_years, year_ref y state_raw.")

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
            "year_ref": y,
            "state_raw": x,
            "state_se": se_arr,
            "exog_flags": fl_arr,
            "n_raw": int(n_raw),
            "n_after_collapse": int(n_raw),
            "collapsed_count": 0,
            "collapse_applied": False,
            "step_hold_by_design": bool(step_hold_by_design),
            "channel_step_warning": False,
            "flatline_ratio_by_channel": [0.0] * n_ch,
            "joint_flatline_ratio": 0.0,
        }

    dx = np.abs(np.diff(x, axis=0))
    flat_by_ch = dx <= float(tol)
    ch_ratios = [float(np.mean(flat_by_ch[:, j])) for j in range(n_ch)]
    joint_flat = np.all(flat_by_ch, axis=1)
    joint_ratio = float(np.mean(joint_flat))
    max_ch_flat = max(ch_ratios) if ch_ratios else 0.0

    should_collapse = (
        bool(step_hold_by_design)
        and (max_ch_flat > float(trigger_ratio) or joint_ratio > float(trigger_ratio))
        and bool(np.any(joint_flat))
    )
    step_warning = (not bool(step_hold_by_design)) and (max_ch_flat > float(trigger_ratio))

    if should_collapse:
        keep_mask = np.concatenate(([True], ~joint_flat))
        t_out = np.ascontiguousarray(t[keep_mask], dtype=np.float64)
        y_out = np.ascontiguousarray(y[keep_mask], dtype=np.int32)
        x_out = np.ascontiguousarray(x[keep_mask], dtype=np.float64)
        se_out = np.ascontiguousarray(se_arr[keep_mask], dtype=np.float64)
        fl_out = np.ascontiguousarray(fl_arr[keep_mask], dtype=np.uint8)
    else:
        t_out = t
        y_out = y
        x_out = x
        se_out = se_arr
        fl_out = fl_arr

    return {
        "t_years": t_out,
        "year_ref": y_out,
        "state_raw": x_out,
        "state_se": se_out,
        "exog_flags": fl_out,
        "n_raw": int(n_raw),
        "n_after_collapse": int(len(t_out)),
        "collapsed_count": int(n_raw - len(t_out)),
        "collapse_applied": bool(should_collapse),
        "step_hold_by_design": bool(step_hold_by_design),
        "channel_step_warning": bool(step_warning),
        "flatline_ratio_by_channel": ch_ratios,
        "joint_flatline_ratio": joint_ratio,
    }


def m1_length_v1(t_years: np.ndarray, *, clock: str, t_ref_yr: float = 25.0) -> Dict[str, Any]:
    """
    M1 v1.2:
      - `ESPECTRAL`: `Span_yr >= 45.0` y (`N_obs >= 120` en quarterly | `N_obs >= 45` en annual | `N_obs >= 14` en biennial/electoral).
      - `PANEL`: `Span_yr >= 25.0` y (`N_obs >= 40` en quarterly | `N_obs >= 10` en annual/biennial/electoral).
    """
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    n_obs = int(len(t))
    span_yr = float(t[-1] - t[0]) if n_obs >= 2 else 0.0
    r_cycles = float(span_yr / max(t_ref_yr, 1e-12))

    if clock == "quarterly":
        min_top_n, min_pan_n = 120, 40
    elif clock == "annual":
        min_top_n, min_pan_n = 45, 10
    else:
        min_top_n, min_pan_n = 14, 10

    if span_yr >= 45.0 and n_obs >= min_top_n:
        tier = "ESPECTRAL"
    elif span_yr >= 25.0 and n_obs >= min_pan_n:
        tier = "PANEL"
    else:
        tier = "RECHAZADO"

    return {
        "n_obs": n_obs,
        "span_yr": round(span_yr, 4),
        "r_cycles_25yr": round(r_cycles, 4),
        "min_top_tier_n": int(min_top_n),
        "min_panel_n": int(min_pan_n),
        "m1_tier": tier,
    }


def m2_clock_v1(t_years: np.ndarray, *, clock: str) -> Dict[str, Any]:
    """M2 v1.0: `CV_dt`, `Max_Gap_yr` y verificación contra `Gap_Limit` (`3.0 / 6.0 / 8.0`)."""
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    gap_lim = GAP_LIMIT_BY_CLOCK[clock]
    if len(t) < 2:
        return {
            "clock": clock,
            "gap_limit_yr": gap_lim,
            "mean_dt_yr": 0.0,
            "std_dt_yr": 0.0,
            "cv_dt": 0.0,
            "max_gap_yr": 0.0,
            "grid_class": "degenerate",
            "m2_gap_pass": False,
        }
    dt = np.diff(t)
    mean_dt = float(np.mean(dt))
    std_dt = float(np.std(dt))
    cv_dt = float(std_dt / max(mean_dt, 1e-12))
    max_gap = float(np.max(dt))
    grid_class = "uniform" if cv_dt < 0.05 else "irregular"
    return {
        "clock": clock,
        "gap_limit_yr": gap_lim,
        "mean_dt_yr": round(mean_dt, 4),
        "std_dt_yr": round(std_dt, 4),
        "cv_dt": round(cv_dt, 4),
        "max_gap_yr": round(max_gap, 4),
        "grid_class": grid_class,
        "m2_gap_pass": bool(max_gap <= gap_lim + 1e-9),
    }


def compute_linear_artifact_ratio_1d(
    t_years: np.ndarray,
    values: np.ndarray,
    *,
    flat_tol: float = 1e-12,
    slope_tol: float = 1e-10,
    quantization_quantum: float = 0.0,
) -> float:
    """Fracción de ternas consecutivas colineales no planas (delator de interpolación lineal).

    Si `quantization_quantum > 0.0` (ej. `0.001` para índices publicados con redondeo fijo
    a 3 decimales en V-Dem), las ternas de paso mínimo de 1-ULP (`|dx| <= quantization_quantum`)
    se excluyen como discretización de redondeo, manteniendo intacta la detección de rampas reales.
    """
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    x = np.ascontiguousarray(values, dtype=np.float64)
    if len(t) < 3:
        return 0.0

    dt_left = t[1:-1] - t[:-2]
    dt_right = t[2:] - t[1:-1]
    dx_left = x[1:-1] - x[:-2]
    dx_right = x[2:] - x[1:-1]

    both_flat = (np.abs(dx_left) <= flat_tol) & (np.abs(dx_right) <= flat_tol)
    s_left = dx_left / np.maximum(dt_left, 1e-12)
    s_right = dx_right / np.maximum(dt_right, 1e-12)

    is_linear_ramp = (~both_flat) & (np.abs(s_right - s_left) <= slope_tol)
    if float(quantization_quantum) > 0.0:
        q_lim = float(quantization_quantum) + 1e-12
        one_ulp = (np.abs(dx_left) <= q_lim) & (np.abs(dx_right) <= q_lim)
        is_linear_ramp = is_linear_ramp & (~one_ulp)
    return float(np.mean(is_linear_ramp))


def ols_detrend_1d(t_years: np.ndarray, values: np.ndarray) -> np.ndarray:
    """Remueve tendencia lineal OLS `x - (alpha + beta * t_years)` en float64."""
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    x = np.ascontiguousarray(values, dtype=np.float64)
    n = len(x)
    if n < 3:
        return x - float(np.mean(x)) if n > 0 else x.copy()
    t_c = t - float(np.mean(t))
    x_c = x - float(np.mean(x))
    denom = float(np.dot(t_c, t_c))
    beta = float(np.dot(t_c, x_c) / denom) if denom > 1e-15 else 0.0
    return np.ascontiguousarray(x_c - beta * t_c, dtype=np.float64)


def m5_snr_neff_1d_v1(
    t_years: np.ndarray,
    values: np.ndarray,
    se_values: Optional[np.ndarray] = None,
    *,
    se_semantics: str = "sampling_error",
    neff_floor: float = 2.0,
    clock: Optional[str] = None,
) -> Dict[str, Any]:
    """
    M5 v1.1 (DATA_QUALITY_SPEC v1.1 §2):
      (0) Filtro previo `DEGENERATE_CHANNEL`: rechaza si `Var(x) <= 1e-12` o `Flatline_Ratio >= 0.95`.
      (a) Jerarquía `SNR_dB` por `se_semantics ∈ {"sampling_error", "irt_level_se", "none"}`:
          1. `sampling_error` con `se_t` finito (`>= 50%` obs): `10 * log10(Var(x) / mean(se_t^2))` (`measurement_se`).
          2. Malla anual densa (`mean(dt) <= 1.0`) con `irt_level_se`, `none` o sin `se_t`: `GSJS` (`gsjs_temporal`).
          3. Malla gruesa (`mean(dt) > 1.0`) con `irt_level_se`: `NO_EVALUABLE` + bandera `IRT_LEVEL_SE_ONLY`.
          4. Malla gruesa sin `se_t`: `NO_EVALUABLE` (`coarse_clock_without_se`).
      (b) `N_eff` de Bretherton sobre `x_detrended = x - OLS_lineal(t_years)` con piso `>= 2.0`.
    """
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    x = np.ascontiguousarray(values, dtype=np.float64)
    n = len(x)
    if n < 2:
        used = max(float(n), float(neff_floor))
        return {
            "snr_db": None,
            "snr_status": "DEGENERATE_CHANNEL",
            "snr_method": "degenerate_zero_var",
            "se_semantics": se_semantics,
            "irt_level_se_only": False,
            "degenerate_reason": "var_le_1e-12",
            "flatline_ratio": 1.0,
            "rho1_detrended": 0.0,
            "n_eff_raw": float(n),
            "n_eff_used": used,
            "neff_floor_applied": bool(float(n) < float(neff_floor)),
            "var_total": 0.0,
            "var_noise": None,
        }

    var_total = float(np.var(x, ddof=1))
    flat_ratio = float(np.mean(np.abs(np.diff(x)) <= 1e-12))

    # Calcular N_eff incluso cuando es degenerado para trazabilidad completa
    x_det = ols_detrend_1d(t, x)
    if n >= 3:
        x_prev = x_det[:-1] - float(np.mean(x_det[:-1]))
        x_next = x_det[1:] - float(np.mean(x_det[1:]))
        denom_r = math.sqrt(float(np.dot(x_prev, x_prev) * np.dot(x_next, x_next)))
        raw_rho1 = float(np.dot(x_prev, x_next) / denom_r) if denom_r > 1e-15 else 0.0
    else:
        raw_rho1 = 0.0
    rho1_eff = float(np.clip(raw_rho1, 0.0, 0.98))
    n_eff_raw = float(n) * (1.0 - rho1_eff) / (1.0 + rho1_eff)
    floor_applied = bool(n_eff_raw < float(neff_floor))
    n_eff_used = max(n_eff_raw, float(neff_floor))

    zero_var = bool(var_total <= 1e-12)
    high_flat = bool(flat_ratio >= 0.95)
    if zero_var or high_flat:
        deg_reason = "var_le_1e-12" if zero_var else "flatline_ge_0.95"
        deg_method = "degenerate_zero_var" if zero_var else "degenerate_high_flatline"
        return {
            "snr_db": None,
            "snr_status": "DEGENERATE_CHANNEL",
            "snr_method": deg_method,
            "se_semantics": se_semantics,
            "irt_level_se_only": False,
            "degenerate_reason": deg_reason,
            "flatline_ratio": round(flat_ratio, 4),
            "rho1_detrended": round(raw_rho1, 4),
            "n_eff_raw": round(n_eff_raw, 3),
            "n_eff_used": round(n_eff_used, 3),
            "neff_floor_applied": floor_applied,
            "var_total": round(var_total, 8),
            "var_noise": None,
        }

    # [v1.2 P0-1] Evaluar n < 4 -> insufficient_n ANTES de cualquier rama de reloj o paso temporal
    if n < 4:
        return {
            "snr_db": None,
            "snr_status": "NO_EVALUABLE",
            "snr_method": "insufficient_n",
            "se_semantics": se_semantics,
            "irt_level_se_only": False,
            "degenerate_reason": None,
            "flatline_ratio": round(flat_ratio, 4),
            "rho1_detrended": round(raw_rho1, 4),
            "n_eff_raw": round(n_eff_raw, 3),
            "n_eff_used": round(n_eff_used, 3),
            "neff_floor_applied": floor_applied,
            "var_total": round(var_total, 6),
            "var_noise": None,
        }

    mean_dt = float(np.mean(np.diff(t)))

    finite_se = np.array([], dtype=np.float64)
    if se_semantics == "sampling_error" and se_values is not None:
        se_arr = np.asarray(se_values, dtype=np.float64)
        mask_se = np.isfinite(se_arr) & (se_arr >= 0.0)
        if int(np.sum(mask_se)) >= max(2, int(0.5 * n)):
            finite_se = se_arr[mask_se]

    snr_db: Optional[float]
    var_noise: Optional[float]
    irt_only = False

    dense_clock = (clock in {"annual", "quarterly"}) or (mean_dt <= 1.05)

    if se_semantics == "exact_count":
        var_noise = None
        snr_db = None
        snr_status = "EXACT_DETERMINISTIC"
        snr_method = "exact_count"
    elif se_semantics == "sampling_error" and len(finite_se) > 0:
        var_noise = float(np.mean(finite_se * finite_se))
        snr_db = round(10.0 * math.log10(max(var_total, 1e-12) / max(var_noise, 1e-12)), 3)
        snr_status = "EVALUATED"
        snr_method = "measurement_se"
    elif dense_clock:
        span_2 = np.maximum(t[2:] - t[:-2], 1e-12)
        a_w = (t[2:] - t[1:-1]) / span_2
        b_w = (t[1:-1] - t[:-2]) / span_2
        pseudo_res = a_w * x[:-2] + b_w * x[2:] - x[1:-1]
        norm_denom = a_w * a_w + b_w * b_w + 1.0
        var_noise = float(np.mean((pseudo_res * pseudo_res) / norm_denom))
        sig_struct = max(var_total - var_noise, 1e-12)
        snr_db = round(10.0 * math.log10(sig_struct / max(var_noise, 1e-12)), 3)
        snr_status = "EVALUATED"
        snr_method = "gsjs_temporal"
    elif se_semantics == "irt_level_se":
        var_noise = None
        snr_db = None
        snr_status = "NO_EVALUABLE"
        snr_method = "irt_level_se_only"
        irt_only = True
    else:
        var_noise = None
        snr_db = None
        snr_status = "NO_EVALUABLE"
        snr_method = "coarse_clock_without_se"

    return {
        "snr_db": snr_db,
        "snr_status": snr_status,
        "snr_method": snr_method,
        "se_semantics": se_semantics,
        "irt_level_se_only": irt_only,
        "degenerate_reason": None,
        "flatline_ratio": round(flat_ratio, 4),
        "rho1_detrended": round(raw_rho1, 4),
        "n_eff_raw": round(n_eff_raw, 3),
        "n_eff_used": round(n_eff_used, 3),
        "neff_floor_applied": floor_applied,
        "var_total": round(var_total, 6),
        "var_noise": round(var_noise, 6) if var_noise is not None else None,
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


def m6_boundary_1d_v1(
    values: np.ndarray,
    bounds: Optional[Tuple[float, float]],
    *,
    edge_band_frac: float = 0.10,
    trigger_mass: float = 0.10,
) -> Tuple[Dict[str, Any], np.ndarray]:
    """M6 v1.0: Banda de borde del `10%` (`edge_band_frac = 0.10`) y activación logit si `> 0.10`."""
    x = np.ascontiguousarray(values, dtype=np.float64)
    if bounds is None:
        return (
            {
                "is_bounded": False,
                "bounds": None,
                "edge_band_frac": float(edge_band_frac),
                "boundary_mass": None,
                "logit_applied": False,
            },
            x.copy(),
        )

    lo, hi = float(bounds[0]), float(bounds[1])
    span = hi - lo
    low_cut = lo + float(edge_band_frac) * span
    high_cut = hi - float(edge_band_frac) * span
    b_mass = float(np.mean((x <= low_cut) | (x >= high_cut))) if len(x) > 0 else 0.0
    apply_logit = bool(b_mass > float(trigger_mass))
    u_out = smithson_verkuilen_logit(x, lo, hi) if apply_logit else x.copy()
    return (
        {
            "is_bounded": True,
            "bounds": [lo, hi],
            "edge_band_frac": float(edge_band_frac),
            "boundary_mass": round(b_mass, 4),
            "logit_applied": apply_logit,
        },
        u_out,
    )


def evaluate_spell_quality_v1(
    t_raw: np.ndarray,
    year_ref_raw: np.ndarray,
    state_raw: np.ndarray,
    state_se: np.ndarray,
    exog_flags: np.ndarray,
    *,
    clock: str,
    step_hold_by_design: bool,
    channel_names: Sequence[str],
    channel_bounds: Sequence[Optional[Tuple[float, float]]],
    causal_class: str,
    causal_note: str,
    ideology_kind: str,
    is_ideology_primary: bool,
    se_kind: str,
    se_semantics: str = "sampling_error",
    channel_se_semantics: Optional[Sequence[str]] = None,
    channel_deterministic_counter: Optional[Sequence[bool]] = None,
    m3_quantization_quantum: float = 0.0,
) -> Tuple[Dict[str, Any], Dict[str, np.ndarray]]:
    """
    Ejecuta M1–M6 v1.1 sobre un spell multicanal `(N, D)` incluyendo:
      - Colapso selectivo M3 (`step_hold_by_design`).
      - Regla Anti-Tony-Blair (`static_party` bloqueado si `is_ideology_primary` y `N_obs > 2`).
      - Filtro `DEGENERATE_CHANNEL` (`Var <= 1e-12` o `Flatline >= 0.95`) y jerarquía `SNR_dB` por `se_semantics`.
      - Banda de frontera M6 al `10%`.
    """
    col = collapse_joint_locf_v1(
        t_raw,
        year_ref_raw,
        state_raw,
        state_se,
        exog_flags,
        step_hold_by_design=step_hold_by_design,
    )
    t_clean = col["t_years"]
    y_clean = col["year_ref"]
    x_clean = col["state_raw"]
    se_clean = col["state_se"]
    fl_clean = col["exog_flags"]

    x_orig = np.ascontiguousarray(state_raw, dtype=np.float64)
    if x_orig.ndim == 1:
        x_orig = x_orig.reshape(-1, 1)

    lin_ratios = [
        round(
            compute_linear_artifact_ratio_1d(
                t_raw, x_orig[:, j], quantization_quantum=float(m3_quantization_quantum)
            ),
            6,
        )
        for j in range(x_orig.shape[1])
    ]
    eff_det_cnt = (
        [bool(v) for v in channel_deterministic_counter]
        if channel_deterministic_counter is not None
        else [False] * x_orig.shape[1]
    )
    checked_lin = [lin_ratios[j] for j in range(x_orig.shape[1]) if not eff_det_cnt[j]]
    max_lin = max(checked_lin) if checked_lin else 0.0
    exempt_chs = [str(channel_names[j]) for j in range(x_orig.shape[1]) if eff_det_cnt[j]]
    post_flat = (
        [
            round(float(np.mean(np.abs(np.diff(x_clean[:, j])) <= 1e-12)), 4)
            for j in range(x_clean.shape[1])
        ]
        if len(x_clean) >= 2
        else [0.0] * x_clean.shape[1]
    )

    m3_info = {
        "n_raw": col["n_raw"],
        "n_obs_post_m3": col["n_after_collapse"],
        "collapsed_count": col["collapsed_count"],
        "collapse_applied": col["collapse_applied"],
        "step_hold_by_design": col["step_hold_by_design"],
        "channel_step_warning": col["channel_step_warning"],
        "flatline_ratio_raw_by_ch": [round(v, 4) for v in col["flatline_ratio_by_channel"]],
        "joint_flatline_ratio_raw": round(col["joint_flatline_ratio"], 4),
        "flatline_ratio_post_by_ch": post_flat,
        "linear_artifact_ratio_by_ch": lin_ratios,
        "exempted_counter_channels": exempt_chs,
        "m3_pass": bool(max_lin <= 0.05),
    }

    m1_info = m1_length_v1(t_clean, clock=clock)
    m2_info = m2_clock_v1(t_clean, clock=clock)

    anti_blair_pass = not (bool(is_ideology_primary) and ideology_kind == "static_party" and len(t_clean) > 2)
    m4_info = {
        "causal_class": causal_class,
        "causal_note": causal_note,
        "ideology_kind": ideology_kind,
        "is_ideology_primary": bool(is_ideology_primary),
        "anti_blair_pass": bool(anti_blair_pass),
    }

    n_ch = x_clean.shape[1]
    eff_ch_sem = (
        list(channel_se_semantics)
        if channel_se_semantics is not None
        else [se_semantics] * n_ch
    )
    m5_by_ch: Dict[str, Any] = {}
    m6_by_ch: Dict[str, Any] = {}
    u_cols = []
    eval_snrs = []
    min_neff_used = math.inf
    min_neff_raw = math.inf
    any_floor = False
    any_degenerate = False
    any_deg_zero_var = False
    any_deg_high_flat = False
    any_irt_only = False

    for j in range(n_ch):
        ch_name = channel_names[j]
        s5 = m5_snr_neff_1d_v1(
            t_clean,
            x_clean[:, j],
            se_clean[:, j],
            se_semantics=eff_ch_sem[j],
            clock=clock,
        )
        m5_by_ch[ch_name] = s5
        if s5["snr_status"] == "DEGENERATE_CHANNEL":
            any_degenerate = True
            if s5.get("degenerate_reason") == "var_le_1e-12":
                any_deg_zero_var = True
            elif s5.get("degenerate_reason") == "flatline_ge_0.95":
                any_deg_high_flat = True
        if s5.get("irt_level_se_only"):
            any_irt_only = True
        if s5["snr_db"] is not None:
            eval_snrs.append(float(s5["snr_db"]))
        min_neff_used = min(min_neff_used, float(s5["n_eff_used"]))
        min_neff_raw = min(min_neff_raw, float(s5["n_eff_raw"]))
        any_floor = any_floor or bool(s5["neff_floor_applied"])

        s6, u_col = m6_boundary_1d_v1(x_clean[:, j], channel_bounds[j])
        m6_by_ch[ch_name] = s6
        u_cols.append(u_col)

    u_clean = np.ascontiguousarray(np.column_stack(u_cols), dtype=np.float64)
    se_avail_pct = [
        round(float(np.mean(np.isfinite(se_clean[:, j]))) * 100.0, 1) if len(se_clean) > 0 else 0.0
        for j in range(n_ch)
    ]

    min_snr_eval = round(min(eval_snrs), 3) if eval_snrs else None
    m5_pass = (not any_degenerate) and (True if min_snr_eval is None else (min_snr_eval >= 0.0))

    if (
        not m3_info["m3_pass"]
        or not m2_info["m2_gap_pass"]
        or not anti_blair_pass
        or not m5_pass
        or m1_info["m1_tier"] == "RECHAZADO"
    ):
        verdict = "RECHAZADO"
    else:
        verdict = m1_info["m1_tier"]

    metrics = {
        "m1": m1_info,
        "m2": m2_info,
        "m3": m3_info,
        "m4": m4_info,
        "m5": {
            "se_semantics": se_semantics,
            "channel_se_semantics": eff_ch_sem,
            "by_channel": m5_by_ch,
            "min_snr_db": min_snr_eval,
            "m5_pass": bool(m5_pass),
            "has_degenerate_channel": bool(any_degenerate),
            "degenerate_zero_var": bool(any_deg_zero_var),
            "degenerate_high_flatline": bool(any_deg_high_flat and not any_deg_zero_var),
            "irt_level_se_only_flag": bool(any_irt_only),
            "min_n_eff_raw": round(float(min_neff_raw), 3),
            "min_n_eff_used": round(float(min_neff_used), 3),
            "any_neff_floor_applied": bool(any_floor),
        },
        "m6": {
            "by_channel": m6_by_ch,
        },
        "uncertainty": {
            "se_kind": se_kind,
            "se_semantics": se_semantics,
            "se_finite_pct_by_ch": se_avail_pct,
        },
        "year_start": int(y_clean[0]) if len(y_clean) else None,
        "year_end": int(y_clean[-1]) if len(y_clean) else None,
        "verdict": verdict,
    }
    arrays = {
        "t_years": t_clean,
        "year_ref": y_clean,
        "state_raw": x_clean,
        "state_unbounded": u_clean,
        "state_se": se_clean,
        "exog_shock_flag": fl_clean,
    }
    return metrics, arrays
