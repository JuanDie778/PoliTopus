"""Pruebas de Weak-SINDy / E-SINDy, piso `N_eff >= 2.0` en BIC (`Q3 = A`) y aislamiento de spells."""

from __future__ import annotations

import math

import numpy as np

from oracles import (
    GridDesign,
    OracleSample,
    default_six_archetypes,
    generate_p1_damped,
    generate_p3_hopf,
    generate_p5_regime_break,
)
from politopus.pipeline import analyze_oracle_sample
from politopus.wsindy import (
    compute_bic_shared_neff,
    compute_bretherton_neff_residual,
    fit_weak_esindy,
)


def test_bretherton_neff_floor_guarantees_positive_log_penalty() -> None:
    # Residuo extremadamente autocorrelacionado (rampa suave) -> n_eff_raw < 2.0 -> piso 2.0 activo
    r_smooth = np.linspace(-1.0, 1.0, 15, dtype=np.float64)
    n_used, n_raw, floored, _ = compute_bretherton_neff_residual(r_smooth, neff_floor=2.0)
    assert n_raw < 2.0
    assert floored is True
    assert n_used == 2.0
    assert math.log(n_used) > 0.69

    # A igual RSS, mayor número de parámetros k SIEMPRE incrementa el BIC
    bic_k2 = compute_bic_shared_neff(rss=5.0, n_steps=14, k_params=2, neff_ref=n_used)
    bic_k6 = compute_bic_shared_neff(rss=5.0, n_steps=14, k_params=6, neff_ref=n_used)
    assert bic_k6 > bic_k2


def test_wsindy_recovers_complex_eigenvalues_on_irregular_grid() -> None:
    rng = np.random.default_rng(505)
    irreg_long = default_six_archetypes()[5]  # G6_SYNTH_IRREG_40 (N=40, CV_dt=0.35)

    p1 = generate_p1_damped(irreg_long, "CLEAN", rng, r_cycles=3.5, zeta=0.06)
    res1 = fit_weak_esindy(irreg_long.t_years, p1.X_obs, pair_mode="conjugate_2d", rng=rng)
    assert res1["identifiable_nonlinear"] is True
    assert res1["neff_residual_shared"] >= 2.0
    assert res1["bag_prob_complex"] >= 0.90
    assert res1["linear_period_yr"] is not None
    assert abs(res1["linear_period_yr"] - p1.truth.true_period_yr) / p1.truth.true_period_yr < 0.20

    # Hopf supercrítico
    g1 = default_six_archetypes()[0]
    p3 = generate_p3_hopf(g1, "CLEAN", rng, r_cycles=3.5)
    res3 = fit_weak_esindy(g1.t_years, p3.X_obs, pair_mode="conjugate_2d", rng=rng)
    assert res3["bag_prob_complex"] >= 0.95
    assert len(res3["bic_table"]) >= 3


def test_zero_cross_spell_contamination_on_regime_break() -> None:
    rng = np.random.default_rng(606)
    g1 = default_six_archetypes()[0]
    base_brk = generate_p5_regime_break(g1, "GSJS", rng)
    s1_slice, s2_slice = base_brk.spell_slices

    # Perturbar masivamente el segundo spell (+5000) y verificar que el primer spell es idéntico bit a bit
    X_mut = base_brk.X_obs.copy()
    X_mut[s2_slice[0] : s2_slice[1], :] += 5000.0
    mut_brk = OracleSample(
        oracle_id=base_brk.oracle_id,
        design_id=base_brk.design_id,
        noise_regime=base_brk.noise_regime,
        t_years=base_brk.t_years,
        X_clean=base_brk.X_clean,
        X_obs=X_mut,
        se_obs=base_brk.se_obs,
        truth=base_brk.truth,
        spell_slices=base_brk.spell_slices,
    )

    out_a = analyze_oracle_sample(base_brk, rng=np.random.default_rng(999))
    out_b = analyze_oracle_sample(mut_brk, rng=np.random.default_rng(999))
    assert out_a["per_spell_results"][0] == out_b["per_spell_results"][0]

    # También comprobar serie corta electoral N=14 -> etiqueta WSINDY_SUBUMBRAL_N
    g5 = default_six_archetypes()[4]
    short_smp = generate_p1_damped(g5, "GSJS", rng)
    short_ws = fit_weak_esindy(g5.t_years, short_smp.X_obs, pair_mode="conjugate_2d", rng=rng)
    assert short_ws["status"] == "WSINDY_SUBUMBRAL_N"
    assert short_ws["identifiable_nonlinear"] is False
