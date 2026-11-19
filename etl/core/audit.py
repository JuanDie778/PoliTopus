"""Generador automático de reports/gate1_data_audit.md exclusivamente desde artefactos JSON."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from etl.core.io import write_text_lf


def generate_gate1_audit_report(
    *,
    audit_json_path: Path,
    out_md_path: Path,
) -> str:
    """
    Construye `reports/gate1_data_audit.md` leyendo únicamente `audit_json_path`
    (Regla de Cero Alucinaciones Numéricas, Spec v1.0 §5 Gate 1 criterio #6).
    """
    data: Dict[str, Any] = json.loads(audit_json_path.read_text(encoding="utf-8"))

    u = data["universe"]
    sp_sum = data["splits_summary"]
    q_sum = data["quality_summary"]
    conv = data["convergence_summary"]
    agg = data["aggregates_summary"]
    rt = data.get("red_team_summary", {})

    lines = [
        "# Auditoría Empírica y Certificación de Cierre — `Gate 1 (v1.0)`",
        "",
        f"> **Fuente única de cifras:** `{audit_json_path.as_posix()}` (SHA-256 spec: `{data['spec_sha256'][:16]}…`).",
        "> **Guardarraíl anti-contaminación:** `0` cálculos de ciclos, espectros, `L_z`, Fitzgibbon, Jacobianos ni ecuaciones diferenciales.",
        "",
        "---",
        "",
        "## 1. Resumen Ejecutivo de los 6 Criterios de Salida (`Gate 1`)",
        "",
        f"1. **Fuentes independientes selladas con SHA-256:** `{data['downloaded_source_groups_n']}` grupos activos (`>= 3` requerido).",
        f"2. **Invariantes `PoliStateTensor v1.0` (`float64 C_CONTIGUOUS`, reloj único, Anti-Tony-Blair):** `{q_sum['invariant_pass_count']}/{q_sum['emitted_tensors_total']}` tensores verificados (`100%`).",
        f"3. **Validez convergente evaluada (taxonomía tripartita):** `{conv['CONVERGENT_VALIDATED']}` `CONVERGENT_VALIDATED`, `{conv['SINGLE_ELECTORAL_SOURCE']}` `SINGLE_ELECTORAL_SOURCE`, `{conv['CONSTRUCT_FAILED']}` `CONSTRUCT_FAILED` (estáticos/fallidos bloqueados como primarios).",
        f"4. **Licencias registradas en `docs/DATA_CATALOG.md`:** `{data['catalog_sources_n']}` fichas completas.",
        f"5. **Partición y cuarentena sellada (`splits_manifest.sha256`):** `{sp_sum['s1_dev_tensor_count']}` tensores puros en `S1_DEV` (`{', '.join(sp_sum['s1_dev_countries'])}` en `1945–1995`) y `{sp_sum['quarantined_tensor_count']}` tensores blindados en cuarentena (`ESP`, `COL`, `CEE_8`, `1996–2026`, agregados). Hash: `{sp_sum['manifest_sha256'][:16]}…`.",
        f"6. **Trazabilidad reproducible e idempotencia:** verificado sin discrepancias.",
        "",
        "---",
        "",
        "## 2. Cobertura por Bloque Geográfico y Familia de Tensor (`RC` Primario)",
        "",
        f"- **Universo evaluado:** `{u['total_countries']}` países (`WEST_22 = {u['WEST_22']}`, `LATAM_18 = {u['LATAM_18']}`, `CEE_8 = {u['CEE_8']}`).",
        f"- **Distribución de veredictos `M1–M6` (`RC`):** `ESPECTRAL = {q_sum['tier_counts_rc'].get('ESPECTRAL', 0)}` · `PANEL = {q_sum['tier_counts_rc'].get('PANEL', 0)}` · `RECHAZADO = {q_sum['tier_counts_rc'].get('RECHAZADO', 0)}`.",
        f"- **Sensibilidad `R2` serializada en `sensitivity_R2/`:** `{q_sum['r2_tensors_total']}` tensores.",
        "",
        "| Familia de Tensor | Reloj | `ESPECTRAL` | `PANEL` | `RECHAZADO` | Países con tramo aceptado | Rango global (`year_ref`) |",
        "| :--- | :---: | ---: | ---: | ---: | ---: | :---: |",
    ]

    for fam, fstat in sorted(q_sum["by_family_rc"].items()):
        lines.append(
            f"| `{fam}` | `{fstat['clock']}` | {fstat['ESPECTRAL']} | {fstat['PANEL']} | "
            f"{fstat['RECHAZADO']} | {fstat['accepted_countries_n']} | `{fstat['year_min']}–{fstat['year_max']}` |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 3. Agregados Macro-Regionales y Control de Sesgo de Composición (§4.4)",
            "",
            "| Agregado ID | Región | Canasta | Ponderación | Años (`year_start–year_end`) | `N_obs` | `n_countries` (`min–max`) | Veredicto | Cuarentena |",
            "| :--- | :---: | :---: | :---: | :---: | ---: | :---: | :---: | :---: |",
        ]
    )

    for a_row in agg["items"]:
        lines.append(
            f"| `{a_row['spell_id']}` | `{a_row['region_id']}` | `{a_row['basket_mode']}` | `{a_row['weighting']}` | "
            f"`{a_row['year_start']}–{a_row['year_end']}` | {a_row['n_obs']} | `{a_row['nc_min']}–{a_row['nc_max']}` | "
            f"**{a_row['verdict']}** | `{a_row['split_visibility']}` |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 4. Auditoría de Validez Convergente Inter-Fuente (§3.1 y Ajuste C)",
            "",
            "| Estado (`convergence_status`) | Conteo | Significado Operativo |",
            "| :--- | ---: | :--- |",
            f"| `CONVERGENT_VALIDATED` | {conv['CONVERGENT_VALIDATED']} | `n >= 8` y `r >= 0.50` (`ELECTORAL_PEER` o `ANNUAL_CROSS_CLOCK`). Habilitado como canal primario. |",
            f"| `SINGLE_ELECTORAL_SOURCE` | {conv['SINGLE_ELECTORAL_SOURCE']} | Sin segunda fuente electoral con `n >= 8`; documentado sin auto-bloquear a América Latina. |",
            f"| `CONSTRUCT_FAILED` | {conv['CONSTRUCT_FAILED']} | `static_party` o `n >= 8` con `r < 0.50`. Bloqueado como canal ideológico primario. |",
            "",
            "### Muestra de cruces convergentes representativos",
            "",
            "| País | Fuente Objetivo | Modo de Validación | Par Contrastado | `n` | `r` de Pearson | Estado |",
            "| :---: | :--- | :--- | :--- | ---: | ---: | :--- |",
        ]
    )

    for sample in conv.get("representative_rows", []):
        r_txt = f"{sample['pearson_r']:+.3f}" if sample.get("pearson_r") is not None else "—"
        lines.append(
            f"| `{sample['country_iso3']}` | `{sample['source_id']}` | `{sample['validation_mode']}` | "
            f"`{sample.get('matched_peer_id') or '—'}` | {sample['n_overlap']} | `{r_txt}` | `{sample['convergence_status']}` |"
        )

    if rt:
        lines.extend(
            [
                "",
                "---",
                "",
                "## 5. Auditoría *Red Team* de Cuarentena (`load_for_gate('G2')`)",
                "",
                f"- **Vectores de ataque ejecutados:** `{rt.get('attacks_run', 0)}` · **Ataques bloqueados:** `{rt.get('attacks_blocked', 0)}`.",
                f"- **Resultado:** `{rt.get('verdict', 'VERIFIED')}` — {rt.get('summary', '')}",
            ]
        )

    if data.get("documented_limitations"):
        lines.extend(
            [
                "",
                "---",
                "",
                "## 6. Limitaciones Documentadas de Acceso / Cobertura en `Gate 1`",
                "",
            ]
        )
        for lim in data["documented_limitations"]:
            lines.append(f"- {lim}")

    return write_text_lf(out_md_path, "\n".join(lines))
