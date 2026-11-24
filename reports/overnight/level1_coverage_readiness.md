# Radiografía Ex-Ante Nivel 1 de Cobertura y Poder en 47 Países Vírgenes (`v2.0b_marpor` Real)

- **Atestación de ceguera (`AGENTS.md`):** `s2_oos_files_opened_count = 0` (`0` archivos `.npz`, `0` archivos `.parquet`, `0` archivos `data/raw/` abiertos).
- **Ola verificada en disco:** `wave = v2.0b_marpor` (`585` `.npz` totales = `375` `v1.2b` + `210` `v2.0`).
- **Universo evaluado:** `47` países vírgenes (`PRIMARY_BLIND = 42` + `CONTINUATION_S1_FULL = 5` `['CRI', 'DEU', 'GBR', 'NLD', 'SWE']`; `USA` segregado como `BENCHMARK_CALIBRADO_POST_STAGE1`).
- **Cobertura `MARPOR` en países no-USA:** `25/47` materializados en `MARPOR_CABINET_SUPPLY` (de `41/47` nominales en `MARPOR_COUNTRY_TO_ISO3`; **`6` sin `MARPOR`:** `GTM, HND, NIC, PRY, SLV, VEN`).

---

## 1. Síntesis Nivel 1: `v2.0a_open` vs `v2.0b_marpor` Real Observado (y Techo Nominal `41p`)

| Pregunta / Sub-brazo | `v2.0a_open` (`47p`) | **`v2.0b_marpor` Real (`47p`)** | Techo Nominal `41p` | Desglose Real `PRIMARY_BLIND (42)` + `CONT_S1 (5)` y Salto `Tipo A` |
| :--- | :---: | :---: | :---: | :--- |
| **`Q1` (`F1` Reloj Primario `n >= 10`)** | `32/47` | **`33/47`** | `42/47` | `28+5` (`25` `MARPOR Tipo A` + `8` respaldo; `17` `G15 n>=18`) |
| **`Q2` (`F2` Kuramoto + Triple Escudo `WDI`)** | `43/47` | **`43/47`** | `43/47` | `38+5` (`3/3` cestas; `31` `EAD` no-USA con signo `Tipo A`) |
| **`Q3A` (`ESP–COL` `0` interpolación)** | `1` díada (`EAD`) | **`1` díada (`EAD` `1993–2021`)** | `1` (`EAD`) + cand. `MARPOR` | `ESP MARPOR n=13`, `COL MARPOR=None` (`0` dilución `F2`; `ESP_CIS n=131` activo) |
| **`Q3B` (`F2` Permutación 3 Regímenes)** | `32/47` | **`33/47`** | `42/47` | `22 Prop + 4 May + 7 Pres` (`3/3` regímenes constitucionales) |
| **`Q4 Arm 4B.1` (`cabinet_episodes` `cloglog FE`)** | `47/47` (`1,446` ep.) | **`47/47` (`1,446` ep.)** | `47/47` | `42+5` (`0` filas `pre1975_fallback` en tramos cubiertos por `MARPOR`) |
| **`Q4 Arm 4B.2` (Desgaste / `IQR` `EAD 3.0`)** | `23/47` | **`23/47`** | `23/47` | `20+3` (`23/23` cubren pre y post-1996) |
| **`Q4 Arm 4A` (`WWZ` `Span >= 75a` si `F1`)** | `11/47` | **`8/47`** | `11/47` | `7+1` |
| **`Q5` (`F3` Polarización / Afecto)** | `44/47` | **`45/47`** | `46/47` | `40+5` (**`23/45` en `Tipo A` puro**: `6 GARZIA + 1 ESP_CIS + 16 PARTY_POLES`) |
| **`Q5` (`F3` Erosión Inst. `join year_ref`)** | `39/47` | **`40/47`** | `42/47` | `35+5` (**`26/40` cruzados con ideología `Tipo A`**) |
| **`Q6` (`F4` Sismógrafo `Tipo A` `n >= 11`)** | `23/47` (`26` c/s) | **`24/47` (`29` c/sensor)** | `41/47` | `20+4` (**`ESP` en `ESP_CIS n=131`**, `COL n=19`, `MEX` + `20 WEST` en `MARPOR`) |

---

## 2. Cuatro Hallazgos y Cuellos de Botella Verificados en `v2.0b_marpor`

### 2.1 `MARPOR` Real (`25` no-USA en `F1`) vs Techo Nominal (`41`) y Frontera `SAFEGUARD-3`
- De los `41` países no-USA presentes en `MARPOR_COUNTRY_TO_ISO3`, **`25` emitieron `MARPOR_CABINET_SUPPLY`** cumpliendo simultáneamente `M1–M6` (`span >= 25 a`, `n_obs >= 10`) y cobertura de escaños ministeriales `ParlGov × PartyFacts >= 70 %` (`21/21 WEST`, `ARG, MEX` en `LATAM`, `CZE, SVK` en `CEE`).
- De los `16` restantes, **`8` conservan reloj `F1` de respaldo** (`COL, CRI, DOM, ECU, LVA, POL, SVN`, más `VEN` entre los no-MARPOR = **`33/47` países totales en `Q1`**; `20 ESPECTRAL` y `13 PANEL`).
- **`17/47`** democracias parlamentarias largas alcanzan `n_obs >= 18` para `G15_PARL_DYNAMIC_24` (`sens. GSJS = 0.854 >= 0.85`).

### 2.2 Salto Cualitativo en `Q6` (`Tipo A` Estricto, `v2.0.4`) y Borde `n_obs = 10`
- **`29/47`** países poseen ahora un sensor `Tipo A` elegible en `Q6_SENSOR_PRIORITY_V2`, y **`24/47`** superan `n_obs >= 11` en muestra completa (`21 WEST`, `COL` [`COL_ELECTORAL_COMPETITION n=19`, intacto al no existir `COL MARPOR`], `MEX` [`MARPOR`] y `LVA` [`PARLGOV`]).
- **`ESP` protagoniza el mayor salto de resolución en `Q6`:** pasa de serie electoral corta a **`ESP_CIS_SYMPATHY_QUARTERLY` (`n = 131` trimestres continuos `1989Q4–2023Q1`, `Tipo A`, ventana adaptativa `W = 39`)**.
- Cinco países con sensor `Tipo A` quedan exactamente en `n_obs = 10 < 11` (`ARG:MARPOR_CABINET_SUPPLY, CZE:MARPOR_CABINET_SUPPLY, POL:PARLGOV_COMPETITION, SVK:MARPOR_CABINET_SUPPLY, SVN:PARLGOV_COMPETITION`), por lo que recibirán limpiamente `INSUFFICIENT_PREFIX_N` sin contaminar `F4 BH-FDR`.

### 2.3 Resolución Exacta de `Q3A` (`ESP–COL` Cero Interpolación)
- **`MARPOR_CABINET_SUPPLY`:** `ESP` emitió `n = 13` elecciones (`1977–2019`), mientras `COL` no generó tramo `MARPOR_CABINET_SUPPLY` (`None`), evitando inyectar un contraste sub-umbral en `F2 BH-FDR`.
- **`EAD_DYAD_APPROVAL_QUARTERLY` (`1993–2021` común):** `ESP` (`n = 142`) y `COL` (`n = 104`) garantizan `>= 10` trimestres exactos sin interpolación en `q3a_dyad_comparisons`.

### 2.4 Diagnóstico de los `6` Países sin Cobertura `MARPOR` (`GTM, HND, NIC, PRY, SLV, VEN`)

| ISO3 | `Q1` (`F1`) | `Q2` (`WDI` Sync) | `Q4 4B.1` (Gabinetes) | `Q4 4B.2` (`EAD`) | `Q5` Polarización | `Q5` Erosión | `Q6` (`Tipo A`) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `GTM` | No | No | Sí | No | No | No | **No (`0` Tipo A)** |
| `HND` | No | Sí (`EAD_DYAD_APPROVAL_QUARTERLY`) | Sí | Sí (`EAD`) | Sí (`VDEM_IDEOL`) | Sí | **No (`0` Tipo A)** |
| `NIC` | No | Sí (`EAD_DYAD_APPROVAL_QUARTERLY`) | Sí | Sí (`EAD`) | Sí (`VDEM_IDEOL`) | Sí | **No (`0` Tipo A)** |
| `PRY` | No | Sí (`VDEM_IDEOL`) | Sí | No | Sí (`VDEM_IDEOL`) | No | **No (`0` Tipo A)** |
| `SLV` | No | Sí (`EAD_DYAD_APPROVAL_QUARTERLY`) | Sí | Sí (`EAD`) | Sí (`VDEM_IDEOL`) | Sí | **No (`0` Tipo A)** |
| `VEN` | Sí (`VPARTY n=10`) | Sí (`EAD_DYAD_APPROVAL_QUARTERLY`) | Sí | Sí (`EAD`) | Sí (`VDEM_IDEOL`) | Sí | **No (`0` Tipo A)** |

- **Síntesis de los `6` países no-MARPOR:** `6/6` entran en `Q4 Arm 4B.1` (`cabinet_episodes`), `5/6` en `Q2` y `Q5` Polarización (`GTM` carece de `EAD_DYAD` y `VDEM_IDEOL`), `4/6` en `Q4 Arm 4B.2` y `Q5` Erosión (`HND, NIC, SLV, VEN`), solo **`1/6` (`VEN`)** dispone de respaldo `VPARTY_CABINET_SUPPLY` (`n=10`) en `Q1`, y **`0/6` califican en `Q6`**.
