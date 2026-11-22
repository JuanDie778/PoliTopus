"""Generador determinista de docs/DATA_CATALOG.md desde metadatos JSON y SourceSpec v1.1."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Sequence

from etl.core.io import write_text_lf


def render_data_catalog_md(
    *,
    sources: Sequence[Any],
    raw_manifest: Dict[str, Any],
    staging_summary: Dict[str, Any],
    out_path: Path,
) -> str:
    """Renderiza `docs/DATA_CATALOG.md` 100% desde registros declarativos y manifiestos JSON."""
    raw_by_id = {e["source_id"]: e for e in raw_manifest.get("sources", [])}

    lines = [
        "# Catálogo Oficial de Fuentes, Licencias y Variables (`Gate 1 — v1.2a + v1.2b`)",
        "",
        "> **Trazabilidad:** Documento generado automáticamente desde `etl/core/registry.py`, `data/raw/gate1_raw_manifest.json` y `data/staging/gate1_staging_manifest.json` (`DATA_QUALITY_SPEC.md v1.2` §3.1 y §5).",
        "> **Cláusula ShareAlike (`CC BY-SA 4.0`):** Cualquier artefacto derivado público que integre series de **V-Dem / V-Party** o **ParlGov** debe distribuirse bajo licencia compatible `CC BY-SA 4.0` con atribución explícita.",
        "",
        "---",
        "",
        "## 1. Matriz de Fuentes, Estado de Ingesta, Clase Causal y Licencias",
        "",
        "| `source_id` | Reloj | Clase (`M4`) | `ideology_kind` | `step_hold` | Acceso | Estado Real | Bytes | SHA-256 (12c) | Licencia |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | ---: | :---: | :--- |",
    ]

    for sp in sources:
        r_entry = raw_by_id.get(sp.source_id, {})
        st = r_entry.get("status", "not_checked")
        b_cnt = int(r_entry.get("bytes", 0) or 0)
        sha_short = str(r_entry.get("sha256") or "—")[:12]
        lines.append(
            f"| `{sp.source_id}` | `{sp.clock}` | `{sp.causal_class}` | `{sp.ideology_kind}` | "
            f"`{sp.step_hold_by_design}` | `{sp.access_mode}` | **{st}** | {b_cnt:,} | `{sha_short}` | {sp.license_short} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 2. Fichas Documentales, Convención de Signo y Citas Canónicas",
            "",
        ]
    )

    for sp in sources:
        r_entry = raw_by_id.get(sp.source_id, {})
        st_cov = staging_summary.get("by_source", {}).get(sp.source_id, {})
        lines.extend(
            [
                f"### `{sp.source_id}` — {sp.title}",
                f"- **URL / Origen:** {sp.url}",
                f"- **Reloj y Brecha Máxima (`M2`):** `{sp.clock}` (`Gap_Limit = {sp.gap_limit_yr}` años)",
                f"- **Clasificación Causal (`M4`) e Ideología:** `Tipo {sp.causal_class}` · `ideology_kind = {sp.ideology_kind}` · `step_hold_by_design = {sp.step_hold_by_design}`",
                f"- **Justificación Causal:** {sp.causal_note}",
                f"- **Orientación de Escala y Signo:** {sp.scale_and_sign_note}",
                f"- **Licencia y Redistribución:** {sp.license_full}",
                f"- **Cita Académica Oficial:** {sp.citation}",
                f"- **Estado en Disco (`data/raw/`):** `{r_entry.get('status', 'N/A')}` (`{r_entry.get('local_relpath') or 'sin archivo local'}`)",
            ]
        )
        if st_cov:
            lines.append(
                f"- **Cobertura Extraída en Staging:** `{st_cov.get('countries_n', 0)}` países · "
                f"`{st_cov.get('rows_n', 0):,}` filas · años `{st_cov.get('year_min', 'N/A')}–{st_cov.get('year_max', 'N/A')}`"
            )
        lines.append("")

    return write_text_lf(out_path, "\n".join(lines))
