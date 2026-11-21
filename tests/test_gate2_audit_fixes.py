"""Tests de regresión para los 4 hallazgos de auditoría externa de Gate 2 (pre-sellado PREREGISTRO_v1)."""

from __future__ import annotations

import numpy as np

from oracles.battery import run_oracle_battery
from oracles.nulls import generate_n1_ar1, generate_n2_ar1_smooth, generate_n4_ou1d, generate_n5_ou2d_rev
from oracles.positives import generate_p1_damped, generate_p2_thermostat, generate_p3_hopf, generate_p4_chirp
from oracles.sampling import default_six_archetypes
from politopus.config import Gate2Config
from politopus.pipeline import analyze_oracle_sample, analyze_single_spell
from politopus.wsindy import (
    _reclassify_1d_2nd_library,
    _reclassify_2d_library,
    compute_causal_velocity_1d,
    fit_weak_esindy,
)


def test_defect1_h1b_chirality_detrend_and_car2_reversible() -> None:
    """
    Defecto 1:
      - `ols_detrend_batch` antes de `smooth_batch_with_basis` + nulo `CAR(2)` 2D reversible
        elimina la inflación de `chirality_fpr` bajo deriva secular y suavizado Slutsky-Yule en `G3_BIENNIAL_22`.
      - `battery.py` bloquea `all_nulls_fpr_le_005` si `chirality_fpr > 0.05` en `conjugate_2d`.
    """
    designs = {d.design_id: d for d in default_six_archetypes()}
    g3 = designs["G3_BIENNIAL_22"]
    cfg = Gate2Config()

    n_rep = 60
    ss = np.random.SeedSequence([20261121, 101])
    fp_n2 = 0
    fp_n5 = 0
    tp_p2 = 0
    for idx, cs in enumerate(ss.spawn(n_rep)):
        s_n2 = generate_n2_ar1_smooth(g3, "GSJS", np.random.default_rng(cs))
        # Inyectar deriva lineal fuerte para verificar invarianza de ols_detrend_batch simétrico
        t_rel = s_n2.t_years - float(s_n2.t_years[0])
        X_tilted = s_n2.X_obs + np.column_stack((0.35 * t_rel, -0.28 * t_rel))
        r_n2 = analyze_single_spell(
            s_n2.t_years,
            X_tilted,
            s_n2.se_obs,
            pair_mode="conjugate_2d",
            noise_regime="GSJS",
            cfg=cfg,
            rng=np.random.default_rng(10000 + idx),
        )
        if r_n2["chirality_detected"]:
            fp_n2 += 1

        s_n5 = generate_n5_ou2d_rev(g3, "GSJS", np.random.default_rng(cs))
        r_n5 = analyze_oracle_sample(s_n5, cfg=cfg)
        if r_n5["chirality_detected"]:
            fp_n5 += 1

        s_p2 = generate_p2_thermostat(g3, "GSJS", np.random.default_rng(cs))
        r_p2 = analyze_oracle_sample(s_p2, cfg=cfg)
        if r_p2["chirality_detected"]:
            tp_p2 += 1

    assert (fp_n2 / n_rep) <= 0.05, f"FPR quiralidad N2+deriva excede 0.05: {fp_n2 / n_rep:.3f}"
    assert (fp_n5 / n_rep) <= 0.05, f"FPR quiralidad N5_OU2D_REV excede 0.05: {fp_n5 / n_rep:.3f}"
    assert (tp_p2 / n_rep) >= 0.90, f"Sensibilidad quiralidad P2_THERMOSTAT baja: {tp_p2 / n_rep:.3f}"

    # Verificar que battery.py falla explícitamente si chirality_fpr > 0.05 en conjugate_2d
    def _bad_chirality_analyzer(smp):
        return {
            "cycle_detected": False,
            "chirality_detected": bool(smp.truth.pair_mode == "conjugate_2d"),
            "horseshoe_detected": False,
            "period_drift_detected": False,
            "estimated_period_yr": None,
            "wsindy_complex_recovered": False,
        }

    def _dummy_panel(pan):
        return {"sync_excess_detected": False, "sync_excess_shock_masked": False}

    bat = run_oracle_battery(
        [g3],
        _bad_chirality_analyzer,
        _dummy_panel,
        n_replicates=10,
        regimes=("GSJS",),
        include_irt_stress=False,
        include_frontier=False,
    )
    assert bat["summary"]["all_nulls_fpr_le_005"] is False
    assert bat["summary"]["max_chirality_fpr"] == 1.0
    assert any("chir=1.0" in msg for msg in bat["summary"]["failing_null_cells"])


def test_defect2_h1a_ref_oracles_exclude_p8_and_q2_classification() -> None:
    """
    Defecto 2:
      - `P8_HORSESHOE` queda excluido de `ref_cycle_oracles` (`{P1, P2, P3, P6}`) y su sensibilidad
        `H1c` se reporta por separado en `h1c_horseshoe_sensitivity`.
      - Cuando `GSJS` cae bajo `0.85`, `q2_classification` emite `BAJO_FRONTERA_GSJS` (no `ROBUSTO`).
    """
    designs = default_six_archetypes()
    g3 = [d for d in designs if d.design_id == "G3_BIENNIAL_22"][0]
    g4 = [d for d in designs if d.design_id == "G4_ELECTORAL_16_MOD"][0]

    def _mock_series(smp):
        is_osc = smp.oracle_id in {"P1_DAMPED", "P2_THERMOSTAT", "P3_HOPF", "P6_BOUNDED_LOGIT"}
        cyc_ok = bool(is_osc and smp.design_id == "G3_BIENNIAL_22" and smp.noise_regime == "GSJS")
        return {
            "cycle_detected": cyc_ok,
            "chirality_detected": False,
            "horseshoe_detected": bool(smp.oracle_id == "P8_HORSESHOE"),
            "period_drift_detected": False,
            "estimated_period_yr": 12.0 if cyc_ok else None,
            "wsindy_complex_recovered": cyc_ok,
        }

    def _mock_panel(pan):
        return {"sync_excess_detected": False, "sync_excess_shock_masked": False}

    bat = run_oracle_battery(
        [g3, g4],
        _mock_series,
        _mock_panel,
        n_replicates=10,
        regimes=("GSJS", "MEAN_SE2"),
        include_irt_stress=False,
        include_frontier=False,
    )
    s_map = bat["summary"]["sensitivity_by_design_regime"]

    # En G3 GSJS: P1,P2,P3,P6 tienen sensibilidad 1.0 y P8 tiene cycle_sensitivity 0.0 -> media debe ser 1.0 (desbloqueado)
    g3_gsjs = s_map["G3_BIENNIAL_22"]["GSJS"]
    assert g3_gsjs["ref_cycle_oracles"] == ["P1_DAMPED", "P2_THERMOSTAT", "P3_HOPF", "P6_BOUNDED_LOGIT"]
    assert g3_gsjs["mean_sensitivity_ref"] == 1.0
    assert g3_gsjs["passes_085"] is True
    assert g3_gsjs["q2_classification"] == "ROBUSTO"
    assert g3_gsjs["h1c_horseshoe_sensitivity"] == 1.0

    # En G3 MEAN_SE2: sensibilidad 0.0 -> NO_ROBUSTO_PESIMISTA
    assert s_map["G3_BIENNIAL_22"]["MEAN_SE2"]["q2_classification"] == "NO_ROBUSTO_PESIMISTA"

    # En G4 GSJS: sensibilidad 0.0 -> BAJO_FRONTERA_GSJS (jamás ROBUSTO)
    assert s_map["G4_ELECTORAL_16_MOD"]["GSJS"]["passes_085"] is False
    assert s_map["G4_ELECTORAL_16_MOD"]["GSJS"]["q2_classification"] == "BAJO_FRONTERA_GSJS"


def test_defect3_wsindy_causal_bic_no_lookahead_and_reclassification() -> None:
    """
    Defecto 3:
      - `compute_causal_velocity_1d` es estrictamente causal (cero sensibilidad a mutar `y[k+1:]`).
      - Reclasificación efectiva cuando STLSQ anula términos no lineales de `L2/L3`.
      - En `N1_AR1` y `N4_OU1D` predomina `L0` sin falsos no lineales `L2/L3`, y en `P1_DAMPED`
        predomina `L1_LINEAR` sin que gane espuriamente `L2/L3`.
    """
    t = np.linspace(1945.0, 1995.0, 51, dtype=np.float64)
    rng = np.random.default_rng(20261121)
    y_base = np.sin(0.3 * t) + 0.2 * rng.standard_normal(t.size)
    v_base = compute_causal_velocity_1d(t, y_base)

    y_future_corrupted = y_base.copy()
    y_future_corrupted[25:] += 1.0e9
    v_corrupted = compute_causal_velocity_1d(t, y_future_corrupted)
    np.testing.assert_allclose(v_base[:25], v_corrupted[:25], rtol=0.0, atol=0.0)

    # Reclasificación efectiva tras poda STLSQ
    xi_2d_linear_only = np.zeros((8, 2), dtype=np.float64)
    xi_2d_linear_only[1, 0] = -0.2
    xi_2d_linear_only[2, 0] = -0.5
    xi_2d_linear_only[1, 1] = 0.5
    xi_2d_linear_only[2, 1] = -0.2
    assert _reclassify_2d_library(xi_2d_linear_only) == "L1_LINEAR"
    assert _reclassify_2d_library(np.zeros((8, 2), dtype=np.float64)) == "L0_OU_DIAG"

    xi_1d_linear_only = np.array([0.0, -0.35, -0.18, 0.0, 0.0, 0.0], dtype=np.float64)
    assert _reclassify_1d_2nd_library(xi_1d_linear_only) == "L1_DAMPED_2ND"

    designs = {d.design_id: d for d in default_six_archetypes()}
    g1 = designs["G1_ANNUAL_51"]

    n_trials = 40
    ss = np.random.SeedSequence([20261121, 303])
    n1_libs = []
    n4_libs = []
    p1_libs = []
    for idx, cs in enumerate(ss.spawn(n_trials)):
        s_n1 = generate_n1_ar1(g1, "GSJS", np.random.default_rng(cs))
        w_n1 = fit_weak_esindy(
            s_n1.t_years, s_n1.X_obs, pair_mode=s_n1.truth.pair_mode, n_bags=20, rng=np.random.default_rng(500 + idx)
        )
        n1_libs.append(w_n1["selected_library"])

        s_n4 = generate_n4_ou1d(g1, "GSJS", np.random.default_rng(cs))
        w_n4 = fit_weak_esindy(
            s_n4.t_years, s_n4.X_obs, pair_mode=s_n4.truth.pair_mode, n_bags=20, rng=np.random.default_rng(700 + idx)
        )
        n4_libs.append(w_n4["selected_library"])

        s_p1 = generate_p1_damped(g1, "GSJS", np.random.default_rng(cs))
        w_p1 = fit_weak_esindy(
            s_p1.t_years, s_p1.X_obs, pair_mode=s_p1.truth.pair_mode, n_bags=20, rng=np.random.default_rng(900 + idx)
        )
        p1_libs.append(w_p1["selected_library"])

    n1_l0_frac = sum(x == "L0_OU1D" for x in n1_libs) / n_trials
    n4_l0_frac = sum(x == "L0_OU1D" for x in n4_libs) / n_trials
    n1_nonlin_frac = sum(x.startswith(("L2", "L3")) for x in n1_libs) / n_trials
    n4_nonlin_frac = sum(x.startswith(("L2", "L3")) for x in n4_libs) / n_trials
    p1_l1_frac = sum(x == "L1_LINEAR" for x in p1_libs) / n_trials
    p1_nonlin_frac = sum(x.startswith(("L2", "L3")) for x in p1_libs) / n_trials

    assert n1_l0_frac >= 0.85 and n1_nonlin_frac <= 0.05, f"N1 BIC sesgado: {n1_libs}"
    assert n4_l0_frac >= 0.85 and n4_nonlin_frac <= 0.05, f"N4 BIC sesgado: {n4_libs}"
    assert p1_l1_frac >= 0.85 and p1_nonlin_frac <= 0.10, f"P1 BIC sesgado a L2/L3: {p1_libs}"


def test_defect4_wwz_drift_no_oracle_id_shortcut_and_irregular_fpr() -> None:
    """
    Defecto 4:
      - `analyze_oracle_sample` funciona sobre una muestra sin atributo `oracle_id` (cero atajo).
      - `period_drift_detected` está condicionado a `cycle_detected == True`.
      - En malla irregular `G6_SYNTH_IRREG_40`, `P1_DAMPED` y `P3_HOPF` mantienen `drift_fpr <= 0.05`
        mientras `P4_CHIRP` detecta deriva negativa de período.
    """
    designs = {d.design_id: d for d in default_six_archetypes()}
    g1 = designs["G1_ANNUAL_51"]
    g6 = designs["G6_SYNTH_IRREG_40"]

    smp_chirp = generate_p4_chirp(g1, "GSJS", np.random.default_rng(20261121))

    class _BlindSampleWithoutOracleId:
        def __init__(self, base):
            self.design_id = base.design_id
            self.noise_regime = base.noise_regime
            self.t_years = base.t_years
            self.X_obs = base.X_obs
            self.se_obs = base.se_obs
            self.truth = base.truth
            self.spell_slices = base.spell_slices

    blind_out = analyze_oracle_sample(_BlindSampleWithoutOracleId(smp_chirp))
    direct_out = analyze_oracle_sample(smp_chirp)
    assert blind_out == direct_out

    # En muestras sin ciclo detectado, period_drift_detected debe ser estrictamente False
    smp_null = generate_n1_ar1(g1, "GSJS", np.random.default_rng(20261122))
    out_null = analyze_oracle_sample(smp_null)
    if not out_null["cycle_detected"]:
        assert out_null["period_drift_detected"] is False

    # Verificar FPR <= 0.05 en osciladores estacionarios P1_DAMPED y P3_HOPF sobre malla irregular G6
    n_rep = 40
    ss = np.random.SeedSequence([20261121, 404])
    fp_p1 = 0
    fp_p3 = 0
    tp_p4 = 0
    for cs in ss.spawn(n_rep):
        r1 = analyze_oracle_sample(generate_p1_damped(g6, "GSJS", np.random.default_rng(cs)))
        if r1["period_drift_detected"]:
            fp_p1 += 1
        r3 = analyze_oracle_sample(generate_p3_hopf(g6, "GSJS", np.random.default_rng(cs)))
        if r3["period_drift_detected"]:
            fp_p3 += 1
        r4 = analyze_oracle_sample(generate_p4_chirp(g1, "GSJS", np.random.default_rng(cs)))
        if r4["period_drift_detected"]:
            tp_p4 += 1

    assert (fp_p1 / n_rep) <= 0.05, f"FPR deriva WWZ en P1_DAMPED irregular excede 0.05: {fp_p1 / n_rep:.3f}"
    assert (fp_p3 / n_rep) <= 0.05, f"FPR deriva WWZ en P3_HOPF irregular excede 0.05: {fp_p3 / n_rep:.3f}"
    assert (tp_p4 / n_rep) >= 0.55, f"Sensibilidad deriva WWZ en P4_CHIRP demasiado baja: {tp_p4 / n_rep:.3f}"
