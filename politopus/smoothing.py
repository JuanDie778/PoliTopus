"""Suavizado cúbico penalizado Reinsch/GCV sobre `t_years` exactos (cero remuestreo).

Implementa el operador lineal exacto del spline cúbico natural penalizado (`Green & Silverman 1994`)
sobre mallas uniformes o irregulares `t_years`, permitiendo:
  1. Selección automática de `lambda` por validación cruzada generalizada (`GCV`) con cota
     superior de grados de libertad efectivos para impedir interpolación de ruido.
  2. Evaluación matricial simultánea `(N × B)` de posición `x_smooth`, velocidad `dx/dt` y
     aceleración `d2x/dt2` en sub-milisegundos para lotes de subrogados.
  3. Diferencias finitas irregulares de 3 puntos de Fornberg como respaldo sin suavizado.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple

import numpy as np


@dataclass(frozen=True)
class PrecomputedSplineBasis:
    """Operadores estructurales dependientes solo de `(t_years, weights)`."""

    t_years: np.ndarray
    span_yr: float
    weights_norm: np.ndarray
    sqrt_w: np.ndarray
    inv_sqrt_w: np.ndarray
    eig_vals: np.ndarray
    eig_vecs: np.ndarray
    d1_value_op: np.ndarray
    d2_value_op: np.ndarray
    lambda_grid: np.ndarray


def _build_reinsch_operators_unit(tau: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Construye sobre `tau in [0, 1]` estrictamente creciente:
      - `K = Q R^{-1} Q^T` `(N, N)` matriz de rugosidad `int (g''(tau))^2 dtau`.
      - `D2_op` `(N, N)` tal que `g''(tau) = D2_op @ g`.
      - `D1_op` `(N, N)` tal que `g'(tau) = D1_op @ g`.
    """
    n = tau.size
    h = np.diff(tau)
    if np.any(h <= 0.0):
        raise ValueError("t_years debe ser estrictamente creciente.")

    if n < 4:
        # Regresión lineal/cuadrática degenerada sin penalización cúbica interior
        d2 = np.zeros((n, n), dtype=np.float64)
        d1 = np.zeros((n, n), dtype=np.float64)
        if n >= 2:
            for i in range(n - 1):
                d1[i, i] = -1.0 / h[i]
                d1[i, i + 1] = 1.0 / h[i]
            d1[-1, -2] = -1.0 / h[-1]
            d1[-1, -1] = 1.0 / h[-1]
        return np.zeros((n, n), dtype=np.float64), d1, d2

    m = n - 2
    QT = np.zeros((m, n), dtype=np.float64)
    R = np.zeros((m, m), dtype=np.float64)

    idx = np.arange(m)
    QT[idx, idx] = 1.0 / h[:-1]
    QT[idx, idx + 1] = -(1.0 / h[:-1] + 1.0 / h[1:])
    QT[idx, idx + 2] = 1.0 / h[1:]

    R[idx, idx] = (h[:-1] + h[1:]) / 3.0
    if m > 1:
        sub = np.arange(m - 1)
        R[sub, sub + 1] = h[1:-1] / 6.0
        R[sub + 1, sub] = h[1:-1] / 6.0

    R_inv_QT = np.linalg.solve(R, QT)  # (N-2, N): segundas derivadas interiores gamma = R^{-1} Q^T g
    K = QT.T @ R_inv_QT
    K = 0.5 * (K + K.T)

    D2 = np.zeros((n, n), dtype=np.float64)
    D2[1:-1, :] = R_inv_QT

    D1 = np.zeros((n, n), dtype=np.float64)
    for i in range(n - 1):
        # g'(tau_i) = (g_{i+1} - g_i)/h_i - (h_i/6)*(2*m_i + m_{i+1})
        D1[i, i] -= 1.0 / h[i]
        D1[i, i + 1] += 1.0 / h[i]
        D1[i, :] -= (h[i] / 6.0) * (2.0 * D2[i, :] + D2[i + 1, :])

    h_last = h[-1]
    D1[-1, -2] -= 1.0 / h_last
    D1[-1, -1] += 1.0 / h_last
    D1[-1, :] += (h_last / 6.0) * (D2[-2, :] + 2.0 * D2[-1, :])

    return (
        np.ascontiguousarray(K, dtype=np.float64),
        np.ascontiguousarray(D1, dtype=np.float64),
        np.ascontiguousarray(D2, dtype=np.float64),
    )


def precompute_spline_basis(
    t_years: np.ndarray,
    weights: Optional[np.ndarray] = None,
    *,
    n_grid: int = 25,
    log10_min: float = -5.5,
    log10_max: float = -0.5,
) -> PrecomputedSplineBasis:
    """
    Precalcula en `O(N^3)` (`< 0.1 ms` para `N <= 60`) la descomposición espectral del
    operador de suavizado sobre tiempo adimensional `tau = (t - t_0) / Span in [0, 1]`.
    Nota de escala: en `[0, 1]`, una onda de `R` ciclos tiene `int (g'')^2 / int g^2 = (2*pi*R)^4`;
    para `R = 3` eso es `~1.26e5`, por lo que `lambda_tau in [10^-5.5, 10^-0.5]` cubre desde
    seguimiento fiel de hasta `6` ciclos hasta suavizado lineal completo (`df -> 2`).
    """
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    n = t.size
    span = max(float(t[-1] - t[0]), 1e-9)
    tau = (t - float(t[0])) / span

    if weights is None:
        w_norm = np.ones(n, dtype=np.float64)
    else:
        w_raw = np.ascontiguousarray(weights, dtype=np.float64)
        w_clean = np.where(np.isfinite(w_raw) & (w_raw > 1e-12), w_raw, 1.0)
        w_norm = w_clean / max(float(np.mean(w_clean)), 1e-12)

    sqrt_w = np.sqrt(w_norm)
    inv_sqrt_w = 1.0 / np.maximum(sqrt_w, 1e-12)

    K_tau, D1_tau, D2_tau = _build_reinsch_operators_unit(tau)
    M_sym = (inv_sqrt_w[:, None] * K_tau) * inv_sqrt_w[None, :]
    M_sym = 0.5 * (M_sym + M_sym.T)
    eig_vals, eig_vecs = np.linalg.eigh(M_sym)
    eig_vals = np.maximum(eig_vals, 0.0)
    # Forzar exactamente a 0 los 2 modos nulos afines {1, tau} frente a ruido numérico
    if eig_vals.size >= 2:
        eig_vals[:2] = 0.0

    lam_grid = np.logspace(float(log10_min), float(log10_max), int(n_grid)).astype(np.float64)

    return PrecomputedSplineBasis(
        t_years=t,
        span_yr=span,
        weights_norm=np.ascontiguousarray(w_norm, dtype=np.float64),
        sqrt_w=np.ascontiguousarray(sqrt_w, dtype=np.float64),
        inv_sqrt_w=np.ascontiguousarray(inv_sqrt_w, dtype=np.float64),
        eig_vals=np.ascontiguousarray(eig_vals, dtype=np.float64),
        eig_vecs=np.ascontiguousarray(eig_vecs, dtype=np.float64),
        d1_value_op=np.ascontiguousarray(D1_tau / span, dtype=np.float64),
        d2_value_op=np.ascontiguousarray(D2_tau / (span * span), dtype=np.float64),
        lambda_grid=np.ascontiguousarray(lam_grid, dtype=np.float64),
    )


def smooth_batch_with_basis(
    basis: PrecomputedSplineBasis,
    Y_batch: np.ndarray,
    *,
    lambda_scale: float = 1.0,
    fixed_lambda: Optional[float] = None,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    Evalúa en bloque para `Y_batch` de forma `(N, B)` el spline penalizado en los instantes
    observados exactos `t_years`, devolviendo `(Y_smooth, dY_dt, d2Y_dt2, lambdas_used, df_eff)`.
    Cero interpolación hacia mallas externas.
    """
    Y = np.ascontiguousarray(Y_batch, dtype=np.float64)
    squeeze_1d = False
    if Y.ndim == 1:
        Y = Y[:, None]
        squeeze_1d = True

    n, b_cnt = Y.shape
    if n != basis.t_years.size:
        raise ValueError("Incongruencia de longitud entre basis.t_years y Y_batch.")

    # Coordenadas espectrales ponderadas Z = U^T W^{1/2} Y -> (N, B)
    WY = basis.sqrt_w[:, None] * Y
    Z = basis.eig_vecs.T @ WY  # (N, B)
    d_eigs = basis.eig_vals  # (N,)

    if fixed_lambda is not None:
        lam_vec = np.full(b_cnt, float(fixed_lambda) * float(lambda_scale), dtype=np.float64)
    else:
        # Selección GCV vectorizada sobre la rejilla admisible de grados de libertad [2.5, min(0.65*N, 18)]
        lams = basis.lambda_grid * max(float(lambda_scale), 1e-4)  # (L,)
        shrink = 1.0 / (1.0 + lams[:, None] * d_eigs[None, :])  # (L, N)
        df_l = np.sum(shrink, axis=1)  # (L,)
        max_df = min(0.68 * float(n), 18.0)
        min_df = min(2.6, float(n) - 0.5)
        admissible = (df_l >= min_df) & (df_l <= max_df)
        if not bool(np.any(admissible)):
            admissible = df_l < (float(n) - 0.25)

        one_minus_sh_sq = (1.0 - shrink) ** 2  # (L, N)
        wrss_lb = one_minus_sh_sq @ (Z * Z)  # (L, B)
        denom_l = np.maximum(1.0 - df_l / float(n), 0.08) ** 2  # (L,)
        gcv = (wrss_lb / float(n)) / denom_l[:, None]
        gcv_masked = np.where(admissible[:, None], gcv, np.inf)
        best_idx = np.argmin(gcv_masked, axis=0)  # (B,)
        lam_vec = lams[best_idx]

    # Filtrado espectral columna a columna en una sola operación vectorizada
    shrink_opt = 1.0 / (1.0 + d_eigs[:, None] * lam_vec[None, :])  # (N, B)
    df_used = np.sum(shrink_opt, axis=0)  # (B,)
    Y_tilde = basis.eig_vecs @ (shrink_opt * Z)
    Y_smooth = basis.inv_sqrt_w[:, None] * Y_tilde
    dY_dt = basis.d1_value_op @ Y_smooth
    d2Y_dt2 = basis.d2_value_op @ Y_smooth

    if squeeze_1d:
        return (
            np.ascontiguousarray(Y_smooth[:, 0], dtype=np.float64),
            np.ascontiguousarray(dY_dt[:, 0], dtype=np.float64),
            np.ascontiguousarray(d2Y_dt2[:, 0], dtype=np.float64),
            np.ascontiguousarray(lam_vec[:1], dtype=np.float64),
            np.ascontiguousarray(df_used[:1], dtype=np.float64),
        )
    return (
        np.ascontiguousarray(Y_smooth, dtype=np.float64),
        np.ascontiguousarray(dY_dt, dtype=np.float64),
        np.ascontiguousarray(d2Y_dt2, dtype=np.float64),
        np.ascontiguousarray(lam_vec, dtype=np.float64),
        np.ascontiguousarray(df_used, dtype=np.float64),
    )


def smooth_series_exact_t(
    t_years: np.ndarray,
    values: np.ndarray,
    weights: Optional[np.ndarray] = None,
    *,
    lambda_scale: float = 1.0,
) -> Dict[str, Any]:
    """Envoltorio conveniente 1D sobre `t_years` exactos."""
    basis = precompute_spline_basis(t_years, weights)
    ys, dy, d2y, lam_arr, df_arr = smooth_batch_with_basis(
        basis, values, lambda_scale=lambda_scale
    )
    return {
        "y_smooth": ys,
        "dy_dt": dy,
        "d2y_dt2": d2y,
        "lambda_used": float(lam_arr[0]),
        "df_eff": float(df_arr[0]),
        "basis": basis,
    }


def fornberg_3pt_irregular_derivative(t_years: np.ndarray, values: np.ndarray) -> np.ndarray:
    """
    Diferencias finitas exactas de segundo orden de Fornberg sobre malla no uniforme `t_years`
    (sin suavizado ni cruce de fronteras).
    """
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    y = np.ascontiguousarray(values, dtype=np.float64)
    n = t.size
    if n < 2:
        return np.zeros_like(y)
    if n == 2:
        s = (y[1] - y[0]) / max(float(t[1] - t[0]), 1e-12)
        return np.array([s, s], dtype=np.float64)

    dy = np.empty(n, dtype=np.float64)
    h0 = t[1:-1] - t[:-2]
    h1 = t[2:] - t[1:-1]
    dy[1:-1] = (
        -h1 / (h0 * (h0 + h1)) * y[:-2]
        + (h1 - h0) / (h0 * h1) * y[1:-1]
        + h0 / (h1 * (h0 + h1)) * y[2:]
    )

    # Bordes unilaterales de 3 puntos exactos
    ha, hb = float(t[1] - t[0]), float(t[2] - t[0])
    dy[0] = (
        -(2.0 * ha + hb) / (ha * hb) * y[0]
        + hb / (ha * (hb - ha)) * y[1]
        - ha / (hb * (hb - ha)) * y[2]
    )
    hc, hd = float(t[-1] - t[-2]), float(t[-1] - t[-3])
    dy[-1] = (
        (2.0 * hc + hd) / (hc * hd) * y[-1]
        - hd / (hc * (hd - hc)) * y[-2]
        + hc / (hd * (hd - hc)) * y[-3]
    )
    return np.ascontiguousarray(dy, dtype=np.float64)
