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
    _simulate_panel_dataset,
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

    # Anti-Tony-Blair COL 1958-1974
    with pytest.raises(ConstructValidityErrorV3):
        evaluate_h_b4_cabinet_survival_panel(
            [
                {
                    "country_iso3": "COL",
                    "start_year": 1966,
                    "episode_duration_yr": 4.0,
                    "era_post1996_flag": False,
                    "turnover_or_termination_event": True,
                    "enp_parliament_seats": 2.0,
                    "cabinet_ideology_bloc_sign": -1.0,
                }
            ]
        )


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
    cert = data["certification"]
    assert cert["all_nulls_fpr_le_005"] is True
    assert cert["all_nulls_fpr_le_0035_safety_margin"] is True
    assert cert["max_null_fpr_observed"] <= 0.035
    assert cert["all_positives_power_ge_085"] is True
    assert cert["min_positive_power_observed"] >= 0.85
    assert cert["overall_gate_passed"] is True
