"""Análisis espectral y tiempo-frecuencia exacto sobre mallas irregulares (`GLS` + `WWZ`).

1. `gls_periodogram_batch`: Periodograma Generalizado de Lomb-Scargle (`Zechmeister & Kürster 2009`)
   con media flotante y pesos de observación, vectorizado matricialmente `(F × B)` en `float64`.
2. `evaluate_gls_against_red_null`: Contraste REDFIT de familia completa (`max_f P(f)/E_null[P(f)]`)
   frente a `B` subrogados continuos no oscilatorios (`CAR(2)` sobreamortiguado de raíces reales).
3. `compute_wwz_morlet`: Weighted Wavelet Z-Transform de `Foster (1996)` sobre `t_years` exactos
   con máscara de Cono de Influencia (`COI`), cresta de período instantáneo `T(t)` y contraste
   de deriva secular `dT/dt` (Pregunta #4 del Manifiesto).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

import numpy as np

from politopus.surrogates import (
    check_grid_cv,
    iaaft_batch,
    ols_detrend_batch,
    overdamped_car2_batch,
)


@dataclass(frozen=True)
class PrecomputedGLSBasis:
    """Factores trigonométricos ponderados dependientes solo de `(t_years, weights, freqs)`."""

    t_years: np.ndarray
    freqs: np.ndarray  # ciclos por año (F,)
    omegas: np.ndarray  # rad por año (F,)
    weights_norm: np.ndarray  # suma == 1.0 (N,)
    cos_mat: np.ndarray  # (F, N)
    sin_mat: np.ndarray  # (F, N)
    CC: np.ndarray  # (F,)
    SS: np.ndarray  # (F,)
    CS: np.ndarray  # (F,)
    denom_D: np.ndarray  # (F,)


def build_frequency_grid(
    t_years: np.ndarray,
    *,
    min_cycles_in_span: float = 1.75,
    nyquist_factor: float = 1.0,
    oversample: int = 8,
) -> np.ndarray:
    """Construye la rejilla de frecuencias `f` (ciclos/año) respetando Span y pseudo-Nyquist mediano."""
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    span = max(float(t[-1] - t[0]), 1e-6)
    med_dt = max(float(np.median(np.diff(t))), 1e-6)

    f_min = float(min_cycles_in_span) / span
    f_max = float(nyquist_factor) / (2.0 * med_dt)
    if f_max <= f_min * 1.05:
        f_max = f_min * 2.0

    df = 1.0 / (span * max(int(oversample), 1))
    n_f = max(24, min(600, int(math.ceil((f_max - f_min) / df)) + 1))
    return np.ascontiguousarray(np.linspace(f_min, f_max, n_f, dtype=np.float64), dtype=np.float64)


def precompute_gls_basis(
    t_years: np.ndarray,
    weights: Optional[np.ndarray] = None,
    *,
    freqs: Optional[np.ndarray] = None,
    min_cycles_in_span: float = 1.75,
    nyquist_factor: float = 1.0,
    oversample: int = 8,
) -> PrecomputedGLSBasis:
    """Precalcula en `float64 C_CONTIGUOUS` las matrices de Zechmeister & Kürster (2009)."""
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    n = t.size
    if weights is None:
        w = np.full(n, 1.0 / float(n), dtype=np.float64)
    else:
        wr = np.ascontiguousarray(weights, dtype=np.float64)
        wc = np.where(np.isfinite(wr) & (wr > 1e-12), wr, 1.0)
        w = wc / max(float(np.sum(wc)), 1e-15)

    f_arr = (
        np.ascontiguousarray(freqs, dtype=np.float64)
        if freqs is not None
        else build_frequency_grid(
            t,
            min_cycles_in_span=min_cycles_in_span,
            nyquist_factor=nyquist_factor,
            oversample=oversample,
        )
    )
    omegas = 2.0 * math.pi * f_arr
    # Referenciar t respecto a t[0] mejora condicionamiento de fase en años calendario ~2000
    t_rel = t - float(t[0])
    phase = omegas[:, None] * t_rel[None, :]  # (F, N)
    cos_m = np.cos(phase)
    sin_m = np.sin(phase)

    C = cos_m @ w  # (F,)
    S = sin_m @ w  # (F,)
    CC = (cos_m * cos_m) @ w - C * C
    SS = (sin_m * sin_m) @ w - S * S
    CS = (cos_m * sin_m) @ w - C * S
    D = np.maximum(CC * SS - CS * CS, 1e-15)

    return PrecomputedGLSBasis(
        t_years=t,
        freqs=f_arr,
        omegas=np.ascontiguousarray(omegas, dtype=np.float64),
        weights_norm=np.ascontiguousarray(w, dtype=np.float64),
        cos_mat=np.ascontiguousarray(cos_m, dtype=np.float64),
        sin_mat=np.ascontiguousarray(sin_m, dtype=np.float64),
        CC=np.ascontiguousarray(CC, dtype=np.float64),
        SS=np.ascontiguousarray(SS, dtype=np.float64),
        CS=np.ascontiguousarray(CS, dtype=np.float64),
        denom_D=np.ascontiguousarray(D, dtype=np.float64),
    )


def gls_periodogram_batch(basis: PrecomputedGLSBasis, Y_batch: np.ndarray) -> np.ndarray:
    """
    Evalúa el periodograma GLS exacto `P(f) in [0, 1]` simultáneamente sobre `B` series `(N, B)`
    mediante dos productos matriciales BLAS `dgemm`.
    """
    squeeze = Y_batch.ndim == 1
    Y = np.ascontiguousarray(Y_batch[:, None] if squeeze else Y_batch, dtype=np.float64)
    w = basis.weights_norm  # (N,)

    y_mean = w @ Y  # (B,)
    Y_c = Y - y_mean[None, :]  # (N, B)
    wY_c = w[:, None] * Y_c  # (N, B)
    YY = np.maximum(w @ (Y_c * Y_c), 1e-15)  # (B,)

    YC = basis.cos_mat @ wY_c  # (F, B)
    YS = basis.sin_mat @ wY_c  # (F, B)

    num = (
        basis.SS[:, None] * (YC * YC)
        + basis.CC[:, None] * (YS * YS)
        - 2.0 * basis.CS[:, None] * YC * YS
    )
    P = np.clip(num / (basis.denom_D[:, None] * YY[None, :]), 0.0, 1.0)
    return np.ascontiguousarray(P[:, 0] if squeeze else P, dtype=np.float64)


def _daniell_bartlett_smooth(Z: np.ndarray, half_bins: int) -> np.ndarray:
    hb = int(half_bins)
    if hb <= 0 or Z.shape[0] < (2 * hb + 3):
        return Z
    kern = np.bartlett(2 * hb + 1).astype(np.float64)
    kern = kern / float(np.sum(kern))
    if Z.ndim == 1:
        return np.ascontiguousarray(np.convolve(Z, kern, mode="same"), dtype=np.float64)
    out = np.empty_like(Z)
    for j in range(Z.shape[1]):
        out[:, j] = np.convolve(Z[:, j], kern, mode="same")
    return np.ascontiguousarray(out, dtype=np.float64)


def evaluate_gls_against_red_null(
    t_years: np.ndarray,
    values: np.ndarray,
    weights: Optional[np.ndarray] = None,
    *,
    values_secondary: Optional[np.ndarray] = None,
    weights_secondary: Optional[np.ndarray] = None,
    n_surrogates: int = 199,
    min_cycles_in_span: float = 1.75,
    nyquist_factor: float = 0.55,
    oversample: int = 8,
    daniell_half_bins: int = 4,
    bg_floor: float = 0.08,
    rng: Optional[np.random.Generator] = None,
) -> Dict[str, Any]:
    """
    Ejecuta el contraste espectral REDFIT sobre la razón de log-verosimilitud gaussiana no acotada
    `Z(f) = -ln(1 - P_GLS(f))` suavizada con kernel de Daniell-Bartlett (adaptado al ancho de banda
    lorentziano de osciladores amortiguados) frente al fondo de `B` subrogados continuos no
    oscilatorios (`CAR(2)` sobreamortiguado de raíces reales; en modo conjugado 2D combina ambos
    ejes preservando covarianza cruzada mediante `ou_2d_reversible_batch` / `CAR(2)` acoplado).
    """
    gen = np.random.default_rng(20261120) if rng is None else rng
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    x0_det = ols_detrend_batch(t, values)

    basis0 = precompute_gls_basis(
        t,
        weights,
        min_cycles_in_span=min_cycles_in_span,
        nyquist_factor=nyquist_factor,
        oversample=oversample,
    )
    p0_obs = gls_periodogram_batch(basis0, x0_det)
    z0_obs = -np.log(np.maximum(1.0 - p0_obs, 1e-9))

    b_cnt = int(n_surrogates)
    Y0_surr, null_params = overdamped_car2_batch(t, x0_det, b_cnt, gen)
    P0_surr = gls_periodogram_batch(basis0, ols_detrend_batch(t, Y0_surr))
    Z0_surr = -np.log(np.maximum(1.0 - P0_surr, 1e-9))

    if values_secondary is not None:
        x1_det = ols_detrend_batch(t, values_secondary)
        basis1 = precompute_gls_basis(
            t,
            weights_secondary,
            freqs=basis0.freqs,
        )
        p1_obs = gls_periodogram_batch(basis1, x1_det)
        z1_obs = -np.log(np.maximum(1.0 - p1_obs, 1e-9))

        # Preservar correlación contemporánea empírica entre canales nulos para control exacto en N5_OU2D_REV
        s0_std = max(float(np.std(x0_det)), 1e-12)
        s1_std = max(float(np.std(x1_det)), 1e-12)
        rho_01 = float(np.clip(np.corrcoef(x0_det / s0_std, x1_det / s1_std)[0, 1], -0.95, 0.95))
        Y1_indep, _ = overdamped_car2_batch(t, x1_det, b_cnt, gen)
        y0_n = Y0_surr / np.maximum(np.std(Y0_surr, axis=0, keepdims=True), 1e-12)
        y1_n = Y1_indep / np.maximum(np.std(Y1_indep, axis=0, keepdims=True), 1e-12)
        Y1_corr = s1_std * (rho_01 * y0_n + math.sqrt(max(1.0 - rho_01 * rho_01, 0.0)) * y1_n)

        P1_surr = gls_periodogram_batch(basis1, ols_detrend_batch(t, Y1_corr))
        Z1_surr = -np.log(np.maximum(1.0 - P1_surr, 1e-9))

        z_obs_sm = _daniell_bartlett_smooth(0.5 * (z0_obs + z1_obs), daniell_half_bins)
        Z_surr_sm = _daniell_bartlett_smooth(0.5 * (Z0_surr + Z1_surr), daniell_half_bins)
        p_obs_ref = 0.5 * (p0_obs + p1_obs)
    else:
        z_obs_sm = _daniell_bartlett_smooth(z0_obs, daniell_half_bins)
        Z_surr_sm = _daniell_bartlett_smooth(Z0_surr, daniell_half_bins)
        p_obs_ref = p0_obs

    fl = max(float(bg_floor), 1e-4)
    sum_surr = np.sum(Z_surr_sm, axis=1)  # (F,)
    bg_obs = sum_surr / float(b_cnt) + fl
    ratio_obs = z_obs_sm / bg_obs
    best_idx = int(np.argmax(ratio_obs))
    max_ratio_obs = float(ratio_obs[best_idx])

    if b_cnt > 1:
        bg_loo = (sum_surr[:, None] - Z_surr_sm) / float(b_cnt - 1) + fl
    else:
        bg_loo = bg_obs[:, None]
    ratios_surr = Z_surr_sm / bg_loo
    max_ratios_surr = np.max(ratios_surr, axis=0)

    p_val = float((1 + int(np.sum(max_ratios_surr >= max_ratio_obs))) / float(b_cnt + 1))
    peak_freq = float(basis0.freqs[best_idx])
    peak_period = 1.0 / peak_freq
    span = float(t[-1] - t[0])
    r_cycles_est = span * peak_freq

    return {
        "peak_freq_cpy": peak_freq,
        "peak_period_yr": peak_period,
        "peak_gls_power": float(p_obs_ref[best_idx]),
        "peak_whitened_ratio": max_ratio_obs,
        "null_q95_whitened_ratio": float(np.quantile(max_ratios_surr, 0.95)),
        "p_value": p_val,
        "r_cycles_in_span": r_cycles_est,
        "n_freqs_tested": int(basis0.freqs.size),
        "null_car2_params": null_params,
        "freqs": basis0.freqs,
        "power_obs": p_obs_ref,
        "power_null_mean": bg_obs,
    }


def _wwz_core_ridge(
    t: np.ndarray,
    y: np.ndarray,
    w_obs: np.ndarray,
    taus: np.ndarray,
    freqs: np.ndarray,
    decay_c: float,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    Núcleo vectorizado de Foster (1996) WWZ devolviendo:
      - `wwz_map` `(M_tau, F)`
      - `phase_map` `(M_tau, F)` en `(-pi, pi]`
      - `coi_mask` `(M_tau, F)` booleana dentro del cono de influencia y con `N_eff >= 5`
      - `ridge_periods` `(M_tau,)` (`NaN` donde ninguna frecuencia esté dentro del COI)
    """
    m_tau = taus.size
    n_f = freqs.size
    omegas = 2.0 * math.pi * freqs
    wwz_map = np.zeros((m_tau, n_f), dtype=np.float64)
    phase_map = np.zeros((m_tau, n_f), dtype=np.float64)
    coi_mask = np.zeros((m_tau, n_f), dtype=bool)

    t0, t1 = float(t[0]), float(t[-1])
    coi_half_width = (math.sqrt(2.0) / (2.0 * math.pi)) / freqs  # ~ 0.225 * T

    # Vectorización 3D completa sobre (M_tau, F, N) -> un único np.linalg.solve apilado (M_tau, F, 3, 3)
    dt_mat = t[None, None, :] - taus[:, None, None]  # (M_tau, 1, N)
    om_grid = omegas[None, :, None]  # (1, F, 1)
    env = w_obs[None, None, :] * np.exp(-float(decay_c) * (om_grid * om_grid) * (dt_mat * dt_mat))
    sum_u = np.sum(env, axis=2)  # (M_tau, F)
    sum_u2 = np.sum(env * env, axis=2)
    n_eff = (sum_u * sum_u) / np.maximum(sum_u2, 1e-18)

    coi_mask = (
        ((taus[:, None] - t0) >= coi_half_width[None, :])
        & ((t1 - taus[:, None]) >= coi_half_width[None, :])
        & (n_eff >= 5.0)
    )

    u_norm = env / np.maximum(sum_u[:, :, None], 1e-18)  # (M_tau, F, N)
    ang = om_grid * dt_mat
    phi2 = np.cos(ang)
    phi3 = np.sin(ang)

    s12 = np.sum(u_norm * phi2, axis=2)
    s13 = np.sum(u_norm * phi3, axis=2)
    s22 = np.sum(u_norm * phi2 * phi2, axis=2)
    s23 = np.sum(u_norm * phi2 * phi3, axis=2)
    s33 = np.sum(u_norm * phi3 * phi3, axis=2)

    uy = u_norm * y[None, None, :]
    r1 = np.sum(uy, axis=2)
    r2 = np.sum(uy * phi2, axis=2)
    r3 = np.sum(uy * phi3, axis=2)
    vy = np.maximum(np.sum(u_norm * (y * y)[None, None, :], axis=2) - r1 * r1, 1e-15)

    S_stack = np.zeros((m_tau, n_f, 3, 3), dtype=np.float64)
    S_stack[:, :, 0, 0] = 1.0 + 1e-9
    S_stack[:, :, 0, 1] = s12
    S_stack[:, :, 0, 2] = s13
    S_stack[:, :, 1, 0] = s12
    S_stack[:, :, 1, 1] = s22 + 1e-9
    S_stack[:, :, 1, 2] = s23
    S_stack[:, :, 2, 0] = s13
    S_stack[:, :, 2, 1] = s23
    S_stack[:, :, 2, 2] = s33 + 1e-9

    rhs_stack = np.stack((r1, r2, r3), axis=-1)[:, :, :, None]  # (M_tau, F, 3, 1)
    beta_stack = np.linalg.solve(S_stack, rhs_stack)[:, :, :, 0]  # (M_tau, F, 3)

    s_beta = np.einsum("mfij,mfj->mfi", S_stack, beta_stack)
    quad_b = np.sum(beta_stack * s_beta, axis=-1)
    v_mod = np.clip(quad_b - r1 * r1, 0.0, vy * (1.0 - 1e-9))
    wwz_raw = ((n_eff - 3.0) * v_mod) / (2.0 * np.maximum(vy - v_mod, 1e-12))
    wwz_map = np.where(n_eff >= 4.0, np.maximum(wwz_raw, 0.0), 0.0)
    phase_map = np.arctan2(beta_stack[:, :, 2], beta_stack[:, :, 1])

    ridge_periods = _extract_parabolic_ridge_periods_2d(wwz_map, coi_mask, freqs)
    return wwz_map, phase_map, coi_mask, ridge_periods


def _extract_parabolic_ridge_periods_2d(
    wwz_map: np.ndarray,
    coi_mask: np.ndarray,
    freqs: np.ndarray,
) -> np.ndarray:
    """
    Extrae el período instantáneo `T*(tau_m)` con interpolación parabólica continua de 3 puntos
    sobre el pico interior de `WWZ(tau_m, f)` dentro del COI, eliminando saltos discretos de rejilla.
    """
    m_tau, n_f = wwz_map.shape
    df = float(freqs[1] - freqs[0]) if n_f > 1 else 0.0
    ridge_periods = np.full(m_tau, np.nan, dtype=np.float64)

    for m_i in range(m_tau):
        valid_f = coi_mask[m_i, :]
        if int(np.sum(valid_f)) < 3:
            continue
        sub_w = np.where(valid_f, wwz_map[m_i, :], -1.0)
        k = int(np.argmax(sub_w))
        if sub_w[k] <= 0.0:
            continue
        # Exigir pico interior genuino dentro del COI (evita truncamiento artificial contra el borde del cono)
        if not (0 < k < (n_f - 1) and bool(valid_f[k - 1]) and bool(valid_f[k + 1])):
            continue
        ym = float(wwz_map[m_i, k - 1])
        y0 = float(wwz_map[m_i, k])
        yp = float(wwz_map[m_i, k + 1])
        f_star = float(freqs[k])
        denom = ym - 2.0 * y0 + yp
        if denom < -1e-12:
            delta = float(np.clip(0.5 * (ym - yp) / denom, -0.5, 0.5))
            f_star = float(freqs[k]) + delta * df
        ridge_periods[m_i] = 1.0 / max(f_star, 1e-6)

    return ridge_periods


def _extract_parabolic_ridge_periods_batch(
    wwz_b: np.ndarray,
    coi_mask: np.ndarray,
    freqs: np.ndarray,
) -> np.ndarray:
    """Versión vectorizada exacta de `_extract_parabolic_ridge_periods_2d` sobre `(M_tau, F, B)` -> `(M_tau, B)`."""
    m_tau, n_f, b_cnt = wwz_b.shape
    df = float(freqs[1] - freqs[0]) if n_f > 1 else 0.0
    ridge_b = np.full((m_tau, b_cnt), np.nan, dtype=np.float64)
    if n_f < 3:
        return ridge_b

    valid_row = np.sum(coi_mask, axis=1) >= 3
    if not bool(np.any(valid_row)):
        return ridge_b

    sub_w = np.where(coi_mask[:, :, None], wwz_b, -1.0)
    k_idx = np.argmax(sub_w, axis=1)
    k_clamped = np.clip(k_idx, 1, n_f - 2)

    m_grid = np.arange(m_tau)[:, None]
    b_grid = np.arange(b_cnt)[None, :]
    y0 = wwz_b[m_grid, k_idx, b_grid]
    ym = wwz_b[m_grid, k_clamped - 1, b_grid]
    yp = wwz_b[m_grid, k_clamped + 1, b_grid]

    ok = (
        valid_row[:, None]
        & (y0 > 0.0)
        & (k_idx > 0)
        & (k_idx < (n_f - 1))
        & coi_mask[m_grid, k_clamped - 1]
        & coi_mask[m_grid, k_clamped + 1]
    )
    denom = ym - 2.0 * y0 + yp
    delta = np.where(
        denom < -1e-12,
        np.clip(0.5 * (ym - yp) / np.where(denom < -1e-12, denom, -1.0), -0.5, 0.5),
        0.0,
    )
    f_star = freqs[k_idx] + delta * df
    return np.where(ok, 1.0 / np.maximum(f_star, 1e-6), np.nan)


def _ridge_hac_slope_and_tstat(
    taus: np.ndarray,
    ridge_T: np.ndarray,
) -> Tuple[float, float]:
    """
    Pendiente OLS `dT/dt` sobre la cresta continua y estadístico pivotal `t_HAC` de Newey-West
    (libre de inflación por `sqrt(peak_w)`, corregido con kernel Bartlett y piso HC0 positivo definido).
    """
    valid = np.isfinite(ridge_T)
    m_val = int(np.sum(valid))
    if m_val < 6:
        return (0.0, 0.0)
    tv = taus[valid]
    pv = ridge_T[valid]

    tc = tv - float(np.mean(tv))
    pc = pv - float(np.mean(pv))
    s_tt = max(float(np.dot(tc, tc)), 1e-12)
    slope = float(np.dot(tc, pc) / s_tt)
    resid = pc - slope * tc

    # Puntajes momento escalares u_m = (tc_m / s_tt) * resid_m -> Var_HAC(slope) = Var_HAC(sum u_m)
    u_m = (tc / s_tt) * resid
    var_white = float(np.dot(u_m, u_m))
    lags = max(1, min(4, int(math.floor(0.25 * float(m_val)))))
    var_hac = var_white
    for lag in range(1, lags + 1):
        w_b = 1.0 - float(lag) / float(lags + 1)
        var_hac += 2.0 * w_b * float(np.dot(u_m[lag:], u_m[:-lag]))

    var_pd = max(var_hac, 0.35 * var_white, 1e-16)
    dof_scale = float(m_val) / max(float(m_val - 2), 1.0)
    se_hac = math.sqrt(var_pd * dof_scale)
    return (slope, slope / se_hac)


def _stationary_harmonic_car2_irregular_surrogates(
    t: np.ndarray,
    x: np.ndarray,
    w_obs: np.ndarray,
    n_surrogates: int,
    rng: np.random.Generator,
    *,
    dominant_freq_hint: Optional[float] = None,
) -> np.ndarray:
    """
    Subrogados estacionarios en frecuencia (`E[dT/dt] == 0`) sobre mallas irregulares `t_years`:
      1. Estima la componente oscilatoria estacionaria a frecuencia fija `w_0 = 2*pi*f_0` y
         selecciona por verosimilitud exacta de Kalman 2D el ancho de banda lorentziano `gamma`
         (cubriendo desde ciclos límite puros `gamma -> 0` hasta osciladores amortiguados `P1_DAMPED`).
      2. Suma un fondo estocástico estacionario `overdamped_car2_batch` ajustado al residuo
         de banda ancha `r_rem = x - proyeccion_armonica(x)`.
    """
    n = t.size
    b_cnt = int(n_surrogates)
    dt_arr = np.diff(t)
    t_rel = t - float(t[0])

    if dominant_freq_hint is not None and float(dominant_freq_hint) > 0.0:
        f0 = float(dominant_freq_hint)
    else:
        b_gls = precompute_gls_basis(t, w_obs, nyquist_factor=0.55, oversample=6)
        p_gls = gls_periodogram_batch(b_gls, x)
        f0 = float(b_gls.freqs[int(np.argmax(p_gls))])

    om0 = 2.0 * math.pi * f0
    cos0 = np.cos(om0 * t_rel)
    sin0 = np.sin(om0 * t_rel)
    X_h = np.column_stack((np.ones(n, dtype=np.float64), cos0, sin0))
    sw = np.sqrt(w_obs / max(float(np.mean(w_obs)), 1e-12))
    beta_h, _, _, _ = np.linalg.lstsq(X_h * sw[:, None], x * sw, rcond=None)
    h_fit = beta_h[1] * cos0 + beta_h[2] * sin0
    r_rem = x - (beta_h[0] + h_fit)

    # Seleccionar tasa de modulación de envolvente estacionaria zeta in {0.002, 0.04, 0.10, 0.22}
    # mediante verosimilitud gaussiana 2D exacta de envolvente OU compleja sobre x
    std_x = max(float(np.std(x, ddof=1)), 1e-8)
    xn = x / std_x
    best_nll = float("inf")
    best_zeta = 0.04
    best_meas = 0.10
    for zeta_c in (0.002, 0.04, 0.10, 0.22):
        gam = float(zeta_c) * om0
        phi_e = np.exp(-gam * dt_arr)
        q_e = np.maximum(1.0 - phi_e * phi_e, 1e-10)
        for r_m in (0.02, 0.12, 0.35):
            # Estado en marco rotante: x_i = cos0[i]*A_i + sin0[i]*B_i + eps_i, A,B ~ OU(gam) indep N(0, 1-r_m)
            v_sig = 1.0 - r_m
            m_a, m_b = 0.0, 0.0
            p_aa, p_ab, p_bb = v_sig, 0.0, v_sig
            q_sum = 0.0
            ld_sum = 0.0
            for i in range(n):
                ci, si = float(cos0[i]), float(sin0[i])
                hp0 = ci * p_aa + si * p_ab
                hp1 = ci * p_ab + si * p_bb
                f_v = max(ci * hp0 + si * hp1 + r_m, 1e-10)
                inn = float(xn[i]) - (ci * m_a + si * m_b)
                q_sum += (inn * inn) / f_v
                ld_sum += math.log(f_v)
                ka, kb = hp0 / f_v, hp1 / f_v
                m_a += ka * inn
                m_b += kb * inn
                p_aa -= ka * hp0
                p_ab -= ka * hp1
                p_bb -= kb * hp1
                if i < n - 1:
                    pe = float(phi_e[i])
                    pe2 = pe * pe
                    qe_v = v_sig * float(q_e[i])
                    m_a *= pe
                    m_b *= pe
                    p_aa = pe2 * p_aa + qe_v
                    p_ab = pe2 * p_ab
                    p_bb = pe2 * p_bb + qe_v
            sc = max(q_sum / float(n), 1e-10)
            nll = 0.5 * (float(n) * math.log(sc) + ld_sum + float(n))
            if nll < best_nll:
                best_nll = nll
                best_zeta = float(zeta_c)
                best_meas = float(r_m)

    # Simular en bloque (N, B) el oscilador estacionario a frecuencia constante om0 + residuo CAR(2)
    gam_opt = best_zeta * om0
    phi_env = np.exp(-gam_opt * dt_arr)
    sig_env = np.sqrt(np.maximum(1.0 - phi_env * phi_env, 0.0))

    A_env = np.empty((n, b_cnt), dtype=np.float64)
    B_env = np.empty((n, b_cnt), dtype=np.float64)
    A_env[0, :] = rng.standard_normal(b_cnt)
    B_env[0, :] = rng.standard_normal(b_cnt)
    za = rng.standard_normal((n - 1, b_cnt))
    zb = rng.standard_normal((n - 1, b_cnt))
    for i in range(n - 1):
        A_env[i + 1, :] = phi_env[i] * A_env[i, :] + sig_env[i] * za[i, :]
        B_env[i + 1, :] = phi_env[i] * B_env[i, :] + sig_env[i] * zb[i, :]

    osc_unit = cos0[:, None] * A_env + sin0[:, None] * B_env
    var_h_emp = float(np.var(h_fit, ddof=1))
    var_tot_emp = max(float(np.var(x, ddof=1)), 1e-12)
    # Compartir energía entre modo estrecho constante y fondo CAR(2) del remanente
    osc_target_std = math.sqrt(max(var_h_emp, (1.0 - best_meas) * var_tot_emp * 0.5))
    osc_part = osc_target_std * (osc_unit / np.maximum(np.std(osc_unit, axis=0, keepdims=True), 1e-8))

    if float(np.std(r_rem, ddof=1)) > 1e-8:
        rem_surr, _ = overdamped_car2_batch(t, r_rem, b_cnt, rng)
    else:
        rem_surr = np.zeros((n, b_cnt), dtype=np.float64)

    Y_raw = osc_part + rem_surr
    Y_det = ols_detrend_batch(t, Y_raw)
    Y_scaled = std_x * (Y_det / np.maximum(np.std(Y_det, axis=0, keepdims=True), 1e-8))
    return np.ascontiguousarray(Y_scaled, dtype=np.float64)


def compute_wwz_morlet(
    t_years: np.ndarray,
    values: np.ndarray,
    weights: Optional[np.ndarray] = None,
    *,
    decay_c: float = 0.045,
    n_freqs: int = 48,
    n_drift_surrogates: int = 149,
    run_drift_test: bool = True,
    dominant_freq_hint: Optional[float] = None,
    rng: Optional[np.random.Generator] = None,
) -> Dict[str, Any]:
    """
    Calcula la transformada WWZ Morlet sobre los instantes exactos `t_years`, extrae la
    cresta continua `T_ridge(t)` (interpolación parabólica dentro del COI) y contrasta con
    estadístico pivotal `t_HAC` si existe deriva monótona de período `dT/dt` frente a subrogados
    de frecuencia estacionaria (`IAAFT` si `CV_dt < 0.05`, oscilador estacionario + `CAR(2)` en
    mallas irregulares `CV_dt >= 0.05`).
    """
    gen = np.random.default_rng(20261120) if rng is None else rng
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    x = ols_detrend_batch(t, values)
    n = t.size
    w_obs = (
        np.ones(n, dtype=np.float64)
        if weights is None
        else np.where(np.isfinite(weights) & (weights > 1e-12), weights, 1.0)
    )

    span = max(float(t[-1] - t[0]), 1e-6)
    med_dt = max(float(np.median(np.diff(t))), 0.2)
    f_min = 2.0 / span
    f_max = 0.55 / (2.0 * med_dt)
    if f_max <= f_min * 1.20:
        f_max = 1.0 / (2.0 * med_dt)
    if f_max <= f_min * 1.15:
        f_max = f_min * 2.0
    freqs = np.linspace(f_min, f_max, int(n_freqs), dtype=np.float64)

    wwz_map, phase_map, coi_mask, ridge_T = _wwz_core_ridge(t, x, w_obs, t, freqs, float(decay_c))
    valid_r = np.isfinite(ridge_T)
    slope_obs, _ = _ridge_hac_slope_and_tstat(t, ridge_T)

    p_drift = 1.0
    if run_drift_test and int(np.sum(valid_r)) >= 6 and int(n_drift_surrogates) > 0:
        b_cnt = int(n_drift_surrogates)
        if check_grid_cv(t) < 0.05:
            Y_surr = ols_detrend_batch(t, iaaft_batch(t, x, b_cnt, gen))
        else:
            Y_surr = _stationary_harmonic_car2_irregular_surrogates(
                t, x, w_obs, b_cnt, gen, dominant_freq_hint=dominant_freq_hint
            )

        idx_valid = np.where(valid_r)[0]
        if idx_valid.size > 16:
            sub_pos = np.linspace(0, idx_valid.size - 1, 16).round().astype(int)
            idx_eval = idx_valid[sub_pos]
        else:
            idx_eval = idx_valid
        taus_sub = t[idx_eval]

        _, _, coi_o, r_obs_sub = _wwz_core_ridge(t, x, w_obs, taus_sub, freqs, float(decay_c))
        slope_sym, t_hac_obs = _ridge_hac_slope_and_tstat(taus_sub, r_obs_sub)
        if abs(t_hac_obs) > 0.0:
            dt_s = t[None, None, :] - taus_sub[:, None, None]
            om_s = (2.0 * math.pi * freqs)[None, :, None]
            env_s = w_obs[None, None, :] * np.exp(-float(decay_c) * (om_s * om_s) * (dt_s * dt_s))
            su_s = np.sum(env_s, axis=2)
            neff_s = (su_s * su_s) / np.maximum(np.sum(env_s * env_s, axis=2), 1e-18)
            un_s = env_s / np.maximum(su_s[:, :, None], 1e-18)
            ang_s = om_s * dt_s
            p2_s, p3_s = np.cos(ang_s), np.sin(ang_s)

            S_sub = np.zeros((taus_sub.size, freqs.size, 3, 3), dtype=np.float64)
            S_sub[:, :, 0, 0] = 1.0 + 1e-9
            S_sub[:, :, 0, 1] = S_sub[:, :, 1, 0] = np.sum(un_s * p2_s, axis=2)
            S_sub[:, :, 0, 2] = S_sub[:, :, 2, 0] = np.sum(un_s * p3_s, axis=2)
            S_sub[:, :, 1, 1] = np.sum(un_s * p2_s * p2_s, axis=2) + 1e-9
            S_sub[:, :, 1, 2] = S_sub[:, :, 2, 1] = np.sum(un_s * p2_s * p3_s, axis=2)
            S_sub[:, :, 2, 2] = np.sum(un_s * p3_s * p3_s, axis=2) + 1e-9
            S_inv_sub = np.linalg.inv(S_sub)

            r1_b = np.einsum("mfn,nb->mfb", un_s, Y_surr)
            r2_b = np.einsum("mfn,nb->mfb", un_s * p2_s, Y_surr)
            r3_b = np.einsum("mfn,nb->mfb", un_s * p3_s, Y_surr)
            vy_b = np.maximum(np.einsum("mfn,nb->mfb", un_s, Y_surr * Y_surr) - r1_b * r1_b, 1e-15)
            rhs_b = np.stack((r1_b, r2_b, r3_b), axis=2)
            beta_b = np.einsum("mfij,mfjb->mfib", S_inv_sub, rhs_b)
            sb_b = np.einsum("mfij,mfjb->mfib", S_sub, beta_b)
            quad_bb = np.sum(beta_b * sb_b, axis=2)
            vmod_b = np.clip(quad_bb - r1_b * r1_b, 0.0, vy_b * (1.0 - 1e-9))
            wwz_b = np.where(
                neff_s[:, :, None] >= 4.0,
                np.maximum(((neff_s[:, :, None] - 3.0) * vmod_b) / (2.0 * np.maximum(vy_b - vmod_b, 1e-12)), 0.0),
                0.0,
            )

            rb_batch = _extract_parabolic_ridge_periods_batch(wwz_b, coi_o, freqs)
            surr_thac = np.zeros(b_cnt, dtype=np.float64)
            for b_i in range(b_cnt):
                _, surr_thac[b_i] = _ridge_hac_slope_and_tstat(taus_sub, rb_batch[:, b_i])
            p_drift = float((1 + int(np.sum(np.abs(surr_thac) >= abs(t_hac_obs)))) / float(b_cnt + 1))
            slope_obs = slope_sym

    # Extraer fase instantánea en la frecuencia global dominante para sensibilidad de Kuramoto
    mean_wwz_by_f = np.mean(np.where(coi_mask, wwz_map, 0.0), axis=0)
    dom_f_idx = int(np.argmax(mean_wwz_by_f))
    dom_phase = np.ascontiguousarray(phase_map[:, dom_f_idx], dtype=np.float64)

    return {
        "freqs_cpy": freqs,
        "wwz_max": float(np.max(wwz_map)) if wwz_map.size else 0.0,
        "coi_valid_fraction": float(np.mean(valid_r)),
        "ridge_periods_yr": ridge_T,
        "period_drift_slope_yr_per_yr": slope_obs,
        "period_drift_p_value": p_drift,
        "dominant_wwz_freq_cpy": float(freqs[dom_f_idx]),
        "dominant_wwz_phase_rad": dom_phase,
    }
