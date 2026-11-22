"""Validador estructural, bibliográfico y anti-*cherry-picking* de la Cámara `3C` (`G3-RT13`)."""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any, Dict, Mapping

from politopus.gate3.chamber_3b_discovery import verify_chamber_3a_seal_intact
from politopus.gate3.exceptions import (
    ChamberOrderViolationError,
    Gate3IntegrityError,
    ReportProvenanceError,
)
from politopus.io_utils import sha256_file

ALLOWED_SOURCE_KINDS = {
    "academic_doi",
    "preprint_id",
    "institutional_primary_url",
    "legislative_record_url",
    "archival_press_url",
}

FORBIDDEN_OVERRIDE_KEYS = {
    "override_verdict",
    "mutated_verdict",
    "new_p_value",
    "adjusted_p_value",
    "override_q_bh",
}

_DOI_RE = re.compile(r"^10\.\d{4,9}/\S+$")
_PREPRINT_RE = re.compile(r"^(arXiv:\d{4}\.\d{4,5}(v\d+)?|PMID:\d+|PMC\d+|10\.\d{4,9}/\S+)$", re.IGNORECASE)
_HTTPS_URL_RE = re.compile(r"^https://[A-Za-z0-9.-]+\.[A-Za-z]{2,}(/\S*)?$")


def verify_chamber_3b_seal_intact(stage_root: Path) -> Dict[str, Any]:
    """Verifica el sello `.sha256` de `chamber_3b/3b_emergence_scan.json` (`G3-RT12`)."""
    c3b_dir = stage_root / "chamber_3b"
    scan_json = c3b_dir / "3b_emergence_scan.json"
    scan_sha = c3b_dir / "3b_emergence_scan.sha256"
    if not scan_json.is_file() or not scan_sha.is_file():
        raise ChamberOrderViolationError(
            f"Bloqueo G3-RT12 (Diodo 3B -> 3C): falta 3b_emergence_scan.json/.sha256 en '{c3b_dir}'."
        )
    exp = scan_sha.read_text(encoding="utf-8").strip().split()[0].lower()
    act = sha256_file(scan_json).lower()
    if exp != act:
        raise Gate3IntegrityError(
            f"Bloqueo G3-RT12: mutación detectada en 3b_emergence_scan.json ({exp} != {act})."
        )
    return json.loads(scan_json.read_text(encoding="utf-8"))


def _validate_single_source(src: Mapping[str, Any], idx_e: int) -> None:
    kind = str(src.get("source_kind", "")).strip()
    ident = str(src.get("identifier_or_url", "")).strip()
    title = str(src.get("title_or_description", "")).strip()

    if kind not in ALLOWED_SOURCE_KINDS:
        raise ReportProvenanceError(
            f"Bloqueo G3-RT13 (entrada {idx_e}): source_kind='{kind}' no permitido. "
            f"Permitidos: {sorted(ALLOWED_SOURCE_KINDS)}."
        )
    if not ident or not title:
        raise ReportProvenanceError(
            f"Bloqueo G3-RT13 (entrada {idx_e}): identifier_or_url y title_or_description son obligatorios."
        )
    if kind == "academic_doi" and not _DOI_RE.match(ident):
        raise ReportProvenanceError(
            f"Bloqueo G3-RT13 (entrada {idx_e}): DOI académico inválido '{ident}' (esperado '10.xxxx/...')."
        )
    if kind == "preprint_id" and not _PREPRINT_RE.match(ident):
        raise ReportProvenanceError(
            f"Bloqueo G3-RT13 (entrada {idx_e}): identificador preprint inválido '{ident}'."
        )
    if kind.endswith("_url") and not _HTTPS_URL_RE.match(ident):
        raise ReportProvenanceError(
            f"Bloqueo G3-RT13 (entrada {idx_e}): URL primaria '{ident}' debe ser https:// verificable."
        )


def validate_3c_triangulation_payload(
    payload: Mapping[str, Any],
    *,
    sealed_3a_verdicts: Mapping[str, Any],
) -> Dict[str, Any]:
    """Valida en memoria un diccionario `3c_context_triangulation` contra las reglas `G3-RT13`."""
    bad_top = FORBIDDEN_OVERRIDE_KEYS.intersection(payload.keys())
    if bad_top:
        raise ReportProvenanceError(
            f"Bloqueo G3-RT13: claves prohibidas de alteración matemática en 3C: {sorted(bad_top)}."
        )
    if bool(payload.get("modifies_3a_or_3b_math", False)):
        raise ReportProvenanceError("Bloqueo G3-RT13: Cámara 3C tiene prohibido modificar cifras de 3A/3B.")

    if not bool(payload.get("w_f8_parity_acknowledged", True)):
        raise ReportProvenanceError("Bloqueo SAFEGUARD-1 en 3C: w_f8_parity_acknowledged no puede ser False.")

    entries = payload.get("entries")
    if not isinstance(entries, list) or len(entries) == 0:
        raise ReportProvenanceError("Bloqueo G3-RT13: 'entries' en 3c_context_triangulation debe ser lista no vacía.")

    q_map_3a = sealed_3a_verdicts.get("questions", {})
    for idx_e, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise ReportProvenanceError(f"Bloqueo G3-RT13: entrada {idx_e} inválida.")
        bad_e = FORBIDDEN_OVERRIDE_KEYS.intersection(entry.keys())
        if bad_e:
            raise ReportProvenanceError(
                f"Bloqueo G3-RT13 (entrada {idx_e}): claves prohibidas de alteración: {sorted(bad_e)}."
            )

        q_ref = entry.get("question_ref")
        claimed_v = entry.get("claimed_3a_verdict")
        if q_ref and claimed_v is not None:
            q_key = str(q_ref).split("_")[0]
            real_v = q_map_3a.get(q_key, {}).get("verdict")
            if real_v is not None and str(claimed_v) != str(real_v):
                raise ReportProvenanceError(
                    f"Bloqueo G3-RT13 (entrada {idx_e}): intento de reetiquetar veredicto 3A de '{q_key}' "
                    f"('{real_v}' -> '{claimed_v}')."
                )

        sources = entry.get("convergent_or_contextual_sources")
        if not isinstance(sources, list) or len(sources) == 0:
            raise ReportProvenanceError(
                f"Bloqueo G3-RT13 (entrada {idx_e}): falta 'convergent_or_contextual_sources' verificable."
            )
        for src in sources:
            if not isinstance(src, dict):
                raise ReportProvenanceError(f"Bloqueo G3-RT13 (entrada {idx_e}): fuente mal formada.")
            _validate_single_source(src, idx_e)

        rivals = entry.get("rival_explanations_and_contradictions")
        if not isinstance(rivals, list) or len(rivals) == 0:
            raise ReportProvenanceError(
                f"Bloqueo G3-RT13 (entrada {idx_e}): columna anti-cherry-picking "
                "'rival_explanations_and_contradictions' vacía o ausente."
            )
        valid_rivals = [str(r).strip() for r in rivals if len(str(r).strip()) >= 12]
        if not valid_rivals:
            raise ReportProvenanceError(
                f"Bloqueo G3-RT13 (entrada {idx_e}): cada explicación rival debe ser sustantiva (>= 12 caracteres)."
            )

    return {
        "status": "PASS_3C_VALIDATED",
        "entries_validated": len(entries),
        "zero_3a_mutation": True,
    }


def validate_3c_triangulation_bundle(stage_root: Path) -> Dict[str, Any]:
    """Re-verifica hashes de `3A` y `3B`, y valida `chamber_3c/3c_context_triangulation.json`."""
    _ = verify_chamber_3a_seal_intact(stage_root)
    _ = verify_chamber_3b_seal_intact(stage_root)

    verdicts_3a = json.loads(
        (stage_root / "chamber_3a" / "3a_manifesto_verdicts.json").read_text(encoding="utf-8")
    )
    p_3c = stage_root / "chamber_3c" / "3c_context_triangulation.json"
    if not p_3c.is_file():
        raise ReportProvenanceError(f"No existe '{p_3c}' para validar la Cámara 3C.")
    payload_3c = json.loads(p_3c.read_text(encoding="utf-8"))
    out = validate_3c_triangulation_payload(payload_3c, sealed_3a_verdicts=verdicts_3a)
    out["triangulation_sha256"] = sha256_file(p_3c)
    return out
