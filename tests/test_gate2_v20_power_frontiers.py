"""Tests de fronteras de potencia positiva `Gate 2 v2.0` y benchmark frente a baselines clásicos (`W1-A`)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest

from oracles.positives_v2 import (
    P5_CSD_INTENSITY_ENDPOINTS,
    TARGET_ZETA_EFF_V2,
    generate_p2_thermostat_v2_scaled,
    generate_p5_critical_slowing_down,
    generate_p5b_hopf_critical_slowing_down,
    generate_p6_kuramoto_wdi_coupled,
    generate_p7_cloglog_era_acceleration,
    generate_p8_panel_horseshoe_regimes,
    p2_thermostat_v2_matrices,
)
from oracles.sampling_v2 import default_v20_archetypes
from politopus.io_utils import sha256_file
from politopus.panel_fe_v2 import (
    evaluate_q5_driscoll_kraay_two_step,
    fit_cloglog_panel_fe_enp,
)
from politopus.runners.run_gate2_power_v20 import (
    _derive_seed,
    evaluate_classic_scheffer_1d_baselines,
    evaluate_naive_quadratic_ols_panel,
    render_gate2_power_v20_markdown,
    wilson_ci_95,
)
from politopus.seismograph_v2 import evaluate_causal_seismograph_v2
from politopus.sync_v2 import evaluate_kuramoto_wdi_triple_shield_v2

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_p2_thermostat_v2_preserved_intact() -> None:
    """Verifica que `p2_thermostat_v2_matrices` y `generate_p2_thermostat_v2_scaled` permanecen intactos."""
    m50 = p2_thermostat_v2_matrices(50.0, r_cycles=3.2)
    assert abs(float(m50["zeta_eff"]) - TARGET_ZETA_EFF_V2) < 1e-12
    g13 = {d.design_id: d for d in default_v20_archetypes()}["G13_QUARTERLY_168_BAROMETER"]
    s = generate_p2_thermostat_v2_scaled(g13, "GSJS", np.random.default_rng(17))
    assert s.X_obs.shape == (168, 2)
    assert s.X_obs.dtype == np.float64 and s.X_obs.flags["C_CONTIGUOUS"]


def test_p5_critical_slowing_down_invariants_and_validation() -> None:
    """Verifica `generate_p5_critical_slowing_down` en 3 niveles de intensidad sobre `G13` y `G15`."""
    archs = {d.design_id: d for d in default_v20_archetypes()}
    for did in ("G13_QUARTERLY_168_BAROMETER", "G15_PARL_DYNAMIC_24"):
        des = archs[did]
        for inten, (exp_s, exp_e) in P5_CSD_INTENSITY_ENDPOINTS.items():
            samp = generate_p5_critical_slowing_down(
                des, "GSJS", np.random.default_rng(42), intensity=inten
            )
            assert samp.X_obs.shape == (des.n_obs, 2)
            assert np.all(np.isfinite(samp.X_obs))
            assert samp.truth.is_null is False
            assert samp.truth.true_eigenvalues_real == (exp_s, exp_e)
            assert float(samp.truth.extra["d_re_lambda_dt"]) > 0.0

    g15 = archs["G15_PARL_DYNAMIC_24"]
    s_strong = generate_p5_critical_slowing_down(g15, "GSJS", np.random.default_rng(99), intensity="strong")
    r_v2 = evaluate_causal_seismograph_v2(
        s_strong.t_years,
        s_strong.X_obs,
        family="MARPOR_CABINET_SUPPLY",
        causal_class="A",
        channel_causal_classes=("A", "A"),
        smoothing_causality="PURE_FORWARD_OR_CONTEMPORANEOUS",
        n_surrogates=29,
        rng=np.random.default_rng(99),
    )
    r_sch = evaluate_classic_scheffer_1d_baselines(
        s_strong.t_years, s_strong.X_obs[:, 0], n_surrogates=29, rng=np.random.default_rng(100)
    )
    assert r_v2["status"] == "OK"
    assert 0.0 <= float(r_sch["p_scheffer_raw_ou1d"]) <= 1.0
    assert 0.0 <= float(r_sch["p_scheffer_detrended_ou1d"]) <= 1.0

    with pytest.raises(ValueError):
        generate_p5_critical_slowing_down(g15, "GSJS", np.random.default_rng(1), intensity="unknown_level")
    with pytest.raises(ValueError):
        generate_p5_critical_slowing_down(
            g15, "GSJS", np.random.default_rng(1), re_lambda_start=-0.10, re_lambda_end=-0.50
        )


def test_p5b_hopf_critical_slowing_down_invariants_and_positive_tau() -> None:
    """Verifica `generate_p5b_hopf_critical_slowing_down` (`G13` y `G15`, `GSJS`/`MEAN_SE2`) y `tau_2d > 0` medio."""
    archs = {d.design_id: d for d in default_v20_archetypes()}
    for did in ("G13_QUARTERLY_168_BAROMETER", "G15_PARL_DYNAMIC_24"):
        des = archs[did]
        for reg in ("GSJS", "MEAN_SE2"):
            samp = generate_p5b_hopf_critical_slowing_down(des, reg, np.random.default_rng(701))
            assert samp.oracle_id == "P5b_HOPF_CRITICAL_SLOWING_DOWN"
            assert samp.X_obs.shape == (des.n_obs, 2)
            assert np.all(np.isfinite(samp.X_obs))
            assert samp.truth.is_null is False
            assert samp.truth.true_eigenvalues_real == (-0.60, -0.06)
            assert samp.truth.true_eigenvalues_imag == (-0.45, 0.45)
            assert float(samp.truth.extra["d_re_lambda_dt"]) > 0.0

    g13 = archs["G13_QUARTERLY_168_BAROMETER"]
    taus = []
    for k in range(16):
        s_hp = generate_p5b_hopf_critical_slowing_down(g13, "GSJS", np.random.default_rng(8100 + k))
        r_v2 = evaluate_causal_seismograph_v2(
            s_hp.t_years,
            s_hp.X_obs,
            family="EXEC_APPROVAL_QUARTERLY",
            causal_class="A",
            channel_causal_classes=("A", "A"),
            smoothing_causality="PURE_FORWARD_OR_CONTEMPORANEOUS",
            n_surrogates=19,
            rng=np.random.default_rng(8200 + k),
        )
        assert r_v2["status"] == "OK"
        taus.append(float(r_v2["tau_re_lambda_2d"]))
    assert float(np.mean(taus)) > 0.0

    with pytest.raises(ValueError):
        generate_p5b_hopf_critical_slowing_down(g13, "GSJS", np.random.default_rng(1), omega_rad_per_yr=-0.1)
    with pytest.raises(ValueError):
        generate_p5b_hopf_critical_slowing_down(
            g13, "GSJS", np.random.default_rng(1), re_lambda_start=-0.06, re_lambda_end=-0.60
        )


def test_p6_kuramoto_wdi_coupled_hygiene_and_shield_execution() -> None:
    """Verifica `generate_p6_kuramoto_wdi_coupled` (`K in {0.15, 0.35, 0.60}`) e higiene OIT >= 1991."""
    g16 = {d.design_id: d for d in default_v20_archetypes()}["G16_GLOBAL_PANEL_47"]
    for k_val in (0.15, 0.35, 0.60):
        rng = np.random.default_rng(202)
        pan = generate_p6_kuramoto_wdi_coupled(g16, "GSJS", rng, n_countries=6, coupling_k=k_val)
        assert len(pan.entries) == 6
        assert pan.truth.is_null is False
        assert pan.truth.has_true_sync is True
        assert abs(float(pan.truth.true_kuramoto_k) - k_val) < 1e-9

        for iso, yr_map in pan.wdi_controls_by_country.items():
            assert iso.startswith("S")
            for yr, row in yr_map.items():
                if int(yr) < 1991:
                    assert math.isnan(float(row["wdi_unemp_ilo_pct"]))
                else:
                    assert math.isfinite(float(row["wdi_unemp_ilo_pct"]))

    pan_strong = generate_p6_kuramoto_wdi_coupled(
        g16, "GSJS", np.random.default_rng(77), n_countries=6, coupling_k=0.60
    )
    res = evaluate_kuramoto_wdi_triple_shield_v2(
        pan_strong.entries, pan_strong.wdi_controls_by_country, n_surrogates=39, rng=np.random.default_rng(78)
    )
    assert res["status"] == "OK"
    assert res["m_countries"] == 6
    assert float(res["r_wdi_masked"]) > 0.20


def test_p7_cloglog_era_acceleration_anti_blair_and_competitive_filter() -> None:
    """Verifica `generate_p7_cloglog_era_acceleration` (47 países, 564 regulares + caretaker + pacto COL)."""
    for b_era in (0.25, 0.45, 0.65):
        pan = generate_p7_cloglog_era_acceleration(
            np.random.default_rng(303), n_countries=47, episodes_per_country=12, beta_era_net=b_era
        )
        assert pan.n_countries == 47
        assert pan.n_regular_episodes == 564
        assert len(pan.episodes) == 564 + 15 + 3
        assert pan.truth.is_null is False

        col_fn = [r for r in pan.episodes if r["country_iso3"] == "COL" and r["constitutional_pact_turnover"]]
        assert len(col_fn) == 3
        assert all(r["cabinet_ideology_bloc_sign"] is None for r in col_fn)

    pan65 = generate_p7_cloglog_era_acceleration(
        np.random.default_rng(304), n_countries=47, episodes_per_country=12, beta_era_net=0.65
    )
    res = fit_cloglog_panel_fe_enp(
        pan65.episodes, n_permutations=39, n_boot=0, rng=np.random.default_rng(305)
    )
    assert res["status"] == "OK"
    assert res["n_competitive_episodes"] == 564
    assert res["n_excluded_caretaker"] == 15
    assert res["n_excluded_pact"] == 3


def test_p8_panel_horseshoe_regimes_and_naive_ols_contrast() -> None:
    """Verifica `generate_p8_panel_horseshoe_regimes` en `symmetric_two_pole` vs `monopolar_right`."""
    p_sym = generate_p8_panel_horseshoe_regimes(
        np.random.default_rng(404), mode="symmetric_two_pole", n_countries=18, n_years=30
    )
    assert len(p_sym.observations) == 540
    assert p_sym.truth.has_true_horseshoe is True
    assert p_sym.expected_step2_classification == "SYMMETRIC_TWO_POLE_HORSESHOE"

    r_sym = evaluate_q5_driscoll_kraay_two_step(
        p_sym.observations, n_surrogates=49, rng=np.random.default_rng(405)
    )
    assert r_sym["step1_confirmed"] is True
    assert r_sym["step2_classification"] == "SYMMETRIC_TWO_POLE_HORSESHOE"

    p_mono = generate_p8_panel_horseshoe_regimes(
        np.random.default_rng(406), mode="monopolar_right", n_countries=18, n_years=30
    )
    assert len(p_mono.observations) == 540
    assert p_mono.truth.has_true_horseshoe is False
    assert p_mono.expected_step2_classification == "MONOPOLAR_OR_ASYMMETRIC_EROSION"

    r_mono = evaluate_q5_driscoll_kraay_two_step(
        p_mono.observations, n_surrogates=49, rng=np.random.default_rng(407)
    )
    r_naive = evaluate_naive_quadratic_ols_panel(p_mono.observations)
    assert r_mono["step1_confirmed"] is True
    assert r_mono["step2_classification"] == "MONOPOLAR_OR_ASYMMETRIC_EROSION"
    assert r_naive["naive_claims_horseshoe"] is True

    with pytest.raises(ValueError):
        generate_p8_panel_horseshoe_regimes(np.random.default_rng(1), mode="invalid_mode")


def test_blake2b_seed_determinism_and_wilson_ci() -> None:
    """Verifica determinismo exacto de `_derive_seed` (cero `hash(str)`) e intervalos de Wilson."""
    g_a = _derive_seed(20261120, "W1A_Q2|G16|GSJS|K=0.35|null=False", 17)
    g_b = _derive_seed(20261120, "W1A_Q2|G16|GSJS|K=0.35|null=False", 17)
    assert np.array_equal(g_a.standard_normal(8), g_b.standard_normal(8))

    lo, hi = wilson_ci_95(850, 1000)
    assert 0.82 < lo < 0.85 < hi < 0.88


def test_gate2_v20_power_and_benchmark_full_artifacts_verified() -> None:
    """Verifica los artefactos reales `--full` (`1,000` réplicas/celda), `LF`, ceguera `S2_OOS` e integridad."""
    assert not (REPO_ROOT / "docs" / "PREREGISTRO_v2.0_GLOBAL.json").exists()

    json_p = REPO_ROOT / "reports" / "gate2_v2_0" / "gate2_v2_0_power_and_benchmark.json"
    md_p = REPO_ROOT / "reports" / "gate2_v2_0" / "gate2_v2_0_power_and_benchmark.md"
    cal_p = REPO_ROOT / "reports" / "gate2_v2_0" / "gate2_v2_0_calibrated_thresholds.json"
    assert json_p.is_file() and md_p.is_file() and cal_p.is_file()

    raw_json_bytes = json_p.read_bytes()
    raw_md_bytes = md_p.read_bytes()
    assert b"\r\n" not in raw_json_bytes, "JSON debe tener finales de línea LF puros."
    assert b"\r\n" not in raw_md_bytes, "Markdown debe tener finales de línea LF puros."

    payload = json.loads(raw_json_bytes.decode("utf-8"))
    md_text = raw_md_bytes.decode("utf-8")
    assert render_gate2_power_v20_markdown(payload) == md_text

    assert payload["run_mode"] == "full"
    assert payload["n_replicates_per_cell"] == 1000
    assert payload["s2_oos_files_opened_count"] == 0
    assert payload["preregistro_v2_0_sealed"] is False

    summ = payload["summary"]
    assert summ["s2_oos_files_opened_count"] == 0
    # Q2: Triple Escudo controla FPR bajo N7 y recupera potencia creciente en P6
    assert summ["q2_n7_triple_shield_fpr"] <= 0.055
    assert summ["q2_n7_raw_fpr"] > 0.40
    assert summ["q2_p6_k015_power"] <= summ["q2_p6_k035_power"] <= summ["q2_p6_k060_power"]
    assert summ["q2_p6_k060_power"] >= 0.85

    # Q4: Modelo neto controla N12 y escala monótonamente con beta_era en P7
    assert summ["q4_n12_net_fpr"] <= 0.060
    assert summ["q4_n12_crude_fpr"] > 0.50
    assert summ["q4_p7_beta025_net_power"] < summ["q4_p7_beta045_net_power"] < summ["q4_p7_beta065_net_power"]
    assert summ["q4_p7_beta065_net_power"] >= 0.60

    # Q5: Driscoll-Kraay controla N8 y discrimina herradura simétrica vs erosión monopolar frente a OLS ingenuo
    assert summ["q5_n8_dk_step1_fpr"] <= 0.060
    assert summ["q5_p8_sym_correct_rate"] >= 0.75
    assert summ["q5_p8_mono_correct_rate"] >= 0.80
    assert summ["q5_p8_mono_dk_false_horseshoe_rate"] <= 0.05
    assert summ["q5_p8_mono_naive_false_horseshoe_rate"] >= 0.90

    # Q6: seismograph_v2 mantiene FPR <= 0.055 bajo deriva secular N11 frente a inflación en Scheffer 1D Perm
    assert summ["q6_n11_v2_max_fpr"] <= 0.055
    assert summ["q6_n11_scheffer_raw_max_fpr"] > summ["q6_n11_v2_max_fpr"]

    # Q6 v2.0.4: presencia de P5b_HOPF (G13 y G15) y tau_2d medio positivo en P5 fuerte y P5b_HOPF
    q6_cells = payload["q6_seismograph_vs_scheffer1d"]["cells"]
    p5b_cells = [c for c in q6_cells if c["oracle_kind"] == "P5b_HOPF_CRITICAL_SLOWING_DOWN"]
    assert {c["design_id"] for c in p5b_cells} == {"G13_QUARTERLY_168_BAROMETER", "G15_PARL_DYNAMIC_24"}
    assert all(float(c["mean_tau_re_lambda_2d"]) > 0.0 for c in p5b_cells)
    p5_strong_g13 = next(
        c
        for c in q6_cells
        if c["oracle_kind"] == "P5_CRITICAL_SLOWING_DOWN"
        and c["design_id"] == "G13_QUARTERLY_168_BAROMETER"
        and c["intensity"] == "strong"
        and c["noise_regime"] == "GSJS"
    )
    assert float(p5_strong_g13["mean_tau_re_lambda_2d"]) > 0.0
    assert float(summ["q6_p5b_hopf_g13_mean_tau_2d"]) > 0.0
    assert float(summ["q6_p5b_hopf_g15_mean_tau_2d"]) > 0.0

    # Inmutabilidad de los 4 módulos aditivos v2.0 y de gate2_v2_0_calibrated_thresholds.json
    cal_data = json.loads(cal_p.read_text(encoding="utf-8"))
    assert cal_data["n_replicates_per_cell"] == 1000
    for mod_rel, expected_sha in payload["additive_v20_engine_sha256"].items():
        assert sha256_file(REPO_ROOT / mod_rel) == expected_sha
        assert cal_data["additive_v20_engine_sha256"][mod_rel] == expected_sha
