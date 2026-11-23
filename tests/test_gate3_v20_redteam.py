"""Suite exhaustiva `pytest` de `Gate 3 v2.0` (`G3-V2-RT1 .. G3-V2-RT18` + flujo sintético extremo a extremo).

Garantía de cuarentena:
  - `0` accesos a los `47` países `S2_OOS` reales en `data/canonical/`.
  - `docs/PREREGISTRO_v2.0_GLOBAL.json` permanece sin emitir en el repositorio real.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pytest

from politopus.config import Gate2Config
from politopus.data_access import DEFAULT_PROJECT_ROOT, PoliTensorND
from politopus.gate3_v2 import (
    EXPECTED_SCHEMA_VERSION_V2,
    FROZEN_ENGINE_MODULES_V20,
    CausalClassViolationError,
    ChamberOrderViolationError,
    ConstructValidityViolationError,
    DerivativeGuardError,
    FDRHygieneViolationError,
    Gate3V2IntegrityError,
    IrregularGridError,
    IsolatedHoldoutSliceError,
    MasterRunAlreadySealedError,
    OracleFPRViolationError,
    ParityMismatchError,
    PostStage1BenchmarkContaminationError,
    PreregSealError,
    PreregWaveNotReadyError,
    QuarantineViolationError,
    ReportProvenanceError,
    S2OOSQuarantineLeakError,
    UnempRegimeConcatenationError,
    ZeroRetuningViolationError,
    load_gate3_v2_contracts,
    resolve_ead_smoothed_sensitivity_spec,
    resolve_primary_plane_spec_for_gate3_v2,
    run_gate3_v2_preflight,
    run_gate3_v2_redteam,
    seal_preregistro_v20,
    verify_gate3_v2_ast_isolation,
    verify_preregistro_v20_seal,
)
from politopus.gate3_v2.chamber_3a_v2 import run_chamber_3a_v2
from politopus.gate3_v2.chamber_3b_v2 import (
    run_chamber_3b_v2_scan,
    scan_3b2_institutional_friction_v2,
    verify_chamber_3a_v2_seal_intact,
)
from politopus.gate3_v2.fdr_v2 import (
    HypothesisEntryV2,
    build_fdr_ledger_v2,
    classify_six_state_epistemic_status_v2,
    evaluate_power_eligibility_v2,
    pool_for_country_v2,
    select_primary_f1_clock_for_country,
)
from politopus.gate3_v2.manifesto_q1_v2 import evaluate_prospective_continuation_1996
from politopus.gate3_v2.manifesto_q2_v2 import assert_wdi_unemp_regime_hygiene_v2
from politopus.gate3_v2.manifesto_q4_v2 import evaluate_arm_4b2_wear_and_iqr_v2
from politopus.gate3_v2.manifesto_q5_v2 import resolve_manifesto_q5_v2_verdict
from politopus.gate3_v2.manifesto_q6_v2 import evaluate_single_tensor_q6_v2
from politopus.gate3_v2.redteam_v2 import _make_synth_ead_5ch_tensor, _make_synth_gbr_mood_tensor
from politopus.gate3_v2.report_builder_v2 import (
    compile_stage2_global_report,
    validate_3c_v2_triangulation_payload,
    verify_parte_i_v2_numeric_provenance,
)
from politopus.gate3_v2.vault_loader_v2 import (
    LoadedStage2VaultBundle,
    VaultAccessAuditV2,
    assert_iaaft_allowed_v2,
    enforce_colombia_frente_nacional_tensor_guard,
    load_single_gate3_v2_tensor,
    load_stage2_vault_bundle,
    project_primary_plane_v2,
)
from politopus.io_utils import write_json_lf, write_text_lf
from politopus.panel_fe_v2 import fit_cloglog_panel_fe_enp
from politopus.planes_v2 import PlaneSpecV2, project_plane_v2
from politopus.runners.run_gate3_v2 import execute_cli_v2


def _seal_tmp_json(path: Path, payload: Dict[str, Any]) -> str:
    digest = write_json_lf(path, payload)
    write_text_lf(path.with_suffix(".sha256"), f"{digest}  {path.name}\n")
    return digest


def _make_synth_marpor_supply(country_iso3: str, seed: int = 11) -> PoliTensorND:
    rng = np.random.default_rng(seed)
    t = np.arange(1952.0, 2024.0, 4.0, dtype=np.float64)
    yr = t.astype(np.int32)
    c0 = 18.0 * np.sin(2.0 * np.pi * (t - 1952.0) / 20.0) + rng.normal(0.0, 2.0, size=t.size)
    c1 = c0 + rng.normal(0.0, 1.0, size=t.size)
    c2 = 15.0 * np.cos(2.0 * np.pi * (t - 1952.0) / 20.0) + rng.normal(0.0, 1.5, size=t.size)
    c3 = 0.4 * np.cos(2.0 * np.pi * (t - 1952.0) / 20.0)
    c4 = 0.3 * np.cos(2.0 * np.pi * (t - 1952.0) / 20.0)
    X = np.ascontiguousarray(np.column_stack((c0, c1, c2, c3, c4)), dtype=np.float64)
    return PoliTensorND(
        tensor_id=f"{country_iso3}_MARPOR_SYNTH",
        relpath=f"data/canonical/by_country/{country_iso3}/MARPOR_CABINET_SUPPLY.npz",
        country_iso3=country_iso3,
        family="MARPOR_CABINET_SUPPLY",
        clock_type="electoral",
        causal_class="A",
        se_semantics="none",
        split_visibility="S2_OOS_AND_S3_MODERN_HOLDOUT",
        gate2_bucket="gate3_v2_vault",
        channel_names=(
            "composite_supply_rile",
            "cab_rile_weighted",
            "parl_rile_weighted",
            "cab_exp_stock_elec_d3yr",
            "cab_exp_stock_elec_d8yr",
        ),
        channel_causal_classes=("A", "A", "A", "A", "A"),
        channel_se_semantics=("none", "none", "none", "exact_count", "exact_count"),
        deterministic_counter=(False, False, False, False, False),
        wsindy_derivative_allowed=(True, True, True, True, True),
        t_years=t,
        year_ref=yr,
        X=X,
        X_raw=X.copy(),
        se=np.full_like(X, np.nan),
        exog_shock_flag=np.zeros(t.size, dtype=np.uint8),
        meta={"tensor_family": "MARPOR_CABINET_SUPPLY", "ideology_kind": "dynamic"},
    )


def test_contracts_v202_and_20_frozen_modules_integrity() -> None:
    contracts = load_gate3_v2_contracts(DEFAULT_PROJECT_ROOT)
    assert contracts.schema_version == EXPECTED_SCHEMA_VERSION_V2 == "gate3_contracts_v2.0.2"
    assert contracts.signed_approval_promoted_to_3a is False
    assert contracts.ead_primary_plane_id == "v2_ead_dyad_unsmoothed_vs_stock_d8yr"
    assert contracts.ead_smoothed_sensitivity_plane_id == "v2_ead_dyad_smoothed_vs_stock_d8yr"
    assert len(FROZEN_ENGINE_MODULES_V20) == 20

    ead_spec = resolve_primary_plane_spec_for_gate3_v2("EAD_DYAD_APPROVAL_QUARTERLY", contracts)
    assert ead_spec.plane_id == "v2_ead_dyad_unsmoothed_vs_stock_d8yr"
    assert ead_spec.channels == ("signed_ead_unsmoothed_qtr", "exec_exp_stock_qtr_d8yr")
    sm_spec = resolve_ead_smoothed_sensitivity_spec(contracts)
    assert sm_spec.plane_id == "v2_ead_dyad_smoothed_vs_stock_d8yr"


_CACHED_RT_REPORT: Dict[str, Any] | None = None


def _get_cached_rt_report() -> Dict[str, Any]:
    global _CACHED_RT_REPORT
    if _CACHED_RT_REPORT is None:
        _CACHED_RT_REPORT = run_gate3_v2_redteam(DEFAULT_PROJECT_ROOT)
    return _CACHED_RT_REPORT


def test_all_18_redteam_vectors_suite_dry_run() -> None:
    rep = _get_cached_rt_report()
    assert rep["status"] == "PASS_ZERO_VIOLATIONS"
    assert rep["total_vectors"] == 18
    assert rep["passed_vectors"] == 18
    assert rep["real_s2_oos_files_accessed"] == 0
    ids = [v["id"] for v in rep["vectors"]]
    assert ids == [f"G3-V2-RT{i}" for i in range(1, 19)]


@pytest.mark.parametrize("vector_id", [f"G3-V2-RT{i}" for i in range(1, 19)])
def test_redteam_v2_vector_individually_verified(vector_id: str) -> None:
    rep = _get_cached_rt_report()
    by_id = {v["id"]: v for v in rep["vectors"]}
    assert vector_id in by_id
    assert by_id[vector_id]["passed"] is True
    assert len(str(by_id[vector_id]["detail"])) >= 10


def test_rt1_rt2_rt3_rt4_prereg_sealing_wave_and_retuning_locks(tmp_path: Path) -> None:
    # RT1: --execute-stage2-global bloqueado en el repo real porque PREREGISTRO_v2.0_GLOBAL.json no está sellado
    assert not (DEFAULT_PROJECT_ROOT / "docs" / "PREREGISTRO_v2.0_GLOBAL.json").exists()
    with pytest.raises(PreregSealError):
        execute_cli_v2(["--execute-stage2-global"])

    # RT3: wave == v2.0a_open bloquea --seal-prereg-v2 sin override humano
    sp_open = tmp_path / "splits_open.json"
    _seal_tmp_json(sp_open, {"manifest_version": "gate1_splits_v2.0", "wave": "v2.0a_open", "tensors": []})
    with pytest.raises(PreregWaveNotReadyError):
        seal_preregistro_v20(
            DEFAULT_PROJECT_ROOT,
            prereg_out_path=tmp_path / "PREREG_FAIL.json",
            splits_manifest_path=sp_open,
        )

    # RT3b: FPR > 0.050 en N11 bloquea el sellado
    sp_marpor = tmp_path / "splits_marpor.json"
    _seal_tmp_json(sp_marpor, {"manifest_version": "gate1_splits_v2.0", "wave": "v2.0b_marpor", "tensors": []})
    bad_g2 = json.loads(
        (DEFAULT_PROJECT_ROOT / "reports" / "gate2_v2_0" / "gate2_v2_0_calibrated_thresholds.json").read_text(
            encoding="utf-8"
        )
    )
    bad_g2["n11_secular_drift_certification"]["max_fpr_q6_alert"] = 0.071
    bad_g2_p = tmp_path / "bad_g2.json"
    write_json_lf(bad_g2_p, bad_g2)
    with pytest.raises(OracleFPRViolationError):
        seal_preregistro_v20(
            DEFAULT_PROJECT_ROOT,
            prereg_out_path=tmp_path / "PREREG_BAD_FPR.json",
            splits_manifest_path=sp_marpor,
            gate2_thresholds_path=bad_g2_p,
        )

    # Sellado válido sobre wave == v2.0b_marpor en tmp_path + RT2 adulteración + RT4 deriva Gate2Config
    pr_ok = tmp_path / "PREREGISTRO_v2.0_GLOBAL.json"
    res_seal = seal_preregistro_v20(
        DEFAULT_PROJECT_ROOT,
        prereg_out_path=pr_ok,
        splits_manifest_path=DEFAULT_PROJECT_ROOT / "data" / "canonical" / "splits_manifest_v2_0.json",
        allow_wave_override=True,
        override_reason="Prueba sintética unitaria aislada en tmp_path.",
    )
    assert res_seal["sealed"] is True
    assert res_seal["signed_approval_promoted_to_3a"] is False
    ver = verify_preregistro_v20_seal(DEFAULT_PROJECT_ROOT, prereg_path=pr_ok)
    assert ver["verified"] is True

    # RT4: re-ajuste de umbral bloqueado
    with pytest.raises(ZeroRetuningViolationError):
        run_gate3_v2_preflight(
            DEFAULT_PROJECT_ROOT,
            prereg_path=pr_ok,
            require_sealed_prereg=True,
            cfg_override_for_test=dataclasses.replace(Gate2Config(), cycle_kinematic_gls_alpha=0.10),
        )

    # RT2: adulteración de 1 byte bloqueada
    write_text_lf(pr_ok, pr_ok.read_text(encoding="utf-8") + "\n")
    with pytest.raises(PreregSealError):
        verify_preregistro_v20_seal(DEFAULT_PROJECT_ROOT, prereg_path=pr_ok)


def test_rt5_rt6_rt7_rt8_rt9_planes_continuation_and_quarantine_locks(tmp_path: Path) -> None:
    contracts = load_gate3_v2_contracts(DEFAULT_PROJECT_ROOT)
    ts_ead = _make_synth_ead_5ch_tensor("ESP")

    # RT5: sawtooth bloqueado en derivadas
    with pytest.raises(DerivativeGuardError):
        project_plane_v2(
            ts_ead,
            PlaneSpecV2(
                family="EAD_DYAD_APPROVAL_QUARTERLY",
                plane_id="bad_sawtooth",
                channels=("signed_ead_unsmoothed_qtr", "exec_unsigned_tenure_qtr_sawtooth"),
                derived=None,
                derived_names=None,
                channel_parities=("UNSIGNED_INDEX", "UNSIGNED_INDEX"),
                coupling_class="TEST",
                smoothing_causality="BILATERAL_DYAD_RATIOS_UNSMOOTHED_BACKWARD_PASS",
                pair_mode="competition_2d",
                hypotheses=("H1a",),
            ),
        )

    # RT6: EVEN x ODD bloqueado en conjugate_2d
    with pytest.raises(ParityMismatchError):
        project_plane_v2(
            ts_ead,
            PlaneSpecV2(
                family="EAD_DYAD_APPROVAL_QUARTERLY",
                plane_id="bad_parity",
                channels=("raw_net_ead_unsmoothed_qtr", "exec_exp_stock_qtr_d8yr"),
                derived=None,
                derived_names=None,
                channel_parities=("EVEN", "ODD"),
                coupling_class="TEST",
                smoothing_causality="BILATERAL_DYAD_RATIOS_UNSMOOTHED_BACKWARD_PASS",
                pair_mode="conjugate_2d",
                hypotheses=("H1a", "H1b"),
            ),
        )

    # RT7: recorte aislado >= 1996 bloqueado
    ps_full = project_primary_plane_v2(ts_ead, contracts=contracts)
    mask_96 = ps_full.year_ref >= 1996
    ps_iso = dataclasses.replace(
        ps_full,
        t_years=ps_full.t_years[mask_96][:40],
        year_ref=ps_full.year_ref[mask_96][:40],
        X=ps_full.X[mask_96][:40],
        X_raw=ps_full.X_raw[mask_96][:40],
        se=ps_full.se[mask_96][:40],
        exog_shock_flag=ps_full.exog_shock_flag[mask_96][:40],
    )
    with pytest.raises(IsolatedHoldoutSliceError):
        evaluate_prospective_continuation_1996(ps_iso, b_base=19, b_max=19)

    # RT8: malla irregular bloquea IAAFT + rebanada Gate 2 bloqueada en Gate 3
    t_irr = np.array([1977.0, 1979.0, 1982.8, 1986.5, 1989.8, 1993.4, 1996.2, 2000.2, 2004.2, 2008.2, 2015.9, 2016.5])
    ts_irr = dataclasses.replace(
        ts_ead,
        t_years=t_irr,
        year_ref=np.floor(t_irr).astype(np.int32),
        X=ts_ead.X[: t_irr.size],
        X_raw=ts_ead.X_raw[: t_irr.size],
        se=ts_ead.se[: t_irr.size],
        exog_shock_flag=ts_ead.exog_shock_flag[: t_irr.size],
    )
    with pytest.raises(IrregularGridError):
        assert_iaaft_allowed_v2(ts_irr, contracts)

    s1_rel = "data/canonical/panels/s1_dev/SYNTH_G2.npz"
    s1_p = tmp_path / s1_rel
    s1_p.parent.mkdir(parents=True, exist_ok=True)
    s1_p.write_bytes(b"g2slice")
    oos_rel = "data/canonical/by_country/ESP/SYNTH_OOS.npz"
    oos_p = tmp_path / oos_rel
    oos_p.parent.mkdir(parents=True, exist_ok=True)
    oos_p.write_bytes(b"oos")
    sp_tmp = tmp_path / "data/canonical/splits_manifest_v2_0.json"
    _seal_tmp_json(
        sp_tmp,
        {
            "manifest_version": "gate1_splits_v2.0",
            "gate2_authorized_relpaths": [s1_rel],
            "tensors": [
                {"relpath": s1_rel, "allowed_in_gate2": True},
                {"relpath": oos_rel, "allowed_in_gate2": False},
            ],
        },
    )
    with pytest.raises(QuarantineViolationError):
        load_single_gate3_v2_tensor(s1_p, mode="stage2_global", contracts=contracts, manifest_path=sp_tmp, project_root=tmp_path)

    # RT9: S2OOSQuarantineLeakError en dry_run
    with pytest.raises(S2OOSQuarantineLeakError):
        load_single_gate3_v2_tensor(oos_p, mode="dry_run", contracts=contracts, manifest_path=sp_tmp, project_root=tmp_path)
    with pytest.raises(S2OOSQuarantineLeakError):
        load_stage2_vault_bundle(project_root=tmp_path, mode="dry_run", contracts=contracts, manifest_path=sp_tmp)


def test_rt10_rt11_rt14_ead_arm4b2_enabled_q6_blocked_and_fdr_hygiene() -> None:
    contracts = load_gate3_v2_contracts(DEFAULT_PROJECT_ROOT)
    ead_esp = _make_synth_ead_5ch_tensor("ESP")
    ead_col = _make_synth_ead_5ch_tensor("COL")
    gbr_mood = _make_synth_gbr_mood_tensor()

    # RT10: USA bloqueado en FDR de Stage 2
    with pytest.raises(PostStage1BenchmarkContaminationError):
        pool_for_country_v2("USA")

    # RT11: AutoDowngradeTo3B impide que EAD o EXEC_APPROVAL sean seleccionados como reloj F1
    assert select_primary_f1_clock_for_country([ead_esp], signed_approval_promoted_to_3a=False) is None
    marpor_esp = _make_synth_marpor_supply("ESP")
    chosen = select_primary_f1_clock_for_country([ead_esp, marpor_esp], signed_approval_promoted_to_3a=False)
    assert chosen is not None and chosen.family == "MARPOR_CABINET_SUPPLY"

    pow_ok = evaluate_power_eligibility_v2("G13_MARPOR_ELECTORAL_20", "F1", {})
    e_dup1 = HypothesisEntryV2(
        hypothesis_uid="F1::PRIMARY_BLIND::ESP::A",
        country_iso3="ESP",
        pool="PRIMARY_BLIND",
        fdr_family="F1",
        spell_id="A",
        family_name="MARPOR_CABINET_SUPPLY",
        test_label="A",
        p_value_gsjs=0.01,
        structural_gates_passed_gsjs=True,
        confirmed_mean_se2=True,
        power=pow_ok,
        extra={},
    )
    e_dup2 = dataclasses.replace(e_dup1, hypothesis_uid="F1::PRIMARY_BLIND::ESP::B", spell_id="B")
    with pytest.raises(FDRHygieneViolationError):
        build_fdr_ledger_v2([e_dup1, e_dup2], signed_approval_promoted_to_3a=False)

    # RT11 + v2.0.2: EAD_DYAD_APPROVAL_QUARTERLY (5 canales) SÍ es válido en Q4 Arm 4B.2 (4B.2a + 4B.2b)
    res_4b2 = evaluate_arm_4b2_wear_and_iqr_v2(
        [ead_esp, ead_col], cfg=Gate2Config(), b_base=39, b_max=39
    )
    assert res_4b2["status"] == "OK"
    assert res_4b2["countries_by_family"]["EAD_DYAD_APPROVAL_QUARTERLY"] == ["COL", "ESP"]
    assert res_4b2["arm_4b2a_wear_slope"]["evaluated"] is True
    assert res_4b2["arm_4b2b_iqr_compression"]["evaluated"] is True

    # RT14: EAD_DYAD_APPROVAL_QUARTERLY y GBR_POLICY_MOOD_ANNUAL permanecen físicamente bloqueados en Q6
    with pytest.raises(CausalClassViolationError):
        evaluate_single_tensor_q6_v2(ead_esp, contracts=contracts, b_base=19, b_max=19)
    with pytest.raises(CausalClassViolationError):
        evaluate_single_tensor_q6_v2(gbr_mood, contracts=contracts, b_base=19, b_max=19)


def test_rt12_rt13_rt15_rt16_rt17_rt18_diode_provenance_wdi_col_nulls_and_ast(tmp_path: Path) -> None:
    # RT12: Diodo 3A -> 3B
    with pytest.raises(ChamberOrderViolationError):
        verify_chamber_3a_v2_seal_intact(tmp_path)

    # RT13: 3C exige columna rival + DOIs/URLs válidos y Parte I prohíbe decimales sin respaldo
    with pytest.raises(ReportProvenanceError):
        validate_3c_v2_triangulation_payload(
            {
                "entries": [
                    {
                        "target_id": "X",
                        "convergent_or_contextual_sources": [
                            {"source_kind": "academic_doi", "identifier_or_url": "bad-doi", "title_or_description": "T"}
                        ],
                        "rival_explanations_and_contradictions": ["Explicación rival válida suficientemente larga."],
                    }
                ]
            },
            sealed_3a_verdicts={"questions": {}},
        )
    with pytest.raises(ReportProvenanceError):
        verify_parte_i_v2_numeric_provenance("Número inventado 0.76543.", allowed_3a_payloads=[{"x": 0.12345}])

    # RT15: OIT pre-1991 bloqueado
    with pytest.raises(UnempRegimeConcatenationError):
        assert_wdi_unemp_regime_hygiene_v2({"COL": {1985: {"wdi_unemp_ilo_pct": 12.4}}})

    # RT16: Frente Nacional COL 1958-1974 y filtro competitivo caretaker/pacto
    with pytest.raises(ConstructValidityViolationError):
        enforce_colombia_frente_nacional_tensor_guard(
            "COL", "COL_ELECTORAL_COMPETITION", np.array([1962, 1966], dtype=np.int32), {"ideology_kind": "dynamic"}
        )
    with pytest.raises(ConstructValidityViolationError):
        fit_cloglog_panel_fe_enp(
            [
                {
                    "country_iso3": "COL",
                    "start_year": 1966,
                    "episode_duration_yr": 4.0,
                    "turnover_or_termination_event": 1,
                    "era_post1996_flag": 0,
                    "enp_parliament_seats": 2.0,
                    "cabinet_ideology_bloc_sign": -1.0,
                    "caretaker_flag": False,
                    "constitutional_pact_turnover": True,
                }
            ]
        )

    # RT17: null en Q5 sin curvatura confirmada, 6.ª etiqueta epistémica y null en 3B.2
    q5_v = resolve_manifesto_q5_v2_verdict(
        q5_outputs={"country_records": [], "pooled_driscoll_kraay_panels": {}},
        fdr_ledger={"by_uid": {}},
    )
    assert q5_v["symmetry_holds"] is None
    assert q5_v["symmetry_holds_within_035_or_ci"] is None

    assert (
        classify_six_state_epistemic_status_v2(
            eligible_for_fdr=True,
            p_value_gsjs=0.011,
            q_value_bh=0.120,
            q_threshold=0.05,
            local_alpha=0.05,
            structural_gates_passed_gsjs=True,
            confirmed_mean_se2=True,
            pessimistic_not_robust=False,
        )
        == "CICLO_LOCAL_DETECTADO_NO_SUPERADO_FDR_GLOBAL"
    )

    m3b2 = scan_3b2_institutional_friction_v2([_make_synth_ead_5ch_tensor("ESP", n_qtr=20)], cabinet_episodes=[])
    assert m3b2["records"][0]["speed_ratio_friction_over_unified"] is None

    # RT18: AST limpio
    ast_rep = verify_gate3_v2_ast_isolation(DEFAULT_PROJECT_ROOT)
    assert ast_rep["zero_violations"] is True


def test_cli_dry_run_and_synthetic_stage2_3a_3b_compile_end_to_end(tmp_path: Path) -> None:
    dry = execute_cli_v2(["--dry-run"])
    assert dry["mode"] == "DRY_RUN_CERTIFIED"
    assert dry["s2_oos_files_opened_count"] == 0
    assert dry["stage2_opened"] is False
    assert dry["preflight"]["signed_approval_promoted_to_3a"] is False
    assert dry["preflight"]["frozen_modules_verified_count"] == 20
    assert dry["redteam"]["passed_vectors"] == 18

    # Flujo sintético completo 3A -> 3B -> compile_stage2_global_report en tmp_path con 0 datos reales
    ctx = run_gate3_v2_preflight(DEFAULT_PROJECT_ROOT, require_sealed_prereg=False)
    usa_ts = _make_synth_marpor_supply("USA", seed=99)
    esp_ts = _make_synth_marpor_supply("ESP", seed=101)
    col_ts = _make_synth_marpor_supply("COL", seed=102)
    ead_esp = _make_synth_ead_5ch_tensor("ESP")
    gbr_mood = _make_synth_gbr_mood_tensor()

    cab_eps: List[Dict[str, Any]] = []
    rng = np.random.default_rng(77)
    for idx_e in range(28):
        iso = ("ESP", "COL", "GBR", "CHL")[idx_e % 4]
        yr = 1976 + 2 * (idx_e % 22)
        cab_eps.append(
            {
                "country_iso3": iso,
                "episode_id": f"{iso}_{idx_e}",
                "source_kind": "PARLGOV",
                "start_year": yr,
                "end_year": yr + 2,
                "episode_duration_yr": float(1.5 + rng.random() * 2.5),
                "turnover_or_termination_event": int(idx_e % 2 == 0),
                "era_post1996_flag": int(yr >= 1996),
                "enp_parliament_seats": float(2.5 + rng.random() * 2.0),
                "minority_cabinet_flag": int(idx_e % 3 == 0),
                "coalition_cabinet_flag": int(idx_e % 2 == 1),
                "cabinet_ideology_bloc_sign": None if iso == "COL" else 1.0,
                "caretaker_flag": False,
                "constitutional_pact_turnover": False,
            }
        )

    synth_bundle = LoadedStage2VaultBundle(
        mode="synthetic_test",
        active_wave="v2.0b_marpor",
        virgin_47_rc_tensors=(esp_ts, col_ts, ead_esp, gbr_mood),
        virgin_47_r2_tensors=(),
        regional_aggregate_tensors=(),
        usa_benchmark_tensors=(usa_ts,),
        cabinet_episodes_records=tuple(cab_eps),
        wdi_controls_by_country={},
        audit=VaultAccessAuditV2(mode="synthetic_test"),
    )

    stage_out = tmp_path / "stage2_synth"
    r3a = run_chamber_3a_v2(
        ctx,
        stage_root=stage_out,
        workers=2,
        vault_bundle_override=synth_bundle,
        b_base_override=29,
        b_max_override=29,
    )
    assert r3a["status"] == "SEALED_CHAMBER_3A_V2"

    # Re-disparo bloqueado por MasterRunAlreadySealedError
    with pytest.raises(MasterRunAlreadySealedError):
        run_chamber_3a_v2(
            ctx,
            stage_root=stage_out,
            workers=1,
            vault_bundle_override=synth_bundle,
            b_base_override=19,
            b_max_override=19,
        )

    fdr_json = json.loads((stage_out / "chamber_3a" / "3a_fdr_ledger.json").read_text(encoding="utf-8"))
    for uid, row in fdr_json["by_uid"].items():
        assert row["country_iso3"] != "USA", f"USA infiltrado en FDR: {uid}"
    usa_bench = json.loads((stage_out / "chamber_3a" / "3a_usa_post_stage1_benchmark.json").read_text(encoding="utf-8"))
    assert usa_bench["epistemic_role"] == "BENCHMARK_CALIBRADO_POST_STAGE1"
    assert usa_bench["included_in_stage2_fdr"] is False

    r3b = run_chamber_3b_v2_scan(
        ctx,
        stage_root=stage_out,
        vault_bundle_override=synth_bundle,
        n_surr_exploratory=19,
    )
    assert r3b["status"] == "SEALED_CHAMBER_3B_V2_SCAN"
    scan_3b = json.loads((stage_out / "chamber_3b" / "3b_emergence_scan.json").read_text(encoding="utf-8"))
    assert (
        scan_3b["module_3b6_downgraded_approval_pairs"]["ead_primary_plane"]
        == "v2_ead_dyad_unsmoothed_vs_stock_d8yr"
    )
    assert len(scan_3b["module_3b6_downgraded_approval_pairs"]["ead_dyad_records"]) == 1

    rep_comp = compile_stage2_global_report(stage_out)
    assert Path(rep_comp["report_path"]).is_file()
    assert not (DEFAULT_PROJECT_ROOT / "docs" / "PREREGISTRO_v2.0_GLOBAL.json").exists()
