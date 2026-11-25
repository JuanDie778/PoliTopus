"""Paquete confirmatorio aditivo de Física B `v3.0` (`Stage 3 Global: 44 Países Vírgenes`).

Arquitectura aislada bajo `scripts/physics_b_v3/` (`0` bytes modificados en `politopus/`,
`data/`, `etl/`, `oracles/`, `reports/gate3_*` ni `docs/*` sellados):
  - Único punto autorizado de E/S sustantiva (`np.load`, `pandas`, `pyarrow`, `etl`):
    `scripts/physics_b_v3/vault_loader_v3.py` (verificado por `RT-V3-12`).
  - Cero uso de `hash()` nativo de Python (determinismo `BLAKE2b` invariante ante `PYTHONHASHSEED`).
  - Cero uso de `ParlGov left_right` y cero uso de `s(t) * raw_net`.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Tuple

from scripts.physics_b_v3_panel import (
    CANONICAL_PRIMARY_ENDPOINT_IDS_V3,
    DEFAULT_ALPHA_CALIBRATED,
    MASTER_SEED_V3,
    dumps_strict_json_v3,
)

SCHEMA_VERSION_V3 = "physics_b_v3.0.0"
PREREG_VERSION_V3 = "PREREGISTRO_v3.0_PHYSICS_B"
STAGE_ID_V3 = "STAGE3_PHYSICS_B_GLOBAL_44"

DEFAULT_PROJECT_ROOT_V3: Path = Path(__file__).resolve().parents[2]
DEFAULT_PREREG_V3_RELPATH = "docs/PREREGISTRO_v3.0_PHYSICS_B.json"
DEFAULT_OUTPUT_V3_RELPATH = "reports/physics_b_v3_global"
DEFAULT_CALIBRATION_1000MC_RELPATH = "reports/physics_b_v3_prep/physics_b_v3_calibration_1000mc.json"
DEFAULT_LEVEL1_AUDIT_RELPATH = "reports/physics_b_v3_prep/level1_readiness_44_virgin.json"
DEFAULT_PREREG_DRAFT_RELPATH = "docs/PREREGISTRO_v3.0_PHYSICS_B_DRAFT.md"
DEFAULT_SPLITS_MANIFEST_V2_RELPATH = "data/canonical/splits_manifest_v2_0.json"
DEFAULT_CABINET_PANEL_V2_RELPATH = "data/canonical/panels/cabinet_episodes_v2_0.parquet"

SANDBOX_4_EXCLUDED: Tuple[str, ...] = ("ESP", "GBR", "NOR", "USA")
SANDBOX_4_EXCLUDED_SET: frozenset[str] = frozenset(SANDBOX_4_EXCLUDED)

PARL_NO_TERM_LIMIT_VIRGIN_24: Tuple[str, ...] = (
    "AUS",
    "AUT",
    "BEL",
    "CAN",
    "CZE",
    "DEU",
    "DNK",
    "EST",
    "FIN",
    "GRC",
    "HUN",
    "IRL",
    "ISL",
    "ITA",
    "LTU",
    "LUX",
    "LVA",
    "NLD",
    "NZL",
    "POL",
    "PRT",
    "SVK",
    "SVN",
    "SWE",
)

PRES_TERM_LIMITED_VIRGIN_18: Tuple[str, ...] = (
    "ARG",
    "BOL",
    "BRA",
    "CHL",
    "COL",
    "CRI",
    "DOM",
    "ECU",
    "GTM",
    "HND",
    "MEX",
    "NIC",
    "PAN",
    "PER",
    "PRY",
    "SLV",
    "URY",
    "VEN",
)

SEMI_PRES_EXEC_LIMIT_VIRGIN_1: Tuple[str, ...] = ("FRA",)
DIRECTORIAL_MAGIC_FORMULA_VIRGIN_1: Tuple[str, ...] = ("CHE",)
SEMI_PRES_DUAL_EXEC_PARL_CAB_V3: Tuple[str, ...] = ("CZE", "FIN", "LTU", "POL", "PRT")

CONSTITUTIONAL_STRATA_V3: Dict[str, Tuple[str, ...]] = {
    "DIRECTORIAL_MAGIC_FORMULA": DIRECTORIAL_MAGIC_FORMULA_VIRGIN_1,
    "PARL_NO_TERM_LIMIT": PARL_NO_TERM_LIMIT_VIRGIN_24,
    "PRES_TERM_LIMITED": PRES_TERM_LIMITED_VIRGIN_18,
    "SEMI_PRES_EXEC_LIMIT": SEMI_PRES_EXEC_LIMIT_VIRGIN_1,
}

VIRGIN_44_ISO3: Tuple[str, ...] = tuple(
    sorted(
        PARL_NO_TERM_LIMIT_VIRGIN_24
        + PRES_TERM_LIMITED_VIRGIN_18
        + SEMI_PRES_EXEC_LIMIT_VIRGIN_1
        + DIRECTORIAL_MAGIC_FORMULA_VIRGIN_1
    )
)
VIRGIN_44_SET: frozenset[str] = frozenset(VIRGIN_44_ISO3)

PARLGOV_VIRGIN_26: Tuple[str, ...] = tuple(
    sorted(
        PARL_NO_TERM_LIMIT_VIRGIN_24
        + SEMI_PRES_EXEC_LIMIT_VIRGIN_1
        + DIRECTORIAL_MAGIC_FORMULA_VIRGIN_1
    )
)

AUTHORIZED_LEVEL1_MANIFESTS_V3: Tuple[str, ...] = (
    "data/canonical/splits_manifest_v2_0.json",
    "data/canonical/gate1_canonical_manifest_v2_0.json",
    "reports/gate1_audit/v2_0/gate1_v2_0_audit.json",
    "reports/data_steward/artifacts/audit_gate1_v2_0b_certification.json",
    "reports/data_steward/artifacts/gate1_v2_0_family_contracts_and_sources.json",
    "reports/gate3_design/v2_0/gate3_contracts_v2_0.json",
)

FROZEN_V3_CODE_MODULES: Tuple[str, ...] = (
    "scripts/physics_b_v3_panel.py",
    "scripts/physics_b_v3/__init__.py",
    "scripts/physics_b_v3/exceptions_v3.py",
    "scripts/physics_b_v3/seal_prereg_v3.py",
    "scripts/physics_b_v3/vault_loader_v3.py",
    "scripts/physics_b_v3/chamber_3a_v3.py",
    "scripts/physics_b_v3/report_builder_v3.py",
    "scripts/physics_b_v3/redteam_v3.py",
    "scripts/run_physics_b_v3.py",
)

CANONICAL_ENDPOINTS_SPEC_V3: Tuple[Dict[str, Any], ...] = (
    {
        "id": "PB-1",
        "hypothesis": "H_B1a",
        "endpoint": "mean_wear_rate_per_yr",
        "stratum": "GLOBAL_EAD_GE4_MANDATES",
        "causal_class": "B_UNSIGNED_WITHIN_TERM",
        "direction_h1": "wear_rate < 0",
        "sidedness": "one_sided_negative",
    },
    {
        "id": "PB-2",
        "hypothesis": "H_B1b",
        "endpoint": "theta2_hooke",
        "stratum": "EAD_GE4_X_MARPOR",
        "causal_class": "B_X_A",
        "direction_h1": "theta2 > 0",
        "sidedness": "one_sided_positive",
    },
    {
        "id": "PB-3",
        "hypothesis": "H_B2",
        "endpoint": "k_weibull_hat_and_rao_score",
        "stratum": "PARL_NO_TERM_LIMIT",
        "causal_class": "A",
        "direction_h1": "k > 1 and t_score > 0",
        "sidedness": "one_sided_positive",
    },
    {
        "id": "PB-4",
        "hypothesis": "H_B3a",
        "endpoint": "psi_tenure",
        "stratum": "PARL_NO_TERM_LIMIT",
        "causal_class": "A",
        "direction_h1": "psi_tenure > 0",
        "sidedness": "one_sided_positive",
    },
    {
        "id": "PB-5",
        "hypothesis": "H_B3b",
        "endpoint": "psi_hooke_e4",
        "stratum": "PARL_NO_TERM_LIMIT",
        "causal_class": "A",
        "direction_h1": "psi_hooke_e4 > 0",
        "sidedness": "one_sided_positive",
    },
    {
        "id": "PB-6",
        "hypothesis": "H_B4",
        "endpoint": "cox_ph_stratified_beta_era_net",
        "stratum": "VIRGIN_44_COMPETITIVE_CABINETS",
        "causal_class": "A",
        "direction_h1": "beta_era != 0 (bilateral)",
        "sidedness": "two_sided",
        "verdict_mode": "DICHOTOMOUS_GLOBAL_BILATERAL",
    },
)

KILL_SWITCHES_SPEC_V3: Dict[str, str] = {
    "KS-HOOKE": (
        "Disparado si PB-1 (H_B1a) y PB-4 (H_B3a) se confirman pero tanto PB-2 (H_B1b) como PB-5 (H_B3b) "
        "fallan -> falsación del componente ideológico Hooke (solo fricción no-ideológica)."
    ),
    "KS-MARKOV": (
        "Disparado si PB-3 (H_B2) falla en PARL_NO_TERM_LIMIT -> rechazo de envejecimiento no-markoviano "
        "universal de alternancia electoral."
    ),
    "KS-TOTAL": (
        "Disparado si <= 1 de los 5 endpoints direccionales primarios (PB-1..PB-5) supera BH-FDR (q <= 0.05, "
        "p <= 0.020) -> colapso global de la línea Física B en esta escala temporal."
    ),
}

UNCONDITIONAL_ANTI_BLAIR_WINDOWS_V3: Tuple[str, ...] = (
    "COL:1958-1974",
    "GBR:<=1944",
    "USA:<=1932",
)


def classify_stratum_v3(iso3: str) -> Dict[str, Any]:
    """Clasificación constitucional ex-ante (pura Python, cero `etl`) para cualquier país."""
    iso = str(iso3).strip().upper()
    if iso in PRES_TERM_LIMITED_VIRGIN_18 or iso == "USA":
        return {
            "primary_stratum": "PRES_TERM_LIMITED",
            "has_exec_term_limit": True,
            "eligible_h_b2_primary_parl": False,
            "eligible_h_b2_strict_pure_parl": False,
            "semi_pres_dual_exec": False,
            "directorial_magic_formula": False,
        }
    if iso in SEMI_PRES_EXEC_LIMIT_VIRGIN_1:
        return {
            "primary_stratum": "SEMI_PRES_EXEC_LIMIT",
            "has_exec_term_limit": True,
            "eligible_h_b2_primary_parl": False,
            "eligible_h_b2_strict_pure_parl": False,
            "semi_pres_dual_exec": True,
            "directorial_magic_formula": False,
        }
    if iso in DIRECTORIAL_MAGIC_FORMULA_VIRGIN_1:
        return {
            "primary_stratum": "DIRECTORIAL_MAGIC_FORMULA",
            "has_exec_term_limit": False,
            "eligible_h_b2_primary_parl": False,
            "eligible_h_b2_strict_pure_parl": False,
            "semi_pres_dual_exec": False,
            "directorial_magic_formula": True,
        }
    is_dual = iso in SEMI_PRES_DUAL_EXEC_PARL_CAB_V3
    return {
        "primary_stratum": "PARL_NO_TERM_LIMIT",
        "has_exec_term_limit": False,
        "eligible_h_b2_primary_parl": True,
        "eligible_h_b2_strict_pure_parl": not is_dual,
        "semi_pres_dual_exec": is_dual,
        "directorial_magic_formula": False,
    }


def sha256_file_v3(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def write_text_lf_v3(path: Path, text: str) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    if not normalized.endswith("\n"):
        normalized += "\n"
    raw = normalized.encode("utf-8")
    with path.open("wb") as fh:
        fh.write(raw)
    return hashlib.sha256(raw).hexdigest()


def write_json_lf_v3(path: Path, payload: Any) -> str:
    return write_text_lf_v3(path, dumps_strict_json_v3(payload))


def write_sealed_json_v3(path: Path, payload: Any) -> str:
    digest = write_json_lf_v3(path, payload)
    write_text_lf_v3(path.with_suffix(".sha256"), f"{digest}  {path.name}\n")
    return digest


def read_json_v3(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


__all__ = [
    "AUTHORIZED_LEVEL1_MANIFESTS_V3",
    "CANONICAL_ENDPOINTS_SPEC_V3",
    "CANONICAL_PRIMARY_ENDPOINT_IDS_V3",
    "CONSTITUTIONAL_STRATA_V3",
    "DEFAULT_ALPHA_CALIBRATED",
    "DEFAULT_CABINET_PANEL_V2_RELPATH",
    "DEFAULT_CALIBRATION_1000MC_RELPATH",
    "DEFAULT_LEVEL1_AUDIT_RELPATH",
    "DEFAULT_OUTPUT_V3_RELPATH",
    "DEFAULT_PREREG_DRAFT_RELPATH",
    "DEFAULT_PREREG_V3_RELPATH",
    "DEFAULT_PROJECT_ROOT_V3",
    "DEFAULT_SPLITS_MANIFEST_V2_RELPATH",
    "DIRECTORIAL_MAGIC_FORMULA_VIRGIN_1",
    "FROZEN_V3_CODE_MODULES",
    "KILL_SWITCHES_SPEC_V3",
    "MASTER_SEED_V3",
    "PARLGOV_VIRGIN_26",
    "PARL_NO_TERM_LIMIT_VIRGIN_24",
    "PREREG_VERSION_V3",
    "PRES_TERM_LIMITED_VIRGIN_18",
    "SANDBOX_4_EXCLUDED",
    "SANDBOX_4_EXCLUDED_SET",
    "SCHEMA_VERSION_V3",
    "SEMI_PRES_DUAL_EXEC_PARL_CAB_V3",
    "SEMI_PRES_EXEC_LIMIT_VIRGIN_1",
    "STAGE_ID_V3",
    "UNCONDITIONAL_ANTI_BLAIR_WINDOWS_V3",
    "VIRGIN_44_ISO3",
    "VIRGIN_44_SET",
    "classify_stratum_v3",
    "read_json_v3",
    "sha256_file_v3",
    "write_json_lf_v3",
    "write_sealed_json_v3",
    "write_text_lf_v3",
]
