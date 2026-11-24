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
    assert contracts.schema_version == EXPECTED_SCHEMA_VERSION_V2 == "gate3_contracts_v2.0.3"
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

    pow_ok = evaluate_power_eligibility_v2("G15_PARL_DYNAMIC_24", "F1", {})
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


# ---------------------------------------------------------------------------
# 5 Tests de Regresión Específicos v2.0.3 (Auditoría Forense Ronda 6 P1/P2)
# ---------------------------------------------------------------------------


def test_v203_p1_fix1_q5_erosion_join_uses_marpor_rile_center() -> None:
    """[P1 #1] Verifica canales reales 'marpor_rile_center' en PARTY_POLES_MARPOR y GARZIA_AFFECT_ELECTION."""
    from politopus.gate3_v2.manifesto_q5_v2 import (
        IDEOLOGY_CHANNEL_FOR_EROSION_JOIN_V2,
        build_q5_v2_hypothesis_entries_and_outputs,
    )

    as_dict = dict(IDEOLOGY_CHANNEL_FOR_EROSION_JOIN_V2)
    assert as_dict["PARTY_POLES_MARPOR"] == "marpor_rile_center"
    assert as_dict["GARZIA_AFFECT_ELECTION"] == "marpor_rile_center"

    contracts = load_gate3_v2_contracts(DEFAULT_PROJECT_ROOT)
    yrs_elec = np.arange(1976, 2020, 4, dtype=np.int32)
    t_elec = yrs_elec.astype(np.float64)
    yrs_ann = np.arange(1975, 2022, 1, dtype=np.int32)
    t_ann = yrs_ann.astype(np.float64)

    # País 1 (ESP): solo PARTY_POLES_MARPOR + INST_EROSION_ANNUAL
    poles_esp = PoliTensorND(
        tensor_id="ESP_PARTY_POLES_SYNTH",
        relpath="synth/ESP_POLES.npz",
        country_iso3="ESP",
        family="PARTY_POLES_MARPOR",
        clock_type="electoral",
        causal_class="A",
        se_semantics="none",
        split_visibility="S2_OOS_AND_S3_MODERN_HOLDOUT",
        gate2_bucket="gate3_v2_vault",
        channel_names=(
            "marpor_rile_center",
            "marpor_rile_dispersion",
            "marpor_rile_p10",
            "marpor_rile_p90",
            "marpor_galtan_p10",
            "marpor_galtan_p90",
        ),
        channel_causal_classes=("A", "A", "A", "A", "A", "A"),
        channel_se_semantics=("none",) * 6,
        deterministic_counter=(False,) * 6,
        wsindy_derivative_allowed=(True,) * 6,
        t_years=t_elec,
        year_ref=yrs_elec,
        X=np.column_stack([np.linspace(-20.0, 20.0, yrs_elec.size)] + [np.ones(yrs_elec.size)] * 5),
        X_raw=np.column_stack([np.linspace(-20.0, 20.0, yrs_elec.size)] + [np.ones(yrs_elec.size)] * 5),
        se=np.full((yrs_elec.size, 6), np.nan),
        exog_shock_flag=np.zeros(yrs_elec.size, dtype=np.uint8),
        meta={"tensor_family": "PARTY_POLES_MARPOR"},
    )
    # País 2 (ITA): solo GARZIA_AFFECT_ELECTION + INST_EROSION_ANNUAL
    garzia_ita = PoliTensorND(
        tensor_id="ITA_GARZIA_SYNTH",
        relpath="synth/ITA_GARZIA.npz",
        country_iso3="ITA",
        family="GARZIA_AFFECT_ELECTION",
        clock_type="electoral",
        causal_class="A",
        se_semantics="none",
        split_visibility="S2_OOS_AND_S3_MODERN_HOLDOUT",
        gate2_bucket="gate3_v2_vault",
        channel_names=("marpor_rile_center", "pap_electorate", "lap_electorate"),
        channel_causal_classes=("A", "A", "A"),
        channel_se_semantics=("none", "none", "none"),
        deterministic_counter=(False, False, False),
        wsindy_derivative_allowed=(True, True, True),
        t_years=t_elec,
        year_ref=yrs_elec,
        X=np.column_stack((np.linspace(-15.0, 15.0, yrs_elec.size), np.ones(yrs_elec.size), np.ones(yrs_elec.size))),
        X_raw=np.column_stack((np.linspace(-15.0, 15.0, yrs_elec.size), np.ones(yrs_elec.size), np.ones(yrs_elec.size))),
        se=np.full((yrs_elec.size, 3), np.nan),
        exog_shock_flag=np.zeros(yrs_elec.size, dtype=np.uint8),
        meta={"tensor_family": "GARZIA_AFFECT_ELECTION"},
    )
    ero_esp = PoliTensorND(
        tensor_id="ESP_ERO_SYNTH",
        relpath="synth/ESP_ERO.npz",
        country_iso3="ESP",
        family="INST_EROSION_ANNUAL",
        clock_type="annual",
        causal_class="B",
        se_semantics="irt_level_se",
        split_visibility="S2_OOS_AND_S3_MODERN_HOLDOUT",
        gate2_bucket="gate3_v2_vault",
        channel_names=("v2x_horacc", "v2x_libdem"),
        channel_causal_classes=("B", "B"),
        channel_se_semantics=("none", "irt_level_se"),
        deterministic_counter=(False, False),
        wsindy_derivative_allowed=(True, True),
        t_years=t_ann,
        year_ref=yrs_ann,
        X=np.column_stack((np.sin(0.2 * t_ann), np.cos(0.2 * t_ann))),
        X_raw=np.column_stack((np.sin(0.2 * t_ann), 0.5 + 0.2 * np.cos(0.2 * t_ann))),
        se=np.full((yrs_ann.size, 2), np.nan),
        exog_shock_flag=np.zeros(yrs_ann.size, dtype=np.uint8),
        meta={"tensor_family": "INST_EROSION_ANNUAL"},
    )
    ero_ita = dataclasses.replace(ero_esp, tensor_id="ITA_ERO_SYNTH", country_iso3="ITA")

    fdr_ents, q5_out = build_q5_v2_hypothesis_entries_and_outputs(
        tensors=[poles_esp, ero_esp, garzia_ita, ero_ita],
        contracts=contracts,
        prereg={},
        cfg=Gate2Config(),
        b_base=19,
        b_max=19,
    )
    ero_uids = {e.hypothesis_uid for e in fdr_ents if "INSTITUTIONAL_EROSION" in e.hypothesis_uid}
    assert "F3::PRIMARY_BLIND::ESP::INSTITUTIONAL_EROSION" in ero_uids
    assert "F3::PRIMARY_BLIND::ITA::INSTITUTIONAL_EROSION" in ero_uids
    assert len(q5_out["country_records"]) == 4


def test_v203_p1_fix2_real_design_ids_and_dual_gsjs_mean_se2_sens_map() -> None:
    """[P1 #2] Verifica IDs reales G1..G16 en map_family_to_design_id_v2 y lectura dual GSJS + MEAN_SE2."""
    from oracles.sampling import default_twelve_archetypes_v12
    from oracles.sampling_v2 import default_v20_archetypes
    from politopus.gate3_v2 import build_preregistro_v20_payload
    from politopus.gate3_v2.fdr_v2 import map_family_to_design_id_v2

    valid_ids = {d.design_id for d in default_twelve_archetypes_v12() + default_v20_archetypes()}
    assert map_family_to_design_id_v2("MARPOR_CABINET_SUPPLY", np.linspace(1945.0, 2021.0, 22)) == "G15_PARL_DYNAMIC_24"
    assert (
        map_family_to_design_id_v2("EXEC_APPROVAL_QUARTERLY", 1980.0 + 0.25 * np.arange(160))
        == "G13_QUARTERLY_168_BAROMETER"
    )
    assert (
        map_family_to_design_id_v2("EAD_DYAD_APPROVAL_QUARTERLY", 1994.0 + 0.25 * np.arange(120))
        == "G14_QUARTERLY_124_PRES_POLL"
    )
    assert map_family_to_design_id_v2("EAD_DYAD_APPROVAL_QUARTERLY", 2005.0 + 0.25 * np.arange(70)) == "G10_QUARTERLY_149"
    assert map_family_to_design_id_v2("GBR_POLICY_MOOD_ANNUAL", np.arange(1950.0, 2020.0)) == "G1_ANNUAL_51"

    for fam in (
        "MARPOR_CABINET_SUPPLY",
        "PARTY_POLES_MARPOR",
        "GARZIA_AFFECT_ELECTION",
        "COL_ELECTORAL_COMPETITION",
        "EXEC_APPROVAL_QUARTERLY",
        "EAD_DYAD_APPROVAL_QUARTERLY",
        "ESP_CIS_SYMPATHY_QUARTERLY",
        "GBR_POLICY_MOOD_ANNUAL",
        "INST_EROSION_ANNUAL",
    ):
        for n_pts in (14, 24, 70, 120, 168):
            did = map_family_to_design_id_v2(fam, np.linspace(1950.0, 2022.0, n_pts))
            assert did in valid_ids, f"ID fantasma detectado: {did}"

    payload = build_preregistro_v20_payload(
        DEFAULT_PROJECT_ROOT,
        allow_wave_override=True,
        override_reason="Verificación unitaria en memoria sin escribir a disco.",
    )
    s_map = payload["oracle_validation_summary"]["sensitivity_by_design_regime"]
    assert s_map["G13_QUARTERLY_168_BAROMETER"]["GSJS"]["mean_sensitivity_ref"] == pytest.approx(0.913)
    assert s_map["G13_QUARTERLY_168_BAROMETER"]["MEAN_SE2"]["mean_sensitivity_ref"] == pytest.approx(0.917)
    assert s_map["G15_PARL_DYNAMIC_24"]["GSJS"]["mean_sensitivity_ref"] == pytest.approx(0.854)
    assert s_map["G15_PARL_DYNAMIC_24"]["MEAN_SE2"]["mean_sensitivity_ref"] == pytest.approx(0.854)


def test_v203_p1_fix3_q2_relegates_vdem_ideol_behind_dynamic_approval_and_mood() -> None:
    """[P1 #3] Verifica que VDEM_IDEOL quede relegado al último lugar frente a series dinámicas en Q2."""
    from politopus.gate3_v2.manifesto_q2_v2 import (
        Q2_ANNUAL_SYNC_PREFERRED_ORDER,
        _select_annual_sync_entries_for_basket,
    )

    assert Q2_ANNUAL_SYNC_PREFERRED_ORDER == (
        "EXEC_APPROVAL_QUARTERLY",
        "EAD_DYAD_APPROVAL_QUARTERLY",
        "GBR_POLICY_MOOD_ANNUAL",
        "VDEM_IDEOL",
    )

    contracts = load_gate3_v2_contracts(DEFAULT_PROJECT_ROOT)
    yrs = np.arange(1986, 2018, 1, dtype=np.int32)
    vdem_esp = PoliTensorND(
        tensor_id="ESP_VDEM_PLATEAU",
        relpath="synth/ESP_VDEM.npz",
        country_iso3="ESP",
        family="VDEM_IDEOL",
        clock_type="annual",
        causal_class="B",
        se_semantics="irt_level_se",
        split_visibility="S2_OOS_AND_S3_MODERN_HOLDOUT",
        gate2_bucket="gate3_v2_vault",
        channel_names=("vdem_econ_lr", "vdem_polar_soc"),
        channel_causal_classes=("B", "B"),
        channel_se_semantics=("irt_level_se", "irt_level_se"),
        deterministic_counter=(False, False),
        wsindy_derivative_allowed=(True, True),
        t_years=yrs.astype(np.float64),
        year_ref=yrs,
        X=np.zeros((yrs.size, 2), dtype=np.float64),
        X_raw=np.zeros((yrs.size, 2), dtype=np.float64),
        se=np.full((yrs.size, 2), 0.1),
        exog_shock_flag=np.zeros(yrs.size, dtype=np.uint8),
        meta={"tensor_family": "VDEM_IDEOL"},
    )
    ead_esp = _make_synth_ead_5ch_tensor("ESP", n_qtr=128)
    selected = _select_annual_sync_entries_for_basket("WEST_22_BALANCED", ["ESP"], [vdem_esp, ead_esp], contracts)
    assert len(selected) == 1
    # EAD_DYAD_APPROVAL_QUARTERLY proyecta conjugate_2d; VDEM_IDEOL proyectaría ideology_polarization
    assert selected[0]["pair_mode"] == "conjugate_2d"


def test_v203_p1_fix4_convergence_v203_col_electoral_competition_prohibited_in_f1() -> None:
    """[P1 #4] Verifica convergencia v2.0.3: COL_ELECTORAL_COMPETITION prohibido en F1 y hash planes_v2 alineado."""
    from politopus.planes_v2 import plane_registry_v20_sha256

    contracts = load_gate3_v2_contracts(DEFAULT_PROJECT_ROOT)
    assert contracts.schema_version == "gate3_contracts_v2.0.3"
    col_fc = contracts.get_family_contract("COL_ELECTORAL_COMPETITION")
    assert col_fc is not None and col_fc["f1_prohibited"] is True
    assert (
        contracts.raw["gate1_v2_0a_and_gate2_v2_0_verified_anchors"]["plane_registry_v20_sha256"]
        == plane_registry_v20_sha256()
    )

    t_col = np.arange(1974.0, 2022.0, 4.0, dtype=np.float64)
    col_comp = PoliTensorND(
        tensor_id="COL_COMP_SYNTH",
        relpath="synth/COL_COMP.npz",
        country_iso3="COL",
        family="COL_ELECTORAL_COMPETITION",
        clock_type="electoral",
        causal_class="A",
        se_semantics="none",
        split_visibility="S2_OOS_AND_S3_MODERN_HOLDOUT",
        gate2_bucket="gate3_v2_vault",
        channel_names=("enp_votes", "top2_concentration"),
        channel_causal_classes=("A", "A"),
        channel_se_semantics=("none", "none"),
        deterministic_counter=(False, False),
        wsindy_derivative_allowed=(True, True),
        t_years=t_col,
        year_ref=t_col.astype(np.int32),
        X=np.column_stack((2.5 + 0.4 * np.sin(t_col), 0.7 - 0.1 * np.sin(t_col))),
        X_raw=np.column_stack((2.5 + 0.4 * np.sin(t_col), 0.7 - 0.1 * np.sin(t_col))),
        se=np.full((t_col.size, 2), np.nan),
        exog_shock_flag=np.zeros(t_col.size, dtype=np.uint8),
        meta={"tensor_family": "COL_ELECTORAL_COMPETITION", "ideology_kind": "none"},
    )
    assert select_primary_f1_clock_for_country([col_comp], signed_approval_promoted_to_3a=False) is None

    illegal_col_f1 = HypothesisEntryV2(
        hypothesis_uid="F1::PRIMARY_BLIND::COL::ILLEGAL_COMP",
        country_iso3="COL",
        pool="PRIMARY_BLIND",
        fdr_family="F1",
        spell_id="COL_COMP_SYNTH",
        family_name="COL_ELECTORAL_COMPETITION",
        test_label="ILLEGAL_F1_COL_COMP",
        p_value_gsjs=0.01,
        structural_gates_passed_gsjs=True,
        confirmed_mean_se2=True,
        power=evaluate_power_eligibility_v2("G4_ELECTORAL_16_MOD", "F1", {}),
        extra={},
    )
    with pytest.raises(FDRHygieneViolationError):
        build_fdr_ledger_v2([illegal_col_f1], signed_approval_promoted_to_3a=False)


def test_v203_p2_fix5_q1_secondary_corroboration_cross_process_rng_determinism() -> None:
    """[P2 #5] Verifica determinismo bit a bit entre procesos con distinto PYTHONHASHSEED en Q1 secundario."""
    import ast
    import os
    import subprocess
    import sys

    # 1. Cero llamadas a hash() en todo politopus/gate3_v2/
    for pf in sorted((DEFAULT_PROJECT_ROOT / "politopus" / "gate3_v2").glob("*.py")):
        tree = ast.parse(pf.read_text(encoding="utf-8"), filename=str(pf))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "hash":
                raise AssertionError(f"Llamada no determinista a hash() detectada en {pf.name}:{node.lineno}")

    # 2. Dos subprocesos independientes con PYTHONHASHSEED radicalmente distinto producen JSON bit-idéntico
    snippet = (
        "import json; "
        "from politopus.config import Gate2Config; "
        "from politopus.gate3_v2 import load_gate3_v2_contracts; "
        "from politopus.gate3_v2.manifesto_q1_v2 import build_secondary_corroboration_summary_v2; "
        "from politopus.gate3_v2.redteam_v2 import _make_synth_ead_5ch_tensor, _make_synth_gbr_mood_tensor; "
        "c = load_gate3_v2_contracts(); "
        "out = build_secondary_corroboration_summary_v2("
        "tensors=[_make_synth_ead_5ch_tensor('ESP'), _make_synth_gbr_mood_tensor()], "
        "contracts=c, cfg=Gate2Config(), signed_approval_promoted_to_3a=False); "
        "print(json.dumps(out, sort_keys=True))"
    )
    env_a = dict(os.environ, PYTHONHASHSEED="17")
    env_b = dict(os.environ, PYTHONHASHSEED="4294967291")
    out_a = subprocess.check_output([sys.executable, "-c", snippet], cwd=str(DEFAULT_PROJECT_ROOT), env=env_a, text=True)
    out_b = subprocess.check_output([sys.executable, "-c", snippet], cwd=str(DEFAULT_PROJECT_ROOT), env=env_b, text=True)
    assert out_a == out_b


# ---------------------------------------------------------------------------
# Tests Sintéticos Micro-Paso 3.5 (Pre-Sello v2.0.4: Observabilidad, Espejo USA y 3B)
# ---------------------------------------------------------------------------


def _make_synth_usa_exec_approval(n_qtr: int = 128, y_start: int = 1984) -> PoliTensorND:
    rng = np.random.default_rng(202604)
    idx = np.arange(n_qtr, dtype=np.int32)
    yr = y_start + (idx // 4)
    t = yr.astype(np.float64) + ((idx % 4) + 0.5) / 4.0
    ten = (idx % 16).astype(np.float64) * 0.25
    era = (yr >= 1996).astype(np.float64)
    gallup = 12.0 - (1.8 + 2.5 * era) * ten + 6.0 * np.sin(2.0 * np.pi * (t - float(y_start)) / 12.0) + rng.normal(0.0, 2.0, size=n_qtr)
    stock = 0.6 * np.cos(2.0 * np.pi * (t - float(y_start)) / 12.0)
    X = np.ascontiguousarray(np.column_stack((gallup, stock, ten)), dtype=np.float64)
    return PoliTensorND(
        tensor_id="USA_EXEC_APPROVAL_RC_SYNTH",
        relpath="data/canonical/by_country/USA/USA_USA_EXEC_APPROVAL_QUARTERLY_RC_S2.npz",
        country_iso3="USA",
        family="USA_EXEC_APPROVAL_QUARTERLY",
        clock_type="quarterly",
        causal_class="A",
        se_semantics="sampling_error",
        split_visibility="MIXED_S1_AND_S3_QUARANTINED",
        gate2_bucket="gate3_v2_vault",
        channel_names=("gallup_net_approval", "exec_exp_stock_qtr_d8yr", "exec_signed_tenure_qtr_sawtooth"),
        channel_causal_classes=("A", "A", "A"),
        channel_se_semantics=("sampling_error", "exact_count", "exact_count"),
        deterministic_counter=(False, False, True),
        wsindy_derivative_allowed=(True, True, False),
        t_years=t,
        year_ref=yr,
        X=X,
        X_raw=X.copy(),
        se=np.column_stack((np.full(n_qtr, 2.5), np.full(n_qtr, np.nan), np.full(n_qtr, np.nan))),
        exog_shock_flag=np.zeros(n_qtr, dtype=np.uint8),
        meta={"tensor_family": "USA_EXEC_APPROVAL_QUARTERLY", "ideology_kind": "none"},
    )


def _make_synth_usa_inst_erosion_with_break(break_year: int = 2012) -> PoliTensorND:
    rng = np.random.default_rng(202605)
    yr = np.arange(1950, 2025, 1, dtype=np.int32)
    t = yr.astype(np.float64) + 0.5
    horacc = np.where(yr < break_year, 1.55, 0.45) + rng.normal(0.0, 0.04, size=yr.size)
    libdem_raw = np.clip(np.where(yr < break_year, 0.84, 0.62) + rng.normal(0.0, 0.015, size=yr.size), 0.1, 0.95)
    libdem_unb = np.log(libdem_raw / (1.0 - libdem_raw))
    X = np.ascontiguousarray(np.column_stack((horacc, libdem_unb)), dtype=np.float64)
    X_raw = np.ascontiguousarray(np.column_stack((horacc, libdem_raw)), dtype=np.float64)
    return PoliTensorND(
        tensor_id="USA_INST_EROSION_RC_SYNTH",
        relpath="data/canonical/by_country/USA/USA_USA_INST_EROSION_ANNUAL_RC_S1.npz",
        country_iso3="USA",
        family="USA_INST_EROSION_ANNUAL",
        clock_type="annual",
        causal_class="B",
        se_semantics="irt_level_se",
        split_visibility="MIXED_S1_AND_S3_QUARANTINED",
        gate2_bucket="gate3_v2_vault",
        channel_names=("v2x_horacc", "v2x_libdem"),
        channel_causal_classes=("B", "B"),
        channel_se_semantics=("none", "irt_level_se"),
        deterministic_counter=(False, False),
        wsindy_derivative_allowed=(True, True),
        t_years=t,
        year_ref=yr,
        X=X,
        X_raw=X_raw,
        se=np.column_stack((np.full(yr.size, np.nan), np.full(yr.size, 0.02))),
        exog_shock_flag=np.zeros(yr.size, dtype=np.uint8),
        meta={"tensor_family": "USA_INST_EROSION_ANNUAL", "ideology_kind": "none"},
    )


def _make_synth_party_poles_custom(
    country_iso3: str,
    *,
    years: List[int],
    rile_spread_vals: np.ndarray,
    galtan_spread_vals: np.ndarray,
    permute_columns: bool = False,
    drop_galtan_p90: bool = False,
) -> PoliTensorND:
    yr = np.asarray(years, dtype=np.int32)
    t = yr.astype(np.float64) + 0.45
    center = np.linspace(-15.0, 15.0, yr.size)
    disp = 10.0 + 0.02 * (center ** 2)
    cols_map = {
        "marpor_rile_center": center,
        "marpor_rile_dispersion": disp,
        "marpor_rile_p10": center - 0.5 * rile_spread_vals,
        "marpor_rile_p90": center + 0.5 * rile_spread_vals,
        "marpor_galtan_p10": -0.5 * galtan_spread_vals,
        "marpor_galtan_p90": 0.5 * galtan_spread_vals,
    }
    if permute_columns:
        order = [
            "marpor_galtan_p90",
            "marpor_rile_p10",
            "marpor_rile_dispersion",
            "marpor_galtan_p10",
            "marpor_rile_center",
            "marpor_rile_p90",
        ]
    else:
        order = [
            "marpor_rile_center",
            "marpor_rile_dispersion",
            "marpor_rile_p10",
            "marpor_rile_p90",
            "marpor_galtan_p10",
            "marpor_galtan_p90",
        ]
    if drop_galtan_p90:
        order = [c for c in order if c != "marpor_galtan_p90"]
    X = np.ascontiguousarray(np.column_stack([cols_map[c] for c in order]), dtype=np.float64)
    return PoliTensorND(
        tensor_id=f"{country_iso3}_PARTY_POLES_{'PERM' if permute_columns else 'STD'}{'_DROP' if drop_galtan_p90 else ''}",
        relpath=f"data/canonical/by_country/{country_iso3}/PARTY_POLES_MARPOR.npz",
        country_iso3=country_iso3,
        family="PARTY_POLES_MARPOR",
        clock_type="electoral",
        causal_class="A",
        se_semantics="none",
        split_visibility="S2_OOS_AND_S3_MODERN_HOLDOUT",
        gate2_bucket="gate3_v2_vault",
        channel_names=tuple(order),
        channel_causal_classes=("A",) * len(order),
        channel_se_semantics=("none",) * len(order),
        deterministic_counter=(False,) * len(order),
        wsindy_derivative_allowed=(True,) * len(order),
        t_years=t,
        year_ref=yr,
        X=X,
        X_raw=X.copy(),
        se=np.full_like(X, np.nan),
        exog_shock_flag=np.zeros(yr.size, dtype=np.uint8),
        meta={"tensor_family": "PARTY_POLES_MARPOR", "ideology_kind": "dynamic"},
    )


def test_v204_3a_wsindy_physics_phase_geometry_and_full_usa_mirror(tmp_path: Path) -> None:
    """Verifica observabilidad física WSINDy/geometría en 3A, espejo completo USA sin R2 y 0 USA en FDR."""
    import math
    from politopus.gate3_v2.chamber_3a_v2 import _sanitize_json_tree

    # 0. Sanitizador recursivo RFC 8259
    dirty = {"a": float("nan"), "b": [float("inf"), np.float64("-inf"), np.float64(1.25), np.int32(7), np.bool_(True)]}
    clean = _sanitize_json_tree(dirty)
    assert clean == {"a": None, "b": [None, None, 1.25, 7, True]}

    ctx = run_gate3_v2_preflight(DEFAULT_PROJECT_ROOT, require_sealed_prereg=False)
    esp_ts = _make_synth_marpor_supply("ESP", seed=301)
    col_ts = _make_synth_marpor_supply("COL", seed=302)
    ead_esp = _make_synth_ead_5ch_tensor("ESP")

    # USA RC tensors + trampa sensitivity_R2 más larga (debe quedar excluida)
    usa_marpor_rc = dataclasses.replace(
        _make_synth_marpor_supply("USA", seed=401),
        tensor_id="USA_MARPOR_RC_CLEAN",
        relpath="data/canonical/by_country/USA/USA_MARPOR_CABINET_SUPPLY_RC_S1.npz",
    )
    t_r2 = np.arange(1904.0, 2024.0, 4.0, dtype=np.float64)
    X_r2 = np.column_stack([np.sin(0.2 * t_r2)] * 5)
    usa_marpor_r2_trap = PoliTensorND(
        tensor_id="USA_MARPOR_R2_TRAP",
        relpath="data/canonical/by_country/USA/sensitivity_R2/USA_MARPOR_CABINET_SUPPLY_R2_S1.npz",
        country_iso3="USA",
        family="MARPOR_CABINET_SUPPLY",
        clock_type="electoral",
        causal_class="A",
        se_semantics="none",
        split_visibility="SENSITIVITY_R2_QUARANTINED",
        gate2_bucket="gate3_v2_vault",
        channel_names=usa_marpor_rc.channel_names,
        channel_causal_classes=usa_marpor_rc.channel_causal_classes,
        channel_se_semantics=usa_marpor_rc.channel_se_semantics,
        deterministic_counter=usa_marpor_rc.deterministic_counter,
        wsindy_derivative_allowed=usa_marpor_rc.wsindy_derivative_allowed,
        t_years=t_r2,
        year_ref=t_r2.astype(np.int32),
        X=np.ascontiguousarray(X_r2, dtype=np.float64),
        X_raw=np.ascontiguousarray(X_r2, dtype=np.float64),
        se=np.full_like(X_r2, np.nan),
        exog_shock_flag=np.zeros(t_r2.size, dtype=np.uint8),
        meta={"tensor_family": "MARPOR_CABINET_SUPPLY", "regime_rule": "R2"},
    )
    usa_exec_app = _make_synth_usa_exec_approval(n_qtr=128, y_start=1984)
    usa_ead_b = _make_synth_ead_5ch_tensor("USA", n_qtr=128)
    usa_ero = _make_synth_usa_inst_erosion_with_break(break_year=2012)
    usa_poles_yrs = list(range(1956, 2024, 4))
    usa_poles = _make_synth_party_poles_custom(
        "USA",
        years=usa_poles_yrs,
        rile_spread_vals=np.full(len(usa_poles_yrs), 22.0),
        galtan_spread_vals=np.linspace(12.0, 34.0, len(usa_poles_yrs)),
    )

    # Confirmar aislamiento por defecto en evaluate_arm_4b2_wear_and_iqr_v2(allow_usa_benchmark_only=False)
    default_4b2_usa_only = evaluate_arm_4b2_wear_and_iqr_v2(
        [usa_exec_app], cfg=Gate2Config(), b_base=19, b_max=19, allow_usa_benchmark_only=False
    )
    assert default_4b2_usa_only["n_countries"] == 0

    cab_eps: List[Dict[str, Any]] = []
    for k in range(24):
        iso = ("ESP", "COL", "USA")[k % 3]
        yr = 1980 + 2 * (k % 18)
        cab_eps.append(
            {
                "country_iso3": iso,
                "episode_id": f"{iso}_EP_{k}",
                "source_kind": "PARLGOV",
                "start_year": yr,
                "end_year": yr + 2,
                "episode_duration_yr": 2.5,
                "turnover_or_termination_event": int(k % 2 == 0),
                "era_post1996_flag": int(yr >= 1996),
                "enp_parliament_seats": 2.7,
                "minority_cabinet_flag": int(k % 2 == 0),
                "coalition_cabinet_flag": int(k % 3 == 0),
                "cabinet_ideology_bloc_sign": None if iso == "COL" else 1.0,
                "caretaker_flag": False,
                "constitutional_pact_turnover": False,
            }
        )

    bundle = LoadedStage2VaultBundle(
        mode="synthetic_v204_mirror",
        active_wave="v2.0b_marpor",
        virgin_47_rc_tensors=(esp_ts, col_ts, ead_esp),
        virgin_47_r2_tensors=(),
        regional_aggregate_tensors=(),
        usa_benchmark_tensors=(usa_marpor_r2_trap, usa_marpor_rc, usa_exec_app, usa_ead_b, usa_ero, usa_poles),
        cabinet_episodes_records=tuple(cab_eps),
        wdi_controls_by_country={},
        audit=VaultAccessAuditV2(mode="synthetic_v204_mirror"),
    )

    stage_out = tmp_path / "stage2_v204"
    r3a = run_chamber_3a_v2(
        ctx,
        stage_root=stage_out,
        workers=1,
        vault_bundle_override=bundle,
        b_base_override=19,
        b_max_override=19,
    )
    assert r3a["status"] == "SEALED_CHAMBER_3A_V2"

    def _reject_nan_inf(tok: str) -> Any:
        raise AssertionError(f"JSON ilegal fuera de RFC 8259: {tok!r}")

    spells_3a = json.loads(
        (stage_out / "chamber_3a" / "3a_spell_results.json").read_text(encoding="utf-8"),
        parse_constant=_reject_nan_inf,
    )
    fdr_3a = json.loads(
        (stage_out / "chamber_3a" / "3a_fdr_ledger.json").read_text(encoding="utf-8"),
        parse_constant=_reject_nan_inf,
    )
    usa_bench = json.loads(
        (stage_out / "chamber_3a" / "3a_usa_post_stage1_benchmark.json").read_text(encoding="utf-8"),
        parse_constant=_reject_nan_inf,
    )

    # 1. wsindy_physics y phase_geometry en 3a_spell_results.json
    assert "wsindy_law_counts_f1" in spells_3a
    assert sum(spells_3a["wsindy_law_counts_f1"].values()) == len(spells_3a["spells"]) == 2
    assert list(spells_3a["wsindy_law_counts_f1"].keys()) == sorted(spells_3a["wsindy_law_counts_f1"].keys())
    required_ws_keys = {
        "status",
        "identifiable_nonlinear",
        "selected_library",
        "selected_bic",
        "neff_residual_shared",
        "linear_im_lambda",
        "linear_period_yr",
        "bag_prob_complex",
        "bag_im_lambda_q10",
        "bag_im_lambda_median",
        "inclusion_probabilities",
        "active_esindy_terms",
        "physical_law_regime",
    }
    for sp in spells_3a["spells"]:
        assert required_ws_keys.issubset(sp["wsindy_physics"].keys())
        assert sp["wsindy_physics"]["physical_law_regime"] in {
            "HOOKE_DAMPED_OR_COUPLED_2D",
            "NONLINEAR_DUFFING_OR_HOPF",
            "OVERDAMPED_MARKOV_DRIFT_L0",
            "SUBTHRESHOLD_N",
        }
        pg = sp["phase_geometry"]
        assert set(pg.keys()) == {
            "pair_mode",
            "lz_trap_observed_xy",
            "chirality_2d_p_value",
            "winding_turns",
            "jacobian_im_lambda_abs",
        }
        assert math.isfinite(float(pg["winding_turns"]))
        assert math.isfinite(float(pg["jacobian_im_lambda_abs"]))

    # 2. 0 entradas USA en 3a_fdr_ledger.json
    assert all(row["country_iso3"] != "USA" for row in fdr_3a["by_uid"].values())

    # 3. Espejo completo USA en 3a_usa_post_stage1_benchmark.json sin R2
    assert usa_bench["country_iso3"] == "USA"
    assert usa_bench["epistemic_role"] == "BENCHMARK_CALIBRADO_POST_STAGE1"
    assert usa_bench["included_in_stage2_fdr"] is False
    assert usa_bench["n_sensitivity_r2_excluded"] == 1
    assert all(r["tensor_id"] != "USA_MARPOR_R2_TRAP" for r in usa_bench["records"])
    for r in usa_bench["records"]:
        assert required_ws_keys.issubset(r["wsindy_physics"].keys())
        assert math.isfinite(float(r["phase_geometry"]["winding_turns"]))
        assert math.isfinite(float(r["phase_geometry"]["jacobian_im_lambda_abs"]))

    pf1 = usa_bench["primary_f1_mirror"]
    assert pf1 is not None
    assert pf1["tensor_id"] == "USA_MARPOR_RC_CLEAN"
    assert pf1["family"] == "MARPOR_CABINET_SUPPLY"
    assert pf1["included_in_stage2_fdr"] is False
    assert "cycle_detected_gsjs" in pf1 and "cycle_detected_mean_se2" in pf1
    assert "continuation_1996" in pf1
    assert math.isfinite(float(pf1["phase_geometry"]["jacobian_im_lambda_abs"]))

    q4m = usa_bench["q4_arm_4b2_mirror"]
    assert q4m["status"] == "OK"
    assert q4m["n_countries"] == 1
    assert q4m["countries_by_family"]["USA_EXEC_APPROVAL_QUARTERLY"] == ["USA"]
    assert q4m["arm_4b2a_wear_slope"]["evaluated"] is True
    assert q4m["arm_4b2b_iqr_compression"]["evaluated"] is True
    assert q4m["usa_cabinet_episodes_total_count"] == 8

    q5m = usa_bench["q5_curvature_and_erosion_mirror"]
    assert q5m["status"] == "OK"
    assert q5m["erosion_tensor_id"] == "USA_INST_EROSION_RC_SYNTH"
    assert len(q5m["polarization_or_affect_records"]) >= 1
    assert len(q5m["institutional_erosion_records"]) >= 1

    q6m = usa_bench["q6_v204_seismograph_mirror"]
    assert q6m["status"] == "OK"
    assert q6m["erosion_tensor_id"] == "USA_INST_EROSION_RC_SYNTH"
    assert q6m["target_break_year_used"] is not None
    assert 2005.0 <= float(q6m["target_break_year_used"]) <= 2018.0
    q6_fams = {r["family"] for r in q6m["sensor_records"]}
    assert "MARPOR_CABINET_SUPPLY" in q6_fams
    assert "USA_EXEC_APPROVAL_QUARTERLY" in q6_fams
    assert "EAD_DYAD_APPROVAL_QUARTERLY" not in q6_fams
    assert "USA_INST_EROSION_ANNUAL" not in q6_fams

    s1_ref = usa_bench["stage1_v12_reference"]
    assert s1_ref["available"] is True
    assert s1_ref["stage1_f1_spells_count"] == 18
    assert set(s1_ref["stage1_verdicts"].keys()) == {"Q1", "Q2", "Q3", "Q4", "Q5", "Q6"}
    assert s1_ref["stage1_verdicts"]["Q1"] == "REFUTADA"

    # Compilación 3B + Informe verificando G3-V2-RT13 sobre Parte I y presencia de secciones nuevas en Parte I/II
    run_chamber_3b_v2_scan(ctx, stage_root=stage_out, vault_bundle_override=bundle, n_surr_exploratory=19)
    rep_res = compile_stage2_global_report(stage_out)
    md_text = Path(rep_res["report_path"]).read_text(encoding="utf-8")
    assert "Ley WSINDy" in md_text
    assert "primary_f1_mirror" in md_text
    assert "q6_v204_seismograph_mirror" in md_text
    assert "stage1_v12_reference" in md_text
    assert "usa_benchmark_3b_mirror" in md_text


def test_v204_3b_subspace_multibreak_waves_top5_mad_wsindy_rt18_and_usa_mirror(tmp_path: Path) -> None:
    """Verifica 3B.3 por nombre permutado, 3B.4 multi-ruptura+olas A/B, 3B.5 top-5+MAD, 3B.6 WSINDy+RT18 y espejo USA 3B."""
    from politopus.gate3_v2.chamber_3b_v2 import (
        scan_3b3_subspace_rotation_and_local_cycles_v2,
        scan_3b4_and_3b5_breaks_and_anomalies_v2,
        scan_3b5_velocity_mad_shocks_v2,
        scan_3b6_downgraded_approval_conjugate_pairs_v2,
        summarize_3b4_break_waves_v2,
    )

    contracts = load_gate3_v2_contracts(DEFAULT_PROJECT_ROOT)
    ctx = run_gate3_v2_preflight(DEFAULT_PROJECT_ROOT, require_sealed_prereg=False)

    # 1. 3B.3: lookup estricto por nombre con columnas permutadas + omisión limpia si falta canal + <2 obs >=2008 -> None
    yrs_poles = [1980, 1984, 1988, 1992, 1996, 2000, 2004, 2008, 2012, 2016, 2020]
    rile_sp = np.array([25.0, 25.0, 24.0, 24.0, 23.0, 22.0, 20.0, 18.0, 17.0, 16.0, 15.0], dtype=np.float64)
    galtan_sp = np.array([10.0, 11.0, 12.0, 14.0, 16.0, 18.0, 21.0, 26.0, 30.0, 34.0, 38.0], dtype=np.float64)
    poles_std = _make_synth_party_poles_custom("ESP", years=yrs_poles, rile_spread_vals=rile_sp, galtan_spread_vals=galtan_sp, permute_columns=False)
    poles_perm = _make_synth_party_poles_custom("ESP", years=yrs_poles, rile_spread_vals=rile_sp, galtan_spread_vals=galtan_sp, permute_columns=True)
    poles_missing = _make_synth_party_poles_custom("FRA", years=yrs_poles, rile_spread_vals=rile_sp, galtan_spread_vals=galtan_sp, drop_galtan_p90=True)
    poles_pre2008 = _make_synth_party_poles_custom("DEU", years=yrs_poles[:8], rile_spread_vals=rile_sp[:8], galtan_spread_vals=galtan_sp[:8])

    fake_spells_3a = {
        "spells": [
            {
                "country_iso3": "ESP",
                "tensor_id": "ESP_F1",
                "family": "MARPOR_CABINET_SUPPLY",
                "p_gls_bc": 0.012,
                "f1_q_value_bh": 0.14,
                "f1_epistemic_status": "CICLO_LOCAL_DETECTADO_NO_SUPERADO_FDR_GLOBAL",
                "estimated_period_yr": 16.0,
                "wsindy_physics": {
                    "selected_library": "L1_DAMPED_2ND",
                    "physical_law_regime": "HOOKE_DAMPED_OR_COUPLED_2D",
                    "linear_period_yr": 16.2,
                    "bag_prob_complex": 0.85,
                },
            },
            {
                "country_iso3": "COL",
                "tensor_id": "COL_F1",
                "family": "MARPOR_CABINET_SUPPLY",
                "p_gls_bc": 0.04,
                "f1_q_value_bh": 0.20,
                "f1_epistemic_status": "NO_DETECTADO_SOBRE_FRONTERA",
                "estimated_period_yr": 12.0,
                "wsindy_physics": {
                    "selected_library": "L2_DUFFING",
                    "physical_law_regime": "NONLINEAR_DUFFING_OR_HOPF",
                    "linear_period_yr": 12.5,
                    "bag_prob_complex": 0.72,
                },
            },
        ]
    }
    res_3b3_std = scan_3b3_subspace_rotation_and_local_cycles_v2([poles_std, poles_missing, poles_pre2008], spells_3a_payload=fake_spells_3a)
    res_3b3_perm = scan_3b3_subspace_rotation_and_local_cycles_v2([poles_perm], spells_3a_payload=fake_spells_3a)
    by_iso_std = {r["country_iso3"]: r for r in res_3b3_std["subspace_rotation_records"]}
    assert "FRA" not in by_iso_std  # omitido limpiamente al faltar marpor_galtan_p90
    assert by_iso_std["DEU"]["cultural_exceeds_economic_post_2008"] is None  # solo 1 obs >= 2008
    esp_std = by_iso_std["ESP"]
    esp_perm = res_3b3_perm["subspace_rotation_records"][0]
    assert esp_std["cultural_exceeds_economic_post_2008"] is True
    assert esp_std["galtan_share_slope_per_yr"] > 0.0
    for fld in ("mean_rile_spread", "mean_galtan_spread", "mean_galtan_share", "galtan_share_slope_per_yr", "cultural_exceeds_economic_post_2008"):
        assert esp_std[fld] == esp_perm[fld]
    assert res_3b3_std["local_cycles_unconfirmed_global_fdr_count"] == 1
    assert res_3b3_std["local_cycles_unconfirmed_global_fdr"][0]["country_iso3"] == "ESP"
    assert res_3b3_std["hooke_or_nonlinear_wsindy_clocks_count"] == 2

    # 2. 3B.4 multi-ruptura DP + olas Tipo A vs Tipo B
    yrs_mb = np.arange(1970, 2022, 1, dtype=np.int32)
    t_mb = yrs_mb.astype(np.float64)
    rng_mb = np.random.default_rng(707)
    # Tipo A: rupturas claras en 1985 (pre_1989) y 2010 (2008_2015)
    xa_mb = np.where(yrs_mb < 1985, 0.0, np.where(yrs_mb < 2010, 12.0, -8.0)) + rng_mb.normal(0.0, 0.15, size=yrs_mb.size)
    ts_mb_a = PoliTensorND(
        tensor_id="ESP_MULTIBREAK_A",
        relpath="synth/ESP_MB_A.npz",
        country_iso3="ESP",
        family="MARPOR_CABINET_SUPPLY",
        clock_type="annual",
        causal_class="A",
        se_semantics="none",
        split_visibility="S2_OOS_AND_S3_MODERN_HOLDOUT",
        gate2_bucket="gate3_v2_vault",
        channel_names=("c0", "c1"),
        channel_causal_classes=("A", "A"),
        channel_se_semantics=("none", "none"),
        deterministic_counter=(False, False),
        wsindy_derivative_allowed=(True, True),
        t_years=t_mb,
        year_ref=yrs_mb,
        X=np.column_stack((xa_mb, xa_mb)),
        X_raw=np.column_stack((xa_mb, xa_mb)),
        se=np.full((yrs_mb.size, 2), np.nan),
        exog_shock_flag=np.zeros(yrs_mb.size, dtype=np.uint8),
        meta={},
    )
    # Tipo B: rupturas claras en 1992 (1989_1995) y 2018 (2016_2026)
    xb_mb = np.where(yrs_mb < 1992, 0.0, np.where(yrs_mb < 2018, -10.0, 9.0)) + rng_mb.normal(0.0, 0.15, size=yrs_mb.size)
    ts_mb_b = dataclasses.replace(
        ts_mb_a,
        tensor_id="COL_MULTIBREAK_B",
        country_iso3="COL",
        family="VDEM_IDEOL",
        causal_class="B",
        channel_causal_classes=("B", "B"),
        X=np.column_stack((xb_mb, xb_mb)),
        X_raw=np.column_stack((xb_mb, xb_mb)),
    )
    # Serie corta n=13 (< 14) con ruptura de régimen en 2002 -> pelt_multi_break_years longitud 1
    yrs_sh = np.arange(1996, 2009, 1, dtype=np.int32)
    x_sh = np.array([0.0, 0.02, -0.02, 0.01, -0.01, 0.0, 9.0, -9.0, 9.5, -9.5, 8.5, -8.5, 9.0], dtype=np.float64)
    ts_sh_a = dataclasses.replace(
        ts_mb_a,
        tensor_id="CHL_SHORT_BREAK",
        country_iso3="CHL",
        t_years=yrs_sh.astype(np.float64),
        year_ref=yrs_sh,
        X=np.column_stack((x_sh, x_sh)),
        X_raw=np.column_stack((x_sh, x_sh)),
        se=np.full((yrs_sh.size, 2), np.nan),
        exog_shock_flag=np.zeros(yrs_sh.size, dtype=np.uint8),
    )
    brks, _ = scan_3b4_and_3b5_breaks_and_anomalies_v2([ts_mb_a, ts_mb_b, ts_sh_a])
    brk_by_id = {b["tensor_id"]: b for b in brks}
    assert brk_by_id["ESP_MULTIBREAK_A"]["causal_class"] == "A"
    assert len(brk_by_id["ESP_MULTIBREAK_A"]["pelt_multi_break_years"]) >= 2
    assert brk_by_id["COL_MULTIBREAK_B"]["causal_class"] == "B"
    assert len(brk_by_id["COL_MULTIBREAK_B"]["pelt_multi_break_years"]) >= 2
    assert len(brk_by_id["CHL_SHORT_BREAK"]["pelt_multi_break_years"]) == 1
    waves = summarize_3b4_break_waves_v2(brks)
    assert waves["tipo_a_counts"]["pre_1989"] >= 1
    assert waves["tipo_a_counts"]["2008_2015"] >= 1
    assert waves["tipo_a_counts"]["1996_2007"] >= 1
    assert waves["tipo_b_counts"]["1989_1995"] >= 1
    assert waves["tipo_b_counts"]["2016_2026"] >= 1

    # 3. 3B.5: pico tardío supera a 4+ picos previos menores (top-5 por -abs(z)) + saltos de velocidad MAD
    yrs_sp = np.arange(1920, 2020, 1, dtype=np.int32)
    x_sp = np.zeros(yrs_sp.size, dtype=np.float64)
    # 5 picos tempranos menores + 1 pico tardío masivo en 2015
    for idx_k, amp in ((10, 3.8), (20, 4.1), (30, 4.3), (40, 4.5), (50, 4.7), (95, 9.5)):
        x_sp[idx_k] = amp
    ts_sp = dataclasses.replace(
        ts_mb_a,
        tensor_id="ESP_LATE_SPIKE",
        t_years=yrs_sp.astype(np.float64),
        year_ref=yrs_sp,
        X=np.column_stack((x_sp, x_sp)),
        X_raw=np.column_stack((x_sp, x_sp)),
        se=np.full((yrs_sp.size, 2), np.nan),
        exog_shock_flag=np.zeros(yrs_sp.size, dtype=np.uint8),
    )
    _, anoms_sp = scan_3b4_and_3b5_breaks_and_anomalies_v2([ts_sp])
    assert len(anoms_sp) == 5
    assert anoms_sp[0]["year_ref"] == 2015  # pico tardío domina sobre los 5 previos menores
    assert abs(anoms_sp[0]["z_score"]) > abs(anoms_sp[1]["z_score"])

    vel_shocks = scan_3b5_velocity_mad_shocks_v2([ts_sp])
    assert 1 <= len(vel_shocks) <= 5
    assert all(abs(s["z_vel_mad"]) >= 3.0 for s in vel_shocks)
    assert vel_shocks[0]["year_ref"] in {2015, 2016}

    # 4. 3B.6 WSINDy vía analyze_single_spell + RT18 (0 violaciones AST)
    ead_esp = _make_synth_ead_5ch_tensor("ESP", n_qtr=128)
    usa_exec = _make_synth_usa_exec_approval(n_qtr=128, y_start=1984)
    m3b6_47 = scan_3b6_downgraded_approval_conjugate_pairs_v2(
        [ead_esp, usa_exec],
        contracts=contracts,
        master_seed=ctx.cfg.master_seed,
        n_surr=19,
        cfg=ctx.cfg,
        allow_usa_benchmark_only=False,
    )
    assert len(m3b6_47["ead_dyad_records"]) == 1
    assert len(m3b6_47["exec_approval_records"]) == 0  # USA excluido cuando allow_usa_benchmark_only=False
    assert "wsindy_physics" in m3b6_47["ead_dyad_records"][0]
    assert sum(m3b6_47["wsindy_law_counts_3b6"].values()) == 1

    m3b6_usa = scan_3b6_downgraded_approval_conjugate_pairs_v2(
        [ead_esp, usa_exec],
        contracts=contracts,
        master_seed=ctx.cfg.master_seed,
        n_surr=19,
        cfg=ctx.cfg,
        allow_usa_benchmark_only=True,
    )
    assert len(m3b6_usa["ead_dyad_records"]) == 0  # ESP excluido cuando allow_usa_benchmark_only=True
    assert len(m3b6_usa["exec_approval_records"]) == 1
    assert m3b6_usa["exec_approval_records"][0]["country_iso3"] == "USA"
    assert "wsindy_physics" in m3b6_usa["exec_approval_records"][0]
    assert sum(m3b6_usa["wsindy_law_counts_3b6"].values()) == 1

    # RT18 AST isolation: 0 violaciones (prohibida llamada directa a fit_weak_esindy)
    ast_check = verify_gate3_v2_ast_isolation(DEFAULT_PROJECT_ROOT)
    assert ast_check["zero_violations"] is True

    # 5. Segregación completa usa_benchmark_3b_mirror en run_chamber_3b_v2_scan
    usa_r2_trap = dataclasses.replace(
        usa_exec,
        tensor_id="USA_EXEC_R2_TRAP",
        relpath="data/canonical/by_country/USA/sensitivity_R2/USA_USA_EXEC_APPROVAL_QUARTERLY_R2_S2.npz",
        split_visibility="SENSITIVITY_R2_QUARANTINED",
        meta={"tensor_family": "USA_EXEC_APPROVAL_QUARTERLY", "regime_rule": "R2"},
    )
    bundle_3b = LoadedStage2VaultBundle(
        mode="synthetic_3b_segregation",
        active_wave="v2.0b_marpor",
        virgin_47_rc_tensors=(_make_synth_marpor_supply("ESP", seed=501), poles_std, ead_esp),
        virgin_47_r2_tensors=(),
        regional_aggregate_tensors=(),
        usa_benchmark_tensors=(_make_synth_marpor_supply("USA", seed=502), usa_exec, usa_r2_trap),
        cabinet_episodes_records=(),
        wdi_controls_by_country={},
        audit=VaultAccessAuditV2(mode="synthetic_3b_segregation"),
    )
    st_dir = tmp_path / "stage2_3b_mirror"
    run_chamber_3a_v2(ctx, stage_root=st_dir, workers=1, vault_bundle_override=bundle_3b, b_base_override=19, b_max_override=19)
    run_chamber_3b_v2_scan(ctx, stage_root=st_dir, vault_bundle_override=bundle_3b, n_surr_exploratory=19)
    scan_3b = json.loads((st_dir / "chamber_3b" / "3b_emergence_scan.json").read_text(encoding="utf-8"))

    # Ningún registro USA en módulos 47 países
    assert all(r["country_iso3"] != "USA" for r in scan_3b["module_3b2_institutional_friction"]["records"])
    assert all(r["country_iso3"] != "USA" for r in scan_3b["module_3b3_subspace_rotation_and_local_cycles"]["subspace_rotation_records"])
    assert all(r["country_iso3"] != "USA" for r in scan_3b["module_3b4_pelt_bic_breaks"])
    assert all(r["country_iso3"] != "USA" for r in scan_3b["module_3b5_z25_anomalies"])
    assert all(r["country_iso3"] != "USA" for r in scan_3b["module_3b5_velocity_mad_shocks"])

    usa_3b = scan_3b["usa_benchmark_3b_mirror"]
    assert usa_3b["country_iso3"] == "USA"
    assert usa_3b["included_in_47_country_q_exploratory"] is False
    assert usa_3b["n_usa_rc_tensors_scanned"] == 2  # R2 trap excluido!
    assert len(usa_3b["module_3b6_downgraded_approval_pairs"]["exec_approval_records"]) == 1
    assert usa_3b["module_3b6_downgraded_approval_pairs"]["exec_approval_records"][0]["tensor_id"] == "USA_EXEC_APPROVAL_RC_SYNTH"


def test_v204_edge_cases_m6_raw_3b3_nan_3b2_multispell_3b1_voteview_q5_and_r2_guards() -> None:
    """Regresión sobre casos borde reales: M6 logit en 3B.3, NaN en 3B.2, multi-spell en 3B.1, Voteview 6ch Q5, R2 directo y 3B.6 corto."""
    from politopus.gate3_v2.chamber_3a_v2 import (
        _evaluate_usa_benchmark_summary,
        _select_usa_benchmark_primary_f1_clock,
    )
    from politopus.gate3_v2.chamber_3b_v2 import (
        scan_3b1_cross_couplings_v2,
        scan_3b2_institutional_friction_v2,
        scan_3b3_subspace_rotation_and_local_cycles_v2,
        scan_3b6_downgraded_approval_conjugate_pairs_v2,
    )
    from politopus.gate3_v2.manifesto_q4_v2 import extract_arm_4b2_country_series_v2
    from politopus.gate3_v2.report_builder_v2 import _fmt_3a_float

    contracts = load_gate3_v2_contracts(DEFAULT_PROJECT_ROOT)
    cfg = Gate2Config()

    # 1. 3B.3 con logit M6 aplicado solo a marpor_galtan_p90 en ts.X (debe usar ts.X_raw conmensurable)
    yrs_p = np.arange(1980, 2024, 4, dtype=np.int32)
    r_p10 = np.full(yrs_p.size, -15.0, dtype=np.float64)
    r_p90 = np.full(yrs_p.size, 15.0, dtype=np.float64)  # spread = 30
    gt_p10 = np.full(yrs_p.size, -5.0, dtype=np.float64)
    gt_p90_raw = np.full(yrs_p.size, 85.0, dtype=np.float64)  # spread = 90 >> 30
    p_u = (gt_p90_raw + 100.0) / 200.0
    p_s = ((yrs_p.size - 1.0) / float(yrs_p.size)) * p_u + 1.0 / (2.0 * float(yrs_p.size))
    gt_p90_logit = np.log(p_s / (1.0 - p_s))
    X_raw_m6 = np.column_stack((np.zeros(yrs_p.size), np.full(yrs_p.size, 15.0), r_p10, r_p90, gt_p10, gt_p90_raw))
    X_unb_m6 = np.column_stack((np.zeros(yrs_p.size), np.full(yrs_p.size, 15.0), r_p10, r_p90, gt_p10, gt_p90_logit))
    ts_m6 = PoliTensorND(
        tensor_id="ESP_PARTY_POLES_M6_LOGIT",
        relpath="synth/ESP_PARTY_POLES_M6_LOGIT.npz",
        country_iso3="ESP",
        family="PARTY_POLES_MARPOR",
        clock_type="electoral",
        causal_class="A",
        se_semantics="none",
        split_visibility="S2_OOS_AND_S3_MODERN_HOLDOUT",
        gate2_bucket="gate3_v2_vault",
        channel_names=(
            "marpor_rile_center",
            "marpor_rile_dispersion",
            "marpor_rile_p10",
            "marpor_rile_p90",
            "marpor_galtan_p10",
            "marpor_galtan_p90",
        ),
        channel_causal_classes=("A",) * 6,
        channel_se_semantics=("none",) * 6,
        deterministic_counter=(False,) * 6,
        wsindy_derivative_allowed=(True,) * 6,
        t_years=yrs_p.astype(np.float64),
        year_ref=yrs_p,
        X=np.ascontiguousarray(X_unb_m6, dtype=np.float64),
        X_raw=np.ascontiguousarray(X_raw_m6, dtype=np.float64),
        se=np.full_like(X_raw_m6, np.nan),
        exog_shock_flag=np.zeros(yrs_p.size, dtype=np.uint8),
        meta={"tensor_family": "PARTY_POLES_MARPOR"},
    )
    r3b3_m6 = scan_3b3_subspace_rotation_and_local_cycles_v2([ts_m6])
    rec_m6 = r3b3_m6["subspace_rotation_records"][0]
    assert rec_m6["mean_rile_spread"] == pytest.approx(30.0)
    assert rec_m6["mean_galtan_spread"] == pytest.approx(90.0)
    assert rec_m6["mean_galtan_share"] == pytest.approx(0.75)
    assert rec_m6["cultural_exceeds_economic_post_2008"] is True

    # 2. 3B.2 con NaN en end_year / start_year / flags (como produce vault_loader_v2._clean_scalar)
    eps_nan = [
        {
            "country_iso3": "ESP",
            "start_year": 1980,
            "end_year": float("nan"),  # no debe crashear int(nan)
            "minority_cabinet_flag": True,
            "coalition_cabinet_flag": float("nan"),
            "caretaker_flag": float("nan"),  # NaN no es True!
            "constitutional_pact_turnover": float("nan"),
        },
        {
            "country_iso3": "ESP",
            "start_year": float("nan"),  # fila sin año -> omitida limpiamente
            "end_year": 1985,
            "minority_cabinet_flag": True,
            "coalition_cabinet_flag": False,
            "caretaker_flag": False,
            "constitutional_pact_turnover": False,
        },
        {
            "country_iso3": "ESP",
            "start_year": 1984,
            "end_year": 1996,
            "minority_cabinet_flag": True,
            "coalition_cabinet_flag": False,
            "caretaker_flag": False,
            "constitutional_pact_turnover": False,
        },
        {
            "country_iso3": "ESP",
            "start_year": 2000,
            "end_year": 2020,
            "minority_cabinet_flag": float("nan"),
            "coalition_cabinet_flag": False,
            "caretaker_flag": False,
            "constitutional_pact_turnover": False,
        },
    ]
    r3b2_nan = scan_3b2_institutional_friction_v2([ts_m6], eps_nan)
    assert r3b2_nan["n_series_checked"] == 1
    assert r3b2_nan["records"][0]["status"] == "OK"
    assert r3b2_nan["records"][0]["n_friction_obs"] >= 3
    assert r3b2_nan["records"][0]["n_unified_obs"] >= 3

    # 3. 3B.1 con 2 spells RC de la misma familia por país (como CHL/FRA/DNK reales) + NaN en X[:,0]
    yrs_s1 = np.arange(1950, 1975, 1, dtype=np.int32)
    yrs_s2 = np.arange(1990, 2020, 1, dtype=np.int32)
    x_s1 = np.sin(0.3 * yrs_s1.astype(np.float64))
    x_s1_nan = x_s1.copy()
    x_s1_nan[5] = np.nan
    x_s2 = np.sin(0.3 * yrs_s2.astype(np.float64))
    ts_e1 = PoliTensorND(
        tensor_id="CHL_INST_EROSION_RC_S1",
        relpath="synth/CHL_ERO_S1.npz",
        country_iso3="CHL",
        family="INST_EROSION_ANNUAL",
        clock_type="annual",
        causal_class="B",
        se_semantics="none",
        split_visibility="S2_OOS_AND_S3_MODERN_HOLDOUT",
        gate2_bucket="gate3_v2_vault",
        channel_names=("v2x_horacc", "v2x_libdem"),
        channel_causal_classes=("B", "B"),
        channel_se_semantics=("none", "none"),
        deterministic_counter=(False, False),
        wsindy_derivative_allowed=(True, True),
        t_years=yrs_s1.astype(np.float64),
        year_ref=yrs_s1,
        X=np.column_stack((x_s1_nan, x_s1)),
        X_raw=np.column_stack((x_s1_nan, x_s1)),
        se=np.full((yrs_s1.size, 2), np.nan),
        exog_shock_flag=np.zeros(yrs_s1.size, dtype=np.uint8),
        meta={},
    )
    ts_e2 = dataclasses.replace(
        ts_e1,
        tensor_id="CHL_INST_EROSION_RC_S2",
        t_years=yrs_s2.astype(np.float64),
        year_ref=yrs_s2,
        X=np.column_stack((x_s2, x_s2)),
        X_raw=np.column_stack((x_s2, x_s2)),
        se=np.full((yrs_s2.size, 2), np.nan),
        exog_shock_flag=np.zeros(yrs_s2.size, dtype=np.uint8),
    )
    ts_v1 = dataclasses.replace(ts_e1, tensor_id="CHL_VDEM_IDEOL_RC_S1", family="VDEM_IDEOL", X=np.column_stack((x_s1, x_s1)), X_raw=np.column_stack((x_s1, x_s1)))
    ts_v2 = dataclasses.replace(ts_e2, tensor_id="CHL_VDEM_IDEOL_RC_S2", family="VDEM_IDEOL")
    r3b1_dup = scan_3b1_cross_couplings_v2([ts_e1, ts_e2, ts_v1, ts_v2], master_seed=cfg.master_seed, n_surr=19)
    assert r3b1_dup["n_pairs_evaluated"] == 2
    pids = [c["pair_id"] for c in r3b1_dup["descriptive_top_5"]]
    assert len(pids) == len(set(pids)) == 2
    assert all(c["max_abs_ccf"] > 0.9 for c in r3b1_dup["descriptive_top_5"])

    # 4. USA 6ch Voteview House/Senate en Q5 + USA_EXEC sin exec_exp_stock_qtr_d8yr sin crash + guarda R2 directa
    t_vv = np.arange(1901, 2025, 2, dtype=np.float64) + 0.05
    dm = -0.35 + 0.04 * np.sin(0.15 * t_vv)
    rm = 0.35 + 0.04 * np.cos(0.15 * t_vv)
    X_vv = np.ascontiguousarray(np.column_stack((dm, rm, dm - 0.25, rm + 0.25, np.full_like(dm, 0.3), np.full_like(dm, 0.25))), dtype=np.float64)
    ts_house = PoliTensorND(
        tensor_id="USA_PARTY_POLES_HOUSE_SYNTH",
        relpath="data/canonical/by_country/USA/USA_PARTY_POLES_HOUSE.npz",
        country_iso3="USA",
        family="USA_PARTY_POLES_HOUSE",
        clock_type="biennial",
        causal_class="B",
        se_semantics="sampling_error",
        split_visibility="MIXED_S1_AND_S3_QUARANTINED",
        gate2_bucket="gate3_v2_vault",
        channel_names=("dem_median_dim1", "rep_median_dim1", "dem_p10_dim1", "rep_p90_dim1", "dem_iqr_dim2", "rep_iqr_dim2"),
        channel_causal_classes=("B",) * 6,
        channel_se_semantics=("sampling_error",) * 6,
        deterministic_counter=(False,) * 6,
        wsindy_derivative_allowed=(True,) * 6,
        t_years=t_vv,
        year_ref=np.floor(t_vv).astype(np.int32),
        X=X_vv,
        X_raw=X_vv.copy(),
        se=np.full_like(X_vv, 0.02),
        exog_shock_flag=np.zeros(t_vv.size, dtype=np.uint8),
        meta={"tensor_family": "USA_PARTY_POLES_HOUSE"},
    )
    ts_senate = dataclasses.replace(ts_house, tensor_id="USA_PARTY_POLES_SENATE_SYNTH", family="USA_PARTY_POLES_SENATE")
    ts_ero = _make_synth_usa_inst_erosion_with_break(break_year=2012)
    ts_exec_nostock = PoliTensorND(
        tensor_id="USA_EXEC_NO_STOCK",
        relpath="data/canonical/by_country/USA/USA_EXEC_NO_STOCK.npz",
        country_iso3="USA",
        family="USA_EXEC_APPROVAL_QUARTERLY",
        clock_type="quarterly",
        causal_class="A",
        se_semantics="sampling_error",
        split_visibility="MIXED_S1_AND_S3_QUARANTINED",
        gate2_bucket="gate3_v2_vault",
        channel_names=("gallup_net_approval", "exec_signed_tenure_qtr_sawtooth"),
        channel_causal_classes=("A", "A"),
        channel_se_semantics=("sampling_error", "exact_count"),
        deterministic_counter=(False, True),
        wsindy_derivative_allowed=(True, False),
        t_years=1984.0 + 0.25 * np.arange(48),
        year_ref=np.floor(1984.0 + 0.25 * np.arange(48)).astype(np.int32),
        X=np.column_stack((np.sin(0.2 * np.arange(48)), (np.arange(48) % 16) * 0.25)),
        X_raw=np.column_stack((np.sin(0.2 * np.arange(48)), (np.arange(48) % 16) * 0.25)),
        se=np.full((48, 2), np.nan),
        exog_shock_flag=np.zeros(48, dtype=np.uint8),
        meta={"tensor_family": "USA_EXEC_APPROVAL_QUARTERLY"},
    )
    usa_sum = _evaluate_usa_benchmark_summary(
        [ts_house, ts_senate, ts_ero, ts_exec_nostock],
        contracts,
        cfg,
        b_base=19,
        b_max=19,
        project_root=DEFAULT_PROJECT_ROOT,
    )
    q5_fams = {r["family"] for r in usa_sum["q5_curvature_and_erosion_mirror"]["polarization_or_affect_records"]}
    assert {"USA_PARTY_POLES_HOUSE", "USA_PARTY_POLES_SENATE"} == q5_fams
    q5_ero_fams = {r["family"] for r in usa_sum["q5_curvature_and_erosion_mirror"]["institutional_erosion_records"]}
    assert {"USA_PARTY_POLES_HOUSE", "USA_PARTY_POLES_SENATE"} == q5_ero_fams
    assert usa_sum["q6_v204_seismograph_mirror"]["n_sensors_evaluated"] == 0
    assert usa_sum["q6_v204_seismograph_mirror"]["skipped_non_tipo_a_or_ineligible_count"] >= 1

    # Llamadas directas con trampa sensitivity_R2 deben rechazar R2
    usa_rc = dataclasses.replace(_make_synth_marpor_supply("USA", seed=611), tensor_id="USA_MARPOR_RC")
    t_r2 = np.arange(1900.0, 2024.0, 4.0)
    usa_r2 = dataclasses.replace(
        usa_rc,
        tensor_id="USA_MARPOR_R2",
        relpath="data/canonical/by_country/USA/sensitivity_R2/USA_MARPOR_R2.npz",
        split_visibility="SENSITIVITY_R2_QUARANTINED",
        t_years=t_r2,
        year_ref=t_r2.astype(np.int32),
        X=np.zeros((t_r2.size, 5)),
        X_raw=np.zeros((t_r2.size, 5)),
        se=np.full((t_r2.size, 5), np.nan),
        exog_shock_flag=np.zeros(t_r2.size, dtype=np.uint8),
        meta={"tensor_family": "MARPOR_CABINET_SUPPLY", "regime_rule": "R2"},
    )
    picked_f1 = _select_usa_benchmark_primary_f1_clock([usa_r2, usa_rc])
    assert picked_f1 is not None and picked_f1.tensor_id == "USA_MARPOR_RC"

    usa_exec_rc = _make_synth_usa_exec_approval(n_qtr=64, y_start=1988)
    usa_exec_r2 = dataclasses.replace(
        _make_synth_usa_exec_approval(n_qtr=128, y_start=1984),
        tensor_id="USA_EXEC_R2_DIRECT",
        relpath="data/canonical/by_country/USA/sensitivity_R2/USA_EXEC_R2.npz",
        split_visibility="SENSITIVITY_R2_QUARANTINED",
        meta={"tensor_family": "USA_EXEC_APPROVAL_QUARTERLY", "regime_rule": "R2"},
    )
    q4_direct = extract_arm_4b2_country_series_v2([usa_exec_r2, usa_exec_rc], allow_usa_benchmark_only=True)
    assert len(q4_direct) == 1 and q4_direct[0]["tensor_id"] == "USA_EXEC_APPROVAL_RC_SYNTH"

    # 5. 3B.6 con EAD corto (16 <= n < 28) -> SUBTHRESHOLD_N + USA_EXEC sin stock omitido limpiamente
    ead_short = _make_synth_ead_5ch_tensor("ESP", n_qtr=20)
    m3b6_short = scan_3b6_downgraded_approval_conjugate_pairs_v2(
        [ead_short], contracts=contracts, master_seed=cfg.master_seed, n_surr=19, cfg=cfg
    )
    assert m3b6_short["ead_dyad_records"][0]["wsindy_physics"]["physical_law_regime"] == "SUBTHRESHOLD_N"
    assert m3b6_short["wsindy_law_counts_3b6"]["SUBTHRESHOLD_N"] == 1
    m3b6_nostock = scan_3b6_downgraded_approval_conjugate_pairs_v2(
        [ts_exec_nostock], contracts=contracts, master_seed=cfg.master_seed, n_surr=19, cfg=cfg, allow_usa_benchmark_only=True
    )
    assert len(m3b6_nostock["exec_approval_records"]) == 0

    # 6. _fmt_3a_float ante NaN/Inf -> fallback "N/A"
    assert _fmt_3a_float(float("nan")) == "N/A"
    assert _fmt_3a_float(float("inf")) == "N/A"



