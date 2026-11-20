"""Pruebas de GLS (paridad exacta con `scipy.signal.lombscargle`), GSJS, WWZ e IAAFT."""

from __future__ import annotations

import math

import numpy as np
import pytest
from scipy.signal import lombscargle

from etl.core.quality import m5_snr_neff_1d_v1
from oracles import default_six_archetypes, generate_p4_chirp
from politopus.noise import gsjs_noise_variance_1d
from politopus.spectral import (
    compute_wwz_morlet,
    gls_periodogram_batch,
    precompute_gls_basis,
)
from politopus.surrogates import IrregularGridError, iaaft_batch


def test_gls_matches_scipy_weighted_floating_mean_exact() -> None:
    rng = np.random.default_rng(101)
    g4 = default_six_archetypes()[3]  # malla electoral irregular
    t = g4.t_years
    y = 1.8 + 0.9 * np.cos(2.0 * math.pi * (t - t[0]) / 14.0 + 0.4) + 0.25 * rng.standard_normal(t.size)
    weights = rng.uniform(0.4, 2.2, size=t.size)

    freqs = np.linspace(0.03, 0.14, 35, dtype=np.float64)
    basis = precompute_gls_basis(t, weights, freqs=freqs)
    p_ours = gls_periodogram_batch(basis, y)

    p_scipy = lombscargle(
        t - t[0],
        y,
        2.0 * math.pi * freqs,
        weights=weights,
        floating_mean=True,
        normalize="normalize",
    )
    np.testing.assert_allclose(p_ours, p_scipy, rtol=1e-10, atol=1e-12)


def test_gsjs_parity_with_etl_m5() -> None:
    rng = np.random.default_rng(202)
    t = 1945.5 + np.arange(51, dtype=np.float64)
    x = np.sin(2.0 * math.pi * (t - t[0]) / 16.0) + 0.2 * rng.standard_normal(t.size)

    vn_pol, snr_pol = gsjs_noise_variance_1d(t, x)
    m5_etl = m5_snr_neff_1d_v1(t, x, None, se_semantics="irt_level_se")

    assert abs(round(snr_pol, 3) - float(m5_etl["snr_db"])) < 1e-9
    assert abs(round(vn_pol, 6) - float(m5_etl["var_noise"])) < 1e-9


def test_iaaft_blocks_irregular_grid_and_accepts_uniform() -> None:
    rng = np.random.default_rng(303)
    designs = default_six_archetypes()
    uniform_t = designs[0].t_years  # CV_dt == 0.0
    irregular_t = designs[3].t_years  # CV_dt > 0.20

    surr = iaaft_batch(uniform_t, rng.standard_normal(uniform_t.size), 12, rng)
    assert surr.shape == (uniform_t.size, 12)
    assert surr.dtype == np.float64 and surr.flags["C_CONTIGUOUS"]

    with pytest.raises(IrregularGridError):
        iaaft_batch(irregular_t, rng.standard_normal(irregular_t.size), 8, rng)


def test_wwz_detects_negative_period_drift_on_p4_chirp() -> None:
    rng = np.random.default_rng(404)
    g1 = default_six_archetypes()[0]
    smp = generate_p4_chirp(g1, "CLEAN", rng)

    wwz = compute_wwz_morlet(
        smp.t_years,
        smp.X_obs[:, 0],
        n_freqs=48,
        n_drift_surrogates=99,
        run_drift_test=True,
        rng=rng,
    )
    assert wwz["period_drift_slope_yr_per_yr"] < -0.06
    assert wwz["period_drift_p_value"] <= 0.05
