"""Compilador programático tripartito de informes de `Gate 3` (`G3-RT10` y `SAFEGUARD-1`).

Garantiza **cero cifras empíricas escritas a mano** en la Parte I (`Cámara 3A`), verificando
cada literal decimal contra el conjunto exacto de valores serializados en `chamber_3a/*.json`.
"""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any, Dict, List, Mapping, Optional, Set

from politopus.gate3.chamber_3b_discovery import verify_chamber_3a_seal_intact
from politopus.gate3.chamber_3c_validator import (
    validate_3c_triangulation_bundle,
    verify_chamber_3b_seal_intact,
)
from politopus.gate3.exceptions import ReportProvenanceError
from politopus.io_utils import sha256_file, write_text_lf

_DECIMAL_TOKEN_RE = re.compile(r"(?<![A-Za-z0-9_])(-?\d+\.\d{2,})(?![A-Za-z0-9_.])")

# Constantes normativas fijas del protocolo congelado permitidas en encabezados explicativos
PROTOCOL_FIXED_DECIMALS: Set[str] = {
    "0.05",
    "0.050",
    "0.022",
    "0.028",
    "0.020",
    "0.017",
    "0.025",
    "0.035",
    "-0.035",
    "0.10",
    "0.30",
    "0.35",
    "0.85",
    "1.65",
    "75.0",
    "0.0002",
}


def _collect_allowed_decimal_strings(obj: Any, out: Set[str]) -> None:
    if isinstance(obj, bool) or obj is None:
        return
    if isinstance(obj, float):
        for dec in (2, 3, 4, 5, 6):
            out.add(f"{obj:.{dec}f}")
        out.add(str(obj))
    elif isinstance(obj, dict):
        for v in obj.values():
            _collect_allowed_decimal_strings(v, out)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _collect_allowed_decimal_strings(v, out)


def verify_parte_i_numeric_provenance(
    parte_i_markdown: str,
    *,
    allowed_3a_payloads: List[Mapping[str, Any]],
) -> None:
    """
    Escanea todo literal decimal en `Parte I` (`Cámara 3A`) y lanza `ReportProvenanceError` (`G3-RT10`)
    si aparece cualquier número decimal empírico no respaldado por los JSON sellados de `3A`.
    """
    allowed: Set[str] = set(PROTOCOL_FIXED_DECIMALS)
    for p in allowed_3a_payloads:
        _collect_allowed_decimal_strings(p, allowed)

    unbacked: List[str] = []
    for match in _DECIMAL_TOKEN_RE.finditer(parte_i_markdown):
        tok = match.group(1)
        if tok not in allowed:
            unbacked.append(tok)

    if unbacked:
        raise ReportProvenanceError(
            f"Bloqueo G3-RT10: cifras decimales sin respaldo en los JSON sellados de 3A detectadas en Parte I: "
            f"{sorted(set(unbacked))[:10]}."
        )


def render_parte_i_from_3a(
    *,
    receipt_3a: Mapping[str, Any],
    spells_3a: Mapping[str, Any],
    fdr_3a: Mapping[str, Any],
    verdicts_3a: Mapping[str, Any],
) -> str:
    w_parity = verdicts_3a.get("interpretive_safeguards", {}).get("W-F8-PARITY", {})
    qs = verdicts_3a.get("questions", {})

    lines: List[str] = [
        "## PARTE_I_EVIDENCIA_MATEMATICA_CONFIRMATORIA_3A",
        "",
        f"- **Etapa:** `{receipt_3a.get('stage_id')}` (`scope = {receipt_3a.get('scope')}`)",
        f"- **SHA-256 Prerregistro:** `{receipt_3a.get('prereg_sha256')}`",
        f"- **Tensores `RC` evaluados:** `{spells_3a.get('n_primary_rc_spells')}` | "
        f"**Tensores `R2` auditados:** `{spells_3a.get('n_sensitivity_r2_spells')}` | "
        f"**Archivos no-USA abiertos:** `{receipt_3a.get('non_usa_files_opened_count')}`",
        f"- **Registro `underpowered_registry` exclusivo de `F1` (`SAFEGUARD-3`):** `{fdr_3a.get('underpowered_count')}`",
        "",
        "### 1.1 Veredictos Simétricos del Manifiesto (`Cámara 3A`)",
        "",
        "| Pregunta | Estado | Veredicto Confirmatorio |",
        "| :--- | :--- | :--- |",
    ]
    for qk in ("Q1", "Q2", "Q3", "Q4", "Q5"):
        qd = qs.get(qk, {})
        lines.append(
            f"| `{qd.get('question_id', qk)}` | `{qd.get('status', 'N/A')}` | **`{qd.get('verdict', 'N/A')}`** |"
        )

    lines.extend(
        [
            "",
            "### 1.2 Cláusula Hermenéutica Obligatoria `W-F8-PARITY` (`SAFEGUARD-1`)",
            "",
            f"> **Salvaguarda `{w_parity.get('id', 'W-F8-PARITY')}` (`PLANE_REGISTRY_V12` intacto):** "
            f"{w_parity.get('mandatory_3a_3c_rule', '')}",
            "",
            "### 1.3 Tabla Maestra de Series Primarias (`Cámara 3A`)",
            "",
            "| Tensor ID | Familia | Diseño | `N` | `Span (yr)` | `p_GLS (BC)` | `q_BH (F1)` | Estado `F1` |",
            "| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- |",
        ]
    )
    for sp in spells_3a.get("spells", []):
        q_str = f"{float(sp['f1_q_value_bh']):.6f}" if sp.get("f1_q_value_bh") is not None else "UNDERPOWERED_F1"
        lines.append(
            f"| `{sp['tensor_id']}` | `{sp['family']}` | `{sp['design_id']}` | {int(sp['n_obs'])} | "
            f"{float(sp['span_yr']):.4f} | {float(sp['p_gls_bc']):.6f} | `{q_str}` | `{sp['f1_epistemic_status']}` |"
        )

    parte_i_text = "\n".join(lines) + "\n"
    verify_parte_i_numeric_provenance(
        parte_i_text,
        allowed_3a_payloads=[receipt_3a, spells_3a, fdr_3a, verdicts_3a],
    )
    return parte_i_text


def compile_stage_report(
    stage_root: Path,
    *,
    scope: str,
    injected_parte_i_override_for_test: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Re-verifica los sellos `.sha256` de `3A` y `3B`, valida `3C` si está presente (`G3-RT13`),
    comprueba procedencia numérica estricta de la Parte I (`G3-RT10`) y emite `INFORME_STAGE1_USA.md`
    (o `INFORME_STAGE2_GLOBAL.md`).
    """
    receipt_3a = verify_chamber_3a_seal_intact(stage_root)
    scan_3b = verify_chamber_3b_seal_intact(stage_root)

    c3a_dir = stage_root / "chamber_3a"
    spells_3a = json.loads((c3a_dir / "3a_spell_results.json").read_text(encoding="utf-8"))
    fdr_3a = json.loads((c3a_dir / "3a_fdr_ledger.json").read_text(encoding="utf-8"))
    verdicts_3a = json.loads((c3a_dir / "3a_manifesto_verdicts.json").read_text(encoding="utf-8"))

    if injected_parte_i_override_for_test is not None:
        verify_parte_i_numeric_provenance(
            injected_parte_i_override_for_test,
            allowed_3a_payloads=[receipt_3a, spells_3a, fdr_3a, verdicts_3a],
        )
        parte_i = injected_parte_i_override_for_test
    else:
        parte_i = render_parte_i_from_3a(
            receipt_3a=receipt_3a,
            spells_3a=spells_3a,
            fdr_3a=fdr_3a,
            verdicts_3a=verdicts_3a,
        )

    # Parte II: Cámara 3B (siempre etiquetada HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS)
    f8_exp = scan_3b.get("module_3b6_w_f8_parity_exploration", {})
    lines_ii: List[str] = [
        "## PARTE_II_DESCUBRIMIENTO_DINAMICO_Y_ANOMALIAS_3B",
        "",
        f"> **Etiqueta Epistémica Obligatoria:** `{scan_3b.get('mandatory_epistemic_label')}`",
        "",
        "### 2.1 Top-5 Descriptivo de Acoplamientos Cruzados (`3B.1`)",
        "",
    ]
    for row in scan_3b.get("module_3b1_cross_couplings", {}).get("descriptive_top_5", []):
        lines_ii.append(
            f"- `{row['pair_id']}`: `|CCF| = {row['max_abs_ccf']:.5f}`, `MI = {row['max_gaussian_copula_mi_nats']:.5f}`, "
            f"`q_exp = {row['q_exploratory']:.6f}` (`passes_q_exploratory_010 = {row['passes_q_exploratory_010']}`)"
        )
    lines_ii.extend(
        [
            "",
            "### 2.2 Exploración de Paridad Homogénea `W-F8-PARITY` (`3B.6`, `SAFEGUARD-1`)",
            "",
            f"- Estado: `{f8_exp.get('status', 'N/A')}` | "
            f"`L_z` primario cancelado: `{f8_exp.get('primary_cancelled_lz', 'N/A')}` | "
            f"`L_z` homogéneo `(I_exec * A_t, D_t)`: `{f8_exp.get('homogeneous_signed_approval_lz', 'N/A')}` "
            f"(`p = {f8_exp.get('homogeneous_signed_approval_chirality_p', 'N/A')}`)",
            "",
        ]
    )
    hyp_3b_path = stage_root / "chamber_3b" / "3b_emergent_hypotheses.json"
    if hyp_3b_path.is_file():
        hyp_data = json.loads(hyp_3b_path.read_text(encoding="utf-8"))
        for h_item in hyp_data.get("emergent_hypotheses", []):
            lines_ii.append(f"- Hipótesis candidata `{h_item.get('id')}`: {h_item.get('statement')}")
        lines_ii.append("")

    # Parte III: Cámara 3C (valida G3-RT13 si 3c_context_triangulation.json existe)
    p_3c = stage_root / "chamber_3c" / "3c_context_triangulation.json"
    lines_iii: List[str] = ["## PARTE_III_TRIANGULACION_HISTORICA_Y_BIBLIOGRAFICA_3C", ""]
    validated_3c = False
    if p_3c.is_file():
        _ = validate_3c_triangulation_bundle(stage_root)
        validated_3c = True
        data_3c = json.loads(p_3c.read_text(encoding="utf-8"))
        lines_iii.append("| Hallazgo / Fecha | Fuentes Verificables (`DOI` / `URL` Primaria) | Explicaciones Rivales y Contradicciones |")
        lines_iii.append("| :--- | :--- | :--- |")
        for ent in data_3c.get("entries", []):
            srcs = "; ".join(
                f"{s['source_kind']}: {s['identifier_or_url']}" for s in ent["convergent_or_contextual_sources"]
            )
            rivs = "; ".join(str(r) for r in ent["rival_explanations_and_contradictions"])
            lines_iii.append(f"| `{ent.get('target_id', 'item')}` | {srcs} | {rivs} |")
    else:
        lines_iii.append("_Pendiente de síntesis contextual externa (`3c_context_triangulation.json` no depositado aún)._")

    report_name = "INFORME_STAGE1_USA.md" if scope == "usa-only" else "INFORME_STAGE2_GLOBAL.md"
    title = (
        "# Informe Tripartito `Gate 3 — Stage 1: USA Pilot` (`v1.3.2`)\n\n"
        if scope == "usa-only"
        else "# Informe Tripartito `Gate 3 — Stage 2: Global Confirmatory Contrast` (`v1.3.2`)\n\n"
    )
    full_md = title + parte_i + "\n" + "\n".join(lines_ii) + "\n" + "\n".join(lines_iii) + "\n"
    report_path = stage_root / report_name
    write_text_lf(report_path, full_md)
    report_sha = sha256_file(report_path)
    write_text_lf(report_path.with_suffix(".sha256"), f"{report_sha}  {report_name}\n")

    return {
        "report_path": str(report_path),
        "report_sha256": report_sha,
        "validated_3c": validated_3c,
    }
