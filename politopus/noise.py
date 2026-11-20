"""Estimador GSJS temporal y perfiles duales de ruido (`GSJS` vs `MEAN_SE2`) en `politopus/`."""

from __future__ import annotations

import math
from typing import Any, Dict, Optional, Tuple

import numpy as np


def gsjs_noise_variance_1d(t_years: np.ndarray, values: np.ndarray) -> Tuple[float, float]:
    """
    Reimplementación independiente en `politopus/` del estimador temporal de diferencias
    de segundo orden normalizadas de Gasser-Sroka-Jennen-Steinmetz (`GSJS`) sobre mallas
    arbitrarias `t_years`:
        r_i = a_i * x_{i-1} + b_i * x_{i+1} - x_i
        sigma^2_GSJS = mean( r_i^2 / (a_i^2 + b_i^2 + 1) )
    Devuelve `(var_noise, snr_db)`. Paridad exacta verificada por test contra `etl.core.quality`.
    """
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    x = np.ascontiguousarray(values, dtype=np.float64)
    n = x.size
    if n < 4:
        return (0.0, 0.0)

    var_total = float(np.var(x, ddof=1))
    span_2 = np.maximum(t[2:] - t[:-2], 1e-12)
    a_w = (t[2:] - t[1:-1]) / span_2
    b_w = (t[1:-1] - t[:-2]) / span_2
    pseudo_res = a_w * x[:-2] + b_w * x[2:] - x[1:-1]
    norm_denom = a_w * a_w + b_w * b_w + 1.0
    var_noise = float(np.mean((pseudo_res * pseudo_res) / norm_denom))
    sig_struct = max(var_total - var_noise, 1e-12)
    snr_db = 10.0 * math.log10(sig_struct / max(var_noise, 1e-12))
    return (var_noise, snr_db)


def compute_dual_observation_weights(
    t_years: np.ndarray,
    X: np.ndarray,
    se: Optional[np.ndarray],
    *,
    regime: str = "GSJS",
    conventional_eta_opt: float = 0.10,
    conventional_eta_pes: float = 0.50,
) -> Tuple[np.ndarray, Dict[str, Any]]:
    """
    Construye pesos inversos de varianza normalizados (`mean(w_j) == 1.0`) y cotas `eta`
    bajo el régimen `GSJS` (optimista) o `MEAN_SE2` (pesimista, ponderación WLS con `1/se_t^2`).
    """
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    x_mat = np.ascontiguousarray(X, dtype=np.float64)
    n, d = x_mat.shape
    reg = str(regime).upper()
    weights = np.ones((n, d), dtype=np.float64)
    etas = []
    mean_dt = float(np.mean(np.diff(t))) if n > 1 else 1.0

    for j in range(d):
        v_tot = max(float(np.var(x_mat[:, j], ddof=1)) if n > 1 else 1.0, 1e-12)
        has_se = False
        se_col = np.array([], dtype=np.float64)
        if se is not None and se.shape == x_mat.shape:
            raw_se = se[:, j]
            mask = np.isfinite(raw_se) & (raw_se > 1e-12)
            if int(np.sum(mask)) >= max(2, n // 2):
                has_se = True
                se_col = np.where(mask, raw_se, float(np.median(raw_se[mask])))

        if reg == "GSJS":
            if mean_dt <= 1.0 + 1e-6 and n >= 4:
                vn, _ = gsjs_noise_variance_1d(t, x_mat[:, j])
                eta_j = vn / v_tot
            elif has_se:
                eta_j = float(np.mean(se_col * se_col)) / v_tot
                inv_v = 1.0 / np.maximum(se_col * se_col, 1e-12)
                weights[:, j] = inv_v / float(np.mean(inv_v))
            else:
                eta_j = float(conventional_eta_opt)
        elif reg in {"MEAN_SE2", "MEAN_SE2_IRT_STRESS"}:
            if has_se:
                eta_j = float(np.mean(se_col * se_col)) / v_tot
                inv_v = 1.0 / np.maximum(se_col * se_col, 1e-12)
                weights[:, j] = inv_v / float(np.mean(inv_v))
            else:
                eta_j = float(conventional_eta_pes)
        else:
            eta_j = 0.0

        etas.append(round(float(eta_j), 6))

    return np.ascontiguousarray(weights, dtype=np.float64), {"regime": reg, "eta_by_ch": etas}
