"""Validador `3C` y compilador programático de `INFORME_STAGE2_GLOBAL.md` (`v2.0.2`).

Cero `pandas`, cero `pyarrow`, cero `etl`.

Cumple estrictamente (`G3-V2-RT12` y `G3-V2-RT13`):
  1. Re-verifica los sellos `.sha256` de `3A` y `3B` antes de validar `3C` o compilar.
  2. Exige en `3c_context_triangulation.json` fuentes con `DOI` (`10.xxxx/...`) o `URL` `https://`
     institucional/legislativa/hemerográfica y columna anti-*cherry-picking*
     `rival_explanations_and_contradictions` sustantiva (`>= 12` caracteres), bloqueando cualquier
     intento de alterar veredictos o `p`/`q`-valores de `3A` (`ReportProvenanceError`).
  3. Garantiza **cero decimales empíricos escritos a mano** en la Parte I (`verify_parte_i_v2_numeric_provenance`).
"""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any, Dict, List, Mapping, Optional, Set

from politopus.gate3.chamber_3c_validator import ALLOWED_SOURCE_KINDS, FORBIDDEN_OVERRIDE_KEYS
from politopus.gate3.report_builder import PROTOCOL_FIXED_DECIMALS
from politopus.gate3_v2.chamber_3b_v2 import verify_chamber_3a_v2_seal_intact
from politopus.gate3_v2.exceptions_v2 import (
    ChamberOrderViolationError,
    Gate3V2IntegrityError,
    ReportProvenanceError,
)
from politopus.io_utils import sha256_file, write_text_lf

_DECIMAL_TOKEN_RE = re.compile(r"(?<![A-Za-z0-9_.])(-?\d+\.\d{2,})(?![A-Za-z0-9_]|(?:\.\d))")
_DOI_RE = re.compile(r"^10\.\d{4,9}/\S+$")
_PREPRINT_RE = re.compile(r"^(arXiv:\d{4}\.\d{4,5}(v\d+)?|PMID:\d+|PMC\d+|10\.\d{4,9}/\S+)$", re.IGNORECASE)
_HTTPS_URL_RE = re.compile(r"^https://[A-Za-z0-9.-]+\.[A-Za-z]{2,}(/\S*)?$")

PROTOCOL_FIXED_DECIMALS_V2: Set[str] = set(PROTOCOL_FIXED_DECIMALS) | {
    "0.25",
    "0.65",
    "0.75",
    "-0.75",
    "0.052",
    "3.00",
    "8.00",
}


def verify_chamber_3b_v2_seal_intact(stage_root: Path) -> Dict[str, Any]:
    c3b_dir = stage_root / "chamber_3b"
    scan_json = c3b_dir / "3b_emergence_scan.json"
    scan_sha = c3b_dir / "3b_emergence_scan.sha256"
    if not scan_json.is_file() or not scan_sha.is_file():
        raise ChamberOrderViolationError(
            f"Bloqueo G3-V2-RT12 (Diodo 3B -> 3C): falta 3b_emergence_scan.json/.sha256 en '{c3b_dir}'."
        )
    exp = scan_sha.read_text(encoding="utf-8").strip().split()[0].lower()
    act = sha256_file(scan_json).lower()
    if exp != act:
        raise Gate3V2IntegrityError(
            f"Bloqueo G3-V2-RT12: mutación detectada en 3b_emergence_scan.json ({exp[:12]} != {act[:12]})."
        )
    return json.loads(scan_json.read_text(encoding="utf-8"))


def _collect_allowed_decimals(obj: Any, out: Set[str]) -> None:
    if isinstance(obj, bool) or obj is None:
        return
    if isinstance(obj, float):
        for dec in (2, 3, 4, 5, 6):
            out.add(f"{obj:.{dec}f}")
        out.add(str(obj))
    elif isinstance(obj, dict):
        for v in obj.values():
            _collect_allowed_decimals(v, out)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _collect_allowed_decimals(v, out)


def verify_parte_i_v2_numeric_provenance(
    parte_i_markdown: str,
    *,
    allowed_3a_payloads: Sequence[Mapping[str, Any]],
) -> None:
    """Lanza `ReportProvenanceError` (`G3-V2-RT13`) ante cualquier decimal empírico no respaldado por `3A`."""
    allowed: Set[str] = set(PROTOCOL_FIXED_DECIMALS_V2)
    for p in allowed_3a_payloads:
        _collect_allowed_decimals(p, allowed)

    unbacked: List[str] = []
    for match in _DECIMAL_TOKEN_RE.finditer(parte_i_markdown):
        tok = match.group(1)
        if tok not in allowed:
            unbacked.append(tok)

    if unbacked:
        raise ReportProvenanceError(
            f"Bloqueo G3-V2-RT13: decimales sin respaldo en los JSON sellados de 3A detectados en Parte I: "
            f"{sorted(set(unbacked))[:10]}."
        )


def validate_3c_v2_triangulation_payload(
    payload: Mapping[str, Any],
    *,
    sealed_3a_verdicts: Mapping[str, Any],
) -> Dict[str, Any]:
    """Valida `3c_context_triangulation.json` en `Stage 2 Global` (`G3-V2-RT13`)."""
    bad_top = FORBIDDEN_OVERRIDE_KEYS.intersection(payload.keys())
    if bad_top:
        raise ReportProvenanceError(f"Bloqueo G3-V2-RT13: claves prohibidas en 3C: {sorted(bad_top)}.")
    if bool(payload.get("modifies_3a_or_3b_math", False)):
        raise ReportProvenanceError("Bloqueo G3-V2-RT13: 3C no puede modificar la matemática de 3A/3B.")

    entries = payload.get("entries")
    if not isinstance(entries, list) or len(entries) == 0:
        raise ReportProvenanceError("Bloqueo G3-V2-RT13: 'entries' en 3C debe ser una lista no vacía.")

    q_map_3a = sealed_3a_verdicts.get("questions", {})
    for idx_e, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise ReportProvenanceError(f"Bloqueo G3-V2-RT13: entrada {idx_e} inválida.")
        bad_e = FORBIDDEN_OVERRIDE_KEYS.intersection(entry.keys())
        if bad_e:
            raise ReportProvenanceError(f"Bloqueo G3-V2-RT13 (entrada {idx_e}): claves prohibidas {sorted(bad_e)}.")

        q_ref = entry.get("question_ref")
        claimed_v = entry.get("claimed_3a_verdict")
        if q_ref and claimed_v is not None:
            q_str = str(q_ref)
            q_entry = q_map_3a.get(q_str) or q_map_3a.get(f"{q_str.split('_')[0]}_GLOBAL", {})
            real_v = q_entry.get("verdict")
            if real_v is not None and str(claimed_v) != str(real_v):
                raise ReportProvenanceError(
                    f"Bloqueo G3-V2-RT13 (entrada {idx_e}): intento de alterar veredicto 3A de '{q_str}' "
                    f"('{real_v}' -> '{claimed_v}')."
                )

        sources = entry.get("convergent_or_contextual_sources")
        if not isinstance(sources, list) or len(sources) == 0:
            raise ReportProvenanceError(f"Bloqueo G3-V2-RT13 (entrada {idx_e}): falta lista de fuentes verificables.")
        for src in sources:
            if not isinstance(src, dict):
                raise ReportProvenanceError(f"Bloqueo G3-V2-RT13 (entrada {idx_e}): fuente mal formada.")
            kind = str(src.get("source_kind", "")).strip()
            ident = str(src.get("identifier_or_url", "")).strip()
            title = str(src.get("title_or_description", "")).strip()
            if kind not in ALLOWED_SOURCE_KINDS or not ident or not title:
                raise ReportProvenanceError(
                    f"Bloqueo G3-V2-RT13 (entrada {idx_e}): fuente incompleta o source_kind='{kind}' inválido."
                )
            if kind == "academic_doi" and not _DOI_RE.match(ident):
                raise ReportProvenanceError(f"Bloqueo G3-V2-RT13 (entrada {idx_e}): DOI inválido '{ident}'.")
            if kind == "preprint_id" and not _PREPRINT_RE.match(ident):
                raise ReportProvenanceError(f"Bloqueo G3-V2-RT13 (entrada {idx_e}): preprint_id inválido '{ident}'.")
            if kind.endswith("_url") and not _HTTPS_URL_RE.match(ident):
                raise ReportProvenanceError(f"Bloqueo G3-V2-RT13 (entrada {idx_e}): URL debe ser https:// ('{ident}').")

        rivals = entry.get("rival_explanations_and_contradictions")
        if not isinstance(rivals, list) or not [r for r in rivals if len(str(r).strip()) >= 12]:
            raise ReportProvenanceError(
                f"Bloqueo G3-V2-RT13 (entrada {idx_e}): falta columna sustantiva 'rival_explanations_and_contradictions'."
            )

    return {"status": "PASS_3C_V2_VALIDATED", "entries_validated": len(entries)}


def render_parte_i_stage2_from_3a(
    *,
    receipt_3a: Mapping[str, Any],
    spells_3a: Mapping[str, Any],
    fdr_3a: Mapping[str, Any],
    verdicts_3a: Mapping[str, Any],
    usa_bench_3a: Mapping[str, Any],
) -> str:
    qs = verdicts_3a.get("questions", {})
    lines: List[str] = [
        "## PARTE_I_EVIDENCIA_MATEMATICA_CONFIRMATORIA_3A_GLOBAL",
        "",
        f"- **Etapa:** `{receipt_3a.get('stage_id')}` (`USA` excluido de `BH-FDR`: `{receipt_3a.get('usa_excluded_from_stage2_fdr')}`)",
        f"- **SHA-256 Prerregistro:** `{receipt_3a.get('prereg_sha256')}`",
        f"- **Países vírgenes evaluados en `F1`:** `{spells_3a.get('n_primary_f1_countries')}` | "
        f"**Registro `underpowered_registry` (`SAFEGUARD-3`):** `{fdr_3a.get('underpowered_count')}`",
        "",
        "### 1.1 Veredictos Simétricos de `Stage 2 Global` (`Q1_GLOBAL .. Q6_GLOBAL`)",
        "",
        "| Pregunta | Estado | Veredicto Confirmatorio |",
        "| :--- | :--- | :--- |",
    ]
    for qk in ("Q1_GLOBAL", "Q2_GLOBAL", "Q3_GLOBAL", "Q4_GLOBAL", "Q5_GLOBAL", "Q6_GLOBAL"):
        qd = qs.get(qk, {})
        lines.append(f"| `{qk}` | `{qd.get('status', 'N/A')}` | **`{qd.get('verdict', 'N/A')}`** |")

    lines.extend(
        [
            "",
            "### 1.2 Relojes Primarios por País Virgen (`47` Países, `0` `USA`)",
            "",
            "| País | Tensor ID | Familia | Diseño | `N` | `Span (yr)` | `p_GLS (BC)` | `q_BH (F1)` | Estado Epistémico |",
            "| :--- | :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- |",
        ]
    )
    for sp in spells_3a.get("spells", []):
        q_str = f"{float(sp['f1_q_value_bh']):.6f}" if sp.get("f1_q_value_bh") is not None else "UNDERPOWERED_F1"
        lines.append(
            f"| `{sp['country_iso3']}` | `{sp['tensor_id']}` | `{sp['family']}` | `{sp['design_id']}` | "
            f"{int(sp['n_obs'])} | {float(sp['span_yr']):.4f} | {float(sp['p_gls_bc']):.6f} | "
            f"`{q_str}` | `{sp['f1_epistemic_status']}` |"
        )

    lines.extend(
        [
            "",
            "### 1.3 Benchmark Post-Stage 1 Aislado (`USA` — `BENCHMARK_CALIBRADO_POST_STAGE1`)",
            "",
            f"- Rol epistémico: `{usa_bench_3a.get('epistemic_role')}` (`included_in_stage2_fdr = {usa_bench_3a.get('included_in_stage2_fdr')}`)",
            f"- Tensores benchmark auditados: `{usa_bench_3a.get('n_tensors_evaluated')}`",
            "",
        ]
    )

    parte_i_text = "\n".join(lines) + "\n"
    verify_parte_i_v2_numeric_provenance(
        parte_i_text,
        allowed_3a_payloads=[receipt_3a, spells_3a, fdr_3a, verdicts_3a, usa_bench_3a],
    )
    return parte_i_text


def compile_stage2_global_report(
    stage_root: Path,
    *,
    injected_parte_i_override_for_test: Optional[str] = None,
) -> Dict[str, Any]:
    """Compila y sella `INFORME_STAGE2_GLOBAL.md` tras verificar `3A`, `3B` y `3C`."""
    receipt_3a = verify_chamber_3a_v2_seal_intact(stage_root)
    scan_3b = verify_chamber_3b_v2_seal_intact(stage_root)

    c3a_dir = stage_root / "chamber_3a"
    spells_3a = json.loads((c3a_dir / "3a_spell_results.json").read_text(encoding="utf-8"))
    fdr_3a = json.loads((c3a_dir / "3a_fdr_ledger.json").read_text(encoding="utf-8"))
    verdicts_3a = json.loads((c3a_dir / "3a_manifesto_verdicts.json").read_text(encoding="utf-8"))
    usa_bench_3a = json.loads((c3a_dir / "3a_usa_post_stage1_benchmark.json").read_text(encoding="utf-8"))

    if injected_parte_i_override_for_test is not None:
        verify_parte_i_v2_numeric_provenance(
            injected_parte_i_override_for_test,
            allowed_3a_payloads=[receipt_3a, spells_3a, fdr_3a, verdicts_3a, usa_bench_3a],
        )
        parte_i = injected_parte_i_override_for_test
    else:
        parte_i = render_parte_i_stage2_from_3a(
            receipt_3a=receipt_3a,
            spells_3a=spells_3a,
            fdr_3a=fdr_3a,
            verdicts_3a=verdicts_3a,
            usa_bench_3a=usa_bench_3a,
        )

    m3b6 = scan_3b.get("module_3b6_downgraded_approval_pairs", {})
    lines_ii: List[str] = [
        "## PARTE_II_DESCUBRIMIENTO_DINAMICO_Y_PARES_DEGRADADOS_3B",
        "",
        f"> **Etiqueta Epistémica Obligatoria:** `{scan_3b.get('mandatory_epistemic_label')}`",
        "",
        f"- **Plano primario `EAD` en `3B.6`:** `{m3b6.get('ead_primary_plane')}` "
        f"(sensibilidad suavizada: `{m3b6.get('ead_smoothed_sensitivity_plane')}`)",
        f"- **Series `EAD` evaluadas en `3B.6`:** `{len(m3b6.get('ead_dyad_records', []))}` | "
        f"**Series `EXEC_APPROVAL` evaluadas en `3B.6`:** `{len(m3b6.get('exec_approval_records', []))}`",
        "",
    ]

    p_3c = stage_root / "chamber_3c" / "3c_context_triangulation.json"
    lines_iii: List[str] = ["## PARTE_III_TRIANGULACION_HISTORICA_Y_BIBLIOGRAFICA_3C", ""]
    validated_3c = False
    if p_3c.is_file():
        data_3c = json.loads(p_3c.read_text(encoding="utf-8"))
        _ = validate_3c_v2_triangulation_payload(data_3c, sealed_3a_verdicts=verdicts_3a)
        validated_3c = True
        lines_iii.append("| Hallazgo | Fuentes (`DOI` / `URL` `https://`) | Explicaciones Rivales |")
        lines_iii.append("| :--- | :--- | :--- |")
        for ent in data_3c.get("entries", []):
            srcs = "; ".join(
                f"{s['source_kind']}: {s['identifier_or_url']}" for s in ent["convergent_or_contextual_sources"]
            )
            rivs = "; ".join(str(r) for r in ent["rival_explanations_and_contradictions"])
            lines_iii.append(f"| `{ent.get('target_id', 'item')}` | {srcs} | {rivs} |")
    else:
        lines_iii.append("_Pendiente de síntesis contextual externa (`3c_context_triangulation.json` no depositado aún)._")

    report_name = "INFORME_STAGE2_GLOBAL.md"
    full_md = (
        "# Informe Tripartito `Gate 3 — Stage 2: Global Confirmatory Contrast` (`v2.0.3`)\n\n"
        + parte_i
        + "\n"
        + "\n".join(lines_ii)
        + "\n"
        + "\n".join(lines_iii)
        + "\n"
    )
    report_path = stage_root / report_name
    write_text_lf(report_path, full_md)
    rep_sha = sha256_file(report_path)
    write_text_lf(report_path.with_suffix(".sha256"), f"{rep_sha}  {report_name}\n")

    return {
        "report_path": str(report_path),
        "report_sha256": rep_sha,
        "validated_3c": validated_3c,
    }
