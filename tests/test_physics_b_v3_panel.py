"""Suite de pruebas unitarias, cuarentena Nivel 1 y regresiones forenses para Física B v3.0."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from politopus.panel_fe_v2 import fit_cloglog_panel_fe_enp
from scripts.audit_level1_physics_b_44p import (
    SANDBOX_4_SET,
    VIRGIN_44_ISO3,
    Level1PhysicsBGuard,
    run_level1_physics_b_44p_audit,
)
from scripts.physics_b_v3_panel import (
    ConstructValidityErrorV3,
    SignMultiplicationBannedError,
    StratificationGuardError,
    _filter_competitive_episodes_v3,
    _simulate_panel_dataset,
    build_calibration_markdown,
    compute_bh_fdr_ledger_v3,
    deterministic_seed_v3,
    dumps_strict_json_v3,
    evaluate_h_b1_within_term_wear_panel,
    evaluate_h_b2_weibull_hazard_panel,
    evaluate_h_b3_vote_loss_panel,
    evaluate_h_b4_cabinet_survival_panel,
    run_v3_calibration_battery,
    summarize_country_mandate_wear,
)

ROOT = Path(__file__).resolve().parents[1]


def test_level1_guard_blocks_all_substantive_data_files() -> None:
    guard = Level1PhysicsBGuard(ROOT)
    for bad_path in (
        "data/canonical/by_country/DEU/DEU_MARPOR_CABINET_SUPPLY_RC_S1.npz",
        "data/canonical/panels/cabinet_episodes_v2_0.parquet",
        "data/raw/parlgov/view_election.csv",
        "reports/gate3_stage2_global/chamber_3a/3a_spell_results.json",
    ):
        with pytest.raises(PermissionError):
            guard.read_authorized_json(bad_path)


def test_level1_44_virgin_readiness_audit_zero_data_opened() -> None:
    payload = run_level1_physics_b_44p_audit(ROOT)
    ba = payload["blindness_attestation"]
    assert ba["non_sandbox_files_opened_count"] == 0
    assert ba["s2_oos_files_opened_count"] == 0
    assert ba["npz_files_opened_count"] == 0
    assert ba["parquet_files_opened_count"] == 0
    assert ba["raw_data_files_opened_count"] == 0
    assert ba["substantive_values_inspected_count"] == 0
    assert ba["virgin_44_strictly_blind"] is True

    up = payload["universe_partition"]
    assert up["virgin_44_count"] == 44
    assert set(up["virgin_44_iso3"]) == set(VIRGIN_44_ISO3)
    assert set(up["virgin_44_iso3"]).isdisjoint(SANDBOX_4_SET)

    strat = up["by_constitutional_stratum_v3"]
    assert strat["PARL_NO_TERM_LIMIT"]["count"] == 24
    assert strat["PRES_TERM_LIMITED"]["count"] == 18
    assert strat["SEMI_PRES_EXEC_LIMIT"]["count"] == 1
    assert strat["DIRECTORIAL_MAGIC_FORMULA"]["count"] == 1

    ar = payload["v3_arm_readiness_summary"]
    assert ar["H_B1a_within_term_approval_wear"]["count"] == 21
    assert ar["H_B1b_hooke_wear_proportionality"]["count"] == 9
    assert ar["H_B2_primary_parl_weibull_hazard"]["count"] == 18
    assert ar["H_B2_primary_parl_weibull_hazard"]["strict_pure_parl_count"] == 15
    assert ar["H_B3_electoral_cost_of_ruling_and_hooke_vote_loss"]["count"] == 18
    assert ar["H_B4_pre_vs_post_1996_thermostat_integrity"]["cabinet_survival_countries_count"] == 44


def test_guardrail_bans_s_times_raw_net_transform() -> None:
    t = np.linspace(1985.0, 2000.75, 64)
    a = np.linspace(10.0, -5.0, 64)
    mids = np.repeat(np.arange(4, dtype=np.int32), 16)
    u = np.full(64, 0.5)
    with pytest.raises(SignMultiplicationBannedError):
        summarize_country_mandate_wear(t, a, mids, u, transform_mode="signed_product")
    with pytest.raises(SignMultiplicationBannedError):
        evaluate_h_b1_within_term_wear_panel(
            [{"country_iso3": "S01", "t_years": t, "raw_approval": a, "mandate_ids": mids, "abs_u_rel": u}],
            transform_mode="signed_product",
        )


def test_guardrail_h_b2_blocks_term_limited_and_biennial_midterms() -> None:
    t_el = np.arange(1948.0, 2024.0, 4.0)
    s_el = np.where((np.arange(t_el.size) // 2) % 2 == 0, 1.0, -1.0)

    # 1. Bloqueo por mezcla presidencial con límite de mandato
    with pytest.raises(StratificationGuardError):
        evaluate_h_b2_weibull_hazard_panel(
            [
                {
                    "country_iso3": "USA",
                    "stratum": "PRES_TERM_LIMITED",
                    "has_exec_term_limit": True,
                    "is_executive_contest": np.ones(t_el.size, dtype=bool),
                    "t_elec": t_el,
                    "bloc_signs": s_el,
                }
            ]
        )

    # 2. Bloqueo por filas intermedias sin disputa ejecutiva (corrige bug bienal USA_HOUSE_POST1933)
    t_bien = np.arange(1948.0, 2022.0, 2.0)
    s_bien = np.repeat(s_el, 2)[: t_bien.size]
    exec_mask = (np.arange(t_bien.size) % 2) == 0
    with pytest.raises(StratificationGuardError):
        evaluate_h_b2_weibull_hazard_panel(
            [
                {
                    "country_iso3": "SYN",
                    "stratum": "PARL_NO_TERM_LIMIT",
                    "has_exec_term_limit": False,
                    "is_executive_contest": exec_mask,
                    "t_elec": t_bien,
                    "bloc_signs": s_bien,
                }
            ]
        )


def test_guardrail_h_b3_blocks_raw_level_and_h_b4_blocks_col_frente_nacional() -> None:
    t_el = np.arange(1950.0, 2010.0, 4.0)
    with pytest.raises(ConstructValidityErrorV3):
        evaluate_h_b3_vote_loss_panel(
            [
                {
                    "country_iso3": "USA",
                    "is_vote_change_diff": False,
                    "t_elec": t_el,
                    "delta_v_inc": np.zeros(t_el.size),
                    "pre_tenure_yr": np.full(t_el.size, 4.0),
                    "pre_abs_e4": np.full(t_el.size, 0.5),
                }
            ]
        )

    # Anti-Tony-Blair completo: COL 1958-1974, GBR <= 1944 y USA <= 1932
    for bad_iso, bad_yr in (("COL", 1966), ("GBR", 1935), ("USA", 1928)):
        with pytest.raises(ConstructValidityErrorV3):
            evaluate_h_b4_cabinet_survival_panel(
                [
                    {
                        "country_iso3": bad_iso,
                        "start_year": bad_yr,
                        "episode_duration_yr": 4.0,
                        "era_post1996_flag": False,
                        "turnover_or_termination_event": True,
                        "enp_parliament_seats": 2.0,
                        "cabinet_ideology_bloc_sign": -1.0,
                    }
                ]
            )


def test_h_b2_guard_all_strata_era_hazard_contrast_and_k_bc() -> None:
    t_el = np.arange(1948.0, 2024.0, 4.0)
    s_el = np.where((np.arange(t_el.size) // 2) % 2 == 0, 1.0, -1.0)
    # Mezclar PARL_NO_TERM_LIMIT dentro de required_stratum="PRES_TERM_LIMITED" también debe bloquearse
    with pytest.raises(StratificationGuardError):
        evaluate_h_b2_weibull_hazard_panel(
            [
                {
                    "country_iso3": "GBR",
                    "stratum": "PARL_NO_TERM_LIMIT",
                    "has_exec_term_limit": False,
                    "is_executive_contest": np.ones(t_el.size, dtype=bool),
                    "t_elec": t_el,
                    "bloc_signs": s_el,
                }
            ],
            required_stratum="PRES_TERM_LIMITED",
        )

    # Panel Markov nulo: verifica era_post1996_hazard_contrast y k_weibull_bc (corrige ilusión Nickell)
    rng = np.random.default_rng(deterministic_seed_v3("TEST_HB2_KBC", 1))
    sim = _simulate_panel_dataset("N1_MARKOV_MEMORYLESS", rng, n_countries_b2_b3=16)
    res = evaluate_h_b2_weibull_hazard_panel(
        sim["b2_elecs"], n_markov_sim=49, n_boot_era=49, compute_k_bc=True, rng=rng
    )
    assert res["status"] == "OK"
    assert res["k_weibull_bc"] is not None
    assert abs(res["k_weibull_bc"] - 1.0) < abs(res["k_weibull_hat"] - 1.0) + 0.15
    assert res["era_post1996_hazard_contrast"]["status"] == "OK"
    assert res["era_post1996_hazard_contrast"]["n_clusters"] == 16


def test_h_b3_era_vote_contrast_filters_single_era_countries() -> None:
    rng = np.random.default_rng(deterministic_seed_v3("TEST_HB3_ERA_CLUSTERS", 1))
    votes = []
    # Solo 4 países tienen ambas eras; 12 son post-1996 (tipo CEE)
    for ci in range(16):
        t_el = np.arange(1960.0, 2024.0, 4.0) if ci < 4 else np.arange(1996.0, 2024.0, 4.0)
        n = t_el.size
        votes.append(
            {
                "country_iso3": f"C{ci:02d}",
                "is_vote_change_diff": True,
                "t_elec": t_el,
                "delta_v_inc": rng.normal(0.0, 2.5, size=n),
                "pre_tenure_yr": rng.uniform(4.0, 12.0, size=n),
                "pre_abs_e4": rng.uniform(0.1, 0.9, size=n),
            }
        )
    r3 = evaluate_h_b3_vote_loss_panel(votes, n_boot=49, rng=rng)
    assert r3["n_countries"] == 16
    assert r3["era_post1996_vote_contrast"]["status"] == "OK"
    assert r3["era_post1996_vote_contrast"]["n_clusters"] == 4


def test_n3_exog_step_distinct_and_summarize_caps_missing_quarter_gaps() -> None:
    rng1 = np.random.default_rng(101)
    rng3 = np.random.default_rng(101)
    s1 = _simulate_panel_dataset("N1_MARKOV_MEMORYLESS", rng1, n_countries_b1=6, n_countries_b2_b3=6, n_countries_b4=6)
    s3 = _simulate_panel_dataset("N3_HYBRID_EXOG_STEP", rng3, n_countries_b1=6, n_countries_b2_b3=6, n_countries_b4=6)
    # N3 genera pasos pegajosos (signos repetidos) y OU continuo distinto de N1
    assert not np.allclose(s1["b1_series"][0]["raw_approval"], s3["b1_series"][0]["raw_approval"])

    # Hueco de 5 años dentro de un mandato no debe pasar como par h=4 trimestres (dt_max=2.0 yr)
    t_gap = np.array([2000.0, 2000.25, 2000.5, 2000.75, 2006.0, 2006.25, 2006.5, 2006.75])
    a_gap = np.array([10.0, 9.0, 8.0, 7.0, -20.0, -21.0, -22.0, -23.0])
    m_gap = np.zeros(8, dtype=np.int32)
    u_gap = np.full(8, 0.5)
    assert summarize_country_mandate_wear(t_gap, a_gap, m_gap, u_gap, h_qtr=4) == []


def test_compute_bh_fdr_ledger_v3_verdicts_and_kill_switches() -> None:
    # Caso KS-HOOKE: desgaste base y tenure confirmados, pero Hooke theta2 y Hooke vote fallan
    eps = [
        {"id": "PB-1", "hypothesis": "H_B1a", "p_value": 0.001, "direction_ok": True},
        {"id": "PB-2", "hypothesis": "H_B1b", "p_value": 0.420, "direction_ok": True},
        {"id": "PB-3", "hypothesis": "H_B2", "p_value": 0.310, "direction_ok": True},
        {"id": "PB-4", "hypothesis": "H_B3a", "p_value": 0.002, "direction_ok": True},
        {"id": "PB-5", "hypothesis": "H_B3b", "p_value": 0.550, "direction_ok": False},
        {"id": "PB-6", "hypothesis": "H_B4", "p_value": 0.010, "direction_ok": True},
    ]
    led = compute_bh_fdr_ledger_v3(eps, alpha_cal=0.020, q_fdr=0.05)
    assert led["m_endpoints"] == 6
    assert led["hypothesis_verdicts"]["H_B1"] == "MATIZADA"
    assert led["hypothesis_verdicts"]["H_B2"] == "REFUTADA"
    assert led["hypothesis_verdicts"]["H_B3"] == "MATIZADA"
    assert led["hypothesis_verdicts"]["H_B4"] == "CONFIRMADA"
    assert led["kill_switches"]["KS_HOOKE_triggered"] is True
    assert led["kill_switches"]["KS_MARKOV_triggered"] is True
    assert led["kill_switches"]["KS_TOTAL_triggered"] is False


def test_compute_bh_fdr_ledger_v3_symmetric_matizada_when_only_hooke_passes() -> None:
    # Caso simétrico: fallan los sub-endpoints base (PB-1, PB-4) pero pasan los Hooke (PB-2, PB-5)
    eps = [
        {"id": "PB-1", "hypothesis": "H_B1a", "p_value": 0.410, "direction_ok": True},
        {"id": "PB-2", "hypothesis": "H_B1b", "p_value": 0.001, "direction_ok": True},
        {"id": "PB-3", "hypothesis": "H_B2", "p_value": 0.310, "direction_ok": True},
        {"id": "PB-4", "hypothesis": "H_B3a", "p_value": 0.450, "direction_ok": True},
        {"id": "PB-5", "hypothesis": "H_B3b", "p_value": 0.002, "direction_ok": True},
        {"id": "PB-6", "hypothesis": "H_B4", "p_value": 0.001, "direction_ok": False},
    ]
    led = compute_bh_fdr_ledger_v3(eps, alpha_cal=0.020, q_fdr=0.05)
    assert led["hypothesis_verdicts"]["H_B1"] == "MATIZADA"
    assert led["hypothesis_verdicts"]["H_B2"] == "REFUTADA"
    assert led["hypothesis_verdicts"]["H_B3"] == "MATIZADA"
    assert led["hypothesis_verdicts"]["H_B4"] == "REFUTADA"
    assert led["kill_switches"]["KS_HOOKE_triggered"] is False
    assert led["kill_switches"]["KS_TOTAL_triggered"] is False

    # Caso ambos sub-endpoints pasan -> CONFIRMADA; ninguno pasa -> REFUTADA
    eps_all = [
        {"id": "PB-1", "hypothesis": "H_B1a", "p_value": 0.001, "direction_ok": True},
        {"id": "PB-2", "hypothesis": "H_B1b", "p_value": 0.002, "direction_ok": True},
        {"id": "PB-3", "hypothesis": "H_B2", "p_value": 0.003, "direction_ok": True},
        {"id": "PB-4", "hypothesis": "H_B3a", "p_value": 0.400, "direction_ok": True},
        {"id": "PB-5", "hypothesis": "H_B3b", "p_value": 0.500, "direction_ok": True},
        {"id": "PB-6", "hypothesis": "H_B4", "p_value": 0.600, "direction_ok": True},
    ]
    led_all = compute_bh_fdr_ledger_v3(eps_all, alpha_cal=0.020, q_fdr=0.05)
    assert led_all["hypothesis_verdicts"]["H_B1"] == "CONFIRMADA"
    assert led_all["hypothesis_verdicts"]["H_B2"] == "CONFIRMADA"
    assert led_all["hypothesis_verdicts"]["H_B3"] == "REFUTADA"
    assert led_all["hypothesis_verdicts"]["H_B4"] == "REFUTADA"

    # Interacción KS_HOOKE cuando solo un brazo Hooke pasa (PB-1, PB-4, PB-2 pasan; PB-5 falla -> KS_HOOKE False)
    eps_one_hooke = [
        {"id": "PB-1", "hypothesis": "H_B1a", "p_value": 0.001, "direction_ok": True},
        {"id": "PB-2", "hypothesis": "H_B1b", "p_value": 0.002, "direction_ok": True},
        {"id": "PB-3", "hypothesis": "H_B2", "p_value": 0.400, "direction_ok": True},
        {"id": "PB-4", "hypothesis": "H_B3a", "p_value": 0.003, "direction_ok": True},
        {"id": "PB-5", "hypothesis": "H_B3b", "p_value": 0.500, "direction_ok": True},
        {"id": "PB-6", "hypothesis": "H_B4", "p_value": 0.600, "direction_ok": True},
    ]
    led_one_h = compute_bh_fdr_ledger_v3(eps_one_hooke, alpha_cal=0.020, q_fdr=0.05)
    assert led_one_h["hypothesis_verdicts"]["H_B1"] == "CONFIRMADA"
    assert led_one_h["hypothesis_verdicts"]["H_B3"] == "MATIZADA"
    assert led_one_h["kill_switches"]["KS_HOOKE_triggered"] is False
    assert led_one_h["kill_switches"]["KS_TOTAL_triggered"] is False

    # Espejo: PB-1, PB-4, PB-5 pasan; PB-2 falla -> H_B1 MATIZADA, H_B3 CONFIRMADA, KS_HOOKE False
    eps_one_hooke_mirror = [
        {"id": "PB-1", "hypothesis": "H_B1a", "p_value": 0.001, "direction_ok": True},
        {"id": "PB-2", "hypothesis": "H_B1b", "p_value": 0.500, "direction_ok": True},
        {"id": "PB-3", "hypothesis": "H_B2", "p_value": 0.400, "direction_ok": True},
        {"id": "PB-4", "hypothesis": "H_B3a", "p_value": 0.003, "direction_ok": True},
        {"id": "PB-5", "hypothesis": "H_B3b", "p_value": 0.002, "direction_ok": True},
        {"id": "PB-6", "hypothesis": "H_B4", "p_value": 0.600, "direction_ok": True},
    ]
    led_one_hm = compute_bh_fdr_ledger_v3(eps_one_hooke_mirror, alpha_cal=0.020, q_fdr=0.05)
    assert led_one_hm["hypothesis_verdicts"]["H_B1"] == "MATIZADA"
    assert led_one_hm["hypothesis_verdicts"]["H_B3"] == "CONFIRMADA"
    assert led_one_hm["kill_switches"]["KS_HOOKE_triggered"] is False


def test_compute_bh_fdr_ledger_v3_fail_closed_invalid_p_and_duplicate_ids() -> None:
    # NaN, -inf, negativo, +inf y None jamás deben convertirse en p=0.0 ni pasar BH-FDR
    eps_bad_p = [
        {"id": "PB-1", "hypothesis": "H_B1a", "p_value": float("nan"), "direction_ok": True},
        {"id": "PB-2", "hypothesis": "H_B1b", "p_value": float("-inf"), "direction_ok": True},
        {"id": "PB-3", "hypothesis": "H_B2", "p_value": -0.05, "direction_ok": True},
        {"id": "PB-4", "hypothesis": "H_B3a", "p_value": None, "direction_ok": True},
        {"id": "PB-5", "hypothesis": "H_B3b", "p_value": float("inf"), "direction_ok": True},
        {"id": "PB-6", "hypothesis": "H_B4", "p_value": True, "direction_ok": True},
    ]
    led_bad = compute_bh_fdr_ledger_v3(eps_bad_p, alpha_cal=0.020, q_fdr=0.05)
    assert all(r["p_value"] == 1.0 and r["passed_primary"] is False for r in led_bad["rows"])
    assert all(v == "REFUTADA" for v in led_bad["hypothesis_verdicts"].values())
    assert led_bad["kill_switches"]["KS_TOTAL_triggered"] is True

    # Duplicados e IDs vacíos deben abortar explícitamente
    with pytest.raises(ValueError, match="duplicado"):
        compute_bh_fdr_ledger_v3(
            [
                {"id": "PB-1", "hypothesis": "H_B1a", "p_value": 0.001, "direction_ok": True},
                {"id": "PB-1", "hypothesis": "H_B1a", "p_value": 0.500, "direction_ok": True},
            ]
        )
    with pytest.raises(ValueError, match="no vacío"):
        compute_bh_fdr_ledger_v3([{"id": "  ", "hypothesis": "H_B1a", "p_value": 0.01, "direction_ok": True}])

    # Lista vacía mantiene esquema consistente con verdicts y kill_switches
    led_empty = compute_bh_fdr_ledger_v3([])
    assert led_empty["m_endpoints"] == 0
    assert led_empty["hypothesis_verdicts"]["H_B1"] == "REFUTADA"
    assert led_empty["kill_switches"]["KS_TOTAL_triggered"] is True


def test_h_b4_cures_stage2_separation_trap_while_frozen_v2_fails() -> None:
    """Verifica que H_B4 (Cox PH + Weibull FE) es insesgado en la trampa de censura 100%-terminado pre-1996."""
    rng = np.random.default_rng(deterministic_seed_v3("TEST_CENS_TRAP", 7))
    sim = _simulate_panel_dataset("N5_CENSORING_SEPARATION_TRAP", rng, n_countries_b4=30)

    old_res = fit_cloglog_panel_fe_enp(sim["cab_episodes"], n_permutations=19, n_boot=19, rng=rng)
    new_res = evaluate_h_b4_cabinet_survival_panel(sim["cab_episodes"], n_boot=99, rng=rng)

    assert new_res["status"] == "OK"
    # Pre-1996 tiene 0% censura (100% terminados); Post-1996 tiene censura derecha > 0%
    assert new_res["censoring_audit"]["right_censored_frac_pre1996"] == 0.0
    assert new_res["censoring_audit"]["right_censored_frac_post1996"] > 0.0

    # El estimador congelado Stage 2 cae en separación masiva negativa (< -2.0) bajo beta_true = 0
    assert old_res["beta_era_net"] < -2.0
    # Cox PH y Weibull FE v3.0 permanecen cerca de 0.0 y no falsifican aceleración
    assert abs(new_res["cox_ph_stratified"]["beta_era_net"]) < 0.25
    assert abs(new_res["weibull_fe_right_censored"]["beta_era_ph"]) < 0.25
    assert new_res["cox_ph_stratified"]["detected_accel"] is False


def test_edge_cases_empty_and_degenerate_inputs_strict_json() -> None:
    r1 = evaluate_h_b1_within_term_wear_panel([])
    r2 = evaluate_h_b2_weibull_hazard_panel([])
    r3 = evaluate_h_b3_vote_loss_panel([])
    r4 = evaluate_h_b4_cabinet_survival_panel([])

    assert r1["arm_H_B1a_base_wear"]["detected"] is False
    assert r1["arm_H_B1b_hooke_theta2"]["detected"] is False
    assert r2["detected"] is False
    assert r3["arm_H_B3a_cost_of_ruling_tenure"]["detected"] is False
    assert r4["detected"] is False

    # Degenerado: aprobación all-NaN y 0 flips
    nan_t = np.linspace(1990.0, 2010.0, 80)
    r1_nan = evaluate_h_b1_within_term_wear_panel(
        [
            {
                "country_iso3": f"X{i}",
                "t_years": nan_t,
                "raw_approval": np.full(80, np.nan),
                "mandate_ids": np.repeat(np.arange(5, dtype=np.int32), 16),
                "abs_u_rel": np.full(80, 0.4),
            }
            for i in range(6)
        ]
    )
    assert r1_nan["arm_H_B1a_base_wear"]["detected"] is False

    # Todos los retornos deben serializarse en JSON estricto RFC 8259
    encoded = dumps_strict_json_v3({"r1": r1, "r2": r2, "r3": r3, "r4": r4, "r1_nan": r1_nan})
    assert "NaN" not in encoded and "Infinity" not in encoded


def test_calibration_determinism_blake2b() -> None:
    b1 = run_v3_calibration_battery(
        n_mc=4, workers=1, n_boot_mc=29, n_markov_mc=29, m_b1=8, m_b2_b3=8, m_b4=8, run_forensic_diag=False
    )
    b2 = run_v3_calibration_battery(
        n_mc=4, workers=1, n_boot_mc=29, n_markov_mc=29, m_b1=8, m_b2_b3=8, m_b4=8, run_forensic_diag=False
    )
    assert b1["oracles"] == b2["oracles"]
    raw = dumps_strict_json_v3(b1)
    assert "NaN" not in raw and "Infinity" not in raw


def test_verified_1000mc_calibration_artifact_meets_all_gates() -> None:
    art_path = ROOT / "reports" / "physics_b_v3_prep" / "physics_b_v3_calibration_1000mc.json"
    assert art_path.is_file(), "Debe existir el artefacto de calibración 1,000 MC"
    data = json.loads(art_path.read_text(encoding="utf-8"))
    assert data["blindness_attestation"]["non_sandbox_files_opened_count"] == 0
    assert data["blindness_attestation"]["s2_oos_files_opened_count"] == 0
    assert data["config"]["n_mc_per_oracle"] == 1000
    assert data["config"]["n_boot_mc"] == 199
    assert data["config"]["n_markov_mc"] == 199
    cert = data["certification"]
    assert cert["all_nulls_fpr_le_005"] is True
    assert cert["all_nulls_fpr_le_0035_safety_margin"] is True
    assert cert["max_null_fpr_observed"] <= 0.035
    assert cert["all_positives_power_ge_085"] is True
    assert cert["min_positive_power_observed"] >= 0.85
    assert cert["overall_gate_passed"] is True
    # Verificar que los 3 contrastes secundarios pre/post-1996 (wear, vote, hazard) están calibrados en los 5 nulos
    for _oid, rec in data["oracles"].items():
        if rec["is_null"]:
            for k in ("H_B4_era_wear_two_sided", "H_B4_era_vote_two_sided", "H_B4_era_hazard_two_sided"):
                assert rec["rates"][k]["rate"] <= 0.035
    bn = data["virgin_level1_exact_sample_size_power"]
    assert bn["fpr_H_B2_snap_elections_heterogeneous_null"] <= 0.05
    assert bn["power_H_B1b_at_M9_theta2_26"] >= 0.85
    assert bn["power_H_B1b_at_M8_excl_che_theta2_26"] >= 0.85


def test_hardening1_h_b2_fail_closed_is_executive_contest_required() -> None:
    t_el = np.arange(1948.0, 2024.0, 4.0)
    s_el = np.where((np.arange(t_el.size) // 2) % 2 == 0, 1.0, -1.0)
    base = {
        "country_iso3": "DEU",
        "stratum": "PARL_NO_TERM_LIMIT",
        "has_exec_term_limit": False,
        "t_elec": t_el,
        "bloc_signs": s_el,
    }
    bad_variants = [
        dict(base),  # clave ausente
        {**base, "is_executive_contest": None},
        {**base, "is_executive_contest": True},  # escalar en lugar de secuencia
        {**base, "is_executive_contest": np.ones(t_el.size - 1, dtype=bool)},  # longitud incompatible
        {**base, "is_executive_contest": ["True"] * t_el.size},  # dtype string no booleano
        {**base, "is_executive_contest": [True] * (t_el.size - 1) + [None]},  # objeto con None
        {**base, "is_executive_contest": np.array([True] * (t_el.size - 1) + [False], dtype=bool)},
    ]
    for bad_rec in bad_variants:
        with pytest.raises(StratificationGuardError):
            evaluate_h_b2_weibull_hazard_panel([bad_rec])


def test_hardening1_h_b3_fail_closed_is_vote_change_diff_required() -> None:
    t_el = np.arange(1950.0, 2010.0, 4.0)
    base = {
        "country_iso3": "DEU",
        "t_elec": t_el,
        "delta_v_inc": np.zeros(t_el.size),
        "pre_tenure_yr": np.full(t_el.size, 4.0),
        "pre_abs_e4": np.full(t_el.size, 0.5),
    }
    for bad_rec in (
        dict(base),  # clave ausente
        {**base, "is_vote_change_diff": None},
        {**base, "is_vote_change_diff": False},
        {**base, "is_vote_change_diff": 1},
        {**base, "is_vote_change_diff": "True"},
    ):
        with pytest.raises(ConstructValidityErrorV3):
            evaluate_h_b3_vote_loss_panel([bad_rec])


def test_hardening1_bh_fdr_require_canonical_6_and_dichotomous_h_b4() -> None:
    valid_6 = [
        {"id": "PB-1", "hypothesis": "H_B1a", "p_value": 0.001, "direction_ok": True},
        {"id": "PB-2", "hypothesis": "H_B1b", "p_value": 0.005, "direction_ok": True},
        {"id": "PB-3", "hypothesis": "H_B2", "p_value": 0.004, "direction_ok": True},
        {"id": "PB-4", "hypothesis": "H_B3a", "p_value": 0.002, "direction_ok": True},
        {"id": "PB-5", "hypothesis": "H_B3b", "p_value": 0.003, "direction_ok": True},
        {"id": "PB-6", "hypothesis": "H_B4", "p_value": 0.010, "direction_ok": True},
    ]
    led = compute_bh_fdr_ledger_v3(valid_6, require_canonical_6=True)
    assert led["m_endpoints"] == 6
    assert led["hypothesis_verdicts"]["H_B4"] == "CONFIRMADA"

    valid_6_b4_fail = valid_6[:5] + [{"id": "PB-6", "hypothesis": "H_B4", "p_value": 0.45, "direction_ok": True}]
    led2 = compute_bh_fdr_ledger_v3(valid_6_b4_fail, require_canonical_6=True)
    assert led2["hypothesis_verdicts"]["H_B4"] == "REFUTADA"

    for bad_eps in (
        [],
        valid_6[:5],
        valid_6 + [{"id": "PB-7", "hypothesis": "EXTRA", "p_value": 0.001, "direction_ok": True}],
        valid_6[:5] + [{"id": "PB-99", "hypothesis": "H_B4", "p_value": 0.001, "direction_ok": True}],
    ):
        with pytest.raises(ValueError):
            compute_bh_fdr_ledger_v3(bad_eps, require_canonical_6=True)


def test_hardening4_unconditional_anti_blair_window_exclusion() -> None:
    rows = [
        {
            "country_iso3": "COL",
            "start_year": 1966,
            "episode_duration_yr": 4.0,
            "era_post1996_flag": False,
            "turnover_or_termination_event": True,
            "enp_parliament_seats": 2.0,
            "caretaker_flag": False,
            "constitutional_pact_turnover": False,
            "cabinet_ideology_bloc_sign": None,
        },
        {
            "country_iso3": "GBR",
            "start_year": 1935,
            "episode_duration_yr": 5.0,
            "era_post1996_flag": False,
            "turnover_or_termination_event": True,
            "enp_parliament_seats": 2.2,
            "caretaker_flag": False,
            "constitutional_pact_turnover": False,
            "cabinet_ideology_bloc_sign": None,
        },
        {
            "country_iso3": "USA",
            "start_year": 1928,
            "episode_duration_yr": 4.0,
            "era_post1996_flag": False,
            "turnover_or_termination_event": True,
            "enp_parliament_seats": 2.0,
            "caretaker_flag": False,
            "constitutional_pact_turnover": False,
            "cabinet_ideology_bloc_sign": None,
        },
        {
            "country_iso3": "COL",
            "start_year": 1978,
            "episode_duration_yr": 4.0,
            "era_post1996_flag": False,
            "turnover_or_termination_event": True,
            "enp_parliament_seats": 2.3,
            "caretaker_flag": False,
            "constitutional_pact_turnover": False,
            "cabinet_ideology_bloc_sign": -1.0,
        },
    ]
    kept, exc = _filter_competitive_episodes_v3(rows, exclude_usa=False)
    assert len(kept) == 1
    assert kept[0]["country_iso3"] == "COL" and kept[0]["start_year"] == 1978
    assert exc["anti_blair_window"] == 3


def test_hardening3_calibration_report_displays_pb6_two_sided_column() -> None:
    json_path = ROOT / "reports" / "physics_b_v3_prep" / "physics_b_v3_calibration_1000mc.json"
    md_path = ROOT / "reports" / "physics_b_v3_prep" / "PHYSICS_B_V3_CALIBRATION_REPORT.md"
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    expected_md = build_calibration_markdown(payload)
    actual_md = md_path.read_text(encoding="utf-8")
    assert actual_md == expected_md
    assert "`H_B4` Cox `2-col` (`PB-6`)" in actual_md
    assert "`0.9990`" in actual_md
    assert "`0.0140`" in actual_md


def test_panel_robustness_nan_u_in_h_b1_nan_bloc_signs_and_nan_start_year() -> None:
    # 1. H_B1: mandatos pre-MARPOR con abs_u_rel=NaN (tipo ARG 1984-1988) entran en H_B1a pero NO en H_B1b
    t = 1984.0 + 0.25 * np.arange(96, dtype=np.float64)  # 6 mandatos de 16 trimestres
    mids = np.repeat(np.arange(6, dtype=np.int32), 16)
    sw = np.tile(0.25 * np.arange(16, dtype=np.float64), 6)
    a = 10.0 - 2.5 * sw
    u = np.concatenate([np.full(32, np.nan), np.repeat([0.2, 0.8, 0.3, 0.9], 16)])
    m_list = summarize_country_mandate_wear(t, a, mids, u, h_qtr=4)
    assert len(m_list) == 6
    assert np.isnan(m_list[0]["abs_u_rel"]) and np.isnan(m_list[1]["abs_u_rel"])
    assert all(np.isfinite(m["abs_u_rel"]) for m in m_list[2:])

    series = [
        {"country_iso3": f"C{i:02d}", "t_years": t, "raw_approval": a, "mandate_ids": mids, "abs_u_rel": u}
        for i in range(5)
    ]
    res_b1 = evaluate_h_b1_within_term_wear_panel(series, h_qtr=4, n_boot=19)
    assert res_b1["arm_H_B1a_base_wear"]["status"] == "OK"
    assert res_b1["arm_H_B1a_base_wear"]["n_countries"] == 5
    assert res_b1["arm_H_B1b_hooke_theta2"]["status"] == "OK"
    # Solo los 4 mandatos con MARPOR finito por país (5*4=20) deben entrar en H_B1b
    assert res_b1["arm_H_B1b_hooke_theta2"]["n_obs"] == 20

    # 2. H_B2: NaN en bloc_signs NO debe contarse como alternancia espuria; stratum ausente/mismatch falla cerrado
    from scripts.physics_b_v3_panel import _extract_bloc_transitions

    t_el = np.arange(1950.0, 1990.0, 4.0)
    s_with_nan = np.array([1.0, 1.0, np.nan, 1.0, -1.0, -1.0, np.nan, -1.0, 1.0, 1.0])
    dt_arr, _d_pre, flips = _extract_bloc_transitions(t_el, s_with_nan)
    assert dt_arr.size == 7  # 8 signos finitos no-nulos -> 7 transiciones (los 2 NaN ignorados)
    assert int(np.sum(flips)) == 2  # exactamente 2 cambios reales (+1->-1 y -1->+1)

    with pytest.raises(StratificationGuardError):
        evaluate_h_b2_weibull_hazard_panel(
            [{"country_iso3": "ARG", "is_executive_contest": np.ones(t_el.size, dtype=bool), "t_elec": t_el, "bloc_signs": s_with_nan}]
        )
    with pytest.raises(StratificationGuardError):
        evaluate_h_b2_weibull_hazard_panel(
            [
                {
                    "country_iso3": "DEU",
                    "stratum": "PARL_NO_TERM_LIMIT",
                    "has_exec_term_limit": False,
                    "is_executive_contest": np.ones(t_el.size, dtype=bool),
                    "t_elec": t_el,
                    "bloc_signs": s_with_nan[:-1],
                }
            ]
        )

    # 3. H_B4 _filter_competitive_episodes_v3: NaN start_year y None episode_duration_yr no deben lanzar TypeError/ValueError
    kept, _exc = _filter_competitive_episodes_v3(
        [
            {"country_iso3": "DEU", "start_year": float("nan"), "episode_duration_yr": 4.0},
            {"country_iso3": "DEU", "start_year": 1990, "episode_duration_yr": None},
            {"country_iso3": "DEU", "start_year": 1994, "episode_duration_yr": 4.0},
        ]
    )
    assert len(kept) == 2
