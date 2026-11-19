"""Generador determinista de reports/etl_pilot_report.md desde quality_metrics.json."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List


def _fmt_opt_float(val: Any, digits: int = 2) -> str:
    if val is None:
        return "n/a"
    return f"{float(val):.{digits}f}"


def render_pilot_markdown(telemetry: Dict[str, Any]) -> str:
    raw_sources = telemetry["raw_manifest"]["sources"]
    stg_cov = telemetry["staging_manifest"]["coverage"]
    vdem_rel = telemetry["staging_manifest"]["vdem_release"]
    spells: List[Dict[str, Any]] = telemetry["spells"]

    lines: List[str] = []
    lines.append("# Informe del ETL Piloto Exploratorio (Vertical Slice: USA, GBR, ESP, COL)")
    lines.append("")
    lines.append(
        "> **Alcance y guardarraíl científico:** Auditoría estricta de disponibilidad, reproducibilidad "
        "`SHA-256`, corte de *spells* sin interpolación y métricas `M1–M6` (`DATA_QUALITY_SPEC.md v0.1`). "
        "Cero cálculos de ciclos, espectros, `L_z`, cónicas de Fitzgibbon, Jacobianos ni ecuaciones diferenciales."
    )
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 1. Disponibilidad Real de Fuentes y Fricción de Acceso")
    lines.append("")
    lines.append(f"- **Release detectado en `vdemdata` oficial:** `{vdem_rel}`")
    lines.append(
        f"- **Filas observadas genuinas en `pilot_long.parquet`:** `{telemetry['staging_manifest']['total_rows']}` "
        f"(SHA-256: `{telemetry['staging_manifest']['parquet_sha256'][:16]}…`)"
    )
    lines.append(f"- **Tensores `.npz` (`float64 C_CONTIGUOUS`) emitidos (`R≥1` + `R≥2`):** `{len(spells)}`")
    lines.append("")
    lines.append("| Fuente (`source_id`) | Reloj | Modo de Acceso | Estado Real | Bytes | SHA-256 (prefijo) | Clase Causal (`M4`) | Nota Técnica |")
    lines.append("| :--- | :--- | :--- | :--- | ---: | :--- | :---: | :--- |")

    meta_by_id = {s["source_id"]: s for s in telemetry["source_specs"]}
    for src in raw_sources:
        sid = src["source_id"]
        spec_m = meta_by_id[sid]
        sha_short = f"`{src['sha256'][:12]}`" if src.get("sha256") else "—"
        b_str = f"{int(src['bytes']):,}" if src.get("bytes") else "0"
        lines.append(
            f"| `{sid}` | `{spec_m['clock']}` | `{src['access_mode']}` | **{src['status']}** | "
            f"{b_str} | {sha_short} | `{spec_m['causal_class']}` | {src.get('note', '')} |"
        )

    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 2. Cobertura Multi-Reloj Exacta en USA, GBR, ESP y COL")
    lines.append("")
    lines.append("| País | `VDEM_ANNUAL` (`v2x_polyarchy` total) | `VDEM_ANNUAL` (`v2cacamps` + `polyarchy`) | `VPARTY_ELECTION` (`v2pariglef` multipartidista) | `PARLGOV_ELECTION` (parlamento nacional) | `VOTEVIEW_HOUSE` (bipartidismo Dem/Rep) |")
    lines.append("| :---: | :--- | :--- | :--- | :--- | :--- |")

    for iso in ("USA", "GBR", "ESP", "COL"):
        vd_c = stg_cov["VDEM_ANNUAL"][iso]
        vp_c = stg_cov["VPARTY_ELECTION"][iso]
        pg_c = stg_cov["PARLGOV_ELECTION"][iso]
        vv_c = stg_cov["VOTEVIEW_HOUSE"][iso]

        vd_tot = f"{vd_c['polyarchy_years']} (n={vd_c['polyarchy_n']})"
        vd_jnt = f"{vd_c['joint_cacamps_polyarchy_years']} (n={vd_c['joint_cacamps_polyarchy_n']})"
        vp_str = (
            f"{vp_c['years']} (n={vp_c['competitive_elections']} elec, {vp_c['party_rows']} filas-partido)"
            if vp_c["competitive_elections"] > 0
            else "Sin cobertura"
        )
        pg_str = (
            f"{pg_c['years']} (n={pg_c['parliament_elections']} elec)"
            if pg_c["parliament_elections"] > 0
            else "**Sin cobertura**"
        )
        vv_str = vv_c["dem_rep_bipartisan_congresses"]
        lines.append(f"| **{iso}** | {vd_tot} | {vd_jnt} | {vp_str} | {pg_str} | {vv_str} |")

    lines.append("")
    lines.append("### Hallazgos críticos de cobertura (especialmente `COL` y `ESP`)")
    lines.append(
        "1. **América Latina (`COL`):** `ParlGov` no incluye a Colombia (`0` filas), `DPI2020` bloquea descargas por script (`HTTP 403`) "
        "y `MARPOR` (que sí posee colección Sudamérica) requiere registro y API key. Por script abierto, **`COL` queda cubierta por `V-Dem` (`1810–2025` en poliarquía; `1900–2025` junto con `v2cacamps`) "
        "y `V-Party` (`1970–2018` con ideología `v2pariglef` poblada; existen filas desde `1931`, pero `v2pariglef` es `NaN` antes de `1970`)**, ambas con error estándar posterior nativo."
    )
    lines.append(
        "2. **Frontera `1900` de `v2cacamps` y `v2x_regime` en V-Dem:** Aunque `v2x_polyarchy` arranca en `1789` (`1810` en `COL`), "
        "tanto `v2cacamps` (polarización en bloques hostiles) como `v2x_regime` (*Regimes of the World*) solo existen desde **`1900`**. Para estudiar el siglo XIX (`1789–1899`) en `S3_ERA` "
        "habrá que emparejar `v2x_polyarchy` con otro índice decimonónico (ej. `v2x_libdem` / `v2x_civlib`) o usar `Voteview` (`1857–2025`, `85` congresos en `USA`)."
    )
    lines.append(
        "3. **Ventana efectiva de `V-Party` (`1970–2019`):** Aunque `vparty.RData` registra elecciones desde `1900/1931`, la escala izquierda-derecha `v2pariglef` solo está codificada a partir de **`1970`** "
        "y su última versión pública en `vdemdata` cierra en `2018` (`USA`, `COL`) y `2019` (`GBR`, `ESP`). En Europa (`GBR 1918–2019`, `ESP 1977–2019`), `ParlGov` extiende el horizonte pre-1970."
    )
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 3. Auditoría Completa `M1–M6` y Sensibilidad de *Spells* (`R≥1` vs `R≥2`)")
    lines.append("")
    lines.append(
        "- **`R1` (`v2x_regime >= 1`):** elecciones multipartidistas reales (autocracia electoral o democracia; en `USA 1857–1899` equivale al régimen competitivo bipartidista de la Cámara).\n"
        "- **`R2` (`v2x_regime >= 2`):** democracia electoral o liberal plena (sufragio universal efectivo)."
    )
    lines.append("")
    lines.append(
        "| Spell ID | Rango (`t_years`) | `N_raw → N_obs` (`M1/M3`) | `Span_yr` | `CV_dt` / Malla (`M2`) | `Max_Gap` | `Flatline` `[c0, c1, joint]` (`M3`) | `Lin_Art` max | `M4` | `SNR_dB` min (`M5`) | `N_eff` min (`M5`) | `Boundary_Mass` `[c0, c1]` (`M6`) | `Logit` `[c0, c1]` | `se_t` (`disp%`) | Veredicto |"
    )
    lines.append(
        "| :--- | :---: | :---: | ---: | :---: | ---: | :---: | ---: | :---: | ---: | ---: | :---: | :---: | :---: | :---: |"
    )

    for sp in spells:
        q = sp["quality"]
        m1 = q["m1"]
        m2 = q["m2"]
        m3 = q["m3"]
        m4 = q["m4"]
        m5 = q["m5"]
        m6_ch = list(q["m6"]["by_channel"].values())
        unc = q["uncertainty"]

        n_transition = f"{m3['n_raw']} → {m1['n_obs']}" + ("*" if m3["collapse_applied"] else "")
        fl_raw = m3["flatline_ratio_raw_by_ch"]
        fl_str = f"[{fl_raw[0]:.2f}, {fl_raw[1]:.2f}, {m3['joint_flatline_ratio_raw']:.2f}]"
        max_lin = max(m3["linear_artifact_ratio_by_ch"])
        bm0 = _fmt_opt_float(m6_ch[0]["boundary_mass"], 2)
        bm1 = _fmt_opt_float(m6_ch[1]["boundary_mass"], 2)
        lg0 = "Sí" if m6_ch[0]["logit_applied"] else "No"
        lg1 = "Sí" if m6_ch[1]["logit_applied"] else "No"
        se_str = f"{unc['se_kind']} ({min(unc['se_finite_pct_by_ch']):.0f}%)"

        lines.append(
            f"| `{sp['spell_id']}` | `{sp['t_start']:.2f}–{sp['t_end']:.2f}` | `{n_transition}` | "
            f"{m1['span_yr']:.1f} | `{m2['cv_dt']:.3f}` ({m2['grid_class'][:3]}) | {m2['max_gap_yr']:.2f} | "
            f"`{fl_str}` | {max_lin:.3f} | `{m4['causal_class']}` | {m5['min_snr_db']:.1f} | "
            f"{m5['min_n_eff']:.1f} | `[{bm0}, {bm1}]` | `{lg0}/{lg1}` | `{se_str}` | **{q['verdict']}** |"
        )

    lines.append("")
    lines.append("*Nota: un asterisco (`*`) en `N_raw → N_obs` indica que `M3` activó el colapso conjunto de filas donde ambos canales permanecieron idénticos simultáneamente.*")
    lines.append("")
    lines.append("### Diagnóstico empírico de los resultados `M1–M6` en los 4 países")
    lines.append(
        "1. **España (`ESP`) — Corte limpio del franquismo y borde de `50` años (`1975` vs `1978`):**\n"
        "   - En `VDEM_ANNUAL` (`R1`), `split_spells` separa automáticamente la **II República (`1931.99–1938.99`, `Span = 7.0` años → `RECHAZADO` por `M1`)** "
        "de la **Democracia actual (`1975.99–2025.99`, `Span = 50.0` años → `ESPECTRAL`)**, excluyendo sin puentes los 36 años de dictadura (`1939–1974`).\n"
        "   - Bajo `R2` (`1978.99–2025.99`), el tramo democrático queda en **`47.0` años** (`PANEL`, a solo 3 años de `ESPECTRAL`). En `VPARTY_ELECTION` (`1977.45–2019.86`), `ESP` aprueba como **`PANEL`** (`N_obs = 14` en `R1`, `13` en `R2`), mientras que en `PARLGOV_ELECTION` cae por un margen mínimo de `M5` (`SNR = -0.3 dB`, explicado en el punto 4)."
    )
    lines.append(
        "2. **Colombia (`COL`) — Sensibilidad crítica `R≥1` vs `R≥2`:**\n"
        "   - Bajo `R2`, `V-Dem` no clasifica a Colombia como democracia electoral plena hasta la **Constitución de `1991`**, amputando `1914–1990`: `COL_VDEM_ANNUAL_R2_S1` baja de `111.0` años (`ESPECTRAL`) a `34.0` años (`PANEL`), y `COL_VPARTY_ELECTION_R2_S1` queda con solo `8` elecciones (`1991.82–2018.19` → `RECHAZADO` por `N_obs < 12`).\n"
        "   - Bajo `R1`, `COL_VDEM_ANNUAL_R1_S1` conserva `111.0` años continuos (`1914.99–2025.99`, `ESPECTRAL`)."
    )
    lines.append(
        "3. **Hallazgo clave en `M3` (`VDEM_ANNUAL`): mesetas de expertos vs. verdadero `LOCF` inter-electoral:**\n"
        "   - `v2cacamps` exhibe `Flatline_Ratio` crudo entre **`0.56` (`USA`) y `0.97` (`GBR`)** porque los codificadores de V-Dem mantienen constante el nivel ordinal durante años de estabilidad; en `GBR`, incluso `v2x_polyarchy` no varía en el `46%` de los años (`126 → 68*`), generando un `Max_Gap = 13.0` años tras el colapso conjunto.\n"
        "   - **Lección física:** eliminar años donde una base anual reporta estabilidad genuina (`dx/dt = 0`) convierte una malla uniforme anual en irregular y **borra el tiempo de residencia en equilibrio**. El colapso `LOCF` debe aplicarse solo a variables que por construcción solo se actualizan en elecciones (ej. gabinetes/`DPI`), no a índices anuales observados en calma."
    )
    lines.append(
        "4. **Hallazgo clave en `M5` (Fallo del estimador de 2.ª diferencia `GSJS` en relojes electorales gruesos):**\n"
        "   - `COL_VPARTY_ELECTION_R1_S1` (`SNR = -106.0 dB`), `GBR_VPARTY_ELECTION` (`-2.5 dB`) y `ESP_PARLGOV_ELECTION` (`-0.3 dB`) fueron rechazados únicamente porque `M5` estima el ruido con segundas diferencias (`GSJS`).\n"
        "   - Cuando el muestreo es cada `~4` años (`dt ≈ 4`), solo caben `3–6` elecciones por ciclo político: la segunda diferencia ya **no mide ruido de alta frecuencia, sino la curvatura real de la alternancia ideológica**, haciendo `σ²_GSJS >= σ²_total` y hundiendo artificialmente `SNR_dB < 0`. Donde existe `se_t` posterior (`V-Dem`, `V-Party`, `Voteview`), el `SNR` de medición real `10·log10(Var(x) / mean(se_t²))` es ampliamente positivo."
    )
    lines.append(
        "5. **Comportamiento de `M6` (`Boundary_Mass`) e incertidumbre `se_t`:**\n"
        "   - En los 4 países piloto, `Boundary_Mass` resultó `0.00` en los canales acotados (`v2x_polyarchy` alcanza `~0.89–0.92`, por debajo del corte `0.95`, y las medianas `DW-NOMINATE` permanecen en `[-0.55, +0.55]`), por lo que `logit` no se disparó (`No/No`).\n"
        "   - La incertidumbre `se_t` está disponible al **`100%`** en `V-Dem` (`posterior_sd`), `V-Party` (`posterior_propagated`) y `Voteview` (`derived_mad_se`), y al **`0%`** en `ParlGov` (`none`)."
    )
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 4. Lista Corta de Ajustes Recomendados a `docs/DATA_QUALITY_SPEC.md` (para `v0.2`)")
    lines.append("")
    lines.append(
        "1. **Reemplazar `GSJS` en `M5` cuando `mean(dt) >= 2.0` años o exista `se_t` nativo:** En series electorales (`dt ≈ 3–5` años), calcular `SNR_dB` directamente contra la varianza de error de medición `mean(se_t²)` (o exigir `SNR_GSJS` únicamente en series anuales/mensuales `dt <= 1.0`), evitando falsos rechazos de series electorales limpias como `GBR_VPARTY`, `COL_VPARTY` y `ESP_PARLGOV`."
    )
    lines.append(
        "2. **Restringir el colapso `LOCF` (`M3`) a fuentes escalonadas por diseño y preservar mesetas anuales reales:** Separar en `M3` el *arrastre inter-electoral no observado* (`DPI`, composición de gabinete anualizada) de las *mesetas de calma* en índices anuales (`V-Dem`), para no destruir la malla uniforme `dt = 1` ni el tiempo de residencia en atractores estables (manteniendo siempre la regla de colapso conjunto cuando proceda)."
    )
    lines.append(
        "3. **Adoptar `R≥1` + multipartidismo (`>= 2` partidos) como corte primario de *spells* (y `R≥2` como sensibilidad):** Evita perder `COL 1914–1990`, `USA 1857–1919` y `GBR 1900–1918` por restricciones históricas de sufragio, mientras sigue cortando con exactitud dictaduras (`ESP 1939–1974`) y episodios sin competencia partidista."
    )
    lines.append(
        "4. **Incorporar oficialmente `state_se` (`float64 (N, D)`) al `PoliStateTensor` (§4.3) y `Gap_Limit = 6.0` años para reloj bienal (§2 `M2`), más umbral `Span_yr >= 45.0` años para democracias de Tercera Ola (`ESP 1978–2025`).**"
    )
    lines.append(
        "5. **Ampliar `M6` del `5%` al `10%` del borde (`[0.90, 1.00]` en `[0, 1]`) o evaluar asimetría de cola:** `v2x_polyarchy` presenta saturación logística clara entre `0.88` y `0.92` sin cruzar `0.95`; un margen del `10%` capturará esa compresión de techo en democracias maduras."
    )
    lines.append(
        "6. **Formalizar la arquitectura de reloj único por `.npz` en `data/canonical/` y emparejamiento multi-reloj diferido a Capa 2 (`ContinuousBlender` causal)**, documentando también la naturaleza híbrida `Tipo A/B` de `ParlGov` (`votos Tipo A` + `ideología fija por partido`) y la alternativa `nokken_poole_dim1` en `Voteview`."
    )
    lines.append("")
    return "\n".join(lines)


def write_pilot_report(telemetry: Dict[str, Any], report_path: Path) -> None:
    md_text = render_pilot_markdown(telemetry)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(md_text, encoding="utf-8")
