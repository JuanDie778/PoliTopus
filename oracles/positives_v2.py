"""Generadores positivos `v2.0` aditivos a `oracles/positives.py` (`R-G2-V2-4`).

Implementa `generate_p2_thermostat_v2_scaled` con escalado físico invariante de escala:
    omega_ref = 6.4 * pi / 50.0 (~0.4021238597 rad/yr)
    s(omega_d) = omega_d / omega_ref
    a_m = 0.025 * s(omega_d),   a_p = 0.035 * s(omega_d)
    Q   = s(omega_d) * diag(0.14, 0.10)

Invariantes analíticas exactas en todo `Span_yr` (30..196+ yr):
  1. Razón de amortiguamiento efectiva `zeta_eff == 0.0744010...` constante e independiente de `Span_yr`.
  2. Covarianza estacionaria de Lyapunov `Sigma_inf` exactamente invariante (el factor `s` se cancela en
     `A Sigma + Sigma A^T = -Q`).

Preserva `oracles/positives.py` intacto byte a byte. Cero E/S y cero importación de `politopus/`.
"""

from __future__ import annotations

import math
from typing import Any, Dict

import numpy as np
from scipy.linalg import solve_continuous_lyapunov

from oracles.noise import apply_dual_noise
from oracles.nulls import simulate_linear_sde_2d_exact
from oracles.truth import AnalyticalTruth, GridDesign, OracleSample

OMEGA_REF_V2 = 6.4 * math.pi / 50.0  # 0.40212385965949354 rad/yr
BASE_A_M = 0.025
BASE_A_P = 0.035
BASE_Q_M = 0.14
BASE_Q_P = 0.10
TARGET_ZETA_EFF_V2 = 0.030 / math.hypot(0.030, OMEGA_REF_V2)  # 0.0744010074...


def p2_thermostat_v2_matrices(
    span_yr: float,
    *,
    r_cycles: float = 3.2,
) -> Dict[str, Any]:
    """Devuelve `(A, Q, sigma_inf, zeta_eff, omega_d, scale, t_orb)` exactos del termostato escalado."""
    span = max(float(span_yr), 12.0)
    t_orb = span / max(float(r_cycles), 0.5)
    omega_d = 2.0 * math.pi / t_orb
    scale = omega_d / OMEGA_REF_V2

    a_m = BASE_A_M * scale
    a_p = BASE_A_P * scale
    diff_half = 0.5 * (a_m - a_p)
    prod_b = omega_d * omega_d + diff_half * diff_half
    b_mp = math.sqrt(prod_b * 1.25)
    b_pm = prod_b / b_mp

    A = np.array([[-a_m, -b_mp], [b_pm, -a_p]], dtype=np.float64)
    Q = np.diag([BASE_Q_M * scale, BASE_Q_P * scale]).astype(np.float64)
    sigma_inf = solve_continuous_lyapunov(A, -Q)
    sigma_inf = 0.5 * (sigma_inf + sigma_inf.T)

    re_eig = -0.5 * (a_m + a_p)
    zeta_eff = abs(re_eig) / math.hypot(re_eig, omega_d)
    return {
        "A": A,
        "Q": Q,
        "sigma_inf": sigma_inf,
        "re_eig": float(re_eig),
        "omega_d": float(omega_d),
        "t_orb": float(t_orb),
        "scale": float(scale),
        "zeta_eff": float(zeta_eff),
    }


def generate_p2_thermostat_v2_scaled(
    design: GridDesign,
    regime: str,
    rng: np.random.Generator,
    *,
    r_cycles: float = 3.2,
) -> OracleSample:
    """
    `P2_THERMOSTAT_V2_SCALED` (`R-G2-V2-4`): termostato Wlezien acoplado invariante de escala
    `(a_m, a_p) proportional to omega_d` y `Q proportional to omega_d`, preservando
    `zeta_eff == 0.074401` y `Sigma_inf` constantes en todo `Span` (`30..196` años).
    """
    diag = p2_thermostat_v2_matrices(design.span_yr, r_cycles=float(r_cycles))
    A = diag["A"]
    Q = diag["Q"]
    re_eig = float(diag["re_eig"])
    omega_d = float(diag["omega_d"])
    t_orb = float(diag["t_orb"])
    zeta_eff = float(diag["zeta_eff"])

    X_clean = simulate_linear_sde_2d_exact(design.t_years, A, Q, rng)
    X_obs, se_obs = apply_dual_noise(X_clean, design.t_years, design=design, regime=regime, rng=rng)

    truth = AnalyticalTruth(
        oracle_id="P2_THERMOSTAT_V2_SCALED",
        is_null=False,
        has_true_cycle=True,
        has_true_chirality=True,
        true_period_yr=t_orb,
        true_damping_ratio=zeta_eff,
        true_eigenvalues_real=(re_eig, re_eig),
        true_eigenvalues_imag=(-omega_d, omega_d),
        true_lz_sign=1,
        pair_mode="conjugate_2d",
        notes=(
            f"Termostato Wlezien v2.0 invariante de escala "
            f"(T={t_orb:.2f} yr, zeta_eff={zeta_eff:.6f}, scale={diag['scale']:.4f})."
        ),
        extra={
            "omega_ref": round(OMEGA_REF_V2, 10),
            "scale_factor": round(float(diag["scale"]), 6),
            "sigma_inf_diag": [round(float(diag["sigma_inf"][0, 0]), 6), round(float(diag["sigma_inf"][1, 1]), 6)],
        },
    )
    return OracleSample(
        "P2_THERMOSTAT_V2_SCALED",
        design.design_id,
        regime,
        design.t_years,
        X_clean,
        X_obs,
        se_obs,
        truth,
    )
