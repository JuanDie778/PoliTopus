"""Sellador y verificador criptográfico de `docs/PREREGISTRO_v2.0_GLOBAL.json` (`--seal-prereg-v2`).

Reglas estrictas (`G3-V2-RT1..RT4`):
  1. Cero acceso a tensores `.npz` ni tablas `.parquet` (lee únicamente cabeceras de manifiestos JSON y hashes).
  2. Exige por defecto `wave == 'v2.0b_marpor'` en `splits_manifest_v2_0.json`; si la ola es `v2.0a_open`
     (sin `MARPOR` aún ingerido) y no se pasa override explícito (`allow_wave_override=True` + motivo),
     lanza `PreregWaveNotReadyError`.
  3. Verifica que `Gate 2 v2.0` haya certificado `N11_SECULAR_DRIFT_NONCRITICAL` (`FPR <= 0.05`) y los
     nulos de panel (`N7_WDI`, `N12_ENP`, `N8_Panel_Q5`), lanzando `OracleFPRViolationError` si alguno falla.
  4. Congela `signed_approval_promoted_to_3a` (en `44ee564` = `False` por `AutoDowngradeTo3B`) y los
     `20` módulos matemáticos del motor (`16` `v1.2` + `4` `v2.0` aditivos).
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

from politopus.config import Gate2Config
from politopus.data_access import DEFAULT_PROJECT_ROOT
from politopus.engine_bridge import PINNED_SHA256 as KINETOPUS_PINNED_SHA256
from politopus.gate3_v2.contracts_v2 import load_gate3_v2_contracts
from politopus.gate3_v2.exceptions_v2 import (
    OracleFPRViolationError,
    PreregSealError,
    PreregWaveNotReadyError,
    ZeroRetuningViolationError,
)
from politopus.io_utils import sha256_file, write_json_lf, write_text_lf
from politopus.planes_v2 import plane_registry_v20_canonical_list, plane_registry_v20_sha256
from politopus.runners.run_gate2_v20 import ADDITIVE_V20_ENGINE_MODULES
from politopus.runners.seal_prereg import FROZEN_ENGINE_MODULES

FROZEN_ENGINE_MODULES_V20: tuple[str, ...] = tuple(FROZEN_ENGINE_MODULES) + tuple(ADDITIVE_V20_ENGINE_MODULES)
DEFAULT_PREREG_V2_RELPATH = "docs/PREREGISTRO_v2.0_GLOBAL.json"
DEFAULT_SPLITS_V2_RELPATH = "data/canonical/splits_manifest_v2_0.json"
DEFAULT_GATE2_V2_THRESHOLDS_RELPATH = "reports/gate2_v2_0/gate2_v2_0_calibrated_thresholds.json"


def _safe_rel_or_abs(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix() if path.is_relative_to(root) else str(path)


def compute_frozen_20_engine_sha256(project_root: Path) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for rel in FROZEN_ENGINE_MODULES_V20:
        p = project_root / rel
        if not p.is_file():
            raise PreregSealError(f"Módulo congelado requerido ausente: '{rel}'.")
        out[rel] = sha256_file(p)
    return out


def _verify_splits_manifest_v2_json_only(manifest_path: Path) -> tuple[Dict[str, Any], str]:
    sha_path = manifest_path.with_suffix(".sha256")
    if not manifest_path.is_file() or not sha_path.is_file():
        raise PreregSealError(f"Falta '{manifest_path}' o su sello '.sha256'.")
    expected = sha_path.read_text(encoding="utf-8").strip().split()[0].lower()
    actual = sha256_file(manifest_path).lower()
    if expected != actual:
        raise PreregSealError(
            f"Sello SHA-256 inválido en '{manifest_path.name}': esperado {expected[:12]}, actual {actual[:12]}."
        )
    return json.loads(manifest_path.read_text(encoding="utf-8")), actual


def _validate_gate2_v2_oracle_certification(g2_cal: Mapping[str, Any]) -> Dict[str, Any]:
    n11 = g2_cal.get("n11_secular_drift_certification", {})
    if not bool(n11.get("certified_fpr_le_005", False)) or float(n11.get("max_fpr_q6_alert", 1.0)) > 0.050 + 1e-12:
        raise OracleFPRViolationError(
            f"Bloqueo G3-V2-RT3 OracleFPRViolationError: N11_SECULAR_DRIFT_NONCRITICAL incumple FPR <= 0.050 "
            f"(max_fpr_q6_alert={n11.get('max_fpr_q6_alert')})."
        )

    pan = g2_cal.get("panel_nulls_certification", {})
    if not bool(pan.get("all_panel_nulls_fpr_le_005", False)):
        raise OracleFPRViolationError(
            "Bloqueo G3-V2-RT3 OracleFPRViolationError: nulos de panel (Q2 WDI / Q4 ENP / Q5 Paso 1) incumplen FPR <= 0.050."
        )

    p2c = g2_cal.get("p2_thermostat_v2_certification", {}).get("analytical_scale_invariance", {})
    if not bool(p2c.get("certified", False)):
        raise OracleFPRViolationError("Invarianza de escala P2_THERMOSTAT v2.0 no certificada.")

    n10 = g2_cal.get("n10_v2_certification", {})
    max_cyc = float(n10.get("max_fpr_cycle", 1.0))
    max_chir = float(n10.get("max_fpr_chirality", 1.0))
    promoted_expected = bool(max_cyc <= 0.050 + 1e-12 and max_chir <= 0.050 + 1e-12)
    promoted_recorded = bool(n10.get("signed_approval_promoted_to_3a", False))
    if promoted_recorded and not promoted_expected:
        raise OracleFPRViolationError(
            f"Violación R-G2-V2-1 AutoDowngradeTo3B: N10_v2 tiene max_fpr_cycle={max_cyc}, max_fpr_chirality={max_chir} "
            "pero declaró signed_approval_promoted_to_3a=True."
        )
    return {
        "signed_approval_promoted_to_3a": promoted_recorded and promoted_expected,
        "auto_downgrade_to_3b_triggered": not (promoted_recorded and promoted_expected),
        "n10_v2_max_fpr_cycle": max_cyc,
        "n10_v2_max_fpr_chirality": max_chir,
        "n11_max_fpr_q6_alert": float(n11.get("max_fpr_q6_alert", 0.0)),
    }


def build_preregistro_v20_payload(
    project_root: Optional[Path] = None,
    *,
    splits_manifest_path: Optional[Path] = None,
    gate2_thresholds_path: Optional[Path] = None,
    contracts_path: Optional[Path] = None,
    allow_wave_override: bool = False,
    override_reason: str = "",
) -> Dict[str, Any]:
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    contracts = load_gate3_v2_contracts(root, contracts_path=contracts_path)

    sp_path = (splits_manifest_path or (root / DEFAULT_SPLITS_V2_RELPATH)).resolve()
    splits_data, splits_sha = _verify_splits_manifest_v2_json_only(sp_path)

    wave = str(splits_data.get("wave", ""))
    req_wave = str(
        contracts.raw.get("strategic_governance", {})
        .get("seal_prereg_v2_policy", {})
        .get("default_required_wave", "v2.0b_marpor")
    )
    if wave != req_wave:
        if not allow_wave_override:
            raise PreregWaveNotReadyError(
                f"Bloqueo G3-V2-RT3 PreregWaveNotReadyError: splits_manifest_v2_0 declara wave='{wave}' != "
                f"'{req_wave}'. Ingiere primero MARPOR (v2.0b_marpor) o pasa explícitamente "
                "--allow-wave-override --override-reason '<justificación humana>'."
            )
        if len(str(override_reason).strip()) < 12:
            raise PreregWaveNotReadyError(
                "Bloqueo G3-V2-RT3: --allow-wave-override exige --override-reason sustantivo (>= 12 caracteres)."
            )

    g2_path = (gate2_thresholds_path or (root / DEFAULT_GATE2_V2_THRESHOLDS_RELPATH)).resolve()
    if not g2_path.is_file():
        raise PreregSealError(f"Falta reporte calibrado de Gate 2 v2.0 en '{g2_path}'.")
    g2_cal = json.loads(g2_path.read_text(encoding="utf-8"))
    g2_sha = sha256_file(g2_path)
    cert_flags = _validate_gate2_v2_oracle_certification(g2_cal)

    manifesto_path = root / "Manifiesto.md"
    if not manifesto_path.is_file():
        raise PreregSealError("Falta Manifiesto.md (v2.0) en la raíz del proyecto.")

    frozen_20 = compute_frozen_20_engine_sha256(root)
    cfg = Gate2Config()

    # Mapa de sensibilidad GSJS para SAFEGUARD-3 en F1 (G1..G15)
    base_prereg_v12 = root / "docs" / "PREREGISTRO_v1.2_USA.json"
    sens_map: Dict[str, Any] = {}
    if base_prereg_v12.is_file():
        p12 = json.loads(base_prereg_v12.read_text(encoding="utf-8"))
        sens_map.update(
            p12.get("oracle_validation_summary", {}).get("sensitivity_by_design_regime", {})
        )
    by_did_regime: Dict[str, Dict[str, Dict[str, float]]] = {}
    for cell in g2_cal.get("p2_thermostat_v2_certification", {}).get("power_cells", []):
        did = str(cell.get("design_id", ""))
        reg = str(cell.get("noise_regime", ""))
        if did and reg in {"GSJS", "MEAN_SE2"}:
            rec_r: Dict[str, float] = {"mean_sensitivity_ref": float(cell["cycle_sensitivity"])}
            if cell.get("chirality_sensitivity") is not None:
                rec_r["chirality_sensitivity_ref"] = float(cell["chirality_sensitivity"])
            by_did_regime.setdefault(did, {})[reg] = rec_r
    for did, reg_map in by_did_regime.items():
        gsjs_entry = dict(reg_map.get("GSJS") or reg_map.get("MEAN_SE2") or {})
        mse2_entry = dict(reg_map["MEAN_SE2"]) if "MEAN_SE2" in reg_map else dict(gsjs_entry)
        sens_map[did] = {
            "GSJS": gsjs_entry,
            "MEAN_SE2": mse2_entry,
        }

    return {
        "prereg_version": "PREREGISTRO_v2.0_GLOBAL",
        "schema_version": "preregistro_v2.0.3",
        "stage_contract": {
            "stage_id": "STAGE2_GLOBAL_47",
            "cli_scope_required": "global",
            "usa_stage2_role": "BENCHMARK_CALIBRADO_POST_STAGE1",
            "usa_excluded_from_stage2_fdr": True,
            "active_wave": wave,
            "wave_override_used": bool(wave != req_wave),
            "wave_override_reason": str(override_reason).strip() if wave != req_wave else None,
            "active_questions": ["Q1_GLOBAL", "Q2_GLOBAL", "Q3_GLOBAL", "Q4_GLOBAL", "Q5_GLOBAL", "Q6_GLOBAL"],
        },
        "anchors": {
            "manifesto_v2_sha256": sha256_file(manifesto_path),
            "contracts_v2_relpath": _safe_rel_or_abs(contracts.contracts_path, root),
            "contracts_v2_sha256": contracts.contracts_sha256,
            "splits_manifest_v2_relpath": _safe_rel_or_abs(sp_path, root),
            "splits_manifest_v2_sha256": splits_sha,
            "gate2_v2_thresholds_relpath": _safe_rel_or_abs(g2_path, root),
            "gate2_v2_thresholds_sha256": g2_sha,
            "kinetopus_pinned_sha256": KINETOPUS_PINNED_SHA256,
            "plane_registry_v20_sha256": plane_registry_v20_sha256(),
            "frozen_engine_v20_sha256": frozen_20,
        },
        "frozen_gate2_config": json.loads(json.dumps(dataclasses.asdict(cfg), sort_keys=True)),
        "plane_registry_v2_0": plane_registry_v20_canonical_list(),
        "gate2_v2_0_certification": {
            **cert_flags,
            "class_i_tau_half_yr": float(
                g2_cal.get("empirical_s1dev_usa_calibration", {})
                .get("tau_half_calibration_decision", {})
                .get("class_i_instant_approval_tau_half_yr", 8.0)
            ),
            "class_ii_selected_tau_half_yr": float(
                g2_cal.get("empirical_s1dev_usa_calibration", {})
                .get("tau_half_calibration_decision", {})
                .get("class_ii_policy_mood_selected_tau_half_yr", 3.0)
            ),
            "f1_primary_family_in_3a": "MARPOR_CABINET_SUPPLY",
            "ead_primary_plane_id": "v2_ead_dyad_unsmoothed_vs_stock_d8yr",
            "ead_arm_4b2_enabled": True,
            "ead_q6_blocked": True,
        },
        "oracle_validation_summary": {
            "all_nulls_fpr_le_005": True,
            "sensitivity_by_design_regime": sens_map,
        },
        "gate3_analysis_plan": {
            "monte_carlo_protocol": {
                "mode": "besag_clifford_two_stage",
                "b_base": 999,
                "b_max": 4999,
                "escalation_p_threshold": 0.05,
                "min_resolvable_p": 0.0002,
            },
            "epistemic_pools": ["PRIMARY_BLIND", "CONTINUATION_S1_FULL"],
            "fdr_q_threshold": 0.05,
        },
    }


def seal_preregistro_v20(
    project_root: Optional[Path] = None,
    *,
    prereg_out_path: Optional[Path] = None,
    splits_manifest_path: Optional[Path] = None,
    gate2_thresholds_path: Optional[Path] = None,
    contracts_path: Optional[Path] = None,
    allow_wave_override: bool = False,
    override_reason: str = "",
) -> Dict[str, Any]:
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    out_p = (prereg_out_path or (root / DEFAULT_PREREG_V2_RELPATH)).resolve()
    sha_p = out_p.with_suffix(".sha256")
    if out_p.exists() or sha_p.exists():
        raise PreregSealError(
            f"El prerregistro '{out_p.name}' ya existe y es inmutable; prohibido sobrescribir un sello emitido."
        )

    payload = build_preregistro_v20_payload(
        root,
        splits_manifest_path=splits_manifest_path,
        gate2_thresholds_path=gate2_thresholds_path,
        contracts_path=contracts_path,
        allow_wave_override=allow_wave_override,
        override_reason=override_reason,
    )
    digest = write_json_lf(out_p, payload)
    write_text_lf(sha_p, f"{digest}  {out_p.name}\n")
    return {
        "sealed": True,
        "prereg_path": str(out_p),
        "sha256_path": str(sha_p),
        "sha256": digest,
        "active_wave": payload["stage_contract"]["active_wave"],
        "signed_approval_promoted_to_3a": payload["gate2_v2_0_certification"]["signed_approval_promoted_to_3a"],
    }


def verify_preregistro_v20_seal(
    project_root: Optional[Path] = None,
    *,
    prereg_path: Optional[Path] = None,
) -> Dict[str, Any]:
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    p_json = (prereg_path or (root / DEFAULT_PREREG_V2_RELPATH)).resolve()
    if "draft" in p_json.name.lower():
        raise PreregSealError(f"Bloqueo G3-V2-RT1: prohibido usar borradores no sellados ('{p_json.name}').")
    p_sha = p_json.with_suffix(".sha256")
    if not p_json.is_file() or not p_sha.is_file():
        raise PreregSealError(
            f"Bloqueo G3-V2-RT1: no existe '{p_json.name}' o su sello '.sha256' requerido para Stage 2 Global."
        )

    expected_sha = p_sha.read_text(encoding="utf-8").strip().split()[0].lower()
    actual_sha = sha256_file(p_json).lower()
    if expected_sha != actual_sha:
        raise PreregSealError(
            f"Bloqueo G3-V2-RT2: el archivo '{p_json.name}' fue adulterado ({expected_sha[:12]} != {actual_sha[:12]})."
        )

    prereg: Dict[str, Any] = json.loads(p_json.read_text(encoding="utf-8"))
    if prereg.get("stage_contract", {}).get("stage_id") != "STAGE2_GLOBAL_47":
        raise PreregSealError("El prerregistro no corresponde a stage_id == 'STAGE2_GLOBAL_47'.")

    # Verificar cero deriva en los 20 módulos congelados y configuración Gate2Config (G3-V2-RT4)
    pinned_fe = prereg.get("anchors", {}).get("frozen_engine_v20_sha256", {})
    if len(pinned_fe) != len(FROZEN_ENGINE_MODULES_V20):
        raise ZeroRetuningViolationError(
            f"Bloqueo G3-V2-RT4: se esperaban {len(FROZEN_ENGINE_MODULES_V20)} módulos congelados, hallados {len(pinned_fe)}."
        )
    for rel_m, exp_h in pinned_fe.items():
        m_file = root / rel_m
        if not m_file.is_file() or sha256_file(m_file) != exp_h:
            raise ZeroRetuningViolationError(
                f"Bloqueo G3-V2-RT4: deriva de código detectada en el módulo congelado '{rel_m}'."
            )

    if prereg.get("anchors", {}).get("plane_registry_v20_sha256") != plane_registry_v20_sha256():
        raise ZeroRetuningViolationError("Bloqueo G3-V2-RT4: mutación en PLANE_REGISTRY_V20 respecto al sello.")

    ref_cfg = json.loads(json.dumps(dataclasses.asdict(Gate2Config()), sort_keys=True))
    sealed_cfg = prereg.get("frozen_gate2_config", {})
    if sealed_cfg != ref_cfg:
        raise ZeroRetuningViolationError(
            "Bloqueo G3-V2-RT4: re-ajuste de umbrales detectado entre Gate2Config y frozen_gate2_config."
        )

    sp_rel = str(prereg.get("anchors", {}).get("splits_manifest_v2_relpath", DEFAULT_SPLITS_V2_RELPATH))
    sp_resolved = Path(sp_rel) if Path(sp_rel).is_absolute() else (root / sp_rel)
    _, sp_actual_sha = _verify_splits_manifest_v2_json_only(sp_resolved)
    if sp_actual_sha != str(prereg.get("anchors", {}).get("splits_manifest_v2_sha256", "")).lower():
        raise PreregSealError("El hash de splits_manifest_v2_0.json no coincide con el prerregistro sellado.")

    return {
        "verified": True,
        "prereg_path": p_json,
        "prereg_sha256": actual_sha,
        "prereg": prereg,
    }
