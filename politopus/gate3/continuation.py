"""Protocolo de continuación fuera de muestra `1996–2026` (`S3_MODERN_HOLDOUT`, `G3-RT7` y `G3-RT8`).

Garantías estructurales:
  1. `assert_not_isolated_modern_holdout_slice` (`G3-RT8`): prohíbe amputar una trayectoria a su
     recorte aislado `year_ref >= 1996` (`Span <= 35y`) para inferencia orbital `GLS/WSINDy/WWZ`.
  2. `evaluate_prospective_continuation_1996` (`G3-RT7`, cero *look-ahead*):
     - Ajusta tendencia lineal OLS, frecuencia dominante `GLS`, operador `WSINDy` (`vía analyze_single_spell`
       sobre `year_ref <= 1995`), fase ancla `theta(t_1995)` y cuantiles orbitales `q95(r_<=1995), q99(r_<=1995)`
       usando **exclusivamente observaciones con `year_ref <= 1995`**.
     - Ningún cambio en `X[year_ref >= 1996]` altera ni un solo bit del bloque `pre1995_frozen_fit`.
     - Evalúa sobre `year_ref >= 1996` la alineación circular prospectiva `C_phase_OOS` frente a
       subrogados `overdamped_car2_batch` simulados hacia adelante bajo Besag-Clifford (`D2 = A`).
"""

from __future__ import annotations

import hashlib
import json
import math
from typing import Any, Dict, Optional

import numpy as np

from politopus.config import Gate2Config
from politopus.data_access import PoliSeries
from politopus.gate3.exceptions import IsolatedHoldoutSliceError, LookaheadLeakageError
from politopus.gate3.monte_carlo import run_besag_clifford_two_stage
from politopus.pipeline import analyze_single_spell
from politopus.surrogates import fit_ou_1d_exact_mle, ou_exact_1d_batch
from politopus.wsindy import compute_causal_velocity_1d


def assert_not_isolated_modern_holdout_slice(
    year_ref: np.ndarray,
    t_years: np.ndarray,
    *,
    tensor_id: str = "",
) -> None:
    """
    Bloquea (`IsolatedHoldoutSliceError`, `G3-RT8`) cualquier intento de correr inferencia orbital
    sobre un recorte aislado post-1995 (`min(year_ref) >= 1996` y `Span <= 35.0` años).
    """
    yr = np.asarray(year_ref, dtype=np.int32)
    t = np.asarray(t_years, dtype=np.float64)
    if yr.size == 0:
        raise IsolatedHoldoutSliceError(f"Serie vacía en '{tensor_id}'.")
    span = float(t[-1] - t[0]) if t.size >= 2 else 0.0
    if int(np.min(yr)) >= 1996 and span <= 35.0:
        raise IsolatedHoldoutSliceError(
            f"Bloqueo G3-RT8: prohibido evaluar el recorte aislado 1996–2026 ('{tensor_id}', "
            f"min_year={int(np.min(yr))}, span={span:.2f}y) sin su pasado histórico."
        )


def _fit_ols_trend_1d(t_pre: np.ndarray, y_pre: np.ndarray) -> tuple[float, float, float]:
    t_mean = float(np.mean(t_pre))
    tc = t_pre - t_mean
    denom = max(float(np.dot(tc, tc)), 1e-15)
    y_mean = float(np.mean(y_pre))
    slope = float(np.dot(tc, y_pre - y_mean) / denom)
    intercept = y_mean - slope * t_mean
    resid = y_pre - (intercept + slope * t_pre)
    scale = max(float(np.std(resid, ddof=1)) if resid.size > 1 else 1.0, 1e-8)
    return intercept, slope, scale


def _compute_causal_standardized_phase_and_radius(
    t_all: np.ndarray,
    X_all: np.ndarray,
    *,
    n_pre: int,
    pair_mode: str,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Calcula coordenadas estandarizadas causales `(u, v)`, fase `atan2(v, u)` y radio `hypot(u, v)`
    usando EXCLUSIVAMENTE parámetros de tendencia/escala ajustados en `[:n_pre]` y velocidad causal
    triangular inferior `compute_causal_velocity_1d` (`0` información futura en cada `k`).
    """
    t_pre = t_all[:n_pre]
    a0, b0, s0 = _fit_ols_trend_1d(t_pre, X_all[:n_pre, 0])
    u_all = (X_all[:, 0] - (a0 + b0 * t_all)) / s0

    if str(pair_mode) == "conjugate_2d":
        a1, b1, s1 = _fit_ols_trend_1d(t_pre, X_all[:n_pre, 1])
        v_all = (X_all[:, 1] - (a1 + b1 * t_all)) / s1
    else:
        vel_all = compute_causal_velocity_1d(t_all, u_all)
        s_vel_pre = max(float(np.std(vel_all[:n_pre], ddof=1)) if n_pre > 2 else 1.0, 1e-8)
        v_all = -vel_all / s_vel_pre

    phase = np.arctan2(v_all, u_all)
    radius = np.hypot(u_all, v_all)
    vel_u = compute_causal_velocity_1d(t_all, u_all)
    return (
        np.ascontiguousarray(phase, dtype=np.float64),
        np.ascontiguousarray(radius, dtype=np.float64),
        np.column_stack((u_all, vel_u)),
    )


def evaluate_prospective_continuation_1996(
    ps: PoliSeries,
    *,
    cfg: Optional[Gate2Config] = None,
    noise_regime: str = "GSJS",
    b_base: int = 999,
    b_max: int = 4999,
    escalation_p_threshold: float = 0.05,
) -> Dict[str, Any]:
    """
    Evalúa la continuación prospectiva pura `<= 1995 -> >= 1996` sobre un `PoliSeries` continuo:
      - Si el tensor carece de suficientes puntos en `<= 1995` (`< 10`) o en `>= 1996` (`< 3`),
        devuelve `status = 'NOT_APPLICABLE_INSUFFICIENT_SPLIT'`.
      - En caso contrario, congela el ajuste `<= 1995`, calcula su huella SHA-256 `pre1995_fit_sha256`
        (`G3-RT7`) y contrasta `C_phase_OOS` en `>= 1996` bajo Besag-Clifford.
    """
    assert_not_isolated_modern_holdout_slice(ps.year_ref, ps.t_years, tensor_id=ps.tensor_id)

    conf = cfg or Gate2Config()
    pre_mask = ps.year_ref <= 1995
    post_mask = ps.year_ref >= 1996
    n_pre = int(np.sum(pre_mask))
    n_post = int(np.sum(post_mask))

    if n_pre < 10 or n_post < 3:
        return {
            "status": "NOT_APPLICABLE_INSUFFICIENT_SPLIT",
            "n_pre1995": n_pre,
            "n_post1995": n_post,
            "prospective_evaluated": False,
        }

    # Garantizar orden temporal estricto: todos los <=1995 preceden a >=1996
    if not bool(np.all(pre_mask[:n_pre])) or not bool(np.all(post_mask[n_pre:])):
        raise LookaheadLeakageError(
            f"Orden temporal no monótono respecto a la frontera 1995 en '{ps.tensor_id}'."
        )

    t_pre = np.ascontiguousarray(ps.t_years[:n_pre], dtype=np.float64)
    X_pre = np.ascontiguousarray(ps.X[:n_pre], dtype=np.float64)
    se_pre = np.ascontiguousarray(ps.se[:n_pre], dtype=np.float64)

    # Semilla derivada únicamente de (tensor_id, noise_regime) sin tocar post-1995
    seed_bytes = f"{ps.tensor_id}|{noise_regime}|PRE1995_FIT".encode("utf-8")
    rng_pre = np.random.default_rng(
        np.random.SeedSequence([conf.master_seed, int.from_bytes(hashlib.blake2b(seed_bytes, digest_size=8).digest(), "little")])
    )
    pre_res = analyze_single_spell(
        t_pre,
        X_pre,
        se_pre,
        pair_mode=ps.pair_mode,
        noise_regime=noise_regime,
        cfg=conf,
        compute_wwz=False,
        run_wwz_drift=False,
        plane_meta=ps.meta,
        rng=rng_pre,
    )

    f_gls_pre = float(pre_res["gls"]["peak_freq_cpy"])
    t_ode_pre = pre_res["wsindy"].get("linear_period_yr") or pre_res.get("estimated_period_yr")
    f_ode_pre = (1.0 / float(t_ode_pre)) if (t_ode_pre is not None and float(t_ode_pre) > 1e-6) else f_gls_pre
    omega_frozen = 2.0 * math.pi * (0.5 * (f_gls_pre + f_ode_pre))

    phase_all, radius_all, u_vel_all = _compute_causal_standardized_phase_and_radius(
        ps.t_years, ps.X, n_pre=n_pre, pair_mode=ps.pair_mode
    )
    r_pre = radius_all[:n_pre]
    r_post = radius_all[n_pre:]
    q95_pre = float(np.quantile(r_pre, 0.95))
    q99_pre = float(np.quantile(r_pre, 0.99))
    theta_anchor = float(phase_all[n_pre - 1])
    t_anchor = float(ps.t_years[n_pre - 1])

    pre1995_frozen_fit = {
        "n_pre1995": n_pre,
        "t_anchor": round(t_anchor, 6),
        "theta_anchor_rad": round(theta_anchor, 6),
        "f_gls_pre_cpy": round(f_gls_pre, 6),
        "omega_frozen_rad_yr": round(omega_frozen, 6),
        "q95_radius_le1995": round(q95_pre, 6),
        "q99_radius_le1995": round(q99_pre, 6),
        "wsindy_selected_library_le1995": str(pre_res["wsindy"]["selected_library"]),
    }
    pre_fit_sha = hashlib.sha256(
        json.dumps(pre1995_frozen_fit, sort_keys=True).encode("utf-8")
    ).hexdigest()

    t_post = ps.t_years[n_pre:]
    theta_pred_post = theta_anchor + omega_frozen * (t_post - t_anchor)
    theta_emp_post = phase_all[n_pre:]
    c_phase_oos = float(np.mean(np.cos(theta_emp_post - theta_pred_post)))

    # Estado terminal (2020–2026 si existe, o últimas 3 observaciones post-1995)
    post_yrs = ps.year_ref[n_pre:]
    term_mask = post_yrs >= 2020
    if int(np.sum(term_mask)) >= 1:
        u_term = float(np.mean(u_vel_all[n_pre:][term_mask, 0]))
        du_term = float(np.mean(u_vel_all[n_pre:][term_mask, 1]))
        r_term = float(np.max(r_post[term_mask]))
    else:
        tail_k = min(3, n_post)
        u_term = float(np.mean(u_vel_all[-tail_k:, 0]))
        du_term = float(np.mean(u_vel_all[-tail_k:, 1]))
        r_term = float(np.max(r_post[-tail_k:]))

    th0, st0 = fit_ou_1d_exact_mle(t_pre, X_pre[:, 0])
    th1, st1 = (
        fit_ou_1d_exact_mle(t_pre, X_pre[:, 1])
        if str(ps.pair_mode) == "conjugate_2d"
        else (0.35, 1.0)
    )
    zero_dummy = np.zeros_like(ps.t_years)

    def _eval_oos_phase_null_clean(n_surr: int, rng: np.random.Generator) -> tuple[float, Dict[str, Any]]:
        surr0, _ = ou_exact_1d_batch(
            ps.t_years, zero_dummy, n_surr, rng, theta_override=th0, std_override=st0
        )
        if str(ps.pair_mode) == "conjugate_2d":
            surr1, _ = ou_exact_1d_batch(
                ps.t_years, zero_dummy, n_surr, rng, theta_override=th1, std_override=st1
            )
        else:
            surr1 = np.zeros_like(surr0)

        null_c = np.empty(n_surr, dtype=np.float64)
        for b_i in range(n_surr):
            Xb = np.column_stack((surr0[:, b_i], surr1[:, b_i]))
            ph_b, _, _ = _compute_causal_standardized_phase_and_radius(
                ps.t_years, Xb, n_pre=n_pre, pair_mode=ps.pair_mode
            )
            anch_b = float(ph_b[n_pre - 1])
            pred_b = anch_b + omega_frozen * (t_post - t_anchor)
            null_c[b_i] = float(np.mean(np.cos(ph_b[n_pre:] - pred_b)))

        hits = int(np.sum(null_c >= c_phase_oos))
        p_val = float((1 + hits) / float(n_surr + 1))
        return p_val, {"null_q95_c_phase": round(float(np.quantile(null_c, 0.95)), 5)}

    bc_res = run_besag_clifford_two_stage(
        master_seed=conf.master_seed,
        spell_id=ps.tensor_id,
        noise_regime=noise_regime,
        test_id="OOS_PHASE_ALIGNMENT_1996",
        b_base=b_base,
        b_max=b_max,
        escalation_p_threshold=escalation_p_threshold,
        eval_fn=_eval_oos_phase_null_clean,
    )

    return {
        "status": "OK",
        "prospective_evaluated": True,
        "n_pre1995": n_pre,
        "n_post1995": n_post,
        "pre1995_frozen_fit": pre1995_frozen_fit,
        "pre1995_fit_sha256": pre_fit_sha,
        "prospective_phase_alignment_cos": round(c_phase_oos, 5),
        "p_value_bc": round(bc_res.p_bc, 6),
        "mc_escalated": bc_res.escalated,
        "terminal_u_std": round(u_term, 5),
        "terminal_du_dt_std": round(du_term, 5),
        "orbital_radius_terminal": round(r_term, 5),
        "within_q95_envelope": bool(r_term <= q95_pre),
        "exceeds_q99_envelope": bool(r_term > q99_pre),
    }
