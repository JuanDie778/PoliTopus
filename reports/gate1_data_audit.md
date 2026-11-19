# Auditoría Empírica y Certificación de Cierre — `Gate 1 (v1.0)`

> **Fuente única de cifras:** `C:/Users/ussaa/Documents/Análisis y estudio de las tendencias políticas e ideológicas/reports/gate1_audit/gate1_data_audit.json` (SHA-256 spec: `8cf7b411b0a62ab6…`).
> **Guardarraíl anti-contaminación:** `0` cálculos de ciclos, espectros, `L_z`, Fitzgibbon, Jacobianos ni ecuaciones diferenciales.

---

## 1. Resumen Ejecutivo de los 6 Criterios de Salida (`Gate 1`)

1. **Fuentes independientes selladas con SHA-256:** `8` grupos activos (`>= 3` requerido).
2. **Invariantes `PoliStateTensor v1.0` (`float64 C_CONTIGUOUS`, reloj único, Anti-Tony-Blair):** `169/169` tensores verificados (`100%`).
3. **Validez convergente evaluada (taxonomía tripartita):** `51` `CONVERGENT_VALIDATED`, `62` `SINGLE_ELECTORAL_SOURCE`, `35` `CONSTRUCT_FAILED` (estáticos/fallidos bloqueados como primarios).
4. **Licencias registradas en `docs/DATA_CATALOG.md`:** `21` fichas completas.
5. **Partición y cuarentena sellada (`splits_manifest.sha256`):** `6` tensores puros en `S1_DEV` (`USA, GBR, CRI, SWE, NLD, DEU` en `1945–1995`) y `163` tensores blindados en cuarentena (`ESP`, `COL`, `CEE_8`, `1996–2026`, agregados). Hash: `19ac481225a96cf5…`.
6. **Trazabilidad reproducible e idempotencia:** verificado sin discrepancias.

---

## 2. Cobertura por Bloque Geográfico y Familia de Tensor (`RC` Primario)

- **Universo evaluado:** `48` países (`WEST_22 = 22`, `LATAM_18 = 18`, `CEE_8 = 8`).
- **Distribución de veredictos `M1–M6` (`RC`):** `ESPECTRAL = 43` · `PANEL = 41` · `RECHAZADO = 224`.
- **Sensibilidad `R2` serializada en `sensitivity_R2/`:** `62` tensores.

| Familia de Tensor | Reloj | `ESPECTRAL` | `PANEL` | `RECHAZADO` | Países con tramo aceptado | Rango global (`year_ref`) |
| :--- | :---: | ---: | ---: | ---: | ---: | :---: |
| `CHES_ELECTION` | `electoral` | 0 | 0 | 22 | 0 | `None–None` |
| `PARLGOV_COMPETITION` | `electoral` | 20 | 7 | 12 | 25 | `1900–2023` |
| `VDEM_IDEOL` | `annual` | 6 | 10 | 81 | 16 | `1900–2025` |
| `VDEM_INST` | `annual` | 14 | 15 | 74 | 27 | `1900–2025` |
| `VOTEVIEW_HOUSE` | `biennial` | 1 | 0 | 0 | 1 | `1857–2025` |
| `VPARTY_ELECTION` | `electoral` | 2 | 9 | 35 | 11 | `1970–2019` |

---

## 3. Agregados Macro-Regionales y Control de Sesgo de Composición (§4.4)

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
| `WEST_DEM_VDEM_INST_BALANCED_POST1980_POPW` | `WEST_DEM` | `BALANCED_POST1980` | `POPW` | `1980–2025` | 46 | `21–21` | **RECHAZADO** | `QUARANTINED_AGGREGATE_OR_PANEL` |
| `LATAM_DEM_VDEM_IDEOL_UNBALANCED_RC_EQW` | `LATAM_DEM` | `UNBALANCED_RC` | `EQW` | `1900–2025` | 126 | `4–18` | **ESPECTRAL** | `QUARANTINED_AGGREGATE_OR_PANEL` |
| `LATAM_DEM_VDEM_IDEOL_UNBALANCED_RC_POPW` | `LATAM_DEM` | `UNBALANCED_RC` | `POPW` | `1900–2025` | 126 | `4–18` | **ESPECTRAL** | `QUARANTINED_AGGREGATE_OR_PANEL` |
| `LATAM_DEM_VDEM_INST_UNBALANCED_RC_EQW` | `LATAM_DEM` | `UNBALANCED_RC` | `EQW` | `1900–2025` | 126 | `4–18` | **ESPECTRAL** | `QUARANTINED_AGGREGATE_OR_PANEL` |
| `LATAM_DEM_VDEM_INST_UNBALANCED_RC_POPW` | `LATAM_DEM` | `UNBALANCED_RC` | `POPW` | `1900–2025` | 126 | `4–18` | **ESPECTRAL** | `QUARANTINED_AGGREGATE_OR_PANEL` |
| `LATAM_DEM_VDEM_IDEOL_BALANCED_POST1980_EQW` | `LATAM_DEM` | `BALANCED_POST1980` | `EQW` | `1980–2025` | 46 | `5–5` | **RECHAZADO** | `QUARANTINED_AGGREGATE_OR_PANEL` |
| `LATAM_DEM_VDEM_IDEOL_BALANCED_POST1980_POPW` | `LATAM_DEM` | `BALANCED_POST1980` | `POPW` | `1980–2025` | 46 | `5–5` | **RECHAZADO** | `QUARANTINED_AGGREGATE_OR_PANEL` |
| `LATAM_DEM_VDEM_INST_BALANCED_POST1980_EQW` | `LATAM_DEM` | `BALANCED_POST1980` | `EQW` | `1980–2025` | 46 | `5–5` | **PANEL** | `QUARANTINED_AGGREGATE_OR_PANEL` |
| `LATAM_DEM_VDEM_INST_BALANCED_POST1980_POPW` | `LATAM_DEM` | `BALANCED_POST1980` | `POPW` | `1980–2025` | 46 | `5–5` | **PANEL** | `QUARANTINED_AGGREGATE_OR_PANEL` |

---

## 4. Auditoría de Validez Convergente Inter-Fuente (§3.1 y Ajuste C)

| Estado (`convergence_status`) | Conteo | Significado Operativo |
| :--- | ---: | :--- |
| `CONVERGENT_VALIDATED` | 51 | `n >= 8` y `r >= 0.50` (`ELECTORAL_PEER` o `ANNUAL_CROSS_CLOCK`). Habilitado como canal primario. |
| `SINGLE_ELECTORAL_SOURCE` | 62 | Sin segunda fuente electoral con `n >= 8`; documentado sin auto-bloquear a América Latina. |
| `CONSTRUCT_FAILED` | 35 | `static_party` o `n >= 8` con `r < 0.50`. Bloqueado como canal ideológico primario. |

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

---

## 5. Auditoría *Red Team* de Cuarentena (`load_for_gate('G2')`)

- **Vectores de ataque ejecutados:** `11` · **Ataques bloqueados:** `11`.
- **Resultado:** `PASS_ZERO_LEAKS` — 100% de vectores adversariales (11/11) bloqueados con QuarantineViolationError (incluyendo bypass manifest_path=None, .npz forjado, .parquet S2/S3 y copia fuera de panels/s1_dev/).

---

## 6. Limitaciones Documentadas de Acceso / Cobertura en `Gate 1`

- MARPOR / MPDS (`marpor_mpds`) permanece en estado `deferred_api_key` (servidor WZB con timeout en red y sin CSV manual en `data/raw/manual/`). En América Latina, la ideología electoral dinámica post-2019 queda cubierta a nivel anual por `VDEM_IDEOL` (`1900–2025`), mientras el conector `marpor.py` queda listo para ingesta inmediata si se deposita `MPDataset_MPDS2025a/2026a.csv`.
- Stimson Policy Mood (`stimson_mood`) y `DPI2020` (`dpi_2020`) devuelven `HTTP 403` a descargas no interactivas; documentados bajo ingesta manual sin evasión.
- En `CHES_ELECTION`, las elecciones generales celebradas antes del cierre de campo de la ola `CHES 2024` (`2024-12-15`, incluyendo `ESP 2023-07-23` y `GBR 2024-07-04`) se reclasifican automáticamente a `Tipo B`, mientras el Tramo 1 exige `t_fieldwork_close <= t_election` para impedir cualquier fuga sub-anual.
