"""Generadores vectorizados de subrogados nulos (`IAAFT`, `OU` exacto, `CAR(2)` sobreamortiguado).

Blindaje Anti-Slutsky-Yule:
  - `iaaft_batch`: bloqueado estrictamente (`IrregularGridError`) cuando `CV_dt >= 0.05` (`Spec M2`).
  - `overdamped_car2_batch`: proceso continuo de segundo orden restringido a raíces reales negativas
    (`Im(lambda) == 0`, espectro estrictamente monótono decreciente `S(w)`) más ruido blanco de
    medición, ajustado por máxima verosimilitud gaussiana exacta de Kalman sobre `t_years` reales.
    Cubre como casos particulares `OU(1)`/`AR(1)` (`N1`, `N4`), paseos lentos *detrended* (`N3`) y
    filtros suavizados `AR(1)+MA/IRT` (`N2_AR1_SMOOTH`) sin permitir jamás resonancias cíclicas.
  - `ou_2d_reversible_batch`: nulo 2D con balance detallado exacto (`L_z == 0`) sobre `t_years` reales.
"""

from __future__ import annotations

import math
from typing import Dict, Optional, Tuple

import numpy as np


class IrregularGridError(ValueError):
    """Se dispara al invocar métodos exclusivos de malla uniforme (`CV_dt < 0.05`) sobre mallas irregulares."""


def check_grid_cv(t_years: np.ndarray) -> float:
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    dt = np.diff(t)
    m = float(np.mean(dt))
    return float(np.std(dt) / m) if m > 1e-12 else 0.0


def ols_detrend_batch(t_years: np.ndarray, Y: np.ndarray) -> np.ndarray:
    """Remueve tendencia lineal OLS `alpha + beta * t_years` simultáneamente en `(N, B)`."""
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    tc = t - float(np.mean(t))
    denom = max(float(np.dot(tc, tc)), 1e-15)
    squeeze = Y.ndim == 1
    Ym = np.ascontiguousarray(Y[:, None] if squeeze else Y, dtype=np.float64)
    Yc = Ym - np.mean(Ym, axis=0, keepdims=True)
    slopes = (tc @ Yc) / denom
    out = Yc - tc[:, None] * slopes[None, :]
    return np.ascontiguousarray(out[:, 0] if squeeze else out, dtype=np.float64)


def iaaft_batch(
    t_years: np.ndarray,
    values: np.ndarray,
    n_surrogates: int,
    rng: np.random.Generator,
    *,
    max_iter: int = 60,
    cv_limit: float = 0.05,
) -> np.ndarray:
    """
    Iterative Amplitude Adjusted Fourier Transform (`Schreiber & Schmitz 1996`) vectorizado `(N, B)`.
    Lanza `IrregularGridError` si `CV_dt >= 0.05` (`DATA_QUALITY_SPEC.md` §2 `M2`).
    """
    cv = check_grid_cv(t_years)
    if cv >= float(cv_limit):
        raise IrregularGridError(
            f"IAAFT prohibido en malla irregular (CV_dt={cv:.4f} >= {cv_limit:.2f}; Spec M2)."
        )
    x = np.ascontiguousarray(values, dtype=np.float64)
    n = x.size
    b = int(n_surrogates)
    sorted_x = np.sort(x)
    target_amp = np.abs(np.fft.rfft(x))[:, None]  # (F_rfft, 1)

    cur = np.empty((n, b), dtype=np.float64)
    for j in range(b):
        cur[:, j] = rng.permutation(x)

    for _ in range(int(max_iter)):
        spec = np.fft.rfft(cur, axis=0)
        phases = np.angle(spec)
        adj_spec = target_amp * np.exp(1j * phases)
        y_time = np.fft.irfft(adj_spec, n=n, axis=0)
        ranks = np.argsort(np.argsort(y_time, axis=0), axis=0)
        cur = sorted_x[ranks]

    return np.ascontiguousarray(cur, dtype=np.float64)


def fit_ou_1d_exact_mle(t_years: np.ndarray, values: np.ndarray) -> Tuple[float, float]:
    """Ajusta `(theta, stationary_std)` de un proceso OU 1D exacto de forma 100% vectorizada."""
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    x = ols_detrend_batch(t, values)
    n = x.size
    dt = np.diff(t)
    s_tot = max(float(np.std(x, ddof=1)), 1e-8)
    xn = x / s_tot

    theta_grid = np.logspace(-2.3, 0.8, 48) / max(float(np.median(dt)), 0.1)  # (G,)
    phi = np.exp(-theta_grid[:, None] * dt[None, :])  # (G, N-1)
    one_m_p2 = np.maximum(1.0 - phi * phi, 1e-8)
    res = xn[None, 1:] - phi * xn[None, :-1]  # (G, N-1)
    v_hat = np.maximum((xn[0] * xn[0] + np.sum((res * res) / one_m_p2, axis=1)) / float(n), 1e-8)
    nll = 0.5 * (float(n) * np.log(v_hat) + np.sum(np.log(one_m_p2), axis=1) + float(n))
    best_idx = int(np.argmin(nll))
    return (float(theta_grid[best_idx]), s_tot * math.sqrt(float(v_hat[best_idx])))


def ou_exact_1d_batch(
    t_years: np.ndarray,
    values: np.ndarray,
    n_surrogates: int,
    rng: np.random.Generator,
    *,
    theta_override: Optional[float] = None,
    std_override: Optional[float] = None,
) -> Tuple[np.ndarray, Dict[str, float]]:
    """Genera en bloque `(N, B)` realizaciones OU 1D continuas exactas en `t_years`."""
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    n = t.size
    b = int(n_surrogates)
    th, st = fit_ou_1d_exact_mle(t, values)
    if theta_override is not None:
        th = float(theta_override)
    if std_override is not None:
        st = float(std_override)

    dt = np.diff(t)
    phi = np.exp(-th * dt)
    cond_sig = st * np.sqrt(np.maximum(1.0 - phi * phi, 0.0))

    out = np.empty((n, b), dtype=np.float64)
    out[0, :] = st * rng.standard_normal(b)
    eps = rng.standard_normal((n - 1, b))
    for i in range(n - 1):
        out[i + 1, :] = phi[i] * out[i, :] + cond_sig[i] * eps[i, :]

    return np.ascontiguousarray(out, dtype=np.float64), {"theta": th, "std": st}


def _car2_real_transition_2x2(g1: float, g2: float, dt: float) -> Tuple[np.ndarray, np.ndarray]:
    """
    Propagador exacto en `O(1)` cerrado para el sistema sobreamortiguado de raíces reales:
        du_1 = -g1 * u_1 dt + dW
        du_2 = (g1 * u_1 - g2 * u_2) dt
    `u_2(t)` tiene densidad espectral `S(w) ~ g1^2 / ((w^2 + g1^2)(w^2 + g2^2))` estrictamente
    monótona decreciente (`Im(lambda) == 0`). Si `g2 -> inf`, `u_2 -> u_1` (`OU(1)` puro).
    """
    e1 = math.exp(-g1 * dt)
    e2 = math.exp(-g2 * dt)
    if abs(g2 - g1) < 1e-5:
        g = 0.5 * (g1 + g2)
        eg = math.exp(-g * dt)
        Phi = np.array([[eg, 0.0], [g * dt * eg, eg]], dtype=np.float64)
        s11 = 1.0 / (2.0 * g)
        s12 = 1.0 / (4.0 * g)
        s22 = 1.0 / (4.0 * g)
    else:
        c12 = g1 * (e1 - e2) / (g2 - g1)
        Phi = np.array([[e1, 0.0], [c12, e2]], dtype=np.float64)
        s11 = 1.0 / (2.0 * g1)
        s12 = g1 / (2.0 * g1 * (g1 + g2))
        s22 = (g1 * g1) / (2.0 * g2 * g1 * (g1 + g2))

    Sigma_inf = np.array([[s11, s12], [s12, s22]], dtype=np.float64)
    return Phi, Sigma_inf


def overdamped_car2_batch(
    t_years: np.ndarray,
    values: np.ndarray,
    n_surrogates: int,
    rng: np.random.Generator,
) -> Tuple[np.ndarray, Dict[str, float]]:
    """
    Nulo rojo no oscilatorio de 2 polos reales (`CAR(2)` sobreamortiguado + ruido blanco de
    medición) ajustado por verosimilitud exacta de Kalman 2D sobre la serie *detrended* en
    `t_years` reales, y simulado vectorialmente en `(N, B)`.

    Garantía matemática: como `g1, g2 > 0` son reales, `S_null(w)` carece de picos interiores
    en `w > 0` (conserva potencia frente a ciclos verdaderos) pero captura tanto `OU(1)` como
    `AR(1)` suavizado por media móvil / IRT (`N2_AR1_SMOOTH`).
    """
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    x = ols_detrend_batch(t, values)
    n = x.size
    b = int(n_surrogates)
    dt_arr = np.diff(t)
    med_dt = max(float(np.median(dt_arr)), 0.1)

    std_x = max(float(np.std(x, ddof=1)), 1e-8)
    xn = x / std_x

    # Candidatos en escala natural de paso: incluye límite OU(1) (g2 muy grande) y cascadas suaves
    g1_cands = np.array([0.04, 0.12, 0.30, 0.65, 1.30], dtype=np.float64) / med_dt
    g2_mults = np.array([1.60, 5.0, 40.0], dtype=np.float64)  # 40x ~ OU(1) puro
    meas_fracs = np.array([0.005, 0.08, 0.35], dtype=np.float64)

    # Aplanar rejilla de P = 96 tuplas (g1, g2, mf) para evaluar Kalman en paralelo en O(N) puro
    g1_mesh, mult_mesh, mf_mesh = np.meshgrid(g1_cands, g2_mults, meas_fracs, indexing="ij")
    g1_v = g1_mesh.ravel()  # (P,)
    g2_v = (g1_mesh * mult_mesh).ravel()  # (P,)
    mf_v = mf_mesh.ravel()  # (P,)
    p_cnt = g1_v.size

    # Covarianzas estacionarias exactas vectorizadas (P,)
    s11_inf = 1.0 / (2.0 * g1_v)
    s12_inf = 1.0 / (2.0 * (g1_v + g2_v))
    s22_inf = g1_v / (2.0 * g2_v * (g1_v + g2_v))
    h1_v = 1.0 / np.sqrt(np.maximum(s22_inf, 1e-12))
    h1_sq = h1_v * h1_v
    r_var_v = mf_v / np.maximum(1.0 - mf_v, 1e-6)

    # Matrices de transición Phi (P, N-1) exactas (g2_mults >= 1.05 => g2 - g1 > 0 garantizado)
    e1_mat = np.exp(-g1_v[:, None] * dt_arr[None, :])  # (P, N-1)
    e2_mat = np.exp(-g2_v[:, None] * dt_arr[None, :])  # (P, N-1)
    c12_mat = (g1_v / (g2_v - g1_v))[:, None] * (e1_mat - e2_mat)  # (P, N-1)

    # Q_step = Sigma_inf - Phi @ Sigma_inf @ Phi^T componente a componente (P, N-1)
    q00_mat = s11_inf[:, None] * (1.0 - e1_mat * e1_mat)
    q01_mat = s12_inf[:, None] - e1_mat * (c12_mat * s11_inf[:, None] + e2_mat * s12_inf[:, None])
    q11_mat = s22_inf[:, None] - (
        c12_mat * (c12_mat * s11_inf[:, None] + e2_mat * s12_inf[:, None])
        + e2_mat * (c12_mat * s12_inf[:, None] + e2_mat * s22_inf[:, None])
    )

    m0 = np.zeros(p_cnt, dtype=np.float64)
    m1 = np.zeros(p_cnt, dtype=np.float64)
    p00 = s11_inf.copy()
    p01 = s12_inf.copy()
    p11 = s22_inf.copy()
    quad_sum = np.zeros(p_cnt, dtype=np.float64)
    logdet_sum = np.zeros(p_cnt, dtype=np.float64)

    for i in range(n):
        f_var = np.maximum(h1_sq * p11 + r_var_v, 1e-10)
        innov = float(xn[i]) - h1_v * m1
        quad_sum += (innov * innov) / f_var
        logdet_sum += np.log(f_var)

        k0 = (p01 * h1_v) / f_var
        k1 = (p11 * h1_v) / f_var
        m0 = m0 + k0 * innov
        m1 = m1 + k1 * innov
        old_p01 = p01
        old_p11 = p11
        p00 = p00 - k0 * h1_v * old_p01
        p01 = old_p01 - k0 * h1_v * old_p11
        p11 = old_p11 - k1 * h1_v * old_p11

        if i < n - 1:
            e1_i = e1_mat[:, i]
            e2_i = e2_mat[:, i]
            c12_i = c12_mat[:, i]
            nm0 = e1_i * m0
            nm1 = c12_i * m0 + e2_i * m1
            m0, m1 = nm0, nm1

            np00 = e1_i * e1_i * p00 + q00_mat[:, i]
            np01 = e1_i * (c12_i * p00 + e2_i * p01) + q01_mat[:, i]
            np11 = (
                c12_i * (c12_i * p00 + 2.0 * e2_i * p01) + e2_i * e2_i * p11 + q11_mat[:, i]
            )
            p00, p01, p11 = np00, np01, np11

    scale_all = np.maximum(quad_sum / float(n), 1e-10)
    nll_all = 0.5 * (float(n) * np.log(scale_all) + logdet_sum + float(n))
    best_p = int(np.argmin(nll_all))

    g1_opt = float(g1_v[best_p])
    g2_opt = float(g2_v[best_p])
    r_var_opt = float(r_var_v[best_p])
    scale_opt = float(scale_all[best_p])
    _, Sig_inf = _car2_real_transition_2x2(g1_opt, g2_opt, 1.0)
    Sig_inf = 0.5 * (Sig_inf + Sig_inf.T)
    h1 = 1.0 / math.sqrt(max(float(Sig_inf[1, 1]), 1e-12))
    amp = std_x * math.sqrt(scale_opt)

    # Cholesky 2x2 cerrado exacto para Sigma_inf y para cada paso Q_i (cero llamadas a eigh en bucle)
    l0_00 = math.sqrt(max(float(Sig_inf[0, 0]), 1e-15))
    l0_10 = float(Sig_inf[1, 0]) / l0_00
    l0_11 = math.sqrt(max(float(Sig_inf[1, 1]) - l0_10 * l0_10, 0.0))

    z0 = rng.standard_normal((2, b))
    s0 = l0_00 * z0[0]
    s1 = l0_10 * z0[0] + l0_11 * z0[1]
    Y_lat = np.empty((n, b), dtype=np.float64)
    Y_lat[0, :] = h1 * s1

    z_proc = rng.standard_normal((n - 1, 2, b))
    s00_inf, s01_inf, s11_inf_sc = float(Sig_inf[0, 0]), float(Sig_inf[0, 1]), float(Sig_inf[1, 1])
    for i in range(n - 1):
        Phi_i, _ = _car2_real_transition_2x2(g1_opt, g2_opt, float(dt_arr[i]))
        p00_f, p10_f, p11_f = float(Phi_i[0, 0]), float(Phi_i[1, 0]), float(Phi_i[1, 1])
        q00 = max(s00_inf * (1.0 - p00_f * p00_f), 1e-16)
        q10 = s01_inf - p00_f * (p10_f * s00_inf + p11_f * s01_inf)
        q11 = s11_inf_sc - (
            p10_f * (p10_f * s00_inf + 2.0 * p11_f * s01_inf) + p11_f * p11_f * s11_inf_sc
        )
        li_00 = math.sqrt(q00)
        li_10 = q10 / li_00
        li_11 = math.sqrt(max(q11 - li_10 * li_10, 0.0))

        ns0 = p00_f * s0 + li_00 * z_proc[i, 0]
        ns1 = p10_f * s0 + p11_f * s1 + li_10 * z_proc[i, 0] + li_11 * z_proc[i, 1]
        s0, s1 = ns0, ns1
        Y_lat[i + 1, :] = h1 * s1

    meas_noise = math.sqrt(max(r_var_opt, 0.0)) * rng.standard_normal((n, b))
    Y_out = amp * (Y_lat + meas_noise)
    return np.ascontiguousarray(Y_out, dtype=np.float64), {
        "g1": g1_opt,
        "g2": g2_opt,
        "meas_ratio": r_var_opt,
        "amp": amp,
    }


def car2_2d_reversible_batch(
    t_years: np.ndarray,
    X_2d: np.ndarray,
    n_surrogates: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """
    Genera en bloque `(B, N, 2)` procesos 2D reversibles con suavidad `CAR(2)` sobreamortiguada:
      1. Remueve deriva lineal OLS (`X_det`).
      2. Diagonaliza la covarianza instantánea `Sigma_emp = V diag(w) V^T` para obtener dos
         modos propios ortogonales e incorrelados `M_obs = X_det @ V`.
      3. Simula `B` realizaciones independientes `overdamped_car2_batch` para cada modo propio
         (capturando tanto rugosidad `OU(1)` como suavidad `AR(1)+MA/IRT` sin permitir oscilación)
         y re-proyecta con `V` al plano `(X, Y)`.
    Al ser estadísticamente independientes los dos modos propios estacionarios, el balance
    detallado es exacto y la corriente de probabilidad / momento angular neto analítico es `L_z == 0`.
    """
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    X_det = ols_detrend_batch(t, X_2d)
    n = t.size
    b = int(n_surrogates)

    cov_emp = np.cov(X_det.T, ddof=1) if n > 2 else np.eye(2, dtype=np.float64)
    cov_emp = 0.5 * (cov_emp + cov_emp.T) + 1e-10 * np.eye(2, dtype=np.float64)
    _, v_c = np.linalg.eigh(cov_emp)  # (2, 2) ortonormal

    modes_obs = X_det @ v_c  # (N, 2)
    m0_surr, _ = overdamped_car2_batch(t, modes_obs[:, 0], b, rng)  # (N, B)
    m1_surr, _ = overdamped_car2_batch(t, modes_obs[:, 1], b, rng)  # (N, B)

    modes_stack = np.stack((m0_surr, m1_surr), axis=0)  # (2, N, B)
    out = np.einsum("jk,kib->bij", v_c, modes_stack)
    return np.ascontiguousarray(out, dtype=np.float64)


def ou_2d_reversible_batch(
    t_years: np.ndarray,
    X_2d: np.ndarray,
    n_surrogates: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """
    Genera en bloque `(B, N, 2)` procesos OU 2D reversibles ajustados a la covarianza
    instantánea y tasas de relajación marginales de `X_2d`, imponiendo balance detallado
    exacto (`A Sigma + Sigma A^T = -Q` con `A Sigma == Sigma A^T` => `L_z == 0`).
    """
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    X_det = ols_detrend_batch(t, X_2d)
    n = t.size
    b = int(n_surrogates)
    dt_arr = np.diff(t)

    th0, _ = fit_ou_1d_exact_mle(t, X_det[:, 0])
    th1, _ = fit_ou_1d_exact_mle(t, X_det[:, 1])

    cov_emp = np.cov(X_det.T, ddof=1) if n > 2 else np.eye(2, dtype=np.float64)
    cov_emp = 0.5 * (cov_emp + cov_emp.T) + 1e-8 * np.eye(2, dtype=np.float64)
    w_c, v_c = np.linalg.eigh(cov_emp)
    w_c = np.maximum(w_c, 1e-8)
    # En la base propia ortonormal v_c de Sigma_target, dos modos OU independientes con varianzas w_c
    # y tasas rates satisfacen A = -v_c diag(rates) v_c^T y A Sigma == Sigma A^T (L_z == 0 exacto)
    rates = np.array([min(th0, th1), max(th0, th1)], dtype=np.float64)
    sqrt_wc = np.sqrt(w_c)  # (2,)
    phi_modes = np.exp(-rates[:, None] * dt_arr[None, :])  # (2, N-1)
    sig_modes = sqrt_wc[:, None] * np.sqrt(np.maximum(1.0 - phi_modes * phi_modes, 0.0))  # (2, N-1)

    modes = np.empty((2, n, b), dtype=np.float64)
    modes[:, 0, :] = sqrt_wc[:, None] * rng.standard_normal((2, b))
    z_all = rng.standard_normal((2, n - 1, b))
    for i in range(n - 1):
        modes[:, i + 1, :] = phi_modes[:, i : i + 1] * modes[:, i, :] + sig_modes[:, i : i + 1] * z_all[:, i, :]

    # Proyectar modos independientes de vuelta al espacio observado: X[b, i, :] = (v_c @ modes[:, i, b])^T
    out = np.einsum("jk,kib->bij", v_c, modes)
    return np.ascontiguousarray(out, dtype=np.float64)


def block_bootstrap_irregular(
    t_years: np.ndarray,
    values: np.ndarray,
    block_yr: float,
    n_surrogates: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """
    Block bootstrap estacionario circular indexado por ventanas temporales de ancho `block_yr`
    evaluado sobre los índices observados sin interpolar (respaldo no paramétrico para Gate 3).
    """
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    x = ols_detrend_batch(t, values)
    n = t.size
    b = int(n_surrogates)
    mean_dt = max(float(np.mean(np.diff(t))), 0.1)
    blk_len = max(2, min(n // 2, int(round(float(block_yr) / mean_dt))))
    p_geom = 1.0 / float(blk_len)

    out = np.empty((n, b), dtype=np.float64)
    for j in range(b):
        idx = rng.integers(0, n)
        for i in range(n):
            out[i, j] = x[idx]
            if float(rng.random()) < p_geom:
                idx = int(rng.integers(0, n))
            else:
                idx = (idx + 1) % n
    return np.ascontiguousarray(out, dtype=np.float64)
