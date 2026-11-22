# Protocolo Independiente de Auditoría, Calidad y EDA (`PoliTopus Data Steward Protocol v1.0`)

> **Rol y Mandato:** Documento normativo del **Auditor Independiente de Datos, Analista EDA, Arquitecto de Features e Historiador Cuantitativo (*Data Steward*)** de **PoliTopus**.  
> **Principio rector:** Separación estricta de responsabilidades respecto al agente de ingeniería (`etl/`). Todo diagnóstico de calidad, limpieza y linaje se verifica de forma independiente sobre los artefactos en disco sin importar módulos mutables del pipeline bajo auditoría.

---

## 1. Gobernanza, Frontera de Propiedad y Aislamiento

1. **Propiedad de archivos (no colisión):**
   - El *Data Steward* escribe exclusivamente bajo `reports/data_steward/` (`scripts/`, `artifacts/`, reportes `.md` y futuros notebooks/gráficas de `S1_DEV`).
   - Queda estrictamente prohibido editar `etl/`, `data/raw/`, `data/staging/`, `data/canonical/`, `docs/DATA_QUALITY_SPEC.md`, `reports/gate1_data_audit.md` o realizar commits mientras el agente principal mantenga el pipeline ETL.
2. **Independencia algorítmica:**
   - El script auditor ([run_level1_audit.py](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/scripts/run_level1_audit.py)) reimplementa de forma autónoma `Flatline_Ratio`, `Linear_Artifact_Ratio`, `Boundary_Mass`, estimación temporal `GSJS`, `N_eff` de Bretherton sobre serie *OLS-detrended*, verificación de hashes `SHA-256` y lectura directa de `metadata_json` en `.npz`.
3. **Cero alucinaciones numéricas:**
   - Ningún número puede incluirse en un reporte o Datasheet si no proviene de un artefacto JSON estricto (`allow_nan=False`) generado reproduciblemente en `reports/data_steward/artifacts/` o de los JSON oficiales de `reports/gate1_audit/`.

---

## 2. Régimen Dual Anti-Contaminación (Nivel 1 vs. Nivel 2)

En estricto cumplimiento de [.agent/rules/protocolo_cientifico.md](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/.agent/rules/protocolo_cientifico.md) y [docs/DATA_QUALITY_SPEC.md](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/docs/DATA_QUALITY_SPEC.md) §5:

| Dimensión | **Nivel 1 — Auditoría Estructural y de Calidad** | **Nivel 2 — EDA Sustantivo y *Feature Engineering*** |
| :--- | :--- | :--- |
| **Ámbito permitido** | Los **48 países** (`WEST_22`, `LATAM_18`, `CEE_8`), `data/raw/`, `data/staging/`, metadatos `.npz` y `reports/gate1_audit/`. | **Exclusivamente `S1_DEV`**: `{USA, GBR, CRI, SWE, NLD, DEU}` en **`year_ref ∈ [1945, 1995]`**, cargando los datos vía `etl.core.splits.load_for_gate("G2", ...)`. |
| **Operaciones permitidas** | Esquemas, fechas/relojes, cobertura y vacíos, distribución de códigos inválidos/sentinela, `M1–M6` (`N_obs`, `Span_yr`, `mean_dt`, `Max_Gap`, `Flatline_Ratio`, `Linear_Artifact_Ratio`, `Boundary_Mass`, `N_eff`, `se_t` finito %, `Var(x)` vs `GSJS` vs `mean(se_t²)`, cortes `RC`/`R2` y convergencia publicada). | Gráficas temporales, retratos de fase 2D, descomposiciones *stock vs. flujo*, correlaciones, distribuciones empíricas, comparación `state_raw` vs `state_unbounded`, análisis de shocks `exog_shock_flag` y prototipado de *features*. |
| **Operaciones PROHIBIDAS** | En `S2_OOS`, `S3_ERA` (`<1945` o `>=1996`) y agregados regionales: **prohibido** imprimir/computar niveles o signos ideológicos, medias, tendencias, extremos, espectros, períodos, `L_z`, cónicas de Fitzgibbon, Jacobianos o trayectorias de fase. *(Única excepción puntual: verificación de ancla de calendario `Jan-1` y polaridad de signo en `USA` dentro de `S1_DEV`)*. | **Prohibido** abrir `S2_OOS` (`ESP`, `COL`, `CEE_8`, resto de los 42 países), `S3_ERA` (`1996–2026` o `<1945`) o agregados macro-regionales durante el diseño de variables o calibración de hiperparámetros. |

---

## 3. Batería de Auditoría Nivel 1 — Las 7 Pruebas Formales (`A1–A7`)

Todo cierre o actualización de `Gate 1` debe superar estas 7 pruebas sobre los 48 países antes de autorizar la calibración en `Gate 2`:

### `A1` — Integridad Criptográfica y Sincronía de Especificación
- **Qué verifica:** Coincidencia exacta `SHA-256` entre `docs/DATA_QUALITY_SPEC.md`, el sello `.sha256` vigente (`v1.1`), `gate1_data_audit.json["spec_sha256"]`, `splits_manifest.sha256` y los hashes de fuentes crudas en `gate1_raw_manifest.json`; coherencia de versiones entre manifiestos (`raw`, `staging`, `splits`, `audit`) y existencia física del 100% de `.npz` indexados.
- **Criterios:**
  - `PASS`: 100% de hashes válidos y versiones sincronizadas.
  - `WARN`: hashes válidos pero etiqueta `manifest_version` desfasada (ej. `splits_manifest.json` aún etiquetado `v1.0`).
  - `FAIL`: cualquier discordancia de `SHA-256` o archivo `.npz` faltante.

### `A2` — Cobertura Temporal, Relojes y Truncamientos Ocultos
- **Qué verifica:** Cobertura por familia y bloque (`WEST_22`, `LATAM_18`, `CEE_8`), detección de truncamientos de unión (`inner join` accidental entre variables de distinto horizonte, ej. pre-1900 en `V-Dem`), cobertura de errores estándar `se_t` por canal y verificación de que cada `.npz` posee un reloj único y `t_years` estrictamente creciente (`Δt_i > 0`).
- **Criterios:**
  - `PASS`: truncamientos documentados y justificados; `Δt_i > 0` al 100%.
  - `WARN`: truncamiento silencioso no documentado (ej. `1789–1899` descartado por requerir `v2cacamps` en `VDEM_IDEOL`) o pérdida de `se_t` en >50% de observaciones (`CHES`).
  - `FAIL`: mezcla de relojes en un mismo tensor o `Δt_i <= 0`.

### `A3` — Coherencia Historiográfica de Cortes `RC` y `R2`
- **Qué verifica:** Contraste sistemático de los tramos `RC` y `R2` de los 48 países frente a un catálogo canónico de 20 quiebres/dictaduras históricas del siglo XX y XXI (ej. Franquismo `ESP 1939–1976`, Rojas Pinilla `COL 1949–1957` y Frente Nacional `1958–1974`, Cono Sur `CHL/ARG/URY/BRA`, Weimar/WWII `DEU/ITA/NLD`, `CEE_8` comunismo pre-1989). Auditoría explícita de fragmentaciones anómalas (`S4–S6`).
- **Criterios:**
  - `PASS`: dictaduras militares y totalitarismos con `0` años filtrados dentro de `RC`; sensibilidad `R2` acotada y documentada.
  - `WARN`: sistemas competitivos restringidos (ej. Frente Nacional `COL` o hegemonía `MEX` pre-2000) o alternancia intermitente que fragmenta un país en múltiples micro-tramos (`ARG`, `ECU`).
  - `FAIL`: una dictadura cerrada o interrupción bélica queda puenteada dentro de un mismo *spell*.

### `A4` — Microscopía `M1–M6`, "Mesetas Zombi" y Brecha de Ruido `GSJS / SE`
- **Qué verifica:**
  1. Distribución de `Flatline_Ratio` por canal en tramos completos: identificación explícita de **mesetas zombi** (`0.50 <= Flatline_Ratio < 0.95`) que evaden el filtro `DEGENERATE_CHANNEL` (`>= 0.95`).
  2. Cumplimiento estricto de la jerarquía `M5` (`se_semantics`): verificar que ninguna serie anual `VDEM_*` escape a `irt_level_se_only` por la condición `mean(Δt) <= 1.0 + 1e-6` (por deriva de años bisiestos de 366 días o brechas internas de 2 años).
  3. Cuantificación de la **brecha optimista** $\Delta \mathrm{SNR} = \mathrm{SNR}_{\mathrm{GSJS}} - \mathrm{SNR}_{\mathrm{SE}}$ en dB para dimensionar la calibración dual obligatoria de `Gate 2`.
  4. Tasa de activación del piso `N_eff = 2.0`, `Linear_Artifact_Ratio <= 0.05` y `Boundary_Mass > 0.10` (`logit`).
- **Criterios:**
  - `PASS`: `0` canales `DEGENERATE_CHANNEL`, `0` violaciones `Linear_Artifact_Ratio > 0.05` y `0` fugas de método `snr_method`.
  - `WARN`: existencia de mesetas zombi (`0.50 <= Flatline < 0.95`) o brecha `GSJS - SE > 10 dB` (exige precaución en `WSINDy`).
  - `FAIL`: serie anual clasificada erróneamente como `irt_level_se_only`, canal degenerado emitido, o `Linear_Artifact_Ratio > 0.05`.

### `A5` — Integridad de Fuentes Manuales (`DPI2023.csv`, `Mood5224.xlsx`, futuro `MARPOR`)
- **Qué verifica:** Inventario estructural de hojas/tipos (`Chartsheet` vs `Worksheet`), detección de filas pie/resumen (`Average`), validación de códigos sentinela (`0`, `-999`), mapeo `ifs -> ISO3` (incluyendo estados predecesores `CSK`, `DDR`), colapsos `M3` en fuentes `step_hold_by_design=True`, verificación de ancla calendario dentro de `S1_DEV` (`USA`), verificación de polaridad `< 0 izquierda / > 0 derecha` en `S1_DEV`, y alineación exacta de relojes (`Biennial` vs `Voteview`).
- **Criterios:**
  - `PASS`: mapeo limpio, cero sentinela tratado como dato válido, polaridad consistente y calendario alineado.
  - `WARN`: desfase de calendario entre fuentes (`Jan-1` vs `Dec-31`) sin ajuste en cruces `year_ref`, o desajuste menor de metadatos (`dpi_2020` vs `DPI2023`).
  - `FAIL`: sentinela `'0'`/`'-999'` mapeado a valor ideológico (ej. `Center = 0.0`), filas pie parseadas como año, o inversión de signo en `S1_DEV`.

### `A6` — Validez Convergente y Validez de Constructo
- **Qué verifica:** Revisión de las 3 categorías (`CONVERGENT_VALIDATED`, `SINGLE_ELECTORAL_SOURCE`, `CONSTRUCT_FAILED`), conteo de pares `ELECTORAL_PEER`, verificación de ausencia de sesgo de eje (*stock* estatal vs. flujo electoral), auditoría de overrides por corroboración ordinal (`DPI`) frente a inversiones severas continuas (`r <= -0.35`), y evaluación de cobertura de dimensiones clave del Manifiesto (eje económico vs. `GAL-TAN`).
- **Criterios:**
  - `PASS`: `0` fuentes `static_party` primarias y consistencia entre pares en el mismo eje.
  - `WARN`: `ELECTORAL_PEER = 0`, alta fracción de `r < 0.25` en `VDEM_IDEOL vs V-Party`, u override de `CONSTRUCT_FAILED` por fuente ordinal trivalente (`DPI`).
  - `FAIL`: canal `static_party` o inversión severa sin bloqueo emitido como primario.

### `A7` — Licencias, Trazabilidad y Cláusula *ShareAlike*
- **Qué verifica:** Registro completo en `docs/DATA_CATALOG.md`, citas oficiales y compatibilidad legal de licencias (`CC BY-SA 4.0` heredado por derivados de V-Dem/ParlGov, `CC BY 3.0 IGO`, `CC BY 4.0`, `CC0 1.0`, `Open Academic`, y prohibición de redistribución cruda de `MARPOR/MPDS`).
- **Criterios:** `PASS` si 100% de fuentes activas tienen licencia, cita y SHA-256; `FAIL` ante cualquier fuente sin licencia compatible o con prohibición violada.

---

## 4. Diseño del EDA Nivel 2 y Admisión de *Features* (`S1_DEV`: `1945–1995`)

Una vez completada la Auditoría Nivel 1, toda exploración sustantiva se realiza **únicamente** en `S1_DEV` vía `etl.core.splits.load_for_gate("G2")` y se organiza en cuatro vistas diagnósticas:

1. **Banco dorado `USA (1945–1995)`:**
   - Trayectorias temporales y retrato de fases 2D de `VOTEVIEW_HOUSE` (`house_lr_center`, `house_polarization`).
   - Plano acoplado ciudadano–élite `USA_THERMOSTAT_BIENNIAL` (`stimson_mood_lr`, `house_lr_center`, `1953–1995`), contrastando desfases temporales y curvatura orbital visual antes de ajustar modelos dinámicos.
2. **Anatomía *Stock vs. Flujo* en `USA, DEU, SWE, NLD, CRI` (`1945–1995`):**
   - Superposición de `VDEM_IDEOL` (y sus componentes `v2clstown` y `v2dlunivl`) con `PARLGOV_COMPETITION`, `V-Party` (`1970–1995`, solo dentro de `S1_DEV`) y `DPI` (`1975–1995`) para diagnosticar inercia de mesetas y divergencias como `DEU`.
3. **Geometría de escala, incertidumbre y shocks:**
   - Comparación `state_raw` vs. `state_unbounded` donde `M6` active `logit`.
   - Razón entre bandas `±1 se_t` y amplitud inter-anual/inter-electoral.
   - Marcado visual de los 4 bits de `exog_shock_flag` (shocks globales, recesiones `<-2%`, conflicto, transición `RC`).
4. **Compuerta de Admisión para Nuevas *Features* (antes de proponer cambios al agente ETL):**
   Toda variable derivada candidata (ej. eje `GAL-TAN`, polarización ponderada de Dalton, asimetría izquierda/derecha, brecha Gobierno–Electorado o métricas léxicas parlamentarias) deberá documentar en `S1_DEV`:
   - Definición matemática exacta y etiqueta causal estricta (`Tipo A` vs. `Tipo B`, garantizando cero fuga de futuro).
   - Superación de `M1–M6` (`Flatline_Ratio < 0.95`, `Linear_Artifact_Ratio <= 0.05`, `SNR_dB >= 0` cuando aplique).
   - Validez convergente inter-fuente (`r >= 0.50`, `n >= 8`) contra una medida independiente en el mismo eje.
   - Licencia y trazabilidad completa para `DATA_CATALOG.md`.

---

## 5. Protocolo de Certificación *Diff* entre Versiones (`v1.1 → v1.2+`)

Cada vez que el agente ETL emita una nueva corrida de `Gate 1` (por ejemplo al corregir el filtro `mean_dt`, al incorporar `MARPOR/MPDS` o al añadir ejes `GAL-TAN`):
1. Volver a ejecutar `uv run python reports/data_steward/scripts/run_level1_audit.py` (o versión parametrizada) guardando el nuevo JSON versionado en `reports/data_steward/artifacts/`.
2. Emitir un informe *diff* comparando:
   - Delta de cobertura por familia y país (`ESPECTRAL` / `PANEL` / `RECHAZADO`).
   - Delta en `A1–A7`, cierre efectivo de hallazgos `P0/P1` previos y ausencia de regresiones en `S1_DEV` o en la suite *Red Team* de cuarentena.
