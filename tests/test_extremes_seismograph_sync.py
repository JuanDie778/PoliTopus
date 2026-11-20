"""Pruebas de `extremes.py` (`H1c`), `seismograph.py` (`H1d`) y `sync.py` (`Kuramoto R(t)`)."""

from __future__ import annotations

import numpy as np
import pytest

from oracles import (
    default_six_archetypes,
    generate_n7_common_driver,
    generate_n8_monotone_coupled,
    generate_p7_kuramoto_sync,
    generate_p8_horseshoe,
)
from politopus.extremes import evaluate_extremes_curvature
from politopus.pipeline import analyze_oracle_panel, analyze_oracle_sample
from politopus.seismograph import CausalClassViolationError, evaluate_causal_seismograph


def test_extremes_detects_horseshoe_and_rejects_monotone_and_one_sided() -> None:
    rng = np.random.default_rng(707)
    g1 = default_six_archetypes()[0]

    # Positivo P8_HORSESHOE: debe detectar TANTO curvatura H1c COMO ciclo en (I, -dI/dt)
    p8 = generate_p8_horseshoe(g1, "GSJS", rng, kappa=2.0)
    full_p8 = analyze_oracle_sample(p8, rng=np.random.default_rng(708))
    assert full_p8["horseshoe_detected"] is True
    assert full_p8["extremes"]["lind_mehlum_two_poles"] is True
    assert full_p8["extremes"]["gamma_d2p_di2"] > 0.5
    assert full_p8["cycle_detected"] is True

    # Nulo monótono persistente N8_MONOTONE_COUPLED
    n8 = generate_n8_monotone_coupled(g1, "GSJS", rng)
    ext_n8 = evaluate_extremes_curvature(g1.t_years, n8.X_obs, rng=np.random.default_rng(709))
    assert ext_n8["horseshoe_detected"] is False

    # Exponencial convexa estrictamente monótona de un solo polo -> Lind-Mehlum debe rechazarla
    t = g1.t_years
    i_one_side = np.linspace(-2.0, 2.0, t.size) + 0.05 * rng.standard_normal(t.size)
    # P = exp(0.9 * I): convexa (d2P/dI2 > 0) pero monótona creciente en todo el rango!
    p_one_side = np.exp(0.9 * i_one_side)
    X_one = np.column_stack((i_one_side, p_one_side))
    ext_one = evaluate_extremes_curvature(t, X_one, rng=np.random.default_rng(710))
    assert ext_one["lind_mehlum_two_poles"] is False
    assert ext_one["horseshoe_detected"] is False


def test_seismograph_blocks_tipo_b_and_runs_causally_on_tipo_a() -> None:
    rng = np.random.default_rng(808)
    g4 = default_six_archetypes()[3]  # electoral Tipo A (N=16)
    X = rng.standard_normal((g4.n_obs, 2))

    with pytest.raises(CausalClassViolationError):
        evaluate_causal_seismograph(g4.t_years, X, causal_class="B", rng=rng)

    shocks = np.zeros(g4.n_obs, dtype=np.uint8)
    shocks[13] = 0b0010  # recesión interior en índice 13 -> debe cortar en [:13]
    res_a = evaluate_causal_seismograph(
        g4.t_years, X, causal_class="A", exog_shock_flag=shocks, rng=np.random.default_rng(809)
    )
    assert res_a["status"] == "OK"
    assert res_a["target_pre_crisis_year"] == round(float(g4.t_years[13]), 4)

    # Verificar causalidad estricta: alterar X[13:] en +1e6 no cambia ni un decimal del resultado
    X_future_mut = X.copy()
    X_future_mut[13:, :] += 1_000_000.0
    res_mut = evaluate_causal_seismograph(
        g4.t_years, X_future_mut, causal_class="A", exog_shock_flag=shocks, rng=np.random.default_rng(809)
    )
    assert res_a == res_mut


def test_kuramoto_synchronization_detects_coupled_horseshoe_panel() -> None:
    rng = np.random.default_rng(909)
    g1 = default_six_archetypes()[0]

    pan_sync = generate_p7_kuramoto_sync(g1, "GSJS", rng, coupling_k=1.4)
    res_sync = analyze_oracle_panel(pan_sync, rng=np.random.default_rng(910))
    assert res_sync["status"] == "OK"
    assert res_sync["sync_excess_detected"] is True
    assert res_sync["r_excess_over_q95"] > 0.0
    assert len(res_sync["loco_r_mean"]) == 5

    pan_indep = generate_n7_common_driver(g1, "GSJS", rng, common_weight=0.0)
    res_indep = analyze_oracle_panel(pan_indep, rng=np.random.default_rng(911))
    assert res_indep["r_mean_geometric"] < res_sync["r_mean_geometric"]
