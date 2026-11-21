# Auditoría Empírica y Certificación de Cierre — `Gate 1 (Spec v1.2 — Oleadas USA v1.2a + v1.2b)`

> **Fuente única de cifras:** `C:/Users/ussaa/Documents/Análisis y estudio de las tendencias políticas e ideológicas/reports/gate1_audit/gate1_data_audit.json` (SHA-256 spec `v1.2`: `4a4d2d376e090645…`).
> **Guardarraíl anti-contaminación:** `0` cálculos de ciclos, espectros, momento angular, Fitzgibbon, Jacobianos ni ecuaciones diferenciales.

---

## 1. Resumen Ejecutivo de Criterios de Salida (`Gate 1 — v1.2a + v1.2b`)

1. **Fuentes independientes selladas con SHA-256:** `13` grupos activos (`anes, ches, dpi, exec_calendar, maddison, parlgov, partyfacts, stimson, ucsb_app, vdem, voteview, vparty, wdi`).
2. **Invariantes `PoliStateTensor v1.2` (`float64 C_CONTIGUOUS`, reloj único incluido `quarterly`, `0` degenerados, Anti-Tony-Blair pre-1933):** `375/375` tensores verificados (`100%`).
3. **Oleadas `USA v1.2a` (`11/11`) + `USA v1.2b` (`ANES CDF`):** `v1.2a = 11/11` aceptadas en `USA <= 1995` con `0` fallos `M3`; `v1.2b = 1` aceptada en `S1_DEV` (`F10b` `PANEL`, `1952–1994`, `N=17`; `F10` documentada `RECHAZADO` en `<= 1995` por `M1` y `ESPECTRAL` en cuarentena `1978–2024`).
4. **Cero regresiones en `16` `S1_DEV` legados y `370` tensores `v1.2a` + cierre `[P0]`:** `16/16` legados idénticos bit a bit (`True`) y `370/370` tensores `v1.2a` idénticos bit a bit en arrays (`True`); `HUN / VPARTY_ELECTION` reclasificado a `CONSTRUCT_FAILED`; canales anuales en `irt_level_se_only`: `0`.
5. **Licencias registradas en `docs/DATA_CATALOG.md`:** `25` fichas completas.
6. **Partición `P1 = Opción B` y cuarentena sellada (`splits_manifest.sha256`):** `16` tensores `S1_DEV` legados + `3` `S1_DEV v1.2` (`F4, F5, F10b`) + `9` `S1_LONG_DEV` (`USA <= 1995`), y `347` tensores blindados en cuarentena. Hash: `963cb58b34c8197d…`.
7. **Cumplimiento *Red Team* (`15` vectores) e idempotencia:** `15/15` ataques bloqueados (`PASS_ZERO_LEAKS`).

---

## 2. Cobertura por Familia de Tensor (`RC` Primario) y Desglose `M5 v1.2`

- **Universo evaluado:** `48` países (`WEST_22 = 22`, `LATAM_18 = 18`, `CEE_8 = 8`).
- **Distribución de veredictos `M1–M6` (`RC`):** `ESPECTRAL = 97` · `PANEL = 78` · `RECHAZADO = 148`.
- **Sensibilidad `R2` serializada en `sensitivity_R2/`:** `152` tensores.

| Familia de Tensor | Reloj | `se_semantics` | `ESPECTRAL` | `PANEL` | `RECHAZADO` | Países Aceptados | Rango (`year_ref`) |
| :--- | :---: | :---: | ---: | ---: | ---: | ---: | :---: |
| `CHES_ELECTION` | `electoral` | `sampling_error` | 0 | 0 | 22 | 0 | `None–None` |
| `PARLGOV_COMPETITION` | `electoral` | `none` | 20 | 7 | 12 | 25 | `1900–2023` |
| `USA_ANES_AFFECT_BIENNIAL` | `biennial` | `sampling_error` | 1 | 0 | 0 | 1 | `1978–2024` |
| `USA_ANES_PARTY_AFFECT_LIKES` | `biennial` | `sampling_error` | 1 | 0 | 0 | 1 | `1952–2004` |
| `USA_EXEC_APPROVAL_QUARTERLY` | `quarterly` | `sampling_error` | 1 | 0 | 1 | 1 | `1945–2025` |
| `USA_EXEC_COMPETITION_BIENNIAL` | `biennial` | `exact_count` | 1 | 0 | 0 | 1 | `1857–2025` |
| `USA_HOUSE_POPVOTE_BIENNIAL` | `biennial` | `none` | 1 | 0 | 0 | 1 | `1900–2018` |
| `USA_INST_EROSION_ANNUAL` | `annual` | `none` | 1 | 0 | 0 | 1 | `1900–2025` |
| `USA_MACRO_POLITY_ANNUAL` | `annual` | `none` | 1 | 0 | 0 | 1 | `1952–2024` |
| `USA_MOOD_QUARTERLY` | `quarterly` | `none` | 1 | 0 | 0 | 1 | `1958–2024` |
| `USA_PARTY_POLES_HOUSE` | `biennial` | `sampling_error` | 1 | 0 | 0 | 1 | `1857–2025` |
| `USA_PARTY_POLES_SENATE` | `biennial` | `sampling_error` | 1 | 0 | 0 | 1 | `1857–2025` |
| `USA_PRES_ELECTION_INCUMBENCY` | `electoral` | `none` | 1 | 0 | 0 | 1 | `1828–2024` |
| `USA_THERMOSTAT_BIENNIAL` | `biennial` | `sampling_error` | 1 | 0 | 0 | 1 | `1953–2023` |
| `USA_VOTEVIEW_BICAMERAL_BIENNIAL` | `biennial` | `sampling_error` | 1 | 0 | 0 | 1 | `1857–2025` |
| `USA_VOTEVIEW_TRIFECTA_BIENNIAL` | `biennial` | `sampling_error` | 1 | 0 | 0 | 1 | `1933–2025` |
| `VDEM_IDEOL` | `annual` | `irt_level_se` | 25 | 23 | 49 | 43 | `1900–2025` |
| `VDEM_INST` | `annual` | `irt_level_se` | 26 | 29 | 48 | 46 | `1900–2025` |
| `VOTEVIEW_HOUSE` | `biennial` | `sampling_error` | 1 | 0 | 0 | 1 | `1857–2025` |
| `VPARTY_ELECTION` | `electoral` | `irt_level_se` | 11 | 19 | 16 | 30 | `1970–2019` |

### 2.1 Desglose Explícito de `M5 v1.2`: Semántica de Error, `exact_count` y Canales Degenerados

- **Tramos `RC` totales (`N >= 2`) con `DEGENERATE_CHANNEL`:** `49` (`Var(x) <= 1e-12`: **`43`** · `Flatline_Ratio >= 0.95` con `Var > 1e-12`: **`6`**).
- **Tramos completos `RC` (`aptos por M1`) rechazados por `DEGENERATE_CHANNEL`:** **`6`**
  - Caídos por **varianza nula (`Var(x) <= 1e-12`)**: **`0`** tramos completos *(ej. `ninguno`)*. 
  - Caídos por **meseta casi inmóvil (`Flatline_Ratio >= 0.95` con `Var(x) > 1e-12`)**: **`6`** tramos completos *(ej. `GBR_VDEM_IDEOL_RC_S1, NLD_VDEM_IDEOL_RC_S1, ARG_VDEM_IDEOL_RC_S1, CRI_VDEM_IDEOL_RC_S2, PAN_VDEM_IDEOL_RC_S1, GBR_VDEM_INST_RC_S1`)*. 
- **Rebanadas `S1_DEV` (`1945–1995`) rechazadas por `DEGENERATE_CHANNEL`:** **`2`** (`Var(x) <= 1e-12`: **`2`** · `Flatline_Ratio >= 0.95`: **`0`**; ej. `GBR_VDEM_IDEOL_S1DEV_S1, GBR_VDEM_INST_S1DEV_S1`).
- **Tramos `RC` con bandera `IRT_LEVEL_SE_ONLY` (`VPARTY_ELECTION`):** `45`.

| Método `M5` (`snr_method`) | Conteo de Canales Evaluados (`RC`) | Descripción Normativa (`v1.2`) |
| :--- | ---: | :--- |
| `coarse_clock_without_se` | 131 | Reloj bienal/electoral sin `se_t` (`ParlGov`, `Stimson Biennial`, `F1/F6/F9`); deciden `M1–M4`. |
| `degenerate_high_flatline` | 6 | Rechazo `DEGENERATE_CHANNEL` por `Flatline_Ratio >= 0.95` (`Var(x) > 1e-12`). |
| `degenerate_zero_var` | 57 | Rechazo `DEGENERATE_CHANNEL` por `Var(x) <= 1e-12`. |
| `exact_count` | 11 | Acumuladores deterministas ZOH y contadores constitucionales (`EXACT_DETERMINISTIC`, sin ruido muestral). |
| `gsjs_temporal` | 326 | Diferencias de 2.º orden `GSJS` en malla densa `annual` / `quarterly` (`V-Dem`, `Stimson`). |
| `insufficient_n` | 17 | Tramo ultra-corto (`N < 4`, parche `P0-1`), rechazado simultáneamente por `M1`. |
| `irt_level_se_only` | 90 | Reloj electoral grueso con `_sd` transversal IRT (`V-Party`); etiquetado `IRT_LEVEL_SE_ONLY`. |
| `measurement_se` | 30 | `10·log10(Var(x) / mean(se²))` para errores muestrales reales (`Voteview`, `Gallup`, `CHES`, `MARPOR`). |

### 2.2 Aceptación y Paridad de las 11 Familias `USA Gold-Standard Lab` (`Oleada v1.2a`, `<= 1995`)

| Código | Familia (`family_id`) | Reloj | Clase | Partición `<= 1995` | Ventana `<= 1995` | `N_obs` | `Span (y)` | `CV_dt` | `M3` | Veredicto | Paridad Pliego |
| :---: | :--- | :---: | :---: | :---: | :---: | ---: | ---: | ---: | :---: | :---: | :---: |
| `F1` | `USA_EXEC_COMPETITION_BIENNIAL` | `biennial` | `A` | `S1_LONG_DEV` | `1857–1995` | 70 | `137.84` | `0.0098` | `True` | **ESPECTRAL** | `EXACT_PARITY` |
| `F2a` | `USA_VOTEVIEW_BICAMERAL_BIENNIAL` | `biennial` | `B` | `S1_LONG_DEV` | `1857–1995` | 70 | `137.84` | `0.0098` | `True` | **ESPECTRAL** | `EXACT_PARITY` |
| `F2b` | `USA_VOTEVIEW_TRIFECTA_BIENNIAL` | `biennial` | `B` | `S1_LONG_DEV` | `1933–1995` | 32 | `61.84` | `0.0146` | `True` | **ESPECTRAL** | `EXACT_PARITY` |
| `F3a` | `USA_PARTY_POLES_HOUSE` | `biennial` | `B` | `S1_LONG_DEV` | `1857–1995` | 70 | `137.84` | `0.0098` | `True` | **ESPECTRAL** | `EXACT_PARITY` |
| `F3b` | `USA_PARTY_POLES_SENATE` | `biennial` | `B` | `S1_LONG_DEV` | `1857–1995` | 70 | `137.84` | `0.0098` | `True` | **ESPECTRAL** | `EXACT_PARITY` |
| `F4` | `USA_MACRO_POLITY_ANNUAL` | `annual` | `B` | `S1_DEV` | `1952–1995` | 44 | `43.00` | `0.0000` | `True` | **PANEL** | `EXACT_PARITY` |
| `F5` | `USA_MOOD_QUARTERLY` | `quarterly` | `B` | `S1_DEV` | `1958–1995` | 149 | `37.00` | `0.0000` | `True` | **PANEL** | `EXACT_PARITY` |
| `F6` | `USA_HOUSE_POPVOTE_BIENNIAL` | `biennial` | `A` | `S1_LONG_DEV` | `1900–1994` | 48 | `93.99` | `0.0049` | `True` | **ESPECTRAL** | `EXACT_PARITY` |
| `F7` | `USA_INST_EROSION_ANNUAL` | `annual` | `B` | `S1_LONG_DEV` | `1900–1995` | 96 | `95.00` | `0.0000` | `True` | **ESPECTRAL** | `EXACT_PARITY` |
| `F8` | `USA_EXEC_APPROVAL_QUARTERLY` | `quarterly` | `A` | `S1_LONG_DEV` | `1945–1995` | 196 | `50.50` | `0.2045` | `True` | **ESPECTRAL** | `NEW_PHASE1B_VERIFIED` |
| `F9` | `USA_PRES_ELECTION_INCUMBENCY` | `electoral` | `A` | `S1_LONG_DEV` | `1828–1992` | 42 | `164.00` | `0.0022` | `True` | **ESPECTRAL** | `NEW_PHASE1B_VERIFIED` |

### 2.3 Aceptación de la `Oleada v1.2b` (`ANES CDF F10 / F10b` y Estado `F11 MARPOR`)

| Código | Familia (`family_id`) | Reloj | Clase | Ventana `<= 1995` | `N_obs <= 1995` | `Span <= 1995 (y)` | Veredicto `<= 1995` | Veredicto Global (`RC`) | Nota |
| :---: | :--- | :---: | :---: | :---: | ---: | ---: | :---: | :---: | :--- |
| `F10` | `USA_ANES_AFFECT_BIENNIAL` | `biennial` | `A` | `1978–1994` | 9 | `16.00` | **RECHAZADO** | `ESPECTRAL` | Termómetros VCF0218/0224 inician en 1978 (N=9, Span=16.0y < 25.0y -> RECHAZADO por M1 en <=1995); ESPECTRAL global (1978–2024) en cuarentena G3. |
| `F10b` | `USA_ANES_PARTY_AFFECT_LIKES` | `biennial` | `A` | `1952–1994` | 17 | `42.00` | **PANEL** | `ESPECTRAL` | Rebanada <=1995 aceptada en S1_DEV (likes/dislikes 1952–1994, 17 olas) + ESPECTRAL global en by_country/USA/. |

---

## 3. Cobertura en `S1_DEV` (`1945–1995`), `S1_LONG_DEV` (`USA <= 1995`) y Estado de `ESP` / `COL`

- **Países `S1_DEV` con canal ideológico primario aceptado:** **`5/6`** (`USA, CRI, SWE, NLD, DEU`).

### 3.1 Tensores `S1_DEV` legados (`16` intactos) + extensiones `v1.2a` en `panels/s1_dev/`

| `spell_id` | País | Familia | Bucket G2 | Años (`year_ref`) | `N_obs` | `min SNR (dB)` | Veredicto |
| :--- | :---: | :--- | :---: | :---: | ---: | :---: | :---: |
| `CRI_VDEM_IDEOL_S1DEV_S3` | `CRI` | `VDEM_IDEOL` | `s1_dev_legacy` | `1950–1995` | 46 | `+17.66` | **ESPECTRAL** |
| `CRI_VDEM_INST_S1DEV_S3` | `CRI` | `VDEM_INST` | `s1_dev_legacy` | `1950–1995` | 46 | `+17.66` | **ESPECTRAL** |
| `DEU_PARLGOV_COMPETITION_S1DEV_S2` | `DEU` | `PARLGOV_COMPETITION` | `s1_dev_legacy` | `1949–1994` | 13 | `NO_EVAL` | **PANEL** |
| `DEU_VDEM_IDEOL_S1DEV_S2` | `DEU` | `VDEM_IDEOL` | `s1_dev_legacy` | `1949–1995` | 47 | `+10.42` | **ESPECTRAL** |
| `DEU_VDEM_INST_S1DEV_S2` | `DEU` | `VDEM_INST` | `s1_dev_legacy` | `1949–1995` | 47 | `+12.01` | **ESPECTRAL** |
| `GBR_PARLGOV_COMPETITION_S1DEV_S2` | `GBR` | `PARLGOV_COMPETITION` | `s1_dev_legacy` | `1945–1992` | 14 | `NO_EVAL` | **ESPECTRAL** |
| `NLD_PARLGOV_COMPETITION_S1DEV_S2` | `NLD` | `PARLGOV_COMPETITION` | `s1_dev_legacy` | `1946–1994` | 15 | `NO_EVAL` | **ESPECTRAL** |
| `NLD_VDEM_IDEOL_S1DEV_S2` | `NLD` | `VDEM_IDEOL` | `s1_dev_legacy` | `1946–1995` | 50 | `+11.96` | **ESPECTRAL** |
| `NLD_VDEM_INST_S1DEV_S2` | `NLD` | `VDEM_INST` | `s1_dev_legacy` | `1946–1995` | 50 | `+11.96` | **ESPECTRAL** |
| `SWE_PARLGOV_COMPETITION_S1DEV_S1` | `SWE` | `PARLGOV_COMPETITION` | `s1_dev_legacy` | `1948–1994` | 16 | `NO_EVAL` | **ESPECTRAL** |
| `SWE_VDEM_IDEOL_S1DEV_S1` | `SWE` | `VDEM_IDEOL` | `s1_dev_legacy` | `1945–1995` | 51 | `+12.16` | **ESPECTRAL** |
| `SWE_VDEM_INST_S1DEV_S1` | `SWE` | `VDEM_INST` | `s1_dev_legacy` | `1945–1995` | 51 | `+12.16` | **ESPECTRAL** |
| `USA_USA_THERMOSTAT_BIENNIAL_S1DEV_S1` | `USA` | `USA_THERMOSTAT_BIENNIAL` | `s1_dev_legacy` | `1953–1995` | 22 | `+15.25` | **PANEL** |
| `USA_VDEM_IDEOL_S1DEV_S1` | `USA` | `VDEM_IDEOL` | `s1_dev_legacy` | `1945–1995` | 51 | `+8.15` | **ESPECTRAL** |
| `USA_VDEM_INST_S1DEV_S1` | `USA` | `VDEM_INST` | `s1_dev_legacy` | `1945–1995` | 51 | `+8.15` | **ESPECTRAL** |
| `USA_VOTEVIEW_HOUSE_S1DEV_S1` | `USA` | `VOTEVIEW_HOUSE` | `s1_dev_legacy` | `1945–1995` | 26 | `+12.06` | **ESPECTRAL** |
| `USA_USA_ANES_PARTY_AFFECT_LIKES_S1DEV_S1` | `USA` | `USA_ANES_PARTY_AFFECT_LIKES` | `s1_dev_v12_ext` | `1952–1994` | 17 | `+12.01` | **PANEL** |
| `USA_USA_MACRO_POLITY_ANNUAL_S1DEV_S1` | `USA` | `USA_MACRO_POLITY_ANNUAL` | `s1_dev_v12_ext` | `1952–1995` | 44 | `+9.19` | **PANEL** |
| `USA_USA_MOOD_QUARTERLY_S1DEV_S1` | `USA` | `USA_MOOD_QUARTERLY` | `s1_dev_v12_ext` | `1958–1995` | 149 | `+12.12` | **PANEL** |

### 3.2 Tensores históricos largos de EE. UU. en `panels/s1_long_dev/` (`P1 = Opción B`, `USA <= 1995`)

| `spell_id` | Familia | Reloj | Clase | Años (`year_ref`) | `N_obs` | `Span (y)` | `min SNR (dB)` | Veredicto |
| :--- | :--- | :---: | :---: | :---: | ---: | ---: | :---: | :---: |
| `USA_USA_EXEC_APPROVAL_QUARTERLY_S1LONG_S2` | `USA_EXEC_APPROVAL_QUARTERLY` | `quarterly` | `A` | `1945–1995` | 196 | `50.50` | `+17.01` | **ESPECTRAL** |
| `USA_USA_EXEC_COMPETITION_BIENNIAL_S1LONG_S1` | `USA_EXEC_COMPETITION_BIENNIAL` | `biennial` | `A` | `1857–1995` | 70 | `137.84` | `NO_EVAL` | **ESPECTRAL** |
| `USA_USA_HOUSE_POPVOTE_BIENNIAL_S1LONG_S1` | `USA_HOUSE_POPVOTE_BIENNIAL` | `biennial` | `A` | `1900–1994` | 48 | `93.99` | `NO_EVAL` | **ESPECTRAL** |
| `USA_USA_INST_EROSION_ANNUAL_S1LONG_S1` | `USA_INST_EROSION_ANNUAL` | `annual` | `B` | `1900–1995` | 96 | `95.00` | `+15.83` | **ESPECTRAL** |
| `USA_USA_PARTY_POLES_HOUSE_S1LONG_S1` | `USA_PARTY_POLES_HOUSE` | `biennial` | `B` | `1857–1995` | 70 | `137.84` | `+5.96` | **ESPECTRAL** |
| `USA_USA_PARTY_POLES_SENATE_S1LONG_S1` | `USA_PARTY_POLES_SENATE` | `biennial` | `B` | `1857–1995` | 70 | `137.84` | `+2.90` | **ESPECTRAL** |
| `USA_USA_PRES_ELECTION_INCUMBENCY_S1LONG_S1` | `USA_PRES_ELECTION_INCUMBENCY` | `electoral` | `A` | `1828–1992` | 42 | `164.00` | `NO_EVAL` | **ESPECTRAL** |
| `USA_USA_VOTEVIEW_BICAMERAL_BIENNIAL_S1LONG_S1` | `USA_VOTEVIEW_BICAMERAL_BIENNIAL` | `biennial` | `B` | `1857–1995` | 70 | `137.84` | `+5.94` | **ESPECTRAL** |
| `USA_USA_VOTEVIEW_TRIFECTA_BIENNIAL_S1LONG_S1` | `USA_VOTEVIEW_TRIFECTA_BIENNIAL` | `biennial` | `B` | `1933–1995` | 32 | `61.84` | `+3.64` | **ESPECTRAL** |

### 3.3 Preparación de `ESP` y `COL` en Cuarentena Estricta (`Gate 3` — Pregunta #3 del Manifiesto)

| `spell_id` | País | Familia | Años (`year_ref`) | `N_obs` | Veredicto | Visibilidad / Cuarentena | `allowed_in_gate2` |
| :--- | :---: | :--- | :---: | ---: | :---: | :--- | :---: |
| `COL_VDEM_IDEOL_RC_S2` | `COL` | `VDEM_IDEOL` | `1959–2025` | 67 | **ESPECTRAL** | `S2_OOS_AND_S3_MODERN_HOLDOUT` | `False` |
| `COL_VDEM_INST_RC_S2` | `COL` | `VDEM_INST` | `1959–2025` | 67 | **ESPECTRAL** | `S2_OOS_AND_S3_MODERN_HOLDOUT` | `False` |
| `COL_VPARTY_ELECTION_RC_S1` | `COL` | `VPARTY_ELECTION` | `1970–2018` | 14 | **ESPECTRAL** | `S2_OOS_AND_S3_MODERN_HOLDOUT` | `False` |
| `ESP_PARLGOV_COMPETITION_RC_S1` | `ESP` | `PARLGOV_COMPETITION` | `1977–2019` | 15 | **PANEL** | `S2_OOS_AND_S3_MODERN_HOLDOUT` | `False` |
| `ESP_VDEM_IDEOL_RC_S2` | `ESP` | `VDEM_IDEOL` | `1977–2025` | 49 | **ESPECTRAL** | `S2_OOS_AND_S3_MODERN_HOLDOUT` | `False` |
| `ESP_VDEM_INST_RC_S2` | `ESP` | `VDEM_INST` | `1977–2025` | 49 | **ESPECTRAL** | `S2_OOS_AND_S3_MODERN_HOLDOUT` | `False` |
| `ESP_VPARTY_ELECTION_RC_S1` | `ESP` | `VPARTY_ELECTION` | `1977–2019` | 14 | **PANEL** | `S2_OOS_AND_S3_MODERN_HOLDOUT` | `False` |

---

## 4. Agregados Macro-Regionales y Control de Sesgo de Composición (§4.4)

| Agregado ID | Región | Canasta | Ponderación | Años (`year_start–year_end`) | `N_obs` | `n_countries` (`min–max`) | Veredicto | Cuarentena |
| :--- | :---: | :---: | :---: | :---: | ---: | :---: | :---: | :---: |
| `WEST_DEM_VDEM_IDEOL_UNBALANCED_RC_EQW` | `WEST_DEM` | `UNBALANCED_RC` | `EQW` | `1900–2025` | 126 | `9–22` | **ESPECTRAL** | `QUARANTINED_AGGREGATE_OR_PANEL` |
| `WEST_DEM_VDEM_IDEOL_UNBALANCED_RC_POPW` | `WEST_DEM` | `UNBALANCED_RC` | `POPW` | `1900–2025` | 126 | `9–22` | **ESPECTRAL** | `QUARANTINED_AGGREGATE_OR_PANEL` |
| `WEST_DEM_VDEM_INST_UNBALANCED_RC_EQW` | `WEST_DEM` | `UNBALANCED_RC` | `EQW` | `1900–2025` | 126 | `9–22` | **ESPECTRAL** | `QUARANTINED_AGGREGATE_OR_PANEL` |
| `WEST_DEM_VDEM_INST_UNBALANCED_RC_POPW` | `WEST_DEM` | `UNBALANCED_RC` | `POPW` | `1900–2025` | 126 | `9–22` | **ESPECTRAL** | `QUARANTINED_AGGREGATE_OR_PANEL` |
| `WEST_DEM_VDEM_IDEOL_BALANCED_POST1950_EQW` | `WEST_DEM` | `BALANCED_POST1950` | `EQW` | `1950–2025` | 76 | `18–18` | **ESPECTRAL** | `QUARANTINED_AGGREGATE_OR_PANEL` |
| `WEST_DEM_VDEM_IDEOL_BALANCED_POST1950_POPW` | `WEST_DEM` | `BALANCED_POST1950` | `POPW` | `1950–2025` | 76 | `18–18` | **ESPECTRAL** | `QUARANTINED_AGGREGATE_OR_PANEL` |
| `WEST_DEM_VDEM_INST_BALANCED_POST1950_EQW` | `WEST_DEM` | `BALANCED_POST1950` | `EQW` | `1950–2025` | 76 | `18–18` | **ESPECTRAL** | `QUARANTINED_AGGREGATE_OR_PANEL` |
| `WEST_DEM_VDEM_INST_BALANCED_POST1950_POPW` | `WEST_DEM` | `BALANCED_POST1950` | `POPW` | `1950–2025` | 76 | `18–18` | **ESPECTRAL** | `QUARANTINED_AGGREGATE_OR_PANEL` |
| `WEST_DEM_VDEM_IDEOL_BALANCED_POST1980_EQW` | `WEST_DEM` | `BALANCED_POST1980` | `EQW` | `1980–2025` | 46 | `21–21` | **PANEL** | `QUARANTINED_AGGREGATE_OR_PANEL` |
| `WEST_DEM_VDEM_IDEOL_BALANCED_POST1980_POPW` | `WEST_DEM` | `BALANCED_POST1980` | `POPW` | `1980–2025` | 46 | `21–21` | **PANEL** | `QUARANTINED_AGGREGATE_OR_PANEL` |
| `WEST_DEM_VDEM_INST_BALANCED_POST1980_EQW` | `WEST_DEM` | `BALANCED_POST1980` | `EQW` | `1980–2025` | 46 | `21–21` | **PANEL** | `QUARANTINED_AGGREGATE_OR_PANEL` |
| `WEST_DEM_VDEM_INST_BALANCED_POST1980_POPW` | `WEST_DEM` | `BALANCED_POST1980` | `POPW` | `1980–2025` | 46 | `21–21` | **PANEL** | `QUARANTINED_AGGREGATE_OR_PANEL` |
| `LATAM_DEM_VDEM_IDEOL_UNBALANCED_RC_EQW` | `LATAM_DEM` | `UNBALANCED_RC` | `EQW` | `1900–2025` | 126 | `4–18` | **ESPECTRAL** | `QUARANTINED_AGGREGATE_OR_PANEL` |
| `LATAM_DEM_VDEM_IDEOL_UNBALANCED_RC_POPW` | `LATAM_DEM` | `UNBALANCED_RC` | `POPW` | `1900–2025` | 126 | `4–18` | **ESPECTRAL** | `QUARANTINED_AGGREGATE_OR_PANEL` |
| `LATAM_DEM_VDEM_INST_UNBALANCED_RC_EQW` | `LATAM_DEM` | `UNBALANCED_RC` | `EQW` | `1900–2025` | 126 | `4–18` | **ESPECTRAL** | `QUARANTINED_AGGREGATE_OR_PANEL` |
| `LATAM_DEM_VDEM_INST_UNBALANCED_RC_POPW` | `LATAM_DEM` | `UNBALANCED_RC` | `POPW` | `1900–2025` | 126 | `4–18` | **ESPECTRAL** | `QUARANTINED_AGGREGATE_OR_PANEL` |
| `LATAM_DEM_VDEM_IDEOL_BALANCED_POST1980_EQW` | `LATAM_DEM` | `BALANCED_POST1980` | `EQW` | `1980–2025` | 46 | `5–5` | **PANEL** | `QUARANTINED_AGGREGATE_OR_PANEL` |
| `LATAM_DEM_VDEM_IDEOL_BALANCED_POST1980_POPW` | `LATAM_DEM` | `BALANCED_POST1980` | `POPW` | `1980–2025` | 46 | `5–5` | **PANEL** | `QUARANTINED_AGGREGATE_OR_PANEL` |
| `LATAM_DEM_VDEM_INST_BALANCED_POST1980_EQW` | `LATAM_DEM` | `BALANCED_POST1980` | `EQW` | `1980–2025` | 46 | `5–5` | **PANEL** | `QUARANTINED_AGGREGATE_OR_PANEL` |
| `LATAM_DEM_VDEM_INST_BALANCED_POST1980_POPW` | `LATAM_DEM` | `BALANCED_POST1980` | `POPW` | `1980–2025` | 46 | `5–5` | **PANEL** | `QUARANTINED_AGGREGATE_OR_PANEL` |

---

## 5. Auditoría de Validez Convergente Inter-Fuente y Cierre `[P0-2]` (§3.1)

| Estado (`convergence_status`) | Conteo | Significado Operativo |
| :--- | ---: | :--- |
| `CONVERGENT_VALIDATED` | 58 | `n >= 8` y `r >= 0.50` (`ELECTORAL_PEER`, `ANNUAL_CROSS_CLOCK` o `CORROBORATED_ORDINAL_DPI` sin inversión continua). |
| `SINGLE_ELECTORAL_SOURCE` | 62 | Sin segundo par continuo en el mismo eje/reloj con `n >= 8` (y sin inversión `r <= -0.35`). |
| `CONSTRUCT_FAILED` | 35 | `static_party`, fallo en el mismo reloj/eje o inversión severa `r <= -0.35`. Bloqueado como primario. |

### 5.1 Diagnósticos Convergentes de Pares `USA <= 1995` (`Q2 = A`, Cero Fuga Post-1995)

| Par Contrastado (`USA <= 1995`) | `n` | `r` de Pearson | Nota |
| :--- | ---: | :---: | :--- |
| `F2a.house_lr_center vs Nokken-Poole House dim1 (1857–1995)` | 70 | `+0.9978` | Estabilidad DW-NOMINATE frente a escalamiento por Congreso aislado. |
| `F2a.senate_lr_center vs Nokken-Poole Senate dim1 (1857–1995)` | 70 | `+0.9922` | Estabilidad Senado deduplicado (<=2 por estado). |
| `F2a.house_lr_center (dedup mean) vs VOTEVIEW_HOUSE legado (1857–1995)` | 70 | `+0.9917` | Documenta Q1=A: VOTEVIEW_HOUSE legado intacto vs Cámara deduplicada F2a. |
| `F6.incumbent_wh_house_vote_margin_2p vs F1 elected-Congress seat margin (1900–1994)` | 48 | `+0.8501` | Validez convergente voto popular legislativo V-Party vs escaños Voteview deduplicados. |
| `F8.gallup_net_approval vs F5.stimson_mood_qtr_lr (1958Q4–1995Q4)` | 146 | `-0.4343` | Diagnóstico trimestral no bloqueante (aprobación de desempeño != dirección ideológica). |
| `F9.incumbent_party_pop_vote_margin_2p vs incumbent_wh_tenure_yr_pre_elec (1828–1992)` | 42 | `-0.3300` | Señal secular de desgaste ejecutivo ('cost of ruling') en 42 elecciones presidenciales <= 1992. |
| `F10b.affective_polarization_likes vs F3a pole spread (rep_p90 - dem_p10) (1952–1994)` | 17 | `-0.2423` | Diagnóstico no bloqueante polarización afectiva ciudadana vs polarización de polos élite. |
| `F10.mean_lr_selfplacement vs F4.stimson_mood_annual_lr (1978–1994)` | 9 | `+0.1855` | Diagnóstico no bloqueante autoubicación simbólica ANES vs Policy Mood operativo. |

### 5.2 Muestra de cruces convergentes representativos (incluyendo `HUN` tras `P0-2`)

| País | Familia / Fuente | Modo de Validación | Par Contrastado | `n` | `r` de Pearson | Estado |
| :---: | :--- | :--- | :--- | ---: | :---: | :--- |
| `BRA` | `VDEM_IDEOL` | `ANNUAL_CROSS_CLOCK` | `vparty_election` | 9 | `+0.583` | `CONVERGENT_VALIDATED` |
| `BRA` | `VPARTY_ELECTION` | `ANNUAL_CROSS_CLOCK` | `vdem_annual` | 9 | `+0.583` | `CONVERGENT_VALIDATED` |
| `COL` | `VDEM_IDEOL` | `SINGLE_ANNUAL_POLICY_STOCK` | `vparty_election` | 14 | `+0.030` | `SINGLE_ELECTORAL_SOURCE` |
| `COL` | `VPARTY_ELECTION` | `SINGLE_ELECTORAL_CROSS_CLOCK_SUBTHRESHOLD` | `vdem_annual` | 14 | `+0.030` | `SINGLE_ELECTORAL_SOURCE` |
| `CRI` | `VDEM_IDEOL` | `ANNUAL_CROSS_CLOCK` | `vparty_election` | 13 | `+0.772` | `CONVERGENT_VALIDATED` |
| `CRI` | `VPARTY_ELECTION` | `ANNUAL_CROSS_CLOCK` | `vdem_annual` | 13 | `+0.772` | `CONVERGENT_VALIDATED` |
| `DEU` | `BLOCKED_STATIC_PARLGOV` | `STATIC_PARTY_PROHIBITED` | `vparty_election` | 13 | `-0.031` | `CONSTRUCT_FAILED` |
| `DEU` | `CHES_ELECTION` | `NO_PEER_WITH_MIN_OVERLAP` | `—` | 5 | `—` | `SINGLE_ELECTORAL_SOURCE` |
| `DEU` | `VDEM_IDEOL` | `SINGLE_ANNUAL_POLICY_STOCK` | `vparty_election` | 13 | `+0.072` | `SINGLE_ELECTORAL_SOURCE` |
| `DEU` | `VPARTY_ELECTION` | `SINGLE_ELECTORAL_CROSS_CLOCK_SUBTHRESHOLD` | `vdem_annual` | 13 | `+0.072` | `SINGLE_ELECTORAL_SOURCE` |
| `ESP` | `BLOCKED_STATIC_PARLGOV` | `STATIC_PARTY_PROHIBITED` | `vparty_election` | 14 | `+0.713` | `CONSTRUCT_FAILED` |
| `ESP` | `CHES_ELECTION` | `NO_PEER_WITH_MIN_OVERLAP` | `—` | 6 | `—` | `SINGLE_ELECTORAL_SOURCE` |
| `ESP` | `VDEM_IDEOL` | `ANNUAL_CROSS_CLOCK` | `vparty_election` | 14 | `+0.543` | `CONVERGENT_VALIDATED` |
| `ESP` | `VPARTY_ELECTION` | `ANNUAL_CROSS_CLOCK` | `vdem_annual` | 14 | `+0.543` | `CONVERGENT_VALIDATED` |
| `GBR` | `BLOCKED_STATIC_PARLGOV` | `STATIC_PARTY_PROHIBITED` | `vparty_election` | 13 | `-0.061` | `CONSTRUCT_FAILED` |
| `GBR` | `CHES_ELECTION` | `NO_PEER_WITH_MIN_OVERLAP` | `—` | 6 | `—` | `SINGLE_ELECTORAL_SOURCE` |
| `GBR` | `VDEM_IDEOL` | `CORROBORATED_ORDINAL_DPI` | `dpi_2020` | 49 | `+0.519` | `CONVERGENT_VALIDATED` |
| `GBR` | `VPARTY_ELECTION` | `SINGLE_ELECTORAL_CROSS_CLOCK_SUBTHRESHOLD` | `vdem_annual` | 13 | `-0.120` | `SINGLE_ELECTORAL_SOURCE` |
| `HUN` | `BLOCKED_STATIC_PARLGOV` | `STATIC_PARTY_PROHIBITED` | `vparty_election` | 8 | `+0.905` | `CONSTRUCT_FAILED` |
| `HUN` | `CHES_ELECTION` | `NO_PEER_WITH_MIN_OVERLAP` | `—` | 4 | `—` | `SINGLE_ELECTORAL_SOURCE` |
| `HUN` | `VDEM_IDEOL` | `ANNUAL_CROSS_CLOCK` | `vparty_election` | 8 | `-0.716` | `CONSTRUCT_FAILED` |
| `HUN` | `VPARTY_ELECTION` | `ANNUAL_CROSS_CLOCK` | `vdem_annual` | 8 | `-0.716` | `CONSTRUCT_FAILED` |
| `NLD` | `BLOCKED_STATIC_PARLGOV` | `STATIC_PARTY_PROHIBITED` | `vparty_election` | 15 | `+0.774` | `CONSTRUCT_FAILED` |
| `NLD` | `CHES_ELECTION` | `ANNUAL_CROSS_CLOCK` | `vdem_annual` | 8 | `+0.978` | `CONVERGENT_VALIDATED` |
| `NLD` | `VDEM_IDEOL` | `ANNUAL_CROSS_CLOCK` | `ches_lrecon` | 8 | `+0.868` | `CONVERGENT_VALIDATED` |
| `NLD` | `VPARTY_ELECTION` | `ANNUAL_CROSS_CLOCK` | `vdem_annual` | 15 | `+0.597` | `CONVERGENT_VALIDATED` |

---

## 6. Auditoría *Red Team* (`15` Vectores) y Diffs Criptográficos (`v1.1 -> v1.2a -> v1.2b`)

- **Vectores *Red Team* ejecutados:** `15` · **Ataques bloqueados:** `15` (`PASS_ZERO_LEAKS`).
- **Resumen *Red Team*:** 100% de vectores adversariales (15/15) bloqueados con QuarantineViolationError (incluyendo V12 fila 1996 infiltrada, V13 GBR<=1944 en s1_long_dev, V14 S2_OOS<=1944 y V15 copia no manifestada).
- **Invariancia bit a bit en arrays de los `16` tensores `S1_DEV` legados (`vs v1.1`):** **`True`** (`16/16`).
- **Diff `v1.1 -> actual`:** comunes con arrays idénticos `337/337` (`modificados = 0`, `retirados P0-2 = 0`, `añadidos = 38`).
- **Invariancia bit a bit `v1.2a -> v1.2b` (`370` tensores `v1.2a`):** **`True`** (`370/370` idénticos, `modificados = 0`, `eliminados = 0`, `añadidos en v1.2b = 5`).

---

## 7. Limitaciones Documentadas y Notas de Traspaso a `Gate 2 v1.2`

- Oleada `v1.2b` (`ANES CDF`, `anes_timeseries_cdf_csv_20260205.csv`) integrada sin alterar un solo byte de los `370` tensores `v1.2a`: `F10` (`USA_ANES_AFFECT_BIENNIAL`, termómetros `1978–2024`) alcanza `ESPECTRAL` en `by_country/USA/` (cuarentena `G3`) mientras su rebanada `<= 1995` (`1978–1994`, `N = 9`, `Span = 16.0y`) queda documentada `RECHAZADO` por `M1`; el addendum `F10b` (`USA_ANES_PARTY_AFFECT_LIKES`, `1952–2004`) entra a `panels/s1_dev/` como `PANEL` (`1952–1994`, `N = 17`, `Span = 42.0y`, `ideology_kind = 'none'`). `F11` (`MARPOR / MPDS`) permanece pendiente de CSV manual o clave API.
- En `USA_MACRO_POLITY_ANNUAL` (`F4`, `1952–1995`, `Span = 43.0y`, `N = 44`), `USA_MOOD_QUARTERLY` (`F5`, `1958Q4–1995Q4`, `Span = 37.0y`, `N = 149`) y `USA_ANES_PARTY_AFFECT_LIKES` (`F10b`, `1952–1994`, `Span = 42.0y`, `N = 17`), las rebanadas `<= 1995` entran a `Gate 2 v1.2` estrictamente como `PANEL`, alcanzando `ESPECTRAL` (`72.0y`, `66.0y` y `52.0y`) en `Gate 3`.
- Guarda obligatoria de traspaso a `Gate 2 v1.2` (§8 del Pliego): todo canal con `deterministic_counter = True` lleva `wsindy_derivative_allowed = False` en `metadata_json` y queda prohibido en estimación de derivadas crudas (restringido a `CCF`, riesgo de alternancia Q4 y condicionamiento de régimen), usando en su lugar los stocks causales ZOH `exec_exp_stock_*_d8yr` y `bipartisan_exec_stock_d8yr`.
- Regla Anti-Tony-Blair pre-1933 verificada: `F1`, `F6` y `F9` llevan `ideology_kind = 'none'` en todo el rango pre-*New Deal*; `F2b` (`USA_VOTEVIEW_TRIFECTA_BIENNIAL`) arranca en `C73` (`1933+`) con `0` reponderaciones silenciosas de presidencia.
- Ningún prerregistro sellado (`docs/PREREGISTRO_v1*.json` inexistentes): el cierre de `Gate 2 v1.2` emitirá únicamente el borrador en modo `--preview` protegido por autorización explícita de hash.
