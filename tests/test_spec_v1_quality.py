"""Tests unitarios de las métricas M1–M6 v1.0 (DATA_QUALITY_SPEC v1.0 §2)."""

from __future__ import annotations

import numpy as np

from etl.core.quality import (
    collapse_joint_locf_v1,
    evaluate_spell_quality_v1,
    m1_length_v1,
    m2_clock_v1,
    m5_snr_neff_1d_v1,
    m6_boundary_1d_v1,
)
from etl.core.timeaxis import parse_date_to_timeaxis


def test_m5_snr_hierarchy_and_neff_detrended_floor() -> None:
    # 1. Con se_t disponible en reloj electoral -> SNR positivo por measurement_se (no GSJS negativo)
    t_elec = np.linspace(1970.0, 2018.0, 13, dtype=np.float64)
    x_elec = np.array([-0.8, 0.7, -0.6, 0.9, -0.7, 0.8, -0.5, 0.6, -0.9, 0.7, -0.6, 0.8, -0.4], dtype=np.float64)
    se_elec = np.full_like(x_elec, 0.12)
    r_se = m5_snr_neff_1d_v1(t_elec, x_elec, se_elec)
    assert r_se["snr_method"] == "measurement_se"
    assert r_se["snr_status"] == "EVALUATED"
    assert r_se["snr_db"] is not None and r_se["snr_db"] > 10.0

    # 2. Sin se_t y mean(dt) > 1.0 -> NO_EVALUABLE (no rechaza falsamente)
    r_coarse = m5_snr_neff_1d_v1(t_elec, x_elec, None)
    assert r_coarse["snr_status"] == "NO_EVALUABLE"
    assert r_coarse["snr_db"] is None

    # 3. Sin se_t y mean(dt) <= 1.0 -> GSJS temporal
    t_ann = np.arange(1950.0, 2000.0, 1.0, dtype=np.float64)
    x_ann = np.sin(2.0 * np.pi * (t_ann - 1950.0) / 20.0)
    r_ann = m5_snr_neff_1d_v1(t_ann, x_ann, None)
    assert r_ann["snr_method"] == "gsjs_temporal"
    assert r_ann["snr_db"] is not None and r_ann["snr_db"] > 15.0

    # 4. Tendencia lineal fuerte + AR(1) alto -> detrending OLS y piso N_eff >= 2.0 con bandera
    t_tr = np.arange(1970.0, 1995.0, 1.0, dtype=np.float64)
    # Residuo muy persistente alrededor de tendencia lineal para forzar n_eff_raw < 2.0
    x_tr = 0.25 * (t_tr - 1970.0) + np.exp(-0.08 * (t_tr - 1970.0))
    r_floor = m5_snr_neff_1d_v1(t_tr, x_tr, np.full_like(x_tr, 0.05))
    assert r_floor["n_eff_used"] >= 2.0
    assert r_floor["neff_floor_applied"] is True


def test_m3_selective_collapse_preserves_vdem_and_collapses_step_hold() -> None:
    t = np.arange(2000.0, 2010.0, 1.0, dtype=np.float64)
    y = np.arange(2000, 2010, dtype=np.int32)
    # Ambos canales tienen meseta idéntica durante varios años
    x = np.array(
        [
            [0.2, 0.8], [0.2, 0.8], [0.2, 0.8], [0.2, 0.8], [0.5, 0.85],
            [0.5, 0.85], [0.5, 0.85], [-0.1, 0.82], [-0.1, 0.82], [0.3, 0.86],
        ],
        dtype=np.float64,
    )

    res_vdem = collapse_joint_locf_v1(t, y, x, step_hold_by_design=False)
    assert res_vdem["collapse_applied"] is False
    assert res_vdem["n_after_collapse"] == 10
    assert res_vdem["channel_step_warning"] is True

    res_dpi = collapse_joint_locf_v1(t, y, x, step_hold_by_design=True)
    assert res_dpi["collapse_applied"] is True
    assert res_dpi["n_after_collapse"] == 4


def test_m1_m2_m6_v1_thresholds_and_year_ref_without_end_year_drift() -> None:
    # ESP 1977-12-31 a 2025-12-31: 49 años anuales, Span = 48.0 -> ESPECTRAL en v1.0 y year_end == 2025
    t_list = []
    y_list = []
    for yr in range(1977, 2026):
        tv, yv, _ = parse_date_to_timeaxis(f"{yr}-12-31")
        t_list.append(tv)
        y_list.append(yv)

    t_arr = np.asarray(t_list, dtype=np.float64)
    y_arr = np.asarray(y_list, dtype=np.int32)
    assert int(y_arr[0]) == 1977 and int(y_arr[-1]) == 2025

    m1 = m1_length_v1(t_arr, clock="annual")
    assert m1["m1_tier"] == "ESPECTRAL"

    m2_bi = m2_clock_v1(np.array([1990.0, 1992.0, 1997.5], dtype=np.float64), clock="biennial")
    assert m2_bi["gap_limit_yr"] == 6.0 and m2_bi["m2_gap_pass"] is True

    # M6 al 10%: valores en 0.91 sobre [0, 1] ahora sí caen en la banda del 10% ([0.90, 1.00])
    v_pol = np.full(30, 0.91, dtype=np.float64)
    v_pol[:5] = 0.75
    s6, u_pol = m6_boundary_1d_v1(v_pol, (0.0, 1.0))
    assert s6["boundary_mass"] > 0.10
    assert s6["logit_applied"] is True
    assert np.all(np.isfinite(u_pol)) and float(np.max(u_pol)) > 2.0

    # Verificación integral evaluate_spell_quality_v1 con year_start/year_end exactos
    poly_series = 0.91 + 0.015 * np.cos(np.linspace(0.0, 5.0, len(t_arr)))
    poly_series[:8] = np.linspace(0.74, 0.86, 8)
    x2 = np.column_stack([np.sin(np.linspace(0.0, 6.0, len(t_arr))), poly_series])
    se2 = np.full_like(x2, 0.02)
    fl2 = np.zeros(len(t_arr), dtype=np.uint8)
    metrics, _ = evaluate_spell_quality_v1(
        t_arr,
        y_arr,
        x2,
        se2,
        fl2,
        clock="annual",
        step_hold_by_design=False,
        channel_names=("ideol", "poly"),
        channel_bounds=(None, (0.0, 1.0)),
        causal_class="B",
        causal_note="test",
        ideology_kind="dynamic",
        is_ideology_primary=True,
        se_kind="posterior_sd",
    )
    assert metrics["year_start"] == 1977
    assert metrics["year_end"] == 2025
    assert metrics["verdict"] == "ESPECTRAL"
