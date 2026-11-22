"""Cargador y validador de contratos declarativos `gate3_contracts.json` (`v1.3.2`)."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

from politopus.data_access import DEFAULT_PROJECT_ROOT
from politopus.gate3.exceptions import Gate3IntegrityError
from politopus.io_utils import sha256_file
from politopus.planes import PLANE_REGISTRY_BY_FAMILY, PlaneSpec, get_plane_spec_for_family

EXPECTED_SCHEMA_VERSION = "gate3_contracts_v1.3.2"
CONTRACTS_RELPATH = "reports/gate3_design/gate3_contracts.json"


@dataclass(frozen=True)
class Gate3Contracts:
    schema_version: str
    contracts_path: Path
    contracts_sha256: str
    raw: Mapping[str, Any]

    def get_stage_contract(self, scope: str) -> Mapping[str, Any]:
        sc_map = self.raw["stage_execution_contracts"]
        if scope == "usa-only":
            return sc_map["STAGE1_USA_PILOT"]
        if scope == "global":
            return sc_map["STAGE2_GLOBAL_47"]
        raise Gate3IntegrityError(f"Scope desconocido '{scope}'. Use 'usa-only' o 'global'.")

    def get_family_contract(self, family: str) -> Mapping[str, Any]:
        fam_map = self.raw["family_contracts"]
        if family not in fam_map:
            raise Gate3IntegrityError(f"Familia '{family}' no registrada en gate3_contracts.json.")
        return fam_map[family]

    def get_w_f8_parity_clause(self) -> Mapping[str, Any]:
        return self.raw["interpretive_safeguards"]["W-F8-PARITY"]

    def get_cross_joins_for_scope(self, scope: str) -> List[Mapping[str, Any]]:
        joins = list(self.raw.get("cross_tensor_exact_joins", []))
        if scope == "usa-only":
            return [j for j in joins if j.get("scope") == "USA"]
        return joins

    def get_plane_spec(self, family: str) -> PlaneSpec:
        return get_plane_spec_for_family(family)


def load_gate3_contracts(
    project_root: Optional[Path] = None,
    *,
    contracts_path: Optional[Path] = None,
) -> Gate3Contracts:
    """
    Carga `reports/gate3_design/gate3_contracts.json` (`v1.3.2`), verifica su versión
    y comprueba paridad 19/19 con `PLANE_REGISTRY_V12` de `politopus.planes`.
    """
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    c_path = (contracts_path or (root / CONTRACTS_RELPATH)).resolve()
    if not c_path.is_file():
        # En tests con tmp_path aislado, caer al contrato versionado del repositorio si no se copió
        fallback = (DEFAULT_PROJECT_ROOT.resolve() / CONTRACTS_RELPATH).resolve()
        if fallback.is_file():
            c_path = fallback
        else:
            raise Gate3IntegrityError(f"No existe gate3_contracts.json en '{c_path}'.")

    data: Dict[str, Any] = json.loads(c_path.read_text(encoding="utf-8"))
    ver = str(data.get("schema_version", ""))
    if ver != EXPECTED_SCHEMA_VERSION:
        raise Gate3IntegrityError(
            f"schema_version inválido en gate3_contracts.json: esperado '{EXPECTED_SCHEMA_VERSION}', recibido '{ver}'."
        )

    fams = data.get("family_contracts", {})
    for fam_name, spec in PLANE_REGISTRY_BY_FAMILY.items():
        if fam_name not in fams:
            raise Gate3IntegrityError(f"Familia '{fam_name}' de PLANE_REGISTRY_V12 falta en gate3_contracts.json.")
        fc = fams[fam_name]
        if fc.get("plane_id") != spec.plane_id:
            raise Gate3IntegrityError(
                f"Descalce plane_id en '{fam_name}': contrato='{fc.get('plane_id')}' vs planes.py='{spec.plane_id}'."
            )
        if fc.get("pair_mode") != spec.pair_mode:
            raise Gate3IntegrityError(
                f"Descalce pair_mode en '{fam_name}': contrato='{fc.get('pair_mode')}' vs planes.py='{spec.pair_mode}'."
            )
        if spec.channels is not None and tuple(fc.get("primary_projection", ())) != spec.channels:
            raise Gate3IntegrityError(
                f"Descalce primary_projection en '{fam_name}': {fc.get('primary_projection')} vs {spec.channels}."
            )

    # Verificar SAFEGUARD-2 explícitamente en F10b
    f10b = fams["USA_ANES_PARTY_AFFECT_LIKES"]
    if f10b.get("clock_type") != "biennial" or int(f10b.get("n_channels", 0)) != 3:
        raise Gate3IntegrityError("SAFEGUARD-2 incumplido en USA_ANES_PARTY_AFFECT_LIKES (requiere biennial, D=3).")

    return Gate3Contracts(
        schema_version=ver,
        contracts_path=c_path,
        contracts_sha256=sha256_file(c_path),
        raw=data,
    )
