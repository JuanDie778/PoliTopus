"""Tests de validez convergente inter-fuente y puente trans-reloj sin auto-bloqueo de LatAm (Spec v1.0 §3.1)."""

from __future__ import annotations

import numpy as np

from etl.core.convergence import evaluate_series_convergence


def test_electoral_peer_convergence_validated_and_failed() -> None:
    t_a = np.array([1978.2, 1982.8, 1986.5, 1989.8, 1993.4, 1996.2, 2000.2, 2004.2, 2008.2], dtype=np.float64)
    y_a = np.array([1978, 1982, 1986, 1989, 1993, 1996, 2000, 2004, 2008], dtype=np.int32)
    v_a = np.array([-0.5, -0.8, -0.4, -0.2, 0.1, 0.5, 0.7, -0.3, -0.4], dtype=np.float64)

    # Misma elección dentro de +-5 días con correlación alta
    t_b = t_a + 3.0 / 365.25
    v_b = 18.0 * v_a + 1.5

    res_ok = evaluate_series_convergence(
        country_iso3="ESP",
        target_source_id="vparty_election",
        target_clock="electoral",
        target_t_years=t_a,
        target_year_ref=y_a,
        target_values=v_a,
        target_ideology_kind="dynamic",
        electoral_peers=[
            {"source_id": "marpor_mpds", "ideology_kind": "dynamic", "t_years": t_b, "year_ref": y_a, "values": v_b}
        ],
    )
    assert res_ok["convergence_status"] == "CONVERGENT_VALIDATED"
    assert res_ok["validation_mode"] == "ELECTORAL_PEER"
    assert res_ok["n_overlap"] == 9
    assert res_ok["primary_allowed"] is True

    # Correlación invertida (tipo Tony Blair estático) con n >= 8 -> CONSTRUCT_FAILED
    res_fail = evaluate_series_convergence(
        country_iso3="GBR",
        target_source_id="broken_elec",
        target_clock="electoral",
        target_t_years=t_a,
        target_year_ref=y_a,
        target_values=-v_a,
        target_ideology_kind="dynamic",
        electoral_peers=[
            {"source_id": "vparty_election", "ideology_kind": "dynamic", "t_years": t_b, "year_ref": y_a, "values": v_a}
        ],
    )
    assert res_fail["convergence_status"] == "CONSTRUCT_FAILED"
    assert res_fail["primary_allowed"] is False


def test_latam_cross_clock_bridge_and_single_electoral_source_label() -> None:
    t_el = np.linspace(1974.3, 2018.3, 12, dtype=np.float64)
    y_el = np.array([1974, 1978, 1982, 1986, 1990, 1994, 1998, 2002, 2006, 2010, 2014, 2018], dtype=np.int32)
    v_el = np.sin(np.linspace(0.0, 4.5, 12))

    y_ann = np.arange(1970, 2025, dtype=np.int32)
    v_ann = np.interp(y_ann.astype(np.float64), y_el.astype(np.float64), v_el)

    # Sin par electoral con n >= 8, pero converge contra V-Dem anual en años electorales -> CONVERGENT_VALIDATED
    res_bridge = evaluate_series_convergence(
        country_iso3="CRI",
        target_source_id="vparty_election",
        target_clock="electoral",
        target_t_years=t_el,
        target_year_ref=y_el,
        target_values=v_el,
        target_ideology_kind="dynamic",
        electoral_peers=[],
        annual_vdem_peer={"source_id": "vdem_annual", "year_ref": y_ann, "values": v_ann, "ideology_axis": "economic_lr"},
    )
    assert res_bridge["convergence_status"] == "CONVERGENT_VALIDATED"
    assert res_bridge["validation_mode"] == "ANNUAL_CROSS_CLOCK"
    assert res_bridge["electoral_peer_status"] == "SINGLE_ELECTORAL_SOURCE"
    assert res_bridge["primary_allowed"] is True

    # Con muestra pequeña (< 8) y sin otro par electoral -> SINGLE_ELECTORAL_SOURCE (no CONSTRUCT_FAILED)
    res_single = evaluate_series_convergence(
        country_iso3="PAN",
        target_source_id="vparty_election",
        target_clock="electoral",
        target_t_years=t_el[:5],
        target_year_ref=y_el[:5],
        target_values=v_el[:5],
        target_ideology_kind="dynamic",
        electoral_peers=[],
        annual_vdem_peer={"source_id": "vdem_annual", "year_ref": y_el[:5], "values": v_el[:5]},
    )
    assert res_single["convergence_status"] == "SINGLE_ELECTORAL_SOURCE"
    assert res_single["primary_allowed"] is True


def test_vdem_ideol_prioritizes_economic_peers_and_avoids_cross_axis_failure() -> None:
    yrs_ann = np.arange(1999, 2025, dtype=np.int32)
    t_ann = yrs_ann.astype(np.float64) + 0.5
    v_econ = np.linspace(-0.6, 0.8, len(yrs_ann))

    yrs_el = np.array([1999, 2002, 2006, 2010, 2014, 2018, 2020, 2023, 2024], dtype=np.int32)
    t_el = yrs_el.astype(np.float64) + 0.4
    v_lrecon = np.interp(yrs_el.astype(np.float64), yrs_ann.astype(np.float64), v_econ)
    # Eje general/cultural diverge negativamente (ej. derecha TAN intervencionista)
    v_lrgen_cultural = -v_lrecon

    res_prio = evaluate_series_convergence(
        country_iso3="SWE",
        target_source_id="vdem_annual",
        target_clock="annual",
        target_t_years=t_ann,
        target_year_ref=yrs_ann,
        target_values=v_econ,
        target_ideology_kind="dynamic",
        target_ideology_axis="economic_lr",
        electoral_peers=[
            {
                "source_id": "ches_eu_trend",
                "ideology_kind": "dynamic",
                "ideology_axis": "general_lr",
                "t_years": t_el,
                "year_ref": yrs_el,
                "values": v_lrgen_cultural,
            },
            {
                "source_id": "ches_lrecon",
                "ideology_kind": "dynamic",
                "ideology_axis": "economic_lr",
                "t_years": t_el,
                "year_ref": yrs_el,
                "values": v_lrecon,
            },
        ],
    )
    assert res_prio["convergence_status"] == "CONVERGENT_VALIDATED"
    assert res_prio["matched_peer_id"] == "ches_lrecon"
    assert res_prio["primary_allowed"] is True

    # Si solo existe un par cultural general_lr divergente, NO debe marcarse CONSTRUCT_FAILED
    res_cross_only = evaluate_series_convergence(
        country_iso3="HUN",
        target_source_id="vdem_annual",
        target_clock="annual",
        target_t_years=t_ann,
        target_year_ref=yrs_ann,
        target_values=v_econ,
        target_ideology_kind="dynamic",
        target_ideology_axis="economic_lr",
        electoral_peers=[
            {
                "source_id": "ches_eu_trend",
                "ideology_kind": "dynamic",
                "ideology_axis": "general_lr",
                "t_years": t_el,
                "year_ref": yrs_el,
                "values": v_lrgen_cultural,
            }
        ],
    )
    assert res_cross_only["convergence_status"] == "SINGLE_ELECTORAL_SOURCE"
    assert res_cross_only["validation_mode"] == "CROSS_AXIS_NOT_COMPARABLE"
    assert res_cross_only["primary_allowed"] is True
