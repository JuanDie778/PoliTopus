"""Conector para fuentes de depósito manual en data/raw/manual/ (Stimson Policy Mood y DPI2020)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from etl.core.io import compute_sha256, find_manual_files


def probe_manual_sources(project_root: Path) -> List[Dict[str, Any]]:
    """Verifica presencia en `data/raw/manual/` sin evadir bloqueos HTTP 403 de servidores externos."""
    manual_dir = project_root / "data" / "raw" / "manual"
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    specs = (
        (
            "stimson_mood",
            "stimson",
            "Stimson Public Policy Mood (USA, 1952–presente)",
            "https://stimson.web.unc.edu/data/",
            "*[Mm]ood*.*",
        ),
        (
            "dpi_2020",
            "dpi",
            "Database of Political Institutions (IDB, DPI2020/DPI2023, 1975–2023)",
            "https://publications.iadb.org/en/database-political-institutions-2020-dpi2020",
            "*DPI*.*",
        ),
    )

    entries: List[Dict[str, Any]] = []
    for sid, gid, title, url, pat in specs:
        found = find_manual_files(manual_dir, pat)
        if found:
            chosen = found[-1]
            entries.append(
                {
                    "source_id": sid,
                    "group_id": gid,
                    "title": title,
                    "access_mode": "manual",
                    "status": "ingested_manual",
                    "http_status": None,
                    "url": url,
                    "local_relpath": chosen.relative_to(project_root).as_posix(),
                    "bytes": chosen.stat().st_size,
                    "sha256": compute_sha256(chosen),
                    "checked_at_utc": now_iso,
                    "cache_reused": True,
                    "note": f"Archivo depositado manualmente ({chosen.name}) verificado con SHA-256.",
                }
            )
        else:
            entries.append(
                {
                    "source_id": sid,
                    "group_id": gid,
                    "title": title,
                    "access_mode": "manual",
                    "status": "blocked_manual_required",
                    "http_status": 403,
                    "url": url,
                    "local_relpath": None,
                    "bytes": 0,
                    "sha256": None,
                    "checked_at_utc": now_iso,
                    "cache_reused": False,
                    "note": "Servidor devuelve HTTP 403 a scripts; requiere descarga manual en data/raw/manual/ (sin evasión).",
                }
            )
    return entries
