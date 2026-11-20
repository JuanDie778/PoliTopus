"""Pruebas unitarias de verdad analítica e invariantes numéricos de `oracles/` (Gate 2A)."""

from __future__ import annotations

import numpy as np

from oracles import (
    BIVARIATE_NULL_GENERATORS,
    BIVARIATE_POSITIVE_GENERATORS,
    GridDesign,
    clopper_pearson_ci,
    default_six_archetypes,
    generate_n5_ou2d_rev,
    generate_n6_ou2d_irrev,
    generate_n7_common_driver,
    generate_p6_bounded_logit,
    generate_p7_kuramoto_sync,
    generate_p8_horseshoe,
)


def _discrete_signed_area_rate(t: np.ndarray, X: np.ndarray) -> float:
    dt = np.diff(t)
    dx = np.diff(X[:, 0]) / dt
    dy = np.diff(X[:, 1]) / dt
    xm = 0.5 * (X[:-1, 0] + X[1:, 0])
    ym = 0.5 * (X[:-1, 1] + X[1:, 1])
    return float(np.mean(xm * dy - ym * dx))


def test_six_archetypes_and_all_generators_float64_contiguous() -> None:
    designs = default_six_archetypes(seed=20261120)
    assert len(designs) == 6
    ids = [d.design_id for d in designs]
    assert ids == [
        "G1_ANNUAL_51",
        "G2_BIENNIAL_26",
        "G3_BIENNIAL_22",
        "G4_ELECTORAL_16_MOD",
        "G5_ELECTORAL_14_HIGH",
        "G6_SYNTH_IRREG_40",
    ]

    rng = np.random.default_rng(42)
    for d in designs:
        assert d.t_years.dtype == np.float64 and d.t_years.flags["C_CONTIGUOUS"]
        assert bool(np.all(np.diff(d.t_years) > 0.0))

        for name, fn in {**BIVARIATE_NULL_GENERATORS, **BIVARIATE_POSITIVE_GENERATORS}.items():
            for reg in ("GSJS", "MEAN_SE2"):
                smp = fn(d, reg, rng)
                assert smp.X_clean.dtype == np.float64 and smp.X_clean.flags["C_CONTIGUOUS"], name
                assert smp.X_obs.dtype == np.float64 and smp.X_obs.flags["C_CONTIGUOUS"], name
                assert smp.se_obs.dtype == np.float64 and smp.se_obs.flags["C_CONTIGUOUS"], name
                assert bool(np.all(np.isfinite(smp.X_clean))), name
                assert bool(np.all(np.isfinite(smp.X_obs))), name


def test_reversible_vs_irreversible_ou2d_probability_current() -> None:
    long_grid = GridDesign(
        design_id="LONG_TEST",
        family_archetype="TEST",
        clock_type="annual",
        t_years=np.arange(0.0, 2500.0, 0.25, dtype=np.float64),
        eta_opt_by_ch=(0.01, 0.01),
        eta_pes_by_ch=(0.05, 0.05),
        pair_mode="conjugate_2d",
    )
    rng = np.random.default_rng(12345)
    rev = generate_n5_ou2d_rev(long_grid, "CLEAN", rng)
    irrev = generate_n6_ou2d_irrev(long_grid, "CLEAN", rng)

    lz_rev = _discrete_signed_area_rate(rev.t_years, rev.X_clean)
    lz_irrev = _discrete_signed_area_rate(irrev.t_years, irrev.X_clean)

    assert abs(lz_rev) < 0.04, f"OU reversible debe tener corriente nula, obtuvo {lz_rev:.4f}"
    assert abs(lz_irrev) > 0.08, f"OU irreversible debe exhibir L_z != 0, obtuvo {lz_irrev:.4f}"
    assert irrev.truth.true_eigenvalues_imag == (0.0, 0.0)
    assert not irrev.truth.has_true_cycle
    assert irrev.truth.has_true_chirality


def test_positive_oscillators_analytical_period_and_chirality() -> None:
    dense = GridDesign(
        design_id="DENSE_TEST",
        family_archetype="TEST",
        clock_type="annual",
        t_years=np.arange(0.0, 100.0, 0.25, dtype=np.float64),
        eta_opt_by_ch=(0.01, 0.01),
        eta_pes_by_ch=(0.05, 0.05),
        pair_mode="conjugate_2d",
    )
    rng = np.random.default_rng(777)
    n_pad = 8192
    freqs = np.fft.rfftfreq(n_pad, d=0.25)
    valid = freqs >= (1.0 / 40.0)
    v_freqs = freqs[valid]

    for pid in ("P1_DAMPED", "P2_THERMOSTAT", "P3_HOPF"):
        avg_power = np.zeros_like(v_freqs)
        lz_vals = []
        true_T = None
        for _ in range(16):
            smp = BIVARIATE_POSITIVE_GENERATORS[pid](dense, "CLEAN", rng, r_cycles=12.0)
            true_T = smp.truth.true_period_yr
            lz_vals.append(_discrete_signed_area_rate(smp.t_years, smp.X_clean))
            x = smp.X_clean[:, 0] - float(np.mean(smp.X_clean[:, 0]))
            win = np.hanning(x.size)
            power = np.abs(np.fft.rfft(x * win, n=n_pad)) ** 2
            avg_power += power[valid]

        assert float(np.mean(lz_vals)) > 0.05, f"{pid} debe rotar en sentido antihorario (L_z > 0)"
        best_f = float(v_freqs[int(np.argmax(avg_power))])
        est_T = 1.0 / best_f
        assert true_T is not None
        rel_err = abs(est_T - true_T) / true_T
        assert rel_err < 0.06, f"{pid}: T PSD {est_T:.2f} vs analítico {true_T:.2f}"


def test_p6_bounded_saturation_and_p8_horseshoe_geometry() -> None:
    g1 = default_six_archetypes()[0]
    rng = np.random.default_rng(999)

    p6 = generate_p6_bounded_logit(g1, "GSJS", rng)
    assert float(np.min(p6.X_obs)) >= 0.0 and float(np.max(p6.X_obs)) <= 1.0
    b_mass = float(np.mean((p6.X_clean[:, 0] <= 0.10) | (p6.X_clean[:, 0] >= 0.90)))
    assert b_mass > 0.25, f"P6 debe tener Boundary_Mass > 0.25, obtuvo {b_mass:.3f}"

    dense = GridDesign(
        design_id="HORSE_DENSE",
        family_archetype="TEST",
        clock_type="annual",
        t_years=np.arange(0.0, 120.0, 0.25, dtype=np.float64),
        eta_opt_by_ch=(0.01, 0.01),
        eta_pes_by_ch=(0.05, 0.05),
    )
    p8 = generate_p8_horseshoe(dense, "CLEAN", rng, kappa=1.8)
    i_col, p_col = p8.X_clean[:, 0], p8.X_clean[:, 1]
    coeffs = np.polyfit(i_col, p_col, deg=2)
    est_kappa = 2.0 * float(coeffs[0])
    assert abs(est_kappa - 1.8) < 0.25, f"Curvatura estimada {est_kappa:.2f} lejos de 1.8"

    # En (I, P) la herradura simétrica cancela L_z frente al plano cinemático (I, -dI/dt)
    lz_ip = abs(_discrete_signed_area_rate(dense.t_years, p8.X_clean))
    di_dt = np.gradient(i_col, dense.t_years)
    kin = np.column_stack((i_col, -di_dt / np.std(di_dt)))
    lz_kin = abs(_discrete_signed_area_rate(dense.t_years, kin))
    assert lz_ip < 0.25 * lz_kin


def test_panel_kuramoto_vs_uncoupled_and_clopper_pearson() -> None:
    g1 = default_six_archetypes()[0]
    rng = np.random.default_rng(2026)
    p_null = generate_n7_common_driver(g1, "CLEAN", rng, common_weight=0.0)
    p_sync = generate_p7_kuramoto_sync(g1, "CLEAN", rng, coupling_k=1.5)

    def _mean_r_kinematic(X_pan: np.ndarray, t: np.ndarray) -> float:
        m_cnt, n_len, _ = X_pan.shape
        thetas = np.empty((m_cnt, n_len), dtype=np.float64)
        for c in range(m_cnt):
            ic = X_pan[c, :, 0]
            ic = (ic - np.mean(ic)) / (np.std(ic) + 1e-12)
            vi = np.gradient(ic, t)
            vi = vi / (np.std(vi) + 1e-12)
            thetas[c] = np.arctan2(-vi, ic)
        r_t = np.abs(np.mean(np.exp(1j * thetas), axis=0))
        return float(np.mean(r_t))

    r_null = _mean_r_kinematic(p_null.X_panel_clean, g1.t_years)
    r_sync = _mean_r_kinematic(p_sync.X_panel_clean, g1.t_years)
    assert r_sync > r_null + 0.20, f"Kuramoto sincronizado ({r_sync:.3f}) debe superar nulo ({r_null:.3f})"

    lo, hi = clopper_pearson_ci(30, 1000)
    assert 0.02 < lo < 0.03 < hi < 0.045
