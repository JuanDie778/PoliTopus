"""Contraste de curvatura simétrica de los extremos `H1c` (`d^2 P / dI^2 > 0`, Ajuste 2).

Combina:
  1. Especificación cuadrática controlada por tendencia lineal secular:
         P_t = beta_0 + beta_t * t_c + beta_1 * I_c + 0.5 * gamma * I_c^2 + eps_t
     donde `gamma = d^2 P / dI^2`.
  2. Estadístico pivotal `t_HAC(gamma)` con covarianza heterocedástica y autocorrelada de
     Newey-West (ventana de Bartlett `L = max(1, floor(4 * (N/100)^(2/9)))`).
  3. Condición de dos polos / extremo interior de Lind & Mehlum (2010): el vértice
     `I* = -beta_1 / gamma` debe caer dentro de `[q_10(I_c), q_90(I_c)]` (pendiente izquierda
     `< 0` en `q_10` y pendiente derecha `> 0` en `q_90`), impidiendo confundir una deriva
     convexa unilateral con la convergencia simétrica de ambos extremos (`Manifiesto` §4).
  4. Bootstrap paramétrico pivotal vectorizado `(N × B)` bajo nulo lineal persistente
     `CAR(2)` sobreamortiguado ajustado a los residuos lineales (`gamma == 0`), garantizando
     `FPR <= 0.05` incluso sobre procesos `AR(1)` / `AR(1)+MA` / `OU` fuertemente acoplados.
"""

from __future__ import annotations

import math
from typing import Any, Dict, Optional, Tuple

import numpy as np

from politopus.surrogates import ols_detrend_batch, overdamped_car2_batch


def _quad_hac_pivotal_batch(
    X_reg: np.ndarray,
    P_mat: np.ndarray,
    i_c: np.ndarray,
    q_lo: float,
    q_hi: float,
    max_lags: int,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    Evalúa simultáneamente sobre `B` columnas de `P_mat` `(N, B)`:
      - `gamma_hat = beta[3, :]`
      - `t_hac_gamma` Newey-West
      - `lind_mehlum_ok` (vértice dentro de `[q_lo, q_hi]` y `gamma > 0`)
      - `gated_stat = where(lind_mehlum_ok, max(0, t_hac_gamma), 0.0)`
    """
    n, k = X_reg.shape
    b_cnt = P_mat.shape[1]
    XtX = X_reg.T @ X_reg + 1e-10 * np.eye(k, dtype=np.float64)
    XtX_inv = np.linalg.inv(XtX)
    proj = XtX_inv @ X_reg.T  # (4, N)

    betas = proj @ P_mat  # (4, B)
    res = P_mat - X_reg @ betas  # (N, B)

    # Puntajes momento s_{t, j, b} = X_reg[t, j] * res[t, b]; necesitamos la varianza HAC del coef 3 (gamma)
    # Fila c_vec = XtX_inv[3, :] -> combinación lineal escalar u_{t, b} = (X_reg @ c_vec)[:, None] * res[t, b]
    # ¡Identidad algebraica exacta!: c^T (sum_l w_l Gamma_l) c == Var_HAC( sum_t u_{t, b} )!
    c_row = XtX_inv[3, :]  # (4,)
    leverage_g = X_reg @ c_row  # (N,)
    u_tb = leverage_g[:, None] * res  # (N, B)

    dof_scale = float(n) / max(float(n - k), 1.0)
    var_g = np.sum(u_tb * u_tb, axis=0)  # lag 0: (B,)
    for lag in range(1, int(max_lags) + 1):
        w_bart = 1.0 - float(lag) / float(max_lags + 1)
        cov_l = np.sum(u_tb[lag:, :] * u_tb[:-lag, :], axis=0)
        var_g = var_g + 2.0 * w_bart * cov_l

    se_g = np.sqrt(np.maximum(var_g * dof_scale, 1e-18))
    gamma_hat = betas[3, :]
    beta1_hat = betas[2, :]
    t_hac = gamma_hat / se_g

    # Pendiente dP/dI_c = beta_1 + gamma * I_c: negativa en q_lo y positiva en q_hi <=> I* in (q_lo, q_hi)
    slope_left = beta1_hat + gamma_hat * float(q_lo)
    slope_right = beta1_hat + gamma_hat * float(q_hi)
    lm_ok = (gamma_hat > 0.0) & (slope_left < 0.0) & (slope_right > 0.0)
    gated = np.where(lm_ok, np.maximum(t_hac, 0.0), 0.0)
    return gamma_hat, t_hac, lm_ok, gated


def evaluate_extremes_curvature(
    t_years: np.ndarray,
    X: np.ndarray,
    *,
    hac_max_lags: int = 0,
    vertex_quantiles: Tuple[float, float] = (0.10, 0.90),
    n_surrogates: int = 199,
    alpha: float = 0.05,
    rng: Optional[np.random.Generator] = None,
) -> Dict[str, Any]:
    """
    Contrasta `H1c` (`d^2 P / dI^2 > 0`) entre `I = X[:, 0]` y `P = X[:, 1]` sobre `t_years` exactos.
    """
    gen = np.random.default_rng(20261120) if rng is None else rng
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    n = t.size
    if n < 10:
        return {
            "horseshoe_detected": False,
            "gamma_d2p_di2": 0.0,
            "t_hac": 0.0,
            "lind_mehlum_two_poles": False,
            "p_value": 1.0,
            "pole_asymmetry_index": 0.0,
            "vertex_ic": None,
        }

    # Estandarizar I y P tras remover deriva secular para comparabilidad adimensional
    i_det = ols_detrend_batch(t, X[:, 0])
    p_raw = np.ascontiguousarray(X[:, 1], dtype=np.float64)
    si = max(float(np.std(i_det, ddof=1)), 1e-8)
    sp = max(float(np.std(ols_detrend_batch(t, p_raw), ddof=1)), 1e-8)
    i_c = i_det / si
    p_std = (p_raw - float(np.mean(p_raw))) / sp
    t_c = (t - float(np.mean(t))) / max(float(np.std(t)), 1e-8)

    lags = (
        int(hac_max_lags)
        if int(hac_max_lags) > 0
        else max(1, int(math.floor(4.0 * ((float(n) / 100.0) ** (2.0 / 9.0)))))
    )
    q_lo = float(np.quantile(i_c, float(vertex_quantiles[0])))
    q_hi = float(np.quantile(i_c, float(vertex_quantiles[1])))

    X_reg = np.column_stack(
        (
            np.ones(n, dtype=np.float64),
            t_c,
            i_c,
            0.5 * (i_c * i_c),
        )
    )

    g_obs_arr, t_obs_arr, lm_obs_arr, gated_obs_arr = _quad_hac_pivotal_batch(
        X_reg, p_std[:, None], i_c, q_lo, q_hi, lags
    )
    gamma_obs = float(g_obs_arr[0])
    t_hac_obs = float(t_obs_arr[0])
    lm_ok_obs = bool(lm_obs_arr[0])
    stat_obs = float(gated_obs_arr[0])

    # Ajuste nulo monótono lineal P = a0 + a1*t_c + a2*I_c + u_t (imponiendo gamma == 0)
    X_lin = X_reg[:, :3]
    beta_lin, _, _, _ = np.linalg.lstsq(X_lin, p_std, rcond=None)
    p_lin_hat = X_lin @ beta_lin
    resid_lin = p_std - p_lin_hat

    b_cnt = int(n_surrogates)
    u_surr, _ = overdamped_car2_batch(t, resid_lin, b_cnt, gen)  # (N, B)
    P_boot = p_lin_hat[:, None] + u_surr  # (N, B)
    _, _, _, gated_boot = _quad_hac_pivotal_batch(X_reg, P_boot, i_c, q_lo, q_hi, lags)

    if stat_obs <= 0.0:
        p_val = 1.0
    else:
        p_val = float((1 + int(np.sum(gated_boot >= stat_obs))) / float(b_cnt + 1))

    # Índice de asimetría entre polos en percentiles simétricos q_10 vs q_90
    XtX_inv = np.linalg.inv(X_reg.T @ X_reg + 1e-10 * np.eye(4, dtype=np.float64))
    beta_full = (XtX_inv @ X_reg.T) @ p_std
    b1_f = float(beta_full[2])
    vertex_ic = (-b1_f / gamma_obs) if abs(gamma_obs) > 1e-8 else None

    dp_left = max(0.0, b1_f * q_lo + 0.5 * gamma_obs * q_lo * q_lo)
    dp_right = max(0.0, b1_f * q_hi + 0.5 * gamma_obs * q_hi * q_hi)
    asym = abs(dp_right - dp_left) / max(dp_right + dp_left, 1e-8)

    detected = bool(lm_ok_obs and (gamma_obs > 0.0) and (p_val <= float(alpha)))
    return {
        "horseshoe_detected": detected,
        "gamma_d2p_di2": round(gamma_obs, 5),
        "t_hac": round(t_hac_obs, 4),
        "lind_mehlum_two_poles": lm_ok_obs,
        "p_value": round(p_val, 4),
        "null_q95_gated_t": round(float(np.quantile(gated_boot, 0.95)), 4),
        "pole_asymmetry_index": round(float(asym), 4),
        "vertex_ic": round(float(vertex_ic), 4) if vertex_ic is not None else None,
        "hac_lags_used": int(lags),
    }
