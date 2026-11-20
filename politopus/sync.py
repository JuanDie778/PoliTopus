"""Sincronización multi-país de Kuramoto `R(t)` (`Q5 = A` + Ajuste 1 `(I, -dI/dt)`).

Reglas de rigor:
  1. Intersección exacta de años calendario `year_ref` observados entre países (`cero interpolación`).
  2. Fase geométrica primaria (`Q5 = A` + Ajuste 1):
       - Familias `(I, P)` / institucionales (`VDEM_IDEOL`, `VDEM_INST`):
             `theta_c(t) = atan2(-dĨ_c/dt_norm, Ĩ_c)`
         evitando el bloqueo de media vuelta de `atan2(P, I)` en herraduras simétricas.
       - Pares conjugados verdaderos (`conjugate_2d`):
             `theta_c(t) = atan2(Ỹ_c, X̃_c)`.
  3. Corrección de tamaño finito (`E[R | M=5 indep] ~ 0.45`): se reporta siempre el exceso
     `R_mean - q95(R_null)` y el p-valor frente a `B` paneles de subrogados independientes
     por país (`iaaft_batch` en malla uniforme `CV_dt < 0.05`, `overdamped_car2_batch` si irregular).
  4. Sensibilidades integradas:
       - `LOCO` (*leave-one-country-out*) para auditar si un solo país domina `R(t)`.
       - Máscara de shocks globales (`exog_shock_flag & 1 == 0`) frente al confusor de conductor común.
       - Fase instantánea Morlet `WWZ` como contraste secundario de fase.
"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence

import numpy as np

from politopus.smoothing import precompute_spline_basis, smooth_batch_with_basis
from politopus.spectral import compute_wwz_morlet
from politopus.surrogates import (
    check_grid_cv,
    iaaft_batch,
    ols_detrend_batch,
    overdamped_car2_batch,
)


def _extract_country_phase_and_surrogates(
    t_years: np.ndarray,
    X: np.ndarray,
    pair_mode: str,
    n_surrogates: int,
    rng: np.random.Generator,
    *,
    spline_n_grid: int = 25,
    spline_log10_min: float = -5.5,
    spline_log10_max: float = -0.5,
) -> Dict[str, Any]:
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    X_det = ols_detrend_batch(t, X)
    cv = check_grid_cv(t)
    use_iaaft = cv < 0.05
    b_cnt = int(n_surrogates)

    b0 = precompute_spline_basis(
        t, n_grid=spline_n_grid, log10_min=spline_log10_min, log10_max=spline_log10_max
    )
    x0_s, dx0_s, _, lam0, _ = smooth_batch_with_basis(b0, X_det[:, 0])
    lam0_val = float(lam0[0])

    if str(pair_mode) == "conjugate_2d":
        b1 = precompute_spline_basis(
            t, n_grid=spline_n_grid, log10_min=spline_log10_min, log10_max=spline_log10_max
        )
        x1_s, _, _, lam1, _ = smooth_batch_with_basis(b1, X_det[:, 1])
        lam1_val = float(lam1[0])

        sx = max(float(np.std(x0_s)), 1e-12)
        sy = max(float(np.std(x1_s)), 1e-12)
        theta_obs = np.arctan2(
            (x1_s - float(np.mean(x1_s))) / sy,
            (x0_s - float(np.mean(x0_s))) / sx,
        )

        if use_iaaft:
            s0_raw = iaaft_batch(t, X_det[:, 0], b_cnt, rng)
            s1_raw = iaaft_batch(t, X_det[:, 1], b_cnt, rng)
        else:
            s0_raw, _ = overdamped_car2_batch(t, X_det[:, 0], b_cnt, rng)
            s1_raw, _ = overdamped_car2_batch(t, X_det[:, 1], b_cnt, rng)

        s0_sm, _, _, _, _ = smooth_batch_with_basis(b0, ols_detrend_batch(t, s0_raw), fixed_lambda=lam0_val)
        s1_sm, _, _, _, _ = smooth_batch_with_basis(b1, ols_detrend_batch(t, s1_raw), fixed_lambda=lam1_val)
        sx_b = np.maximum(np.std(s0_sm, axis=0, keepdims=True), 1e-12)
        sy_b = np.maximum(np.std(s1_sm, axis=0, keepdims=True), 1e-12)
        theta_surr = np.arctan2(
            (s1_sm - np.mean(s1_sm, axis=0, keepdims=True)) / sy_b,
            (s0_sm - np.mean(s0_sm, axis=0, keepdims=True)) / sx_b,
        )
    else:
        si = max(float(np.std(x0_s)), 1e-12)
        sv = max(float(np.std(dx0_s)), 1e-12)
        u_obs = (x0_s - float(np.mean(x0_s))) / si
        v_obs = -dx0_s / sv
        theta_obs = np.arctan2(v_obs, u_obs)

        if use_iaaft:
            s0_raw = iaaft_batch(t, X_det[:, 0], b_cnt, rng)
        else:
            s0_raw, _ = overdamped_car2_batch(t, X_det[:, 0], b_cnt, rng)

        s0_sm, ds0_sm, _, _, _ = smooth_batch_with_basis(
            b0, ols_detrend_batch(t, s0_raw), fixed_lambda=lam0_val
        )
        si_b = np.maximum(np.std(s0_sm, axis=0, keepdims=True), 1e-12)
        sv_b = np.maximum(np.std(ds0_sm, axis=0, keepdims=True), 1e-12)
        u_b = (s0_sm - np.mean(s0_sm, axis=0, keepdims=True)) / si_b
        v_b = -ds0_sm / sv_b
        theta_surr = np.arctan2(v_b, u_b)  # (N, B)

    wwz = compute_wwz_morlet(t, X_det[:, 0], run_drift_test=False)
    return {
        "theta_obs": np.ascontiguousarray(theta_obs, dtype=np.float64),
        "theta_surr": np.ascontiguousarray(theta_surr, dtype=np.float64),
        "theta_wwz": wwz["dominant_wwz_phase_rad"],
        "null_method": "iaaft_independent" if use_iaaft else "overdamped_car2_independent",
    }


def evaluate_kuramoto_synchronization(
    entries: Sequence[Mapping[str, Any]],
    *,
    n_surrogates: int = 299,
    min_countries: int = 3,
    alpha: float = 0.05,
    spline_n_grid: int = 25,
    spline_log10_min: float = -5.5,
    spline_log10_max: float = -0.5,
    rng: Optional[np.random.Generator] = None,
) -> Dict[str, Any]:
    """
    Calcula el parámetro de orden de Kuramoto `R(t)` sobre una lista de diccionarios de país:
        `{"country_iso3": str, "t_years": (N,), "year_ref": (N,), "X": (N, 2),
          "pair_mode": str, "exog_shock_flag": (N,)}`
    """
    gen = np.random.default_rng(20261120) if rng is None else rng
    m_cnt = len(entries)
    if m_cnt < int(min_countries):
        return {
            "status": "INSUFFICIENT_COUNTRIES",
            "m_countries": m_cnt,
            "sync_excess_detected": False,
            "sync_excess_shock_masked": False,
        }

    year_sets = [set(int(y) for y in e["year_ref"]) for e in entries]
    common_years = sorted(set.intersection(*year_sets))
    if len(common_years) < 10:
        return {
            "status": "INSUFFICIENT_COMMON_YEARS",
            "m_countries": m_cnt,
            "n_common_years": len(common_years),
            "sync_excess_detected": False,
            "sync_excess_shock_masked": False,
        }

    n_common = len(common_years)
    b_cnt = int(n_surrogates)
    thetas_obs = np.empty((m_cnt, n_common), dtype=np.float64)
    thetas_wwz = np.empty((m_cnt, n_common), dtype=np.float64)
    thetas_surr = np.empty((m_cnt, n_common, b_cnt), dtype=np.float64)
    global_shock_any = np.zeros(n_common, dtype=bool)
    country_ids: List[str] = []
    null_methods: List[str] = []

    for c_idx, item in enumerate(entries):
        c_iso = str(item.get("country_iso3", f"C{c_idx}"))
        country_ids.append(c_iso)
        t_c = np.ascontiguousarray(item["t_years"], dtype=np.float64)
        yr_c = np.asarray(item["year_ref"], dtype=np.int32)
        X_c = np.ascontiguousarray(item["X"], dtype=np.float64)
        pm_c = str(item.get("pair_mode", "ideology_polarization"))

        ph = _extract_country_phase_and_surrogates(
            t_c,
            X_c,
            pm_c,
            b_cnt,
            gen,
            spline_n_grid=spline_n_grid,
            spline_log10_min=spline_log10_min,
            spline_log10_max=spline_log10_max,
        )
        null_methods.append(str(ph["null_method"]))

        yr_to_idx = {int(yr): idx for idx, yr in enumerate(yr_c)}
        sel_idx = np.asarray([yr_to_idx[y] for y in common_years], dtype=np.int64)

        thetas_obs[c_idx, :] = ph["theta_obs"][sel_idx]
        thetas_wwz[c_idx, :] = ph["theta_wwz"][sel_idx]
        thetas_surr[c_idx, :, :] = ph["theta_surr"][sel_idx, :]

        sh = item.get("exog_shock_flag")
        if sh is not None:
            sh_arr = np.asarray(sh, dtype=np.uint8)[sel_idx]
            global_shock_any |= (sh_arr & 1) > 0

    z_obs = np.exp(1j * thetas_obs)  # (M, T_common)
    r_t_obs = np.abs(np.mean(z_obs, axis=0))  # (T_common,)
    r_mean_obs = float(np.mean(r_t_obs))

    z_wwz = np.exp(1j * thetas_wwz)
    r_mean_wwz = float(np.mean(np.abs(np.mean(z_wwz, axis=0))))

    z_surr = np.exp(1j * thetas_surr)  # (M, T_common, B)
    r_t_surr = np.abs(np.mean(z_surr, axis=0))  # (T_common, B)
    r_mean_surr = np.mean(r_t_surr, axis=0)  # (B,)

    q95_null = float(np.quantile(r_mean_surr, 0.95))
    mean_null = float(np.mean(r_mean_surr))
    p_val = float((1 + int(np.sum(r_mean_surr >= r_mean_obs))) / float(b_cnt + 1))
    excess_q95 = r_mean_obs - q95_null

    # Sensibilidad excluyendo años con shock global bit 0
    non_shock = ~global_shock_any
    if int(np.sum(non_shock)) >= 6:
        r_ns_obs = float(np.mean(r_t_obs[non_shock]))
        r_ns_surr = np.mean(r_t_surr[non_shock, :], axis=0)
        p_ns = float((1 + int(np.sum(r_ns_surr >= r_ns_obs))) / float(b_cnt + 1))
        sync_masked = bool(p_ns <= float(alpha))
    else:
        r_ns_obs = r_mean_obs
        p_ns = p_val
        sync_masked = bool(p_val <= float(alpha))

    # Análisis LOCO (Leave-One-Country-Out)
    loco: Dict[str, float] = {}
    if m_cnt >= 4:
        for c_idx, c_iso in enumerate(country_ids):
            keep = [k for k in range(m_cnt) if k != c_idx]
            r_loco = float(np.mean(np.abs(np.mean(z_obs[keep, :], axis=0))))
            loco[c_iso] = round(r_loco, 4)

    return {
        "status": "OK",
        "countries": country_ids,
        "m_countries": m_cnt,
        "year_start_common": int(common_years[0]),
        "year_end_common": int(common_years[-1]),
        "n_common_years": n_common,
        "null_method": null_methods[0] if len(set(null_methods)) == 1 else "mixed",
        "r_mean_geometric": round(r_mean_obs, 4),
        "r_mean_wwz_sensitivity": round(r_mean_wwz, 4),
        "r_null_expected": round(mean_null, 4),
        "r_null_q95": round(q95_null, 4),
        "r_excess_over_q95": round(excess_q95, 4),
        "p_value": round(p_val, 4),
        "sync_excess_detected": bool(p_val <= float(alpha)),
        "r_mean_shock_masked": round(r_ns_obs, 4),
        "p_value_shock_masked": round(p_ns, 4),
        "sync_excess_shock_masked": sync_masked,
        "loco_r_mean": loco,
        "r_series": [round(float(v), 4) for v in r_t_obs],
        "common_years": [int(y) for y in common_years],
    }
