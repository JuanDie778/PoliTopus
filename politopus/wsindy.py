"""Weak-SINDy / E-SINDy sobre mallas irregulares y BIC con `N_eff` común de residuos (`Q3 = A`).

Características matemáticas esenciales:
  1. Funciones de prueba polinómicas de soporte compacto `phi_k(t) = ((t - a_k)(b_k - t))^p` (`p = 4`),
     anulándose junto con sus derivadas hasta orden `p - 1` en los extremos `[a_k, b_k]` sin cruzar
     fronteras de *spell*.
  2. Cuadratura trapezoidal exacta sobre los nodos observados `t_years` (cero interpolación):
       - Modo 2D (`conjugate_2d`): `-int phi_k' Z dt = int phi_k Theta(Z) Xi dt`.
       - Modo escalar de 2.º orden (`pair_mode != 'conjugate_2d'`): integración por partes doble
         sin derivar `I_obs`: `int phi_k'' I dt = int phi_k (c_0 + c_1 I + ...) dt - c_2 int phi_k' I dt`.
  3. Selección de modelos por `BIC` evaluado sobre **residuos de propagación a un paso** (`expm` / `RK4`)
     usando un **único `N_eff,ref` de Bretherton (`>= 2.0`)** calculado sobre los residuos del modelo de
     librería completa (`Q3 = A`, `DATA_QUALITY_SPEC v1.1` §2 `M5`).
  4. **E-SINDy** (`Fasel et al. 2022`): *bagging* sobre funciones de prueba para probabilidades de
     inclusión `pi_j` e intervalo de confianza de `|Im(lambda)|` del operador linealizado.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from numpy.polynomial.legendre import leggauss
from scipy.linalg import expm

from politopus.smoothing import precompute_spline_basis, smooth_batch_with_basis
from politopus.surrogates import ols_detrend_batch

_GL6_NODES, _GL6_WEIGHTS = leggauss(6)


def build_weak_test_matrices(
    t_years: np.ndarray,
    *,
    n_test_funcs: int = 28,
    support_frac: float = 0.16,
    poly_p: int = 4,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Construye las matrices de cuadratura débil de elementos finitos `(W_phi, W_dphi, W_d2phi)`
    de forma `(K_valid, N)` mediante cuadratura exacta de Gauss-Legendre de 6 puntos sobre cada
    intersección `[t_i, t_{i+1}] cap [a_k, b_k]` contra las funciones sombrero lineales a trozos.
    Como `phi_k(t) * Lambda_i(t)` es un polinomio de grado `2p + 1 = 9 <= 11`, la integración
    por partes se cumple a precisión de máquina (`~10^-15`) en cualquier malla irregular `t_years`.
    """
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    n = t.size
    t0, t1 = float(t[0]), float(t[-1])
    span = max(t1 - t0, 1e-6)
    half_w = max(0.5 * float(support_frac) * span, 2.2 * float(np.median(np.diff(t))))
    half_w = min(half_w, 0.46 * span)

    k_req = max(6, int(n_test_funcs))
    centers = np.linspace(t0 + half_w, t1 - half_w, k_req, dtype=np.float64)
    p = max(3, int(poly_p))
    u_gl = 0.5 * (_GL6_NODES + 1.0)
    w_gl = 0.5 * _GL6_WEIGHTS

    rows_0: List[np.ndarray] = []
    rows_1: List[np.ndarray] = []
    rows_2: List[np.ndarray] = []

    for c_k in centers:
        a_k = float(c_k - half_w)
        b_k = float(c_k + half_w)
        r0 = np.zeros(n, dtype=np.float64)
        r1 = np.zeros(n, dtype=np.float64)
        r2 = np.zeros(n, dtype=np.float64)
        n_active_seg = 0

        for i in range(n - 1):
            ta, tb = float(t[i]), float(t[i + 1])
            lo = max(ta, a_k)
            hi = min(tb, b_k)
            if hi <= lo + 1e-14:
                continue
            n_active_seg += 1
            seg_h = tb - ta
            sub_h = hi - lo
            tq = lo + sub_h * u_gl
            hat0 = (tb - tq) / seg_h
            hat1 = (tq - ta) / seg_h

            s = (tq - float(c_k)) / half_w
            u = 1.0 - s * s
            phi = u ** p
            dphi = (-2.0 * float(p) * s * (u ** (p - 1))) / half_w
            d2phi = (
                -2.0 * float(p) * (u ** (p - 1))
                + 4.0 * float(p) * float(p - 1) * (s * s) * (u ** (p - 2))
            ) / (half_w * half_w)

            wq = w_gl * sub_h
            r0[i] += float(np.sum(wq * phi * hat0))
            r0[i + 1] += float(np.sum(wq * phi * hat1))
            r1[i] += float(np.sum(wq * dphi * hat0))
            r1[i + 1] += float(np.sum(wq * dphi * hat1))
            r2[i] += float(np.sum(wq * d2phi * hat0))
            r2[i + 1] += float(np.sum(wq * d2phi * hat1))

        norm = float(np.sum(r0))
        if n_active_seg >= 3 and norm > 1e-12:
            rows_0.append(r0 / norm)
            rows_1.append(r1 / norm)
            rows_2.append(r2 / norm)

    if not rows_0:
        # Ventana global [t0, t1] exacta si la serie es muy corta
        c_m = 0.5 * (t0 + t1)
        hw = 0.5 * span
        r0 = np.zeros(n, dtype=np.float64)
        r1 = np.zeros(n, dtype=np.float64)
        r2 = np.zeros(n, dtype=np.float64)
        for i in range(n - 1):
            ta, tb = float(t[i]), float(t[i + 1])
            seg_h = tb - ta
            tq = ta + seg_h * u_gl
            hat0 = (tb - tq) / seg_h
            hat1 = (tq - ta) / seg_h
            s = (tq - c_m) / hw
            u = np.maximum(1.0 - s * s, 0.0)
            phi = u ** p
            dphi = (-2.0 * float(p) * s * (u ** (p - 1))) / hw
            d2phi = (
                -2.0 * float(p) * (u ** (p - 1))
                + 4.0 * float(p) * float(p - 1) * (s * s) * (u ** (p - 2))
            ) / (hw * hw)
            wq = w_gl * seg_h
            r0[i] += float(np.sum(wq * phi * hat0))
            r0[i + 1] += float(np.sum(wq * phi * hat1))
            r1[i] += float(np.sum(wq * dphi * hat0))
            r1[i + 1] += float(np.sum(wq * dphi * hat1))
            r2[i] += float(np.sum(wq * d2phi * hat0))
            r2[i + 1] += float(np.sum(wq * d2phi * hat1))
        norm = max(float(np.sum(r0)), 1e-12)
        rows_0.append(r0 / norm)
        rows_1.append(r1 / norm)
        rows_2.append(r2 / norm)

    return (
        np.ascontiguousarray(np.vstack(rows_0), dtype=np.float64),
        np.ascontiguousarray(np.vstack(rows_1), dtype=np.float64),
        np.ascontiguousarray(np.vstack(rows_2), dtype=np.float64),
    )


def compute_bretherton_neff_residual(
    resid: np.ndarray,
    *,
    neff_floor: float = 2.0,
) -> Tuple[float, float, bool, float]:
    """
    Calcula `N_eff` de Bretherton sobre los residuos a un paso `resid` `(N_steps,)` o `(N_steps, D)`,
    aplicando piso `>= neff_floor` (`2.0`) para garantizar `ln(N_eff) > 0` en el BIC.
    Devuelve `(n_eff_used, n_eff_raw, floor_applied, rho1_mean)`.
    """
    r = np.ascontiguousarray(resid, dtype=np.float64)
    if r.ndim == 1:
        r = r[:, None]
    n_steps, d_ch = r.shape
    if n_steps < 3:
        used = max(float(n_steps), float(neff_floor))
        return (used, float(n_steps), float(n_steps) < float(neff_floor), 0.0)

    rhos: List[float] = []
    for j in range(d_ch):
        col = r[:, j]
        prev = col[:-1] - float(np.mean(col[:-1]))
        nxt = col[1:] - float(np.mean(col[1:]))
        den = math.sqrt(float(np.dot(prev, prev) * np.dot(nxt, nxt)))
        rj = float(np.dot(prev, nxt) / den) if den > 1e-15 else 0.0
        rhos.append(float(np.clip(rj, 0.0, 0.98)))

    rho_eff = float(np.mean(rhos))
    n_raw = float(n_steps) * (1.0 - rho_eff) / (1.0 + rho_eff)
    floored = bool(n_raw < float(neff_floor))
    n_used = max(n_raw, float(neff_floor))
    return (n_used, n_raw, floored, rho_eff)


def compute_bic_shared_neff(rss: float, n_steps: int, k_params: int, neff_ref: float) -> float:
    """Fórmula canónica `BIC = N_eff_ref * ln(RSS / n_steps) + k * ln(N_eff_ref)` (`Q3 = A`)."""
    eff_n = max(float(neff_ref), 2.0)
    mse = max(float(rss) / max(int(n_steps), 1), 1e-15)
    return float(eff_n * math.log(mse) + float(k_params) * math.log(eff_n))


def _stlsq_1d(
    G: np.ndarray,
    b_vec: np.ndarray,
    *,
    threshold: float,
    ridge: float = 1e-5,
    max_active: Optional[int] = None,
) -> np.ndarray:
    """Sequential Thresholded Least Squares en `float64` sobre columnas normalizadas."""
    k_eq, m_terms = G.shape
    col_norms = np.maximum(np.linalg.norm(G, axis=0), 1e-12)
    Gn = G / col_norms[None, :]

    gram = Gn.T @ Gn + float(ridge) * np.eye(m_terms, dtype=np.float64)
    xi_n = np.linalg.solve(gram, Gn.T @ b_vec)

    if threshold > 0.0:
        for _ in range(5):
            active = np.abs(xi_n) >= float(threshold)
            # Preservar al menos el término más fuerte si todo cae bajo umbral
            if not bool(np.any(active)):
                active[int(np.argmax(np.abs(xi_n)))] = True
            xi_new = np.zeros_like(xi_n)
            G_act = Gn[:, active]
            m_act = int(np.sum(active))
            xi_act = np.linalg.solve(
                G_act.T @ G_act + float(ridge) * np.eye(m_act, dtype=np.float64),
                G_act.T @ b_vec,
            )
            xi_new[active] = xi_act
            if np.allclose(xi_new, xi_n):
                xi_n = xi_new
                break
            xi_n = xi_new

    if max_active is not None and int(np.sum(np.abs(xi_n) > 0.0)) > int(max_active):
        keep_n = max(1, int(max_active))
        order = np.argsort(np.abs(xi_n))[::-1]
        active = np.zeros(m_terms, dtype=bool)
        active[order[:keep_n]] = True
        G_act = Gn[:, active]
        xi_n = np.zeros(m_terms, dtype=np.float64)
        xi_n[active] = np.linalg.solve(
            G_act.T @ G_act + float(ridge) * np.eye(keep_n, dtype=np.float64),
            G_act.T @ b_vec,
        )

    return np.ascontiguousarray(xi_n / col_norms, dtype=np.float64)


def _eig_imag_abs_2x2(J: np.ndarray) -> Tuple[float, float]:
    """Devuelve `(re_part, abs_im_part)` de un Jacobiano `2x2`."""
    tr = float(J[0, 0] + J[1, 1])
    det = float(J[0, 0] * J[1, 1] - J[0, 1] * J[1, 0])
    disc = tr * tr - 4.0 * det
    if disc < -1e-12:
        return (0.5 * tr, 0.5 * math.sqrt(-disc))
    root = math.sqrt(max(0.0, disc))
    return (0.5 * (tr + root), 0.0)


def _propagate_2d_rhs_one_step(
    Z: np.ndarray,
    dt_arr: np.ndarray,
    rhs_batch_fn: Any,
    *,
    clip_bound: float = 12.0,
) -> np.ndarray:
    """
    Integra en paralelo TODOS los `N-1` pasos `Z[:-1] -> Z_hat[1:]` de forma 100% vectorizada
    mediante RK4 con subpasos `<= 0.25 yr` (cero bucles sobre `i = 0..N-2`).
    """
    m_sub = max(4, int(math.ceil(float(np.max(dt_arr)) / 0.25)))
    h_vec = (dt_arr / float(m_sub))[:, None]  # (N-1, 1)
    cur = Z[:-1].copy()  # (N-1, 2)
    for _ in range(m_sub):
        k1 = rhs_batch_fn(cur)
        k2 = rhs_batch_fn(np.clip(cur + 0.5 * h_vec * k1, -clip_bound, clip_bound))
        k3 = rhs_batch_fn(np.clip(cur + 0.5 * h_vec * k2, -clip_bound, clip_bound))
        k4 = rhs_batch_fn(np.clip(cur + h_vec * k3, -clip_bound, clip_bound))
        cur = np.clip(cur + (h_vec / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4), -clip_bound, clip_bound)
    return cur


def _propagate_affine_2d_exact(
    Z: np.ndarray,
    dt_arr: np.ndarray,
    c_vec: np.ndarray,
    J_mat: np.ndarray,
) -> np.ndarray:
    """
    Propagación exacta vectorizada de `dZ/dt = c + J Z`:
      - Si `dt_arr` es uniforme (caso común anual/bienal), invoca `expm` una sola vez (`O(1)`).
      - Si es irregular, aplica fórmula analítica cerrada de Putzer sobre el vector `dt_arr`
        (o `expm` sobre pasos únicos).
    """
    aug = np.zeros((3, 3), dtype=np.float64)
    aug[:2, :2] = J_mat
    aug[:2, 2] = c_vec
    if float(np.max(dt_arr) - np.min(dt_arr)) <= 1e-9:
        M_exp = expm(aug * float(dt_arr[0]))
        return Z[:-1] @ M_exp[:2, :2].T + M_exp[:2, 2][None, :]

    M_stack = expm(aug[None, :, :] * dt_arr[:, None, None])  # (N-1, 3, 3) en C
    return np.einsum("nij,nj->ni", M_stack[:, :2, :2], Z[:-1]) + M_stack[:, :2, 2]


def fit_weak_esindy(
    t_years: np.ndarray,
    X: np.ndarray,
    *,
    pair_mode: str = "ideology_polarization",
    wsindy_min_nobs: int = 28,
    n_test_funcs: int = 28,
    support_frac: float = 0.16,
    poly_p: int = 4,
    stlsq_thresholds: Tuple[float, ...] = (0.0, 0.05, 0.12, 0.22),
    ridge: float = 1e-5,
    n_bags: int = 60,
    inclusion_prob: float = 0.60,
    neff_floor: float = 2.0,
    spline_n_grid: int = 25,
    spline_log10_min: float = -5.5,
    spline_log10_max: float = -0.5,
    rng: Optional[np.random.Generator] = None,
) -> Dict[str, Any]:
    """
    Ajusta Weak-SINDy + E-SINDy con BIC sobre `N_eff` común de residuos (`Q3 = A`):
      - Si `N < wsindy_min_nobs`, el descubrimiento no lineal completo se etiqueta
        `WSINDY_SUBUMBRAL_N`, pero se estima igualmente el operador lineal débil (`L1_LINEAR`)
        con *bagging* cuando `N >= 12` para disponer de `|Im(lambda)|` libre de diferencias finitas.
    """
    gen = np.random.default_rng(20261120) if rng is None else rng
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    X_det = ols_detrend_batch(t, X)
    n = t.size
    dt_arr = np.diff(t)

    if n < 12:
        return {
            "status": "INSUFFICIENT_N",
            "identifiable_nonlinear": False,
            "selected_library": "NONE",
            "neff_residual_shared": max(float(n - 1), float(neff_floor)),
            "neff_residual_raw": float(max(n - 1, 1)),
            "neff_floor_applied": True,
            "bic_table": [],
            "linear_im_lambda": 0.0,
            "linear_period_yr": None,
            "bag_prob_complex": 0.0,
            "bag_im_lambda_q10": 0.0,
            "bag_im_lambda_median": 0.0,
            "inclusion_probabilities": {},
        }

    W0, W1, W2 = build_weak_test_matrices(
        t, n_test_funcs=n_test_funcs, support_frac=support_frac, poly_p=poly_p
    )
    k_eq = W0.shape[0]
    max_k_per_eq = max(2, k_eq // 3)
    identifiable_nl = bool(n >= int(wsindy_min_nobs) and k_eq >= 9)

    if str(pair_mode) == "conjugate_2d":
        sx = max(float(np.std(X_det[:, 0])), 1e-12)
        sy = max(float(np.std(X_det[:, 1])), 1e-12)
        Z = np.ascontiguousarray(
            np.column_stack((X_det[:, 0] / sx, X_det[:, 1] / sy)), dtype=np.float64
        )
        # -int phi' Z dt = int phi * rhs(Z) dt
        B_lhs = -(W1 @ Z)  # (K, 2)

        x_c, y_c = Z[:, 0], Z[:, 1]
        r2_c = x_c * x_c + y_c * y_c
        Theta_full = np.column_stack(
            (
                np.ones(n, dtype=np.float64),
                x_c,
                y_c,
                x_c * x_c,
                x_c * y_c,
                y_c * y_c,
                x_c * r2_c,
                y_c * r2_c,
            )
        )
        term_names = ["1", "X", "Y", "X^2", "X*Y", "Y^2", "X*r^2", "Y*r^2"]
        G_full = W0 @ Theta_full  # (K, 8)

        # Escala de referencia de pasos para normalizar residuos 2D
        step_scales = np.maximum(np.std(np.diff(Z, axis=0), axis=0), 1e-6)

        def _eval_2d_coef_matrix(Xi_8x2: np.ndarray) -> Tuple[np.ndarray, float]:
            # Si no hay términos no lineales activos, propagación exacta expm
            if np.all(np.abs(Xi_8x2[3:, :]) <= 1e-12):
                c_v = Xi_8x2[0, :]
                J_m = Xi_8x2[1:3, :].T
                preds = _propagate_affine_2d_exact(Z, dt_arr, c_v, J_m)
            else:
                def _rhs_b(z_mat: np.ndarray) -> np.ndarray:
                    zx, zy = z_mat[:, 0], z_mat[:, 1]
                    zr2 = zx * zx + zy * zy
                    feat = np.column_stack(
                        (
                            np.ones_like(zx),
                            zx,
                            zy,
                            zx * zx,
                            zx * zy,
                            zy * zy,
                            zx * zr2,
                            zy * zr2,
                        )
                    )
                    return feat @ Xi_8x2

                preds = _propagate_2d_rhs_one_step(Z, dt_arr, _rhs_b)

            res = (Z[1:] - preds) / step_scales[None, :]
            rss = float(np.sum(res * res) / 2.0)
            return res, rss

        # Modelo de referencia completo (o L1_LINEAR si N < wsindy_min_nobs) para N_eff común (Q3=A)
        ref_cols = [0, 1, 2, 3, 4, 5, 6, 7] if identifiable_nl else [0, 1, 2]
        Xi_ref = np.zeros((8, 2), dtype=np.float64)
        for eq_j in range(2):
            Xi_ref[ref_cols, eq_j] = _stlsq_1d(
                G_full[:, ref_cols],
                B_lhs[:, eq_j],
                threshold=0.0,
                ridge=max(float(ridge), 1e-3),
                max_active=max_k_per_eq,
            )
        res_ref, _ = _eval_2d_coef_matrix(Xi_ref)
        neff_ref, neff_raw, floor_app, rho_res = compute_bretherton_neff_residual(
            res_ref, neff_floor=neff_floor
        )

        candidates: List[Dict[str, Any]] = []

        # L0_OU_DIAG: sin acoplamiento cruzado (X solo depende de X, Y solo de Y)
        Xi_l0 = np.zeros((8, 2), dtype=np.float64)
        Xi_l0[[0, 1], 0] = _stlsq_1d(G_full[:, [0, 1]], B_lhs[:, 0], threshold=0.0, ridge=ridge)
        Xi_l0[[0, 2], 1] = _stlsq_1d(G_full[:, [0, 2]], B_lhs[:, 1], threshold=0.0, ridge=ridge)
        _, rss_l0 = _eval_2d_coef_matrix(Xi_l0)
        k_l0 = int(np.sum(np.abs(Xi_l0) > 1e-10))
        candidates.append(
            {
                "library": "L0_OU_DIAG",
                "threshold": 0.0,
                "k_params": k_l0,
                "rss": round(rss_l0, 6),
                "bic": round(compute_bic_shared_neff(rss_l0, n - 1, k_l0, neff_ref), 4),
                "Xi": Xi_l0,
            }
        )

        # L1_LINEAR: acoplado 2x2 completo
        Xi_l1 = np.zeros((8, 2), dtype=np.float64)
        for eq_j in range(2):
            Xi_l1[:3, eq_j] = _stlsq_1d(G_full[:, :3], B_lhs[:, eq_j], threshold=0.0, ridge=ridge)
        _, rss_l1 = _eval_2d_coef_matrix(Xi_l1)
        k_l1 = int(np.sum(np.abs(Xi_l1) > 1e-10))
        candidates.append(
            {
                "library": "L1_LINEAR",
                "threshold": 0.0,
                "k_params": k_l1,
                "rss": round(rss_l1, 6),
                "bic": round(compute_bic_shared_neff(rss_l1, n - 1, k_l1, neff_ref), 4),
                "Xi": Xi_l1,
            }
        )

        if identifiable_nl:
            for lib_name, cols in (("L2_QUAD", [0, 1, 2, 3, 4, 5]), ("L3_HOPF", [0, 1, 2, 6, 7])):
                for thr in stlsq_thresholds:
                    if float(thr) <= 0.0:
                        continue
                    Xi_c = np.zeros((8, 2), dtype=np.float64)
                    for eq_j in range(2):
                        Xi_c[cols, eq_j] = _stlsq_1d(
                            G_full[:, cols],
                            B_lhs[:, eq_j],
                            threshold=float(thr),
                            ridge=ridge,
                            max_active=max_k_per_eq,
                        )
                    _, rss_c = _eval_2d_coef_matrix(Xi_c)
                    k_c = int(np.sum(np.abs(Xi_c) > 1e-10))
                    candidates.append(
                        {
                            "library": lib_name,
                            "threshold": float(thr),
                            "k_params": k_c,
                            "rss": round(rss_c, 6),
                            "bic": round(compute_bic_shared_neff(rss_c, n - 1, k_c, neff_ref), 4),
                            "Xi": Xi_c,
                        }
                    )

        best_cand = min(candidates, key=lambda c: float(c["bic"]))
        J_lin = Xi_l1[1:3, :].T
        _, im_lin = _eig_imag_abs_2x2(J_lin)
        t_lin = (2.0 * math.pi / im_lin) if im_lin > 1e-6 else None

        # E-SINDy Bagging 100% vectorizado en pila (n_bags, M, M) mediante un único np.linalg.solve
        nb = int(n_bags)
        b_idx_all = gen.integers(0, k_eq, size=(nb, k_eq))
        G_lin_b = G_full[:, :3][b_idx_all]  # (nb, K, 3)
        B_b = B_lhs[b_idx_all]  # (nb, K, 2)
        cn_lin = np.maximum(np.linalg.norm(G_lin_b, axis=1), 1e-12)  # (nb, 3)
        Gn_lin = G_lin_b / cn_lin[:, None, :]
        Gram_lin = np.einsum("bki,bkj->bij", Gn_lin, Gn_lin) + float(ridge) * np.eye(3)[None, :, :]
        Rhs_lin = np.einsum("bki,bkj->bij", Gn_lin, B_b)  # (nb, 3, 2)
        Xi_lin_b = np.linalg.solve(Gram_lin, Rhs_lin) / cn_lin[:, :, None]  # (nb, 3, 2)

        # Autovalores analíticos vectorizados de J_b = Xi_lin_b[:, 1:3, :].transpose(0, 2, 1)
        tr_b = Xi_lin_b[:, 1, 0] + Xi_lin_b[:, 2, 1]
        det_b = Xi_lin_b[:, 1, 0] * Xi_lin_b[:, 2, 1] - Xi_lin_b[:, 2, 0] * Xi_lin_b[:, 1, 1]
        disc_b = tr_b * tr_b - 4.0 * det_b
        bag_arr = np.where(disc_b < -1e-12, 0.5 * np.sqrt(np.maximum(-disc_b, 0.0)), 0.0)

        active_cols = [0, 1, 2, 6, 7] if identifiable_nl else [0, 1, 2]
        m_ac = len(active_cols)
        G_nl_b = G_full[:, active_cols][b_idx_all]  # (nb, K, m_ac)
        cn_nl = np.maximum(np.linalg.norm(G_nl_b, axis=1), 1e-12)
        Gn_nl = G_nl_b / cn_nl[:, None, :]
        Gram_nl = np.einsum("bki,bkj->bij", Gn_nl, Gn_nl) + float(ridge) * np.eye(m_ac)[None, :, :]
        Rhs_nl = np.einsum("bki,bkj->bij", Gn_nl, B_b)
        Xi_nl_n = np.linalg.solve(Gram_nl, Rhs_nl)  # (nb, m_ac, 2)
        thr_bag = 0.08 if identifiable_nl else 0.02
        inc_mat = np.mean((np.abs(Xi_nl_n) >= thr_bag).astype(np.float64), axis=0)  # (m_ac, 2)
        inc_probs = {
            f"{term_names[col_i]}_eq{eq_j}": round(float(inc_mat[idx_c, eq_j]), 3)
            for eq_j in range(2)
            for idx_c, col_i in enumerate(active_cols)
        }

    else:
        # Modo escalar de 2.º orden sobre el canal primario I(t) (libre de derivar I en términos lineales)
        si = max(float(np.std(X_det[:, 0])), 1e-12)
        i_obs = np.ascontiguousarray(X_det[:, 0] / si, dtype=np.float64)
        basis_i = precompute_spline_basis(
            t, n_grid=spline_n_grid, log10_min=spline_log10_min, log10_max=spline_log10_max
        )
        i_sm, di_sm, _, _, _ = smooth_batch_with_basis(basis_i, i_obs)
        Z2 = np.column_stack((i_obs, di_sm))
        step_scale_i = max(float(np.std(np.diff(i_obs))), 1e-6)

        # Ecuación de 2.º orden: int phi'' I dt = c0*(int phi dt) + c1*(int phi I dt)
        #                       + c2*(-int phi' I dt) + c3*(int phi I^2 dt)
        #                       + c4*(int phi I^3 dt) + c5*(int phi I^2 dI/dt dt)
        b_2nd = W2 @ i_obs  # (K,)
        G_2nd = np.column_stack(
            (
                W0 @ np.ones(n, dtype=np.float64),
                W0 @ i_obs,
                -(W1 @ i_obs),
                W0 @ (i_obs * i_obs),
                W0 @ (i_obs * i_obs * i_obs),
                W0 @ (i_obs * i_obs * di_sm),
            )
        )
        term_names = ["1", "I", "dI/dt", "I^2", "I^3", "I^2*dI/dt"]

        def _eval_2nd_order(c6: np.ndarray) -> Tuple[np.ndarray, float]:
            if np.all(np.abs(c6[3:]) <= 1e-12):
                c_vec = np.array([0.0, float(c6[0])], dtype=np.float64)
                J_m = np.array([[0.0, 1.0], [float(c6[1]), float(c6[2])]], dtype=np.float64)
                preds = _propagate_affine_2d_exact(Z2, dt_arr, c_vec, J_m)
            else:
                def _rhs2_b(z_mat: np.ndarray) -> np.ndarray:
                    iv, vv = z_mat[:, 0], z_mat[:, 1]
                    acc = (
                        c6[0]
                        + c6[1] * iv
                        + c6[2] * vv
                        + c6[3] * iv * iv
                        + c6[4] * iv * iv * iv
                        + c6[5] * iv * iv * vv
                    )
                    return np.column_stack((vv, acc))

                preds = _propagate_2d_rhs_one_step(Z2, dt_arr, _rhs2_b)

            res = (i_obs[1:] - preds[:, 0]) / step_scale_i
            return res, float(np.sum(res * res))

        ref_cols = [0, 1, 2, 3, 4, 5] if identifiable_nl else [0, 1, 2]
        c_ref = np.zeros(6, dtype=np.float64)
        c_ref[ref_cols] = _stlsq_1d(
            G_2nd[:, ref_cols], b_2nd, threshold=0.0, ridge=max(float(ridge), 1e-3), max_active=max_k_per_eq
        )
        res_ref, _ = _eval_2nd_order(c_ref)
        neff_ref, neff_raw, floor_app, rho_res = compute_bretherton_neff_residual(
            res_ref, neff_floor=neff_floor
        )

        candidates = []
        # L0_OU1D: -(int phi' I dt) = a0*(int phi dt) + a1*(int phi I dt)
        b_1st = -(W1 @ i_obs)
        G_1st = np.column_stack((W0 @ np.ones(n, dtype=np.float64), W0 @ i_obs))
        c_ou = _stlsq_1d(G_1st, b_1st, threshold=0.0, ridge=ridge)
        # Propagación exacta 1D: dI/dt = c_ou[0] + c_ou[1]*I
        preds_ou = np.empty(n - 1, dtype=np.float64)
        a1_ou = float(c_ou[1])
        a0_ou = float(c_ou[0])
        for i_step in range(n - 1):
            dt_s = float(dt_arr[i_step])
            if abs(a1_ou) > 1e-8:
                e_a = math.exp(np.clip(a1_ou * dt_s, -20.0, 5.0))
                preds_ou[i_step] = e_a * i_obs[i_step] + ((e_a - 1.0) / a1_ou) * a0_ou
            else:
                preds_ou[i_step] = i_obs[i_step] + a0_ou * dt_s
        res_ou = (i_obs[1:] - preds_ou) / step_scale_i
        rss_ou = float(np.sum(res_ou * res_ou))
        k_ou = int(np.sum(np.abs(c_ou) > 1e-10))
        candidates.append(
            {
                "library": "L0_OU1D",
                "threshold": 0.0,
                "k_params": k_ou,
                "rss": round(rss_ou, 6),
                "bic": round(compute_bic_shared_neff(rss_ou, n - 1, k_ou, neff_ref), 4),
            }
        )

        # L1_DAMPED_2ND
        c_l1 = np.zeros(6, dtype=np.float64)
        c_l1[:3] = _stlsq_1d(G_2nd[:, :3], b_2nd, threshold=0.0, ridge=ridge)
        _, rss_l1 = _eval_2nd_order(c_l1)
        k_l1 = int(np.sum(np.abs(c_l1) > 1e-10))
        candidates.append(
            {
                "library": "L1_DAMPED_2ND",
                "threshold": 0.0,
                "k_params": k_l1,
                "rss": round(rss_l1, 6),
                "bic": round(compute_bic_shared_neff(rss_l1, n - 1, k_l1, neff_ref), 4),
            }
        )

        if identifiable_nl:
            for lib_name, cols in (("L2_DUFFING", [0, 1, 2, 3, 4]), ("L3_VDP_HOPF", [0, 1, 2, 4, 5])):
                for thr in stlsq_thresholds:
                    if float(thr) <= 0.0:
                        continue
                    c_cand = np.zeros(6, dtype=np.float64)
                    c_cand[cols] = _stlsq_1d(
                        G_2nd[:, cols],
                        b_2nd,
                        threshold=float(thr),
                        ridge=ridge,
                        max_active=max_k_per_eq,
                    )
                    _, rss_c = _eval_2nd_order(c_cand)
                    k_c = int(np.sum(np.abs(c_cand) > 1e-10))
                    candidates.append(
                        {
                            "library": lib_name,
                            "threshold": float(thr),
                            "k_params": k_c,
                            "rss": round(rss_c, 6),
                            "bic": round(compute_bic_shared_neff(rss_c, n - 1, k_c, neff_ref), 4),
                        }
                    )

        best_cand = min(candidates, key=lambda c: float(c["bic"]))
        J_lin = np.array([[0.0, 1.0], [float(c_l1[1]), float(c_l1[2])]], dtype=np.float64)
        _, im_lin = _eig_imag_abs_2x2(J_lin)
        t_lin = (2.0 * math.pi / im_lin) if im_lin > 1e-6 else None

        nb = int(n_bags)
        b_idx_all = gen.integers(0, k_eq, size=(nb, k_eq))
        G_lin_b = G_2nd[:, :3][b_idx_all]  # (nb, K, 3)
        b_vec_b = b_2nd[b_idx_all]  # (nb, K)
        cn_lin = np.maximum(np.linalg.norm(G_lin_b, axis=1), 1e-12)
        Gn_lin = G_lin_b / cn_lin[:, None, :]
        Gram_lin = np.einsum("bki,bkj->bij", Gn_lin, Gn_lin) + float(ridge) * np.eye(3)[None, :, :]
        Rhs_lin = np.einsum("bki,bk->bi", Gn_lin, b_vec_b)[:, :, None]
        cb_all = (np.linalg.solve(Gram_lin, Rhs_lin)[:, :, 0]) / cn_lin  # (nb, 3)
        # Jb = [[0, 1], [c1, c2]] -> tr = c2, det = -c1 -> disc = c2^2 + 4*c1
        disc_b = cb_all[:, 2] * cb_all[:, 2] + 4.0 * cb_all[:, 1]
        bag_arr = np.where(disc_b < -1e-12, 0.5 * np.sqrt(np.maximum(-disc_b, 0.0)), 0.0)

        active_cols = [0, 1, 2, 4, 5] if identifiable_nl else [0, 1, 2]
        m_ac = len(active_cols)
        G_nl_b = G_2nd[:, active_cols][b_idx_all]
        cn_nl = np.maximum(np.linalg.norm(G_nl_b, axis=1), 1e-12)
        Gn_nl = G_nl_b / cn_nl[:, None, :]
        Gram_nl = np.einsum("bki,bkj->bij", Gn_nl, Gn_nl) + float(ridge) * np.eye(m_ac)[None, :, :]
        Rhs_nl = np.einsum("bki,bk->bi", Gn_nl, b_vec_b)[:, :, None]
        cb_nl_n = np.linalg.solve(Gram_nl, Rhs_nl)[:, :, 0]
        thr_bag = 0.08 if identifiable_nl else 0.02
        inc_1d = np.mean((np.abs(cb_nl_n) >= thr_bag).astype(np.float64), axis=0)
        inc_probs = {
            term_names[col_i]: round(float(inc_1d[idx_c]), 3)
            for idx_c, col_i in enumerate(active_cols)
        }

    bic_clean = [
        {k: v for k, v in c.items() if k != "Xi"}
        for c in sorted(candidates, key=lambda item: float(item["bic"]))
    ]
    prob_complex = float(np.mean(bag_arr > 1e-4))
    im_q10 = float(np.quantile(bag_arr, 0.10))
    im_med = float(np.median(bag_arr))
    active_esindy_terms = sorted(
        term_k for term_k, prob_v in inc_probs.items() if float(prob_v) >= float(inclusion_prob)
    )

    return {
        "status": "OK" if identifiable_nl else "WSINDY_SUBUMBRAL_N",
        "identifiable_nonlinear": identifiable_nl,
        "n_test_equations": int(k_eq),
        "selected_library": str(best_cand["library"]),
        "selected_bic": float(best_cand["bic"]),
        "neff_residual_shared": round(float(neff_ref), 4),
        "neff_residual_raw": round(float(neff_raw), 4),
        "neff_floor_applied": bool(floor_app),
        "residual_rho1": round(float(rho_res), 4),
        "bic_table": bic_clean[:6],
        "linear_im_lambda": round(float(im_lin), 5),
        "linear_period_yr": round(float(t_lin), 4) if t_lin is not None else None,
        "bag_prob_complex": round(prob_complex, 4),
        "bag_im_lambda_q10": round(im_q10, 5),
        "bag_im_lambda_median": round(im_med, 5),
        "inclusion_probabilities": inc_probs,
        "active_esindy_terms": active_esindy_terms,
    }
