"""Tests del barrido extendido de sensibilidad y cota pesimista `MEAN_SE2` — `Gate 2 v2.0` (`W2-A`)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from politopus.io_utils import sha256_file
from politopus.runners.run_gate2_sensitivity_v20 import (
    N10_PARAMETRIC_POINTS,
    Q6_WINDOW_SWEEP_GRID,
    TAU_HALF_SWEEP_GRID,
    _derive_seed,
    build_inmemory_zoh_stock_from_d8,
    render_gate2_sensitivity_v20_markdown,
)
from politopus.runners.run_gate2_v20 import (
    AUTHORIZED_G2_S1_COUNTRIES,
    iter_authorized_gate2_v20_tensors,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_inmemory_zoh_deconvolution_matches_native_gbr_d3_channel() -> None:
    """Verifica deconvolución ZOH causal exacta en memoria (`corr > 0.9999`) sobre `GBR S1_DEV <= 1995`."""
    tensors = iter_authorized_gate2_v20_tensors(project_root=REPO_ROOT)
    assert max(int(np.max(ts.year_ref)) for ts in tensors) <= 1995
    assert set(ts.country_iso3 for ts in tensors) <= AUTHORIZED_G2_S1_COUNTRIES

    by_id = {ts.tensor_id: ts for ts in tensors}
    gbr = by_id["GBR_GBR_POLICY_MOOD_ANNUAL_S1DEV_S1"]
    assert gbr.t_years.size == 51

    d8_raw = gbr.X_raw[:, gbr.channel_names.index("cab_exp_stock_ann_d8yr")]
    i_d3 = gbr.channel_names.index("cab_exp_stock_ann_d3yr")
    d3_native_raw = gbr.X_raw[:, i_d3]
    d3_native_unbounded = gbr.X[:, i_d3]

    u3, r3, logit3, bmass3 = build_inmemory_zoh_stock_from_d8(gbr.t_years, d8_raw, tau_half_yr=3.0)
    corr = float(np.corrcoef(r3, d3_native_raw)[0, 1])
    assert corr > 0.9999
    assert float(np.max(np.abs(r3 - d3_native_raw))) < 0.01
    native_m6_logit = not bool(np.allclose(d3_native_unbounded, d3_native_raw, atol=1e-7))
    assert logit3 is (bmass3 > 0.10)
    assert logit3 is native_m6_logit
    assert u3.dtype == np.float64 and u3.flags["C_CONTIGUOUS"]

    u12, r12, logit12, bmass12 = build_inmemory_zoh_stock_from_d8(gbr.t_years, d8_raw, tau_half_yr=12.0)
    assert logit12 is False and bmass12 == 0.0
    assert np.allclose(u12, r12)


def test_sensitivity_constants_and_blake2b_seed_determinism() -> None:
    """Verifica grillas contractuales de `W2-A` y determinismo estricto vía `blake2b`."""
    assert TAU_HALF_SWEEP_GRID == (1.0, 2.0, 3.0, 5.0, 8.0, 12.0)
    assert Q6_WINDOW_SWEEP_GRID == (6, 8, 10, 12, 16)
    assert len(N10_PARAMETRIC_POINTS) == 9

    g1 = _derive_seed(20261120, "W2A_B1_P6|G16|K=0.35|MEAN_SE2", 42)
    g2 = _derive_seed(20261120, "W2A_B1_P6|G16|K=0.35|MEAN_SE2", 42)
    assert np.array_equal(g1.standard_normal(10), g2.standard_normal(10))


def test_gate2_v20_sensitivity_sweep_full_artifacts_verified() -> None:
    """Verifica artefactos reales `--full` de `W2-A`, `LF`, ceguera `S2_OOS` e inmutabilidad."""
    assert not (REPO_ROOT / "docs" / "PREREGISTRO_v2.0_GLOBAL.json").exists()
    assert not (REPO_ROOT / "reports" / "gate3_stage2_global").exists()

    json_p = REPO_ROOT / "reports" / "gate2_v2_0" / "gate2_v2_0_sensitivity_sweep.json"
    md_p = REPO_ROOT / "reports" / "gate2_v2_0" / "gate2_v2_0_sensitivity_sweep.md"
    cal_p = REPO_ROOT / "reports" / "gate2_v2_0" / "gate2_v2_0_calibrated_thresholds.json"
    assert json_p.is_file() and md_p.is_file() and cal_p.is_file()

    raw_j = json_p.read_bytes()
    raw_m = md_p.read_bytes()
    assert b"\r\n" not in raw_j, "JSON debe estar en UTF-8 LF."
    assert b"\r\n" not in raw_m, "Markdown debe estar en UTF-8 LF."

    payload = json.loads(raw_j.decode("utf-8"))
    md_text = raw_m.decode("utf-8")
    assert render_gate2_sensitivity_v20_markdown(payload) == md_text

    assert payload["run_mode"] == "full"
    assert payload["s2_oos_files_opened_count"] == 0
    assert payload["s2_oos_tensors_accessed"] == 0
    assert payload["preregistro_v2_0_sealed"] is False

    # Bloque 1: 1,000 réplicas/celda MEAN_SE2 vs GSJS
    b1 = payload["block1_mean_se2_pessimistic_bound"]
    assert b1["n_replicates_per_cell"] == 1000
    assert len(b1["p6_kuramoto_cells"]) == 3
    assert len(b1["p5_csd_cells"]) == 4

    summ = payload["summary"]
    assert summ["b1_q2_k015_mean_se2"] <= summ["b1_q2_k035_mean_se2"] <= summ["b1_q2_k060_mean_se2"]
    assert summ["b1_q2_k060_mean_se2"] >= 0.85

    # Bloque 2: Barrido tau_1/2 en S1_DEV <= 1995
    b2 = payload["block2_tau_half_s1dev_sweep"]
    assert b2["max_year_ref_loaded"] <= 1995
    assert b2["s2_oos_tensors_accessed"] == 0
    assert b2["gbr_d3_deconvolution_pearson_r"] > 0.9999
    assert len(b2["rows"]) == 30
    assert summ["b2_gbr_mood_tau3_abs_log_ratio"] <= summ["b2_gbr_mood_tau8_abs_log_ratio"]

    # Bloque 3: Ventana Q6 W in {6, 8, 10, 12, 16}
    b3 = payload["block3_q6_window_robustness"]
    assert b3["p5_n_replicates_per_window"] == 200
    w8_alerts = [
        r
        for r in b3["empirical_s1dev_all_rows"]
        if int(r["window_obs_requested"]) == 8 and bool(r["csd_alert_2d"])
    ]
    assert len(w8_alerts) == 0, "0 alertas espurias en ventana canónica W=8 sobre los 9 tensores Tipo A S1_DEV<=1995"
    assert (
        b3["empirical_s1dev_spurious_alerts_count"] / max(int(b3["empirical_s1dev_ok_evaluations"]), 1)
    ) <= 0.05, "Tasa multi-ventana en S1_DEV<=1995 debe permanecer <= alpha=0.05"
    assert summ["b3_g15_w6_max_lead_yr"] > summ["b3_g15_w8_max_lead_yr"] > summ["b3_g15_w16_max_lead_yr"]

    # Bloque 4: Mapa paramétrico N10_v2 (500 reps/punto en G9 vs G13)
    b4 = payload["block4_n10_v2_parametric_map"]
    assert b4["n_replicates_per_point"] == 500
    assert len(b4["points"]) == 9
    assert summ["b4_pure_zoh_g9_chir_fpr"] <= 0.045
    assert summ["b4_pure_zoh_g13_chir_fpr"] <= 0.045
    assert summ["b4_mean_excess_chir_fpr_g9_minus_g13"] > 0.0

    # Inmutabilidad de gate2_v2_0_calibrated_thresholds.json y de los 4 módulos v2.0
    cal_data = json.loads(cal_p.read_text(encoding="utf-8"))
    assert cal_data["n_replicates_per_cell"] == 1000
    for mod_rel, expected_sha in payload["additive_v20_engine_sha256"].items():
        assert sha256_file(REPO_ROOT / mod_rel) == expected_sha
        assert cal_data["additive_v20_engine_sha256"][mod_rel] == expected_sha
