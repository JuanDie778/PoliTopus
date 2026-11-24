"""Tests de certificación `Gate 2 v2.0` (`R-G2-V2-1..8`, `G3-V2-RT5`, `RT14`, `RT15`, `RT18`, `RT20`)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from oracles.nulls import simulate_linear_sde_2d_exact
from oracles.nulls_v2 import (
    generate_n7_wdi_macro_retrospective,
    generate_n8_panel_monotone_coupled,
    generate_n10_signed_honeymoon_wear_zoh,
    generate_n11_secular_drift_noncritical,
    generate_n12_mechanical_enp_hazard,
)
from oracles.positives_v2 import (
    TARGET_ZETA_EFF_V2,
    generate_p2_thermostat_v2_scaled,
    generate_p5_critical_slowing_down,
    generate_p5b_hopf_critical_slowing_down,
    p2_thermostat_v2_matrices,
)
from oracles.sampling_v2 import default_v20_archetypes, n10_v2_target_archetypes
from politopus.data_access import PoliTensorND
from politopus.panel_fe_v2 import (
    ConstructValidityViolationError,
    evaluate_intra_term_iqr_compression,
    evaluate_q5_driscoll_kraay_two_step,
    fit_cloglog_panel_fe_enp,
)
from politopus.planes import DerivativeGuardError
from politopus.planes_v2 import (
    PLANE_REGISTRY_V20,
    PLANE_REGISTRY_V20_BY_FAMILY,
    ParityMismatchError,
    PlaneSpecV2,
    project_plane_v2,
)
from politopus.runners.run_gate2_v20 import (
    S2OOSQuarantineLeakError,
    load_authorized_gate2_v20_tensor,
)
from politopus.seismograph import CausalClassViolationError
from politopus.seismograph_v2 import (
    _compute_batch_re_lambda_trajectories,
    _compute_observed_causal_trajectories,
    evaluate_causal_seismograph_v2,
)
from politopus.sync_v2 import UnempRegimeConcatenationError, evaluate_kuramoto_wdi_triple_shield_v2

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_p2_thermostat_v2_exact_scale_invariance() -> None:
    """R-G2-V2-4: `zeta_eff == 0.074401` y `Sigma_inf` invariantes entre `Span = 30 yr` y `196 yr`."""
    ref = p2_thermostat_v2_matrices(50.0, r_cycles=3.2)
    for sp in (30.0, 42.0, 78.0, 120.0, 196.0):
        cur = p2_thermostat_v2_matrices(sp, r_cycles=3.2)
        assert abs(cur["zeta_eff"] - TARGET_ZETA_EFF_V2) < 1e-12
        assert float(np.max(np.abs(cur["sigma_inf"] - ref["sigma_inf"]))) < 1e-12

    des_g13 = {d.design_id: d for d in default_v20_archetypes()}["G13_QUARTERLY_168_BAROMETER"]
    samp = generate_p2_thermostat_v2_scaled(des_g13, "GSJS", np.random.default_rng(7))
    assert samp.X_obs.shape == (168, 2)
    assert abs(float(samp.truth.true_damping_ratio) - TARGET_ZETA_EFF_V2) < 1e-9


def test_planes_v2_parity_mismatch_and_derivative_guard() -> None:
    """R-G2-V2-5 / G3-V2-RT5 / G3-V2-RT18: `ParityMismatchError` y `DerivativeGuardError`."""
    assert len(PLANE_REGISTRY_V20) == 9

    # EVEN x ODD en conjugate_2d dispara ParityMismatchError al instanciar
    with pytest.raises(ParityMismatchError):
        PlaneSpecV2(
            family="EXEC_APPROVAL_QUARTERLY",
            plane_id="illegal_mixed_parity_conjugate",
            channels=("raw_net_approval_qtr", "exec_exp_stock_qtr_d8yr"),
            derived=None,
            derived_names=None,
            channel_parities=("EVEN", "ODD"),
            coupling_class="BAD_MIXED",
            smoothing_causality="PURE_FORWARD_OR_CONTEMPORANEOUS",
            pair_mode="conjugate_2d",
            hypotheses=("H1a",),
        )

    # Canal deterministic_counter=True / wsindy_derivative_allowed=False dispara DerivativeGuardError
    t = 1980.125 + np.arange(20, dtype=np.float64) * 0.25
    y = np.floor(t).astype(np.int32)
    X = np.random.default_rng(1).standard_normal((20, 4))
    ts = PoliTensorND(
        tensor_id="SYNTH_EAD_TEST",
        relpath="data/canonical/panels/s1_dev/SYNTH_EAD_TEST.npz",
        country_iso3="GBR",
        family="EXEC_APPROVAL_QUARTERLY",
        clock_type="quarterly",
        causal_class="A",
        se_semantics="sampling_error",
        split_visibility="S1_DEV",
        gate2_bucket="s1_dev_v20_ext",
        channel_names=(
            "signed_exec_approval_qtr",
            "raw_net_approval_qtr",
            "exec_exp_stock_qtr_d8yr",
            "exec_unsigned_tenure_qtr_sawtooth",
        ),
        channel_causal_classes=("A", "A", "A", "A"),
        channel_se_semantics=("sampling_error", "sampling_error", "exact_count", "exact_count"),
        deterministic_counter=(False, False, False, True),
        wsindy_derivative_allowed=(True, True, True, False),
        t_years=t,
        year_ref=y,
        X=X,
        X_raw=X,
        se=np.full_like(X, np.nan),
        exog_shock_flag=np.zeros(20, dtype=np.uint8),
        meta={"channel_parities": ["ODD", "EVEN", "ODD", "UNSIGNED_INDEX"]},
    )
    bad_saw_spec = PlaneSpecV2(
        family="EXEC_APPROVAL_QUARTERLY",
        plane_id="illegal_sawtooth_plane",
        channels=("signed_exec_approval_qtr", "exec_unsigned_tenure_qtr_sawtooth"),
        derived=None,
        derived_names=None,
        channel_parities=("ODD", "UNSIGNED_INDEX"),
        coupling_class="BAD",
        smoothing_causality="PURE_FORWARD_OR_CONTEMPORANEOUS",
        pair_mode="ideology_kinematic",
        hypotheses=("H1a",),
    )
    with pytest.raises(DerivativeGuardError):
        project_plane_v2(ts, bad_saw_spec)

    # Proyección legal ODD x ODD pasa limpiamente
    ps_ok = project_plane_v2(ts, PLANE_REGISTRY_V20_BY_FAMILY["EXEC_APPROVAL_QUARTERLY"])
    assert ps_ok.channel_names == ("signed_exec_approval_qtr", "exec_exp_stock_qtr_d8yr")
    assert ps_ok.derivative_guard_passed is True


def test_seismograph_v2_blocks_tipo_b_and_dyad_ratios_g3_v2_rt14() -> None:
    """G3-V2-RT6 / G3-V2-RT14: bloqueo estricto de `EAD_DYAD_APPROVAL_QUARTERLY` y `GBR_POLICY_MOOD_ANNUAL` en Q6."""
    t = 1950.5 + np.arange(40, dtype=np.float64)
    X = np.random.default_rng(11).standard_normal((40, 2))

    with pytest.raises(CausalClassViolationError):
        evaluate_causal_seismograph_v2(
            t, X, family="EAD_DYAD_APPROVAL_QUARTERLY", causal_class="B",
            channel_causal_classes=("B", "A"), smoothing_causality="BILATERAL_DYAD_RATIOS_FORWARD_BACKWARD",
        )

    with pytest.raises(CausalClassViolationError):
        evaluate_causal_seismograph_v2(
            t, X, family="GBR_POLICY_MOOD_ANNUAL", causal_class="B",
            channel_causal_classes=("B", "A"), smoothing_causality="BILATERAL_DYAD_RATIOS_UNSMOOTHED_BACKWARD_PASS",
        )

    # Incluso intentando pasar causal_class="A" con smoothing dyad-ratios falla
    with pytest.raises(CausalClassViolationError):
        evaluate_causal_seismograph_v2(
            t, X, family="CUSTOM_TEST", causal_class="A",
            channel_causal_classes=("A", "A"), smoothing_causality="BILATERAL_DYAD_RATIOS_UNSMOOTHED_BACKWARD_PASS",
        )

    # Serie sintética N11 Tipo A pura ejecuta limpiamente el nulo compuesto
    des_g15 = {d.design_id: d for d in default_v20_archetypes()}["G15_PARL_DYNAMIC_24"]
    s11 = generate_n11_secular_drift_noncritical(des_g15, "GSJS", np.random.default_rng(9))
    out = evaluate_causal_seismograph_v2(
        s11.t_years, s11.X_obs, family="MARPOR_CABINET_SUPPLY", causal_class="A",
        channel_causal_classes=("A", "A"), smoothing_causality="PURE_FORWARD_OR_CONTEMPORANEOUS",
        n_surrogates=49, rng=np.random.default_rng(9),
    )
    assert out["status"] == "OK"
    assert out["p_value_composite"] >= max(out["p_value_ou2d"], out["p_value_n11_drift"]) - 1e-9


def test_seismograph_v204_lagged_jacobian_sign_parity_and_positive_tau() -> None:
    """Regresión v2.0.4: `Re(lambda_max) < 0` en OU 2D estable, paridad `< 1e-12`, ventana 48/8 y `tau_2d > 0` medio en P5/Hopf."""
    archs = {d.design_id: d for d in default_v20_archetypes()}
    g13 = archs["G13_QUARTERLY_168_BAROMETER"]
    g15 = archs["G15_PARL_DYNAMIC_24"]

    # 1. OU 2D estable -> Re(lambda_max) estimado estrictamente negativo y paridad exacta < 1e-12
    A_stable = np.array([[-0.50, -0.20], [0.20, -0.65]], dtype=np.float64)
    Q_stable = np.diag([0.50, 0.50]).astype(np.float64)
    rng_ou = np.random.default_rng(20261124)
    X_ou = simulate_linear_sde_2d_exact(g13.t_years, A_stable, Q_stable, rng_ou)

    obs_traj = _compute_observed_causal_trajectories(g13.t_years, X_ou, min_prefix=48, win_obs=48)
    batch_re = _compute_batch_re_lambda_trajectories(g13.t_years, X_ou[None, :, :], min_prefix=48, win_obs=48)[0]
    assert float(np.max(np.abs(obs_traj["re_lambda_max"] - batch_re))) < 1e-12
    assert float(np.mean(obs_traj["re_lambda_max"])) < 0.0
    assert float(obs_traj["re_lambda_max"][-1]) < 0.0

    # Ventana adaptativa trimestral (n >= 80 -> 48) vs electoral corto (n < 80 -> 8)
    res_g13 = evaluate_causal_seismograph_v2(
        g13.t_years,
        X_ou,
        family="EXEC_APPROVAL_QUARTERLY",
        causal_class="A",
        channel_causal_classes=("A", "A"),
        smoothing_causality="PURE_FORWARD_OR_CONTEMPORANEOUS",
        n_surrogates=29,
        rng=np.random.default_rng(77),
    )
    assert res_g13["status"] == "OK"
    assert res_g13["window_obs_used"] == 48
    assert float(res_g13["terminal_re_lambda_max"]) < 0.0

    # 2. tau_re_lambda_2d medio > 0 en P5 (sobreamortiguado) y P5b_HOPF (oscilatorio) sobre G13
    taus_p5 = []
    taus_hopf = []
    for k in range(24):
        s_p5 = generate_p5_critical_slowing_down(g13, "GSJS", np.random.default_rng(1000 + k), intensity="strong")
        r_p5 = evaluate_causal_seismograph_v2(
            s_p5.t_years,
            s_p5.X_obs,
            family="EXEC_APPROVAL_QUARTERLY",
            causal_class="A",
            channel_causal_classes=("A", "A"),
            smoothing_causality="PURE_FORWARD_OR_CONTEMPORANEOUS",
            n_surrogates=19,
            rng=np.random.default_rng(2000 + k),
        )
        taus_p5.append(float(r_p5["tau_re_lambda_2d"]))

        s_hp = generate_p5b_hopf_critical_slowing_down(g13, "GSJS", np.random.default_rng(3000 + k))
        r_hp = evaluate_causal_seismograph_v2(
            s_hp.t_years,
            s_hp.X_obs,
            family="EXEC_APPROVAL_QUARTERLY",
            causal_class="A",
            channel_causal_classes=("A", "A"),
            smoothing_causality="PURE_FORWARD_OR_CONTEMPORANEOUS",
            n_surrogates=19,
            rng=np.random.default_rng(4000 + k),
        )
        taus_hopf.append(float(r_hp["tau_re_lambda_2d"]))

    assert float(np.mean(taus_p5)) > 0.0
    assert float(np.mean(taus_hopf)) > 0.0

    # Ventana sin expandir en n < 80 (G15, N=24)
    s_g15 = generate_p5b_hopf_critical_slowing_down(g15, "GSJS", np.random.default_rng(5001))
    r_g15 = evaluate_causal_seismograph_v2(
        s_g15.t_years,
        s_g15.X_obs,
        family="MARPOR_CABINET_SUPPLY",
        causal_class="A",
        channel_causal_classes=("A", "A"),
        smoothing_causality="PURE_FORWARD_OR_CONTEMPORANEOUS",
        n_surrogates=19,
        rng=np.random.default_rng(5002),
    )
    assert r_g15["status"] == "OK"
    assert r_g15["window_obs_used"] == 8


def test_sync_v2_blocks_ilo_pre1991_and_panel_fe_v2_anti_blair_and_null_hygiene() -> None:
    """R-G2-V2-7 / G3-V2-RT18 / G3-V2-RT20: WDI ILO <1991, COL Frente Nacional, Arm 4B.2b y Q5 null."""
    rng = np.random.default_rng(31)
    g16 = {d.design_id: d for d in default_v20_archetypes()}["G16_GLOBAL_PANEL_47"]

    # 1. sync_v2 rechaza concatenación ilegal ILO < 1991
    n7 = generate_n7_wdi_macro_retrospective(g16, "GSJS", rng, n_countries=5)
    bad_wdi = {k: {y: dict(v) for y, v in d.items()} for k, d in n7.wdi_controls_by_country.items()}
    first_iso = next(iter(bad_wdi))
    bad_wdi[first_iso][1985]["wdi_unemp_ilo_pct"] = 7.2
    with pytest.raises(UnempRegimeConcatenationError):
        evaluate_kuramoto_wdi_triple_shield_v2(n7.entries, bad_wdi, n_surrogates=29, rng=rng)

    # 2. panel_fe_v2 rechaza signo ideológico no nulo en COL Frente Nacional 1958–1974
    n12 = generate_n12_mechanical_enp_hazard(rng, n_countries=10, episodes_per_country=8)
    bad_eps = list(n12.episodes) + [
        {
            "country_iso3": "COL",
            "episode_id": "COL_BAD_FN_1966",
            "source_kind": "DPI",
            "start_year": 1966,
            "end_year": 1970,
            "episode_duration_yr": 4.0,
            "turnover_or_termination_event": 1,
            "era_post1996_flag": 0,
            "enp_parliament_seats": 2.0,
            "minority_cabinet_flag": 0,
            "coalition_cabinet_flag": 1,
            "cabinet_ideology_bloc_sign": -1.0,  # ILEGAL en Frente Nacional
            "caretaker_flag": False,
            "constitutional_pact_turnover": True,
        }
    ]
    with pytest.raises(ConstructValidityViolationError):
        fit_cloglog_panel_fe_enp(bad_eps, n_permutations=19, n_boot=0, rng=rng)

    # 3. Arm 4B.2b compresión IQR intra-mandato
    t_q = 1984.125 + np.arange(120, dtype=np.float64) * 0.25
    y_q = np.floor(t_q).astype(np.int32)
    ten = np.tile(np.arange(12, dtype=np.float64) * 0.25, 10)
    app_pre = rng.normal(0.0, 16.0, size=60)
    app_post = rng.normal(0.0, 4.0, size=60)
    res_iqr = evaluate_intra_term_iqr_compression(
        [{"country_iso3": "SYN", "year_ref": y_q, "raw_net_approval_qtr": np.concatenate([app_pre, app_post]), "exec_unsigned_tenure_qtr_sawtooth": ten}],
        n_permutations=99,
        rng=rng,
    )
    assert res_iqr["status"] == "OK" and res_iqr["delta_iqr"] < 0.0

    # 4. Q5 Paso 1 nulo serializa symmetry_holds = None (G3-V2-RT20)
    n8 = generate_n8_panel_monotone_coupled(rng, n_countries=12, n_years=25)
    q5_null = evaluate_q5_driscoll_kraay_two_step(n8.observations, n_surrogates=49, rng=rng)
    if not q5_null["step1_confirmed"]:
        assert q5_null["symmetry_holds"] is None
        assert q5_null["symmetry_holds_within_035_or_ci"] is None
        assert q5_null["step2_classification"] == "NOT_EVALUATED_NO_CONFIRMED_CURVATURE"


def test_gate2_v20_blocks_s2_oos_quarantine_g3_v2_rt15() -> None:
    """G3-V2-RT15: `S2OOSQuarantineLeakError` bloquea ESP, COL y GBR completo (>=1996) en Gate 2 v2.0."""
    m_v2 = REPO_ROOT / "data" / "canonical" / "splits_manifest_v2_0.json"
    blocked_targets = [
        REPO_ROOT / "data/canonical/by_country/ESP/ESP_EAD_DYAD_APPROVAL_QUARTERLY_RC_S1.npz",
        REPO_ROOT / "data/canonical/by_country/COL/COL_COL_ELECTORAL_COMPETITION_RC_S2.npz",
        REPO_ROOT / "data/canonical/by_country/GBR/GBR_GBR_POLICY_MOOD_ANNUAL_RC_S1.npz",
    ]
    for path_bad in blocked_targets:
        with pytest.raises(S2OOSQuarantineLeakError):
            load_authorized_gate2_v20_tensor(path_bad, project_root=REPO_ROOT, manifest_path=m_v2)

    # Mientras que GBR_POLICY_MOOD_ANNUAL_S1DEV (<= 1995, N=51) sí está autorizado
    gbr_ok = load_authorized_gate2_v20_tensor(
        REPO_ROOT / "data/canonical/panels/s1_dev/GBR_GBR_POLICY_MOOD_ANNUAL_S1DEV_S1.npz",
        project_root=REPO_ROOT,
        manifest_path=m_v2,
    )
    assert gbr_ok.country_iso3 == "GBR"
    assert len(gbr_ok.year_ref) == 51
    assert int(np.max(gbr_ok.year_ref)) == 1995


def test_n10_v2_target_archetypes_and_generator_shape() -> None:
    targets = n10_v2_target_archetypes()
    assert [d.design_id for d in targets] == [
        "G9_ANNUAL_44",
        "G10_QUARTERLY_149",
        "G11_QUARTERLY_196_IRR",
        "G13_QUARTERLY_168_BAROMETER",
        "G14_QUARTERLY_124_PRES_POLL",
    ]
    s = generate_n10_signed_honeymoon_wear_zoh(targets[-1], "GSJS", np.random.default_rng(19))
    assert s.X_obs.shape == (124, 2)
    assert np.all(np.isfinite(s.X_obs))


def test_gate2_v20_full_calibration_artifacts_verified_and_unsealed() -> None:
    """Verifica artefactos reales `Gate 2 v2.0` (`1,000` reps), ceguera S2_OOS, hashes y NO sellado."""
    from politopus.io_utils import sha256_file

    assert not (REPO_ROOT / "docs" / "PREREGISTRO_v2.0_GLOBAL.json").exists()
    assert not (REPO_ROOT / "docs" / "PREREGISTRO_v2.0_GLOBAL.sha256").exists()

    json_p = REPO_ROOT / "reports" / "gate2_v2_0" / "gate2_v2_0_calibrated_thresholds.json"
    md_p = REPO_ROOT / "reports" / "gate2_v2_0" / "GATE2_V2_0_CALIBRATION_REPORT.md"
    assert json_p.is_file() and md_p.is_file()

    cal = json.loads(json_p.read_text(encoding="utf-8"))
    assert cal["run_mode"] == "full"
    assert cal["n_replicates_per_cell"] == 1000
    assert cal["preregistro_v2_0_sealed"] is False

    summ = cal["summary"]
    assert summ["s2_oos_blindness_verified"] is True
    assert summ["p2_scale_invariance_pass"] is True
    assert summ["n11_q6_fpr_le_005_pass"] is True
    assert summ["panel_nulls_q2_q4_q5_fpr_le_005_pass"] is True
    assert summ["all_hard_gates_certified"] is True

    emp = cal["empirical_s1dev_usa_calibration"]
    assert emp["s2_oos_tensors_accessed"] == 0
    assert emp["max_year_ref_loaded"] <= 1995
    assert all(b["blocked_by_causal_class_violation"] for b in emp["q6_tipo_b_block_verifications"])

    for mod_rel, expected_sha in cal["additive_v20_engine_sha256"].items():
        assert sha256_file(REPO_ROOT / mod_rel) == expected_sha
