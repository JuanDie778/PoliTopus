"""Utilidades deterministas de serialización LF y SHA-256 para artefactos de `politopus/`."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def write_json_lf(path: Path, payload: Any) -> str:
    """Escribe JSON canónico (`sort_keys=True`, UTF-8, fin de línea LF) y devuelve su SHA-256."""
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")
    path.write_bytes(raw)
    return sha256_bytes(raw)


def write_text_lf(path: Path, text: str) -> str:
    """Escribe Markdown/texto UTF-8 con saltos LF normalizados y devuelve su SHA-256."""
    path.parent.mkdir(parents=True, exist_ok=True)
    norm = text.replace("\r\n", "\n")
    if not norm.endswith("\n"):
        norm += "\n"
    raw = norm.encode("utf-8")
    path.write_bytes(raw)
    return sha256_bytes(raw)
