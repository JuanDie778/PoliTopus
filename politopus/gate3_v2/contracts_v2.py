"""Cargador y validador declarativo de `gate3_contracts_v2_0.json` (`v2.0.3`).

Cero `pandas`, cero `pyarrow`, cero `etl`.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

from politopus.data_access import DEFAULT_PROJECT_ROOT
from politopus.gate3_v2.exceptions_v2 import Gate3V2IntegrityError
from politopus.io_utils import sha256_file
from politopus.planes import PlaneSpec
from politopus.planes_v2 import (
    ALL_PLANES_V20_BY_ID,
    PLANE_REGISTRY_V20_BY_FAMILY,
    PlaneSpecV2,
    get_plane_spec_v2,
    plane_registry_v20_sha256,
)

EXPECTED_SCHEMA_VERSION_V2 = "gate3_contracts_v2.0.3"
DEFAULT_CONTRACTS_V2_RELPATH = "reports/gate3_design/v2_0/gate3_contracts_v2_0.json"


@dataclass(frozen=True)
class Gate3V2Contracts:
    schema_version: str
    contracts_path: Path
    contracts_sha256: str
    raw: Dict[str, Any]

    @property
    def signed_approval_promoted_to_3a(self) -> bool:
        return bool(self.raw.get("strategic_governance", {}).get("signed_approval_promoted_to_3a", False))

    @property
    def ead_primary_plane_id(self) -> str:
        return str(
            self.raw.get("family_contracts_v2_0", {})
            .get("EAD_DYAD_APPROVAL_QUARTERLY", {})
            .get("plane_id", "v2_ead_dyad_unsmoothed_vs_stock_d8yr")
        )

    @property
    def ead_smoothed_sensitivity_plane_id(self) -> str:
        return str(
            self.raw.get("chamber_3b_v2_0_contract", {})
            .get("module_3b6_downgraded_approval_pairs", {})
            .get("ead_smoothed_sensitivity_plane", "v2_ead_dyad_smoothed_vs_stock_d8yr")
        )

    def get_family_contract(self, family_id: str) -> Optional[Mapping[str, Any]]:
        fam = str(family_id).strip()
        fams = self.raw.get("family_contracts_v2_0", {})
        if fam in fams:
            return fams[fam]
        fb = self.raw.get("open_wave_v2_0a_fallback_contracts", {})
        if fam in fb:
            return fb[fam]
        return None


def resolve_primary_plane_spec_for_gate3_v2(
    family: str,
    contracts: Optional[Gate3V2Contracts] = None,
) -> PlaneSpecV2 | PlaneSpec:
    """
    Resuelve el plano 2D principal en `Gate 3 v2.0.2`:
      - Para `EAD_DYAD_APPROVAL_QUARTERLY`, usa `v2_ead_dyad_unsmoothed_vs_stock_d8yr`
        (`signed_ead_unsmoothed_qtr` vs `exec_exp_stock_qtr_d8yr`) como plano primario (`v2.0.2`),
        dejando `v2_ead_dyad_smoothed_vs_stock_d8yr` exclusivamente como sensibilidad suavizada.
      - Para el resto de familias, delega en `get_plane_spec_v2(family)`.
    """
    fam = str(family).strip()
    if fam == "EAD_DYAD_APPROVAL_QUARTERLY":
        pid = contracts.ead_primary_plane_id if contracts is not None else "v2_ead_dyad_unsmoothed_vs_stock_d8yr"
        return ALL_PLANES_V20_BY_ID[pid]
    if contracts is not None:
        fc = contracts.get_family_contract(fam)
        if fc is not None and fc.get("plane_id") in ALL_PLANES_V20_BY_ID:
            return ALL_PLANES_V20_BY_ID[str(fc["plane_id"])]
    return get_plane_spec_v2(fam)


def resolve_ead_smoothed_sensitivity_spec(contracts: Optional[Gate3V2Contracts] = None) -> PlaneSpecV2:
    pid = (
        contracts.ead_smoothed_sensitivity_plane_id
        if contracts is not None
        else "v2_ead_dyad_smoothed_vs_stock_d8yr"
    )
    return ALL_PLANES_V20_BY_ID[pid]


def load_gate3_v2_contracts(
    project_root: Optional[Path] = None,
    *,
    contracts_path: Optional[Path] = None,
) -> Gate3V2Contracts:
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    c_path = (contracts_path or (root / DEFAULT_CONTRACTS_V2_RELPATH)).resolve()
    if not c_path.is_file():
        raise Gate3V2IntegrityError(f"No existe el contrato declarativo Gate 3 v2.0 en '{c_path}'.")

    raw: Dict[str, Any] = json.loads(c_path.read_text(encoding="utf-8"))
    schema_v = str(raw.get("schema_version", ""))
    if schema_v != EXPECTED_SCHEMA_VERSION_V2:
        raise Gate3V2IntegrityError(
            f"schema_version inválido en '{c_path.name}': esperado '{EXPECTED_SCHEMA_VERSION_V2}', recibido '{schema_v}'."
        )

    fams = raw.get("family_contracts_v2_0", {})
    if set(fams.keys()) != set(PLANE_REGISTRY_V20_BY_FAMILY.keys()):
        raise Gate3V2IntegrityError(
            "Descalce entre las 9 familias de family_contracts_v2_0 y PLANE_REGISTRY_V20."
        )

    expected_plane_sha = str(
        raw.get("gate1_v2_0a_and_gate2_v2_0_verified_anchors", {}).get("plane_registry_v20_sha256", "")
    )
    if expected_plane_sha and expected_plane_sha != plane_registry_v20_sha256():
        raise Gate3V2IntegrityError(
            f"plane_registry_v20_sha256 en contrato ({expected_plane_sha[:12]}) != código ({plane_registry_v20_sha256()[:12]})."
        )

    ead_fc = fams.get("EAD_DYAD_APPROVAL_QUARTERLY", {})
    if int(ead_fc.get("n_channels", 0)) != 5 or ead_fc.get("plane_id") != "v2_ead_dyad_unsmoothed_vs_stock_d8yr":
        raise Gate3V2IntegrityError(
            "EAD_DYAD_APPROVAL_QUARTERLY en v2.0.3 debe declarar n_channels=5 y plane_id='v2_ead_dyad_unsmoothed_vs_stock_d8yr'."
        )

    col_fc = fams.get("COL_ELECTORAL_COMPETITION", {})
    if not bool(col_fc.get("f1_prohibited", False)):
        raise Gate3V2IntegrityError(
            "COL_ELECTORAL_COMPETITION en v2.0.3 debe declarar f1_prohibited=True (HYG-V2A-1: restringido a Q3/Q4/Q6)."
        )

    rt_vecs = raw.get("redteam_vectors_v2_0", [])
    if len(rt_vecs) != 18:
        raise Gate3V2IntegrityError(
            f"redteam_vectors_v2_0 en v2.0.3 debe contener exactamente 18 vectores; hallados {len(rt_vecs)}."
        )

    return Gate3V2Contracts(
        schema_version=schema_v,
        contracts_path=c_path,
        contracts_sha256=sha256_file(c_path),
        raw=raw,
    )
