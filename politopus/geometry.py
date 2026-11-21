"""Geometría de espacio de fases: `(X, Y)` conjugado vs `(I, -dI/dt)` cinemático (Ajuste 1).

Resuelve el dilema geométrico de las herraduras ideológicas `(I, P)`:
  - En pares conjugados verdaderos (`pair_mode == 'conjugate_2d'`, ej. `USA_THERMOSTAT_BIENNIAL`),
    la rotación ocurre directamente en `(X̃, Ỹ)` y `L_z(X, Y)` mide liderazgo causal/temporal (`H1b`).
  - En familias `(Ideología, Polarización)` (`VDEM_IDEOL`, `VOTEVIEW_HOUSE`, `P8_HORSESHOE`), una U
    simétrica `P ~ I^2` anula `L_z(I, P)`; por ello la geometría orbital de `I(t)` se evalúa sobre
    su plano conjugado cinemático natural `(Ĩ, -dĨ/dt_norm)` (donde `I = cos(w t)` recorre un círculo
    antihorario con `L_z > 0` y fase progradante `atan2(-dĨ/dt_norm, Ĩ) = +w t`), preservando en
    paralelo `L_z(X, Y)` observado para diagnóstico explícito.
"""

from __future__ import annotations

import math
from typing import Any, Dict, Optional, Tuple

import numpy as np

from politopus.engine_bridge import evaluate_2d_topology_via_bridge
from politopus.smoothing import precompute_spline_basis, smooth_batch_with_basis
from politopus.surrogates import car2_2d_reversible_batch, ols_detrend_batch


def compute_trapezoidal_lz_rate(t_years: np.ndarray, X_plane: np.ndarray) -> float:
    """
    Tasa de área orientada por unidad de tiempo en malla no uniforme `t_years` sobre canales
    estandarizados:
        L_z_trap = (1 / Span) * sum_i 0.5 * (X̃_i * Ỹ_{i+1} - Ỹ_i * X̃_{i+1}) * 2
                 = (1 / Span) * sum_i (X̃_i * dỸ_i - Ỹ_i * dX̃_i)
    Invariante de parametrización y libre de derivadas numéricas.
    """
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    xp = np.ascontiguousarray(X_plane, dtype=np.float64)
    n = t.size
    if n < 3:
        return 0.0
    span = max(float(t[-1] - t[0]), 1e-9)
    sx = max(float(np.std(xp[:, 0])), 1e-12)
    sy = max(float(np.std(xp[:, 1])), 1e-12)
    xn = (xp[:, 0] - float(np.mean(xp[:, 0]))) / sx
    yn = (xp[:, 1] - float(np.mean(xp[:, 1]))) / sy
    # Fórmula de Green / cordones de zapato abierta entre t_0 y t_{N-1}: int (X dY - Y dX)
    cross_steps = xn[:-1] * (yn[1:] - yn[:-1]) - yn[:-1] * (xn[1:] - xn[:-1])
    return float(np.sum(cross_steps) / span)


def build_natural_conjugate_plane(
    t_years: np.ndarray,
    X: np.ndarray,
    *,
    pair_mode: str,
    weights: Optional[np.ndarray] = None,
    lambda_scale: float = 1.0,
    spline_n_grid: int = 25,
    spline_log10_min: float = -5.5,
    spline_log10_max: float = -0.5,
) -> Dict[str, Any]:
    """
    Construye sobre `t_years` exactos tanto el plano observado suavizado `(X_s, Y_s)` como
    el plano conjugado natural `(U, V)` para rotación/Kuramoto:
      - Si `pair_mode == 'conjugate_2d'`: `(U, V) = (X_det_s, Y_det_s)`.
      - En otro caso: `(U, V) = (Ĩ_s, -dĨ_s/dt_norm)` con `dV/dt = -d2Ĩ_s/dt2_norm`.
    """
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    X_det = ols_detrend_batch(t, X)
    w0 = None if weights is None else weights[:, 0]
    w1 = None if weights is None else weights[:, 1]

    b0 = precompute_spline_basis(
        t, w0, n_grid=spline_n_grid, log10_min=spline_log10_min, log10_max=spline_log10_max
    )
    b1 = precompute_spline_basis(
        t, w1, n_grid=spline_n_grid, log10_min=spline_log10_min, log10_max=spline_log10_max
    )
    x0_s, dx0, d2x0, lam0, df0 = smooth_batch_with_basis(b0, X_det[:, 0], lambda_scale=lambda_scale)
    x1_s, dx1, d2x1, lam1, df1 = smooth_batch_with_basis(b1, X_det[:, 1], lambda_scale=lambda_scale)

    obs_plane = np.ascontiguousarray(np.column_stack((x0_s, x1_s)), dtype=np.float64)
    obs_vel = np.ascontiguousarray(np.column_stack((dx0, dx1)), dtype=np.float64)

    if str(pair_mode) == "conjugate_2d":
        conj_plane = obs_plane
        conj_vel = obs_vel
        plane_kind = "observed_conjugate_xy"
    elif str(pair_mode) == "ideology_kinematic":
        s_i = max(float(np.std(x0_s)), 1e-12)
        s_vi = max(float(np.std(dx0)), 1e-12)
        u = (x0_s - float(np.mean(x0_s))) / s_i
        du = dx0 / s_i
        v = -dx0 / s_vi
        dv = -d2x0 / s_vi
        conj_plane = np.ascontiguousarray(np.column_stack((u, v)), dtype=np.float64)
        conj_vel = np.ascontiguousarray(np.column_stack((du, dv)), dtype=np.float64)
        plane_kind = "kinematic_i_minus_didt"
    else:
        s_i = max(float(np.std(x0_s)), 1e-12)
        s_vi = max(float(np.std(dx0)), 1e-12)
        u = (x0_s - float(np.mean(x0_s))) / s_i
        du = dx0 / s_i
        v = -dx0 / s_vi
        dv = -d2x0 / s_vi
        conj_plane = np.ascontiguousarray(np.column_stack((u, v)), dtype=np.float64)
        conj_vel = np.ascontiguousarray(np.column_stack((du, dv)), dtype=np.float64)
        plane_kind = "kinematic_i_minus_didt"

    # Fase geométrica progradante en (-pi, pi] sobre el plano conjugado estandarizado
    su = max(float(np.std(conj_plane[:, 0])), 1e-12)
    sv = max(float(np.std(conj_plane[:, 1])), 1e-12)
    un = (conj_plane[:, 0] - float(np.mean(conj_plane[:, 0]))) / su
    vn = (conj_plane[:, 1] - float(np.mean(conj_plane[:, 1]))) / sv
    geom_phase = np.ascontiguousarray(np.arctan2(vn, un), dtype=np.float64)

    return {
        "obs_plane": obs_plane,
        "obs_vel": obs_vel,
        "conj_plane": conj_plane,
        "conj_vel": conj_vel,
        "plane_kind": plane_kind,
        "geometric_phase_rad": geom_phase,
        "x0_smooth": x0_s,
        "dx0_dt": dx0,
        "d2x0_dt2": d2x0,
        "spline_lambdas": (float(lam0[0]), float(lam1[0])),
        "spline_df_eff": (float(df0[0]), float(df1[0])),
        "basis_ch0": b0,
        "basis_ch1": b1,
    }


def evaluate_phase_geometry_and_chirality(
    t_years: np.ndarray,
    X: np.ndarray,
    *,
    pair_mode: str = "ideology_polarization",
    weights: Optional[np.ndarray] = None,
    lambda_scale: float = 1.0,
    spline_n_grid: int = 25,
    spline_log10_min: float = -5.5,
    spline_log10_max: float = -0.5,
    n_chirality_surrogates: int = 199,
    bridge_mode: str = "auto",
    rng: Optional[np.random.Generator] = None,
) -> Dict[str, Any]:
    """
    Extrae diagnósticos topológicos (`TopologyDiagnostics` vía `engine_bridge`) tanto en el
    plano conjugado natural como en el plano observado `(X, Y)`, y contrasta la significancia
    de la quiralidad 2D observada `|L_z_trap(X, Y)|` frente a `B` procesos `OU 2D` reversibles
    filtrados con el mismo operador de suavizado (`H1b`).
    """
    gen = np.random.default_rng(20261120) if rng is None else rng
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    planes = build_natural_conjugate_plane(
        t,
        X,
        pair_mode=pair_mode,
        weights=weights,
        lambda_scale=lambda_scale,
        spline_n_grid=spline_n_grid,
        spline_log10_min=spline_log10_min,
        spline_log10_max=spline_log10_max,
    )

    conj_diag = evaluate_2d_topology_via_bridge(
        planes["conj_plane"], planes["conj_vel"], mode=bridge_mode
    )
    obs_diag = evaluate_2d_topology_via_bridge(
        planes["obs_plane"], planes["obs_vel"], mode=bridge_mode
    )

    lz_trap_obs = compute_trapezoidal_lz_rate(t, planes["obs_plane"])
    lz_trap_conj = compute_trapezoidal_lz_rate(t, planes["conj_plane"])

    # Contraste de quiralidad 2D (H1b) en (X, Y) frente a CAR(2) 2D reversible con tratamiento simétrico
    p_chirality = 1.0
    null_q95_lz = 0.0
    if int(n_chirality_surrogates) > 0 and str(pair_mode) == "conjugate_2d":
        b_cnt = int(n_chirality_surrogates)
        surr_2d = car2_2d_reversible_batch(t, X, b_cnt, gen)  # (B, N, 2)
        # Detrend lineal OLS idéntico al aplicado sobre X antes de suavizar con GCV
        s0_det = ols_detrend_batch(t, surr_2d[:, :, 0].T)  # (N, B)
        s1_det = ols_detrend_batch(t, surr_2d[:, :, 1].T)  # (N, B)
        s0_mat, _, _, _, _ = smooth_batch_with_basis(
            planes["basis_ch0"], s0_det, lambda_scale=lambda_scale
        )
        s1_mat, _, _, _, _ = smooth_batch_with_basis(
            planes["basis_ch1"], s1_det, lambda_scale=lambda_scale
        )
        # Cómputo vectorizado de L_z_trap en las B réplicas
        span = max(float(t[-1] - t[0]), 1e-9)
        sx_b = np.maximum(np.std(s0_mat, axis=0, keepdims=True), 1e-12)
        sy_b = np.maximum(np.std(s1_mat, axis=0, keepdims=True), 1e-12)
        xn_b = (s0_mat - np.mean(s0_mat, axis=0, keepdims=True)) / sx_b
        yn_b = (s1_mat - np.mean(s1_mat, axis=0, keepdims=True)) / sy_b
        cross_b = xn_b[:-1, :] * (yn_b[1:, :] - yn_b[:-1, :]) - yn_b[:-1, :] * (
            xn_b[1:, :] - xn_b[:-1, :]
        )
        lz_null = np.abs(np.sum(cross_b, axis=0) / span)  # (B,)
        null_q95_lz = float(np.quantile(lz_null, 0.95))
        p_chirality = float((1 + int(np.sum(lz_null >= abs(lz_trap_obs)))) / float(b_cnt + 1))

    return {
        "pair_mode": pair_mode,
        "plane_kind": planes["plane_kind"],
        "conjugate_topology": conj_diag,
        "observed_xy_topology": obs_diag,
        "lz_trap_conjugate": lz_trap_conj,
        "lz_trap_observed_xy": lz_trap_obs,
        "chirality_2d_p_value": p_chirality,
        "chirality_2d_null_q95": null_q95_lz,
        "geometric_phase_rad": planes["geometric_phase_rad"],
        "spline_lambdas": list(planes["spline_lambdas"]),
        "spline_df_eff": list(planes["spline_df_eff"]),
        "x0_smooth": planes["x0_smooth"],
        "dx0_dt": planes["dx0_dt"],
        "obs_plane": planes["obs_plane"],
    }
