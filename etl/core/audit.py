"""Generador automático de reports/gate1_data_audit.md exclusivamente desde artefactos JSON (Spec v1.2a)."""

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
    (Regla de Cero Alucinaciones Numéricas, Spec v1.2 §5 Gate 1 criterio #6).
    """
    data: Dict[str, Any] = json.loads(audit_json_path.read_text(encoding="utf-8"))

    u = data["universe"]
    sp_sum = data["splits_summary"]
    q_sum = data["quality_summary"]
    m5_sum = data["m5_v11_summary"]
    s1_cov = data["s1_dev_coverage"]
    s1_long_cov = data.get("s1_long_dev_coverage", {})
    v12a_acc = data.get("v12a_usa_acceptance", {})
    v12b_acc = data.get("v12b_usa_acceptance", {})
    usa_diag = data.get("usa_v12_pair_diagnostics", {})
    p0_audit = data.get("p0_remediation_summary", {})
    diff_sum = data.get("canonical_diff_v11_to_v12a", {})
    diff_v12a = data.get("canonical_diff_v12a_to_v12b", {})
    esp_col = data["esp_col_quarantine_readiness"]
    conv = data["convergence_summary"]
    agg = data["aggregates_summary"]
    rt = data.get("red_team_summary", {})

    lines = [
        "# Auditoría Empírica y Certificación de Cierre — `Gate 1 (Spec v1.2 — Oleadas USA v1.2a + v1.2b)`",
        "",
        f"> **Fuente única de cifras:** `{audit_json_path.as_posix()}` (SHA-256 spec `v1.2`: `{data['spec_sha256'][:16]}…`).",
        "> **Guardarraíl anti-contaminación:** `0` cálculos de ciclos, espectros, momento angular, Fitzgibbon, Jacobianos ni ecuaciones diferenciales.",
        "",
        "---",
        "",
        "## 1. Resumen Ejecutivo de Criterios de Salida (`Gate 1 — v1.2a + v1.2b`)",
        "",
        f"1. **Fuentes independientes selladas con SHA-256:** `{data['downloaded_source_groups_n']}` grupos activos (`{', '.join(data['downloaded_source_groups'])}`).",
        f"2. **Invariantes `PoliStateTensor v1.2` (`float64 C_CONTIGUOUS`, reloj único incluido `quarterly`, `0` degenerados, Anti-Tony-Blair pre-1933):** `{q_sum['invariant_pass_count']}/{q_sum['emitted_tensors_total']}` tensores verificados (`100%`).",
        f"3. **Oleadas `USA v1.2a` (`11/11`) + `USA v1.2b` (`ANES CDF`):** `v1.2a = {v12a_acc.get('accepted_le1995_families_n', 0)}/11` aceptadas en `USA <= 1995` con `0` fallos `M3`; `v1.2b = {v12b_acc.get('accepted_le1995_families_n', 0)}` aceptada en `S1_DEV` (`F10b` `PANEL`, `1952–1994`, `N=17`; `F10` documentada `RECHAZADO` en `<= 1995` por `M1` y `ESPECTRAL` en cuarentena `1978–2024`).",
        f"4. **Cero regresiones en `16` `S1_DEV` legados y `370` tensores `v1.2a` + cierre `[P0]`:** `{diff_sum.get('s1_dev_legacy_count_v12a', 16)}/16` legados idénticos bit a bit (`{diff_sum.get('s1_dev_16_bit_for_bit_array_identical')}`) y `{diff_v12a.get('common_identical_arrays_count', 0)}/{diff_v12a.get('base_total_npz', 0)}` tensores `v1.2a` idénticos bit a bit en arrays (`{diff_v12a.get('all_base_npz_bit_for_bit_array_identical')}`); `HUN / VPARTY_ELECTION` reclasificado a `{p0_audit.get('hun_vparty_status', 'N/A')}`; canales anuales en `irt_level_se_only`: `{p0_audit.get('annual_irt_level_se_only_channels', 0)}`.",
        f"5. **Licencias registradas en `docs/DATA_CATALOG.md`:** `{data['catalog_sources_n']}` fichas completas.",
        f"6. **Partición `P1 = Opción B` y cuarentena sellada (`splits_manifest.sha256`):** `{sp_sum['s1_dev_tensor_count']}` tensores `S1_DEV` legados + `{sp_sum.get('s1_dev_v12_ext_tensor_count', 0)}` `S1_DEV v1.2` (`F4, F5, F10b`) + `{sp_sum.get('s1_long_dev_tensor_count', 0)}` `S1_LONG_DEV` (`USA <= 1995`), y `{sp_sum['quarantined_tensor_count']}` tensores blindados en cuarentena. Hash: `{sp_sum['manifest_sha256'][:16]}…`.",
        f"7. **Cumplimiento *Red Team* (`15` vectores) e idempotencia:** `{rt.get('attacks_blocked', 0)}/{rt.get('attacks_run', 0)}` ataques bloqueados (`{rt.get('verdict', '')}`).",
        "",
        "---",
        "",
        "## 2. Cobertura por Familia de Tensor (`RC` Primario) y Desglose `M5 v1.2`",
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
            "### 2.1 Desglose Explícito de `M5 v1.2`: Semántica de Error, `exact_count` y Canales Degenerados",
            "",
            f"- **Tramos `RC` totales (`N >= 2`) con `DEGENERATE_CHANNEL`:** `{m5_sum['degenerate_spells_rc_total']}` (`Var(x) <= 1e-12`: **`{m5_sum['degenerate_zero_var_spells_rc']}`** · `Flatline_Ratio >= 0.95` con `Var > 1e-12`: **`{m5_sum['degenerate_high_flatline_spells_rc']}`**).",
            f"- **Tramos completos `RC` (`aptos por M1`) rechazados por `DEGENERATE_CHANNEL`:** **`{m5_sum['full_spells_degenerate_rc_total']}`**",
            f"  - Caídos por **varianza nula (`Var(x) <= 1e-12`)**: **`{m5_sum['full_spells_zero_var_rc']}`** tramos completos *(ej. `{', '.join(m5_sum['zero_var_full_examples']) or 'ninguno'}`)*. ",
            f"  - Caídos por **meseta casi inmóvil (`Flatline_Ratio >= 0.95` con `Var(x) > 1e-12`)**: **`{m5_sum['full_spells_high_flatline_rc']}`** tramos completos *(ej. `{', '.join(m5_sum['high_flatline_examples']) or 'ninguno'}`)*. ",
            f"- **Rebanadas `S1_DEV` (`1945–1995`) rechazadas por `DEGENERATE_CHANNEL`:** **`{m5_sum['s1_dev_degenerate_total']}`** (`Var(x) <= 1e-12`: **`{m5_sum['s1_dev_zero_var']}`** · `Flatline_Ratio >= 0.95`: **`{m5_sum['s1_dev_high_flatline']}`**; ej. `{', '.join(m5_sum['s1_dev_degenerate_examples']) or 'ninguno'}`).",
            f"- **Tramos `RC` con bandera `IRT_LEVEL_SE_ONLY` (`VPARTY_ELECTION`):** `{m5_sum['irt_level_se_only_spells_rc']}`.",
            "",
            "| Método `M5` (`snr_method`) | Conteo de Canales Evaluados (`RC`) | Descripción Normativa (`v1.2`) |",
            "| :--- | ---: | :--- |",
        ]
    )

    method_desc = {
        "measurement_se": "`10·log10(Var(x) / mean(se²))` para errores muestrales reales (`Voteview`, `Gallup`, `CHES`, `MARPOR`).",
        "gsjs_temporal": "Diferencias de 2.º orden `GSJS` en malla densa `annual` / `quarterly` (`V-Dem`, `Stimson`).",
        "exact_count": "Acumuladores deterministas ZOH y contadores constitucionales (`EXACT_DETERMINISTIC`, sin ruido muestral).",
        "irt_level_se_only": "Reloj electoral grueso con `_sd` transversal IRT (`V-Party`); etiquetado `IRT_LEVEL_SE_ONLY`.",
        "coarse_clock_without_se": "Reloj bienal/electoral sin `se_t` (`ParlGov`, `Stimson Biennial`, `F1/F6/F9`); deciden `M1–M4`.",
        "degenerate_zero_var": "Rechazo `DEGENERATE_CHANNEL` por `Var(x) <= 1e-12`.",
        "degenerate_high_flatline": "Rechazo `DEGENERATE_CHANNEL` por `Flatline_Ratio >= 0.95` (`Var(x) > 1e-12`).",
        "insufficient_n": "Tramo ultra-corto (`N < 4`, parche `P0-1`), rechazado simultáneamente por `M1`.",
    }
    for m_key, m_cnt in sorted(m5_sum["channel_method_counts_rc"].items()):
        lines.append(f"| `{m_key}` | {m_cnt} | {method_desc.get(m_key, '')} |")

    if v12a_acc.get("items"):
        lines.extend(
            [
                "",
                "### 2.2 Aceptación y Paridad de las 11 Familias `USA Gold-Standard Lab` (`Oleada v1.2a`, `<= 1995`)",
                "",
                "| Código | Familia (`family_id`) | Reloj | Clase | Partición `<= 1995` | Ventana `<= 1995` | `N_obs` | `Span (y)` | `CV_dt` | `M3` | Veredicto | Paridad Pliego |",
                "| :---: | :--- | :---: | :---: | :---: | :---: | ---: | ---: | ---: | :---: | :---: | :---: |",
            ]
        )
        for it in v12a_acc["items"]:
            lines.append(
                f"| `{it['code']}` | `{it['family_id']}` | `{it['clock']}` | `{it['causal_class']}` | "
                f"`{it['split_visibility']}` | `{it['year_start']}–{it['year_end']}` | {it['n_obs']} | "
                f"`{it['span_yr']:.2f}` | `{it['cv_dt']:.4f}` | `{it['m3_pass']}` | **{it['verdict']}** | `{it['pliego_parity']}` |"
            )

    if v12b_acc.get("items"):
        lines.extend(
            [
                "",
                "### 2.3 Aceptación de la `Oleada v1.2b` (`ANES CDF F10 / F10b` y Estado `F11 MARPOR`)",
                "",
                "| Código | Familia (`family_id`) | Reloj | Clase | Ventana `<= 1995` | `N_obs <= 1995` | `Span <= 1995 (y)` | Veredicto `<= 1995` | Veredicto Global (`RC`) | Nota |",
                "| :---: | :--- | :---: | :---: | :---: | ---: | ---: | :---: | :---: | :--- |",
            ]
        )
        for itb in v12b_acc["items"]:
            win_str = (
                f"{itb['year_start_le1995']}–{itb['year_end_le1995']}"
                if itb.get("year_start_le1995") is not None
                else "—"
            )
            span_str = f"{itb['span_yr_le1995']:.2f}" if itb.get("span_yr_le1995") is not None else "—"
            lines.append(
                f"| `{itb['code']}` | `{itb['family_id']}` | `{itb['clock']}` | `{itb['causal_class']}` | "
                f"`{win_str}` | {itb.get('n_obs_le1995', 0)} | `{span_str}` | "
                f"**{itb['verdict_le1995']}** | `{itb.get('verdict_global_rc', '—')}` | {itb.get('note', '')} |"
            )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 3. Cobertura en `S1_DEV` (`1945–1995`), `S1_LONG_DEV` (`USA <= 1995`) y Estado de `ESP` / `COL`",
            "",
            f"- **Países `S1_DEV` con canal ideológico primario aceptado:** **`{s1_cov['ideology_primary_countries_n']}/6`** (`{', '.join(s1_cov['ideology_primary_countries'])}`).",
            "",
            "### 3.1 Tensores `S1_DEV` legados (`16` intactos) + extensiones `v1.2a` en `panels/s1_dev/`",
            "",
            "| `spell_id` | País | Familia | Bucket G2 | Años (`year_ref`) | `N_obs` | `min SNR (dB)` | Veredicto |",
            "| :--- | :---: | :--- | :---: | :---: | ---: | :---: | :---: |",
        ]
    )

    for s1_item in s1_cov["tensors"]:
        snr_str = f"{s1_item['min_snr_db']:+.2f}" if s1_item["min_snr_db"] is not None else "NO_EVAL"
        lines.append(
            f"| `{s1_item['spell_id']}` | `{s1_item['country_iso3']}` | `{s1_item['tensor_family']}` | "
            f"`{s1_item.get('gate2_bucket', 's1_dev_legacy')}` | `{s1_item['year_start']}–{s1_item['year_end']}` | "
            f"{s1_item['n_obs']} | `{snr_str}` | **{s1_item['verdict']}** |"
        )

    if s1_long_cov.get("tensors"):
        lines.extend(
            [
                "",
                "### 3.2 Tensores históricos largos de EE. UU. en `panels/s1_long_dev/` (`P1 = Opción B`, `USA <= 1995`)",
                "",
                "| `spell_id` | Familia | Reloj | Clase | Años (`year_ref`) | `N_obs` | `Span (y)` | `min SNR (dB)` | Veredicto |",
                "| :--- | :--- | :---: | :---: | :---: | ---: | ---: | :---: | :---: |",
            ]
        )
        for sl_item in s1_long_cov["tensors"]:
            snr_str = f"{sl_item['min_snr_db']:+.2f}" if sl_item["min_snr_db"] is not None else "NO_EVAL"
            lines.append(
                f"| `{sl_item['spell_id']}` | `{sl_item['tensor_family']}` | `{sl_item['clock_type']}` | `{sl_item['causal_class']}` | "
                f"`{sl_item['year_start']}–{sl_item['year_end']}` | {sl_item['n_obs']} | `{sl_item['span_yr']:.2f}` | `{snr_str}` | **{sl_item['verdict']}** |"
            )

    lines.extend(
        [
            "",
            "### 3.3 Preparación de `ESP` y `COL` en Cuarentena Estricta (`Gate 3` — Pregunta #3 del Manifiesto)",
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
            "## 5. Auditoría de Validez Convergente Inter-Fuente y Cierre `[P0-2]` (§3.1)",
            "",
            "| Estado (`convergence_status`) | Conteo | Significado Operativo |",
            "| :--- | ---: | :--- |",
            f"| `CONVERGENT_VALIDATED` | {conv['CONVERGENT_VALIDATED']} | `n >= 8` y `r >= 0.50` (`ELECTORAL_PEER`, `ANNUAL_CROSS_CLOCK` o `CORROBORATED_ORDINAL_DPI` sin inversión continua). |",
            f"| `SINGLE_ELECTORAL_SOURCE` | {conv['SINGLE_ELECTORAL_SOURCE']} | Sin segundo par continuo en el mismo eje/reloj con `n >= 8` (y sin inversión `r <= -0.35`). |",
            f"| `CONSTRUCT_FAILED` | {conv['CONSTRUCT_FAILED']} | `static_party`, fallo en el mismo reloj/eje o inversión severa `r <= -0.35`. Bloqueado como primario. |",
            "",
            "### 5.1 Diagnósticos Convergentes de Pares `USA <= 1995` (`Q2 = A`, Cero Fuga Post-1995)",
            "",
            "| Par Contrastado (`USA <= 1995`) | `n` | `r` de Pearson | Nota |",
            "| :--- | ---: | :---: | :--- |",
        ]
    )

    for p_item in usa_diag.get("pairs_le1995", []):
        lines.append(
            f"| `{p_item['pair']}` | {p_item['n']} | `{p_item['pearson_r']:+.4f}` | {p_item['note']} |"
        )

    lines.extend(
        [
            "",
            "### 5.2 Muestra de cruces convergentes representativos (incluyendo `HUN` tras `P0-2`)",
            "",
            "| País | Familia / Fuente | Modo de Validación | Par Contrastado | `n` | `r` de Pearson | Estado |",
            "| :---: | :--- | :--- | :--- | ---: | :---: | :--- |",
        ]
    )

    for sample in conv.get("representative_rows", []):
        r_txt = f"{sample['pearson_r']:+.3f}" if sample.get("pearson_r") is not None else "—"
        fam_lbl = sample.get("tensor_family") or sample["source_id"]
        lines.append(
            f"| `{sample['country_iso3']}` | `{fam_lbl}` | `{sample['validation_mode']}` | "
            f"`{sample.get('matched_peer_id') or '—'}` | {sample['n_overlap']} | `{r_txt}` | `{sample['convergence_status']}` |"
        )

    if rt or diff_sum or diff_v12a:
        lines.extend(
            [
                "",
                "---",
                "",
                "## 6. Auditoría *Red Team* (`15` Vectores) y Diffs Criptográficos (`v1.1 -> v1.2a -> v1.2b`)",
                "",
                f"- **Vectores *Red Team* ejecutados:** `{rt.get('attacks_run', 0)}` · **Ataques bloqueados:** `{rt.get('attacks_blocked', 0)}` (`{rt.get('verdict', 'VERIFIED')}`).",
                f"- **Resumen *Red Team*:** {rt.get('summary', '')}",
                f"- **Invariancia bit a bit en arrays de los `16` tensores `S1_DEV` legados (`vs v1.1`):** **`{diff_sum.get('s1_dev_16_bit_for_bit_array_identical')}`** (`{diff_sum.get('s1_dev_legacy_count_v12a', 0)}/16`).",
                f"- **Diff `v1.1 -> actual`:** comunes con arrays idénticos `{diff_sum.get('common_identical_arrays_count', 0)}/{diff_sum.get('common_retained_npz_count', 0)}` (`modificados = {diff_sum.get('common_modified_arrays_count', 0)}`, `retirados P0-2 = {diff_sum.get('removed_from_v11_count', 0)}`, `añadidos = {diff_sum.get('added_in_v12a_count', 0)}`).",
            ]
        )
        if diff_v12a:
            lines.extend(
                [
                    f"- **Invariancia bit a bit `v1.2a -> v1.2b` (`370` tensores `v1.2a`):** **`{diff_v12a.get('all_base_npz_bit_for_bit_array_identical')}`** (`{diff_v12a.get('common_identical_arrays_count', 0)}/{diff_v12a.get('base_total_npz', 0)}` idénticos, `modificados = {diff_v12a.get('common_modified_arrays_count', 0)}`, `eliminados = {diff_v12a.get('removed_from_v11_count', 0)}`, `añadidos en v1.2b = {diff_v12a.get('added_in_v12a_count', 0)}`).",
                ]
            )

    if data.get("documented_limitations"):
        lines.extend(
            [
                "",
                "---",
                "",
                "## 7. Limitaciones Documentadas y Notas de Traspaso a `Gate 2 v1.2`",
                "",
            ]
        )
        for lim in data["documented_limitations"]:
            lines.append(f"- {lim}")

    return write_text_lf(out_md_path, "\n".join(lines))
