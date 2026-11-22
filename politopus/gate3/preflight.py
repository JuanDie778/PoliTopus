"""Compuerta criptográfica de milisegundo cero (`preflight.py`) para `Gate 3` (`v1.3.2`).

Ejecuta todas las verificaciones de sello, anclas, `Gate2Config` y `16/16` módulos congelados
con **cero aperturas de archivos `.npz` o `.parquet`**.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

from politopus.config import Gate2Config
from politopus.data_access import DEFAULT_PROJECT_ROOT
from politopus.engine_bridge import PINNED_SHA256
from politopus.gate3.contracts import Gate3Contracts, load_gate3_contracts
from politopus.gate3.exceptions import (
    Gate3IntegrityError,
    PreregSealError,
    ScopeLockViolationError,
    ZeroRetuningViolationError,
)
from politopus.io_utils import sha256_file
from politopus.planes import plane_registry_v12_sha256
from politopus.runners.seal_prereg import FROZEN_ENGINE_MODULES


@dataclass(frozen=True)
class PreflightContext:
    project_root: Path
    scope: str
    stage_id: str
    prereg_path: Path
    prereg_sha256: str
    prereg: Mapping[str, Any]
    cfg: Gate2Config
    contracts: Gate3Contracts
    active_wave: str
    frozen_modules_verified: int


def _normalize_for_json_eq(val: Any) -> Any:
    if isinstance(val, tuple):
        return [_normalize_for_json_eq(v) for v in val]
    if isinstance(val, list):
        return [_normalize_for_json_eq(v) for v in val]
    if isinstance(val, dict):
        return {str(k): _normalize_for_json_eq(v) for k, v in val.items()}
    return val


def resolve_prereg_path(project_root: Path, scope: str, prereg_path: Optional[Path] = None) -> Path:
    root = project_root.resolve()
    if prereg_path is not None:
        cand = Path(prereg_path)
        return (cand if cand.is_absolute() else (root / cand)).resolve()

    if scope == "usa-only":
        primary = root / "docs" / "PREREGISTRO_v1.2_USA.json"
        fallback = root / "docs" / "PREREGISTRO_v1.2.json"
        if primary.is_file():
            return primary.resolve()
        if fallback.is_file():
            return fallback.resolve()
        return primary.resolve()
    if scope == "global":
        return (root / "docs" / "PREREGISTRO_v2.0_GLOBAL.json").resolve()
    raise Gate3IntegrityError(f"Scope inválido '{scope}'. Use 'usa-only' o 'global'.")


def run_gate3_preflight(
    project_root: Optional[Path] = None,
    *,
    scope: str,
    prereg_path: Optional[Path] = None,
    runtime_cfg: Optional[Gate2Config] = None,
    contracts_path: Optional[Path] = None,
) -> PreflightContext:
    """
    Valida el prerregistro sellado antes de permitir cualquier acceso a la bóveda:
      - `G3-RT1`: rechaza cualquier ruta `*draft*` o ausencia de `.sha256`.
      - `G3-RT2`: rechaza adulteración de 1 byte entre `.json` y `.sha256`.
      - `G3-RT3`: rechaza cualquier *retuning* de `Gate2Config` frente al bloque `"config"` sellado.
      - `G3-RT4`: rechaza cualquier deriva en los 16 módulos `anchors.frozen_engine_sha256`.
    """
    if scope not in {"usa-only", "global"}:
        raise Gate3IntegrityError(f"Scope inválido '{scope}'. Se requiere 'usa-only' o 'global'.")

    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    target_json = resolve_prereg_path(root, scope=scope, prereg_path=prereg_path)

    if "draft" in target_json.name.lower():
        raise PreregSealError(
            f"Bloqueo G3-RT1: está prohibido ejecutar Gate 3 con un borrador no sellado ('{target_json.name}')."
        )
    if not target_json.is_file():
        raise PreregSealError(f"Bloqueo G3-RT1: no existe el prerregistro sellado '{target_json}'.")

    target_sha = target_json.with_suffix(".sha256")
    if not target_sha.is_file():
        raise PreregSealError(f"Bloqueo G3-RT1: falta el recibo criptográfico '{target_sha.name}'.")

    sha_tokens = target_sha.read_text(encoding="utf-8").strip().split()
    if not sha_tokens:
        raise PreregSealError(f"Bloqueo G3-RT2: archivo .sha256 vacío en '{target_sha}'.")
    recorded_sha = sha_tokens[0].strip().lower()
    actual_sha = sha256_file(target_json).lower()
    if len(recorded_sha) != 64 or recorded_sha != actual_sha:
        raise PreregSealError(
            f"Bloqueo G3-RT2: violación SHA-256 en '{target_json.name}' (esperado={recorded_sha}, actual={actual_sha})."
        )

    prereg: Dict[str, Any] = json.loads(target_json.read_text(encoding="utf-8"))

    # Validar contrato de etapa (D7 = A)
    sc = prereg.get("stage_contract", {})
    expected_stage = "STAGE1_USA_PILOT" if scope == "usa-only" else "STAGE2_GLOBAL_47"
    if sc.get("stage_id") != expected_stage:
        raise PreregSealError(
            f"Descalce de etapa: scope='{scope}' exige stage_id='{expected_stage}', recibido '{sc.get('stage_id')}'."
        )
    if scope == "usa-only":
        if sc.get("cli_scope_required") != "usa-only":
            raise ScopeLockViolationError("stage_contract.cli_scope_required debe ser 'usa-only' en Stage 1.")
        if sc.get("allowed_countries") != ["USA"] or bool(sc.get("allow_aggregates", True)):
            raise ScopeLockViolationError(
                "stage_contract inválido en Stage 1: requiere allowed_countries=['USA'] y allow_aggregates=False."
            )

    # Validar cero retuning de Gate2Config (G3-RT3)
    eff_cfg = runtime_cfg if runtime_cfg is not None else Gate2Config()
    cfg_runtime_dict = _normalize_for_json_eq(dataclasses.asdict(eff_cfg))
    cfg_sealed_dict = _normalize_for_json_eq(prereg.get("config", {}))
    if cfg_runtime_dict != cfg_sealed_dict:
        diffs = [
            k
            for k in sorted(set(cfg_runtime_dict) | set(cfg_sealed_dict))
            if cfg_runtime_dict.get(k) != cfg_sealed_dict.get(k)
        ]
        raise ZeroRetuningViolationError(
            f"Bloqueo G3-RT3 (Zero-Retuning): Gate2Config difiere del prerregistro sellado en {diffs}."
        )

    # Validar los 16 módulos matemáticos congelados y puente KineTopus (G3-RT4)
    anchors = prereg.get("anchors", {})
    sealed_engine = anchors.get("frozen_engine_sha256")
    if not isinstance(sealed_engine, dict) or set(sealed_engine.keys()) != set(FROZEN_ENGINE_MODULES):
        raise ZeroRetuningViolationError(
            "Bloqueo G3-RT4: anchors.frozen_engine_sha256 debe contener exactamente los 16 módulos núcleo."
        )

    engine_base = root if (root / "politopus").is_dir() else DEFAULT_PROJECT_ROOT.resolve()
    drifted_mods = []
    for rel_mod in FROZEN_ENGINE_MODULES:
        mod_file = engine_base / rel_mod
        if not mod_file.is_file():
            raise ZeroRetuningViolationError(f"Bloqueo G3-RT4: módulo congelado ausente '{mod_file}'.")
        cur_sha = sha256_file(mod_file)
        if cur_sha != sealed_engine[rel_mod]:
            drifted_mods.append(rel_mod)
    if drifted_mods:
        raise ZeroRetuningViolationError(
            f"Bloqueo G3-RT4: deriva de código detectada en módulos congelados: {drifted_mods}."
        )

    if anchors.get("plane_registry_v1_2_sha256") != plane_registry_v12_sha256():
        raise ZeroRetuningViolationError("Bloqueo G3-RT4: deriva en plane_registry_v1_2_sha256.")

    bridge_pinned = anchors.get("engine_bridge", {}).get("pinned_sha256")
    if bridge_pinned != dict(PINNED_SHA256):
        raise ZeroRetuningViolationError("Bloqueo G3-RT4: deriva en engine_bridge.pinned_sha256.")

    # Validar anclas documentales y manifiestos (solo SHA-256 de cabeceras JSON/MD, 0 apertura de .npz)
    anchor_files = {
        "data_quality_spec_v1_2_sha256": root / "docs" / "DATA_QUALITY_SPEC.md",
        "splits_manifest_sha256": root / "data" / "canonical" / "splits_manifest.json",
        "gate1_canonical_manifest_sha256": root / "data" / "canonical" / "gate1_canonical_manifest.json",
        "family_contracts_v1_2_sha256": root / "etl" / "contracts" / "gate1_v1_2_family_contracts.json",
        "family_addendum_v1_2b_sha256": root / "etl" / "contracts" / "gate1_v1_2b_addendum.json",
    }
    for anc_key, fpath in anchor_files.items():
        if anc_key in anchors:
            if not fpath.is_file():
                raise PreregSealError(f"Ancla requerida ausente en disco: '{fpath}'.")
            if sha256_file(fpath) != anchors[anc_key]:
                raise PreregSealError(f"Deriva criptográfica detectada en ancla '{anc_key}' ('{fpath.name}').")

    # Validar certificación del oráculo (FPR <= 0.05)
    ov = prereg.get("oracle_validation_summary", {})
    if not bool(ov.get("all_nulls_fpr_le_005", False)) or list(ov.get("failing_null_cells", [])):
        raise PreregSealError("El prerregistro no certifica all_nulls_fpr_le_005 == True con 0 celdas fallidas.")

    contracts = load_gate3_contracts(root, contracts_path=contracts_path)
    active_wave = str(
        prereg.get("gate3_analysis_plan", {})
        .get("active_wave_and_pools", {})
        .get("active_wave", "v1.2b_anes")
    )

    return PreflightContext(
        project_root=root,
        scope=scope,
        stage_id=expected_stage,
        prereg_path=target_json,
        prereg_sha256=actual_sha,
        prereg=prereg,
        cfg=eff_cfg,
        contracts=contracts,
        active_wave=active_wave,
        frozen_modules_verified=len(FROZEN_ENGINE_MODULES),
    )


def serialize_preflight_summary(ctx: PreflightContext) -> Dict[str, Any]:
    return {
        "status": "PASS",
        "scope": ctx.scope,
        "stage_id": ctx.stage_id,
        "prereg_path": ctx.prereg_path.relative_to(ctx.project_root).as_posix()
        if ctx.prereg_path.is_relative_to(ctx.project_root)
        else str(ctx.prereg_path),
        "prereg_sha256": ctx.prereg_sha256,
        "contracts_version": ctx.contracts.schema_version,
        "contracts_sha256": ctx.contracts.contracts_sha256,
        "active_wave": ctx.active_wave,
        "frozen_modules_verified": ctx.frozen_modules_verified,
        "npz_or_parquet_files_opened": 0,
    }
