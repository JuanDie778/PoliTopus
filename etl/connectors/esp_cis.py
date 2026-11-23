"""Conector opcional `ESP_CIS_SYMPATHY_QUARTERLY` (exportación manual oficial CIS).

Si no existe archivo manual `data/raw/manual/esp_cis_*.*`, registra el estado limpio
`OPTIONAL_DEFERRED_NO_MANUAL_FILE` sin interrumpir el pipeline `Gate 1 v2.0`.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from etl.core.io import compute_sha256, find_manual_files


def discover_esp_cis_manual_file(project_root: Path) -> Optional[Path]:
    manual_dir = project_root / "data" / "raw" / "manual"
    matches = [
        p
        for p in find_manual_files(manual_dir, "esp_cis_*.*")
        if p.suffix.lower() in {".csv", ".xlsx", ".xls", ".dta"}
    ]
    return sorted(matches)[-1] if matches else None


def probe_esp_cis(project_root: Path) -> List[Dict[str, Any]]:
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    cis_path = discover_esp_cis_manual_file(project_root)
    if cis_path is None or not cis_path.exists():
        return [
            {
                "source_id": "esp_cis_barometer_series",
                "group_id": "esp_cis",
                "title": "CIS Official Barometer Historical Series (Spain, Optional Manual)",
                "access_mode": "manual",
                "status": "OPTIONAL_DEFERRED_NO_MANUAL_FILE",
                "http_status": None,
                "url": "https://www.cis.es/",
                "local_relpath": None,
                "bytes": 0,
                "sha256": None,
                "checked_at_utc": now_iso,
                "cache_reused": False,
                "note": "ESP_CIS_SYMPATHY_QUARTERLY omitida limpiamente (sin archivo manual esp_cis_*.* en data/raw/manual/).",
            }
        ]
    return [
        {
            "source_id": "esp_cis_barometer_series",
            "group_id": "esp_cis",
            "title": "CIS Official Barometer Historical Series (Spain, Manual)",
            "access_mode": "manual",
            "status": "ingested_manual",
            "http_status": None,
            "url": "https://www.cis.es/",
            "local_relpath": cis_path.relative_to(project_root).as_posix(),
            "bytes": cis_path.stat().st_size,
            "sha256": compute_sha256(cis_path),
            "checked_at_utc": now_iso,
            "cache_reused": True,
            "note": f"Archivo manual CIS detectado ({cis_path.name}).",
        }
    ]
