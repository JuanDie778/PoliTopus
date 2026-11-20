"""Modelos de ruido sintético adimensional bajo doble régimen (`GSJS` vs `MEAN_SE2`)."""

from __future__ import annotations

import math
from typing import Tuple

import numpy as np

from oracles.truth import GridDesign, ensure_f64_c

VALID_NOISE_REGIMES = ("CLEAN", "GSJS", "MEAN_SE2", "MEAN_SE2_IRT_STRESS")


def select_eta_for_regime(design: GridDesign, regime: str) -> Tuple[float, float]:
    reg = str(regime).upper()
    if reg == "CLEAN":
        return (0.0, 0.0)
    if reg == "GSJS":
        return (float(design.eta_opt_by_ch[0]), float(design.eta_opt_by_ch[1]))
    if reg in {"MEAN_SE2", "MEAN_SE2_IRT_STRESS"}:
        return (float(design.eta_pes_by_ch[0]), float(design.eta_pes_by_ch[1]))
    raise ValueError(f"Régimen de ruido desconocido '{regime}'. Use {VALID_NOISE_REGIMES}.")


def _ou_1d_unit_var(t_years: np.ndarray, theta: float, rng: np.random.Generator) -> np.ndarray:
    n = t_years.size
    out = np.empty(n, dtype=np.float64)
    out[0] = float(rng.standard_normal())
    dt = np.diff(t_years)
    phi = np.exp(-float(theta) * dt)
    sig = np.sqrt(np.maximum(1.0 - phi * phi, 0.0))
    eps = rng.standard_normal(n - 1)
    for i in range(n - 1):
        out[i + 1] = phi[i] * out[i] + sig[i] * eps[i]
    return out


def apply_dual_noise(
    X_clean: np.ndarray,
    t_years: np.ndarray,
    *,
    design: GridDesign,
    regime: str,
    rng: np.random.Generator,
    irt_annual_rho: float = 0.85,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Aplica ruido de medición escalado por la varianza empírica de la señal limpia:
      - `CLEAN`: sin ruido (`se_obs = NaN`).
      - `GSJS`: ruido gaussiano blanco con `Var(noise_j) = eta_opt_j * Var(X_clean_j)`.
      - `MEAN_SE2`: ruido gaussiano blanco con `Var(noise_j) = eta_pes_j * Var(X_clean_j)`.
      - `MEAN_SE2_IRT_STRESS`: error persistente tipo IRT (`OU` con `rho_anual = 0.85`).
    """
    xc = ensure_f64_c(X_clean)
    t = ensure_f64_c(t_years)
    n, d = xc.shape
    reg = str(regime).upper()
    if reg == "CLEAN":
        return xc.copy(), np.full((n, d), np.nan, dtype=np.float64)

    etas = select_eta_for_regime(design, reg)
    xo = xc.copy()
    se = np.empty((n, d), dtype=np.float64)
    theta_irt = -math.log(max(min(float(irt_annual_rho), 0.99), 0.05))

    for j in range(d):
        v_sig = float(np.var(xc[:, j], ddof=1)) if n > 1 else 1.0
        if v_sig <= 1e-12:
            v_sig = 1.0
        eta_j = max(float(etas[j]), 0.0)
        sigma_j = math.sqrt(eta_j * v_sig)
        se[:, j] = sigma_j
        if sigma_j > 0.0:
            if reg == "MEAN_SE2_IRT_STRESS":
                err = sigma_j * _ou_1d_unit_var(t, theta_irt, rng)
            else:
                err = sigma_j * rng.standard_normal(n)
            xo[:, j] = xc[:, j] + err

    return ensure_f64_c(xo), ensure_f64_c(se)
