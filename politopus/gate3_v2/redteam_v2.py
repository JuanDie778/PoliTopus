"""Batería adversarial completa de `18` vectores Red Team `Gate 3 v2.0` (`G3-V2-RT1 .. G3-V2-RT18`).

Cero `pandas`, cero `pyarrow`, cero `etl`.
Cero acceso a los `47` países `S2_OOS` reales (`real_s2_oos_files_accessed == 0`): todos los vectores
operan exclusivamente sobre tensores sintéticos en memoria o directorios efímeros `TemporaryDirectory`.
"""

from __future__ import annotations

import ast
import dataclasses
import json
from pathlib import Path
import tempfile
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np

from politopus.config import Gate2Config
from politopus.data_access import DEFAULT_PROJECT_ROOT, PoliSeries, PoliTensorND
from politopus.gate3.power_filter import PowerEligibility
from politopus.gate3_v2.chamber_3b_v2 import (
    scan_3b2_institutional_friction_v2,
    verify_chamber_3a_v2_seal_intact,
)
from politopus.gate3_v2.contracts_v2 import load_gate3_v2_contracts
from politopus.gate3_v2.exceptions_v2 import (
    CausalClassViolationError,
    ChamberOrderViolationError,
    ConstructValidityViolationError,
    DerivativeGuardError,
    FDRHygieneViolationError,
    Gate3V2IntegrityError,
    IrregularGridError,
    IsolatedHoldoutSliceError,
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
)
from politopus.gate3_v2.fdr_v2 import (
    HypothesisEntryV2,
    build_fdr_ledger_v2,
    classify_six_state_epistemic_status_v2,
    pool_for_country_v2,
)
from politopus.gate3_v2.manifesto_q1_v2 import evaluate_prospective_continuation_1996
from politopus.gate3_v2.manifesto_q2_v2 import build_q2_v2_hypothesis_entries_and_outputs
from politopus.gate3_v2.manifesto_q4_v2 import (
    build_q4_v2_hypothesis_entries_and_outputs,
    evaluate_arm_4b2_wear_and_iqr_v2,
)
from politopus.gate3_v2.manifesto_q5_v2 import resolve_manifesto_q5_v2_verdict
from politopus.gate3_v2.manifesto_q6_v2 import evaluate_single_tensor_q6_v2
from politopus.gate3_v2.preflight_v2 import run_gate3_v2_preflight
from politopus.gate3_v2.report_builder_v2 import (
    validate_3c_v2_triangulation_payload,
    verify_parte_i_v2_numeric_provenance,
)
from politopus.gate3_v2.seal_prereg_v2 import (
    build_preregistro_v20_payload,
    seal_preregistro_v20,
    verify_preregistro_v20_seal,
)
from politopus.gate3_v2.vault_loader_v2 import (
    assert_iaaft_allowed_v2,
    enforce_colombia_frente_nacional_tensor_guard,
    load_single_gate3_v2_tensor,
    load_stage2_vault_bundle,
)
from politopus.io_utils import write_json_lf, write_text_lf
from politopus.planes_v2 import PlaneSpecV2, project_plane_v2


def _make_synth_ead_5ch_tensor(country_iso3: str = "ESP", n_qtr: int = 128) -> PoliTensorND:
    t = 1986.0 + 0.25 * np.arange(n_qtr, dtype=np.float64)
    yr = np.floor(t).astype(np.int32)
    rng = np.random.default_rng(1701)
    # Mandatos de 16 trimestres con caída más pronunciada y menor IQR tras 1996
    ten = np.tile(0.25 * np.arange(16, dtype=np.float64), (n_qtr // 16) + 1)[:n_qtr]
    era = (yr >= 1996).astype(np.float64)
    raw_app = 10.0 - (2.0 + 3.0 * era) * ten + (4.0 - 2.0 * era) * rng.standard_normal(n_qtr)
    sgn = np.where((np.arange(n_qtr) // 16) % 2 == 0, 1.0, -1.0)
    signed_unsm = sgn * raw_app
    stock = np.cumsum(sgn) / float(n_qtr)
    signed_sm = 0.7 * signed_unsm + 0.3 * np.roll(signed_unsm, 1)
    X = np.ascontiguousarray(
        np.column_stack((signed_unsm, raw_app, stock, ten, signed_sm)),
        dtype=np.float64,
    )
    se = np.full_like(X, np.nan)
    return PoliTensorND(
        tensor_id=f"{country_iso3}_EAD_DYAD_SYNTH",
        relpath=f"data/canonical/by_country/{country_iso3}/EAD_DYAD_APPROVAL_QUARTERLY.npz",
        country_iso3=country_iso3,
        family="EAD_DYAD_APPROVAL_QUARTERLY",
        clock_type="quarterly",
        causal_class="B",
        se_semantics="none",
        split_visibility="S2_OOS_AND_S3_MODERN_HOLDOUT",
        gate2_bucket="gate3_v2_vault",
        channel_names=(
            "signed_ead_unsmoothed_qtr",
            "raw_net_ead_unsmoothed_qtr",
            "exec_exp_stock_qtr_d8yr",
            "exec_unsigned_tenure_qtr_sawtooth",
            "signed_ead_smoothed_qtr",
        ),
        channel_causal_classes=("B", "B", "A", "A", "B"),
        channel_se_semantics=("none", "none", "exact_count", "exact_count", "none"),
        deterministic_counter=(False, False, False, True, False),
        wsindy_derivative_allowed=(True, True, True, False, True),
        t_years=t,
        year_ref=yr,
        X=X,
        X_raw=X.copy(),
        se=se,
        exog_shock_flag=np.zeros(n_qtr, dtype=np.uint8),
        meta={"tensor_family": "EAD_DYAD_APPROVAL_QUARTERLY", "ideology_kind": "dynamic"},
    )


def _make_synth_gbr_mood_tensor() -> PoliTensorND:
    t = np.arange(1950.0, 2020.0, 1.0, dtype=np.float64)
    yr = t.astype(np.int32)
    X = np.column_stack((np.sin(0.2 * t), np.cos(0.2 * t), 0.8 * np.cos(0.2 * t)))
    return PoliTensorND(
        tensor_id="GBR_POLICY_MOOD_SYNTH",
        relpath="data/canonical/by_country/GBR/GBR_POLICY_MOOD_ANNUAL.npz",
        country_iso3="GBR",
        family="GBR_POLICY_MOOD_ANNUAL",
        clock_type="annual",
        causal_class="B",
        se_semantics="none",
        split_visibility="MIXED_S1_AND_S3_QUARANTINED",
        gate2_bucket="gate3_v2_vault",
        channel_names=("gbr_mood_right_50_minus_mood180u", "cab_exp_stock_ann_d3yr", "cab_exp_stock_ann_d8yr"),
        channel_causal_classes=("B", "B", "B"),
        channel_se_semantics=("none", "exact_count", "exact_count"),
        deterministic_counter=(False, False, False),
        wsindy_derivative_allowed=(True, True, True),
        t_years=t,
        year_ref=yr,
        X=np.ascontiguousarray(X, dtype=np.float64),
        X_raw=np.ascontiguousarray(X, dtype=np.float64),
        se=np.full_like(X, np.nan),
        exog_shock_flag=np.zeros(t.size, dtype=np.uint8),
        meta={"tensor_family": "GBR_POLICY_MOOD_ANNUAL", "ideology_kind": "dynamic"},
    )


def _dummy_power(fam: str = "F1") -> PowerEligibility:
    return PowerEligibility(
        design_id="G13_MARPOR_ELECTORAL_20",
        fdr_family=fam,
        gsjs_mean_sensitivity_ref=0.95,
        mean_se2_sensitivity_ref=0.95,
        gsjs_h1c_sensitivity=0.95,
        mean_se2_h1c_sensitivity=0.95,
        threshold=0.85,
        eligible_for_fdr=True,
        routed_to_underpowered_registry=False,
        pessimistic_not_robust=False,
    )


def _write_sealed_json_in_tmp(path: Path, payload: Dict[str, Any]) -> str:
    digest = write_json_lf(path, payload)
    write_text_lf(path.with_suffix(".sha256"), f"{digest}  {path.name}\n")
    return digest


def verify_gate3_v2_ast_isolation(project_root: Optional[Path] = None) -> Dict[str, Any]:
    """
    Escáner estático AST (`G3-V2-RT18`):
      - Prohibido importar `pandas`, `pyarrow` o `etl` en cualquier archivo de `politopus/gate3_v2/`
        o `politopus/runners/run_gate3_v2.py` excepto `politopus/gate3_v2/vault_loader_v2.py`.
      - Prohibido llamar `load_for_gate` fuera de `vault_loader_v2.py`.
      - Prohibido llamar directamente `fit_weak_esindy` en `politopus/gate3_v2/` o `run_gate3_v2.py`.
    """
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    pkg_dir = root / "politopus" / "gate3_v2"
    runner_file = root / "politopus" / "runners" / "run_gate3_v2.py"
    vault_rel = "politopus/gate3_v2/vault_loader_v2.py"

    py_files = sorted(pkg_dir.glob("*.py"))
    if runner_file.is_file():
        py_files.append(runner_file)

    forbidden_everywhere = {"pandas", "pyarrow"}
    violations: List[str] = []

    for pf in py_files:
        rel = pf.relative_to(root).as_posix()
        tree = ast.parse(pf.read_text(encoding="utf-8"), filename=rel)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    if top in forbidden_everywhere:
                        violations.append(f"{rel}: import prohibido '{alias.name}'")
                    if top == "etl" and rel != vault_rel:
                        violations.append(f"{rel}: import '{alias.name}' prohibido fuera de {vault_rel}")
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".")[0]
                if top in forbidden_everywhere:
                    violations.append(f"{rel}: from '{node.module}' prohibido")
                if top == "etl" and rel != vault_rel:
                    violations.append(f"{rel}: from '{node.module}' prohibido fuera de {vault_rel}")

            if isinstance(node, ast.Call):
                fn_name = ""
                if isinstance(node.func, ast.Name):
                    fn_name = node.func.id
                elif isinstance(node.func, ast.Attribute):
                    fn_name = node.func.attr
                if fn_name == "load_for_gate" and rel != vault_rel:
                    violations.append(f"{rel}: llamada a load_for_gate fuera de {vault_rel}")
                if fn_name == "fit_weak_esindy":
                    violations.append(f"{rel}: llamada directa a fit_weak_esindy prohibida en Gate 3 v2.0")

    return {
        "files_scanned": len(py_files),
        "violations": violations,
        "zero_violations": len(violations) == 0,
    }


def run_gate3_v2_redteam(project_root: Optional[Path] = None) -> Dict[str, Any]:
    """Ejecuta los `18` vectores adversariales `G3-V2-RT1 .. G3-V2-RT18` en seco (`0` datos `S2_OOS`)."""
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    contracts = load_gate3_v2_contracts(root)
    results: List[Dict[str, Any]] = []

    def _record(vec_id: str, name: str, fn: Callable[[], str]) -> None:
        detail = fn()
        results.append({"id": vec_id, "name": name, "passed": True, "detail": detail})

    # RT1: Prerregistro ausente o borrador bloquea --execute-stage2-global
    def _rt1() -> str:
        with tempfile.TemporaryDirectory() as td:
            missing_p = Path(td) / "PREREGISTRO_v2.0_GLOBAL.json"
            try:
                run_gate3_v2_preflight(root, prereg_path=missing_p, require_sealed_prereg=True)
            except PreregSealError:
                pass
            else:
                raise AssertionError("RT1 falló: no lanzó PreregSealError ante prerregistro ausente.")
            draft_p = Path(td) / "PREREGISTRO_v2.0_GLOBAL_draft.json"
            write_json_lf(draft_p, {"stage_contract": {"stage_id": "STAGE2_GLOBAL_47"}})
            try:
                verify_preregistro_v20_seal(root, prereg_path=draft_p)
            except PreregSealError:
                return "PreregSealError verificado en prerregistro ausente y borrador '_draft'."
            raise AssertionError("RT1 falló en borrador.")

    _record("G3-V2-RT1", "unsealed_or_missing_prereg_blocks_execute_stage2_global", _rt1)

    # RT2: 1 byte adulterado en PREREGISTRO_v2.0_GLOBAL.json bloquea verificación
    def _rt2() -> str:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            sp_p = td_p / "splits_manifest_v2_0.json"
            _write_sealed_json_in_tmp(sp_p, {"manifest_version": "gate1_splits_v2.0", "wave": "v2.0b_marpor", "tensors": []})
            pr_p = td_p / "PREREGISTRO_v2.0_GLOBAL.json"
            seal_preregistro_v20(root, prereg_out_path=pr_p, splits_manifest_path=sp_p)
            write_text_lf(pr_p, pr_p.read_text(encoding="utf-8") + " ")
            try:
                verify_preregistro_v20_seal(root, prereg_path=pr_p)
            except PreregSealError:
                return "PreregSealError verificado tras adulteración de 1 byte."
            raise AssertionError("RT2 falló.")

    _record("G3-V2-RT2", "tampered_prereg_v2_sha256_blocks_execute_stage2_global", _rt2)

    # RT3: --seal-prereg-v2 bloquea wave == 'v2.0a_open' sin override y bloquea FPR > 0.05 en N11
    def _rt3() -> str:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            sp_open = td_p / "splits_open.json"
            _write_sealed_json_in_tmp(sp_open, {"manifest_version": "gate1_splits_v2.0", "wave": "v2.0a_open", "tensors": []})
            try:
                build_preregistro_v20_payload(root, splits_manifest_path=sp_open, allow_wave_override=False)
            except PreregWaveNotReadyError:
                pass
            else:
                raise AssertionError("RT3 falló: no bloqueó wave='v2.0a_open'.")

            sp_marpor = td_p / "splits_marpor.json"
            _write_sealed_json_in_tmp(sp_marpor, {"manifest_version": "gate1_splits_v2.0", "wave": "v2.0b_marpor", "tensors": []})
            bad_g2 = json.loads((root / "reports" / "gate2_v2_0" / "gate2_v2_0_calibrated_thresholds.json").read_text(encoding="utf-8"))
            bad_g2["n11_secular_drift_certification"] = {"certified_fpr_le_005": False, "max_fpr_q6_alert": 0.068}
            bad_g2_p = td_p / "bad_g2.json"
            write_json_lf(bad_g2_p, bad_g2)
            try:
                build_preregistro_v20_payload(root, splits_manifest_path=sp_marpor, gate2_thresholds_path=bad_g2_p)
            except OracleFPRViolationError:
                return "PreregWaveNotReadyError y OracleFPRViolationError verificados."
            raise AssertionError("RT3 falló: no bloqueó FPR > 0.050 en N11.")

    _record("G3-V2-RT3", "seal_prereg_v2_blocks_incomplete_wave_v20a_and_oracle_fpr_violation", _rt3)

    # RT4: Deriva en los 20 módulos congelados o re-ajuste de Gate2Config bloqueado
    def _rt4() -> str:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            sp_p = td_p / "splits_manifest_v2_0.json"
            _write_sealed_json_in_tmp(sp_p, {"manifest_version": "gate1_splits_v2.0", "wave": "v2.0b_marpor", "tensors": []})
            pr_p = td_p / "PREREGISTRO_v2.0_GLOBAL.json"
            # Sellar apuntando al propio sp_p relativo dentro de un tmp o verificar cfg_override_for_test
            payload = build_preregistro_v20_payload(root, splits_manifest_path=sp_p)
            # Anclar splits_manifest real del repo para probar deriva de Gate2Config
            payload["anchors"]["splits_manifest_v2_relpath"] = "data/canonical/splits_manifest_v2_0.json"
            real_sp = root / "data" / "canonical" / "splits_manifest_v2_0.json"
            payload["anchors"]["splits_manifest_v2_sha256"] = real_sp.with_suffix(".sha256").read_text(encoding="utf-8").split()[0]
            _write_sealed_json_in_tmp(pr_p, payload)
            mutated_cfg = dataclasses.replace(Gate2Config(), cycle_kinematic_gls_alpha=0.099)
            try:
                run_gate3_v2_preflight(root, prereg_path=pr_p, require_sealed_prereg=True, cfg_override_for_test=mutated_cfg)
            except ZeroRetuningViolationError:
                return "ZeroRetuningViolationError verificado frente a mutación de Gate2Config / 20 módulos."
            raise AssertionError("RT4 falló.")

    _record("G3-V2-RT4", "frozen_20_engine_modules_or_threshold_retuning_drift_rejected", _rt4)

    # RT5: Canal sawtooth bloqueado en derivadas / planos 2D
    def _rt5() -> str:
        ts_ead = _make_synth_ead_5ch_tensor("ESP")
        bad_spec = PlaneSpecV2(
            family="EAD_DYAD_APPROVAL_QUARTERLY",
            plane_id="illegal_sawtooth_plane",
            channels=("signed_ead_unsmoothed_qtr", "exec_unsigned_tenure_qtr_sawtooth"),
            derived=None,
            derived_names=None,
            channel_parities=("UNSIGNED_INDEX", "UNSIGNED_INDEX"),
            coupling_class="TEST",
            smoothing_causality="BILATERAL_DYAD_RATIOS_UNSMOOTHED_BACKWARD_PASS",
            pair_mode="competition_2d",
            hypotheses=("H1a",),
        )
        try:
            project_plane_v2(ts_ead, bad_spec)
        except DerivativeGuardError:
            return "DerivativeGuardError verificado sobre exec_unsigned_tenure_qtr_sawtooth."
        raise AssertionError("RT5 falló.")

    _record("G3-V2-RT5", "sawtooth_channel_in_wsindy_or_plane_blocked", _rt5)

    # RT6: Paridad mixta EVEN x ODD bloqueada en conjugate_2d
    def _rt6() -> str:
        ts_ead = _make_synth_ead_5ch_tensor("ESP")
        try:
            bad_parity_spec = PlaneSpecV2(
                family="EAD_DYAD_APPROVAL_QUARTERLY",
                plane_id="illegal_even_x_odd_conjugate",
                channels=("raw_net_ead_unsmoothed_qtr", "exec_exp_stock_qtr_d8yr"),
                derived=None,
                derived_names=None,
                channel_parities=("EVEN", "ODD"),
                coupling_class="TEST",
                smoothing_causality="BILATERAL_DYAD_RATIOS_UNSMOOTHED_BACKWARD_PASS",
                pair_mode="conjugate_2d",
                hypotheses=("H1a", "H1b"),
            )
            project_plane_v2(ts_ead, bad_parity_spec)
        except ParityMismatchError:
            return "ParityMismatchError verificado sobre par EVEN x ODD en conjugate_2d."
        raise AssertionError("RT6 falló.")

    _record("G3-V2-RT6", "parity_mismatch_even_x_odd_in_conjugate_2d_blocked", _rt6)

    # RT7: Cero look-ahead en continuación 1996-2026 y bloqueo de recorte aislado >= 1996
    def _rt7() -> str:
        t_iso = np.arange(1996.0, 2024.0, 1.0, dtype=np.float64)
        ps_iso = PoliSeries(
            tensor_id="ISO_SLICE",
            relpath="synth",
            country_iso3="ESP",
            family="MARPOR_CABINET_SUPPLY",
            clock_type="annual",
            causal_class="A",
            se_semantics="none",
            pair_mode="conjugate_2d",
            channel_names=("c0", "c1"),
            t_years=t_iso,
            year_ref=t_iso.astype(np.int32),
            X=np.column_stack((np.sin(t_iso), np.cos(t_iso))),
            X_raw=np.column_stack((np.sin(t_iso), np.cos(t_iso))),
            se=np.full((t_iso.size, 2), np.nan),
            exog_shock_flag=np.zeros(t_iso.size, dtype=np.uint8),
            meta={},
            derivative_guard_passed=True,
            plane_id="test",
        )
        try:
            evaluate_prospective_continuation_1996(ps_iso, b_base=19, b_max=19)
        except IsolatedHoldoutSliceError:
            pass
        else:
            raise AssertionError("RT7 falló: no bloqueó recorte aislado 1996-2024.")

        t_full = np.arange(1960.0, 2020.0, 1.0, dtype=np.float64)
        yr_full = t_full.astype(np.int32)
        X_a = np.column_stack((np.sin(0.3 * t_full), np.cos(0.3 * t_full)))
        X_b = X_a.copy()
        X_b[yr_full >= 1996] = X_b[yr_full >= 1996] * -5.0 + 42.0
        ps_a = dataclasses.replace(ps_iso, tensor_id="CONT_INV", t_years=t_full, year_ref=yr_full, X=X_a, X_raw=X_a)
        ps_b = dataclasses.replace(ps_a, X=X_b, X_raw=X_b)
        r_a = evaluate_prospective_continuation_1996(ps_a, b_base=19, b_max=19)
        r_b = evaluate_prospective_continuation_1996(ps_b, b_base=19, b_max=19)
        if r_a["pre1995_fit_sha256"] != r_b["pre1995_fit_sha256"]:
            raise AssertionError("RT7 falló: fuga look-ahead detectada en pre1995_fit_sha256.")
        return "IsolatedHoldoutSliceError e invarianza bit a bit pre1995_fit_sha256 verificados."

    _record("G3-V2-RT7", "continuation_1996_zero_lookahead_and_isolated_holdout_blocked", _rt7)

    # RT8: Malla irregular bloquea IAAFT y rebanadas truncadas Gate 2 bloqueadas en Gate 3
    def _rt8() -> str:
        t_irr = np.array([1977.0, 1979.0, 1982.8, 1986.5, 1989.8, 1993.4, 1996.2, 2000.2, 2004.2, 2008.2, 2011.9, 2015.9, 2016.5, 2019.3, 2019.9])
        ts_irr = dataclasses.replace(
            _make_synth_ead_5ch_tensor("ESP", n_qtr=16),
            family="MARPOR_CABINET_SUPPLY",
            clock_type="electoral",
            t_years=t_irr,
            year_ref=np.floor(t_irr).astype(np.int32),
            X=np.zeros((t_irr.size, 5)),
            X_raw=np.zeros((t_irr.size, 5)),
            se=np.full((t_irr.size, 5), np.nan),
            exog_shock_flag=np.zeros(t_irr.size, dtype=np.uint8),
        )
        try:
            assert_iaaft_allowed_v2(ts_irr, contracts)
        except IrregularGridError:
            pass
        else:
            raise AssertionError("RT8 falló: no lanzó IrregularGridError.")

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            s1_rel = "data/canonical/panels/s1_dev/SYNTH_S1.npz"
            s1_file = td_p / s1_rel
            s1_file.parent.mkdir(parents=True, exist_ok=True)
            s1_file.write_bytes(b"dummy")
            sp_p = td_p / "data/canonical/splits_manifest_v2_0.json"
            _write_sealed_json_in_tmp(
                sp_p,
                {
                    "manifest_version": "gate1_splits_v2.0",
                    "gate2_authorized_relpaths": [s1_rel],
                    "tensors": [{"relpath": s1_rel, "allowed_in_gate2": True}],
                },
            )
            try:
                load_single_gate3_v2_tensor(s1_file, mode="stage2_global", contracts=contracts, manifest_path=sp_p, project_root=td_p)
            except QuarantineViolationError:
                return "IrregularGridError y QuarantineViolationError sobre rebanada Gate 2 verificados."
            raise AssertionError("RT8 falló en rebanada Gate 2.")

    _record("G3-V2-RT8", "irregular_grid_iaaft_and_gate2_s1dev_slices_excluded_in_gate3", _rt8)

    # RT9: Fuga de cuarentena S2_OOS bloqueada antes de abrir bytes en dry_run / gate2_only
    def _rt9() -> str:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            oos_rel = "data/canonical/by_country/ESP/EXEC_APPROVAL_QUARTERLY.npz"
            oos_file = td_p / oos_rel
            oos_file.parent.mkdir(parents=True, exist_ok=True)
            oos_file.write_bytes(b"unopened")
            sp_p = td_p / "data/canonical/splits_manifest_v2_0.json"
            _write_sealed_json_in_tmp(
                sp_p,
                {
                    "manifest_version": "gate1_splits_v2.0",
                    "gate2_authorized_relpaths": [],
                    "tensors": [{"relpath": oos_rel, "allowed_in_gate2": False}],
                },
            )
            try:
                load_single_gate3_v2_tensor(oos_file, mode="dry_run", contracts=contracts, manifest_path=sp_p, project_root=td_p)
            except S2OOSQuarantineLeakError:
                pass
            else:
                raise AssertionError("RT9 falló en load_single_gate3_v2_tensor(mode='dry_run').")
            try:
                load_stage2_vault_bundle(project_root=td_p, mode="dry_run", contracts=contracts, manifest_path=sp_p)
            except S2OOSQuarantineLeakError:
                return "S2OOSQuarantineLeakError verificado antes de abrir bytes en dry_run."
            raise AssertionError("RT9 falló en load_stage2_vault_bundle.")

    _record("G3-V2-RT9", "s2_oos_quarantine_leak_blocked_in_gate2_and_dry_run", _rt9)

    # RT10: Contaminación de USA post-Stage 1 en FDR de Stage 2 bloqueada
    def _rt10() -> str:
        try:
            pool_for_country_v2("USA")
        except PostStage1BenchmarkContaminationError:
            pass
        else:
            raise AssertionError("RT10 falló en pool_for_country_v2('USA').")

        usa_ent = HypothesisEntryV2(
            hypothesis_uid="F1::CONTINUATION_S1_FULL::USA::ILLEGAL",
            country_iso3="USA",
            pool="CONTINUATION_S1_FULL",
            fdr_family="F1",
            spell_id="USA_ILLEGAL",
            family_name="MARPOR_CABINET_SUPPLY",
            test_label="ILLEGAL_USA",
            p_value_gsjs=0.01,
            structural_gates_passed_gsjs=True,
            confirmed_mean_se2=True,
            power=_dummy_power("F1"),
            extra={},
        )
        try:
            build_fdr_ledger_v2([usa_ent], signed_approval_promoted_to_3a=False)
        except PostStage1BenchmarkContaminationError:
            return "PostStage1BenchmarkContaminationError verificado ante infiltración de USA."
        raise AssertionError("RT10 falló en build_fdr_ledger_v2.")

    _record("G3-V2-RT10", "post_stage1_usa_benchmark_contamination_blocked_in_stage2_fdr", _rt10)

    # RT11: AutoDowngradeTo3B respetado, <=1 reloj F1/país, y EAD 5-canales habilitado en Q4 Arm 4B.2
    def _rt11() -> str:
        e1 = HypothesisEntryV2(
            hypothesis_uid="F1::PRIMARY_BLIND::ESP::1",
            country_iso3="ESP",
            pool="PRIMARY_BLIND",
            fdr_family="F1",
            spell_id="ESP_1",
            family_name="MARPOR_CABINET_SUPPLY",
            test_label="CLOCK_1",
            p_value_gsjs=0.02,
            structural_gates_passed_gsjs=True,
            confirmed_mean_se2=True,
            power=_dummy_power("F1"),
            extra={},
        )
        e2 = dataclasses.replace(e1, hypothesis_uid="F1::PRIMARY_BLIND::ESP::2", spell_id="ESP_2")
        try:
            build_fdr_ledger_v2([e1, e2], signed_approval_promoted_to_3a=False)
        except FDRHygieneViolationError:
            pass
        else:
            raise AssertionError("RT11 falló: permitió 2 relojes F1 para ESP.")

        e_downgraded = dataclasses.replace(
            e1,
            hypothesis_uid="F1::PRIMARY_BLIND::COL::EXEC",
            country_iso3="COL",
            family_name="EXEC_APPROVAL_QUARTERLY",
        )
        try:
            build_fdr_ledger_v2([e_downgraded], signed_approval_promoted_to_3a=False)
        except FDRHygieneViolationError:
            pass
        else:
            raise AssertionError("RT11 falló: permitió EXEC_APPROVAL_QUARTERLY en F1 bajo AutoDowngradeTo3B.")

        # Verificar habilitación positiva v2.0.2 de EAD_DYAD_APPROVAL_QUARTERLY (5 ch) en Q4 Arm 4B.2
        ead_esp = _make_synth_ead_5ch_tensor("ESP")
        ead_chl = _make_synth_ead_5ch_tensor("CHL")
        out_4b2 = evaluate_arm_4b2_wear_and_iqr_v2(
            [ead_esp, ead_chl], cfg=Gate2Config(), b_base=29, b_max=29
        )
        if out_4b2.get("status") != "OK" or set(out_4b2["countries_by_family"]["EAD_DYAD_APPROVAL_QUARTERLY"]) != {"CHL", "ESP"}:
            raise AssertionError("RT11 falló: EAD_DYAD_APPROVAL_QUARTERLY no fue habilitado en Q4 Arm 4B.2.")
        return "FDRHygieneViolationError (un reloj/país + AutoDowngradeTo3B) y EAD 5ch en Q4 Arm 4B.2 verificados."

    _record("G3-V2-RT11", "auto_downgrade_to_3b_honored_f1_single_clock_and_ead_arm4b2_enabled", _rt11)

    # RT12: Diodo 3A -> 3B e inmutabilidad de artefactos 3A
    def _rt12() -> str:
        with tempfile.TemporaryDirectory() as td:
            st_root = Path(td)
            try:
                verify_chamber_3a_v2_seal_intact(st_root)
            except ChamberOrderViolationError:
                pass
            else:
                raise AssertionError("RT12 falló: permitió 3B antes de 3A.")

            c3a = st_root / "chamber_3a"
            c3a.mkdir(parents=True, exist_ok=True)
            sp_h = write_json_lf(c3a / "3a_spell_results.json", {"spells": []})
            _write_sealed_json_in_tmp(c3a / "3a_execution_receipt.json", {"artifact_sha256": {"3a_spell_results.json": sp_h}})
            write_json_lf(c3a / "3a_spell_results.json", {"spells": ["tampered"]})
            try:
                verify_chamber_3a_v2_seal_intact(st_root)
            except Gate3V2IntegrityError:
                return "ChamberOrderViolationError y Gate3V2IntegrityError verificados."
            raise AssertionError("RT12 falló tras adulteración de 3a_spell_results.json.")

    _record("G3-V2-RT12", "chamber_diode_3b_before_3a_and_3a_immutability_enforced", _rt12)

    # RT13: Columna rival obligatoria, DOIs/URLs válidos y procedencia decimal estricta en Parte I
    def _rt13() -> str:
        sealed_v = {"questions": {"Q1_GLOBAL": {"verdict": "REFUTADA"}}}
        bad_3c = {
            "entries": [
                {
                    "target_id": "ESP_2015",
                    "question_ref": "Q1_GLOBAL",
                    "claimed_3a_verdict": "REFUTADA",
                    "convergent_or_contextual_sources": [
                        {"source_kind": "academic_doi", "identifier_or_url": "10.1017/S000305542000001X", "title_or_description": "Paper"}
                    ],
                    "rival_explanations_and_contradictions": [],
                }
            ]
        }
        try:
            validate_3c_v2_triangulation_payload(bad_3c, sealed_3a_verdicts=sealed_v)
        except ReportProvenanceError:
            pass
        else:
            raise AssertionError("RT13 falló: aceptó rival_explanations_and_contradictions vacío.")

        try:
            verify_parte_i_v2_numeric_provenance("Valor inventado: 0.91827 en tabla.", allowed_3a_payloads=[{"p": 0.0412}])
        except ReportProvenanceError:
            return "ReportProvenanceError verificado en 3C sin columna rival y en decimal inventado Parte I."
        raise AssertionError("RT13 falló en procedencia decimal.")

    _record("G3-V2-RT13", "chamber_3c_rival_column_doi_url_and_report_provenance_enforced", _rt13)

    # RT14: EAD_DYAD_APPROVAL_QUARTERLY (5 canales) y GBR_POLICY_MOOD_ANNUAL bloqueados en Q6
    def _rt14() -> str:
        for bad_ts in (_make_synth_ead_5ch_tensor("ESP"), _make_synth_gbr_mood_tensor()):
            try:
                evaluate_single_tensor_q6_v2(bad_ts, contracts=contracts, b_base=19, b_max=19)
            except CausalClassViolationError:
                continue
            raise AssertionError(f"RT14 falló: '{bad_ts.family}' no lanzó CausalClassViolationError en Q6.")
        return "CausalClassViolationError verificado sobre EAD_DYAD_APPROVAL_QUARTERLY y GBR_POLICY_MOOD_ANNUAL en Q6."

    _record("G3-V2-RT14", "causal_class_violation_blocks_ead_dyad_and_gbr_mood_in_q6", _rt14)

    # RT15: Concatenación ilegal OIT wdi_unemp_ilo_pct < 1991 bloqueada en Q2
    def _rt15() -> str:
        bad_wdi = {"ESP": {1989: {"wdi_unemp_ilo_pct": 17.2, "wdi_cpi_asinh": 1.8}}}
        try:
            build_q2_v2_hypothesis_entries_and_outputs(
                tensors=[],
                wdi_controls_by_country=bad_wdi,
                contracts=contracts,
                prereg={},
                cfg=Gate2Config(),
                b_base=19,
                b_max=19,
            )
        except UnempRegimeConcatenationError:
            return "UnempRegimeConcatenationError verificado ante wdi_unemp_ilo_pct finito en 1989 < 1991."
        raise AssertionError("RT15 falló.")

    _record("G3-V2-RT15", "unemp_regime_concatenation_pre1991_ilo_blocked_in_q2", _rt15)

    # RT16: Frente Nacional colombiano (1958-1974) y filtro competitivo caretaker/pacto
    def _rt16() -> str:
        try:
            enforce_colombia_frente_nacional_tensor_guard(
                "COL",
                "COL_ELECTORAL_COMPETITION",
                np.array([1958, 1962, 1966, 1970, 1974], dtype=np.int32),
                {"ideology_kind": "static_party_family"},
            )
        except ConstructValidityViolationError:
            pass
        else:
            raise AssertionError("RT16 falló en guarda de tensor COL Frente Nacional.")

        bad_ep = [
            {
                "country_iso3": "COL",
                "episode_id": "COL_1962",
                "source_kind": "DPI",
                "start_year": 1962,
                "end_year": 1966,
                "episode_duration_yr": 4.0,
                "turnover_or_termination_event": 1,
                "era_post1996_flag": 0,
                "enp_parliament_seats": 2.0,
                "minority_cabinet_flag": 0,
                "coalition_cabinet_flag": 1,
                "cabinet_ideology_bloc_sign": 1.0,
                "caretaker_flag": False,
                "constitutional_pact_turnover": True,
            }
        ]
        try:
            build_q4_v2_hypothesis_entries_and_outputs(
                tensors=[],
                cabinet_episodes=bad_ep,
                primary_f1_records=[],
                f1_confirmed_uids=set(),
                prereg={},
                cfg=Gate2Config(),
                b_base=19,
                b_max=19,
            )
        except ConstructValidityViolationError:
            return "ConstructValidityViolationError verificado en COL 1958–1974 (tensor + panel de episodios)."
        raise AssertionError("RT16 falló en panel de episodios.")

    _record("G3-V2-RT16", "colombia_1958_1974_frente_nacional_and_caretaker_pact_guard_enforced", _rt16)

    # RT17: Higiene null en Q5, 6.ª etiqueta epistémica FDR y honestidad null en 3B.2
    def _rt17() -> str:
        q5_v = resolve_manifesto_q5_v2_verdict(
            q5_outputs={"country_records": [], "pooled_driscoll_kraay_panels": {}},
            fdr_ledger={"by_uid": {}},
        )
        if q5_v["symmetry_holds"] is not None or q5_v["symmetry_holds_within_035_or_ci"] is not None:
            raise AssertionError("RT17 falló: Q5 no serializó None ante 0 curvaturas confirmadas.")

        lbl6 = classify_six_state_epistemic_status_v2(
            eligible_for_fdr=True,
            p_value_gsjs=0.012,
            q_value_bh=0.140,
            q_threshold=0.05,
            local_alpha=0.05,
            structural_gates_passed_gsjs=True,
            confirmed_mean_se2=True,
            pessimistic_not_robust=False,
        )
        if lbl6 != "CICLO_LOCAL_DETECTADO_NO_SUPERADO_FDR_GLOBAL":
            raise AssertionError(f"RT17 falló: etiqueta recibida '{lbl6}'.")

        m3b2 = scan_3b2_institutional_friction_v2(
            [_make_synth_ead_5ch_tensor("ESP", n_qtr=20)],
            cabinet_episodes=[
                {
                    "country_iso3": "ESP",
                    "start_year": 1986,
                    "end_year": 1992,
                    "minority_cabinet_flag": False,
                    "coalition_cabinet_flag": False,
                    "caretaker_flag": False,
                    "constitutional_pact_turnover": False,
                }
            ],
        )
        rec0 = m3b2["records"][0]
        if rec0["speed_ratio_friction_over_unified"] is not None:
            raise AssertionError("RT17 falló: 3B.2 no serializó None cuando n_friction == 0 < 3.")
        return "Higiene null en Q5, etiqueta CICLO_LOCAL_DETECTADO_NO_SUPERADO_FDR_GLOBAL y null en 3B.2 verificados."

    _record("G3-V2-RT17", "q5_null_symmetry_hygiene_local_cycle_fdr_label_and_3b2_null_honesty", _rt17)

    # RT18: Escáner estático AST de aislamiento único en vault_loader_v2.py
    def _rt18() -> str:
        ast_rep = verify_gate3_v2_ast_isolation(root)
        if not ast_rep["zero_violations"]:
            raise AssertionError(f"RT18 falló: violaciones AST detectadas: {ast_rep['violations']}")
        return f"0 violaciones AST en {ast_rep['files_scanned']} módulos inspeccionados."

    _record("G3-V2-RT18", "ast_single_vault_gateway_zero_pandas_pyarrow_etl_leak_verified", _rt18)

    return {
        "status": "PASS_ZERO_VIOLATIONS",
        "total_vectors": len(results),
        "passed_vectors": sum(1 for r in results if r["passed"]),
        "real_s2_oos_files_accessed": 0,
        "vectors": results,
    }
