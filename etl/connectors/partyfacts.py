"""Conector Party Facts v1.0: tabla puente de equivalencias de partidos (CC0 1.0)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

from etl.core.io import fetch_open_url_cached

PARTYFACTS_CORE_URL = "https://partyfacts.herokuapp.com/download/core-parties-csv/"
PARTYFACTS_EXTERNAL_URL = "https://partyfacts.herokuapp.com/download/external-parties-csv/"


def fetch_partyfacts(project_root: Path) -> List[Dict[str, Any]]:
    raw_dir = project_root / "data" / "raw" / "partyfacts"
    return [
        fetch_open_url_cached(
            source_id="partyfacts_core",
            group_id="partyfacts",
            title="Party Facts Core Parties Table (CC0 1.0)",
            url=PARTYFACTS_CORE_URL,
            dest_file=raw_dir / "partyfacts-core-parties.csv",
            project_root=project_root,
        ),
        fetch_open_url_cached(
            source_id="partyfacts_external",
            group_id="partyfacts",
            title="Party Facts External Parties Crosswalk (ParlGov / CHES / MARPOR / V-Party)",
            url=PARTYFACTS_EXTERNAL_URL,
            dest_file=raw_dir / "partyfacts-external-parties.csv",
            project_root=project_root,
        ),
    ]


def load_partyfacts_crosswalk(project_root: Path) -> Dict[str, Dict[str, int]]:
    """
    Construye diccionarios `dataset_key -> {str(dataset_party_id): int(partyfacts_id)}`
    para enlazar `parlgov`, `ches`, `manifesto` y `vparty`.
    Incluye parches documentados post-importación 2024 (ej. CHES `553` UPN -> `722`, `552` SALF -> `9816`).
    """
    ext_path = project_root / "data" / "raw" / "partyfacts" / "partyfacts-external-parties.csv"
    mapping: Dict[str, Dict[str, int]] = {
        "parlgov": {},
        "ches": {"553": 722, "552": 9816},
        "manifesto": {},
        "vparty": {},
    }
    if not ext_path.exists():
        return mapping

    ext = pd.read_csv(ext_path, low_memory=False)
    ext = ext[ext["dataset_key"].isin(mapping.keys()) & ext["partyfacts_id"].notna()].copy()
    for r in ext.itertuples(index=False):
        dkey = str(r.dataset_key)
        dpid = str(r.dataset_party_id).strip()
        # Limpiar sufijos ".0" si pandas leyó algún ID numérico como float
        if dpid.endswith(".0"):
            dpid = dpid[:-2]
        mapping[dkey][dpid] = int(r.partyfacts_id)
    return mapping
