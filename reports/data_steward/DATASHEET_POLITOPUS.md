# Datasheet for Datasets — **PoliTopus (`Gate 1 — Spec v1.1`)**

> **Estándar:** *Datasheets for Datasets* (Gebru et al., *Communications of the ACM*, 2021).  
> **Estado auditado:** `Gate 1 v1.1` en disco (commit `6363175`, `gate1_audit_v1.1`, `spec_sha256`: `1eaacf8cfd06fab5...`, `splits_manifest.sha256`: `376d21503e5c4fe1...`).  
> **Fuentes verificadas:** [level1_structural_audit_v1_1.json](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/artifacts/level1_structural_audit_v1_1.json), [preaudit_dpi2023.json](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/artifacts/preaudit_dpi2023.json), [preaudit_mood5224.json](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/artifacts/preaudit_mood5224.json), [gate1_raw_manifest.json](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/data/raw/gate1_raw_manifest.json) y [gate1_data_audit.json](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/gate1_audit/gate1_data_audit.json).

---

## 1. Motivación y Propósito Científico

- **Propósito:** Proveer una base de datos canónica multi-país y multi-reloj (`PoliStateTensor v1.1`) para contrastar empíricamente si la evolución histórica de las tendencias políticas e ideológicas exhibe dinámicas cíclicas, amortiguadas, acoplamiento de fase o curvatura simétrica en los extremos, sin artefactos de interpolación ni contaminación causal.
- **Las 5 Preguntas Empíricas Clave ([Manifiesto.md](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/Manifiesto.md)):**
  1. ¿El giro reciente hacia la derecha en Occidente constituye una ruptura inédita o una fase de restauración dentro del ciclo histórico?
  2. ¿Oscilan las democracias de forma independiente o muestran acoplamiento de fase en la era contemporánea?
  3. ¿Recorren España (`ESP`) y Colombia (`COL`) una geometría similar de polarización y desgaste con desfase temporal?
  4. ¿Se ha acortado en el siglo XXI el período característico $T$ de desgaste en el poder?
  5. ¿Disparan ambos polos ideológicos simétricamente la misma curvatura de polarización hostil y erosión institucional?
- **Diseño experimental en 3 Compuertas ([DATA_QUALITY_SPEC.md](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/docs/DATA_QUALITY_SPEC.md)):** Separación criptográfica entre calibración (`Gate 2`: `oracles/` + `S1_DEV`) y prueba ciega (`Gate 3`: `S2_OOS` + `S3_ERA`, con prohibición estricta de re-optimización).

---

## 2. Composición, Universo y Estructura Canónica

- **Universo geográfico (`48` países en 3 bloques disjuntos):**
  - **`WEST_22` (`22`):** `AUS, AUT, BEL, CAN, CHE, DEU, DNK, ESP, FIN, FRA, GBR, GRC, IRL, ISL, ITA, LUX, NLD, NOR, NZL, PRT, SWE, USA`.
  - **`LATAM_18` (`18`):** `ARG, BOL, BRA, CHL, COL, CRI, DOM, ECU, GTM, HND, MEX, NIC, PAN, PER, PRY, SLV, URY, VEN`.
  - **`CEE_8` (`8`):** `CZE, EST, HUN, LTU, LVA, POL, SVK, SVN` (aislados en `by_country/` y `S2_OOS`; excluidos de `WEST_DEM`).
- **Tabla de staging unificada ([gate1_long.parquet](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/data/staging/gate1_long.parquet)):** `25,299` filas en total (`9` familias en staging: `7` familias bidimensionales canónicas + `2` familias 1D auxiliares: `DPI_EXEC_1D` con `284` eventos colapsados `M3` en `47` países y `STIMSON_ANNUAL_1D` con `73` observaciones anuales `1952–2024` en `USA`).
- **Tensores canónicos emitidos (`337` archivos `.npz` en `data/canonical/`, `100%` existentes en disco y validados `float64 C_CONTIGUOUS`):**

| Partición / Regla | Agregado | Visibilidad (`split_visibility`) | Conteo `.npz` |
| :--- | :---: | :--- | ---: |
| `RC` — Calibración pura `1945–1995` (`6` países) | `No` | `S1_DEV` (`allowed_in_gate2 = True`) | `16` |
| `RC` — Cuarentena país `S2_OOS` y `S3_ERA` | `No` | `S2_OOS_AND_S3_ERA` | `138` |
| `RC` — Cuarentena mixta `S1+S3` (`USA` pre-1945/post-1995, `USA_THERMOSTAT`) | `No` | `MIXED_S1_AND_S3_QUARANTINED` | `23` |
| `RC` — Cuarentena `S3_ERA` puro (`VDEM_INST` post-1995) | `No` | `S3_ERA` | `1` |
| `RC` — Agregados regionales (`WEST_DEM`, `LATAM_DEM`; `EQW`/`POPW`; canastas `UNBALANCED_RC`, `BALANCED_POST1950/1980`) | `Sí` | `QUARANTINED_AGGREGATE_OR_PANEL` | `20` |
| `R2` — Sensibilidad democracia electoral plena | `No` | `SENSITIVITY_R2_QUARANTINED` | `139` |
| **Total tensores `.npz` canónicos** | — | **`16` en `S1_DEV` · `321` en cuarentena** | **`337`** |

- **Tablas Parquet estratificadas:** `s1_dev_long.parquet` (`596` obs, `allowed_in_gate2 = True`), `s2_oos_long.parquet` (`2,484` obs, cuarentena), `s3_era_long.parquet` (`4,264` obs, cuarentena).
- **Esquema de cada `.npz` (`PoliStateTensor v1.1`):** `t_years` (`float64 (N,)`), `year_ref` (`int32 (N,)`), `dt_prev` (`float64 (N,)`), `state_raw` (`float64 (N, 2)`), `state_unbounded` (`float64 (N, 2)`), `state_se` (`float64 (N, 2)`), `exog_shock_flag` (`uint8 (N,)`: `bit 0` shock global, `bit 1` recesión `ΔPIB < -2%`, `bit 2` conflicto armado, `bit 3` transición `RC` en `t ± 1`) y `metadata_json` (`UTF-8`).
- **Familias de tensores `RC` y cobertura en `Gate 1 v1.1`:**

| Familia | Reloj | Canales `(ch0, ch1)` | `se_semantics` | `ESPECTRAL` | `PANEL` | `RECHAZADO` | Países aceptados | Rango (`year_ref`) |
| :--- | :---: | :--- | :---: | ---: | ---: | ---: | ---: | :---: |
| `VDEM_IDEOL` | `annual` | `vdem_econ_lr`, `v2cacamps` | `irt_level_se` | `25` | `23` | `49` | `43` | `1900–2025` |
| `VDEM_INST` | `annual` | `v2x_polyarchy`, `v2cacamps` | `irt_level_se` | `26` | `29` | `48` | `46` | `1900–2025` |
| `VPARTY_ELECTION` | `electoral` | `vparty_lr_center`, `vparty_lr_dispersion` | `irt_level_se` | `11` | `19` | `17` | `30` | `1970–2019` |
| `PARLGOV_COMPETITION` | `electoral` | `enp_votes`, `top2_concentration` | `none` | `20` | `7` | `12` | `25` | `1900–2023` |
| `VOTEVIEW_HOUSE` | `biennial` | `house_lr_center`, `house_polarization` | `sampling_error` | `1` | `0` | `0` | `1` (`USA`) | `1857–2025` |
| `USA_THERMOSTAT_BIENNIAL` | `biennial` | `stimson_mood_lr`, `house_lr_center` | `none` / `sampling_error` | `1` | `0` | `0` | `1` (`USA`) | `1953–2023` |
| `CHES_ELECTION` | `electoral` | `ches_lr_center`, `ches_lr_dispersion` | `sampling_error` | `0` | `0` | `22` | `0` | `—` |

---

## 3. Procedencia, Linaje Criptográfico y Citas Oficiales

Inventario completo de las `21` fichas del catálogo (`10` grupos activos sellados con `SHA-256` en [gate1_raw_manifest.json](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/data/raw/gate1_raw_manifest.json), más `1` fuente diferida):

| `source_id` | Estado | Reloj | `M4` (`ideology_kind`) | Bytes | `SHA-256` (12c) | Licencia | Cita canónica abreviada |
| :--- | :---: | :---: | :---: | ---: | :---: | :--- | :--- |
| `vdem_annual` | `downloaded` | `annual` | `Tipo B` (`dynamic`) | `33,878,255` | `39b412d39a06` | `CC BY-SA 4.0` | Coppedge et al. 2026 (V-Dem v16) |
| `vdem_codebook` | `downloaded` | `metadata` | `N/A` (`none`) | `148,633` | `2840d879cb90` | `CC BY-SA 4.0` | Coppedge et al. 2026 (V-Dem Codebook v16) |
| `vparty_election` | `downloaded` | `electoral` | `Tipo B` (`dynamic`) | `3,356,399` | `a4bde75e84c0` | `CC BY-SA 4.0` | Lindberg et al. 2022 (V-Party V2) |
| `voteview_members` | `downloaded` | `biennial` | `Tipo B` (`dynamic`) | `6,201,643` | `4c21a30d45c1` | `Open Academic` | Lewis et al. 2025 (Voteview UCLA) |
| `voteview_parties` | `downloaded` | `biennial` | `Tipo B` (`dynamic`) | `59,838` | `e480a9206910` | `Open Academic` | Lewis et al. 2025 (Voteview Parties) |
| `parlgov_election` | `downloaded` | `electoral` | `Tipo A` (`none`) | `1,142,264` | `4b318c36b1cb` | `CC BY-SA 4.0 / CC0` | Döring, Huber & Manow 2024 (ParlGov) |
| `parlgov_party` | `downloaded` | `metadata` | `Tipo B` (`static_party`*) | `257,997` | `df757e62f647` | `CC BY-SA 4.0 / CC0` | Döring et al. 2024 (*solo llaves, bloqueado) |
| `parlgov_cabinet` | `downloaded` | `electoral` | `Tipo A` (`none`) | `1,783,351` | `bd39f73335e8` | `CC BY-SA 4.0 / CC0` | Döring et al. 2024 (ParlGov Cabinets) |
| `ches_eu_trend` | `downloaded` | `electoral` | `Tipo A` (`dynamic`**) | `634,466` | `254384ab9f54` | `Open Academic` | Rovny et al. 2025 (*Electoral Studies* 97) |
| `ches_eu_2024` | `downloaded` | `electoral` | `Tipo A` (`dynamic`**) | `99,668` | `1c1ec0532afa` | `Open Academic` | Rovny et al. 2025 (CHES 2024 Wave) |
| `ches_eu_2024_expert` | `downloaded` | `metadata` | `Tipo A` (`dynamic`) | `511,021` | `0780092881d2` | `Open Academic` | Rovny et al. 2025 (CHES 2024 Experts) |
| `ches_la_2020` | `downloaded` | `electoral` | `Tipo A` (`dynamic`) | `76,154` | `c2e12e0a8597` | `Open Academic` | Martínez-Gallardo et al. 2022 (*Party Politics*) |
| `ches_la_2020_expert` | `downloaded` | `metadata` | `Tipo A` (`dynamic`) | `376,291` | `2693c95e3ddc` | `Open Academic` | Martínez-Gallardo et al. 2022 (CHES-LA Experts) |
| `partyfacts_core` | `downloaded` | `metadata` | `N/A` (`none`) | `1,218,636` | `ffd4bcea0992` | `CC0 1.0` | Döring & Regel 2019 (*Party Politics* 25) |
| `partyfacts_external` | `downloaded` | `metadata` | `N/A` (`none`) | `6,380,932` | `d975e9840dc1` | `CC0 1.0` | Bederke, Döring & Regel 2023 (Dataverse) |
| `wdi_pop` | `downloaded` | `annual` | `Tipo A` (`none`) | `622,997` | `4e4355d9aa8d` | `CC BY 4.0` | World Bank WDI 2026 (`SP.POP.TOTL`) |
| `wdi_gdp_growth` | `downloaded` | `annual` | `Tipo A` (`none`) | `679,023` | `127556c816dd` | `CC BY 4.0` | World Bank WDI 2026 (`NY.GDP.MKTP.KD.ZG`) |
| `maddison_2023` | `downloaded` | `annual` | `Tipo B` (`none`) | `4,903,804` | `ecc5916ca127` | `CC BY 4.0` | Bolt & van Zanden 2024 (*J. Econ. Surveys* 39) |
| `stimson_mood` | `ingested_manual` | `biennial` | `Tipo B` (`dynamic`) | `24,843` | `0f3aa304346f` | `Open Academic` | Stimson 1999 / upd. 2024 (`Mood5224.xlsx`) |
| `dpi_2020` *(alias `DPI2023`)* | `ingested_manual` | `annual` | `Tipo A` (`dynamic`) | `5,626,170` | `5b5b047b88bd` | `CC BY 3.0 IGO` | Cruz, Keefer & Scartascini 2023 (`DPI2023.csv`) |
| `marpor_mpds` | `deferred_api_key` | `electoral` | `Tipo A` (`dynamic`) | `0` | `—` | `MARPOR Academic ToU` | Lehmann et al. 2025/2026 (WZB / IfDem) |

*\* `parlgov_party` bloqueado por Regla Anti-Tony-Blair. \*\* `12` países CHES con elecciones 2023/2024 previas al cierre de campo `2024-12-15` se reclasifican automáticamente a `Tipo B` (`AUT, BEL, CHE, ESP, FRA, GBR, IRL, LTU, NLD, POL, PRT, SVK`).*

---

## 4. Preprocesamiento, Contrato de Calidad (`M1–M6 v1.1`) y Transformaciones

1. **Convención universal de signo y eje temporal:** Toda coordenada ideológica cumple `< 0` = izquierda / redistributivo / liberal y `> 0` = derecha / pro-mercado / conservador (`vdem_econ_lr = 0.5 · (v2clstown - v2dlunivl)`; `stimson_mood_lr = 50.0 - Mood`). Fechas exactas en `float64`: $t_{\mathrm{years}} = \mathrm{year} + (\mathrm{doy} - 0.5) / \mathrm{days\_in\_year}$ con `year_ref` entero sin deriva por redondeo.
2. **Prohibición de interpolación y segmentación por *spells* (`RC` / `R2`):** Cero relleno entre observaciones faltantes o inter-electorales. Cortes obligatorios ante `Gap_Limit` (`3.0 / 6.0 / 8.0` años) o caída fuera de `RC` (`>= 1900`: `v2x_regime >= 1 & v2x_polyarchy >= 0.25`; `< 1900`: `e_lexical_index >= 3 & v2x_polyarchy >= 0.25`; `n_parties >= 2`). Sensibilidad `R2`: `v2x_regime >= 2` (`>= 1900`) y `e_lexical_index >= 6` (`< 1900`).
3. **Métricas `M1–M6` verificadas:**
   - `M1`: `ESPECTRAL` (`Span >= 45` yr y `N >= 45` anual / `>= 14` electoral-bienal) o `PANEL` (`Span >= 25` yr, `N >= 10`).
   - `M2`: `CV_dt < 0.05` (malla uniforme) vs. `>= 0.05` (malla irregular) y `Max_Gap_yr <= Gap_Limit`.
   - `M3`: `Linear_Artifact_Ratio <= 0.05` (`0` violaciones en todos los tensores emitidos); colapso `LOCF` solo cuando `step_hold_by_design=True` (en `DPI2023.csv`: `1,914` filas válidas L/C/R colapsadas a `284` eventos).
   - `M4`: separación estricta `Tipo A` vs `Tipo B` y bloqueo de `static_party` (`29` series `ParlGov left_right`).
   - `M5 v1.1`: rechazo `DEGENERATE_CHANNEL` si `Var <= 1e-12` o `Flatline >= 0.95` (`6` tramos completos rechazados + `2` rebanadas `GBR` en `S1_DEV`); jerarquía `measurement_se` (`3` canales), `gsjs_temporal` (`321` canales), `irt_level_se_only` (`105` canales), `coarse_clock_without_se` (`123` canales); y $N_{\mathrm{eff}}$ de Bretherton con piso `>= 2.0`.
   - `M6`: proyección `logit` de Smithson-Verkuilen hacia $\mathbb{R}$ cuando `Boundary_Mass > 0.10` (`3` tensores en `PARLGOV_COMPETITION` y `6` en `VDEM_INST`, incluido `SWE_VDEM_INST_S1DEV_S1` con `boundary_mass = 0.4118`).

---

## 5. Limitaciones Conocidas, Riesgos de Constructo y Hallazgos Empíricos

Los siguientes límites están cuantificados en los artefactos de auditoría independiente de `Gate 1 v1.1` y condicionan la interpretación científica en `Gate 2/3`:

1. **Validez de constructo de `VDEM_IDEOL` (*stock* estatal vs. péndulo político) y ceguera `GAL-TAN`:**
   - Sobre `43` países con cruce `vdem_annual` vs `vparty_election`, la correlación de Pearson tiene mediana `r = +0.5432` (media `0.4023`, IQR `[+0.2210, +0.6978]`): **`19/43` quedan bajo `0.50`**, **`7/43` son negativas** y **`3/43` presentan inversión severa `r <= -0.35`** (`HUN -0.7155`, `LUX -0.6771`, `GTM -0.6369`), además de correlación casi nula en casos clave como **`COL` (`r = +0.0298`, `n=14`)** y **`DEU` (`r = +0.0719`, `n=13`)**.
   - *Causa:* `0.5 · (v2clstown - v2dlunivl)` mide acervo estructural lento (propiedad estatal y universalismo), no el giro electoral de corto plazo; además omite la dimensión cultural/autoritaria (`GAL-TAN`).
2. **"Mesetas zombi" IRT y brecha optimista `GSJS` vs. incertidumbre transversal `_sd`:**
   - En `48` tensores `VDEM_IDEOL` `RC` emitidos, el `100%` activa `channel_step_warning`, con `Flatline_Ratio` máximo entre `0.50` y `0.9268` (mediana `0.8154`; `31/48` en la banda `[0.75, 0.95)`). El piso `N_eff = 2.0` se activa en `12/48` tensores `VDEM_IDEOL` y `14/55` `VDEM_INST` (`min N_eff_raw = 1.256` y `0.798`).
   - Porque los codificadores mantienen valores constantes largos tramos, el ruido temporal `GSJS` subestima la incertidumbre de nivel (`mean(se_t²)`): en `212` canales `VDEM` evaluables, la brecha $\mathrm{SNR}_{\mathrm{GSJS}} - \mathrm{SNR}_{\mathrm{SE}}$ tiene **mediana `+11.63 dB`** (media `+11.84 dB`, p90 `+17.74 dB`, máx `+24.68 dB`). Esto obliga a mantener la doble calibración de ruido en `Gate 2` y a vigilar derivadas en mesetas discretas.
3. **Truncamiento pre-1900 en `V-Dem`:**
   - Existen `724` país-años elegibles bajo `RC` anteriores a `1900` (`10` países con tramos `>= 25` años, entre ellos `USA 1789–1899` con `111` años y `GBR 1790–1899` con `110` años) y el `100%` (`724/724`) cuenta con `v2clstown`, pero **`0/724`** tiene `v2dlunivl` o `v2cacamps` (ambas nacen en `1900`), por lo que el `dropna` conjunto descarta todo el siglo XIX.
4. **Vacío `Tipo A`, `ELECTORAL_PEER = 0`, corte `2019` en `V-Party` y `CHES = 0`:**
   - Hay `0` pares `ELECTORAL_PEER` entre fuentes electorales independientes en los 48 países. `CHES_ELECTION` tiene `0/22` tramos aceptados (horizonte `< 25` años) y `VPARTY_ELECTION` concluye en **`2019`**. Mientras `marpor_mpds` permanezca en `deferred_api_key`, no hay serie ideológica direccional `Tipo A` larga para la prueba predictiva `H1d`.
5. **Anomalías técnicas de `Gate 1 v1.1` detectadas para subsanar antes de `Gate 2`:**
   - **`quality.py:328` (`mean_dt > 1.0 + 1e-6` y `n < 4`):** `10` tramos cortos anuales de `V-Dem` (`9` de `n=3` y `DOM_VDEM_INST_RC_S1` de `1925–1928` por salto de año bisiesto `1928` con `mean_dt = 1.00000125`) fugaron hacia `irt_level_se_only`. Todos fueron rechazados por `M1`, pero contaminan el conteo diagnóstico (`57` vs `47` esperados).
   - **Override `CORROBORATED_ORDINAL_DPI` en `HUN`:** `DPI` (`r = +0.5386`, `n=8`) elevó a `HUN vparty_election` a `CONVERGENT_VALIDATED` a pesar de su inversión severa `r = -0.7155` frente a `vdem_annual` (donde `vdem_annual` sigue marcado `CONSTRUCT_FAILED`).
   - **Desfase calendario de `DPI2023` frente a elecciones de noviembre y cobertura `CHE`:** En `USA S1_DEV`, `DPI2023` refleja cambios presidenciales en el año de investidura (`1977, 1981, 1989, 1993`), desfasado `+1` año respecto al año electoral de noviembre (`1976, 1980, 1992`); `CHE` queda fuera de `DPI_EXEC_1D` (`46` `-999`, `3` `NaN`, `0` válidos L/C/R).
   - **`Stimson Mood` (`Mood5224.xlsx`):** Suavizado *dyad-ratios* `Tipo B`, sin `se_t` nativo, y en `S1_DEV` (`1953–1995`, Congresos `83–104`) alcanza `span_yr = 42.0 < 45.0`, clasificándose como `PANEL` (`ESPECTRAL` en el tramo completo `1953–2023`).

---

## 6. Licencias y Obligaciones Legales de Redistribución

- **Regla *ShareAlike* (`CC BY-SA 4.0`) dominante:** Al integrar series derivadas de **V-Dem / V-Party** (`CC BY-SA 4.0`) y **ParlGov** (`CC BY-SA 4.0` web / `CC0` Dataverse), cualquier publicación pública de los tensores derivados `data/canonical/` o derivados combinados **debe distribuirse bajo licencia compatible `CC BY-SA 4.0`** con atribución explícita a los autores originales.
- **Compatibilidad de fuentes secundarias:** `WDI` y `Maddison 2023` (`CC BY 4.0`), `DPI2023` (`CC BY 3.0 IGO`) y `PartyFacts` (`CC0 1.0`) son compatibles como entradas de un producto derivado bajo `CC BY-SA 4.0` manteniendo los créditos de atribución y enlaces a las licencias originales. `Voteview`, `CHES` y `Stimson Mood` requieren atribución académica explícita.
- **Restricción futura (`MARPOR/MPDS`):** Los términos académicos del WZB prohíben redistribuir los archivos crudos `MPDS*.csv` en repositorios públicos; deberán permanecer excluidos en `.gitignore`.

---

## 7. Usos Permitidos, Usos Prohibidos y Mantenimiento

- **Usos permitidos:**
  - `Tipo A` (`PARLGOV_COMPETITION`, `CHES` Tramo 1 con cierre `<= t_elección`, `DPI` corroborativo, futuro `MARPOR`): análisis topológico y validación causal estricta *walk-forward* ($t_{\mathrm{corte}} < t_{\mathrm{evento}}$).
  - `Tipo B` (`VDEM_IDEOL`, `VDEM_INST`, `VPARTY_ELECTION`, `VOTEVIEW_HOUSE`, `USA_THERMOSTAT_BIENNIAL`, `CHES` 2023/2024 reclasificado): análisis estructural retrospectivo, espacio de fases, quiralidad $L_z$ y pruebas contra nulos `IAAFT` / OU continuos.
- **Usos estrictamente PROHIBIDOS:**
  1. Reportar capacidad predictiva *ex-ante* (`ROC-AUC`) usando fuentes `Tipo B`.
  2. Ajustar umbrales, features o hiperparámetros observando `S2_OOS`, `S3_ERA` o agregados regionales antes del preregistro `SHA-256` de `Gate 2`.
  3. Puentes, interpolaciones o derivadas entre *spells* distintos separados por `RC` o `Gap_Limit`.
- **Mantenimiento y versionado:** La especificación normativa vive en [docs/DATA_QUALITY_SPEC.md](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/docs/DATA_QUALITY_SPEC.md) (archivo `v1.0` preservado en `docs/spec_history/`). Cualquier corrección posterior emitirá una versión `v1.2+` acompañada de su informe *diff* de auditoría en `reports/data_steward/`.
