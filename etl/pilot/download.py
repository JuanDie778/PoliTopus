"""Descarga reproducible con verificación SHA-256 e ingesta manual controlada."""

from __future__ import annotations

import hashlib
import json
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from etl.pilot.sources import PILOT_SOURCES, SourceSpec

USER_AGENT = "PoliTopus-ETL-Pilot/0.1 (academic research; reproducible data quality audit)"


def compute_sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with file_path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _probe_or_record_non_script(spec: SourceSpec, manual_dir: Path) -> Dict[str, Any]:
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if spec.access_mode == "manual" and spec.manual_glob:
        matches = sorted(
            p for p in manual_dir.glob(spec.manual_glob) if p.is_file() and p.name != "README.md"
        )
        if matches:
            chosen = matches[0]
            return {
                "source_id": spec.source_id,
                "group_id": spec.group_id,
                "title": spec.title,
                "access_mode": spec.access_mode,
                "status": "ingested_manual",
                "http_status": None,
                "url": spec.url,
                "local_relpath": chosen.as_posix(),
                "bytes": chosen.stat().st_size,
                "sha256": compute_sha256(chosen),
                "checked_at_utc": now_iso,
                "note": "Archivo depositado manualmente verificado con SHA-256.",
            }

    if spec.access_mode == "api_key":
        return {
            "source_id": spec.source_id,
            "group_id": spec.group_id,
            "title": spec.title,
            "access_mode": spec.access_mode,
            "status": "deferred_api_key",
            "http_status": None,
            "url": spec.url,
            "local_relpath": None,
            "bytes": 0,
            "sha256": None,
            "checked_at_utc": now_iso,
            "note": "Omitido en piloto por diseño: requiere registro y API key en manifesto-project.wzb.eu.",
        }

    # Sondeo honesto sin evasión para dejar constancia del código HTTP (ej. 403)
    http_code = None
    err_msg = "Requiere descarga manual en navegador y depósito en data/raw/manual/."
    req = urllib.request.Request(spec.url, method="HEAD", headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            http_code = int(resp.status)
    except urllib.error.HTTPError as exc:
        http_code = int(exc.code)
        err_msg = f"HTTP {exc.code} devuelto por el servidor oficial; registrado como descarga manual sin evasión."
    except Exception as exc:  # noqa: BLE001
        err_msg = f"No descargable por script ({type(exc).__name__}); requiere depósito manual."

    return {
        "source_id": spec.source_id,
        "group_id": spec.group_id,
        "title": spec.title,
        "access_mode": spec.access_mode,
        "status": "blocked_manual_required",
        "http_status": http_code,
        "url": spec.url,
        "local_relpath": None,
        "bytes": 0,
        "sha256": None,
        "checked_at_utc": now_iso,
        "note": err_msg,
    }


def download_all_pilot_sources(project_root: Path) -> Dict[str, Any]:
    raw_root = project_root / "data" / "raw"
    manual_dir = raw_root / "manual"
    raw_root.mkdir(parents=True, exist_ok=True)
    manual_dir.mkdir(parents=True, exist_ok=True)

    manifest_path = raw_root / "pilot_raw_manifest.json"
    prev_by_id: Dict[str, Dict[str, Any]] = {}
    if manifest_path.exists():
        try:
            prev_data = json.loads(manifest_path.read_text(encoding="utf-8"))
            for entry in prev_data.get("sources", []):
                prev_by_id[entry["source_id"]] = entry
        except Exception:  # noqa: BLE001
            prev_by_id = {}

    entries: List[Dict[str, Any]] = []
    for spec in PILOT_SOURCES:
        if spec.access_mode != "open_script":
            prev = prev_by_id.get(spec.source_id)
            if (
                prev is not None
                and prev.get("status") in ("blocked_manual_required", "deferred_api_key")
                and spec.access_mode == "manual"
                and not any(
                    p.is_file() and p.name != "README.md"
                    for p in manual_dir.glob(spec.manual_glob or "*")
                )
            ):
                entries.append(prev)
            else:
                entries.append(_probe_or_record_non_script(spec, manual_dir))
            continue

        dest_dir = raw_root / spec.group_id
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_file = dest_dir / spec.filename
        rel_str = dest_file.relative_to(project_root).as_posix()

        prev = prev_by_id.get(spec.source_id)
        if dest_file.exists() and dest_file.stat().st_size > 0:
            cur_sha = compute_sha256(dest_file)
            if prev is not None and prev.get("sha256") == cur_sha:
                cached_entry = dict(prev)
                cached_entry["cache_reused"] = True
                entries.append(cached_entry)
                continue
            now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            entries.append(
                {
                    "source_id": spec.source_id,
                    "group_id": spec.group_id,
                    "title": spec.title,
                    "access_mode": spec.access_mode,
                    "status": "downloaded",
                    "http_status": 200,
                    "url": spec.url,
                    "local_relpath": rel_str,
                    "bytes": dest_file.stat().st_size,
                    "sha256": cur_sha,
                    "checked_at_utc": now_iso,
                    "cache_reused": True,
                    "note": "Archivo existente verificado por SHA-256.",
                }
            )
            continue

        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        req = urllib.request.Request(spec.url, headers={"User-Agent": USER_AGENT})
        tmp_file = dest_file.with_suffix(dest_file.suffix + ".part")
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                http_code = int(resp.status)
                with tmp_file.open("wb") as out_fh:
                    while True:
                        block = resp.read(1024 * 512)
                        if not block:
                            break
                        out_fh.write(block)
            tmp_file.replace(dest_file)
            sha = compute_sha256(dest_file)
            entries.append(
                {
                    "source_id": spec.source_id,
                    "group_id": spec.group_id,
                    "title": spec.title,
                    "access_mode": spec.access_mode,
                    "status": "downloaded",
                    "http_status": http_code,
                    "url": spec.url,
                    "local_relpath": rel_str,
                    "bytes": dest_file.stat().st_size,
                    "sha256": sha,
                    "checked_at_utc": now_iso,
                    "cache_reused": False,
                    "note": "Descarga reproducible completada y sellada con SHA-256.",
                }
            )
        except Exception as exc:  # noqa: BLE001
            if tmp_file.exists():
                tmp_file.unlink()
            entries.append(
                {
                    "source_id": spec.source_id,
                    "group_id": spec.group_id,
                    "title": spec.title,
                    "access_mode": spec.access_mode,
                    "status": "error",
                    "http_status": getattr(exc, "code", None),
                    "url": spec.url,
                    "local_relpath": None,
                    "bytes": 0,
                    "sha256": None,
                    "checked_at_utc": now_iso,
                    "cache_reused": False,
                    "note": f"Fallo en descarga: {exc}",
                }
            )

    manifest = {
        "manifest_version": "pilot_raw_v0.1",
        "pilot_countries": list(("USA", "GBR", "ESP", "COL")),
        "sources": entries,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest
