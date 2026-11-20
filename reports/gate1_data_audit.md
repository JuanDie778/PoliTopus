# Auditoría Empírica y Certificación de Cierre — `Gate 1 (Spec v1.1)`

> **Fuente única de cifras:** `C:/Users/ussaa/Documents/Análisis y estudio de las tendencias políticas e ideológicas/reports/gate1_audit/gate1_data_audit.json` (SHA-256 spec `v1.1`: `1eaacf8cfd06fab5…`).
> **Guardarraíl anti-contaminación:** `0` cálculos de ciclos, espectros, `L_z`, Fitzgibbon, Jacobianos ni ecuaciones diferenciales.

---

## 1. Resumen Ejecutivo de los 6 Criterios de Salida (`Gate 1 — v1.1`)

1. **Fuentes independientes selladas con SHA-256:** `10` grupos activos (`ches, dpi, maddison, parlgov, partyfacts, stimson, vdem, voteview, vparty, wdi`).
2. **Invariantes `PoliStateTensor v1.1` (`float64 C_CONTIGUOUS`, reloj único, `0` degenerados, Anti-Tony-Blair):** `337/337` tensores verificados (`100%`).
3. **Validez convergente evaluada (taxonomía tripartita + corroboración `DPI`):** `55` `CONVERGENT_VALIDATED`, `60` `SINGLE_ELECTORAL_SOURCE`, `34` `CONSTRUCT_FAILED`.
4. **Licencias registradas en `docs/DATA_CATALOG.md`:** `21` fichas completas.
5. **Partición y cuarentena sellada (`splits_manifest.sha256`):** `16` tensores puros en `S1_DEV` (`5` países con canal ideológico primario: `USA, CRI, SWE, NLD, DEU`) y `321` tensores blindados en cuarentena (`ESP`, `COL`, `CEE_8`, `1996–2026`, agregados). Hash: `376d21503e5c4fe1…`.
6. **Trazabilidad reproducible e idempotencia:** verificado bit a bit en doble corrida.

---

## 2. Cobertura por Familia de Tensor (`RC` Primario) y Desglose `M5 v1.1`

- **Universo evaluado:** `48` países (`WEST_22 = 22`, `LATAM_18 = 18`, `CEE_8 = 8`).
- **Distribución de veredictos `M1–M6` (`RC`):** `ESPECTRAL = 84` · `PANEL = 78` · `RECHAZADO = 148`.
- **Sensibilidad `R2` serializada en `sensitivity_R2/`:** `139` tensores.

| Familia de Tensor | Reloj | `se_semantics` | `ESPECTRAL` | `PANEL` | `RECHAZADO` | Países Aceptados | Rango (`year_ref`) |
| :--- | :---: | :---: | ---: | ---: | ---: | ---: | :---: |
| `CHES_ELECTION` | `electoral` | `sampling_error` | 0 | 0 | 22 | 0 | `None–None` |
| `PARLGOV_COMPETITION` | `electoral` | `none` | 20 | 7 | 12 | 25 | `1900–2023` |
| `USA_THERMOSTAT_BIENNIAL` | `biennial` | `sampling_error` | 1 | 0 | 0 | 1 | `1953–2023` |
| `VDEM_IDEOL` | `annual` | `irt_level_se` | 25 | 23 | 49 | 43 | `1900–2025` |
| `VDEM_INST` | `annual` | `irt_level_se` | 26 | 29 | 48 | 46 | `1900–2025` |
| `VOTEVIEW_HOUSE` | `biennial` | `sampling_error` | 1 | 0 | 0 | 1 | `1857–2025` |
| `VPARTY_ELECTION` | `electoral` | `irt_level_se` | 11 | 19 | 17 | 30 | `1970–2019` |

### 2.1 Desglose Explícito de `M5 v1.1`: Semántica de Error y Canales Degenerados (`P1`)

- **Tramos `RC` totales (`N >= 2`) con `DEGENERATE_CHANNEL`:** `49` (`Var(x) <= 1e-12`: **`43`** · `Flatline_Ratio >= 0.95` con `Var > 1e-12`: **`6`**).
- **Tramos completos `RC` (`Span >= 25` años y `N >= 10`, aptos por `M1`) rechazados por `DEGENERATE_CHANNEL`:** **`6`**
  - Caídos por **varianza nula (`Var(x) <= 1e-12`)**: **`0`** tramos completos *(ej. `ninguno`)*. 
  - Caídos por **meseta casi inmóvil (`Flatline_Ratio >= 0.95` con `Var(x) > 1e-12`)**: **`6`** tramos completos *(ej. `GBR_VDEM_IDEOL_RC_S1, NLD_VDEM_IDEOL_RC_S1, ARG_VDEM_IDEOL_RC_S1, CRI_VDEM_IDEOL_RC_S2, PAN_VDEM_IDEOL_RC_S1, GBR_VDEM_INST_RC_S1`)*. 
- **Rebanadas `S1_DEV` (`1945–1995`) rechazadas por `DEGENERATE_CHANNEL`:** **`2`** (`Var(x) <= 1e-12`: **`2`** · `Flatline_Ratio >= 0.95`: **`0`**; ej. `GBR_VDEM_IDEOL_S1DEV_S1, GBR_VDEM_INST_S1DEV_S1`).
- **Tramos `RC` con bandera `IRT_LEVEL_SE_ONLY` (`VPARTY_ELECTION`):** `57`.

| Método `M5` (`snr_method`) | Conteo de Canales Evaluados (`RC`) | Descripción Normativa (`v1.1`) |
| :--- | ---: | :--- |
| `coarse_clock_without_se` | 123 | Reloj bienal/electoral sin `se_t` (`ParlGov`, `Stimson Biennial`); deciden `M1–M4`. |
| `degenerate_high_flatline` | 6 | Rechazo `DEGENERATE_CHANNEL` por `Flatline_Ratio >= 0.95` (`Var(x) > 1e-12`). |
| `degenerate_zero_var` | 57 | Rechazo `DEGENERATE_CHANNEL` por `Var(x) <= 1e-12`. |
| `gsjs_temporal` | 321 | Diferencias de 2.º orden `GSJS` en malla anual densa (`V-Dem` anual / sin `se_t`). |
| `insufficient_n` | 5 | Tramo ultra-corto (`N < 3`), rechazado simultáneamente por `M1`. |
| `irt_level_se_only` | 105 | Reloj electoral con `_sd` transversal IRT (`V-Party`); etiquetado `IRT_LEVEL_SE_ONLY` sin rechazo espurio. |
| `measurement_se` | 3 | `10·log10(Var(x) / mean(se²))` para errores muestrales reales (`Voteview`, `CHES`, `MARPOR`). |

---

## 3. Cobertura Ideológica e Institucional en `S1_DEV` (`1945–1995`) y Estado de `ESP` / `COL`

- **Países `S1_DEV` con canal ideológico primario aceptado:** **`5/6`** (`USA, CRI, SWE, NLD, DEU`; `GBR` queda fuera de `VDEM_IDEOL` sin rescate *post-hoc* porque `v2cacamps` es constante en `1945–1995`).

### 3.1 Tensores autorizados para `Gate 2` (`data/canonical/panels/s1_dev/`)

| `spell_id` | País | Familia | Ideológico Primario | Años (`year_ref`) | `N_obs` | `min SNR (dB)` | Veredicto |
| :--- | :---: | :--- | :---: | :---: | ---: | :---: | :---: |
| `CRI_VDEM_IDEOL_S1DEV_S3` | `CRI` | `VDEM_IDEOL` | `True` | `1950–1995` | 46 | `+17.66` | **ESPECTRAL** |
| `CRI_VDEM_INST_S1DEV_S3` | `CRI` | `VDEM_INST` | `False` | `1950–1995` | 46 | `+17.66` | **ESPECTRAL** |
| `DEU_PARLGOV_COMPETITION_S1DEV_S2` | `DEU` | `PARLGOV_COMPETITION` | `False` | `1949–1994` | 13 | `NO_EVAL` | **PANEL** |
| `DEU_VDEM_IDEOL_S1DEV_S2` | `DEU` | `VDEM_IDEOL` | `True` | `1949–1995` | 47 | `+10.42` | **ESPECTRAL** |
| `DEU_VDEM_INST_S1DEV_S2` | `DEU` | `VDEM_INST` | `False` | `1949–1995` | 47 | `+12.01` | **ESPECTRAL** |
| `GBR_PARLGOV_COMPETITION_S1DEV_S2` | `GBR` | `PARLGOV_COMPETITION` | `False` | `1945–1992` | 14 | `NO_EVAL` | **ESPECTRAL** |
| `NLD_PARLGOV_COMPETITION_S1DEV_S2` | `NLD` | `PARLGOV_COMPETITION` | `False` | `1946–1994` | 15 | `NO_EVAL` | **ESPECTRAL** |
| `NLD_VDEM_IDEOL_S1DEV_S2` | `NLD` | `VDEM_IDEOL` | `True` | `1946–1995` | 50 | `+11.96` | **ESPECTRAL** |
| `NLD_VDEM_INST_S1DEV_S2` | `NLD` | `VDEM_INST` | `False` | `1946–1995` | 50 | `+11.96` | **ESPECTRAL** |
| `SWE_PARLGOV_COMPETITION_S1DEV_S1` | `SWE` | `PARLGOV_COMPETITION` | `False` | `1948–1994` | 16 | `NO_EVAL` | **ESPECTRAL** |
| `SWE_VDEM_IDEOL_S1DEV_S1` | `SWE` | `VDEM_IDEOL` | `True` | `1945–1995` | 51 | `+12.16` | **ESPECTRAL** |
| `SWE_VDEM_INST_S1DEV_S1` | `SWE` | `VDEM_INST` | `False` | `1945–1995` | 51 | `+12.16` | **ESPECTRAL** |
| `USA_USA_THERMOSTAT_BIENNIAL_S1DEV_S1` | `USA` | `USA_THERMOSTAT_BIENNIAL` | `True` | `1953–1995` | 22 | `+15.25` | **PANEL** |
| `USA_VDEM_IDEOL_S1DEV_S1` | `USA` | `VDEM_IDEOL` | `True` | `1945–1995` | 51 | `+8.15` | **ESPECTRAL** |
| `USA_VDEM_INST_S1DEV_S1` | `USA` | `VDEM_INST` | `False` | `1945–1995` | 51 | `+8.15` | **ESPECTRAL** |
| `USA_VOTEVIEW_HOUSE_S1DEV_S1` | `USA` | `VOTEVIEW_HOUSE` | `True` | `1945–1995` | 26 | `+12.06` | **ESPECTRAL** |

### 3.2 Preparación de `ESP` y `COL` en Cuarentena Estricta (`Gate 3` — Pregunta #3 del Manifiesto)

| `spell_id` | País | Familia | Años (`year_ref`) | `N_obs` | Veredicto | Visibilidad / Cuarentena | `allowed_in_gate2` |
| :--- | :---: | :--- | :---: | ---: | :---: | :--- | :---: |
| `COL_VDEM_IDEOL_RC_S2` | `COL` | `VDEM_IDEOL` | `1959–2025` | 67 | **ESPECTRAL** | `S2_OOS_AND_S3_ERA` | `False` |
| `COL_VDEM_INST_RC_S2` | `COL` | `VDEM_INST` | `1959–2025` | 67 | **ESPECTRAL** | `S2_OOS_AND_S3_ERA` | `False` |
| `COL_VPARTY_ELECTION_RC_S1` | `COL` | `VPARTY_ELECTION` | `1970–2018` | 14 | **ESPECTRAL** | `S2_OOS_AND_S3_ERA` | `False` |
| `ESP_PARLGOV_COMPETITION_RC_S1` | `ESP` | `PARLGOV_COMPETITION` | `1977–2019` | 15 | **PANEL** | `S2_OOS_AND_S3_ERA` | `False` |
| `ESP_VDEM_IDEOL_RC_S2` | `ESP` | `VDEM_IDEOL` | `1977–2025` | 49 | **ESPECTRAL** | `S2_OOS_AND_S3_ERA` | `False` |
| `ESP_VDEM_INST_RC_S2` | `ESP` | `VDEM_INST` | `1977–2025` | 49 | **ESPECTRAL** | `S2_OOS_AND_S3_ERA` | `False` |
| `ESP_VPARTY_ELECTION_RC_S1` | `ESP` | `VPARTY_ELECTION` | `1977–2019` | 14 | **PANEL** | `S2_OOS_AND_S3_ERA` | `False` |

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

## 5. Auditoría de Validez Convergente Inter-Fuente (§3.1)

| Estado (`convergence_status`) | Conteo | Significado Operativo |
| :--- | ---: | :--- |
| `CONVERGENT_VALIDATED` | 55 | `n >= 8` y `r >= 0.50` (`ELECTORAL_PEER`, `ANNUAL_CROSS_CLOCK` o `CORROBORATED_ORDINAL_DPI`). |
| `SINGLE_ELECTORAL_SOURCE` | 60 | Sin segundo par continuo en el mismo eje/reloj con `n >= 8` (y sin inversión `r <= -0.35`). |
| `CONSTRUCT_FAILED` | 34 | `static_party`, fallo en el mismo reloj/eje o inversión severa `r <= -0.35`. Bloqueado como primario. |

### Muestra de cruces convergentes representativos

| País | Fuente Objetivo | Modo de Validación | Par Contrastado | `n` | `r` de Pearson | Estado |
| :---: | :--- | :--- | :--- | ---: | ---: | :--- |
| `BRA` | `vdem_annual` | `ANNUAL_CROSS_CLOCK` | `vparty_election` | 9 | `+0.583` | `CONVERGENT_VALIDATED` |
| `BRA` | `vparty_election` | `ANNUAL_CROSS_CLOCK` | `vdem_annual` | 9 | `+0.583` | `CONVERGENT_VALIDATED` |
| `CHL` | `vdem_annual` | `ANNUAL_CROSS_CLOCK` | `vparty_election` | 8 | `+0.815` | `CONVERGENT_VALIDATED` |
| `CHL` | `vparty_election` | `ANNUAL_CROSS_CLOCK` | `vdem_annual` | 8 | `+0.815` | `CONVERGENT_VALIDATED` |
| `COL` | `vdem_annual` | `SINGLE_ANNUAL_POLICY_STOCK` | `vparty_election` | 14 | `+0.030` | `SINGLE_ELECTORAL_SOURCE` |
| `COL` | `vparty_election` | `SINGLE_ELECTORAL_CROSS_CLOCK_SUBTHRESHOLD` | `vdem_annual` | 14 | `+0.030` | `SINGLE_ELECTORAL_SOURCE` |
| `CRI` | `vdem_annual` | `ANNUAL_CROSS_CLOCK` | `vparty_election` | 13 | `+0.772` | `CONVERGENT_VALIDATED` |
| `CRI` | `vparty_election` | `ANNUAL_CROSS_CLOCK` | `vdem_annual` | 13 | `+0.772` | `CONVERGENT_VALIDATED` |
| `DEU` | `ches_eu_trend` | `NO_PEER_WITH_MIN_OVERLAP` | `—` | 5 | `—` | `SINGLE_ELECTORAL_SOURCE` |
| `DEU` | `parlgov_static_left_right` | `STATIC_PARTY_PROHIBITED` | `vparty_election` | 13 | `-0.031` | `CONSTRUCT_FAILED` |
| `DEU` | `vdem_annual` | `SINGLE_ANNUAL_POLICY_STOCK` | `vparty_election` | 13 | `+0.072` | `SINGLE_ELECTORAL_SOURCE` |
| `DEU` | `vparty_election` | `SINGLE_ELECTORAL_CROSS_CLOCK_SUBTHRESHOLD` | `vdem_annual` | 13 | `+0.072` | `SINGLE_ELECTORAL_SOURCE` |
| `ESP` | `ches_eu_trend` | `NO_PEER_WITH_MIN_OVERLAP` | `—` | 6 | `—` | `SINGLE_ELECTORAL_SOURCE` |
| `ESP` | `parlgov_static_left_right` | `STATIC_PARTY_PROHIBITED` | `vparty_election` | 14 | `+0.713` | `CONSTRUCT_FAILED` |
| `ESP` | `vdem_annual` | `ANNUAL_CROSS_CLOCK` | `vparty_election` | 14 | `+0.543` | `CONVERGENT_VALIDATED` |
| `ESP` | `vparty_election` | `ANNUAL_CROSS_CLOCK` | `vdem_annual` | 14 | `+0.543` | `CONVERGENT_VALIDATED` |
| `GBR` | `ches_eu_trend` | `NO_PEER_WITH_MIN_OVERLAP` | `—` | 6 | `—` | `SINGLE_ELECTORAL_SOURCE` |
| `GBR` | `parlgov_static_left_right` | `STATIC_PARTY_PROHIBITED` | `vparty_election` | 13 | `-0.061` | `CONSTRUCT_FAILED` |
| `GBR` | `vdem_annual` | `CORROBORATED_ORDINAL_DPI` | `dpi_2020` | 49 | `+0.519` | `CONVERGENT_VALIDATED` |
| `GBR` | `vparty_election` | `SINGLE_ELECTORAL_CROSS_CLOCK_SUBTHRESHOLD` | `vdem_annual` | 13 | `-0.120` | `SINGLE_ELECTORAL_SOURCE` |

---

## 6. Auditoría *Red Team* de Cuarentena (`load_for_gate('G2')`)

- **Vectores de ataque ejecutados:** `11` · **Ataques bloqueados:** `11`.
- **Resultado:** `PASS_ZERO_LEAKS` — 100% de vectores adversariales (11/11) bloqueados con QuarantineViolationError (incluyendo bypass manifest_path=None, .npz forjado, .parquet S2/S3 y copia fuera de panels/s1_dev/).

---

## 7. Limitaciones Documentadas y Reglas Activas para `Gate 2`

- MARPOR / MPDS (`marpor_mpds`) permanece en estado `deferred_api_key` (servidor WZB con timeout en red y sin CSV manual en `data/raw/manual/`). En América Latina, la ideología dinámica queda cubierta por `VDEM_IDEOL` (`1900–2025`), `VPARTY_ELECTION` (`1970–2019`) y corroboración `DPI2023`, mientras `marpor.py` queda listo para ingesta inmediata si se deposita `MPDataset_MPDS2025a/2026a.csv`.
- Ingesta manual verificada con SHA-256 (`data/raw/manual/`): `Mood5224.xlsx` (`stimson_mood`, serie `Annual` en staging + familia acoplada `USA_THERMOSTAT_BIENNIAL` en reloj bienal `1953–2024` sin interpolar) y `DPI2023.csv` (`dpi_2020`, `1975–2023`, usado exclusivamente como par ordinal corroborativo `corroborative_only=True`).
- Regla obligatoria para `Gate 2` (`DATA_QUALITY_SPEC.md v1.1` §2 M5): sobre series `irt_level_se` (`VDEM_IDEOL`, `VPARTY_ELECTION`), `state_se` preserva intacta la `_sd` posterior nativa para ponderación GLS/WLS y se exigirá calibración dual del piso de ruido (`GSJS` optimista vs `mean(se_t^2)` pesimista).
- En `CHES_ELECTION`, las elecciones generales celebradas antes del cierre de campo de la ola `CHES 2024` (`2024-12-15`, incluyendo `ESP 2023-07-23` y `GBR 2024-07-04`) se reclasifican automáticamente a `Tipo B`, mientras el Tramo 1 exige `t_fieldwork_close <= t_election` para impedir cualquier fuga sub-anual.
