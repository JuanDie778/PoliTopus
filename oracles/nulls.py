"""Generadores nulos (`N1..N8`) sin oscilación verdadera para control de FPR Anti-Slutsky-Yule."""

from __future__ import annotations

import math
from typing import Callable, Dict

import numpy as np
from scipy.linalg import expm, solve_continuous_lyapunov

from oracles.noise import apply_dual_noise
from oracles.truth import (
    AnalyticalTruth,
    GridDesign,
    OraclePanelSample,
    OracleSample,
    ensure_f64_c,
)


def simulate_ou_1d_exact(
    t_years: np.ndarray,
    theta: float,
    stationary_std: float,
    rng: np.random.Generator,
) -> np.ndarray:
    """Solución exacta de Ornstein-Uhlenbeck 1D en malla arbitraria `t_years`."""
    t = ensure_f64_c(t_years)
    n = t.size
    x = np.empty(n, dtype=np.float64)
    x[0] = float(stationary_std) * float(rng.standard_normal())
    dt = np.diff(t)
    phi = np.exp(-float(theta) * dt)
    cond_std = float(stationary_std) * np.sqrt(np.maximum(1.0 - phi * phi, 0.0))
    eps = rng.standard_normal(n - 1)
    for i in range(n - 1):
        x[i + 1] = phi[i] * x[i] + cond_std[i] * eps[i]
    return ensure_f64_c(x)


def simulate_linear_sde_2d_exact(
    t_years: np.ndarray,
    A: np.ndarray,
    Q: np.ndarray,
    rng: np.random.Generator,
) -> np.ndarray:
    """
    Propagación gaussiana condicional exacta en malla irregular para `dX = A X dt + B dW`
    (`Q = B B^T`, `Re(eig(A)) < 0`) mediante covarianza estacionaria de Lyapunov.
    """
    t = ensure_f64_c(t_years)
    A_mat = ensure_f64_c(A)
    Q_mat = ensure_f64_c(Q)
    sigma_inf = solve_continuous_lyapunov(A_mat, -Q_mat)
    sigma_inf = 0.5 * (sigma_inf + sigma_inf.T)

    eigvals_0, eigvecs_0 = np.linalg.eigh(sigma_inf)
    L0 = eigvecs_0 @ np.diag(np.sqrt(np.maximum(eigvals_0, 0.0)))

    n = t.size
    X = np.empty((n, 2), dtype=np.float64)
    X[0] = L0 @ rng.standard_normal(2)
    z_all = rng.standard_normal((n - 1, 2))
    dt_all = np.diff(t)

    for i in range(n - 1):
        Phi = expm(A_mat * float(dt_all[i]))
        cov_step = sigma_inf - Phi @ sigma_inf @ Phi.T
        cov_step = 0.5 * (cov_step + cov_step.T)
        w_s, v_s = np.linalg.eigh(cov_step)
        L_step = v_s @ np.diag(np.sqrt(np.maximum(w_s, 0.0)))
        X[i + 1] = Phi @ X[i] + L_step @ z_all[i]

    return ensure_f64_c(X)


def generate_n1_ar1(
    design: GridDesign,
    regime: str,
    rng: np.random.Generator,
    *,
    annual_phi: float = 0.85,
) -> OracleSample:
    """N1: Ruido rojo AR(1) independiente por canal (equivalente continuo OU exacto)."""
    theta = -math.log(max(min(float(annual_phi), 0.99), 0.05))
    x0 = simulate_ou_1d_exact(design.t_years, theta, 1.0, rng)
    x1 = simulate_ou_1d_exact(design.t_years, theta * 1.15, 1.0, rng)
    X_clean = ensure_f64_c(np.column_stack((x0, x1)))
    X_obs, se_obs = apply_dual_noise(X_clean, design.t_years, design=design, regime=regime, rng=rng)
    truth = AnalyticalTruth(
        oracle_id="N1_AR1",
        is_null=True,
        has_true_cycle=False,
        true_eigenvalues_real=(-theta, -theta * 1.15),
        true_eigenvalues_imag=(0.0, 0.0),
        pair_mode=design.pair_mode,
        notes=f"AR(1) continuo exacto (phi_anual={annual_phi:.2f}).",
    )
    return OracleSample("N1_AR1", design.design_id, regime, design.t_years, X_clean, X_obs, se_obs, truth)


def generate_n2_ar1_smooth(
    design: GridDesign,
    regime: str,
    rng: np.random.Generator,
    *,
    ma_window_yr: float = 4.0,
    irt_tau_yr: float = 3.0,
) -> OracleSample:
    """
    N2: Generador clásico de Slutsky-Yule — ruido rojo AR(1)/OU filtrado en malla fina
    (`dt=0.05` yr) con media móvil causal (`ma_window_yr`) en canal 0 y filtro exponencial
    tipo IRT (`irt_tau_yr`) en canal 1, muestreado exactamente en `t_years`.
    """
    t = design.t_years
    dt_fine = 0.05
    burn_yr = 20.0
    t0_fine = float(t[0]) - burn_yr

    # Paso exacto sub-intervalo a sub-intervalo con buffer circular para MA causal
    win_steps = max(2, int(round(float(ma_window_yr) / dt_fine)))
    buf0 = np.zeros(win_steps, dtype=np.float64)
    theta_u = 0.20
    phi_u = math.exp(-theta_u * dt_fine)
    sig_u = math.sqrt(max(1.0 - phi_u * phi_u, 0.0))
    alpha_irt = 1.0 - math.exp(-dt_fine / max(float(irt_tau_yr), 0.1))

    u0 = float(rng.standard_normal())
    u1 = float(rng.standard_normal())
    y1 = u1
    ptr = 0

    n_burn = int(round((float(t[0]) - t0_fine) / dt_fine))
    eps_burn0 = rng.standard_normal(n_burn)
    eps_burn1 = rng.standard_normal(n_burn)
    for k in range(n_burn):
        u0 = phi_u * u0 + sig_u * eps_burn0[k]
        buf0[ptr] = u0
        ptr = (ptr + 1) % win_steps
        u1 = phi_u * u1 + sig_u * eps_burn1[k]
        y1 = (1.0 - alpha_irt) * y1 + alpha_irt * u1

    n = t.size
    X_clean = np.empty((n, 2), dtype=np.float64)
    X_clean[0, 0] = float(np.mean(buf0))
    X_clean[0, 1] = y1

    for i in range(n - 1):
        span_i = float(t[i + 1] - t[i])
        m_sub = max(2, int(math.ceil(span_i / dt_fine)))
        h = span_i / float(m_sub)
        phi_h = math.exp(-theta_u * h)
        sig_h = math.sqrt(max(1.0 - phi_h * phi_h, 0.0))
        alpha_h = 1.0 - math.exp(-h / max(float(irt_tau_yr), 0.1))
        e0 = rng.standard_normal(m_sub)
        e1 = rng.standard_normal(m_sub)
        for s in range(m_sub):
            u0 = phi_h * u0 + sig_h * e0[s]
            buf0[ptr] = u0
            ptr = (ptr + 1) % win_steps
            u1 = phi_h * u1 + sig_h * e1[s]
            y1 = (1.0 - alpha_h) * y1 + alpha_h * u1
        X_clean[i + 1, 0] = float(np.mean(buf0))
        X_clean[i + 1, 1] = y1

    # Re-estandarizar varianza limpia a O(1) para paridad de relación señal/ruido
    for j in range(2):
        sd = float(np.std(X_clean[:, j], ddof=1))
        if sd > 1e-12:
            X_clean[:, j] = (X_clean[:, j] - float(np.mean(X_clean[:, j]))) / sd

    X_clean = ensure_f64_c(X_clean)
    X_obs, se_obs = apply_dual_noise(X_clean, t, design=design, regime=regime, rng=rng)
    truth = AnalyticalTruth(
        oracle_id="N2_AR1_SMOOTH",
        is_null=True,
        has_true_cycle=False,
        true_eigenvalues_real=(-theta_u, -1.0 / float(irt_tau_yr)),
        true_eigenvalues_imag=(0.0, 0.0),
        pair_mode=design.pair_mode,
        notes="Nulo Slutsky-Yule: OU filtrado con media móvil 4 yr e inercia IRT 3 yr.",
    )
    return OracleSample("N2_AR1_SMOOTH", design.design_id, regime, t, X_clean, X_obs, se_obs, truth)


def generate_n3_rw_drift(
    design: GridDesign,
    regime: str,
    rng: np.random.Generator,
    *,
    drift_per_yr: float = 0.04,
) -> OracleSample:
    """N3: Paseo aleatorio con deriva secular en tiempo continuo."""
    t = design.t_years
    n = t.size
    dt = np.diff(t)
    X_clean = np.zeros((n, 2), dtype=np.float64)
    X_clean[0] = rng.standard_normal(2) * 0.25
    for j, mu_j in enumerate((float(drift_per_yr), -0.5 * float(drift_per_yr))):
        inc = mu_j * dt + np.sqrt(dt) * rng.standard_normal(n - 1) * 0.35
        X_clean[1:, j] = X_clean[0, j] + np.cumsum(inc)
    X_clean = ensure_f64_c(X_clean)
    X_obs, se_obs = apply_dual_noise(X_clean, t, design=design, regime=regime, rng=rng)
    truth = AnalyticalTruth(
        oracle_id="N3_RW_DRIFT",
        is_null=True,
        has_true_cycle=False,
        true_eigenvalues_real=(0.0, 0.0),
        true_eigenvalues_imag=(0.0, 0.0),
        pair_mode=design.pair_mode,
        notes="Paseo aleatorio browniano con deriva secular.",
    )
    return OracleSample("N3_RW_DRIFT", design.design_id, regime, t, X_clean, X_obs, se_obs, truth)


def generate_n4_ou1d(
    design: GridDesign,
    regime: str,
    rng: np.random.Generator,
) -> OracleSample:
    """N4: Dos procesos Ornstein-Uhlenbeck 1D independientes."""
    x0 = simulate_ou_1d_exact(design.t_years, 0.32, 1.0, rng)
    x1 = simulate_ou_1d_exact(design.t_years, 0.48, 1.0, rng)
    X_clean = ensure_f64_c(np.column_stack((x0, x1)))
    X_obs, se_obs = apply_dual_noise(X_clean, design.t_years, design=design, regime=regime, rng=rng)
    truth = AnalyticalTruth(
        oracle_id="N4_OU1D",
        is_null=True,
        has_true_cycle=False,
        true_eigenvalues_real=(-0.32, -0.48),
        true_eigenvalues_imag=(0.0, 0.0),
        pair_mode=design.pair_mode,
        notes="OU 1D escalar continuo independiente por canal.",
    )
    return OracleSample("N4_OU1D", design.design_id, regime, design.t_years, X_clean, X_obs, se_obs, truth)


def generate_n5_ou2d_rev(
    design: GridDesign,
    regime: str,
    rng: np.random.Generator,
) -> OracleSample:
    """N5: OU 2D acoplado reversible (balance detallado exacto, L_z = 0, Im(lambda) = 0)."""
    A = np.array([[-0.35, 0.16], [0.16, -0.45]], dtype=np.float64)
    Q = np.eye(2, dtype=np.float64) * 0.60
    X_clean = simulate_linear_sde_2d_exact(design.t_years, A, Q, rng)
    X_obs, se_obs = apply_dual_noise(X_clean, design.t_years, design=design, regime=regime, rng=rng)
    eigs = np.sort(np.real(np.linalg.eigvals(A)))
    truth = AnalyticalTruth(
        oracle_id="N5_OU2D_REV",
        is_null=True,
        has_true_cycle=False,
        has_true_chirality=False,
        true_eigenvalues_real=(float(eigs[0]), float(eigs[1])),
        true_eigenvalues_imag=(0.0, 0.0),
        true_lz_sign=0,
        pair_mode="conjugate_2d",
        notes="OU 2D simétrico con balance detallado (L_z analítico = 0).",
    )
    return OracleSample("N5_OU2D_REV", design.design_id, regime, design.t_years, X_clean, X_obs, se_obs, truth)


def generate_n6_ou2d_irrev(
    design: GridDesign,
    regime: str,
    rng: np.random.Generator,
) -> OracleSample:
    """
    N6: NULO DURO — OU 2D irreversible con autovalores ESTRICTAMENTE REALES (`-0.22, -0.68`,
    `Im(lambda) == 0`) pero ruptura de balance detallado (`A Sigma + Sigma A^T = -Q`,
    `A Sigma != Sigma A^T`), generando corriente de probabilidad estacionaria `L_z != 0`
    SIN ciclo oscilatorio.
    """
    P_basis = np.array([[1.0, 0.90], [-0.40, 1.0]], dtype=np.float64)
    D_real = np.diag([-0.22, -0.68])
    A = P_basis @ D_real @ np.linalg.inv(P_basis)
    Q = np.diag([1.0, 0.12]).astype(np.float64)
    sigma_inf = solve_continuous_lyapunov(A, -Q)
    omega_mat = A @ sigma_inf - sigma_inf @ A.T
    # L_z = E[X dY/dt - Y dX/dt] -> proporcional a (A Sigma)[1,0] - (A Sigma)[0,1]
    j_flux = float((A @ sigma_inf)[1, 0] - (A @ sigma_inf)[0, 1])
    lz_sign = 1 if j_flux > 0.0 else -1

    X_clean = simulate_linear_sde_2d_exact(design.t_years, A, Q, rng)
    X_obs, se_obs = apply_dual_noise(X_clean, design.t_years, design=design, regime=regime, rng=rng)
    truth = AnalyticalTruth(
        oracle_id="N6_OU2D_IRREV",
        is_null=True,
        has_true_cycle=False,
        has_true_chirality=True,
        true_eigenvalues_real=(-0.68, -0.22),
        true_eigenvalues_imag=(0.0, 0.0),
        true_lz_sign=lz_sign,
        pair_mode="conjugate_2d",
        notes="Nulo duro 2D irreversible: Im(lambda)=0 real sin ciclo, pero corriente estacionaria L_z != 0.",
        extra={"prob_current_xy": round(float(omega_mat[0, 1]), 6)},
    )
    return OracleSample("N6_OU2D_IRREV", design.design_id, regime, design.t_years, X_clean, X_obs, se_obs, truth)


def generate_n7_common_driver(
    design: GridDesign,
    regime: str,
    rng: np.random.Generator,
    *,
    n_countries: int = 5,
    common_weight: float = 0.55,
) -> OraclePanelSample:
    """
    N7: Panel multi-país de procesos OU independientes impulsados por un shock global
    común `z(t)` sin acoplamiento de fase (`K = 0`). Evalúa falsos positivos y sesgo
    de conductor común en Kuramoto `R(t)`.
    """
    t = design.t_years
    n = t.size
    z_common = simulate_ou_1d_exact(t, 0.25, 1.0, rng)
    w_c = float(common_weight)
    w_i = math.sqrt(max(1.0 - w_c * w_c, 0.0))

    X_clean = np.empty((n_countries, n, 2), dtype=np.float64)
    X_obs = np.empty((n_countries, n, 2), dtype=np.float64)
    for c in range(n_countries):
        idio0 = simulate_ou_1d_exact(t, 0.28 + 0.04 * c, 1.0, rng)
        idio1 = simulate_ou_1d_exact(t, 0.40 + 0.03 * c, 1.0, rng)
        xc = ensure_f64_c(np.column_stack((w_c * z_common + w_i * idio0, idio1)))
        xo, _ = apply_dual_noise(xc, t, design=design, regime=regime, rng=rng)
        X_clean[c] = xc
        X_obs[c] = xo

    # Marcar el 15% de años con mayor |z_common| como shock global bit 0
    thresh = float(np.quantile(np.abs(z_common), 0.85))
    shocks = (np.abs(z_common) >= thresh).astype(np.uint8)

    truth = AnalyticalTruth(
        oracle_id="N7_COMMON_DRIVER",
        is_null=True,
        has_true_cycle=False,
        has_true_sync=False,
        true_kuramoto_k=0.0,
        pair_mode="ideology_polarization",
        notes="Panel M=5 OU sin acoplamiento de fase con forzamiento global compartido.",
    )
    return OraclePanelSample("N7_COMMON_DRIVER", design.design_id, regime, t, X_clean, X_obs, shocks, truth)


def generate_n8_monotone_coupled(
    design: GridDesign,
    regime: str,
    rng: np.random.Generator,
    *,
    slope_b: float = 0.85,
) -> OracleSample:
    """
    N8: Nulo monótono persistente para H1c (`extremes.py`): `I_t ~ OU(0.18)` y
    `P_t = 0.5 + b * I_t + u_t^OU(0.22)` con curvatura cuadrática verdadera idénticamente cero.
    """
    t = design.t_years
    i_clean = simulate_ou_1d_exact(t, 0.18, 1.0, rng)
    u_clean = simulate_ou_1d_exact(t, 0.22, 0.65, rng)
    p_clean = 0.5 + float(slope_b) * i_clean + u_clean
    X_clean = ensure_f64_c(np.column_stack((i_clean, p_clean)))
    X_obs, se_obs = apply_dual_noise(X_clean, t, design=design, regime=regime, rng=rng)
    truth = AnalyticalTruth(
        oracle_id="N8_MONOTONE_COUPLED",
        is_null=True,
        has_true_cycle=False,
        has_true_horseshoe=False,
        true_horseshoe_kappa=0.0,
        pair_mode="ideology_polarization",
        notes="Relación lineal monótona persistente (d2P/dI2 = 0) para controlar FPR de H1c.",
    )
    return OracleSample("N8_MONOTONE_COUPLED", design.design_id, regime, t, X_clean, X_obs, se_obs, truth)


def generate_n9_step_irt(
    design: GridDesign,
    regime: str,
    rng: np.random.Generator,
    *,
    jump_rate_per_yr: float = 0.11,
    irt_tau_yr: float = 1.2,
) -> OracleSample:
    """
    N9 (§8.4 Pliego USA): Proceso de saltos/mesetas de Poisson + suavizado IRT de codificadores
    (`V-Dem` / `DPI`), con fuerza restauradora oscilatoria idénticamente nula (`Im(lambda) == 0`).
    """
    t = design.t_years
    n = t.size
    dt_fine = 0.10
    burn_yr = 24.0
    n_burn = max(10, int(round(burn_yr / dt_fine)))

    X_clean = np.empty((n, 2), dtype=np.float64)
    for j in range(2):
        rate_j = float(jump_rate_per_yr) * (1.0 if j == 0 else 1.25)
        tau_j = max(float(irt_tau_yr) * (1.0 if j == 0 else 0.85), 0.15)
        plat = float(rng.standard_normal())
        y_irt = plat

        u_burn = rng.random(n_burn)
        z_burn = rng.standard_normal(n_burn)
        w_burn = rng.standard_normal(n_burn)
        p_jump_b = 1.0 - math.exp(-rate_j * dt_fine)
        alpha_b = 1.0 - math.exp(-dt_fine / tau_j)
        for k in range(n_burn):
            if u_burn[k] < p_jump_b:
                plat = 0.50 * plat + math.sqrt(0.75) * float(z_burn[k])
            y_irt = (1.0 - alpha_b) * y_irt + alpha_b * plat + 0.03 * math.sqrt(dt_fine) * float(w_burn[k])

        X_clean[0, j] = y_irt
        for i in range(n - 1):
            span_i = float(t[i + 1] - t[i])
            m_sub = max(2, int(math.ceil(span_i / dt_fine)))
            h = span_i / float(m_sub)
            p_jump = 1.0 - math.exp(-rate_j * h)
            alpha_h = 1.0 - math.exp(-h / tau_j)
            u_step = rng.random(m_sub)
            z_step = rng.standard_normal(m_sub)
            w_step = rng.standard_normal(m_sub)
            for s in range(m_sub):
                if u_step[s] < p_jump:
                    plat = 0.50 * plat + math.sqrt(0.75) * float(z_step[s])
                y_irt = (1.0 - alpha_h) * y_irt + alpha_h * plat + 0.03 * math.sqrt(h) * float(w_step[s])
            X_clean[i + 1, j] = y_irt

        sd = float(np.std(X_clean[:, j], ddof=1))
        if sd > 1e-12:
            X_clean[:, j] = (X_clean[:, j] - float(np.mean(X_clean[:, j]))) / sd

    X_clean = ensure_f64_c(X_clean)
    X_obs, se_obs = apply_dual_noise(X_clean, t, design=design, regime=regime, rng=rng)
    truth = AnalyticalTruth(
        oracle_id="N9_STEP_IRT",
        is_null=True,
        has_true_cycle=False,
        has_true_chirality=False,
        has_true_horseshoe=False,
        true_eigenvalues_real=(-float(jump_rate_per_yr), -1.0 / float(irt_tau_yr)),
        true_eigenvalues_imag=(0.0, 0.0),
        pair_mode=design.pair_mode,
        notes="Saltos de meseta Poisson + inercia IRT sin restauración oscilatoria.",
    )
    return OracleSample("N9_STEP_IRT", design.design_id, regime, t, X_clean, X_obs, se_obs, truth)


def _integrate_poisson_zoh_stock_1d(
    t_years: np.ndarray,
    *,
    turnover_hazard_per_yr: float,
    half_life_yr: float,
    rng: np.random.Generator,
) -> np.ndarray:
    t = ensure_f64_c(t_years)
    t_start = float(t[0]) - 32.0
    t_end = float(t[-1]) + 0.1
    gamma = math.log(2.0) / max(float(half_life_yr), 0.25)
    mean_spell = 1.0 / max(float(turnover_hazard_per_yr), 1e-4)

    switch_times = [t_start]
    cur_t = t_start
    while cur_t < t_end:
        cur_t += float(rng.exponential(scale=mean_spell))
        switch_times.append(cur_t)

    party_sign = 1.0 if float(rng.random()) >= 0.5 else -1.0
    d_val = 0.0
    sw_idx = 0
    prev_t = t_start

    out = np.empty(t.size, dtype=np.float64)
    for i in range(t.size):
        target_t = float(t[i])
        while sw_idx + 1 < len(switch_times) and switch_times[sw_idx + 1] <= target_t:
            nxt_sw = switch_times[sw_idx + 1]
            dt_seg = max(0.0, nxt_sw - prev_t)
            d_val = party_sign + (d_val - party_sign) * math.exp(-gamma * dt_seg)
            prev_t = nxt_sw
            party_sign = -party_sign
            sw_idx += 1
        dt_rem = max(0.0, target_t - prev_t)
        d_val = party_sign + (d_val - party_sign) * math.exp(-gamma * dt_rem)
        prev_t = target_t
        out[i] = d_val

    sd = float(np.std(out, ddof=1))
    if sd > 1e-12:
        out = (out - float(np.mean(out))) / sd
    return ensure_f64_c(out)


def generate_n10_zoh_alternation_independent(
    design: GridDesign,
    regime: str,
    rng: np.random.Generator,
    *,
    turnover_hazard_per_yr: float = 0.125,
    stock_half_life_yr: float = 8.0,
    opinion_theta: float = 0.28,
) -> OracleSample:
    """
    N10 (Q3-A): Stock exponencial ZOH analítico impulsado por alternancias partidistas aleatorias
    sin memoria (`hazard ~ 1/8 yr`) emparejado con un proceso de opinión `OU(1)` 100% independiente.
    Verifica que la suavidad cuasi-oscilatoria del acumulador ZOH NO fabrique ciclos ni quiralidad
    (`L_z`) espurios en F1, F4, F5 y F8.
    """
    t = design.t_years
    opinion_ou = simulate_ou_1d_exact(t, float(opinion_theta), 1.0, rng)
    zoh_stock = _integrate_poisson_zoh_stock_1d(
        t,
        turnover_hazard_per_yr=float(turnover_hazard_per_yr),
        half_life_yr=float(stock_half_life_yr),
        rng=rng,
    )
    X_clean = ensure_f64_c(np.column_stack((opinion_ou, zoh_stock)))
    X_obs, se_obs = apply_dual_noise(X_clean, t, design=design, regime=regime, rng=rng)
    gamma = math.log(2.0) / max(float(stock_half_life_yr), 0.25)
    truth = AnalyticalTruth(
        oracle_id="N10_ZOH_ALTERNATION_INDEPENDENT",
        is_null=True,
        has_true_cycle=False,
        has_true_chirality=False,
        has_true_horseshoe=False,
        true_eigenvalues_real=(-float(opinion_theta), -gamma),
        true_eigenvalues_imag=(0.0, 0.0),
        true_lz_sign=0,
        pair_mode="conjugate_2d",
        notes="Opinión OU independiente + stock ZOH exacto con alternancias Poisson aleatorias (~8 yr).",
    )
    return OracleSample("N10_ZOH_ALTERNATION_INDEPENDENT", design.design_id, regime, t, X_clean, X_obs, se_obs, truth)


BIVARIATE_NULL_GENERATORS: Dict[str, Callable[..., OracleSample]] = {
    "N1_AR1": generate_n1_ar1,
    "N2_AR1_SMOOTH": generate_n2_ar1_smooth,
    "N3_RW_DRIFT": generate_n3_rw_drift,
    "N4_OU1D": generate_n4_ou1d,
    "N5_OU2D_REV": generate_n5_ou2d_rev,
    "N6_OU2D_IRREV": generate_n6_ou2d_irrev,
    "N8_MONOTONE_COUPLED": generate_n8_monotone_coupled,
    "N9_STEP_IRT": generate_n9_step_irt,
    "N10_ZOH_ALTERNATION_INDEPENDENT": generate_n10_zoh_alternation_independent,
}
