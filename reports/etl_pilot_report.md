# Informe del ETL Piloto Exploratorio (Vertical Slice: USA, GBR, ESP, COL)

> **Alcance y guardarraíl científico:** Auditoría estricta de disponibilidad, reproducibilidad `SHA-256`, corte de *spells* sin interpolación y métricas `M1–M6` (`DATA_QUALITY_SPEC.md v0.1`). Cero cálculos de ciclos, espectros, `L_z`, cónicas de Fitzgibbon, Jacobianos ni ecuaciones diferenciales.

---

## 1. Disponibilidad Real de Fuentes y Fricción de Acceso

- **Release detectado en `vdemdata` oficial:** `1-16. Release 1-5 used a different, preliminary aggregation formula.`
- **Filas observadas genuinas en `pilot_long.parquet`:** `1396` (SHA-256: `0b51877c2356f87b…`)
- **Tensores `.npz` (`float64 C_CONTIGUOUS`) emitidos (`R≥1` + `R≥2`):** `24`

| Fuente (`source_id`) | Reloj | Modo de Acceso | Estado Real | Bytes | SHA-256 (prefijo) | Clase Causal (`M4`) | Nota Técnica |
| :--- | :--- | :--- | :--- | ---: | :--- | :---: | :--- |
| `voteview_members` | `biennial` | `open_script` | **downloaded** | 6,201,643 | `4c21a30d45c1` | `B` | Descarga reproducible completada y sellada con SHA-256. |
| `voteview_parties` | `biennial` | `open_script` | **downloaded** | 59,838 | `e480a9206910` | `B` | Descarga reproducible completada y sellada con SHA-256. |
| `parlgov_election` | `electoral` | `open_script` | **downloaded** | 1,142,264 | `4b318c36b1cb` | `A/B` | Descarga reproducible completada y sellada con SHA-256. |
| `parlgov_party` | `electoral` | `open_script` | **downloaded** | 257,997 | `df757e62f647` | `B` | Descarga reproducible completada y sellada con SHA-256. |
| `parlgov_cabinet` | `electoral` | `open_script` | **downloaded** | 1,783,351 | `bd39f73335e8` | `A/B` | Descarga reproducible completada y sellada con SHA-256. |
| `vdem_annual` | `annual` | `open_script` | **downloaded** | 33,878,255 | `39b412d39a06` | `B` | Descarga reproducible completada y sellada con SHA-256. |
| `vparty_election` | `electoral` | `open_script` | **downloaded** | 3,356,399 | `a4bde75e84c0` | `B` | Descarga reproducible completada y sellada con SHA-256. |
| `vdem_codebook` | `metadata` | `open_script` | **downloaded** | 148,633 | `2840d879cb90` | `N/A` | Descarga reproducible completada y sellada con SHA-256. |
| `stimson_mood` | `annual` | `manual` | **blocked_manual_required** | 0 | — | `B` | Requiere descarga manual en navegador y depósito en data/raw/manual/. |
| `dpi_2020` | `annual` | `manual` | **blocked_manual_required** | 0 | — | `A` | HTTP 403 devuelto por el servidor oficial; registrado como descarga manual sin evasión. |
| `marpor_api` | `electoral` | `api_key` | **deferred_api_key** | 0 | — | `A` | Omitido en piloto por diseño: requiere registro y API key en manifesto-project.wzb.eu. |

---

## 2. Cobertura Multi-Reloj Exacta en USA, GBR, ESP y COL

| País | `VDEM_ANNUAL` (`v2x_polyarchy` total) | `VDEM_ANNUAL` (`v2cacamps` + `polyarchy`) | `VPARTY_ELECTION` (`v2pariglef` multipartidista) | `PARLGOV_ELECTION` (parlamento nacional) | `VOTEVIEW_HOUSE` (bipartidismo Dem/Rep) |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **USA** | 1789–2025 (n=237) | 1900–2025 (n=126) | 1970–2018 (n=25 elec, 123 filas-partido) | **Sin cobertura** | 35–119 (n=85, 1857–2025) |
| **GBR** | 1789–2025 (n=237) | 1900–2025 (n=126) | 1970–2019 (n=13 elec, 98 filas-partido) | 1918–2019 (n=28 elec) | N/A (fuente exclusiva EE. UU.) |
| **ESP** | 1789–2025 (n=237) | 1900–2025 (n=126) | 1977–2019 (n=14 elec, 166 filas-partido) | 1977–2019 (n=15 elec) | N/A (fuente exclusiva EE. UU.) |
| **COL** | 1810–2025 (n=216) | 1900–2025 (n=126) | 1970–2018 (n=14 elec, 81 filas-partido) | **Sin cobertura** | N/A (fuente exclusiva EE. UU.) |

### Hallazgos críticos de cobertura (especialmente `COL` y `ESP`)
1. **América Latina (`COL`):** `ParlGov` no incluye a Colombia (`0` filas), `DPI2020` bloquea descargas por script (`HTTP 403`) y `MARPOR` (que sí posee colección Sudamérica) requiere registro y API key. Por script abierto, **`COL` queda cubierta por `V-Dem` (`1810–2025` en poliarquía; `1900–2025` junto con `v2cacamps`) y `V-Party` (`1970–2018` con ideología `v2pariglef` poblada; existen filas desde `1931`, pero `v2pariglef` es `NaN` antes de `1970`)**, ambas con error estándar posterior nativo.
2. **Frontera `1900` de `v2cacamps` y `v2x_regime` en V-Dem:** Aunque `v2x_polyarchy` arranca en `1789` (`1810` en `COL`), tanto `v2cacamps` (polarización en bloques hostiles) como `v2x_regime` (*Regimes of the World*) solo existen desde **`1900`**. Para estudiar el siglo XIX (`1789–1899`) en `S3_ERA` habrá que emparejar `v2x_polyarchy` con otro índice decimonónico (ej. `v2x_libdem` / `v2x_civlib`) o usar `Voteview` (`1857–2025`, `85` congresos en `USA`).
3. **Ventana efectiva de `V-Party` (`1970–2019`):** Aunque `vparty.RData` registra elecciones desde `1900/1931`, la escala izquierda-derecha `v2pariglef` solo está codificada a partir de **`1970`** y su última versión pública en `vdemdata` cierra en `2018` (`USA`, `COL`) y `2019` (`GBR`, `ESP`). En Europa (`GBR 1918–2019`, `ESP 1977–2019`), `ParlGov` extiende el horizonte pre-1970.

---

## 3. Auditoría Completa `M1–M6` y Sensibilidad de *Spells* (`R≥1` vs `R≥2`)

- **`R1` (`v2x_regime >= 1`):** elecciones multipartidistas reales (autocracia electoral o democracia; en `USA 1857–1899` equivale al régimen competitivo bipartidista de la Cámara).
- **`R2` (`v2x_regime >= 2`):** democracia electoral o liberal plena (sufragio universal efectivo).

| Spell ID | Rango (`t_years`) | `N_raw → N_obs` (`M1/M3`) | `Span_yr` | `CV_dt` / Malla (`M2`) | `Max_Gap` | `Flatline` `[c0, c1, joint]` (`M3`) | `Lin_Art` max | `M4` | `SNR_dB` min (`M5`) | `N_eff` min (`M5`) | `Boundary_Mass` `[c0, c1]` (`M6`) | `Logit` `[c0, c1]` | `se_t` (`disp%`) | Veredicto |
| :--- | :---: | :---: | ---: | :---: | ---: | :---: | ---: | :---: | ---: | ---: | :---: | :---: | :---: | :---: |
| `USA_VDEM_ANNUAL_R1_S1` | `1901.00–2026.00` | `126 → 114*` | 125.0 | `0.348` (irr) | 3.00 | `[0.57, 0.14, 0.10]` | 0.008 | `B` | 19.2 | 1.1 | `[n/a, 0.00]` | `No/No` | `posterior_sd (100%)` | **ESPECTRAL** |
| `USA_VDEM_ANNUAL_R2_S1` | `1921.00–2026.00` | `106 → 98*` | 105.0 | `0.316` (irr) | 3.00 | `[0.56, 0.12, 0.08]` | 0.010 | `B` | 19.4 | 1.0 | `[n/a, 0.00]` | `No/No` | `posterior_sd (100%)` | **ESPECTRAL** |
| `GBR_VDEM_ANNUAL_R1_S1` | `1901.00–2026.00` | `126 → 68*` | 125.0 | `0.997` (irr) | 13.00 | `[0.97, 0.46, 0.46]` | 0.000 | `B` | 12.5 | 2.0 | `[n/a, 0.00]` | `No/No` | `posterior_sd (100%)` | **ESPECTRAL** |
| `GBR_VDEM_ANNUAL_R2_S1` | `1920.00–2026.00` | `107 → 64*` | 106.0 | `0.748` (irr) | 7.00 | `[0.96, 0.41, 0.41]` | 0.000 | `B` | 12.5 | 1.3 | `[n/a, 0.00]` | `No/No` | `posterior_sd (100%)` | **ESPECTRAL** |
| `ESP_VDEM_ANNUAL_R1_S1` | `1932.00–1939.00` | `8 → 7*` | 7.0 | `0.319` (irr) | 2.00 | `[0.71, 0.14, 0.14]` | 0.000 | `B` | 4.2 | 0.7 | `[n/a, 0.00]` | `No/No` | `posterior_sd (100%)` | **RECHAZADO** |
| `ESP_VDEM_ANNUAL_R1_S2` | `1976.00–2026.00` | `51 → 36*` | 50.0 | `0.562` (irr) | 4.00 | `[0.72, 0.32, 0.30]` | 0.020 | `B` | 11.7 | 1.3 | `[n/a, 0.00]` | `No/No` | `posterior_sd (100%)` | **ESPECTRAL** |
| `ESP_VDEM_ANNUAL_R2_S1` | `1933.00–1935.00` | `4 → 3*` | 2.0 | `0.000` (uni) | 1.00 | `[0.67, 0.33, 0.33]` | 0.000 | `B` | 0.0 | 3.0 | `[n/a, 0.00]` | `No/No` | `posterior_sd (100%)` | **RECHAZADO** |
| `ESP_VDEM_ANNUAL_R2_S2` | `1979.00–2026.00` | `48 → 33*` | 47.0 | `0.564` (irr) | 4.00 | `[0.74, 0.34, 0.32]` | 0.022 | `B` | 9.6 | 1.8 | `[n/a, 0.00]` | `No/No` | `posterior_sd (100%)` | **PANEL** |
| `COL_VDEM_ANNUAL_R1_S1` | `1915.00–2026.00` | `112 → 91*` | 111.0 | `0.437` (irr) | 3.00 | `[0.77, 0.20, 0.19]` | 0.009 | `B` | 10.9 | 0.9 | `[n/a, 0.00]` | `No/No` | `posterior_sd (100%)` | **ESPECTRAL** |
| `COL_VDEM_ANNUAL_R2_S1` | `1992.00–2026.00` | `35 → 32*` | 34.0 | `0.355` (irr) | 3.00 | `[0.59, 0.09, 0.09]` | 0.030 | `B` | 6.0 | 0.6 | `[n/a, 0.00]` | `No/No` | `posterior_sd (100%)` | **PANEL** |
| `USA_VPARTY_ELECTION_R1_S1` | `1970.84–2018.85` | `25 → 25` | 48.0 | `0.005` (uni) | 2.02 | `[0.00, 0.00, 0.00]` | 0.000 | `B` | 7.4 | 2.5 | `[n/a, n/a]` | `No/No` | `posterior_propagated (100%)` | **PANEL** |
| `USA_VPARTY_ELECTION_R2_S1` | `1970.84–2018.85` | `25 → 25` | 48.0 | `0.005` (uni) | 2.02 | `[0.00, 0.00, 0.00]` | 0.000 | `B` | 7.4 | 2.5 | `[n/a, n/a]` | `No/No` | `posterior_propagated (100%)` | **PANEL** |
| `GBR_VPARTY_ELECTION_R1_S1` | `1970.46–2019.95` | `13 → 13` | 49.5 | `0.221` (irr) | 5.06 | `[0.00, 0.00, 0.00]` | 0.000 | `B` | -2.5 | 2.0 | `[n/a, n/a]` | `No/No` | `posterior_propagated (100%)` | **RECHAZADO** |
| `GBR_VPARTY_ELECTION_R2_S1` | `1970.46–2019.95` | `13 → 13` | 49.5 | `0.221` (irr) | 5.06 | `[0.00, 0.00, 0.00]` | 0.000 | `B` | -2.5 | 2.0 | `[n/a, n/a]` | `No/No` | `posterior_propagated (100%)` | **RECHAZADO** |
| `ESP_VPARTY_ELECTION_R1_S1` | `1977.45–2019.86` | `14 → 14` | 42.4 | `0.309` (irr) | 4.08 | `[0.00, 0.00, 0.00]` | 0.000 | `B` | 0.2 | 3.2 | `[n/a, n/a]` | `No/No` | `posterior_propagated (100%)` | **PANEL** |
| `ESP_VPARTY_ELECTION_R2_S1` | `1979.16–2019.86` | `13 → 13` | 40.7 | `0.277` (irr) | 4.08 | `[0.00, 0.00, 0.00]` | 0.000 | `B` | 0.2 | 2.9 | `[n/a, n/a]` | `No/No` | `posterior_propagated (100%)` | **PANEL** |
| `COL_VPARTY_ELECTION_R1_S1` | `1970.30–2018.19` | `14 → 14` | 47.9 | `0.199` (irr) | 4.04 | `[0.00, 0.00, 0.00]` | 0.000 | `B` | -106.0 | 4.7 | `[n/a, n/a]` | `No/No` | `posterior_propagated (100%)` | **RECHAZADO** |
| `COL_VPARTY_ELECTION_R2_S1` | `1991.82–2018.19` | `8 → 8` | 26.4 | `0.151` (irr) | 4.01 | `[0.00, 0.00, 0.00]` | 0.000 | `B` | -1.1 | 0.9 | `[n/a, n/a]` | `No/No` | `posterior_propagated (100%)` | **RECHAZADO** |
| `GBR_PARLGOV_ELECTION_R1_S1` | `1918.95–2019.95` | `28 → 28` | 101.0 | `0.478` (irr) | 9.64 | `[0.00, 0.00, 0.00]` | 0.000 | `A/B` | 4.3 | 4.9 | `[0.00, 0.00]` | `No/No` | `none (0%)` | **ESPECTRAL** |
| `GBR_PARLGOV_ELECTION_R2_S1` | `1922.87–2019.95` | `27 → 27` | 97.1 | `0.488` (irr) | 9.64 | `[0.00, 0.00, 0.00]` | 0.000 | `A/B` | 3.6 | 4.8 | `[0.00, 0.00]` | `No/No` | `none (0%)` | **ESPECTRAL** |
| `ESP_PARLGOV_ELECTION_R1_S1` | `1977.45–2019.86` | `15 → 15` | 42.4 | `0.395` (irr) | 4.08 | `[0.00, 0.00, 0.00]` | 0.000 | `A/B` | -0.3 | 2.2 | `[0.00, 0.00]` | `No/No` | `none (0%)` | **RECHAZADO** |
| `ESP_PARLGOV_ELECTION_R2_S1` | `1979.16–2019.86` | `14 → 14` | 40.7 | `0.377` (irr) | 4.08 | `[0.00, 0.00, 0.00]` | 0.000 | `A/B` | -0.5 | 1.8 | `[0.00, 0.00]` | `No/No` | `none (0%)` | **RECHAZADO** |
| `USA_VOTEVIEW_HOUSE_R1_S1` | `1857.17–2025.01` | `85 → 85` | 167.8 | `0.009` (uni) | 2.00 | `[0.04, 0.04, 0.00]` | 0.024 | `B` | 7.1 | 0.9 | `[0.00, 0.00]` | `No/No` | `derived_mad_se (100%)` | **ESPECTRAL** |
| `USA_VOTEVIEW_HOUSE_R2_S1` | `1921.17–2025.01` | `53 → 53` | 103.8 | `0.011` (uni) | 2.00 | `[0.06, 0.06, 0.00]` | 0.039 | `B` | 12.0 | 0.5 | `[0.00, 0.00]` | `No/No` | `derived_mad_se (100%)` | **ESPECTRAL** |

*Nota: un asterisco (`*`) en `N_raw → N_obs` indica que `M3` activó el colapso conjunto de filas donde ambos canales permanecieron idénticos simultáneamente.*

### Diagnóstico empírico de los resultados `M1–M6` en los 4 países
1. **España (`ESP`) — Corte limpio del franquismo y borde de `50` años (`1975` vs `1978`):**
   - En `VDEM_ANNUAL` (`R1`), `split_spells` separa automáticamente la **II República (`1931.99–1938.99`, `Span = 7.0` años → `RECHAZADO` por `M1`)** de la **Democracia actual (`1975.99–2025.99`, `Span = 50.0` años → `ESPECTRAL`)**, excluyendo sin puentes los 36 años de dictadura (`1939–1974`).
   - Bajo `R2` (`1978.99–2025.99`), el tramo democrático queda en **`47.0` años** (`PANEL`, a solo 3 años de `ESPECTRAL`). En `VPARTY_ELECTION` (`1977.45–2019.86`), `ESP` aprueba como **`PANEL`** (`N_obs = 14` en `R1`, `13` en `R2`), mientras que en `PARLGOV_ELECTION` cae por un margen mínimo de `M5` (`SNR = -0.3 dB`, explicado en el punto 4).
2. **Colombia (`COL`) — Sensibilidad crítica `R≥1` vs `R≥2`:**
   - Bajo `R2`, `V-Dem` no clasifica a Colombia como democracia electoral plena hasta la **Constitución de `1991`**, amputando `1914–1990`: `COL_VDEM_ANNUAL_R2_S1` baja de `111.0` años (`ESPECTRAL`) a `34.0` años (`PANEL`), y `COL_VPARTY_ELECTION_R2_S1` queda con solo `8` elecciones (`1991.82–2018.19` → `RECHAZADO` por `N_obs < 12`).
   - Bajo `R1`, `COL_VDEM_ANNUAL_R1_S1` conserva `111.0` años continuos (`1914.99–2025.99`, `ESPECTRAL`).
3. **Hallazgo clave en `M3` (`VDEM_ANNUAL`): mesetas de expertos vs. verdadero `LOCF` inter-electoral:**
   - `v2cacamps` exhibe `Flatline_Ratio` crudo entre **`0.56` (`USA`) y `0.97` (`GBR`)** porque los codificadores de V-Dem mantienen constante el nivel ordinal durante años de estabilidad; en `GBR`, incluso `v2x_polyarchy` no varía en el `46%` de los años (`126 → 68*`), generando un `Max_Gap = 13.0` años tras el colapso conjunto.
   - **Lección física:** eliminar años donde una base anual reporta estabilidad genuina (`dx/dt = 0`) convierte una malla uniforme anual en irregular y **borra el tiempo de residencia en equilibrio**. El colapso `LOCF` debe aplicarse solo a variables que por construcción solo se actualizan en elecciones (ej. gabinetes/`DPI`), no a índices anuales observados en calma.
4. **Hallazgo clave en `M5` (Fallo del estimador de 2.ª diferencia `GSJS` en relojes electorales gruesos):**
   - `COL_VPARTY_ELECTION_R1_S1` (`SNR = -106.0 dB`), `GBR_VPARTY_ELECTION` (`-2.5 dB`) y `ESP_PARLGOV_ELECTION` (`-0.3 dB`) fueron rechazados únicamente porque `M5` estima el ruido con segundas diferencias (`GSJS`).
   - Cuando el muestreo es cada `~4` años (`dt ≈ 4`), solo caben `3–6` elecciones por ciclo político: la segunda diferencia ya **no mide ruido de alta frecuencia, sino la curvatura real de la alternancia ideológica**, haciendo `σ²_GSJS >= σ²_total` y hundiendo artificialmente `SNR_dB < 0`. Donde existe `se_t` posterior (`V-Dem`, `V-Party`, `Voteview`), el `SNR` de medición real `10·log10(Var(x) / mean(se_t²))` es ampliamente positivo.
5. **Comportamiento de `M6` (`Boundary_Mass`) e incertidumbre `se_t`:**
   - En los 4 países piloto, `Boundary_Mass` resultó `0.00` en los canales acotados (`v2x_polyarchy` alcanza `~0.89–0.92`, por debajo del corte `0.95`, y las medianas `DW-NOMINATE` permanecen en `[-0.55, +0.55]`), por lo que `logit` no se disparó (`No/No`).
   - La incertidumbre `se_t` está disponible al **`100%`** en `V-Dem` (`posterior_sd`), `V-Party` (`posterior_propagated`) y `Voteview` (`derived_mad_se`), y al **`0%`** en `ParlGov` (`none`).

---

## 4. Lista Corta de Ajustes Recomendados a `docs/DATA_QUALITY_SPEC.md` (para `v0.2`)

1. **Reemplazar `GSJS` en `M5` cuando `mean(dt) >= 2.0` años o exista `se_t` nativo:** En series electorales (`dt ≈ 3–5` años), calcular `SNR_dB` directamente contra la varianza de error de medición `mean(se_t²)` (o exigir `SNR_GSJS` únicamente en series anuales/mensuales `dt <= 1.0`), evitando falsos rechazos de series electorales limpias como `GBR_VPARTY`, `COL_VPARTY` y `ESP_PARLGOV`.
2. **Restringir el colapso `LOCF` (`M3`) a fuentes escalonadas por diseño y preservar mesetas anuales reales:** Separar en `M3` el *arrastre inter-electoral no observado* (`DPI`, composición de gabinete anualizada) de las *mesetas de calma* en índices anuales (`V-Dem`), para no destruir la malla uniforme `dt = 1` ni el tiempo de residencia en atractores estables (manteniendo siempre la regla de colapso conjunto cuando proceda).
3. **Adoptar `R≥1` + multipartidismo (`>= 2` partidos) como corte primario de *spells* (y `R≥2` como sensibilidad):** Evita perder `COL 1914–1990`, `USA 1857–1919` y `GBR 1900–1918` por restricciones históricas de sufragio, mientras sigue cortando con exactitud dictaduras (`ESP 1939–1974`) y episodios sin competencia partidista.
4. **Incorporar oficialmente `state_se` (`float64 (N, D)`) al `PoliStateTensor` (§4.3) y `Gap_Limit = 6.0` años para reloj bienal (§2 `M2`), más umbral `Span_yr >= 45.0` años para democracias de Tercera Ola (`ESP 1978–2025`).**
5. **Ampliar `M6` del `5%` al `10%` del borde (`[0.90, 1.00]` en `[0, 1]`) o evaluar asimetría de cola:** `v2x_polyarchy` presenta saturación logística clara entre `0.88` y `0.92` sin cruzar `0.95`; un margen del `10%` capturará esa compresión de techo en democracias maduras.
6. **Formalizar la arquitectura de reloj único por `.npz` en `data/canonical/` y emparejamiento multi-reloj diferido a Capa 2 (`ContinuousBlender` causal)**, documentando también la naturaleza híbrida `Tipo A/B` de `ParlGov` (`votos Tipo A` + `ideología fija por partido`) y la alternativa `nokken_poole_dim1` en `Voteview`.
