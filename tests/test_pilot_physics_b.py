"""Pruebas unitarias e invariantes de cuarentena para `scripts/pilot_physics_b.py`."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from scripts.pilot_physics_b import (
    ALLOWED_SANDBOX_ISO3,
    SandboxFirewall,
    SandboxFirewallError,
    compute_centered_marpor_forcing,
    deterministic_seed,
    dumps_strict_json,
    evaluate_metric3_psi_loop,
    run_oracle_calibration_battery,
    _generate_exog_4yr_markov_forcing,
)

ROOT = Path(__file__).resolve().parents[1]


def test_sandbox_firewall_blocks_virgin_44_countries() -> None:
    fw = SandboxFirewall(project_root=ROOT)
    for forbidden_iso in ("DEU", "CHE", "COL", "FRA", "SWE", "ARG", "BRA"):
        with pytest.raises(SandboxFirewallError):
            fw.load_canonical_npz(forbidden_iso, f"{forbidden_iso}_MARPOR_CABINET_SUPPLY_RC_S1")

    # Reset and confirm strictly clean sandbox load of ESP has 0 non-sandbox openings
    fw_clean = SandboxFirewall(project_root=ROOT)
    esp = fw_clean.load_canonical_npz("ESP", "ESP_MARPOR_CABINET_SUPPLY_RC_S1")
    assert esp["iso3"] == "ESP"
    audit = fw_clean.audit_summary()
    assert audit["firewall_intact"] is True
    assert audit["non_sandbox_files_opened_count"] == 0
    assert set(audit["countries_touched"]).issubset(ALLOWED_SANDBOX_ISO3)


def test_centered_marpor_rile_fixes_esp_gbr_nor_signs() -> None:
    fw = SandboxFirewall(project_root=ROOT)

    # ESP: 13/13 elecciones exactas (incluyendo Rajoy 2011 y 2016 > 0)
    esp = fw.load_canonical_npz("ESP", "ESP_MARPOR_CABINET_SUPPLY_RC_S1")
    ch_e = {name: esp["state_raw"][:, i] for i, name in enumerate(esp["channel_names"])}
    fc_e = compute_centered_marpor_forcing(esp["t_years"], ch_e["cab_rile_weighted"], ch_e["parl_rile_weighted"])
    # Verificar que 2011 y 2016 (Rajoy PP) pasan de negativo crudo a positivo centrado
    for yr_target in (2011, 2016):
        idx = int(np.argmin(np.abs(esp["t_years"] - yr_target)))
        assert fc_e["r_cab"][idx] < 0.0
        assert fc_e["delta_r"][idx] > 5.0
        assert fc_e["s_rel"][idx] == 1.0

    # GBR: Blair 1997/2001 (< 0) y Cameron 2015 / May 2017 (> 0)
    gbr = fw.load_canonical_npz("GBR", "GBR_MARPOR_CABINET_SUPPLY_RC_S1")
    ch_g = {name: gbr["state_raw"][:, i] for i, name in enumerate(gbr["channel_names"])}
    fc_g = compute_centered_marpor_forcing(gbr["t_years"], ch_g["cab_rile_weighted"], ch_g["parl_rile_weighted"])
    for yr_blair in (1997, 2001):
        idx = int(np.argmin(np.abs(gbr["t_years"] - yr_blair)))
        assert fc_g["r_cab"][idx] > 0.0
        assert fc_g["delta_r"][idx] < 0.0
        assert fc_g["s_rel"][idx] == -1.0
    for yr_tory in (2015, 2017):
        idx = int(np.argmin(np.abs(gbr["t_years"] - yr_tory)))
        assert fc_g["r_cab"][idx] < 0.0
        assert fc_g["delta_r"][idx] > 5.0
        assert fc_g["s_rel"][idx] == 1.0

    # NOR: Solberg 2013 (> 0 centrado frente a < 0 crudo)
    nor = fw.load_canonical_npz("NOR", "NOR_MARPOR_CABINET_SUPPLY_RC_S1")
    ch_n = {name: nor["state_raw"][:, i] for i, name in enumerate(nor["channel_names"])}
    fc_n = compute_centered_marpor_forcing(nor["t_years"], ch_n["cab_rile_weighted"], ch_n["parl_rile_weighted"])
    idx_sol = int(np.argmin(np.abs(nor["t_years"] - 2013.7)))
    assert fc_n["r_cab"][idx_sol] < 0.0
    assert fc_n["delta_r"][idx_sol] > 4.0
    assert fc_n["s_rel"][idx_sol] == 1.0

    assert fw.audit_summary()["non_sandbox_files_opened_count"] == 0


def test_psi_loop_zero_mechanical_bias_on_iid_markov() -> None:
    """Bajo nulo Markov sin memoria + ruido electoral MA(1), Psi_loop (3a y 3b) no exhibe sesgo mecánico."""
    t_long = np.linspace(1945.0, 2024.75, 320, dtype=np.float64)
    n_rep = 60
    fp_3a = 0
    fp_3b = 0
    for r in range(n_rep):
        rng = np.random.default_rng(deterministic_seed("TEST_PSI_NULL", r))
        ex = _generate_exog_4yr_markov_forcing(t_long, rng, p_turn=0.35)
        res = evaluate_metric3_psi_loop(
            ex["t_elec"],
            ex["delta_v_inc"],
            ex["pre_exposure_elec"],
            ex["pre_tenure_elec"],
            ex["s_elec"],
            n_perm=199,
            rng=rng,
        )
        if res["arm_3a_incumbent_vote_loss"]["vs_abs_exposure"]["detected"]:
            fp_3a += 1
        if res["arm_3b_alternation_hazard"]["detected"]:
            fp_3b += 1

    # Tolerancia binomial conservadora para N=60 (esperado <= 3 de 60; cota superior <= 0.12)
    assert (fp_3a / n_rep) <= 0.12
    assert (fp_3b / n_rep) <= 0.12


def test_pilot_determinism_and_strict_json_artifact() -> None:
    # Determinismo de semilla BLAKE2b y batería rápida (n_mc=6) idéntica en 2 corridas
    b1 = run_oracle_calibration_battery(n_mc=6, workers=1, n_shifts_mc=29, n_perm_mc=49)
    b2 = run_oracle_calibration_battery(n_mc=6, workers=1, n_shifts_mc=29, n_perm_mc=49)
    assert b1["oracles"] == b2["oracles"]
    raw = dumps_strict_json(b1)
    assert "NaN" not in raw and "Infinity" not in raw
    parsed = json.loads(raw)
    assert set(parsed["oracles"].keys()) == {
        "N2_OU1D",
        "N5_OU2D_REV",
        "N_HYBRID_EXOG_STEP",
        "N_SLUTSKY_DYAD",
        "P_HYBRID_THERMO_MOD",
        "P2_THERMOSTAT",
    }
