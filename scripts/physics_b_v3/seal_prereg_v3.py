"""Sellador y verificador criptográfico de `docs/PREREGISTRO_v3.0_PHYSICS_B.json` + `.sha256`.

Reglas estrictas (`RT-V3-01`, `RT-V3-02`, `RT-V3-11`, `RT-V3-12`):
  - Cero importaciones de `pandas`, `pyarrow`, `etl` ni llamadas a `np.load` o `hash()`.
  - `0` accesos a archivos `.npz`, `.parquet` o `data/raw/` (`non_sandbox_files_opened_count == 0`).
  - Valida los `6` manifiestos Nivel 1 (`splits_manifest_v2_0.json` + `.sha256` y `wave == 'v2.0b_marpor'`),
    el artefacto de calibración `1,000`-MC (`n_mc >= 1000`, `alpha_cal == 0.020`, `max_null_fpr <= 0.035`,
    `min_pos_power >= 0.85`, `non_sandbox_files_opened_count == 0`) y la auditoría Nivel 1 `44p`.
  - Congela hashes `SHA-256` de los `9` módulos de código `v3.0`, `VIRGIN_44_ISO3`, `SANDBOX_4_EXCLUDED`,
    estratos constitucionales, `PB-1..PB-6`, y *kill-switches* (`KS-HOOKE`, `KS-MARKOV`, `KS-TOTAL`).
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, Mapping, Optional, Tuple

from scripts.physics_b_v3 import (
    AUTHORIZED_LEVEL1_MANIFESTS_V3,
    CANONICAL_ENDPOINTS_SPEC_V3,
    CONSTITUTIONAL_STRATA_V3,
    DEFAULT_ALPHA_CALIBRATED,
    DEFAULT_CALIBRATION_1000MC_RELPATH,
    DEFAULT_LEVEL1_AUDIT_RELPATH,
    DEFAULT_PREREG_V3_RELPATH,
    DEFAULT_PROJECT_ROOT_V3,
    FROZEN_V3_CODE_MODULES,
    KILL_SWITCHES_SPEC_V3,
    MASTER_SEED_V3,
    PREREG_VERSION_V3,
    SANDBOX_4_EXCLUDED,
    SANDBOX_4_EXCLUDED_SET,
    SCHEMA_VERSION_V3,
    SEMI_PRES_DUAL_EXEC_PARL_CAB_V3,
    STAGE_ID_V3,
    UNCONDITIONAL_ANTI_BLAIR_WINDOWS_V3,
    VIRGIN_44_ISO3,
    VIRGIN_44_SET,
    sha256_file_v3,
    write_sealed_json_v3,
)
from scripts.physics_b_v3.exceptions_v3 import (
    OracleV3FPRViolationError,
    PreregV3SealError,
    ZeroRetuningV3ViolationError,
)

FORBIDDEN_DATA_SUFFIXES_V3: Tuple[str, ...] = (".npz", ".parquet", ".csv", ".dta", ".xlsx", ".sav")

REQUIRED_NULL_ORACLE_ARMS_V3: Dict[str, Tuple[str, ...]] = {
    "N1_MARKOV_MEMORYLESS": (
        "H_B1a_base_wear",
        "H_B1b_hooke_theta2",
        "H_B2_weibull_hazard",
        "H_B3a_cost_of_ruling",
        "H_B3b_hooke_vote_loss",
        "H_B3_marginal_e4",
        "H_B4_cox_ph_accel",
        "H_B4_cox_ph_two_sided",
        "H_B4_weibull_fe_accel",
        "H_B4_era_wear_two_sided",
        "H_B4_era_vote_two_sided",
        "H_B4_era_hazard_two_sided",
    ),
    "N2_CONST_FRICTION_NO_HOOKE": (
        "H_B1b_hooke_theta2",
        "H_B2_weibull_hazard",
        "H_B3b_hooke_vote_loss",
        "H_B4_cox_ph_accel",
        "H_B4_cox_ph_two_sided",
        "H_B4_weibull_fe_accel",
        "H_B4_era_wear_two_sided",
        "H_B4_era_vote_two_sided",
        "H_B4_era_hazard_two_sided",
    ),
    "N3_HYBRID_EXOG_STEP": (
        "H_B1a_base_wear",
        "H_B1b_hooke_theta2",
        "H_B2_weibull_hazard",
        "H_B3a_cost_of_ruling",
        "H_B3b_hooke_vote_loss",
        "H_B3_marginal_e4",
        "H_B4_cox_ph_accel",
        "H_B4_cox_ph_two_sided",
        "H_B4_weibull_fe_accel",
        "H_B4_era_wear_two_sided",
        "H_B4_era_vote_two_sided",
        "H_B4_era_hazard_two_sided",
    ),
    "N4_SLUTSKY_DYAD": (
        "H_B1a_base_wear",
        "H_B1b_hooke_theta2",
        "H_B2_weibull_hazard",
        "H_B3a_cost_of_ruling",
        "H_B3b_hooke_vote_loss",
        "H_B3_marginal_e4",
        "H_B4_cox_ph_accel",
        "H_B4_cox_ph_two_sided",
        "H_B4_weibull_fe_accel",
        "H_B4_era_wear_two_sided",
        "H_B4_era_vote_two_sided",
        "H_B4_era_hazard_two_sided",
    ),
    "N5_CENSORING_SEPARATION_TRAP": (
        "H_B1a_base_wear",
        "H_B1b_hooke_theta2",
        "H_B2_weibull_hazard",
        "H_B3a_cost_of_ruling",
        "H_B3b_hooke_vote_loss",
        "H_B3_marginal_e4",
        "H_B4_cox_ph_accel",
        "H_B4_cox_ph_two_sided",
        "H_B4_weibull_fe_accel",
        "H_B4_era_wear_two_sided",
        "H_B4_era_vote_two_sided",
        "H_B4_era_hazard_two_sided",
    ),
}

REQUIRED_POSITIVE_ORACLE_ARMS_V3: Tuple[str, ...] = (
    "H_B1a_base_wear",
    "H_B1b_hooke_theta2",
    "H_B2_weibull_hazard",
    "H_B3a_cost_of_ruling",
    "H_B3b_hooke_vote_loss",
    "H_B4_cox_ph_accel",
    "H_B4_cox_ph_two_sided",
    "H_B4_weibull_fe_accel",
)

EXPECTED_FROZEN_PARAMETERS_V3: Dict[str, Any] = {
    "alpha_calibrated": float(DEFAULT_ALPHA_CALIBRATED),
    "b_ci_confirmatory_default": 199,
    "b_confirmatory_default": 999,
    "deadzone_rile": 2.0,
    "h_qtr_wear": 4,
    "m_primary_endpoints": 6,
    "master_seed_v3": int(MASTER_SEED_V3),
    "q_fdr": 0.05,
    "tanh_scale_rel": 12.0,
    "tau_half_yr": 4.0,
}

EXPECTED_FAIL_CLOSED_GUARDS_V3: Dict[str, bool] = {
    "h_b2_require_is_executive_contest_100pct_true": True,
    "h_b3_require_is_vote_change_diff_true": True,
    "fdr_require_canonical_6_endpoints": True,
    "secondary_exploratory_excluded_from_bh_fdr": True,
}

EXPECTED_BLINDNESS_ZERO_KEYS_V3: Tuple[str, ...] = (
    "non_sandbox_files_opened_count",
    "s2_oos_files_opened_count",
    "npz_files_opened_count",
    "parquet_files_opened_count",
    "raw_data_files_opened_count",
)


def parse_sha256_sidecar_v3(sha_path: Path, *, err_cls: type[Exception] = PreregV3SealError) -> str:
    """Parsea un archivo `.sha256` en modo *fail-closed* (rechaza vacío o no-SHA256 hex)."""
    try:
        tokens = sha_path.read_text(encoding="utf-8").strip().split()
    except OSError as exc:
        raise err_cls(f"No se pudo leer el sello SHA-256 '{sha_path.name}': {exc}") from exc
    if not tokens:
        raise err_cls(f"Sello SHA-256 vacío o corrupto en '{sha_path.name}'.")
    digest = tokens[0].lower()
    if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise err_cls(f"Sello SHA-256 malformado en '{sha_path.name}': '{digest[:16]}'.")
    return digest


def _strict_nonbool_int(val: Any, *, field_name: str, err_cls: type[Exception]) -> int:
    if isinstance(val, bool) or val is None:
        raise err_cls(f"Campo entero obligatorio '{field_name}' inválido (recibido {val!r}).")
    if isinstance(val, float):
        if not math.isfinite(val) or not val.is_integer():
            raise err_cls(f"Campo entero obligatorio '{field_name}' inválido (recibido {val!r}).")
        return int(val)
    try:
        return int(val)
    except (TypeError, ValueError) as exc:
        raise err_cls(f"Campo entero obligatorio '{field_name}' no parseable: {val!r}.") from exc


def _strict_nonbool_float(val: Any, *, field_name: str, err_cls: type[Exception]) -> float:
    if isinstance(val, bool) or val is None:
        raise err_cls(f"Campo numérico obligatorio '{field_name}' inválido (recibido {val!r}).")
    try:
        fv = float(val)
    except (TypeError, ValueError) as exc:
        raise err_cls(f"Campo numérico obligatorio '{field_name}' no parseable: {val!r}.") from exc
    if not math.isfinite(fv):
        raise err_cls(f"Campo numérico obligatorio '{field_name}' no finito: {val!r}.")
    return fv


def _rel_or_basename(path: Path, root: Path) -> str:
    resolved = path.resolve()
    root_res = root.resolve()
    if resolved.is_relative_to(root_res):
        return resolved.relative_to(root_res).as_posix()
    return resolved.name


def _assert_json_only_path(path: Path) -> None:
    low = path.as_posix().lower()
    if low.endswith(FORBIDDEN_DATA_SUFFIXES_V3) or "data/raw/" in low:
        raise PreregV3SealError(
            f"Violación de ceguera en sellado v3.0: ruta sustantiva prohibida '{path.name}'."
        )
    if not low.endswith(".json"):
        raise PreregV3SealError(f"El sellador v3.0 solo puede leer manifiestos JSON; recibido '{path.name}'.")


def compute_frozen_v3_code_sha256(code_root: Path) -> Dict[str, str]:
    """Calcula los hashes `SHA-256` de los `9` módulos congelados de Física B `v3.0`."""
    root = code_root.resolve()
    hashes: Dict[str, str] = {}
    for rel in sorted(FROZEN_V3_CODE_MODULES):
        fpath = (root / rel).resolve()
        if not fpath.is_file():
            raise PreregV3SealError(f"Módulo v3.0 requerido ausente para congelamiento: '{rel}'.")
        hashes[rel] = sha256_file_v3(fpath)
    return hashes


def verify_level1_manifests_v3(
    project_root: Path,
    *,
    manifest_overrides: Optional[Mapping[str, Path]] = None,
) -> Dict[str, Any]:
    """Valida los `6` manifiestos Nivel 1 sin abrir ningún `.npz`, `.parquet` ni `data/raw/`."""
    root = project_root.resolve()
    overrides = dict(manifest_overrides or {})
    manifest_hashes: Dict[str, str] = {}
    splits_wave = ""

    for rel in AUTHORIZED_LEVEL1_MANIFESTS_V3:
        mpath = overrides.get(rel, root / rel).resolve()
        _assert_json_only_path(mpath)
        if not mpath.is_file():
            raise PreregV3SealError(f"Manifiesto Nivel 1 requerido ausente: '{rel}'.")

        actual_sha = sha256_file_v3(mpath).lower()
        sha_sidecar = mpath.with_suffix(".sha256")
        if rel == "data/canonical/splits_manifest_v2_0.json":
            if not sha_sidecar.is_file():
                raise PreregV3SealError(
                    "Falta el sello criptográfico 'data/canonical/splits_manifest_v2_0.sha256'."
                )
        if sha_sidecar.is_file():
            expected_sha = parse_sha256_sidecar_v3(sha_sidecar, err_cls=PreregV3SealError)
            if expected_sha != actual_sha:
                raise PreregV3SealError(
                    f"Sello SHA-256 inválido en manifiesto Nivel 1 '{rel}' "
                    f"({expected_sha[:12]} != {actual_sha[:12]})."
                )

        try:
            data = json.loads(mpath.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise PreregV3SealError(f"Manifiesto Nivel 1 corrupto '{rel}': {exc}") from exc

        if not isinstance(data, dict):
            raise PreregV3SealError(f"Manifiesto Nivel 1 '{rel}' no es un objeto JSON válido.")

        if rel == "data/canonical/splits_manifest_v2_0.json":
            splits_wave = str(data.get("wave", ""))
            if splits_wave != "v2.0b_marpor":
                raise PreregV3SealError(
                    f"splits_manifest_v2_0.json declara wave='{splits_wave}', se exige 'v2.0b_marpor'."
                )

        manifest_hashes[rel] = actual_sha

    return {
        "manifests_verified_count": len(manifest_hashes),
        "level1_manifests_sha256": {k: manifest_hashes[k] for k in sorted(manifest_hashes.keys())},
        "active_wave": splits_wave,
    }


def validate_calibration_1000mc_v3(cal_data: Mapping[str, Any]) -> Dict[str, Any]:
    """Certifica el artefacto de calibración `1,000`-MC en modo *fail-closed* (`OracleV3FPRViolationError`)."""
    ba = cal_data.get("blindness_attestation")
    if not isinstance(ba, Mapping):
        raise OracleV3FPRViolationError("Falta 'blindness_attestation' en el artefacto de calibración 1,000-MC.")
    ns_cnt = _strict_nonbool_int(
        ba.get("non_sandbox_files_opened_count"),
        field_name="blindness_attestation.non_sandbox_files_opened_count",
        err_cls=OracleV3FPRViolationError,
    )
    if ns_cnt != 0:
        raise OracleV3FPRViolationError(
            f"Violación de ceguera en calibración: non_sandbox_files_opened_count={ns_cnt}."
        )
    s2_cnt = _strict_nonbool_int(
        ba.get("s2_oos_files_opened_count"),
        field_name="blindness_attestation.s2_oos_files_opened_count",
        err_cls=OracleV3FPRViolationError,
    )
    if s2_cnt != 0:
        raise OracleV3FPRViolationError(
            f"Violación de ceguera en calibración: s2_oos_files_opened_count={s2_cnt}."
        )
    if ba.get("synthetic_oracles_only") is not True:
        raise OracleV3FPRViolationError("La calibración 1,000-MC debe declarar synthetic_oracles_only=True.")

    cfg = cal_data.get("config")
    if not isinstance(cfg, Mapping):
        raise OracleV3FPRViolationError("Falta 'config' en el artefacto de calibración 1,000-MC.")
    n_mc = _strict_nonbool_int(
        cfg.get("n_mc_per_oracle"),
        field_name="config.n_mc_per_oracle",
        err_cls=OracleV3FPRViolationError,
    )
    if n_mc < 1000:
        raise OracleV3FPRViolationError(f"Calibración insuficiente: n_mc_per_oracle={n_mc} < 1000.")
    alpha_cal = _strict_nonbool_float(
        cfg.get("alpha_calibrated"),
        field_name="config.alpha_calibrated",
        err_cls=OracleV3FPRViolationError,
    )
    if abs(alpha_cal - float(DEFAULT_ALPHA_CALIBRATED)) > 1e-9:
        raise OracleV3FPRViolationError(
            f"Nivel calibrado inválido: alpha_calibrated={alpha_cal} != {DEFAULT_ALPHA_CALIBRATED}."
        )

    cert = cal_data.get("certification")
    if not isinstance(cert, Mapping):
        raise OracleV3FPRViolationError("Falta 'certification' en el artefacto de calibración 1,000-MC.")
    if cert.get("overall_gate_passed") is not True:
        raise OracleV3FPRViolationError("La calibración declara overall_gate_passed != True.")
    if cert.get("all_nulls_fpr_le_005") is not True or cert.get("all_nulls_fpr_le_0035_safety_margin") is not True:
        raise OracleV3FPRViolationError("La calibración incumple el margen de seguridad FPR <= 0.035.")
    if cert.get("all_positives_power_ge_085") is not True:
        raise OracleV3FPRViolationError("La calibración incumple el mínimo de potencia >= 0.85.")

    recorded_max_fpr = _strict_nonbool_float(
        cert.get("max_null_fpr_observed"),
        field_name="certification.max_null_fpr_observed",
        err_cls=OracleV3FPRViolationError,
    )
    recorded_min_pow = _strict_nonbool_float(
        cert.get("min_positive_power_observed"),
        field_name="certification.min_positive_power_observed",
        err_cls=OracleV3FPRViolationError,
    )
    if recorded_max_fpr < 0.0 or recorded_max_fpr > 0.035 + 1e-12:
        raise OracleV3FPRViolationError(
            f"Bloqueo RT-V3-11: max_null_fpr_observed={recorded_max_fpr:.4f} fuera de [0, 0.035]."
        )
    if recorded_min_pow < 0.85 - 1e-12 or recorded_min_pow > 1.0 + 1e-12:
        raise OracleV3FPRViolationError(
            f"Bloqueo RT-V3-11: min_positive_power_observed={recorded_min_pow:.4f} fuera de [0.85, 1.0]."
        )

    # Re-verificación independiente celda por celda sobre cal_data["oracles"] (inmune a resumen manipulado)
    oracles = cal_data.get("oracles")
    if not isinstance(oracles, Mapping):
        raise OracleV3FPRViolationError("Falta diccionario 'oracles' en la calibración 1,000-MC.")

    recomputed_max_fpr = 0.0
    for oid, arms in REQUIRED_NULL_ORACLE_ARMS_V3.items():
        orec = oracles.get(oid)
        if not isinstance(orec, Mapping):
            raise OracleV3FPRViolationError(f"Oráculo nulo obligatorio ausente en calibración: '{oid}'.")
        o_nmc = _strict_nonbool_int(
            orec.get("n_mc"), field_name=f"oracles.{oid}.n_mc", err_cls=OracleV3FPRViolationError
        )
        if o_nmc < 1000:
            raise OracleV3FPRViolationError(f"Oráculo '{oid}' tiene n_mc={o_nmc} < 1000.")
        rates = orec.get("rates")
        if not isinstance(rates, Mapping):
            raise OracleV3FPRViolationError(f"Oráculo '{oid}' sin bloque 'rates'.")
        for arm in arms:
            cell = rates.get(arm)
            if not isinstance(cell, Mapping):
                raise OracleV3FPRViolationError(f"Celda nula ausente en calibración: '{oid}.{arm}'.")
            rate_val = _strict_nonbool_float(
                cell.get("rate"), field_name=f"oracles.{oid}.rates.{arm}.rate", err_cls=OracleV3FPRViolationError
            )
            if rate_val < 0.0 or rate_val > 0.035 + 1e-12:
                raise OracleV3FPRViolationError(
                    f"Bloqueo RT-V3-11: celda nula '{oid}.{arm}' tiene FPR={rate_val:.4f} fuera de [0, 0.035]."
                )
            recomputed_max_fpr = max(recomputed_max_fpr, rate_val)

    pos = oracles.get("P1_PHYSICS_B_MODERATE")
    if not isinstance(pos, Mapping):
        raise OracleV3FPRViolationError("Oráculo positivo obligatorio 'P1_PHYSICS_B_MODERATE' ausente.")
    p_nmc = _strict_nonbool_int(
        pos.get("n_mc"), field_name="oracles.P1_PHYSICS_B_MODERATE.n_mc", err_cls=OracleV3FPRViolationError
    )
    if p_nmc < 1000:
        raise OracleV3FPRViolationError(f"Oráculo positivo tiene n_mc={p_nmc} < 1000.")
    pos_rates = pos.get("rates")
    if not isinstance(pos_rates, Mapping):
        raise OracleV3FPRViolationError("Oráculo positivo sin bloque 'rates'.")
    recomputed_min_pow = 1.0
    for arm in REQUIRED_POSITIVE_ORACLE_ARMS_V3:
        cell = pos_rates.get(arm)
        if not isinstance(cell, Mapping):
            raise OracleV3FPRViolationError(f"Celda positiva ausente en calibración: 'P1.{arm}'.")
        pval = _strict_nonbool_float(
            cell.get("rate"),
            field_name=f"oracles.P1_PHYSICS_B_MODERATE.rates.{arm}.rate",
            err_cls=OracleV3FPRViolationError,
        )
        if pval < 0.85 - 1e-12 or pval > 1.0 + 1e-12:
            raise OracleV3FPRViolationError(
                f"Bloqueo RT-V3-11: brazo positivo 'P1.{arm}' tiene Power={pval:.4f} fuera de [0.85, 1.0]."
            )
        recomputed_min_pow = min(recomputed_min_pow, pval)

    return {
        "n_mc_per_oracle": n_mc,
        "alpha_calibrated": alpha_cal,
        "max_null_fpr_observed": round(max(recorded_max_fpr, recomputed_max_fpr), 4),
        "min_positive_power_observed": round(min(recorded_min_pow, recomputed_min_pow), 4),
        "non_sandbox_files_opened_count": 0,
        "s2_oos_files_opened_count": 0,
        "overall_gate_passed": True,
    }


def _validate_level1_audit_json(audit_path: Path) -> str:
    _assert_json_only_path(audit_path)
    if not audit_path.is_file():
        raise PreregV3SealError(f"Falta auditoría Nivel 1 44p en '{audit_path.name}'.")
    try:
        data = json.loads(audit_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PreregV3SealError(f"Auditoría Nivel 1 44p corrupta '{audit_path.name}': {exc}") from exc
    if not isinstance(data, Mapping):
        raise PreregV3SealError(f"Auditoría Nivel 1 44p '{audit_path.name}' no es objeto JSON.")
    ba = data.get("blindness_attestation", {})
    if not isinstance(ba, Mapping):
        raise PreregV3SealError("Falta 'blindness_attestation' en la auditoría Nivel 1 44p.")
    ns_c = _strict_nonbool_int(
        ba.get("non_sandbox_files_opened_count"),
        field_name="level1.blindness_attestation.non_sandbox_files_opened_count",
        err_cls=PreregV3SealError,
    )
    s2_c = _strict_nonbool_int(
        ba.get("s2_oos_files_opened_count"),
        field_name="level1.blindness_attestation.s2_oos_files_opened_count",
        err_cls=PreregV3SealError,
    )
    if ns_c != 0 or s2_c != 0:
        raise PreregV3SealError("La auditoría Nivel 1 44p no certifica ceguera absoluta (count != 0).")
    up = data.get("universe_partition", {})
    if not isinstance(up, Mapping):
        raise PreregV3SealError("Falta 'universe_partition' en la auditoría Nivel 1 44p.")
    v44_cnt = _strict_nonbool_int(
        up.get("virgin_44_count"),
        field_name="level1.universe_partition.virgin_44_count",
        err_cls=PreregV3SealError,
    )
    if v44_cnt != 44 or set(up.get("virgin_44_iso3", [])) != VIRGIN_44_SET:
        raise PreregV3SealError("Descalce de partición VIRGIN_44_ISO3 en la auditoría Nivel 1 44p.")
    return sha256_file_v3(audit_path).lower()


def build_preregistro_v30_payload(
    project_root: Optional[Path] = None,
    *,
    code_root: Optional[Path] = None,
    calibration_path: Optional[Path] = None,
    level1_audit_path: Optional[Path] = None,
    manifest_overrides: Optional[Mapping[str, Path]] = None,
) -> Dict[str, Any]:
    """Construye el JSON determinista de `PREREGISTRO_v3.0_PHYSICS_B.json` (`0` datos sustantivos abiertos)."""
    root = (project_root or DEFAULT_PROJECT_ROOT_V3).resolve()
    c_root = (code_root or root).resolve()

    if len(VIRGIN_44_ISO3) != 44 or not VIRGIN_44_SET.isdisjoint(SANDBOX_4_EXCLUDED_SET):
        raise PreregV3SealError("Partición constitucional VIRGIN_44_ISO3 / SANDBOX_4_EXCLUDED inválida.")

    l1_info = verify_level1_manifests_v3(root, manifest_overrides=manifest_overrides)

    cal_p = (calibration_path or (root / DEFAULT_CALIBRATION_1000MC_RELPATH)).resolve()
    _assert_json_only_path(cal_p)
    if not cal_p.is_file():
        raise PreregV3SealError(f"Falta artefacto de calibración 1,000-MC en '{cal_p.name}'.")
    cal_data = json.loads(cal_p.read_text(encoding="utf-8"))
    cal_sha = sha256_file_v3(cal_p).lower()
    cal_cert = validate_calibration_1000mc_v3(cal_data)

    l1_audit_p = (level1_audit_path or (root / DEFAULT_LEVEL1_AUDIT_RELPATH)).resolve()
    l1_audit_sha = _validate_level1_audit_json(l1_audit_p)

    frozen_code_hashes = compute_frozen_v3_code_sha256(c_root)

    return {
        "prereg_version": PREREG_VERSION_V3,
        "schema_version": SCHEMA_VERSION_V3,
        "blindness_attestation": {
            "non_sandbox_files_opened_count": 0,
            "s2_oos_files_opened_count": 0,
            "npz_files_opened_count": 0,
            "parquet_files_opened_count": 0,
            "raw_data_files_opened_count": 0,
        },
        "stage_contract": {
            "stage_id": STAGE_ID_V3,
            "active_wave": l1_info["active_wave"],
            "virgin_44_count": len(VIRGIN_44_ISO3),
            "virgin_44_iso3": list(VIRGIN_44_ISO3),
            "sandbox_4_excluded": list(SANDBOX_4_EXCLUDED),
            "constitutional_strata": {
                k: list(CONSTITUTIONAL_STRATA_V3[k]) for k in sorted(CONSTITUTIONAL_STRATA_V3.keys())
            },
            "semi_pres_dual_exec_parl_cab": list(SEMI_PRES_DUAL_EXEC_PARL_CAB_V3),
            "h_b4_verdict_mode": "DICHOTOMOUS_GLOBAL_BILATERAL_PB6",
            "s_times_raw_net_banned": True,
            "parlgov_static_ideology_banned": True,
            "unconditional_anti_blair_windows": list(UNCONDITIONAL_ANTI_BLAIR_WINDOWS_V3),
            "fail_closed_guards": {
                "h_b2_require_is_executive_contest_100pct_true": True,
                "h_b3_require_is_vote_change_diff_true": True,
                "fdr_require_canonical_6_endpoints": True,
                "secondary_exploratory_excluded_from_bh_fdr": True,
            },
        },
        "frozen_parameters": dict(EXPECTED_FROZEN_PARAMETERS_V3),
        "primary_endpoints_pb1_to_pb6": [dict(ep) for ep in CANONICAL_ENDPOINTS_SPEC_V3],
        "kill_switches": {k: KILL_SWITCHES_SPEC_V3[k] for k in sorted(KILL_SWITCHES_SPEC_V3.keys())},
        "calibration_certification": cal_cert,
        "anchors": {
            "level1_manifests_sha256": l1_info["level1_manifests_sha256"],
            "level1_readiness_44_virgin_relpath": _rel_or_basename(l1_audit_p, root),
            "level1_readiness_44_virgin_sha256": l1_audit_sha,
            "calibration_1000mc_relpath": _rel_or_basename(cal_p, root),
            "calibration_1000mc_sha256": cal_sha,
            "frozen_v3_code_sha256": frozen_code_hashes,
        },
    }


def seal_preregistro_v30(
    project_root: Optional[Path] = None,
    *,
    prereg_out_path: Optional[Path] = None,
    code_root: Optional[Path] = None,
    calibration_path: Optional[Path] = None,
    level1_audit_path: Optional[Path] = None,
    manifest_overrides: Optional[Mapping[str, Path]] = None,
    confirm_human_seal: bool = False,
) -> Dict[str, Any]:
    """Emite y sella `docs/PREREGISTRO_v3.0_PHYSICS_B.json` + `.sha256` (`confirm_human_seal=True` obligatorio)."""
    if not bool(confirm_human_seal):
        raise PreregV3SealError(
            "Bloqueo RT-V3-01: emitir el sello v3.0 requiere autorización humana explícita (--confirm-human-seal)."
        )

    root = (project_root or DEFAULT_PROJECT_ROOT_V3).resolve()
    out_p = (prereg_out_path or (root / DEFAULT_PREREG_V3_RELPATH)).resolve()
    if "draft" in out_p.name.lower():
        raise PreregV3SealError(
            f"Prohibido emitir sello con nombre de borrador ('{out_p.name}')."
        )
    sha_p = out_p.with_suffix(".sha256")
    if out_p.exists() or sha_p.exists():
        raise PreregV3SealError(
            f"El prerregistro '{out_p.name}' ya existe y es inmutable; prohibido sobrescribir un sello emitido."
        )

    payload = build_preregistro_v30_payload(
        root,
        code_root=code_root,
        calibration_path=calibration_path,
        level1_audit_path=level1_audit_path,
        manifest_overrides=manifest_overrides,
    )
    digest = write_sealed_json_v3(out_p, payload)
    return {
        "sealed": True,
        "schema_version": SCHEMA_VERSION_V3,
        "prereg_filename": out_p.name,
        "prereg_relpath": _rel_or_basename(out_p, root),
        "sha256_filename": sha_p.name,
        "sha256": digest,
        "active_wave": payload["stage_contract"]["active_wave"],
        "frozen_code_modules_count": len(payload["anchors"]["frozen_v3_code_sha256"]),
        "non_sandbox_files_opened_count": 0,
        "s2_oos_files_opened_count": 0,
    }


def verify_preregistro_v30_seal(
    project_root: Optional[Path] = None,
    *,
    prereg_path: Optional[Path] = None,
    code_root: Optional[Path] = None,
    calibration_path: Optional[Path] = None,
    level1_audit_path: Optional[Path] = None,
    manifest_overrides: Optional[Mapping[str, Path]] = None,
) -> Dict[str, Any]:
    """Verifica sello `SHA-256`, cero deriva de código (`RT-V3-02`), calibración, auditoría 44p y manifiestos Nivel 1."""
    root = (project_root or DEFAULT_PROJECT_ROOT_V3).resolve()
    c_root = (code_root or root).resolve()
    p_json = (prereg_path or (root / DEFAULT_PREREG_V3_RELPATH)).resolve()

    if "draft" in p_json.name.lower():
        raise PreregV3SealError(
            f"Bloqueo RT-V3-01: prohibido usar borradores no sellados ('{p_json.name}')."
        )
    p_sha = p_json.with_suffix(".sha256")
    if not p_json.is_file() or not p_sha.is_file():
        raise PreregV3SealError(
            f"Bloqueo RT-V3-01: falta '{p_json.name}' o su sello '.sha256' requerido para Physics B v3.0."
        )

    expected_sha = parse_sha256_sidecar_v3(p_sha, err_cls=PreregV3SealError)
    actual_sha = sha256_file_v3(p_json).lower()
    if expected_sha != actual_sha:
        raise PreregV3SealError(
            f"Bloqueo RT-V3-02: el sello '{p_json.name}' fue adulterado ({expected_sha[:12]} != {actual_sha[:12]})."
        )

    try:
        prereg_raw = json.loads(p_json.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PreregV3SealError(f"JSON inválido en '{p_json.name}': {exc}") from exc
    if not isinstance(prereg_raw, dict):
        raise PreregV3SealError(f"El sello '{p_json.name}' debe ser un objeto JSON.")
    prereg: Dict[str, Any] = prereg_raw

    if prereg.get("prereg_version") != PREREG_VERSION_V3:
        raise PreregV3SealError(f"prereg_version inválido: {prereg.get('prereg_version')!r}.")
    if prereg.get("schema_version") != SCHEMA_VERSION_V3:
        raise PreregV3SealError(f"schema_version inválido: {prereg.get('schema_version')!r}.")

    # Verificar atestación estricta de ceguera pre-sello (todos los contadores exactamente int 0)
    ba = prereg.get("blindness_attestation")
    if not isinstance(ba, Mapping):
        raise PreregV3SealError("Falta bloque 'blindness_attestation' en el prerregistro sellado.")
    for b_key in EXPECTED_BLINDNESS_ZERO_KEYS_V3:
        b_cnt = _strict_nonbool_int(
            ba.get(b_key),
            field_name=f"blindness_attestation.{b_key}",
            err_cls=PreregV3SealError,
        )
        if b_cnt != 0:
            raise PreregV3SealError(
                f"Violación de ceguera en prerregistro sellado: {b_key}={b_cnt} != 0."
            )

    sc = prereg.get("stage_contract")
    if not isinstance(sc, Mapping):
        raise PreregV3SealError("Falta bloque 'stage_contract' en el prerregistro sellado.")
    if sc.get("stage_id") != STAGE_ID_V3:
        raise PreregV3SealError(f"stage_id inválido: {sc.get('stage_id')!r}.")
    if sc.get("active_wave") != "v2.0b_marpor":
        raise ZeroRetuningV3ViolationError(f"active_wave inválido en sello: {sc.get('active_wave')!r}.")
    if _strict_nonbool_int(sc.get("virgin_44_count"), field_name="stage_contract.virgin_44_count", err_cls=ZeroRetuningV3ViolationError) != 44:
        raise ZeroRetuningV3ViolationError("Mutación en virgin_44_count dentro del sello.")
    if set(sc.get("virgin_44_iso3", [])) != VIRGIN_44_SET or len(sc.get("virgin_44_iso3", [])) != 44:
        raise ZeroRetuningV3ViolationError("Mutación detectada en VIRGIN_44_ISO3 respecto al contrato v3.0.")
    if set(sc.get("sandbox_4_excluded", [])) != SANDBOX_4_EXCLUDED_SET:
        raise ZeroRetuningV3ViolationError("Mutación detectada en SANDBOX_4_EXCLUDED respecto al contrato v3.0.")
    expected_strata = {k: list(CONSTITUTIONAL_STRATA_V3[k]) for k in sorted(CONSTITUTIONAL_STRATA_V3.keys())}
    if sc.get("constitutional_strata") != expected_strata:
        raise ZeroRetuningV3ViolationError("Mutación detectada en constitutional_strata dentro del sello.")
    if list(sc.get("semi_pres_dual_exec_parl_cab", [])) != list(SEMI_PRES_DUAL_EXEC_PARL_CAB_V3):
        raise ZeroRetuningV3ViolationError("Mutación detectada en semi_pres_dual_exec_parl_cab dentro del sello.")
    if sc.get("h_b4_verdict_mode") != "DICHOTOMOUS_GLOBAL_BILATERAL_PB6":
        raise ZeroRetuningV3ViolationError("Mutación detectada en h_b4_verdict_mode (se exige dicotómica PB-6).")
    if sc.get("s_times_raw_net_banned") is not True or sc.get("parlgov_static_ideology_banned") is not True:
        raise ZeroRetuningV3ViolationError("Prohibiciones constitucionales v3.0 alteradas dentro del sello.")
    if list(sc.get("unconditional_anti_blair_windows", [])) != list(UNCONDITIONAL_ANTI_BLAIR_WINDOWS_V3):
        raise ZeroRetuningV3ViolationError("Mutación en unconditional_anti_blair_windows dentro del sello.")
    if dict(sc.get("fail_closed_guards", {})) != EXPECTED_FAIL_CLOSED_GUARDS_V3:
        raise ZeroRetuningV3ViolationError("Mutación en fail_closed_guards dentro del sello.")

    fp = prereg.get("frozen_parameters")
    if not isinstance(fp, Mapping) or dict(fp) != EXPECTED_FROZEN_PARAMETERS_V3:
        raise ZeroRetuningV3ViolationError(
            f"Bloqueo RT-V3-02: deriva en frozen_parameters ({fp} != {EXPECTED_FROZEN_PARAMETERS_V3})."
        )

    ep_list = prereg.get("primary_endpoints_pb1_to_pb6")
    if not isinstance(ep_list, list):
        raise ZeroRetuningV3ViolationError("Falta lista 'primary_endpoints_pb1_to_pb6' dentro del sello.")
    ep_ids = [str(e.get("id", "")) for e in ep_list if isinstance(e, Mapping)]
    if len(ep_ids) != 6 or set(ep_ids) != {"PB-1", "PB-2", "PB-3", "PB-4", "PB-5", "PB-6"}:
        raise ZeroRetuningV3ViolationError("Mutación en el conjunto canónico PB-1..PB-6 dentro del sello.")

    ks_map = prereg.get("kill_switches")
    if not isinstance(ks_map, Mapping) or set(ks_map.keys()) != set(KILL_SWITCHES_SPEC_V3.keys()):
        raise ZeroRetuningV3ViolationError("Mutación en el conjunto de kill_switches (KS-HOOKE/KS-MARKOV/KS-TOTAL).")

    # Verificación estricta de cero deriva de código (>= 1 byte en cualquiera de los 9 módulos v3.0)
    anchors = prereg.get("anchors")
    if not isinstance(anchors, Mapping):
        raise PreregV3SealError("Falta bloque 'anchors' en el prerregistro sellado.")
    pinned_code = anchors.get("frozen_v3_code_sha256", {})
    if not isinstance(pinned_code, Mapping) or set(pinned_code.keys()) != set(FROZEN_V3_CODE_MODULES):
        raise ZeroRetuningV3ViolationError(
            "Bloqueo RT-V3-02: el conjunto de módulos congelados no coincide con FROZEN_V3_CODE_MODULES."
        )
    current_code = compute_frozen_v3_code_sha256(c_root)
    for rel_m in sorted(FROZEN_V3_CODE_MODULES):
        if str(pinned_code[rel_m]).lower() != str(current_code[rel_m]).lower():
            raise ZeroRetuningV3ViolationError(
                f"Bloqueo RT-V3-02: deriva de código detectada en el módulo congelado '{rel_m}'."
            )

    # Verificar los 6 manifiestos Nivel 1 contra sus hashes sellados
    l1_now = verify_level1_manifests_v3(root, manifest_overrides=manifest_overrides)
    pinned_l1 = anchors.get("level1_manifests_sha256", {})
    if not isinstance(pinned_l1, Mapping) or set(pinned_l1.keys()) != set(AUTHORIZED_LEVEL1_MANIFESTS_V3):
        raise PreregV3SealError("Faltan hashes de manifiestos Nivel 1 en el prerregistro sellado.")
    for rel_l1 in AUTHORIZED_LEVEL1_MANIFESTS_V3:
        if str(pinned_l1[rel_l1]).lower() != str(l1_now["level1_manifests_sha256"][rel_l1]).lower():
            raise PreregV3SealError(
                f"Deriva detectada en el manifiesto Nivel 1 '{rel_l1}' respecto al prerregistro sellado."
            )

    # Verificar la auditoría Nivel 1 44p contra su hash sellado y re-validar ceguera/partición
    l1_audit_rel = str(anchors.get("level1_readiness_44_virgin_relpath", DEFAULT_LEVEL1_AUDIT_RELPATH))
    if level1_audit_path is not None:
        l1_audit_p = level1_audit_path.resolve()
    else:
        l1_audit_p = (root / l1_audit_rel).resolve()
        if not l1_audit_p.is_relative_to(root):
            raise PreregV3SealError(
                f"Ruta de auditoría Nivel 1 fuera de la raíz del proyecto: '{l1_audit_rel}'."
            )
    l1_audit_now_sha = _validate_level1_audit_json(l1_audit_p)
    if l1_audit_now_sha != str(anchors.get("level1_readiness_44_virgin_sha256", "")).lower():
        raise PreregV3SealError(
            "Deriva detectada en level1_readiness_44_virgin.json respecto al prerregistro sellado."
        )

    # Verificar el artefacto 1,000-MC contra su hash sellado y re-certificar sus umbrales
    cal_rel = str(anchors.get("calibration_1000mc_relpath", DEFAULT_CALIBRATION_1000MC_RELPATH))
    if calibration_path is not None:
        cal_p = calibration_path.resolve()
    else:
        cal_p = (root / cal_rel).resolve()
        if not cal_p.is_relative_to(root):
            raise PreregV3SealError(
                f"Ruta de calibración 1,000-MC fuera de la raíz del proyecto: '{cal_rel}'."
            )
    _assert_json_only_path(cal_p)
    if not cal_p.is_file():
        raise PreregV3SealError(f"Artefacto de calibración 1,000-MC ausente: '{cal_p.name}'.")
    cal_now_sha = sha256_file_v3(cal_p).lower()
    if cal_now_sha != str(anchors.get("calibration_1000mc_sha256", "")).lower():
        raise PreregV3SealError("Deriva detectada en physics_b_v3_calibration_1000mc.json respecto al sello.")
    validate_calibration_1000mc_v3(json.loads(cal_p.read_text(encoding="utf-8")))

    return {
        "verified": True,
        "prereg_filename": p_json.name,
        "prereg_sha256": actual_sha,
        "prereg": prereg,
        "non_sandbox_files_opened_count": 0,
        "s2_oos_files_opened_count": 0,
    }


def run_preflight_v3_dry_checks(project_root: Optional[Path] = None) -> Dict[str, Any]:
    """Ejecuta verificación pre-sello en seco (`0` datos sustantivos abiertos, nunca sella)."""
    root = (project_root or DEFAULT_PROJECT_ROOT_V3).resolve()
    payload = build_preregistro_v30_payload(root)
    prereg_file = root / DEFAULT_PREREG_V3_RELPATH
    return {
        "status": "PREFLIGHT_V3_READY",
        "schema_version": SCHEMA_VERSION_V3,
        "active_wave": payload["stage_contract"]["active_wave"],
        "virgin_44_count": payload["stage_contract"]["virgin_44_count"],
        "sandbox_4_excluded": payload["stage_contract"]["sandbox_4_excluded"],
        "prereg_v3_sealed_on_disk": bool(prereg_file.is_file() and prereg_file.with_suffix(".sha256").is_file()),
        "level1_manifests_verified": len(payload["anchors"]["level1_manifests_sha256"]),
        "frozen_v3_code_modules_hashed": len(payload["anchors"]["frozen_v3_code_sha256"]),
        "calibration_1000mc_certified": payload["calibration_certification"],
        "non_sandbox_files_opened_count": 0,
        "s2_oos_files_opened_count": 0,
    }
