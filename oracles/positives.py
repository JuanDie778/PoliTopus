"""Generadores positivos (`P1..P8`) con verdad analítica conocida sobre mallas exactas."""

from __future__ import annotations

import math
from typing import Callable, Dict

import numpy as np

from oracles.noise import apply_dual_noise
from oracles.nulls import simulate_linear_sde_2d_exact, simulate_ou_1d_exact
from oracles.truth import (
    AnalyticalTruth,
    GridDesign,
    OraclePanelSample,
    OracleSample,
    ensure_f64_c,
)


def generate_p1_damped(
    design: GridDesign,
    regime: str,
    rng: np.random.Generator,
    *,
    r_cycles: float = 3.2,
    zeta: float = 0.08,
) -> OracleSample:
    """
    P1: Oscilador armónico estocástico subamortiguado en espacio conjugado `(x, v_norm)`:
        dx = omega_0 * y dt + sigma dW_1
        dy = -omega_0 * x dt - 2 * zeta * omega_0 * y dt + sigma dW_2
    Autovalores analíticos: `-zeta * omega_0 +- i * omega_0 * sqrt(1 - zeta^2)`.
    En convención `L_z = X dY/dt - Y dX/dt`, `dX/dt ~ +omega_0 Y, dY/dt ~ -omega_0 X` => `L_z < 0`
    (o permutando `v` para `L_z > 0`; usamos rotación antihoraria canónica `dX = -omega Y, dY = +omega X`
    con `L_z > 0`).
    """
    span = max(design.span_yr, 12.0)
    z = float(np.clip(zeta, 0.01, 0.95))
    t_orb = span / max(float(r_cycles), 0.5)
    omega_d = 2.0 * math.pi / t_orb
    omega_0 = omega_d / math.sqrt(max(1.0 - z * z, 1e-6))
    gamma = z * omega_0

    A = np.array([[-gamma, -omega_d], [omega_d, -gamma]], dtype=np.float64)
    Q = np.eye(2, dtype=np.float64) * (2.0 * gamma)
    X_clean = simulate_linear_sde_2d_exact(design.t_years, A, Q, rng)
    X_obs, se_obs = apply_dual_noise(X_clean, design.t_years, design=design, regime=regime, rng=rng)

    truth = AnalyticalTruth(
        oracle_id="P1_DAMPED",
        is_null=False,
        has_true_cycle=True,
        has_true_chirality=True,
        true_period_yr=float(t_orb),
        true_damping_ratio=z,
        true_eigenvalues_real=(-gamma, -gamma),
        true_eigenvalues_imag=(-omega_d, omega_d),
        true_lz_sign=1,
        pair_mode="conjugate_2d",
        notes=f"Oscilador estocástico subamortiguado exacto (T={t_orb:.2f} yr, zeta={z:.2f}).",
    )
    return OracleSample("P1_DAMPED", design.design_id, regime, design.t_years, X_clean, X_obs, se_obs, truth)


def generate_p2_thermostat(
    design: GridDesign,
    regime: str,
    rng: np.random.Generator,
    *,
    r_cycles: float = 3.2,
) -> OracleSample:
    """
    P2: Termostato acoplado Ciudadano-Élite de Wlezien `(Mood, Policy)`:
        dM = (-a_M * M - b_MP * P) dt + sigma_M dW_1   (reacción termostática contra excesos de P)
        dP = (+b_PM * M - a_P * P) dt + sigma_P dW_2   (respuesta de élite a la demanda M)
    Quiralidad analítica: `L_z = M dP/dt - P dM/dt > 0` (el Mood ciudadano lidera a la Élite).
    """
    span = max(design.span_yr, 12.0)
    t_orb = span / max(float(r_cycles), 0.5)
    omega_d = 2.0 * math.pi / t_orb
    a_m = 0.025
    a_p = 0.035
    diff_half = 0.5 * (a_m - a_p)
    prod_b = omega_d * omega_d + diff_half * diff_half
    b_mp = math.sqrt(prod_b * 1.25)
    b_pm = prod_b / b_mp

    A = np.array([[-a_m, -b_mp], [b_pm, -a_p]], dtype=np.float64)
    Q = np.diag([0.14, 0.10]).astype(np.float64)
    X_clean = simulate_linear_sde_2d_exact(design.t_years, A, Q, rng)
    X_obs, se_obs = apply_dual_noise(X_clean, design.t_years, design=design, regime=regime, rng=rng)

    re_eig = -0.5 * (a_m + a_p)
    zeta_eff = abs(re_eig) / math.hypot(re_eig, omega_d)
    truth = AnalyticalTruth(
        oracle_id="P2_THERMOSTAT",
        is_null=False,
        has_true_cycle=True,
        has_true_chirality=True,
        true_period_yr=float(t_orb),
        true_damping_ratio=float(zeta_eff),
        true_eigenvalues_real=(re_eig, re_eig),
        true_eigenvalues_imag=(-omega_d, omega_d),
        true_lz_sign=1,
        pair_mode="conjugate_2d",
        notes="Termostato Wlezien acoplado (Mood lidera Policy -> L_z > 0).",
    )
    return OracleSample("P2_THERMOSTAT", design.design_id, regime, design.t_years, X_clean, X_obs, se_obs, truth)


def generate_p3_hopf(
    design: GridDesign,
    regime: str,
    rng: np.random.Generator,
    *,
    r_cycles: float = 3.2,
    mu: float = 0.65,
    dyn_sigma: float = 0.08,
) -> OracleSample:
    """
    P3: Ciclo límite no lineal supercrítico de Stuart-Landau / Hopf:
        dx = (mu * x - omega * y - (x^2 + y^2) * x) dt + dyn_sigma dW_1
        dy = (omega * x + mu * y - (x^2 + y^2) * y) dt + dyn_sigma dW_2
    Integrado con subpasos exactos Euler-Maruyama entre `t_years[i]` y `t_years[i+1]`.
    """
    t = design.t_years
    span = max(design.span_yr, 12.0)
    t_orb = span / max(float(r_cycles), 0.5)
    omega = 2.0 * math.pi / t_orb
    r0 = math.sqrt(max(float(mu), 1e-4))
    theta0 = float(rng.uniform(0.0, 2.0 * math.pi))

    n = t.size
    X_clean = np.empty((n, 2), dtype=np.float64)
    x = r0 * math.cos(theta0)
    y = r0 * math.sin(theta0)

    # Burn-in de 15 años para estacionariedad sobre el atractor
    h_burn = 0.02
    n_burn = int(round(15.0 / h_burn))
    eb = rng.standard_normal((n_burn, 2)) * math.sqrt(h_burn) * float(dyn_sigma)
    for k in range(n_burn):
        r2 = x * x + y * y
        dx = (float(mu) * x - omega * y - r2 * x) * h_burn + eb[k, 0]
        dy = (omega * x + float(mu) * y - r2 * y) * h_burn + eb[k, 1]
        x += dx
        y += dy

    X_clean[0, 0] = x
    X_clean[0, 1] = y

    for i in range(n - 1):
        dt_i = float(t[i + 1] - t[i])
        m_sub = max(8, int(math.ceil(dt_i / 0.02)))
        h = dt_i / float(m_sub)
        noise_step = rng.standard_normal((m_sub, 2)) * (math.sqrt(h) * float(dyn_sigma))
        for s in range(m_sub):
            r2 = x * x + y * y
            dx = (float(mu) * x - omega * y - r2 * x) * h + noise_step[s, 0]
            dy = (omega * x + float(mu) * y - r2 * y) * h + noise_step[s, 1]
            x += dx
            y += dy
        X_clean[i + 1, 0] = x
        X_clean[i + 1, 1] = y

    X_clean = ensure_f64_c(X_clean)
    X_obs, se_obs = apply_dual_noise(X_clean, t, design=design, regime=regime, rng=rng)
    truth = AnalyticalTruth(
        oracle_id="P3_HOPF",
        is_null=False,
        has_true_cycle=True,
        has_true_chirality=True,
        true_period_yr=float(t_orb),
        true_damping_ratio=0.0,
        true_eigenvalues_real=(float(mu), float(mu)),
        true_eigenvalues_imag=(-omega, omega),
        true_lz_sign=1,
        pair_mode="conjugate_2d",
        notes=f"Ciclo límite Stuart-Landau/Hopf (r*={r0:.3f}, T={t_orb:.2f} yr).",
        extra={"limit_cycle_radius": round(r0, 5)},
    )
    return OracleSample("P3_HOPF", design.design_id, regime, t, X_clean, X_obs, se_obs, truth)


def generate_p4_chirp(
    design: GridDesign,
    regime: str,
    rng: np.random.Generator,
) -> OracleSample:
    """
    P4: Oscilador con aceleración secular del período (`dT/dt < 0`, Pregunta #4 del Manifiesto):
    el período instantáneo se acorta linealmente de `T_start = 0.42 * Span` a `T_end = 0.18 * Span`.
    """
    t = design.t_years
    span = max(design.span_yr, 20.0)
    t_start = max(8.0, 0.42 * span)
    t_end = max(4.5, 0.18 * span)
    tau = (t - float(t[0])) / span
    inst_period = t_start + (t_end - t_start) * tau
    inst_omega = 2.0 * np.pi / inst_period

    phase = np.zeros_like(t)
    dt = np.diff(t)
    phase[0] = float(rng.uniform(0.0, 2.0 * math.pi))
    phase[1:] = phase[0] + np.cumsum(0.5 * (inst_omega[:-1] + inst_omega[1:]) * dt)

    ou_mod = 1.0 + 0.12 * simulate_ou_1d_exact(t, 0.25, 1.0, rng)
    x0 = ou_mod * np.cos(phase)
    x1 = ou_mod * np.sin(phase)
    X_clean = ensure_f64_c(np.column_stack((x0, x1)))
    X_obs, se_obs = apply_dual_noise(X_clean, t, design=design, regime=regime, rng=rng)

    truth = AnalyticalTruth(
        oracle_id="P4_CHIRP",
        is_null=False,
        has_true_cycle=True,
        has_true_chirality=True,
        has_period_drift=True,
        true_period_yr=float(0.5 * (t_start + t_end)),
        true_period_end_yr=float(t_end),
        true_lz_sign=1,
        pair_mode="conjugate_2d",
        notes=f"Chirp acelerado (T: {t_start:.1f} -> {t_end:.1f} yr).",
    )
    return OracleSample("P4_CHIRP", design.design_id, regime, t, X_clean, X_obs, se_obs, truth)


def generate_p5_regime_break(
    design: GridDesign,
    regime: str,
    rng: np.random.Generator,
) -> OracleSample:
    """
    P5: Ruptura institucional en dos spells disjuntos (`spell_slices = ((0, mid), (mid, N))`)
    con brecha autoritaria intermedia y cambio de centro/período; verifica que ningún
    operador numérico cruce fronteras de spell.
    """
    t_base = design.t_years
    n = t_base.size
    mid = n // 2
    t_brk = t_base.copy()
    t_brk[mid:] = t_brk[mid:] + 8.0

    d1 = GridDesign(
        design_id=f"{design.design_id}_S1",
        family_archetype=design.family_archetype,
        clock_type=design.clock_type,
        t_years=t_brk[:mid],
        eta_opt_by_ch=design.eta_opt_by_ch,
        eta_pes_by_ch=design.eta_pes_by_ch,
        pair_mode="conjugate_2d",
    )
    d2 = GridDesign(
        design_id=f"{design.design_id}_S2",
        family_archetype=design.family_archetype,
        clock_type=design.clock_type,
        t_years=t_brk[mid:],
        eta_opt_by_ch=design.eta_opt_by_ch,
        eta_pes_by_ch=design.eta_pes_by_ch,
        pair_mode="conjugate_2d",
    )
    s1 = generate_p1_damped(d1, regime, rng, r_cycles=2.2, zeta=0.06)
    s2 = generate_p1_damped(d2, regime, rng, r_cycles=3.0, zeta=0.06)

    X_clean = ensure_f64_c(np.vstack((s1.X_clean - 1.5, s2.X_clean + 2.5)))
    X_obs = ensure_f64_c(np.vstack((s1.X_obs - 1.5, s2.X_obs + 2.5)))
    se_obs = ensure_f64_c(np.vstack((s1.se_obs, s2.se_obs)))
    truth = AnalyticalTruth(
        oracle_id="P5_REGIME_BREAK",
        is_null=False,
        has_true_cycle=True,
        has_true_chirality=True,
        has_regime_break=True,
        true_period_yr=s1.truth.true_period_yr,
        true_period_end_yr=s2.truth.true_period_yr,
        true_lz_sign=1,
        pair_mode="conjugate_2d",
        notes="Dos spells separados por brecha de 8 años y salto estructural de equilibrio.",
    )
    return OracleSample(
        "P5_REGIME_BREAK",
        design.design_id,
        regime,
        t_brk,
        X_clean,
        X_obs,
        se_obs,
        truth,
        spell_slices=((0, mid), (mid, n)),
    )


def generate_p6_bounded_logit(
    design: GridDesign,
    regime: str,
    rng: np.random.Generator,
) -> OracleSample:
    """
    P6: Oscilador latente proyectado al intervalo cerrado `[0, 1]` con alta saturación
    en los topes (`Boundary_Mass > 0.25`), validando la recuperación geométrica mediante
    transformación logit de Smithson-Verkuilen (`M6`).
    """
    base = generate_p1_damped(design, "CLEAN", rng, r_cycles=3.2, zeta=0.07)
    u_lat = 2.6 * (base.X_clean / np.maximum(np.std(base.X_clean, axis=0, keepdims=True), 1e-8)) + 0.8
    X_clean = 1.0 / (1.0 + np.exp(-np.clip(u_lat, -20.0, 20.0)))
    X_clean = ensure_f64_c(X_clean)

    X_obs, se_obs = apply_dual_noise(X_clean, design.t_years, design=design, regime=regime, rng=rng)
    X_obs = ensure_f64_c(np.clip(X_obs, 0.0, 1.0))

    truth = AnalyticalTruth(
        oracle_id="P6_BOUNDED_LOGIT",
        is_null=False,
        has_true_cycle=True,
        has_true_chirality=True,
        true_period_yr=base.truth.true_period_yr,
        true_damping_ratio=0.07,
        true_lz_sign=1,
        pair_mode="conjugate_2d",
        bounded_support=(0.0, 1.0),
        notes="Oscilador comprimido en [0, 1] con Boundary_Mass > 0.25.",
    )
    return OracleSample("P6_BOUNDED_LOGIT", design.design_id, regime, design.t_years, X_clean, X_obs, se_obs, truth)


def generate_p7_kuramoto_sync(
    design: GridDesign,
    regime: str,
    rng: np.random.Generator,
    *,
    n_countries: int = 5,
    coupling_k: float = 1.25,
    r_cycles: float = 3.2,
) -> OraclePanelSample:
    """
    P7: Panel de `M = 5` osciladores ideológicos Stuart-Landau acoplados difusivamente
    con constante de acoplamiento de Kuramoto `K > K_c` (`has_true_sync = True`).
    """
    t = design.t_years
    n = t.size
    span = max(design.span_yr, 12.0)
    omega_base = 2.0 * math.pi * float(r_cycles) / span
    omegas = omega_base * (1.0 + rng.uniform(-0.08, 0.08, size=n_countries))

    mu = 0.50
    dyn_sig = 0.14
    K = float(coupling_k)
    phases = rng.uniform(0.0, 2.0 * math.pi, size=n_countries)
    x = np.sqrt(mu) * np.cos(phases)
    y = np.sqrt(mu) * np.sin(phases)

    # Burn-in de 15 años
    h_b = 0.02
    for _ in range(int(round(15.0 / h_b))):
        r2 = x * x + y * y
        xm, ym = float(np.mean(x)), float(np.mean(y))
        nx = rng.standard_normal(n_countries) * math.sqrt(h_b) * dyn_sig
        ny = rng.standard_normal(n_countries) * math.sqrt(h_b) * dyn_sig
        dx = (mu * x - omegas * y - r2 * x + K * (xm - x)) * h_b + nx
        dy = (omegas * x + mu * y - r2 * y + K * (ym - y)) * h_b + ny
        x = x + dx
        y = y + dy

    X_clean = np.empty((n_countries, n, 2), dtype=np.float64)
    for c in range(n_countries):
        # Canal 0 = Ideología I_c(t), Canal 1 = Polarización herradura P_c(t) = 0.5 * I_c^2
        X_clean[c, 0, 0] = x[c]
        X_clean[c, 0, 1] = 0.5 * x[c] * x[c]

    for i in range(n - 1):
        dt_i = float(t[i + 1] - t[i])
        m_sub = max(8, int(math.ceil(dt_i / 0.02)))
        h = dt_i / float(m_sub)
        for _ in range(m_sub):
            r2 = x * x + y * y
            xm, ym = float(np.mean(x)), float(np.mean(y))
            nx = rng.standard_normal(n_countries) * math.sqrt(h) * dyn_sig
            ny = rng.standard_normal(n_countries) * math.sqrt(h) * dyn_sig
            dx = (mu * x - omegas * y - r2 * x + K * (xm - x)) * h + nx
            dy = (omegas * x + mu * y - r2 * y + K * (ym - y)) * h + ny
            x = x + dx
            y = y + dy
        for c in range(n_countries):
            X_clean[c, i + 1, 0] = x[c]
            X_clean[c, i + 1, 1] = 0.5 * x[c] * x[c]

    X_obs = np.empty_like(X_clean)
    for c in range(n_countries):
        xo, _ = apply_dual_noise(X_clean[c], t, design=design, regime=regime, rng=rng)
        X_obs[c] = xo

    shocks = np.zeros(n, dtype=np.uint8)
    truth = AnalyticalTruth(
        oracle_id="P7_KURAMOTO_SYNC",
        is_null=False,
        has_true_cycle=True,
        has_true_sync=True,
        true_period_yr=float(span / float(r_cycles)),
        true_kuramoto_k=K,
        pair_mode="ideology_polarization",
        notes=f"Panel M={n_countries} acoplado (K={K:.2f}) en geometría (I, P) evaluable vía (I, dI/dt).",
    )
    return OraclePanelSample("P7_KURAMOTO_SYNC", design.design_id, regime, t, X_clean, X_obs, shocks, truth)


def generate_p8_horseshoe(
    design: GridDesign,
    regime: str,
    rng: np.random.Generator,
    *,
    r_cycles: float = 3.2,
    kappa: float = 1.80,
) -> OracleSample:
    """
    P8: Herradura ideológica simétrica (`Manifiesto` §4 / `H1a` + `H1c`):
      - Canal 0 (`I_t`): oscilación ideológica subamortiguada (`R_ciclos = 3.2, zeta = 0.07`).
      - Canal 1 (`P_t`): polarización cuadrática en ambos extremos `P_t = 0.2 + 0.12*I_t + 0.5*kappa*(I_t^2 - 1) + u_t^OU`.
    En el plano `(I, P)` el momento angular `L_z(I, P)` se cancela cerca de cero, por lo que:
      1) `CICLO_DETECTADO` debe recuperar el ciclo mediante el par conjugado cinemático `(I, dI/dt)`.
      2) `extremes.py` debe detectar `d^2 P / dI^2 = kappa > 0` (`CURVATURA_EXTREMOS_DETECTADA`).
    """
    osc = generate_p1_damped(design, "CLEAN", rng, r_cycles=r_cycles, zeta=0.07)
    i_raw = osc.X_clean[:, 0]
    i_std = max(float(np.std(i_raw, ddof=1)), 1e-8)
    i_clean = (i_raw - float(np.mean(i_raw))) / i_std

    u_ou = simulate_ou_1d_exact(design.t_years, 0.35, 0.22, rng)
    kap = float(kappa)
    p_clean = 0.20 + 0.12 * i_clean + 0.5 * kap * (i_clean * i_clean - 1.0) + u_ou
    X_clean = ensure_f64_c(np.column_stack((i_clean, p_clean)))
    X_obs, se_obs = apply_dual_noise(X_clean, design.t_years, design=design, regime=regime, rng=rng)

    truth = AnalyticalTruth(
        oracle_id="P8_HORSESHOE",
        is_null=False,
        has_true_cycle=True,
        has_true_chirality=False,
        has_true_horseshoe=True,
        true_period_yr=osc.truth.true_period_yr,
        true_damping_ratio=0.07,
        true_lz_sign=0,
        true_horseshoe_kappa=kap,
        pair_mode="ideology_polarization",
        notes=f"Herradura (I, P) con L_z(I,P)~0, ciclo en I(t) y d2P/dI2={kap:.2f} > 0.",
    )
    return OracleSample("P8_HORSESHOE", design.design_id, regime, design.t_years, X_clean, X_obs, se_obs, truth)


BIVARIATE_POSITIVE_GENERATORS: Dict[str, Callable[..., OracleSample]] = {
    "P1_DAMPED": generate_p1_damped,
    "P2_THERMOSTAT": generate_p2_thermostat,
    "P3_HOPF": generate_p3_hopf,
    "P4_CHIRP": generate_p4_chirp,
    "P5_REGIME_BREAK": generate_p5_regime_break,
    "P6_BOUNDED_LOGIT": generate_p6_bounded_logit,
    "P8_HORSESHOE": generate_p8_horseshoe,
}
