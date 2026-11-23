"""Preflight criptográfico de milisegundo cero para `Gate 3 v2.0` (`--dry-run` vs `--execute-stage2-global`).

Cero apertura de `.npz` ni `.parquet` (`npz_opened == 0`, `parquet_opened == 0`).
"""

from __future__ import annotations

from dataclasses import dataclass
import dataclasses
import json
from pathlib import Path
from typing import Any, Dict, Optional

from politopus.config import Gate2Config
from politopus.data_access import DEFAULT_PROJECT_ROOT
from politopus.gate3_v2.contracts_v2 import Gate3V2Contracts, load_gate3_v2_contracts
from politopus.gate3_v2.exceptions_v2 import PreregSealError, ZeroRetuningViolationError
from politopus.gate3_v2.seal_prereg_v2 import (
    DEFAULT_GATE2_V2_THRESHOLDS_RELPATH,
    DEFAULT_PREREG_V2_RELPATH,
    FROZEN_ENGINE_MODULES_V20,
    compute_frozen_20_engine_sha256,
    verify_preregistro_v20_seal,
)
from politopus.io_utils import sha256_file
from politopus.planes_v2 import plane_registry_v20_sha256


@dataclass(frozen=True)
class PreflightV2Context:
    project_root: Path
    dry_run: bool
    prereg_sealed: bool
    prereg_path: Optional[Path]
    prereg_sha256: Optional[str]
    prereg: Dict[str, Any]
    contracts: Gate3V2Contracts
    cfg: Gate2Config
    signed_approval_promoted_to_3a: bool
    frozen_modules_verified_count: int


def run_gate3_v2_preflight(
    project_root: Optional[Path] = None,
    *,
    prereg_path: Optional[Path] = None,
    contracts_path: Optional[Path] = None,
    require_sealed_prereg: bool = True,
    cfg_override_for_test: Optional[Gate2Config] = None,
) -> PreflightV2Context:
    """
    Ejecuta las verificaciones criptográficas previas sin abrir ningún tensor de datos:
      - Si `require_sealed_prereg == True` (obligatorio en `--execute-stage2-global`, `3A`, `3B`, `compile`),
        exige que `docs/PREREGISTRO_v2.0_GLOBAL.json` + `.sha256` existan y verifiquen byte a byte (`RT1`, `RT2`).
      - Si `require_sealed_prereg == False` (`--dry-run`), verifica la integridad de los `20` módulos
        congelados contra `PREREGISTRO_v1.2_USA.json` y `gate2_v2_0_calibrated_thresholds.json` sin exigir
        que `PREREGISTRO_v2.0_GLOBAL.json` esté emitido aún.
    """
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    contracts = load_gate3_v2_contracts(root, contracts_path=contracts_path)
    cfg = cfg_override_for_test if cfg_override_for_test is not None else Gate2Config()

    target_prereg = (prereg_path or (root / DEFAULT_PREREG_V2_RELPATH)).resolve()

    if require_sealed_prereg or (prereg_path is not None):
        ver = verify_preregistro_v20_seal(root, prereg_path=target_prereg)
        prereg = ver["prereg"]
        cfg_norm = json.loads(json.dumps(dataclasses.asdict(cfg), sort_keys=True))
        if cfg_norm != prereg.get("frozen_gate2_config", {}):
            raise ZeroRetuningViolationError(
                "Bloqueo G3-V2-RT4: la instancia Gate2Config diverge del prerregistro sellado."
            )
        promoted = bool(
            prereg.get("gate2_v2_0_certification", {}).get("signed_approval_promoted_to_3a", False)
        )
        return PreflightV2Context(
            project_root=root,
            dry_run=False,
            prereg_sealed=True,
            prereg_path=ver["prereg_path"],
            prereg_sha256=ver["prereg_sha256"],
            prereg=prereg,
            contracts=contracts,
            cfg=cfg,
            signed_approval_promoted_to_3a=promoted,
            frozen_modules_verified_count=len(FROZEN_ENGINE_MODULES_V20),
        )

    # Modo --dry-run (sin abrir S2_OOS ni requerir PREREGISTRO_v2.0_GLOBAL.json todavía)
    live_hashes = compute_frozen_20_engine_sha256(root)

    p12_file = root / "docs" / "PREREGISTRO_v1.2_USA.json"
    if p12_file.is_file():
        p12 = json.loads(p12_file.read_text(encoding="utf-8"))
        for rel_16, exp_16 in p12.get("anchors", {}).get("frozen_engine_sha256", {}).items():
            if live_hashes.get(rel_16) != exp_16:
                raise ZeroRetuningViolationError(
                    f"Bloqueo G3-V2-RT4 en dry-run: módulo v1.2 '{rel_16}' modificado respecto a Stage 1."
                )

    g2_file = root / DEFAULT_GATE2_V2_THRESHOLDS_RELPATH
    if not g2_file.is_file():
        raise PreregSealError(f"Falta '{DEFAULT_GATE2_V2_THRESHOLDS_RELPATH}' para preflight dry-run v2.0.")
    g2_cal = json.loads(g2_file.read_text(encoding="utf-8"))
    for rel_4, exp_4 in g2_cal.get("additive_v20_engine_sha256", {}).items():
        if live_hashes.get(rel_4) != exp_4:
            raise ZeroRetuningViolationError(
                f"Bloqueo G3-V2-RT4 en dry-run: módulo aditivo v2.0 '{rel_4}' modificado respecto a Gate 2 v2.0."
            )
    if g2_cal.get("plane_registry_v20_sha256") != plane_registry_v20_sha256():
        raise ZeroRetuningViolationError("Deriva en plane_registry_v20_sha256 respecto a Gate 2 v2.0.")

    promoted_dry = bool(
        g2_cal.get("n10_v2_certification", {}).get("signed_approval_promoted_to_3a", False)
    )
    is_already_sealed = target_prereg.is_file() and target_prereg.with_suffix(".sha256").is_file()
    synth_prereg = {
        "stage_contract": {"stage_id": "STAGE2_GLOBAL_47", "usa_excluded_from_stage2_fdr": True},
        "gate2_v2_0_certification": {"signed_approval_promoted_to_3a": promoted_dry},
        "oracle_validation_summary": {"sensitivity_by_design_regime": {}},
        "gate3_analysis_plan": {
            "monte_carlo_protocol": {"b_base": 999, "b_max": 4999, "escalation_p_threshold": 0.05}
        },
    }
    return PreflightV2Context(
        project_root=root,
        dry_run=True,
        prereg_sealed=is_already_sealed,
        prereg_path=target_prereg if is_already_sealed else None,
        prereg_sha256=sha256_file(target_prereg) if is_already_sealed else None,
        prereg=synth_prereg,
        contracts=contracts,
        cfg=cfg,
        signed_approval_promoted_to_3a=promoted_dry,
        frozen_modules_verified_count=len(FROZEN_ENGINE_MODULES_V20),
    )


def serialize_preflight_v2_summary(ctx: PreflightV2Context) -> Dict[str, Any]:
    return {
        "status": "PASS_PREFLIGHT_V2",
        "dry_run": ctx.dry_run,
        "prereg_sealed": ctx.prereg_sealed,
        "prereg_sha256": ctx.prereg_sha256,
        "contracts_schema_version": ctx.contracts.schema_version,
        "contracts_sha256": ctx.contracts.contracts_sha256,
        "signed_approval_promoted_to_3a": ctx.signed_approval_promoted_to_3a,
        "frozen_modules_verified_count": ctx.frozen_modules_verified_count,
        "s2_oos_files_opened_count": 0,
        "npz_files_opened_count": 0,
        "parquet_files_opened_count": 0,
    }
