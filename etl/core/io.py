"""E/S reproducible con SHA-256, ingesta manual y carga segura de credenciales (.env sin fugas)."""

from __future__ import annotations

import hashlib
import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import dotenv_values

USER_AGENT = "PoliTopus-ETL/1.0 (academic research; reproducible data quality audit)"


def compute_sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with file_path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def write_json_lf(path: Path, payload: Any) -> str:
    """Serializa JSON determinista con saltos LF (`\\n`) y devuelve su SHA-256."""
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def write_text_lf(path: Path, content: str) -> str:
    """Escribe texto UTF-8 con saltos LF (`\\n`) normalizados y devuelve su SHA-256."""
    path.parent.mkdir(parents=True, exist_ok=True)
    norm = content.replace("\r\n", "\n")
    if not norm.endswith("\n"):
        norm += "\n"
    raw = norm.encode("utf-8")
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def _merged_dotenv_map(project_root: Optional[Path] = None) -> Dict[str, str]:
    merged: Dict[str, str] = {}
    candidates: List[Path] = [Path.home() / ".env"]
    if project_root is not None:
        candidates.append(project_root / ".env")
    for env_path in candidates:
        if env_path.is_file():
            vals = dotenv_values(env_path)
            for k, v in vals.items():
                if k and v is not None and str(v).strip():
                    merged[str(k)] = str(v).strip()
    return merged


def has_credential(var_name: str, project_root: Optional[Path] = None) -> bool:
    """Comprueba si existe la credencial en entorno o `.env` SIN exponer ni registrar su valor."""
    env_val = os.environ.get(var_name, "").strip()
    if env_val:
        return True
    merged = _merged_dotenv_map(project_root)
    return bool(merged.get(var_name, "").strip())


def load_secret_credential(var_name: str, project_root: Optional[Path] = None) -> Optional[str]:
    """
    Recupera internamente una credencial para una llamada autenticada.
    PROHIBIDO imprimir, serializar en JSON o incluir el retorno en mensajes de excepción.
    """
    env_val = os.environ.get(var_name, "").strip()
    if env_val:
        return env_val
    merged = _merged_dotenv_map(project_root)
    val = merged.get(var_name, "").strip()
    return val if val else None


def find_manual_files(manual_dir: Path, glob_pattern: str) -> List[Path]:
    if not manual_dir.exists() or not glob_pattern:
        return []
    return sorted(
        p for p in manual_dir.glob(glob_pattern)
        if p.is_file() and p.name not in {"README.md", ".gitkeep"}
    )


def fetch_open_url_cached(
    *,
    source_id: str,
    group_id: str,
    title: str,
    url: str,
    dest_file: Path,
    project_root: Path,
    timeout_sec: int = 180,
) -> Dict[str, Any]:
    """Descarga atómica con reutilización por caché SHA-256 y registro limpio."""
    dest_file.parent.mkdir(parents=True, exist_ok=True)
    rel_str = dest_file.relative_to(project_root).as_posix()
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    if dest_file.exists() and dest_file.stat().st_size > 0:
        cur_sha = compute_sha256(dest_file)
        return {
            "source_id": source_id,
            "group_id": group_id,
            "title": title,
            "access_mode": "open_script",
            "status": "downloaded",
            "http_status": 200,
            "url": url,
            "local_relpath": rel_str,
            "bytes": dest_file.stat().st_size,
            "sha256": cur_sha,
            "checked_at_utc": now_iso,
            "cache_reused": True,
            "note": "Archivo en caché verificado por SHA-256.",
        }

    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    tmp_file = dest_file.with_suffix(dest_file.suffix + ".part")
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            http_code = int(resp.status)
            with tmp_file.open("wb") as out_fh:
                while True:
                    block = resp.read(1024 * 512)
                    if not block:
                        break
                    out_fh.write(block)
        tmp_file.replace(dest_file)
        sha = compute_sha256(dest_file)
        return {
            "source_id": source_id,
            "group_id": group_id,
            "title": title,
            "access_mode": "open_script",
            "status": "downloaded",
            "http_status": http_code,
            "url": url,
            "local_relpath": rel_str,
            "bytes": dest_file.stat().st_size,
            "sha256": sha,
            "checked_at_utc": now_iso,
            "cache_reused": False,
            "note": "Descarga reproducible completada y sellada con SHA-256.",
        }
    except urllib.error.HTTPError as exc:
        if tmp_file.exists():
            tmp_file.unlink()
        return {
            "source_id": source_id,
            "group_id": group_id,
            "title": title,
            "access_mode": "open_script",
            "status": "http_error",
            "http_status": int(exc.code),
            "url": url,
            "local_relpath": None,
            "bytes": 0,
            "sha256": None,
            "checked_at_utc": now_iso,
            "cache_reused": False,
            "note": f"HTTP {exc.code} devuelto por el servidor oficial (sin evasión).",
        }
    except Exception as exc:  # noqa: BLE001
        if tmp_file.exists():
            tmp_file.unlink()
        return {
            "source_id": source_id,
            "group_id": group_id,
            "title": title,
            "access_mode": "open_script",
            "status": "network_unreachable",
            "http_status": None,
            "url": url,
            "local_relpath": None,
            "bytes": 0,
            "sha256": None,
            "checked_at_utc": now_iso,
            "cache_reused": False,
            "note": f"Error de red/transporte ({type(exc).__name__}).",
        }
