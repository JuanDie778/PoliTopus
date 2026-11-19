"""Tests deterministas de las métricas M1–M6 y del corte de spells."""

from __future__ import annotations

import math
import numpy as np

from etl.pilot.quality import (
    collapse_joint_locf,
    compute_linear_artifact_ratio_1d,
    m1_length,
    m2_clock,
    m3_purity,
    m5_snr_neff_1d,
    m6_boundary_1d,
    smithson_verkuilen_logit,
)
from etl.pilot.spells import split_spells


def test_joint_locf_collapse_both_channels_flat() -> None:
    # Escalón cada 4 años repetido anualmente en AMBOS canales (40 años -> 10 elecciones reales)
    years = np.arange(1960, 2000, dtype=np.float64)
    step_idx = np.arange(len(years)) // 4
    ch0 = np.sin(step_idx * 0.7)
    ch1 = np.cos(step_idx * 0.5)
    x = np.column_stack((ch0, ch1))

    res = collapse_joint_locf(years, x)
    assert res["collapse_applied"] is True
    assert res["n_raw"] == 40
    assert res["n_after_collapse"] == 10
    assert np.allclose(res["t_years"], np.arange(1960, 2000, 4, dtype=np.float64))


def test_joint_locf_does_not_collapse_when_only_one_channel_is_flat() -> None:
    # Canal 0 en escalón LOCF (75% plano), pero Canal 1 varía cada año -> NO debe colapsar nada
    years = np.arange(1980, 2020, dtype=np.float64)
    ch0 = (np.arange(len(years)) // 4).astype(np.float64)
    ch1 = np.linspace(0.1, 0.9, len(years)) + 0.02 * np.sin(years)
    x = np.column_stack((ch0, ch1))

    res = collapse_joint_locf(years, x)
    assert res["flatline_ratio_by_channel"][0] > 0.70
    assert res["joint_flatline_ratio"] == 0.0
    assert res["collapse_applied"] is False
    assert res["n_after_collapse"] == len(years)
    assert np.array_equal(res["t_years"], years)


def test_linear_artifact_detection_vs_locf() -> None:
    t = np.arange(1950, 1980, dtype=np.float64)
    ramp = 0.25 * t - 480.0
    assert compute_linear_artifact_ratio_1d(t, ramp) == 1.0

    x_ramp = np.column_stack((ramp, ramp * 2.0))
    m3 = m3_purity(t, x_ramp)
    assert m3["m3_pass"] is False


def test_split_spells_on_gap_and_regime_break() -> None:
    # Serie anual 1920..2000 con interrupción de régimen 1939..1976 (caso tipo ESP) y brecha > 3 años
    t = np.array(
        list(range(1931, 1937)) + list(range(1977, 1990)) + list(range(1995, 2005)),
        dtype=np.float64,
    )
    reg_ok = np.ones(len(t), dtype=bool)
    spells = split_spells(t, gap_limit_yr=3.0, regime_ok=reg_ok)
    assert len(spells) == 3
    assert np.allclose(t[spells[0]], np.arange(1931, 1937, dtype=np.float64))
    assert np.allclose(t[spells[1]], np.arange(1977, 1990, dtype=np.float64))
    assert np.allclose(t[spells[2]], np.arange(1995, 2005, dtype=np.float64))

    # Incluso con paso anual continuo, un False intermedio en regime_ok corta el spell sin puentear
    t_cont = np.arange(1970, 1985, dtype=np.float64)
    reg_mid_break = t_cont != 1976.0
    sp_reg = split_spells(t_cont, gap_limit_yr=5.0, regime_ok=reg_mid_break)
    assert len(sp_reg) == 2
    assert t_cont[sp_reg[0]][-1] == 1975.0
    assert t_cont[sp_reg[1]][0] == 1977.0


def test_bretherton_neff_and_gsjs_snr() -> None:
    rng = np.random.default_rng(42)
    t = np.arange(0.0, 200.0, 1.0, dtype=np.float64)
    # Señal suave muy autocorrelacionada + ruido pequeño
    sig = np.sin(t / 12.0) + 0.02 * rng.standard_normal(len(t))
    out = m5_snr_neff_1d(t, sig)
    assert out["snr_db"] > 20.0
    rho_c = min(max(out["rho1"], 0.0), 0.98)
    expected_neff = len(t) * (1.0 - rho_c) / (1.0 + rho_c)
    assert math.isclose(out["n_eff"], round(expected_neff, 2), abs_tol=0.05)


def test_smithson_verkuilen_logit_finite_at_exact_bounds() -> None:
    x = np.array([0.0, 0.01, 0.5, 0.99, 1.0], dtype=np.float64)
    u = smithson_verkuilen_logit(x, 0.0, 1.0)
    assert np.all(np.isfinite(u))
    assert u[0] < u[2] < u[-1]

    info, u_m6 = m6_boundary_1d(x, (0.0, 1.0))
    assert info["boundary_mass"] == 0.8
    assert info["logit_applied"] is True
    assert np.allclose(u, u_m6)


def test_m1_and_m2_classifications() -> None:
    t_uni = np.arange(1900.0, 1965.0, 1.0, dtype=np.float64)
    assert m1_length(t_uni)["m1_tier"] == "ESPECTRAL"
    assert m2_clock(t_uni)["grid_class"] == "uniform"

    t_irr = np.array([1977.4, 1979.2, 1982.8, 1986.5, 1989.8, 1993.4, 1996.2, 2000.2, 2004.2, 2008.2, 2011.9, 2015.9], dtype=np.float64)
    assert m1_length(t_irr)["m1_tier"] == "PANEL"
    assert m2_clock(t_irr)["grid_class"] == "irregular"
