"""Pipeline punta a punta de Gate 2 sobre series individuales y paneles (cero cruce de spells)."""

from __future__ import annotations

import hashlib
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from politopus.config import Gate2Config
from politopus.data_access import PoliSeries
from politopus.decision import evaluate_series_decisions
from politopus.extremes import evaluate_extremes_curvature
from politopus.geometry import evaluate_phase_geometry_and_chirality
from politopus.noise import compute_dual_observation_weights
from politopus.planes import DerivativeGuardError
from politopus.spectral import compute_wwz_morlet, evaluate_gls_against_red_null
from politopus.sync import evaluate_kuramoto_synchronization
from politopus.wsindy import fit_weak_esindy


def _apply_m6_logit_if_bounded(
    X_in: np.ndarray,
    bounded_support: Optional[Tuple[float, float]],
) -> np.ndarray:
    """Réplica exacta en `politopus/` de la transformación logit M6 de Smithson-Verkuilen."""
    X = np.ascontiguousarray(X_in, dtype=np.float64)
    if bounded_support is None:
        return X
    lo, hi = float(bounded_support[0]), float(bounded_support[1])
    span = hi - lo
    if span <= 0.0:
        return X
    n, d = X.shape
    out = X.copy()
    low_cut = lo + 0.10 * span
    high_cut = hi - 0.10 * span
    for j in range(d):
        col = X[:, j]
        b_mass = float(np.mean((col <= low_cut) | (col >= high_cut)))
        if b_mass > 0.10:
            p_u = np.clip((col - lo) / span, 0.0, 1.0)
            p_s = ((float(n) - 1.0) / float(n)) * p_u + 1.0 / (2.0 * float(n))
            out[:, j] = np.log(p_s / (1.0 - p_s))
    return np.ascontiguousarray(out, dtype=np.float64)


def analyze_single_spell(
    t_years: np.ndarray,
    X: np.ndarray,
    se: Optional[np.ndarray] = None,
    *,
    pair_mode: str = "ideology_polarization",
    noise_regime: str = "GSJS",
    cfg: Optional[Gate2Config] = None,
    compute_wwz: bool = True,
    run_wwz_drift: bool = False,
    run_exploratory_extremes: bool = False,
    pessimistic_not_robust: bool = False,
    below_detectability_frontier: bool = False,
    plane_meta: Optional[Mapping[str, Any]] = None,
    bridge_mode: str = "auto",
    rng: Optional[np.random.Generator] = None,
) -> Dict[str, Any]:
    """Ejecuta el pipeline completo sobre un único *spell* continuo sin discontinuidades."""
    ch_deriv_ok: Optional[Sequence[bool]] = None
    if plane_meta is not None:
        if "derivative_guard_passed" in plane_meta and not bool(plane_meta["derivative_guard_passed"]):
            raise DerivativeGuardError(
                "Bloqueo §8.1 en analyze_single_spell: plane_meta marca derivative_guard_passed=False."
            )
        if "projected_plane_id" not in plane_meta and "wsindy_derivative_allowed" in plane_meta:
            raw_da = list(plane_meta["wsindy_derivative_allowed"])
            if not all(bool(v) for v in raw_da):
                raise DerivativeGuardError(
                    f"Bloqueo §8.1 en analyze_single_spell: wsindy_derivative_allowed={raw_da} sin proyección por project_plane."
                )
            ch_deriv_ok = [bool(v) for v in raw_da]

    conf = cfg or Gate2Config()
    gen = np.random.default_rng(conf.master_seed) if rng is None else rng
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    Xp = np.ascontiguousarray(X, dtype=np.float64)

    weights, noise_info = compute_dual_observation_weights(
        t,
        Xp,
        se,
        regime=noise_regime,
        conventional_eta_opt=conf.conventional_eta_opt,
        conventional_eta_pes=conf.conventional_eta_pes,
    )

    is_conj = str(pair_mode) == "conjugate_2d"
    gls_res = evaluate_gls_against_red_null(
        t,
        Xp[:, 0],
        weights[:, 0],
        values_secondary=Xp[:, 1] if is_conj else None,
        weights_secondary=weights[:, 1] if is_conj else None,
        n_surrogates=conf.gls_n_surrogates,
        min_cycles_in_span=conf.gls_min_cycles_in_span,
        nyquist_factor=conf.gls_nyquist_factor,
        oversample=conf.gls_oversample,
        daniell_half_bins=conf.gls_daniell_half_bins,
        bg_floor=conf.gls_bg_floor,
        rng=gen,
    )

    geom_res = evaluate_phase_geometry_and_chirality(
        t,
        Xp,
        pair_mode=pair_mode,
        weights=weights,
        lambda_scale=conf.spline_lambda_scale,
        spline_n_grid=conf.spline_lambda_grid_size,
        spline_log10_min=conf.spline_lambda_log10_min,
        spline_log10_max=conf.spline_lambda_log10_max,
        n_chirality_surrogates=conf.chirality_n_surrogates if pair_mode == "conjugate_2d" else 0,
        bridge_mode=bridge_mode,
        rng=gen,
    )

    wsindy_res = fit_weak_esindy(
        t,
        Xp,
        pair_mode=pair_mode,
        wsindy_min_nobs=conf.wsindy_min_nobs,
        n_test_funcs=conf.wsindy_n_test_funcs,
        support_frac=conf.wsindy_support_frac,
        poly_p=conf.wsindy_test_poly_p,
        stlsq_thresholds=conf.wsindy_stlsq_thresholds,
        ridge=conf.wsindy_ridge,
        n_bags=conf.esindy_n_bags,
        inclusion_prob=conf.esindy_inclusion_prob,
        neff_floor=conf.neff_floor,
        spline_n_grid=conf.spline_lambda_grid_size,
        spline_log10_min=conf.spline_lambda_log10_min,
        spline_log10_max=conf.spline_lambda_log10_max,
        channel_derivative_allowed=ch_deriv_ok,
        rng=gen,
    )

    if str(pair_mode) == "ideology_polarization" or bool(run_exploratory_extremes):
        extremes_res = evaluate_extremes_curvature(
            t,
            Xp,
            hac_max_lags=conf.extremes_hac_max_lags,
            vertex_quantiles=conf.extremes_vertex_quantile_bounds,
            n_surrogates=conf.extremes_n_surrogates,
            alpha=conf.extremes_alpha,
            rng=gen,
        )
    else:
        extremes_res = {
            "horseshoe_detected": False,
            "gamma_d2p_di2": 0.0,
            "t_hac": 0.0,
            "lind_mehlum_two_poles": False,
            "p_value": 1.0,
            "null_q95_gated_t": 0.0,
            "pole_asymmetry_index": 0.0,
            "vertex_ic": None,
            "hac_lags_used": 0,
        }

    # Evaluar primero existencia de ciclo sin WWZ; si cycle_detected == True (o se pide run_wwz_drift),
    # ejecutar a ciegas el contraste de deriva secular de período WWZ (cero atajos por oracle_id).
    empty_wwz = {
        "wwz_max": 0.0,
        "coi_valid_fraction": 0.0,
        "period_drift_slope_yr_per_yr": 0.0,
        "period_drift_p_value": 1.0,
        "dominant_wwz_freq_cpy": float(gls_res["peak_freq_cpy"]),
    }
    dec_pre = evaluate_series_decisions(
        cfg=conf,
        gls_res=gls_res,
        wwz_res=empty_wwz,
        geom_res=geom_res,
        wsindy_res=wsindy_res,
        extremes_res=extremes_res,
        n_obs=int(t.size),
        span_yr=float(t[-1] - t[0]),
        pessimistic_not_robust=pessimistic_not_robust,
        below_detectability_frontier=below_detectability_frontier,
    )

    do_drift_test = bool(run_wwz_drift and dec_pre["cycle_detected"])
    if compute_wwz or do_drift_test:
        wwz_res = compute_wwz_morlet(
            t,
            Xp[:, 0],
            weights[:, 0],
            decay_c=conf.wwz_decay_c,
            n_freqs=conf.wwz_n_freqs,
            n_drift_surrogates=conf.wwz_drift_n_surrogates if do_drift_test else 0,
            run_drift_test=do_drift_test,
            dominant_freq_hint=float(gls_res["peak_freq_cpy"]),
            rng=gen,
        )
    else:
        wwz_res = empty_wwz

    dec = evaluate_series_decisions(
        cfg=conf,
        gls_res=gls_res,
        wwz_res=wwz_res,
        geom_res=geom_res,
        wsindy_res=wsindy_res,
        extremes_res=extremes_res,
        n_obs=int(t.size),
        span_yr=float(t[-1] - t[0]),
        pessimistic_not_robust=pessimistic_not_robust,
        below_detectability_frontier=below_detectability_frontier,
    )

    return {
        **dec,
        "noise_profile": noise_info,
        "gls": {
            k: v
            for k, v in gls_res.items()
            if k not in {"freqs", "power_obs", "power_null_mean"}
        },
        "wwz": {
            "wwz_max": round(float(wwz_res["wwz_max"]), 4),
            "coi_valid_fraction": round(float(wwz_res["coi_valid_fraction"]), 4),
            "period_drift_slope_yr_per_yr": round(float(wwz_res["period_drift_slope_yr_per_yr"]), 5),
            "period_drift_p_value": round(float(wwz_res["period_drift_p_value"]), 4),
            "dominant_wwz_freq_cpy": round(float(wwz_res["dominant_wwz_freq_cpy"]), 5),
        },
        "geometry": {
            "pair_mode": geom_res["pair_mode"],
            "plane_kind": geom_res["plane_kind"],
            "lz_trap_conjugate": round(float(geom_res["lz_trap_conjugate"]), 5),
            "lz_trap_observed_xy": round(float(geom_res["lz_trap_observed_xy"]), 5),
            "chirality_2d_p_value": round(float(geom_res["chirality_2d_p_value"]), 4),
            "conic_type_conjugate": geom_res["conjugate_topology"]["conic_type"],
            "sampson_residual_conjugate": round(
                float(geom_res["conjugate_topology"]["sampson_residual"]), 5
            ),
            "winding_turns_conjugate": round(
                float(geom_res["conjugate_topology"]["winding_turns"]), 4
            ),
            "poincare_regime_conjugate": geom_res["conjugate_topology"]["jacobian"]["phase_regime"],
            "spline_df_eff": [round(float(v), 3) for v in geom_res["spline_df_eff"]],
        },
        "wsindy": wsindy_res,
        "extremes": extremes_res,
    }


def analyze_poli_series(
    ps: PoliSeries,
    *,
    noise_regime: str = "GSJS",
    cfg: Optional[Gate2Config] = None,
    compute_wwz: bool = True,
    run_wwz_drift: bool = False,
    run_exploratory_extremes: bool = False,
    pessimistic_not_robust: bool = False,
    below_detectability_frontier: bool = False,
    bridge_mode: str = "auto",
    rng: Optional[np.random.Generator] = None,
) -> Dict[str, Any]:
    """
    Punto de entrada blindado para un `PoliSeries` proyectado por `project_plane`:
    rechaza inmediatamente (`DerivativeGuardError`) cualquier serie con `derivative_guard_passed=False`.
    """
    if not bool(ps.derivative_guard_passed):
        raise DerivativeGuardError(
            f"Bloqueo §8.1 en analyze_poli_series: '{ps.tensor_id}' no superó derivative_guard_passed."
        )
    return analyze_single_spell(
        ps.t_years,
        ps.X,
        ps.se,
        pair_mode=ps.pair_mode,
        noise_regime=noise_regime,
        cfg=cfg,
        compute_wwz=compute_wwz,
        run_wwz_drift=run_wwz_drift,
        run_exploratory_extremes=run_exploratory_extremes,
        pessimistic_not_robust=pessimistic_not_robust,
        below_detectability_frontier=below_detectability_frontier,
        plane_meta=ps.meta,
        bridge_mode=bridge_mode,
        rng=rng,
    )


def _stateless_sample_rng(arr: np.ndarray, master_seed: int) -> np.random.Generator:
    digest = hashlib.blake2b(np.ascontiguousarray(arr, dtype=np.float64).tobytes(), digest_size=8).digest()
    s_int = int.from_bytes(digest, "little")
    return np.random.default_rng(np.random.SeedSequence([int(master_seed), s_int]))


def analyze_oracle_sample(
    sample: Any,
    *,
    cfg: Optional[Gate2Config] = None,
    rng: Optional[np.random.Generator] = None,
) -> Dict[str, Any]:
    """
    Adaptador punta a punta para `OracleSample` en `oracles/battery.py`:
      - Aplica transformación M6 logit si el soporte acotado satura bordes (`P6_BOUNDED_LOGIT`).
      - Ejecuta cada *spell* (`spell_slices`) en aislamiento absoluto (`P5_REGIME_BREAK`).
      - Semilla sin estado derivada por `BLAKE2b` de `X_obs` + `master_seed` (100% determinista
        e independiente entre réplicas).
    """
    conf = cfg or Gate2Config()
    gen = _stateless_sample_rng(sample.X_obs, conf.master_seed) if rng is None else rng
    X_work = _apply_m6_logit_if_bounded(sample.X_obs, sample.truth.bounded_support)

    slices: Sequence[Tuple[int, int]] = sample.spell_slices or ((0, sample.t_years.size),)
    if len(slices) == 1:
        s0, e0 = slices[0]
        return analyze_single_spell(
            sample.t_years[s0:e0],
            X_work[s0:e0],
            sample.se_obs[s0:e0],
            pair_mode=sample.truth.pair_mode,
            noise_regime=sample.noise_regime,
            cfg=conf,
            compute_wwz=False,
            run_wwz_drift=True,
            rng=gen,
        )

    spell_outputs: List[Dict[str, Any]] = []
    for s_i, e_i in slices:
        if e_i - s_i < 8:
            continue
        sub_out = analyze_single_spell(
            sample.t_years[s_i:e_i],
            X_work[s_i:e_i],
            sample.se_obs[s_i:e_i],
            pair_mode=sample.truth.pair_mode,
            noise_regime=sample.noise_regime,
            cfg=conf,
            compute_wwz=False,
            run_wwz_drift=True,
            rng=gen,
        )
        spell_outputs.append(sub_out)

    if not spell_outputs:
        return {"cycle_detected": False, "chirality_detected": False, "horseshoe_detected": False}

    # Para muestra multi-spell sintética (P5_REGIME_BREAK), reporta agregación conservadora
    est_periods = [s["estimated_period_yr"] for s in spell_outputs if s.get("estimated_period_yr")]
    return {
        "cycle_detected": any(bool(s["cycle_detected"]) for s in spell_outputs),
        "chirality_detected": any(bool(s["chirality_detected"]) for s in spell_outputs),
        "horseshoe_detected": any(bool(s["horseshoe_detected"]) for s in spell_outputs),
        "period_drift_detected": any(bool(s["period_drift_detected"]) for s in spell_outputs),
        "wsindy_complex_recovered": any(bool(s["wsindy_complex_recovered"]) for s in spell_outputs),
        "estimated_period_yr": float(est_periods[0]) if est_periods else None,
        "per_spell_results": spell_outputs,
    }


def analyze_oracle_panel(
    panel: Any,
    *,
    cfg: Optional[Gate2Config] = None,
    rng: Optional[np.random.Generator] = None,
) -> Dict[str, Any]:
    """Adaptador punta a punta para `OraclePanelSample` (`N7_COMMON_DRIVER`, `P7_KURAMOTO_SYNC`)."""
    conf = cfg or Gate2Config()
    gen = _stateless_sample_rng(panel.X_panel_obs, conf.master_seed) if rng is None else rng
    m_cnt = panel.X_panel_obs.shape[0]
    yr_int = np.round(panel.t_years).astype(np.int32)
    # Garantizar identificadores únicos de año común en el panel sintético
    if np.unique(yr_int).size < panel.t_years.size:
        yr_int = np.arange(panel.t_years.size, dtype=np.int32) + 1900

    entries: List[Mapping[str, Any]] = []
    for c in range(m_cnt):
        entries.append(
            {
                "country_iso3": f"SYN_{c + 1:02d}",
                "t_years": panel.t_years,
                "year_ref": yr_int,
                "X": panel.X_panel_obs[c],
                "pair_mode": panel.truth.pair_mode,
                "exog_shock_flag": panel.exog_shock_flag,
            }
        )

    return evaluate_kuramoto_synchronization(
        entries,
        n_surrogates=conf.kuramoto_n_surrogates,
        min_countries=conf.kuramoto_min_countries,
        alpha=conf.kuramoto_alpha,
        spline_n_grid=conf.spline_lambda_grid_size,
        spline_log10_min=conf.spline_lambda_log10_min,
        spline_log10_max=conf.spline_lambda_log10_max,
        rng=gen,
    )
