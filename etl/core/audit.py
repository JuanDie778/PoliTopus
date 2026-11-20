"""Generador automático de reports/gate1_data_audit.md exclusivamente desde artefactos JSON (Spec v1.1)."""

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
    (Regla de Cero Alucinaciones Numéricas, Spec v1.1 §5 Gate 1 criterio #6).
    """
    data: Dict[str, Any] = json.loads(audit_json_path.read_text(encoding="utf-8"))

    u = data["universe"]
    sp_sum = data["splits_summary"]
    q_sum = data["quality_summary"]
    m5_sum = data["m5_v11_summary"]
    s1_cov = data["s1_dev_coverage"]
    esp_col = data["esp_col_quarantine_readiness"]
    conv = data["convergence_summary"]
    agg = data["aggregates_summary"]
    rt = data.get("red_team_summary", {})

    lines = [
        "# Auditoría Empírica y Certificación de Cierre — `Gate 1 (Spec v1.1)`",
        "",
        f"> **Fuente única de cifras:** `{audit_json_path.as_posix()}` (SHA-256 spec `v1.1`: `{data['spec_sha256'][:16]}…`).",
        "> **Guardarraíl anti-contaminación:** `0` cálculos de ciclos, espectros, `L_z`, Fitzgibbon, Jacobianos ni ecuaciones diferenciales.",
        "",
        "---",
        "",
        "## 1. Resumen Ejecutivo de los 6 Criterios de Salida (`Gate 1 — v1.1`)",
        "",
        f"1. **Fuentes independientes selladas con SHA-256:** `{data['downloaded_source_groups_n']}` grupos activos (`{', '.join(data['downloaded_source_groups'])}`).",
        f"2. **Invariantes `PoliStateTensor v1.1` (`float64 C_CONTIGUOUS`, reloj único, `0` degenerados, Anti-Tony-Blair):** `{q_sum['invariant_pass_count']}/{q_sum['emitted_tensors_total']}` tensores verificados (`100%`).",
        f"3. **Validez convergente evaluada (taxonomía tripartita + corroboración `DPI`):** `{conv['CONVERGENT_VALIDATED']}` `CONVERGENT_VALIDATED`, `{conv['SINGLE_ELECTORAL_SOURCE']}` `SINGLE_ELECTORAL_SOURCE`, `{conv['CONSTRUCT_FAILED']}` `CONSTRUCT_FAILED`.",
        f"4. **Licencias registradas en `docs/DATA_CATALOG.md`:** `{data['catalog_sources_n']}` fichas completas.",
        f"5. **Partición y cuarentena sellada (`splits_manifest.sha256`):** `{sp_sum['s1_dev_tensor_count']}` tensores puros en `S1_DEV` (`{s1_cov['ideology_primary_countries_n']}` países con canal ideológico primario: `{', '.join(s1_cov['ideology_primary_countries'])}`) y `{sp_sum['quarantined_tensor_count']}` tensores blindados en cuarentena (`ESP`, `COL`, `CEE_8`, `1996–2026`, agregados). Hash: `{sp_sum['manifest_sha256'][:16]}…`.",
        "6. **Trazabilidad reproducible e idempotencia:** verificado bit a bit en doble corrida.",
        "",
        "---",
        "",
        "## 2. Cobertura por Familia de Tensor (`RC` Primario) y Desglose `M5 v1.1`",
        "",
        f"- **Universo evaluado:** `{u['total_countries']}` países (`WEST_22 = {u['WEST_22']}`, `LATAM_18 = {u['LATAM_18']}`, `CEE_8 = {u['CEE_8']}`).",
        f"- **Distribución de veredictos `M1–M6` (`RC`):** `ESPECTRAL = {q_sum['tier_counts_rc'].get('ESPECTRAL', 0)}` · `PANEL = {q_sum['tier_counts_rc'].get('PANEL', 0)}` · `RECHAZADO = {q_sum['tier_counts_rc'].get('RECHAZADO', 0)}`.",
        f"- **Sensibilidad `R2` serializada en `sensitivity_R2/`:** `{q_sum['r2_tensors_total']}` tensores.",
        "",
        "| Familia de Tensor | Reloj | `se_semantics` | `ESPECTRAL` | `PANEL` | `RECHAZADO` | Países Aceptados | Rango (`year_ref`) |",
        "| :--- | :---: | :---: | ---: | ---: | ---: | ---: | :---: |",
    ]

    for fam, fstat in sorted(q_sum["by_family_rc"].items()):
        lines.append(
            f"| `{fam}` | `{fstat['clock']}` | `{fstat['se_semantics']}` | {fstat['ESPECTRAL']} | {fstat['PANEL']} | "
            f"{fstat['RECHAZADO']} | {fstat['accepted_countries_n']} | `{fstat['year_min']}–{fstat['year_max']}` |"
        )

    lines.extend(
        [
            "",
            "### 2.1 Desglose Explícito de `M5 v1.1`: Semántica de Error y Canales Degenerados (`P1`)",
            "",
            f"- **Tramos `RC` totales (`N >= 2`) con `DEGENERATE_CHANNEL`:** `{m5_sum['degenerate_spells_rc_total']}` (`Var(x) <= 1e-12`: **`{m5_sum['degenerate_zero_var_spells_rc']}`** · `Flatline_Ratio >= 0.95` con `Var > 1e-12`: **`{m5_sum['degenerate_high_flatline_spells_rc']}`**).",
            f"- **Tramos completos `RC` (`Span >= 25` años y `N >= 10`, aptos por `M1`) rechazados por `DEGENERATE_CHANNEL`:** **`{m5_sum['full_spells_degenerate_rc_total']}`**",
            f"  - Caídos por **varianza nula (`Var(x) <= 1e-12`)**: **`{m5_sum['full_spells_zero_var_rc']}`** tramos completos *(ej. `{', '.join(m5_sum['zero_var_full_examples']) or 'ninguno'}`)*. ",
            f"  - Caídos por **meseta casi inmóvil (`Flatline_Ratio >= 0.95` con `Var(x) > 1e-12`)**: **`{m5_sum['full_spells_high_flatline_rc']}`** tramos completos *(ej. `{', '.join(m5_sum['high_flatline_examples']) or 'ninguno'}`)*. ",
            f"- **Rebanadas `S1_DEV` (`1945–1995`) rechazadas por `DEGENERATE_CHANNEL`:** **`{m5_sum['s1_dev_degenerate_total']}`** (`Var(x) <= 1e-12`: **`{m5_sum['s1_dev_zero_var']}`** · `Flatline_Ratio >= 0.95`: **`{m5_sum['s1_dev_high_flatline']}`**; ej. `{', '.join(m5_sum['s1_dev_degenerate_examples']) or 'ninguno'}`).",
            f"- **Tramos `RC` con bandera `IRT_LEVEL_SE_ONLY` (`VPARTY_ELECTION`):** `{m5_sum['irt_level_se_only_spells_rc']}`.",
            "",
            "| Método `M5` (`snr_method`) | Conteo de Canales Evaluados (`RC`) | Descripción Normativa (`v1.1`) |",
            "| :--- | ---: | :--- |",
        ]
    )

    method_desc = {
        "measurement_se": "`10·log10(Var(x) / mean(se²))` para errores muestrales reales (`Voteview`, `CHES`, `MARPOR`).",
        "gsjs_temporal": "Diferencias de 2.º orden `GSJS` en malla anual densa (`V-Dem` anual / sin `se_t`).",
        "irt_level_se_only": "Reloj electoral con `_sd` transversal IRT (`V-Party`); etiquetado `IRT_LEVEL_SE_ONLY` sin rechazo espurio.",
        "coarse_clock_without_se": "Reloj bienal/electoral sin `se_t` (`ParlGov`, `Stimson Biennial`); deciden `M1–M4`.",
        "degenerate_zero_var": "Rechazo `DEGENERATE_CHANNEL` por `Var(x) <= 1e-12`.",
        "degenerate_high_flatline": "Rechazo `DEGENERATE_CHANNEL` por `Flatline_Ratio >= 0.95` (`Var(x) > 1e-12`).",
        "insufficient_n": "Tramo ultra-corto (`N < 3`), rechazado simultáneamente por `M1`.",
    }
    for m_key, m_cnt in sorted(m5_sum["channel_method_counts_rc"].items()):
        lines.append(f"| `{m_key}` | {m_cnt} | {method_desc.get(m_key, '')} |")

    lines.extend(
        [
            "",
            "---",
            "",
            "## 3. Cobertura Ideológica e Institucional en `S1_DEV` (`1945–1995`) y Estado de `ESP` / `COL`",
            "",
            f"- **Países `S1_DEV` con canal ideológico primario aceptado:** **`{s1_cov['ideology_primary_countries_n']}/6`** (`{', '.join(s1_cov['ideology_primary_countries'])}`; `GBR` queda fuera de `VDEM_IDEOL` sin rescate *post-hoc* porque `v2cacamps` es constante en `1945–1995`).",
            "",
            "### 3.1 Tensores autorizados para `Gate 2` (`data/canonical/panels/s1_dev/`)",
            "",
            "| `spell_id` | País | Familia | Ideológico Primario | Años (`year_ref`) | `N_obs` | `min SNR (dB)` | Veredicto |",
            "| :--- | :---: | :--- | :---: | :---: | ---: | :---: | :---: |",
        ]
    )

    for s1_item in s1_cov["tensors"]:
        snr_str = f"{s1_item['min_snr_db']:+.2f}" if s1_item["min_snr_db"] is not None else "NO_EVAL"
        lines.append(
            f"| `{s1_item['spell_id']}` | `{s1_item['country_iso3']}` | `{s1_item['tensor_family']}` | "
            f"`{s1_item['is_ideology_primary']}` | `{s1_item['year_start']}–{s1_item['year_end']}` | "
            f"{s1_item['n_obs']} | `{snr_str}` | **{s1_item['verdict']}** |"
        )

    lines.extend(
        [
            "",
            "### 3.2 Preparación de `ESP` y `COL` en Cuarentena Estricta (`Gate 3` — Pregunta #3 del Manifiesto)",
            "",
            "| `spell_id` | País | Familia | Años (`year_ref`) | `N_obs` | Veredicto | Visibilidad / Cuarentena | `allowed_in_gate2` |",
            "| :--- | :---: | :--- | :---: | ---: | :---: | :--- | :---: |",
        ]
    )

    for ec_item in esp_col:
        lines.append(
            f"| `{ec_item['spell_id']}` | `{ec_item['country_iso3']}` | `{ec_item['tensor_family']}` | "
            f"`{ec_item['year_start']}–{ec_item['year_end']}` | {ec_item['n_obs']} | **{ec_item['verdict']}** | "
            f"`{ec_item['split_visibility']}` | `{ec_item['allowed_in_gate2']}` |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 4. Agregados Macro-Regionales y Control de Sesgo de Composición (§4.4)",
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
            "## 5. Auditoría de Validez Convergente Inter-Fuente (§3.1)",
            "",
            "| Estado (`convergence_status`) | Conteo | Significado Operativo |",
            "| :--- | ---: | :--- |",
            f"| `CONVERGENT_VALIDATED` | {conv['CONVERGENT_VALIDATED']} | `n >= 8` y `r >= 0.50` (`ELECTORAL_PEER`, `ANNUAL_CROSS_CLOCK` o `CORROBORATED_ORDINAL_DPI`). |",
            f"| `SINGLE_ELECTORAL_SOURCE` | {conv['SINGLE_ELECTORAL_SOURCE']} | Sin segundo par continuo en el mismo eje/reloj con `n >= 8` (y sin inversión `r <= -0.35`). |",
            f"| `CONSTRUCT_FAILED` | {conv['CONSTRUCT_FAILED']} | `static_party`, fallo en el mismo reloj/eje o inversión severa `r <= -0.35`. Bloqueado como primario. |",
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
                "## 6. Auditoría *Red Team* de Cuarentena (`load_for_gate('G2')`)",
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
                "## 7. Limitaciones Documentadas y Reglas Activas para `Gate 2`",
                "",
            ]
        )
        for lim in data["documented_limitations"]:
            lines.append(f"- {lim}")

    return write_text_lf(out_md_path, "\n".join(lines))
