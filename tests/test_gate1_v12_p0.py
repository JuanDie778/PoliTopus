"""Tests unitarios de regresión para los dos defectos [P0] cerrados en Gate 1 v1.2a.

- P0-1 (etl/core/quality.py): evaluar `n < 4 -> insufficient_n` antes de las ramas de reloj/paso,
  y enrutar `clock in {'annual', 'quarterly'}` (o `mean_dt <= 1.05`) a `gsjs_temporal` para
  evitar que años bisiestos (`mean_dt = 1.00000125`) o tramos `n = 3` caigan en `irt_level_se_only`.
- P0-2 (etl/core/convergence.py): verificar inversión severa de signo (`r <= -0.35`, `n >= 8`)
  contra cualquier par continuo en el mismo eje ANTES de permitir que un par ordinal
  `corroborative_only=True` (`DPI`) otorgue `CONVERGENT_VALIDATED` (caso HUN).
"""

from __future__ import annotations

import numpy as np

from etl.core.convergence import evaluate_series_convergence
from etl.core.quality import evaluate_spell_quality_v1, m5_snr_neff_1d_v1


def test_p0_1_m5_n_lt_4_precedes_irt_and_clock_routing() -> None:
    t3 = np.array([1945.5, 1946.5, 1947.5], dtype=np.float64)
    x3 = np.array([-0.4, 0.1, 0.5], dtype=np.float64)
    se3 = np.array([0.2, 0.2, 0.2], dtype=np.float64)

    for sem in ("irt_level_se", "sampling_error", "none"):
        res = m5_snr_neff_1d_v1(t3, x3, se3, se_semantics=sem, clock="annual")
        assert res["snr_status"] == "NO_EVALUABLE"
        assert res["snr_method"] == "insufficient_n"
        assert res["irt_level_se_only"] is False


def test_p0_1_m5_leap_year_annual_and_quarterly_route_to_gsjs() -> None:
    # Simular deriva bisiesta en anclaje de fin de año (mean_dt > 1.0 + 1e-6, ej. 1925..1928)
    t_leap = np.array([1925.99863014, 1926.99863014, 1927.99863014, 1928.99863388], dtype=np.float64)
    assert float(np.mean(np.diff(t_leap))) > 1.0 + 1e-6
    x_leap = np.array([0.32, 0.36, 0.41, 0.39], dtype=np.float64)
    se_irt = np.full_like(x_leap, 0.08)

    res_leap = m5_snr_neff_1d_v1(t_leap, x_leap, se_irt, se_semantics="irt_level_se", clock="annual")
    assert res_leap["snr_status"] == "EVALUATED"
    assert res_leap["snr_method"] == "gsjs_temporal"
    assert res_leap["irt_level_se_only"] is False

    # Malla trimestral sin se_t también debe evaluarse por GSJS temporal
    t_qtr = 1960.0 + (np.arange(40, dtype=np.float64) + 0.5) / 4.0
    x_qtr = 0.6 * np.sin(2.0 * np.pi * (t_qtr - 1960.0) / 8.0)
    res_qtr = m5_snr_neff_1d_v1(t_qtr, x_qtr, None, se_semantics="none", clock="quarterly")
    assert res_qtr["snr_status"] == "EVALUATED"
    assert res_qtr["snr_method"] == "gsjs_temporal"

    # Control no-regresión v1.1: malla electoral gruesa con irt_level_se sigue en irt_level_se_only
    t_elec = np.linspace(1970.5, 2018.5, 13, dtype=np.float64)
    x_elec = np.sin(np.linspace(0.0, 5.0, 13))
    res_el = m5_snr_neff_1d_v1(t_elec, x_elec, np.full(13, 0.4), se_semantics="irt_level_se", clock="electoral")
    assert res_el["snr_status"] == "NO_EVALUABLE"
    assert res_el["snr_method"] == "irt_level_se_only"
    assert res_el["irt_level_se_only"] is True

    # Verificar que evaluate_spell_quality_v1 propaga clock hacia M5
    y_leap = np.array([1925, 1926, 1927, 1928], dtype=np.int32)
    q_met, _ = evaluate_spell_quality_v1(
        t_leap,
        y_leap,
        np.column_stack([x_leap, x_leap * 0.8 + 0.1]),
        np.full((4, 2), 0.08, dtype=np.float64),
        np.zeros(4, dtype=np.uint8),
        clock="annual",
        step_hold_by_design=False,
        channel_names=("c0", "c1"),
        channel_bounds=(None, None),
        causal_class="B",
        causal_note="test",
        ideology_kind="none",
        is_ideology_primary=False,
        se_kind="posterior_sd",
        se_semantics="irt_level_se",
    )
    assert q_met["m5"]["by_channel"]["c0"]["snr_method"] == "gsjs_temporal"


def test_p0_2_convergence_hun_inversion_blocks_dpi_corroboration() -> None:
    # Réplica exacta de la geometría HUN:
    # - vparty_election (electoral, economic_lr) tiene r = +0.54 con DPI ordinal (corroborative_only=True)
    #   pero r = -0.72 con vdem_annual (continuo, economic_lr) en n = 8 elecciones.
    yrs_el = np.array([1990, 1994, 1998, 2002, 2006, 2010, 2014, 2018], dtype=np.int32)
    t_el = yrs_el.astype(np.float64) + 0.30
    v_vparty = np.array([0.10, -0.35, 0.25, -0.20, -0.30, 0.55, 0.65, 0.70], dtype=np.float64)
    v_dpi = np.array([1.0, -1.0, 1.0, -1.0, -1.0, 1.0, 1.0, 1.0], dtype=np.float64)

    yrs_ann = np.arange(1990, 2020, dtype=np.int32)
    t_ann = yrs_ann.astype(np.float64) + 0.50
    # Serie continua anual invertida frente a v_vparty (estatismo Fidesz vs retórica derecha)
    v_vdem = np.interp(yrs_ann.astype(np.float64), yrs_el.astype(np.float64), -0.9 * v_vparty)

    dpi_peer = {
        "source_id": "dpi_2020",
        "ideology_kind": "dynamic",
        "ideology_axis": "economic_lr",
        "corroborative_only": True,
        "t_years": yrs_ann.astype(np.float64) + 0.5,
        "year_ref": yrs_ann,
        "values": np.interp(yrs_ann.astype(np.float64), yrs_el.astype(np.float64), v_dpi),
    }
    vdem_peer = {
        "source_id": "vdem_annual",
        "ideology_kind": "dynamic",
        "ideology_axis": "economic_lr",
        "t_years": t_ann,
        "year_ref": yrs_ann,
        "values": v_vdem,
    }
    vparty_peer = {
        "source_id": "vparty_election",
        "ideology_kind": "dynamic",
        "ideology_axis": "economic_lr",
        "t_years": t_el,
        "year_ref": yrs_el,
        "values": v_vparty,
    }

    # 1. Caso electoral (HUN VPARTY_ELECTION): inversión severa con vdem_annual bloquea rescate DPI
    res_vp = evaluate_series_convergence(
        country_iso3="HUN",
        target_source_id="vparty_election",
        target_clock="electoral",
        target_t_years=t_el,
        target_year_ref=yrs_el,
        target_values=v_vparty,
        target_ideology_kind="dynamic",
        target_ideology_axis="economic_lr",
        electoral_peers=[dpi_peer],
        annual_vdem_peer=vdem_peer,
    )
    assert res_vp["convergence_status"] == "CONSTRUCT_FAILED"
    assert res_vp["primary_allowed"] is False
    assert res_vp["matched_peer_id"] == "vdem_annual"
    assert res_vp["pearson_r"] is not None and res_vp["pearson_r"] <= -0.35

    # 2. Caso anual simétrico: si vdem_annual concordase con DPI pero invirtiese contra vparty continuo -> CONSTRUCT_FAILED
    dpi_inverted = dict(dpi_peer)
    dpi_inverted["values"] = -dpi_peer["values"]
    res_ann = evaluate_series_convergence(
        country_iso3="HUN",
        target_source_id="vdem_annual",
        target_clock="annual",
        target_t_years=t_ann,
        target_year_ref=yrs_ann,
        target_values=v_vdem,
        target_ideology_kind="dynamic",
        target_ideology_axis="economic_lr",
        electoral_peers=[vparty_peer, dpi_inverted],
    )
    assert res_ann["convergence_status"] == "CONSTRUCT_FAILED"
    assert res_ann["primary_allowed"] is False
    assert res_ann["matched_peer_id"] == "vparty_election"

    # 3. Control positivo: cuando el par continuo NO tiene inversión severa (ej. r = +0.15 subumbral),
    #    DPI sí puede corroborar y elevar a CONVERGENT_VALIDATED.
    v_vdem_mild = np.array([0.2, -0.1, -0.2, 0.1, 0.0, 0.15, -0.05, 0.25], dtype=np.float64)
    vdem_mild_peer = dict(vdem_peer)
    vdem_mild_peer["values"] = np.interp(yrs_ann.astype(np.float64), yrs_el.astype(np.float64), v_vdem_mild)
    res_ok = evaluate_series_convergence(
        country_iso3="CRI",
        target_source_id="vparty_election",
        target_clock="electoral",
        target_t_years=t_el,
        target_year_ref=yrs_el,
        target_values=v_vparty,
        target_ideology_kind="dynamic",
        target_ideology_axis="economic_lr",
        electoral_peers=[dpi_peer],
        annual_vdem_peer=vdem_mild_peer,
    )
    assert res_ok["convergence_status"] == "CONVERGENT_VALIDATED"
    assert res_ok["validation_mode"] == "CORROBORATED_ORDINAL_DPI"
    assert res_ok["primary_allowed"] is True
