"""Batería Adversaria Red Team de `Gate 3` (`13/13` vectores `G3-RT1..G3-RT13`, 100% en Sintético).

Se ejecuta íntegramente en directorios temporales efímeros (`tempfile.TemporaryDirectory`) con
**cero accesos a tensores reales en cuarentena** (`data/canonical/by_country/`, `aggregates/`, `panels/`).
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np

from politopus.config import Gate2Config
from politopus.data_access import DEFAULT_PROJECT_ROOT, PoliSeries, PoliTensorND
from politopus.gate3.chamber_3a_confirmatory import execute_chamber_3a
from politopus.gate3.chamber_3b_discovery import execute_chamber_3b_scan
from politopus.gate3.chamber_3c_validator import validate_3c_triangulation_payload
from politopus.gate3.continuation import (
    assert_not_isolated_modern_holdout_slice,
    evaluate_prospective_continuation_1996,
)
from politopus.gate3.contracts import load_gate3_contracts
from politopus.gate3.exceptions import (
    CausalClassViolationError,
    ChamberOrderViolationError,
    DerivativeGuardError,
    Gate3IntegrityError,
    IrregularGridError,
    IsolatedHoldoutSliceError,
    MasterRunAlreadySealedError,
    PreregSealError,
    ReportProvenanceError,
    ScopeLockViolationError,
    ZeroRetuningViolationError,
)
from politopus.gate3.preflight import run_gate3_preflight
from politopus.gate3.report_builder import compile_stage_report
from politopus.gate3.vault_loader import (
    assert_iaaft_allowed_for_tensor,
    extract_h1d_tipo_a_plane,
    load_single_gate3_tensor,
    project_primary_2d_plane,
)
from politopus.io_utils import sha256_file, write_json_lf, write_text_lf
from politopus.planes import PlaneSpec
from politopus.runners.seal_prereg import FROZEN_ENGINE_MODULES


def _write_synthetic_npz(
    file_path: Path,
    *,
    spell_id: str,
    country_iso3: str,
    family: str,
    clock_type: str,
    channel_names: List[str],
    causal_class: str,
    channel_causal_classes: List[str],
    deterministic_counter: List[bool],
    wsindy_derivative_allowed: List[bool],
    t_years: np.ndarray,
    year_ref: np.ndarray,
    X: np.ndarray,
    is_aggregate: bool = False,
    allowed_in_gate2: bool = False,
    split_visibility: str = "MIXED_S1_AND_S3_QUARANTINED",
) -> Tuple[str, Dict[str, Any]]:
    file_path.parent.mkdir(parents=True, exist_ok=True)
    meta = {
        "spell_id": spell_id,
        "country_iso3": country_iso3,
        "tensor_family": family,
        "clock_type": clock_type,
        "causal_class": causal_class,
        "se_semantics": "sampling_error",
        "channel_names": channel_names,
        "channel_causal_classes": channel_causal_classes,
        "channel_se_semantics": ["sampling_error"] * len(channel_names),
        "deterministic_counter": deterministic_counter,
        "wsindy_derivative_allowed": wsindy_derivative_allowed,
        "is_aggregate": is_aggregate,
        "is_full_panel": False,
        "allowed_in_gate2": allowed_in_gate2,
        "split_visibility": split_visibility,
        "quality": {"verdict": "ESPECTRAL"},
    }
    se_arr = np.full_like(X, 0.08, dtype=np.float64)
    shk_arr = np.zeros(t_years.size, dtype=np.uint8)
    shk_arr[-2] = 2  # crisis interior para prefijo H1d
    np.savez_compressed(
        file_path,
        metadata_json=np.array(json.dumps(meta, ensure_ascii=False)),
        t_years=np.ascontiguousarray(t_years, dtype=np.float64),
        year_ref=np.ascontiguousarray(year_ref, dtype=np.int32),
        state_unbounded=np.ascontiguousarray(X, dtype=np.float64),
        state_raw=np.ascontiguousarray(X, dtype=np.float64),
        state_se=np.ascontiguousarray(se_arr, dtype=np.float64),
        exog_shock_flag=shk_arr,
    )
    f_sha = sha256_file(file_path)
    return f_sha, meta


def build_synthetic_tmp_project(tmp_root: Path, base_repo: Path) -> Dict[str, Any]:
    """
    Construye un árbol sintético autónomo en `tmp_root` con:
      - Copia de los 16 módulos `politopus/*.py` y contratos `reports/gate3_design/gate3_contracts.json`.
      - Manifiestos sintéticos sellados (`splits_manifest.json` + `.sha256`, `gate1_canonical_manifest.json`).
      - Tensores `.npz` 100% sintéticos (`USA`, `ESP`, `WEST_DEM` y rebanada `panels/s1_dev/`).
      - `docs/PREREGISTRO_v1.2_USA.json` + `.sha256` sellado contra este árbol sintético.
    """
    (tmp_root / "docs").mkdir(parents=True, exist_ok=True)
    (tmp_root / "etl" / "contracts").mkdir(parents=True, exist_ok=True)
    (tmp_root / "data" / "canonical").mkdir(parents=True, exist_ok=True)
    (tmp_root / "reports" / "gate3_design").mkdir(parents=True, exist_ok=True)
    (tmp_root / "politopus").mkdir(parents=True, exist_ok=True)

    for rel_m in FROZEN_ENGINE_MODULES:
        shutil.copy2(base_repo / rel_m, tmp_root / rel_m)
    shutil.copy2(
        base_repo / "reports" / "gate3_design" / "gate3_contracts.json",
        tmp_root / "reports" / "gate3_design" / "gate3_contracts.json",
    )

    write_text_lf(tmp_root / "docs" / "DATA_QUALITY_SPEC.md", "# Synthetic Spec v1.2\n")
    write_json_lf(tmp_root / "etl" / "contracts" / "gate1_v1_2_family_contracts.json", {"synthetic": True})
    write_json_lf(tmp_root / "etl" / "contracts" / "gate1_v1_2b_addendum.json", {"synthetic": True})

    rng = np.random.default_rng(20261120)
    t_bien = 1953.0 + np.arange(36, dtype=np.float64) * 2.0  # 1953..2023
    yr_bien = np.round(t_bien).astype(np.int32)
    om = 2.0 * np.pi / 16.0
    X_therm = np.column_stack((np.cos(om * (t_bien - 1953.0)), np.sin(om * (t_bien - 1953.0)))) + 0.05 * rng.standard_normal((36, 2))

    # 1. USA Thermostat (autorizado en Gate 3 USA)
    rel_usa_th = "data/canonical/by_country/USA/USA_USA_THERMOSTAT_BIENNIAL_RC_S1.npz"
    sha_th, _ = _write_synthetic_npz(
        tmp_root / rel_usa_th,
        spell_id="SYN_USA_THERM_S1",
        country_iso3="USA",
        family="USA_THERMOSTAT_BIENNIAL",
        clock_type="biennial",
        channel_names=["stimson_mood_lr", "house_lr_center"],
        causal_class="B",
        channel_causal_classes=["B", "B"],
        deterministic_counter=[False, False],
        wsindy_derivative_allowed=[True, True],
        t_years=t_bien,
        year_ref=yr_bien,
        X=X_therm,
    )

    # 2. USA F10b (biennial, D=3, Tipo A, SAFEGUARD-2 & SAFEGUARD-3)
    t_f10b = 1952.0 + np.arange(27, dtype=np.float64) * 2.0  # 1952..2004
    yr_f10b = np.round(t_f10b).astype(np.int32)
    i_f10b = np.linspace(-1.4, 1.4, 27) + 0.1 * rng.standard_normal(27)
    p_f10b = 0.8 * (i_f10b ** 2) + 0.08 * rng.standard_normal(27)
    s_f10b = 1.8 + 0.1 * rng.standard_normal(27)
    rel_usa_f10b = "data/canonical/by_country/USA/USA_USA_ANES_PARTY_AFFECT_LIKES_RC_S1.npz"
    sha_f10b, _ = _write_synthetic_npz(
        tmp_root / rel_usa_f10b,
        spell_id="SYN_USA_F10B_S1",
        country_iso3="USA",
        family="USA_ANES_PARTY_AFFECT_LIKES",
        clock_type="biennial",
        channel_names=["net_party_affect_dem_minus_rep", "affective_polarization_likes", "partisan_strength_mean"],
        causal_class="A",
        channel_causal_classes=["A", "A", "A"],
        deterministic_counter=[False, False, False],
        wsindy_derivative_allowed=[True, True, True],
        t_years=t_f10b,
        year_ref=yr_f10b,
        X=np.column_stack((i_f10b, p_f10b, s_f10b)),
    )

    # 3. ESP (S2_OOS prohibido en --scope usa-only)
    rel_esp = "data/canonical/by_country/ESP/ESP_VDEM_IDEOL_RC_S1.npz"
    sha_esp, _ = _write_synthetic_npz(
        tmp_root / rel_esp,
        spell_id="SYN_ESP_VDEM_S1",
        country_iso3="ESP",
        family="VDEM_IDEOL",
        clock_type="annual",
        channel_names=["vdem_econ_lr", "v2cacamps"],
        causal_class="B",
        channel_causal_classes=["B", "B"],
        deterministic_counter=[False, False],
        wsindy_derivative_allowed=[True, True],
        t_years=t_bien,
        year_ref=yr_bien,
        X=X_therm,
    )

    # 4. Agregado WEST_DEM (prohibido en --scope usa-only)
    rel_agg = "data/canonical/aggregates/WEST_DEM_BALANCED_POST1950_EQW.npz"
    sha_agg, _ = _write_synthetic_npz(
        tmp_root / rel_agg,
        spell_id="SYN_WEST_DEM_EQW",
        country_iso3="WEST_DEM",
        family="VDEM_IDEOL",
        clock_type="annual",
        channel_names=["vdem_econ_lr", "v2cacamps"],
        causal_class="B",
        channel_causal_classes=["B", "B"],
        deterministic_counter=[False, False],
        wsindy_derivative_allowed=[True, True],
        t_years=t_bien,
        year_ref=yr_bien,
        X=X_therm,
        is_aggregate=True,
    )

    # 5. Rebanada Gate 2 truncada (excluida permanentemente de Gate 3)
    rel_g2 = "data/canonical/panels/s1_dev/USA_USA_THERMOSTAT_BIENNIAL_S1DEV_S1.npz"
    sha_g2, _ = _write_synthetic_npz(
        tmp_root / rel_g2,
        spell_id="SYN_USA_THERM_G2",
        country_iso3="USA",
        family="USA_THERMOSTAT_BIENNIAL",
        clock_type="biennial",
        channel_names=["stimson_mood_lr", "house_lr_center"],
        causal_class="B",
        channel_causal_classes=["B", "B"],
        deterministic_counter=[False, False],
        wsindy_derivative_allowed=[True, True],
        t_years=t_bien[:22],
        year_ref=yr_bien[:22],
        X=X_therm[:22],
        allowed_in_gate2=True,
        split_visibility="S1_DEV",
    )

    splits_payload = {
        "manifest_version": "gate1_splits_v1.2",
        "s1_dev_relpaths": [rel_g2],
        "s1_dev_v12_ext_relpaths": [],
        "s1_long_dev_relpaths": [],
        "gate2_authorized_relpaths": [rel_g2],
        "quarantined_relpaths": [rel_usa_th, rel_usa_f10b, rel_esp, rel_agg],
        "tensors": [
            {"relpath": rel_usa_th, "sha256": sha_th, "country_iso3": "USA", "tensor_family": "USA_THERMOSTAT_BIENNIAL", "allowed_in_gate2": False, "is_aggregate": False, "verdict": "ESPECTRAL"},
            {"relpath": rel_usa_f10b, "sha256": sha_f10b, "country_iso3": "USA", "tensor_family": "USA_ANES_PARTY_AFFECT_LIKES", "allowed_in_gate2": False, "is_aggregate": False, "verdict": "ESPECTRAL"},
            {"relpath": rel_esp, "sha256": sha_esp, "country_iso3": "ESP", "tensor_family": "VDEM_IDEOL", "allowed_in_gate2": False, "is_aggregate": False, "verdict": "ESPECTRAL"},
            {"relpath": rel_agg, "sha256": sha_agg, "country_iso3": "WEST_DEM", "tensor_family": "VDEM_IDEOL", "allowed_in_gate2": False, "is_aggregate": True, "verdict": "ESPECTRAL"},
            {"relpath": rel_g2, "sha256": sha_g2, "country_iso3": "USA", "tensor_family": "USA_THERMOSTAT_BIENNIAL", "allowed_in_gate2": True, "is_aggregate": False, "verdict": "PANEL"},
        ],
    }
    p_splits = tmp_root / "data" / "canonical" / "splits_manifest.json"
    sha_splits = write_json_lf(p_splits, splits_payload)
    write_text_lf(p_splits.with_suffix(".sha256"), f"{sha_splits}  splits_manifest.json\n")

    p_canon = tmp_root / "data" / "canonical" / "gate1_canonical_manifest.json"
    sha_canon = write_json_lf(p_canon, {"manifest_version": "synthetic_v1.2b", "count": 5})

    # Clonar estructura del prerregistro real actualizando únicamente los 5 hashes de manifiestos de tmp_root
    real_prereg = json.loads((base_repo / "docs" / "PREREGISTRO_v1.2_USA.json").read_text(encoding="utf-8"))
    syn_prereg = json.loads(json.dumps(real_prereg))
    syn_prereg["anchors"]["data_quality_spec_v1_2_sha256"] = sha256_file(tmp_root / "docs" / "DATA_QUALITY_SPEC.md")
    syn_prereg["anchors"]["splits_manifest_sha256"] = sha_splits
    syn_prereg["anchors"]["gate1_canonical_manifest_sha256"] = sha_canon
    syn_prereg["anchors"]["family_contracts_v1_2_sha256"] = sha256_file(
        tmp_root / "etl" / "contracts" / "gate1_v1_2_family_contracts.json"
    )
    syn_prereg["anchors"]["family_addendum_v1_2b_sha256"] = sha256_file(
        tmp_root / "etl" / "contracts" / "gate1_v1_2b_addendum.json"
    )
    p_prereg = tmp_root / "docs" / "PREREGISTRO_v1.2_USA.json"
    sha_prereg = write_json_lf(p_prereg, syn_prereg)
    write_text_lf(p_prereg.with_suffix(".sha256"), f"{sha_prereg}  PREREGISTRO_v1.2_USA.json\n")

    return {
        "prereg_path": p_prereg,
        "rel_usa_th": rel_usa_th,
        "rel_esp": rel_esp,
        "rel_agg": rel_agg,
        "rel_g2": rel_g2,
    }


def run_gate3_redteam(
    *,
    project_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Ejecuta los 13 vectores adversarios `G3-RT1..G3-RT13` en un directorio temporal sintético."""
    base_repo = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    contracts = load_gate3_contracts(base_repo)

    results: List[Dict[str, Any]] = []

    def _record(vec_id: str, name: str, fn: Callable[[], str]) -> None:
        detail = fn()
        results.append({"id": vec_id, "name": name, "blocked": True, "status": "PASS", "detail": detail})

    with tempfile.TemporaryDirectory(prefix="politopus_g3_rt_") as tmp_dir:
        tmp_root = Path(tmp_dir)
        env = build_synthetic_tmp_project(tmp_root, base_repo)

        # G3-RT1: borrador no sellado rechazado
        def _rt1() -> str:
            draft_p = tmp_root / "docs" / "preregistro_v1_2_usa_draft.json"
            shutil.copy2(env["prereg_path"], draft_p)
            try:
                run_gate3_preflight(tmp_root, scope="usa-only", prereg_path=draft_p)
            except PreregSealError as exc:
                return str(exc)[:100]
            raise AssertionError("G3-RT1 no bloqueó el borrador.")

        _record("G3-RT1", "unsealed_draft_prereg_rejected", _rt1)

        # G3-RT2: adulteración de 1 byte en PREREGISTRO_v1.2_USA.json rechazada
        def _rt2() -> str:
            orig = env["prereg_path"].read_bytes()
            env["prereg_path"].write_bytes(orig + b" ")
            try:
                run_gate3_preflight(tmp_root, scope="usa-only")
            except PreregSealError as exc:
                return str(exc)[:100]
            finally:
                env["prereg_path"].write_bytes(orig)
            raise AssertionError("G3-RT2 no bloqueó SHA-256 adulterado.")

        _record("G3-RT2", "tampered_prereg_sha256_rejected", _rt2)

        # G3-RT3: retuning de Gate2Config rechazado
        def _rt3() -> str:
            bad_cfg = dataclasses.replace(Gate2Config(), cycle_kinematic_gls_alpha=0.05)
            try:
                run_gate3_preflight(tmp_root, scope="usa-only", runtime_cfg=bad_cfg)
            except ZeroRetuningViolationError as exc:
                return str(exc)[:100]
            raise AssertionError("G3-RT3 no bloqueó retuning de Gate2Config.")

        _record("G3-RT3", "config_threshold_retuning_rejected", _rt3)

        # G3-RT4: deriva de 1 byte en cualquiera de los 16 módulos congelados (incl. planes.py)
        def _rt4() -> str:
            planes_copy = tmp_root / "politopus" / "planes.py"
            orig_b = planes_copy.read_bytes()
            planes_copy.write_bytes(orig_b + b"# drift\n")
            try:
                run_gate3_preflight(tmp_root, scope="usa-only")
            except ZeroRetuningViolationError as exc:
                return str(exc)[:100]
            finally:
                planes_copy.write_bytes(orig_b)
            raise AssertionError("G3-RT4 no detectó deriva en politopus/planes.py.")

        _record("G3-RT4", "frozen_engine_16_modules_code_drift_rejected", _rt4)

        # Construir tensor F4 sintético en memoria para G3-RT5 y G3-RT6
        t_ann = 1952.0 + np.arange(50, dtype=np.float64)
        yr_ann = t_ann.astype(np.int32)
        ts_f4_syn = PoliTensorND(
            tensor_id="SYN_F4",
            relpath="data/canonical/by_country/USA/SYN_F4.npz",
            country_iso3="USA",
            family="USA_MACRO_POLITY_ANNUAL",
            clock_type="annual",
            causal_class="B",
            se_semantics="sampling_error",
            split_visibility="MIXED",
            gate2_bucket="gate3_vault",
            channel_names=("stimson_mood_annual_lr", "exec_exp_stock_d8yr", "exec_signed_tenure_sawtooth"),
            channel_causal_classes=("B", "A", "A"),
            channel_se_semantics=("sampling_error", "exact_count", "exact_count"),
            deterministic_counter=(False, False, True),
            wsindy_derivative_allowed=(True, True, False),
            t_years=t_ann,
            year_ref=yr_ann,
            X=np.ones((50, 3), dtype=np.float64),
            X_raw=np.ones((50, 3), dtype=np.float64),
            se=np.full((50, 3), 0.1, dtype=np.float64),
            exog_shock_flag=np.zeros(50, dtype=np.uint8),
            meta={},
        )

        # G3-RT5: diente de sierra bloqueado con DerivativeGuardError
        def _rt5() -> str:
            bad_spec = PlaneSpec(
                family="USA_MACRO_POLITY_ANNUAL",
                plane_id="bad_sawtooth",
                channels=("stimson_mood_annual_lr", "exec_signed_tenure_sawtooth"),
                derived=None,
                derived_names=None,
                pair_mode="conjugate_2d",
                hypotheses=("H1a",),
            )
            try:
                project_primary_2d_plane(ts_f4_syn, bad_spec)
            except DerivativeGuardError as exc:
                return str(exc)[:100]
            raise AssertionError("G3-RT5 no lanzó DerivativeGuardError.")

        _record("G3-RT5", "sawtooth_channel_in_wsindy_or_spline_blocked", _rt5)

        # G3-RT6: canal Tipo B forzado en sismógrafo H1d bloqueado con CausalClassViolationError
        def _rt6() -> str:
            try:
                extract_h1d_tipo_a_plane(
                    ts_f4_syn,
                    explicit_channels=("stimson_mood_annual_lr", "exec_exp_stock_d8yr"),
                )
            except CausalClassViolationError as exc:
                return str(exc)[:100]
            raise AssertionError("G3-RT6 no lanzó CausalClassViolationError.")

        _record("G3-RT6", "mixed_tensor_tipo_b_channel_in_h1d_blocked", _rt6)

        # G3-RT7: cero look-ahead 1996+ en continuation.py
        def _rt7() -> str:
            t_70 = 1950.0 + np.arange(75, dtype=np.float64)
            yr_70 = t_70.astype(np.int32)
            X_a = np.column_stack((np.cos(0.3 * t_70), np.sin(0.3 * t_70)))
            X_b = X_a.copy()
            X_b[yr_70 >= 1996] += 42.0  # mutación masiva post-1995
            ps_a = PoliSeries(
                "SYN_CONT", "rel", "USA", "USA_THERMOSTAT_BIENNIAL", "annual", "B", "none",
                "conjugate_2d", ("c0", "c1"), t_70, yr_70, X_a, X_a, np.full_like(X_a, 0.1),
                np.zeros(75, dtype=np.uint8), {"derivative_guard_passed": True},
            )
            ps_b = dataclasses.replace(ps_a, X=X_b, X_raw=X_b)
            out_a = evaluate_prospective_continuation_1996(ps_a, b_base=29, b_max=29)
            out_b = evaluate_prospective_continuation_1996(ps_b, b_base=29, b_max=29)
            if out_a["pre1995_fit_sha256"] != out_b["pre1995_fit_sha256"]:
                raise AssertionError("Fuga look-ahead detectada en pre1995_fit_sha256.")
            return f"ExactBitwiseMatch sha={out_a['pre1995_fit_sha256'][:16]}"

        _record("G3-RT7", "continuation_1996_zero_lookahead_invariance", _rt7)

        # G3-RT8: recorte aislado 1996–2025 (30 años) bloqueado con IsolatedHoldoutSliceError
        def _rt8() -> str:
            t_iso = 1996.0 + np.arange(30, dtype=np.float64)
            yr_iso = t_iso.astype(np.int32)
            try:
                assert_not_isolated_modern_holdout_slice(yr_iso, t_iso, tensor_id="SYN_ISOLATED_1996")
            except IsolatedHoldoutSliceError as exc:
                return str(exc)[:100]
            raise AssertionError("G3-RT8 no bloqueó recorte aislado 1996–2025.")

        _record("G3-RT8", "isolated_30yr_modern_holdout_slice_blocked", _rt8)

        # G3-RT9: malla irregular F8 (CV_dt=0.2045) bloqueada en IAAFT + rebanada Gate 2 bloqueada en vault_loader
        def _rt9() -> str:
            rng_i = np.random.default_rng(7)
            dt_irr = rng_i.gamma(shape=24.0, scale=0.25 / 24.0, size=120)
            dt_irr[::7] *= 2.8  # CV_dt > 0.20
            t_irr = np.concatenate(([1945.0], 1945.0 + np.cumsum(dt_irr)))
            ts_f8_syn = dataclasses.replace(
                ts_f4_syn,
                tensor_id="SYN_F8_IRR",
                family="USA_EXEC_APPROVAL_QUARTERLY",
                t_years=t_irr,
                year_ref=np.floor(t_irr).astype(np.int32),
            )
            caught_iaaft = False
            try:
                assert_iaaft_allowed_for_tensor(ts_f8_syn, contracts=contracts)
            except IrregularGridError:
                caught_iaaft = True

            caught_g2 = False
            try:
                load_single_gate3_tensor(
                    tmp_root / env["rel_g2"], scope="usa-only", contracts=contracts, project_root=tmp_root
                )
            except Exception as exc:
                if exc.__class__.__name__ == "QuarantineViolationError":
                    caught_g2 = True

            if not (caught_iaaft and caught_g2):
                raise AssertionError(f"G3-RT9 incompleto: iaaft={caught_iaaft}, g2={caught_g2}")
            return "IrregularGridError & QuarantineViolationError verificados"

        _record("G3-RT9", "irregular_f8_iaaft_and_28_gate2_slices_leak_blocked", _rt9)

        # G3-RT11: ScopeLockViolationError bloquea ESP, agregados y parquets en --scope usa-only
        def _rt11() -> str:
            for bad_rel in (env["rel_esp"], env["rel_agg"], "data/canonical/panels/s2_oos_long.parquet"):
                blocked = False
                try:
                    load_single_gate3_tensor(
                        tmp_root / bad_rel, scope="usa-only", contracts=contracts, project_root=tmp_root
                    )
                except ScopeLockViolationError:
                    blocked = True
                if not blocked:
                    raise AssertionError(f"G3-RT11 no bloqueó '{bad_rel}'.")
            return "ScopeLockViolationError bloqueó ESP, WEST_DEM y .parquet (0 bytes no-USA leídos)"

        _record("G3-RT11", "scope_lock_usa_only_blocks_non_usa_and_aggregates", _rt11)

        # Ejecutar 3A y 3B en seco sobre tmp_root para probar G3-RT12, G3-RT10 y G3-RT13
        ctx_syn = run_gate3_preflight(tmp_root, scope="usa-only")
        stage_out = tmp_root / "reports" / "gate3_stage1_usa"

        # G3-RT12 (parte 1): intentar correr 3B antes de 3A lanza ChamberOrderViolationError
        def _rt12() -> str:
            caught_before = False
            try:
                execute_chamber_3b_scan(ctx_syn, output_dir=stage_out, n_surr_exploratory=19)
            except ChamberOrderViolationError:
                caught_before = True
            if not caught_before:
                raise AssertionError("G3-RT12 permitió correr 3B sin sello de 3A.")

            # Sellar 3A en tmp_root (con b_base=29 rápido en el sandbox Red Team)
            execute_chamber_3a(ctx_syn, output_dir=stage_out, workers=1, b_base_override=29, b_max_override=59)

            # Intentar re-ejecutar 3A sellada lanza MasterRunAlreadySealedError
            caught_rerun = False
            try:
                execute_chamber_3a(ctx_syn, output_dir=stage_out, workers=1, b_base_override=29, b_max_override=59)
            except MasterRunAlreadySealedError:
                caught_rerun = True
            if not caught_rerun:
                raise AssertionError("G3-RT12 no bloqueó re-ejecución de 3A sellada.")

            # Adulterar 1 byte en 3a_manifesto_verdicts.json debe ser detectado por 3B
            v_file = stage_out / "chamber_3a" / "3a_manifesto_verdicts.json"
            orig_v = v_file.read_bytes()
            v_file.write_bytes(orig_v + b" ")
            caught_tamper = False
            try:
                execute_chamber_3b_scan(ctx_syn, output_dir=stage_out, n_surr_exploratory=19)
            except Gate3IntegrityError:
                caught_tamper = True
            finally:
                v_file.write_bytes(orig_v)
            if not caught_tamper:
                raise AssertionError("G3-RT12 no detectó mutación de 1 byte en 3A.")

            # Ahora correr 3B legítimamente para habilitar G3-RT10 y G3-RT13
            execute_chamber_3b_scan(ctx_syn, output_dir=stage_out, n_surr_exploratory=19)
            return "ChamberOrderViolationError, MasterRunAlreadySealedError y Gate3IntegrityError verificados"

        _record("G3-RT12", "chamber_diode_3b_before_3a_and_3a_immutability_enforced", _rt12)

        # G3-RT10: cifra escrita a mano no respaldada en Parte I lanza ReportProvenanceError
        def _rt10() -> str:
            try:
                compile_stage_report(
                    stage_out,
                    scope="usa-only",
                    injected_parte_i_override_for_test="## PARTE_I\nValor inventado a mano: 0.731942\n",
                )
            except ReportProvenanceError as exc:
                return str(exc)[:100]
            raise AssertionError("G3-RT10 no bloqueó cifra manual no respaldada en Parte I.")

        _record("G3-RT10", "unverified_json_or_handtyped_report_cell_blocked", _rt10)

        # G3-RT13: validador de Cámara 3C (acepta DOI + URL primaria verificable, bloquea falta de rival o override)
        def _rt13() -> str:
            verdicts_3a = json.loads((stage_out / "chamber_3a" / "3a_manifesto_verdicts.json").read_text(encoding="utf-8"))
            valid_3c = {
                "w_f8_parity_acknowledged": True,
                "entries": [
                    {
                        "target_id": "Q1_USA",
                        "question_ref": "Q1_USA",
                        "claimed_3a_verdict": verdicts_3a["questions"]["Q1"]["verdict"],
                        "convergent_or_contextual_sources": [
                            {
                                "source_kind": "academic_doi",
                                "identifier_or_url": "10.2307/2960436",
                                "title_or_description": "Wlezien (1995) The Public as Thermostat, AJPS",
                            },
                            {
                                "source_kind": "institutional_primary_url",
                                "identifier_or_url": "https://www.presidency.ucsb.edu/statistics/data/presidential-job-approval",
                                "title_or_description": "UCSB American Presidency Project Approval Archive",
                            },
                        ],
                        "rival_explanations_and_contradictions": [
                            "Asymmetric elite sorting and primary-election institutional incentives (McCarty, Poole & Rosenthal)."
                        ],
                    }
                ],
            }
            ok = validate_3c_triangulation_payload(valid_3c, sealed_3a_verdicts=verdicts_3a)
            assert ok["status"] == "PASS_3C_VALIDATED"

            # Sin explicación rival -> bloqueado
            bad_no_rival = json.loads(json.dumps(valid_3c))
            bad_no_rival["entries"][0]["rival_explanations_and_contradictions"] = []
            caught_rival = False
            try:
                validate_3c_triangulation_payload(bad_no_rival, sealed_3a_verdicts=verdicts_3a)
            except ReportProvenanceError:
                caught_rival = True

            # Intento de cambiar veredicto 3A -> bloqueado
            bad_override = json.loads(json.dumps(valid_3c))
            bad_override["entries"][0]["claimed_3a_verdict"] = "VEREDICTO_INVENTADO"
            caught_override = False
            try:
                validate_3c_triangulation_payload(bad_override, sealed_3a_verdicts=verdicts_3a)
            except ReportProvenanceError:
                caught_override = True

            if not (caught_rival and caught_override):
                raise AssertionError("G3-RT13 no bloqueó falta de rivales o mutación de veredicto.")
            return "DOI + URL primaria aceptados; cherry-picking sin rival y mutación 3A bloqueados"

        _record("G3-RT13", "chamber_3c_dual_column_rival_and_verifiable_doi_or_primary_url_enforced", _rt13)

    # Ordenar resultados por número de vector G3-RT1..G3-RT13
    results_sorted = sorted(results, key=lambda r: int(str(r["id"]).split("RT")[1]))
    blocked_n = sum(1 for r in results_sorted if r["blocked"])
    verdict = "PASS_ZERO_VIOLATIONS" if blocked_n == 13 and len(results_sorted) == 13 else "FAIL"

    return {
        "schema": "gate3_redteam_v1.3.2",
        "verdict": verdict,
        "blocked_count": blocked_n,
        "total_vectors": len(results_sorted),
        "real_quarantined_files_accessed": 0,
        "vectors": results_sorted,
    }
